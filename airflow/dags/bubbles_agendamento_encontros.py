"""DAG do Apache Airflow: agenda automatizada de encontros, quórum e No-Show do Bubbles."""

from __future__ import annotations

import json
import logging
import os
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

import httpx
import psycopg
from psycopg.rows import dict_row

_DEFAULT_ROOT = Path("/opt/bubbles") if Path("/opt/bubbles/data-pipeline").is_dir() else Path(__file__).resolve().parents[2]
REPO_ROOT = Path(os.getenv("BUBBLES_REPO_ROOT", str(_DEFAULT_ROOT)))
DATA_PIPELINE_DIR = REPO_ROOT / "data-pipeline"
for p in (str(REPO_ROOT), str(DATA_PIPELINE_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

import encontro as _encontro_mod  # noqa: E402

logger = logging.getLogger("bubbles.airflow.agendamento")

ConnectionFactory = Callable[[], psycopg.Connection]
PushSender = Callable[[List[Dict[str, Any]]], None]


def _gerar_pauta(interesses: List[str]) -> List[str]:
    fn = getattr(_encontro_mod, "_gerar_pauta_quebra_gelo", None)
    if callable(fn):
        topics = list(fn(interesses))
        if len(topics) >= 3:
            return topics[:3]
    base = [i for i in interesses if i] or ["convivência", "Brasília", "cultura"]
    return [
        f"O que vocês mais gostam de fazer no tempo livre sobre {base[0]}?",
        f"Qual lugar em Brasília combina melhor com {base[min(1, len(base) - 1)]}?",
        "Qual foi uma boa descoberta recente na cidade que vale compartilhar?",
    ]


# Suspensão temporária por reincidência de No-Show: expira sozinha (ver _suspension_active na API).
SUSPENSAO_NO_SHOW = timedelta(days=7)


def _apurar_presenca_membro(membro: Dict[str, Any], outcome: str) -> Dict[str, Any]:
    pts = int(membro.get("pontos_compromisso", 100))
    no_shows = int(membro.get("no_show_count", 0))
    status_conta = str(membro.get("status_conta", "ativo"))
    if outcome == "no_show":
        no_shows += 1
        pts = max(0, pts - 25)
        status_conta = "suspenso_temporario" if no_shows >= 2 else "alerta"
    else:
        pts = min(100, pts + 5)
        if status_conta == "alerta":
            status_conta = "ativo"
    return {
        "pontos_compromisso": pts,
        "no_show_count": no_shows,
        "status_conta": status_conta,
    }


def default_connection_factory() -> psycopg.Connection:
    return psycopg.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", "5432")),
        dbname=os.getenv("DB_NAME", "pipeline_brasilia"),
        user=os.getenv("DB_USER", "postgres"),
        password=os.getenv("DB_PASSWORD", ""),
        row_factory=dict_row,
        connect_timeout=5,
    )


def default_push_sender(messages: List[Dict[str, Any]]) -> None:
    if not messages:
        return
    url = os.getenv("EXPO_PUSH_API_URL", "https://exp.host/--/api/v2/push/send")
    try:
        with httpx.Client(timeout=10.0) as client:
            client.post(url, json=messages)
    except Exception as exc:
        logger.warning("Falha ao enviar push Expo (%s); notificação interna permanece salva.", type(exc).__name__)


def _parse_json_list(value: Any) -> List[Any]:
    if isinstance(value, list):
        return value
    if isinstance(value, str) and value.strip():
        return json.loads(value)
    return []


def run_dispatch_reminders(
    conn_factory: ConnectionFactory = default_connection_factory,
    push_sender: PushSender = default_push_sender,
    now: Optional[datetime] = None,
) -> Dict[str, int]:
    """Envia lembretes 24h, 2h e 60m antes do encontro e registra notificações."""
    ref_now = now or datetime.now(timezone.utc)
    windows = [
        ("reminder_24h", "reminder_24h_sent", timedelta(hours=24), "Lembrete: encontro amanhã (24h)"),
        ("reminder_2h", "reminder_2h_sent", timedelta(hours=2), "Lembrete: encontro em 2 horas"),
        ("reminder_60m", "reminder_60m_sent", timedelta(minutes=60), "Check-in Final liberado (60 min antes)"),
    ]
    sent_counts = {"reminder_24h": 0, "reminder_2h": 0, "reminder_60m": 0}
    push_batch: List[Dict[str, Any]] = []

    with conn_factory() as conn:
        with conn.cursor() as cur:
            for kind, flag_col, delta, title in windows:
                horizon = ref_now + delta
                cur.execute(
                    f"""
                    SELECT slot_id, activity, scheduled_at, venue_snapshot
                    FROM pairing_slots
                    WHERE status IN ('em_formacao', 'confirmado')
                      AND {flag_col} = FALSE
                      AND scheduled_at <= %s
                      AND scheduled_at > %s
                    """,
                    (horizon, ref_now - timedelta(minutes=5)),
                )
                slots = cur.fetchall()
                for slot in slots:
                    snap = slot.get("venue_snapshot") or {}
                    if isinstance(snap, str):
                        snap = json.loads(snap)
                    venue_name = snap.get("name") or "Local Verificado"
                    body = f"{slot['activity']} em {venue_name}. Confirme presença no Check-in Final (mínimo 3 pessoas)."

                    cur.execute(
                        """
                        SELECT member_id
                        FROM slot_members
                        WHERE slot_id = %s AND participation_status != 'desistencia_previa'
                        """,
                        (slot["slot_id"],),
                    )
                    members = cur.fetchall()
                    for m in members:
                        cur.execute(
                            """
                            INSERT INTO notifications (notification_id, member_id, slot_id, kind, title, body)
                            VALUES (%s, %s, %s, %s, %s, %s)
                            """,
                            (str(uuid.uuid4()), m["member_id"], slot["slot_id"], kind, title, body),
                        )
                        cur.execute(
                            """
                            SELECT expo_push_token
                            FROM device_tokens
                            WHERE member_id = %s AND active = TRUE
                            """,
                            (m["member_id"],),
                        )
                        for tok in cur.fetchall():
                            push_batch.append(
                                {
                                    "to": tok["expo_push_token"],
                                    "title": title,
                                    "body": body,
                                }
                            )

                    cur.execute(
                        f"UPDATE pairing_slots SET {flag_col} = TRUE, updated_at = %s WHERE slot_id = %s",
                        (ref_now, slot["slot_id"]),
                    )
                    sent_counts[kind] += 1
        conn.commit()

    push_sender(push_batch)
    return sent_counts


def run_evaluate_checkin_quorum(
    conn_factory: ConnectionFactory = default_connection_factory,
    now: Optional[datetime] = None,
) -> Dict[str, int]:
    """Avalia o Quórum Mínimo (>= 3 confirmados) ao encerrar a janela de Check-in Final."""
    ref_now = now or datetime.now(timezone.utc)
    confirmed_count = 0
    cancelled_quorum_count = 0

    with conn_factory() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT slot_id, min_quorum, group_interests, venue_snapshot
                FROM pairing_slots
                WHERE status IN ('em_formacao', 'confirmado')
                  AND quorum_evaluated_at IS NULL
                  AND checkin_closes_at <= %s
                """,
                (ref_now,),
            )
            slots = cur.fetchall()

            for slot in slots:
                cur.execute(
                    """
                    SELECT COUNT(*) AS confirmed_total
                    FROM slot_members
                    WHERE slot_id = %s
                      AND checked_in = TRUE
                      AND participation_status != 'desistencia_previa'
                    """,
                    (slot["slot_id"],),
                )
                row_cnt = cur.fetchone() or {}
                confirmed_total = int(row_cnt.get("confirmed_total", 0))
                min_quorum = max(3, int(slot.get("min_quorum") or 3))

                if confirmed_total < min_quorum:
                    cur.execute(
                        """
                        UPDATE pairing_slots
                        SET status = 'cancelado_quorum',
                            quorum_evaluated_at = %s,
                            updated_at = %s
                        WHERE slot_id = %s
                        """,
                        (ref_now, ref_now, slot["slot_id"]),
                    )
                    cancelled_quorum_count += 1
                else:
                    interests = _parse_json_list(slot.get("group_interests"))
                    snap = slot.get("venue_snapshot") or {}
                    if isinstance(snap, str):
                        snap = json.loads(snap)
                    topics = _gerar_pauta(interests or [snap.get("kind") or "encontro"])
                    cur.execute(
                        """
                        UPDATE pairing_slots
                        SET status = 'confirmado',
                            icebreakers = %s::jsonb,
                            quorum_evaluated_at = %s,
                            updated_at = %s
                        WHERE slot_id = %s
                        """,
                        (json.dumps(topics, ensure_ascii=False), ref_now, ref_now, slot["slot_id"]),
                    )
                    confirmed_count += 1
        conn.commit()

    return {"confirmed": confirmed_count, "cancelled_quorum": cancelled_quorum_count}


def run_audit_post_meetings(
    conn_factory: ConnectionFactory = default_connection_factory,
    now: Optional[datetime] = None,
) -> Dict[str, int]:
    """Apura presença pós-encontro, aplica No-Show (nunca em desistência prévia) e atualiza notas."""
    ref_now = now or datetime.now(timezone.utc)
    cutoff = ref_now - timedelta(hours=2)
    audited_slots = 0

    with conn_factory() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT slot_id, place_id
                FROM pairing_slots
                WHERE status = 'confirmado'
                  AND presence_audited_at IS NULL
                  AND scheduled_at <= %s
                """,
                (cutoff,),
            )
            slots = cur.fetchall()

            for slot in slots:
                cur.execute(
                    """
                    SELECT
                        sm.member_id,
                        sm.participation_status,
                        sm.checked_in,
                        m.commitment_points,
                        m.no_show_count,
                        mf.attended_count
                    FROM slot_members sm
                    JOIN members m ON m.member_id = sm.member_id
                    LEFT JOIN meeting_feedbacks mf
                      ON mf.slot_id = sm.slot_id AND mf.member_id = sm.member_id
                    WHERE sm.slot_id = %s
                    """,
                    (slot["slot_id"],),
                )
                participants = cur.fetchall()

                for p in participants:
                    status_part = p["participation_status"]
                    if status_part == "desistencia_previa":
                        continue

                    # Quem avaliou o encontro esteve lá: `attended_count` é quantas pessoas ELE viu,
                    # não prova de falta. Antes, relatar "só 2 apareceram" punia o próprio relator.
                    # Ainda não há sinal de ausência (geofence/QR no local); até lá ninguém leva No-Show
                    # por inferência (ADR-0003: na dúvida, não punir).
                    outcome = "presente"

                    resultado = _apurar_presenca_membro(
                        {
                            "pontos_compromisso": int(p.get("commitment_points", 100)),
                            "no_show_count": int(p.get("no_show_count", 0)),
                            "status_conta": "ativo",
                        },
                        outcome,
                    )
                    next_status_part = "presente" if outcome == "presente" else "no_show"
                    cur.execute(
                        """
                        UPDATE slot_members
                        SET participation_status = %s
                        WHERE slot_id = %s AND member_id = %s
                        """,
                        (next_status_part, slot["slot_id"], p["member_id"]),
                    )
                    cur.execute(
                        """
                        UPDATE members
                        SET commitment_points = %s,
                            no_show_count = %s,
                            account_status = %s,
                            suspended_until = CASE WHEN %s = 'suspenso_temporario' THEN %s ELSE NULL END,
                            updated_at = %s
                        WHERE member_id = %s
                        """,
                        (
                            resultado["pontos_compromisso"],
                            resultado["no_show_count"],
                            resultado["status_conta"],
                            resultado["status_conta"],
                            ref_now + SUSPENSAO_NO_SHOW,
                            ref_now,
                            p["member_id"],
                        ),
                    )

                cur.execute(
                    """
                    UPDATE pairing_slots
                    SET status = 'concluido',
                        presence_audited_at = %s,
                        updated_at = %s
                    WHERE slot_id = %s
                    """,
                    (ref_now, ref_now, slot["slot_id"]),
                )
                audited_slots += 1
        conn.commit()

    return {"audited_slots": audited_slots}


try:
    from airflow import DAG  # noqa: E402
    from airflow.operators.python import PythonOperator  # noqa: E402

    with DAG(
        dag_id="bubbles_agendamento_encontros",
        description="Agenda de lembretes, fechamento de Quórum Mínimo (>=3) e apuração de No-Show",
        schedule="*/5 * * * *",
        start_date=datetime(2026, 1, 1, tzinfo=timezone.utc),
        catchup=False,
        max_active_runs=1,
        tags=["bubbles", "agenda", "quorum", "lgpd"],
    ) as dag:
        t_lembretes = PythonOperator(
            task_id="dispatch_meeting_reminders",
            python_callable=run_dispatch_reminders,
        )
        t_quorum = PythonOperator(
            task_id="evaluate_checkin_quorum",
            python_callable=run_evaluate_checkin_quorum,
        )
        t_presenca = PythonOperator(
            task_id="audit_post_meeting_presence",
            python_callable=run_audit_post_meetings,
        )

        t_lembretes >> t_quorum >> t_presenca
except ImportError:
    dag = None
