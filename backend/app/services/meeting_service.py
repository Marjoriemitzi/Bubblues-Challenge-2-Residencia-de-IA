"""Serviço e repositórios de domínio para Slots de Pareamento, Encontros e Reputação."""

from __future__ import annotations

import json
import logging
import re
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Protocol, Tuple

from psycopg.types.json import Jsonb

from ..config import ensure_repo_paths
from ..db import get_connection
from ..schemas.discovery import CoordinatesSchema, ScoreDecompositionSchema, VerifiedVenueSchema
from . import pauta_grupo
from .pauta_grupo import PAUTA_BLOQUEADA, GeradorPauta, gostos_do_grupo, liberacao, liberada
from ..schemas.meetings import (
    FeedbackRequest,
    FeedbackResponse,
    MeetingStatusType,
    ScheduledMeetingSchema,
)

ensure_repo_paths()

import encontro as _encontro_mod  # noqa: E402

logger = logging.getLogger("bubbles.meetings")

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


def _reputacao_local(nota_google: Optional[float], nota_app: Optional[float]) -> float:
    fn = getattr(_encontro_mod, "calcular_reputacao_local", None)
    if callable(fn):
        return round(float(fn(nota_google, nota_app)), 2)
    g = float(nota_google) if nota_google is not None else float(nota_app or 4.7)
    a = float(nota_app) if nota_app is not None else g
    return round((0.4 * g) + (0.6 * a), 2)


class AccountSuspendedError(Exception):
    """Membro com suspensão temporária ativa por reincidência de No-Show (ADR-0003)."""


class MeetingNotFoundError(Exception):
    """Encontro ou Slot de Pareamento não encontrado (ou o Membro não participa dele)."""


class VenueNotVerifiedError(Exception):
    """O place_id não está no catálogo de Locais Verificados (tabela places)."""


class MemberNotFoundError(Exception):
    """Token válido, mas o Membro não existe mais na base."""


class MeetingRepository(Protocol):
    def get_member_state(self, member_id: str) -> Dict[str, Any]: ...

    def lookup_venue_from_db(self, place_id: str) -> Optional[VerifiedVenueSchema]: ...

    def list_meetings(self, member_id: str) -> List[ScheduledMeetingSchema]: ...

    def join_slot(
        self,
        member_id: str,
        place_id: str,
        activity: str,
        venue_hint: Optional[VerifiedVenueSchema] = None,
    ) -> ScheduledMeetingSchema: ...

    def confirm_checkin(
        self,
        member_id: str,
        meeting_id: str,
        coordinates: Optional[CoordinatesSchema] = None,
    ) -> ScheduledMeetingSchema: ...

    def cancel_early(
        self,
        member_id: str,
        meeting_id: str,
    ) -> ScheduledMeetingSchema: ...

    def submit_feedback(
        self,
        member_id: str,
        meeting_id: str,
        payload: FeedbackRequest,
    ) -> FeedbackResponse: ...


def _fallback_venue(place_id: str, activity: str) -> VerifiedVenueSchema:
    """Local sintético SÓ para o repositório em memória dos testes; a API real exige o local em `places`."""
    now_br = datetime.now(timezone.utc) - timedelta(hours=3)
    target = now_br + timedelta(days=2)
    months = ("JAN", "FEV", "MAR", "ABR", "MAI", "JUN", "JUL", "AGO", "SET", "OUT", "NOV", "DEZ")
    weekdays = ("SEG", "TER", "QUA", "QUI", "SEX", "SÁB", "DOM")
    topics = _gerar_pauta([activity, "convivência local", "Brasília"])
    return VerifiedVenueSchema(
        placeId=str(place_id),
        name=f"Espaço Público Verificado #{place_id}",
        amenity="cafe",
        kind="Espaço público verificado",
        region="Asa Sul",
        address="Asa Sul, Brasília - DF",
        distanceKm=1.5,
        distanceLabel="1.5 km de distância",
        time="Sábado à tarde · 15:00 — 17:00",
        dateDay=f"{target.day:02d}",
        dateMonth=months[target.month - 1],
        dateWeekday=weekdays[target.weekday()],
        hoursRange="15:00 — 17:00",
        openUntil="20:00",
        rating="4.7",
        googleRating=4.7,
        appRating=4.8,
        groupSize=3,
        tone="orange",
        tag="Local verificado",
        vibe=activity,
        noiseLevel="baixo",
        wheelchair="yes",
        isPublicVerified=True,
        osmUrl=f"https://www.openstreetmap.org/node/{place_id}" if str(place_id).isdigit() else "https://www.openstreetmap.org",
        osmLabel=f"OSM node/{place_id}" if str(place_id).isdigit() else "OpenStreetMap DF",
        matchReason="Espaço público verificado no Distrito Federal para encontros de 3 a 8 pessoas.",
        icebreakers=(topics[0], topics[1], topics[2]),
        categories=["cafe"],
        scoreDecomposition=ScoreDecompositionSchema(
            vector=0.32,
            distance=0.20,
            reputation=0.14,
            compatibility=0.14,
            total=0.80,
        ),
    )


def _row_to_venue(row: Dict[str, Any], activity: str = "encontro") -> VerifiedVenueSchema:
    tags = row.get("tags") or {}
    if isinstance(tags, str):
        tags = json.loads(tags)
    amenity = row.get("categoria") or "cafe"
    region = tags.get("addr:suburb") or "Brasília"
    street = tags.get("addr:street")
    address = f"{street}, {region}, Brasília - DF" if street else f"{region}, Brasília - DF"
    osm_type = row.get("osm_type") or "node"
    osm_id = row.get("osm_id") or 0
    dist_m = float(row.get("distancia_m") or 1200.0)
    dist_km = round(dist_m / 1000.0, 2)
    wc_raw = str(tags.get("wheelchair", "limited")).lower()
    wheelchair = wc_raw if wc_raw in ("yes", "limited", "no") else "limited"
    noise_raw = str(tags.get("noise_level") or tags.get("nivel_ruido") or "baixo").lower()
    noise = noise_raw if noise_raw in ("baixo", "moderado", "alto") else "baixo"
    g_rating = float(row.get("nota_google") if row.get("nota_google") is not None else 4.7)
    a_rating = float(row.get("nota_app") if row.get("nota_app") is not None else 4.8)
    reputation = _reputacao_local(g_rating, a_rating)
    topics = _gerar_pauta([amenity, activity, region])

    return VerifiedVenueSchema(
        placeId=str(row["place_id"]),
        name=str(row["nome"]),
        amenity=amenity,
        kind=amenity.replace("_", " ").title(),
        region=region,
        address=address,
        distanceKm=dist_km,
        distanceLabel=f"{dist_km:.1f} km de distância",
        time="Sábado à tarde · 15:00 — 17:00",
        dateDay="05",
        dateMonth="DEZ",
        dateWeekday="SÁB",
        hoursRange="15:00 — 17:00",
        openUntil=str(tags.get("opening_hours") or "20:00")[:22],
        rating=f"{reputation:.1f}",
        googleRating=g_rating,
        appRating=a_rating,
        groupSize=3,
        tone="orange",
        tag="Local verificado",
        vibe=activity,
        noiseLevel=noise,  # type: ignore[arg-type]
        wheelchair=wheelchair,  # type: ignore[arg-type]
        isPublicVerified=True,
        osmUrl=f"https://www.openstreetmap.org/{osm_type}/{osm_id}",
        osmLabel=f"OSM {osm_type}/{osm_id}",
        matchReason="Local público verificado na base OpenStreetMap do Distrito Federal.",
        icebreakers=(topics[0], topics[1], topics[2]),
        categories=[amenity],
        scoreDecomposition=ScoreDecompositionSchema(
            vector=0.32,
            distance=0.20,
            reputation=round(min(1.0, reputation / 5.0 * 0.15), 4),
            compatibility=0.15,
            total=0.82,
        ),
    )


_ACTIVE_PARTICIPATION = ("alocado", "confirmado_checkin")


def _suspension_active(state: Dict[str, Any], now: Optional[datetime] = None) -> bool:
    """Suspensao por No-Show vale ate `suspended_until`; sem data (legado), vale ate revisao manual."""
    if state.get("account_status") != "suspenso_temporario":
        return False
    until = state.get("suspended_until")
    return until is None or until > (now or datetime.now(timezone.utc))


_BRT = timezone(timedelta(hours=-3))  # Brasília, sem horário de verão desde 2019
_MESES = ("JAN", "FEV", "MAR", "ABR", "MAI", "JUN", "JUL", "AGO", "SET", "OUT", "NOV", "DEZ")
_RE_HORA = re.compile(r"(\d{1,2})[:h](\d{2})?")
_ANTECEDENCIA_MINIMA = timedelta(minutes=90)  # o check-in abre 60 min antes: o slot precisa caber nisso
_HORIZONTE_MAXIMO = timedelta(days=31)


def _turno_da_hora(hora: int) -> str:
    return "manha" if hora < 12 else ("tarde" if hora < 18 else "noite")


def horario_do_slot(venue: VerifiedVenueSchema, now: datetime) -> Tuple[str, datetime]:
    """Turno e início do encontro a partir do card que o Membro escolheu (dia + faixa de horário).

    O Slot de Pareamento é por local + dia + turno: quem pediu "sábado de manhã" não cai no grupo de
    "domingo à noite" do mesmo local. Card sem data legível (ou no passado, ou a mais de 31 dias) vira
    daqui a 2 dias no turno do card, como antes.
    """
    return horario_de(venue.hours_range, venue.date_day, venue.date_month, now)


def horario_de(hours_range: Optional[str], date_day: Optional[str], date_month: Optional[str],
               now: datetime) -> Tuple[str, datetime]:
    """(turno, início em UTC) a partir da faixa de horário e da data de um card (ver `horario_do_slot`)."""
    hora, minuto = 15, 0
    m = _RE_HORA.search(hours_range or "")
    if m and int(m.group(1)) < 24:
        hora, minuto = int(m.group(1)), int(m.group(2) or 0)
    turno = _turno_da_hora(hora)

    local = now.astimezone(_BRT)
    try:
        dia, mes = int(date_day or ""), _MESES.index((date_month or "").strip().upper()[:3]) + 1
        inicio = local.replace(month=mes, day=dia, hour=hora, minute=minuto, second=0, microsecond=0)
        if inicio < local - timedelta(days=1):  # dezembro pedindo janeiro: ano seguinte
            inicio = inicio.replace(year=inicio.year + 1)
    except (ValueError, TypeError):
        inicio = None
    if inicio is None or not (now + _ANTECEDENCIA_MINIMA <= inicio <= now + _HORIZONTE_MAXIMO):
        inicio = (local + timedelta(days=2)).replace(hour=hora, minute=minuto, second=0, microsecond=0)
    return turno, inicio.astimezone(timezone.utc)


def _verified_venue(db_venue: VerifiedVenueSchema, hint: Optional[VerifiedVenueSchema]) -> VerifiedVenueSchema:
    """Usa o card que o Membro viu (datas, score, pauta), mas a identidade do local vem SEMPRE do banco.

    O cliente nao pode declarar um local como verificado nem trocar nome, endereco ou acessibilidade (RNF01).
    """
    if hint is None or hint.place_id != db_venue.place_id:
        return db_venue
    return hint.model_copy(
        update={
            "name": db_venue.name,
            "amenity": db_venue.amenity,
            "kind": db_venue.kind,
            "region": db_venue.region,
            "address": db_venue.address,
            "wheelchair": db_venue.wheelchair,
            "is_public_verified": True,
            "osm_url": db_venue.osm_url,
            "osm_label": db_venue.osm_label,
            "categories": db_venue.categories,
            "open_slot_members": None,  # contagem do momento da busca: o encontro tem a sua
        }
    )


def _com_pauta(meeting: ScheduledMeetingSchema, inicio: datetime, pauta: Optional[List[str]]) -> ScheduledMeetingSchema:
    """Expõe a pauta só depois da liberação; antes, `venue.icebreakers` carrega o aviso de bloqueio."""
    aberta = list(pauta)[:3] if pauta and len(pauta) >= 3 else []
    venue = meeting.venue.model_copy(update={"icebreakers": tuple(aberta) if aberta else PAUTA_BLOQUEADA})
    return meeting.model_copy(update={"venue": venue, "icebreakers": aberta,
                                      "icebreakers_release_at": liberacao(inicio)})


def _pauta_visivel(status: str, inicio: datetime, agora: datetime) -> bool:
    return status not in ("cancelado", "cancelado_quorum") and liberada(inicio, agora)


class PostgresMeetingRepository:
    """Persistência oficial de Slots de Pareamento, Check-in, Desistência e Feedback no PostgreSQL."""

    def __init__(self, gerador_pauta: Optional[GeradorPauta] = None,
                 relogio: Optional[Any] = None) -> None:
        self._gerador_pauta = gerador_pauta
        self._relogio = relogio or (lambda: datetime.now(timezone.utc))

    def _gerar(self, gostos: Any, atividade: str, lugar: str) -> List[str]:
        return (self._gerador_pauta or pauta_grupo.gerar_pauta_do_grupo)(gostos, atividade, lugar)

    def _pauta_do_slot(self, slot_row: Dict[str, Any], lugar: str) -> List[str]:
        """Pauta gravada no slot; se ainda não há, gera com os gostos de quem está no grupo e grava (uma vez)."""
        atual = slot_row.get("icebreakers") or []
        if isinstance(atual, str):
            atual = json.loads(atual)
        if len(atual) >= 3:
            return list(atual)[:3]
        slot_id = str(slot_row["slot_id"])
        with get_connection(autocommit=True, dict_cursor=True) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT m.interests
                    FROM slot_members sm JOIN members m ON m.member_id = sm.member_id
                    WHERE sm.slot_id = %s::uuid AND sm.participation_status != 'desistencia_previa'
                    """,
                    (slot_id,),
                )
                listas = [r["interests"] if not isinstance(r["interests"], str) else json.loads(r["interests"])
                          for r in cur.fetchall()]
        # Fora da transação: a chamada ao LLM não segura lock do slot.
        pauta = self._gerar(gostos_do_grupo(listas), str(slot_row.get("activity") or ""), lugar)[:3]
        with get_connection(autocommit=True, dict_cursor=True) as conn:
            with conn.cursor() as cur:
                # Quem chegar primeiro grava; os outros leem a mesma pauta.
                cur.execute(
                    """
                    UPDATE pairing_slots SET icebreakers = %s, updated_at = NOW()
                    WHERE slot_id = %s::uuid AND jsonb_array_length(icebreakers) < 3
                    RETURNING icebreakers
                    """,
                    (Jsonb(pauta), slot_id),
                )
                row = cur.fetchone()
                if row is None:
                    cur.execute("SELECT icebreakers FROM pairing_slots WHERE slot_id = %s::uuid", (slot_id,))
                    row = cur.fetchone()
        valor = row["icebreakers"] if row else pauta
        return list(json.loads(valor) if isinstance(valor, str) else valor)[:3]

    def get_member_state(self, member_id: str) -> Dict[str, Any]:
        with get_connection(autocommit=True, dict_cursor=True) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT member_id, interests, commitment_points, no_show_count,
                           account_status, suspended_until
                    FROM members
                    WHERE member_id = %s
                    """,
                    (member_id,),
                )
                row = cur.fetchone()
        if not row:
            raise MemberNotFoundError("Membro não encontrado.")
        return dict(row)

    def lookup_venue_from_db(self, place_id: str) -> Optional[VerifiedVenueSchema]:
        try:
            pid = int(place_id)
        except ValueError:
            return None
        with get_connection(autocommit=True, dict_cursor=True) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT place_id, nome, categoria, tipo_categoria, osm_id, osm_type,
                           tags, nota_google, nota_app
                    FROM places
                    WHERE place_id = %s
                    """,
                    (pid,),
                )
                row = cur.fetchone()
                return _row_to_venue(dict(row)) if row else None

    def _assemble_meeting(
        self,
        slot_row: Dict[str, Any],
        member_row: Optional[Dict[str, Any]],
        feedback_row: Optional[Dict[str, Any]],
    ) -> ScheduledMeetingSchema:
        snap = slot_row.get("venue_snapshot") or {}
        if isinstance(snap, str):
            snap = json.loads(snap)
        venue = VerifiedVenueSchema.model_validate(snap)

        group_interests = slot_row.get("group_interests") or []
        if isinstance(group_interests, str):
            group_interests = json.loads(group_interests)

        checked_in = bool(member_row.get("checked_in", False)) if member_row else False
        status_val: MeetingStatusType = slot_row["status"]
        if member_row and member_row.get("participation_status") == "desistencia_previa":
            status_val = "cancelado"

        inicio = slot_row["scheduled_at"]
        pauta = (self._pauta_do_slot(slot_row, venue.name)
                 if _pauta_visivel(status_val, inicio, self._relogio()) else None)
        return _com_pauta(ScheduledMeetingSchema(
            id=str(slot_row["slot_id"]),
            venue=venue,
            activity=str(slot_row["activity"]),
            status=status_val,
            slotMembersCount=max(1, int(slot_row.get("slot_members_count") or 1)),
            confirmedCheckinCount=int(slot_row.get("confirmed_checkin_count") or 0),
            checkedIn=checked_in,
            groupInterests=list(group_interests),
            satisfaction=int(feedback_row["satisfaction"]) if feedback_row else None,
            safety=int(feedback_row["safety"]) if feedback_row else None,
            safetyIncident=feedback_row.get("incident") if feedback_row else None,
        ), inicio, pauta)

    def _slot_counts(self, cur: Any, slot_id: str) -> Tuple[int, int]:
        """(Membros ativos no slot, check-ins confirmados) — contagens reais, sem piso artificial."""
        cur.execute(
            """
            SELECT
                COUNT(*) FILTER (WHERE participation_status != 'desistencia_previa') AS active_members,
                COUNT(*) FILTER (WHERE checked_in = TRUE AND participation_status != 'desistencia_previa') AS checked_in_count
            FROM slot_members
            WHERE slot_id = %s
            """,
            (slot_id,),
        )
        counts = cur.fetchone() or {}
        return int(counts.get("active_members") or 0), int(counts.get("checked_in_count") or 0)

    def _membership(self, cur: Any, meeting_id: str, member_id: str) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        """Slot + participação do Membro. Quem não está no slot recebe 404 (não revela que o encontro existe)."""
        try:
            uuid.UUID(str(meeting_id))
        except ValueError as exc:
            raise MeetingNotFoundError(f"Encontro '{meeting_id}' não encontrado.") from exc
        cur.execute("SELECT * FROM pairing_slots WHERE slot_id = %s::uuid FOR UPDATE", (meeting_id,))
        slot = cur.fetchone()
        if not slot:
            raise MeetingNotFoundError(f"Encontro '{meeting_id}' não encontrado.")
        cur.execute(
            "SELECT * FROM slot_members WHERE slot_id = %s::uuid AND member_id = %s::uuid",
            (meeting_id, member_id),
        )
        member_row = cur.fetchone()
        if not member_row:
            raise MeetingNotFoundError(f"Encontro '{meeting_id}' não encontrado.")
        return dict(slot), dict(member_row)

    def list_meetings(self, member_id: str) -> List[ScheduledMeetingSchema]:
        with get_connection(autocommit=True, dict_cursor=True) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT
                        ps.*,
                        sm.participation_status,
                        sm.checked_in,
                        mf.satisfaction,
                        mf.safety,
                        mf.incident,
                        (SELECT COUNT(*) FROM slot_members x
                          WHERE x.slot_id = ps.slot_id
                            AND x.participation_status != 'desistencia_previa') AS slot_members_count,
                        (SELECT COUNT(*) FROM slot_members x
                          WHERE x.slot_id = ps.slot_id AND x.checked_in = TRUE
                            AND x.participation_status != 'desistencia_previa') AS confirmed_checkin_count
                    FROM pairing_slots ps
                    JOIN slot_members sm
                      ON sm.slot_id = ps.slot_id
                     AND sm.member_id = %s::uuid
                    LEFT JOIN meeting_feedbacks mf
                      ON mf.slot_id = ps.slot_id
                     AND mf.member_id = %s::uuid
                    ORDER BY ps.scheduled_at ASC, ps.created_at DESC
                    """,
                    (member_id, member_id),
                )
                rows = cur.fetchall()

        return [
            self._assemble_meeting(dict(r), dict(r), dict(r) if r.get("satisfaction") is not None else None)
            for r in rows
        ]

    def join_slot(
        self,
        member_id: str,
        place_id: str,
        activity: str,
        venue_hint: Optional[VerifiedVenueSchema] = None,
    ) -> ScheduledMeetingSchema:
        """Aloca o Membro num Slot de Pareamento do local + turno (ADR-0003).

        Reaproveita o slot em formação com vaga (até `max_members`) antes de abrir outro; se o Membro
        já está num slot ativo desse local, devolve o mesmo (idempotente).
        """
        member_state = self.get_member_state(member_id)
        if _suspension_active(member_state):
            raise AccountSuspendedError("Conta temporariamente suspensa por No-Show.")

        db_venue = self.lookup_venue_from_db(place_id)
        if db_venue is None:
            raise VenueNotVerifiedError(f"Local '{place_id}' não está no catálogo de Locais Verificados.")
        venue = _verified_venue(db_venue, venue_hint)
        now = datetime.now(timezone.utc)
        turno, scheduled_at = horario_do_slot(venue, now)

        with get_connection() as conn:
            with conn.cursor() as cur:
                # 1. Já está num slot ativo deste local? Devolve o mesmo.
                cur.execute(
                    """
                    SELECT ps.slot_id
                    FROM pairing_slots ps
                    JOIN slot_members sm ON sm.slot_id = ps.slot_id
                    WHERE ps.place_id = %s AND ps.turno = %s AND ps.scheduled_at = %s
                      AND ps.status IN ('em_formacao', 'confirmado')
                      AND sm.member_id = %s::uuid
                      AND sm.participation_status IN ('alocado', 'confirmado_checkin')
                    LIMIT 1
                    """,
                    (str(venue.place_id), turno, scheduled_at, member_id),
                )
                existing = cur.fetchone()

                if existing:
                    slot_id = str(existing["slot_id"])
                else:
                    # 2. Slot em formação com vaga e check-in ainda não aberto (trava contra corrida).
                    cur.execute(
                        """
                        SELECT ps.slot_id
                        FROM pairing_slots ps
                        WHERE ps.place_id = %s AND ps.turno = %s AND ps.scheduled_at = %s
                          AND ps.status = 'em_formacao'
                          AND ps.checkin_opens_at > %s
                          AND (SELECT COUNT(*) FROM slot_members sm
                                WHERE sm.slot_id = ps.slot_id
                                  AND sm.participation_status != 'desistencia_previa') < ps.max_members
                        ORDER BY ps.scheduled_at ASC
                        LIMIT 1
                        FOR UPDATE SKIP LOCKED
                        """,
                        (str(venue.place_id), turno, scheduled_at, now),
                    )
                    open_slot = cur.fetchone()
                    if open_slot:
                        slot_id = str(open_slot["slot_id"])
                    else:
                        slot_id = str(uuid.uuid4())
                        interests = list(
                            dict.fromkeys([*(member_state.get("interests") or []), venue.kind, venue.vibe])
                        )[:4]
                        osm_type, osm_id = None, None
                        if "/" in venue.osm_label:
                            osm_type_raw, osm_id_raw = venue.osm_label.split()[-1].split("/", 1)
                            osm_type = osm_type_raw
                            osm_id = int(osm_id_raw) if osm_id_raw.isdigit() else None
                        cur.execute(
                            """
                            INSERT INTO pairing_slots (
                                slot_id, place_id, osm_type, osm_id, activity, turno,
                                scheduled_at, checkin_opens_at, checkin_closes_at,
                                status, min_quorum, max_members, group_interests, icebreakers, venue_snapshot
                            )
                            VALUES (%s::uuid, %s, %s, %s, %s, %s, %s, %s, %s,
                                    'em_formacao', 3, 8, %s, %s, %s)
                            """,
                            (
                                slot_id,
                                str(venue.place_id),
                                osm_type,
                                osm_id,
                                activity.strip(),
                                turno,
                                scheduled_at,
                                scheduled_at - timedelta(minutes=60),
                                scheduled_at - timedelta(minutes=30),
                                Jsonb(interests),
                                Jsonb([]),  # a pauta do grupo é gerada na liberação (30 min antes)
                                Jsonb(venue.model_dump(by_alias=True)),
                            ),
                        )

                    # Volta ao slot após Desistência Prévia: participação recomeça do zero.
                    cur.execute(
                        """
                        INSERT INTO slot_members (slot_id, member_id, participation_status)
                        VALUES (%s::uuid, %s::uuid, 'alocado')
                        ON CONFLICT (slot_id, member_id) DO UPDATE
                        SET participation_status = 'alocado',
                            checked_in = FALSE,
                            checked_in_at = NULL,
                            cancelled_early_at = NULL
                        """,
                        (slot_id, member_id),
                    )

                slot_row, member_row = self._membership(cur, slot_id, member_id)
                slot_row["slot_members_count"], slot_row["confirmed_checkin_count"] = self._slot_counts(cur, slot_id)
            conn.commit()

        return self._assemble_meeting(slot_row, member_row, None)

    def confirm_checkin(
        self,
        member_id: str,
        meeting_id: str,
        coordinates: Optional[CoordinatesSchema] = None,
    ) -> ScheduledMeetingSchema:
        now = datetime.now(timezone.utc)
        with get_connection() as conn:
            with conn.cursor() as cur:
                slot, member_row = self._membership(cur, meeting_id, member_id)
                if member_row["participation_status"] not in _ACTIVE_PARTICIPATION:
                    raise MeetingNotFoundError(f"Encontro '{meeting_id}' não encontrado.")
                cur.execute(
                    """
                    UPDATE slot_members
                    SET participation_status = 'confirmado_checkin',
                        checked_in = TRUE,
                        checked_in_at = %s,
                        checkin_latitude = COALESCE(%s, checkin_latitude),
                        checkin_longitude = COALESCE(%s, checkin_longitude)
                    WHERE slot_id = %s::uuid AND member_id = %s::uuid
                    RETURNING *
                    """,
                    (
                        now,
                        coordinates.latitude if coordinates else None,
                        coordinates.longitude if coordinates else None,
                        meeting_id,
                        member_id,
                    ),
                )
                member_row = dict(cur.fetchone())
                slot["slot_members_count"], slot["confirmed_checkin_count"] = self._slot_counts(cur, meeting_id)
            conn.commit()

        return self._assemble_meeting(slot, member_row, None)

    def cancel_early(self, member_id: str, meeting_id: str) -> ScheduledMeetingSchema:
        now = datetime.now(timezone.utc)
        with get_connection() as conn:
            with conn.cursor() as cur:
                slot, _ = self._membership(cur, meeting_id, member_id)
                cur.execute(
                    """
                    UPDATE slot_members
                    SET participation_status = 'desistencia_previa',
                        checked_in = FALSE,
                        cancelled_early_at = %s
                    WHERE slot_id = %s::uuid AND member_id = %s::uuid
                    RETURNING *
                    """,
                    (now, meeting_id, member_id),
                )
                member_row = dict(cur.fetchone())
                slot["slot_members_count"], slot["confirmed_checkin_count"] = self._slot_counts(cur, meeting_id)
            conn.commit()

        # A desistência é do Membro: o slot segue para os outros (o status "cancelado" é a visão dele).
        return self._assemble_meeting(slot, member_row, None)

    def submit_feedback(
        self,
        member_id: str,
        meeting_id: str,
        payload: FeedbackRequest,
    ) -> FeedbackResponse:
        with get_connection() as conn:
            with conn.cursor() as cur:
                slot, member_row = self._membership(cur, meeting_id, member_id)
                if member_row["participation_status"] == "desistencia_previa":
                    raise MeetingNotFoundError(f"Encontro '{meeting_id}' não encontrado.")

                feedback_id = str(uuid.uuid4())
                cur.execute(
                    """
                    INSERT INTO meeting_feedbacks (
                        feedback_id, slot_id, member_id, place_id, osm_type, osm_id,
                        satisfaction, safety, attended_count, incident, comment, meet_again
                    )
                    VALUES (%s::uuid, %s::uuid, %s::uuid, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (slot_id, member_id) DO UPDATE
                    SET satisfaction = EXCLUDED.satisfaction,
                        safety = EXCLUDED.safety,
                        attended_count = EXCLUDED.attended_count,
                        incident = EXCLUDED.incident,
                        comment = EXCLUDED.comment,
                        meet_again = EXCLUDED.meet_again
                    RETURNING *
                    """,
                    (
                        feedback_id,
                        meeting_id,
                        member_id,
                        slot["place_id"],
                        slot.get("osm_type"),
                        slot.get("osm_id"),
                        payload.satisfaction,
                        payload.safety,
                        payload.attended_count,
                        payload.incident,
                        payload.comment,
                        payload.meet_again,
                    ),
                )
                fb_row = dict(cur.fetchone())

                cur.execute(
                    "UPDATE pairing_slots SET status = 'concluido', updated_at = NOW() WHERE slot_id = %s::uuid RETURNING *",
                    (meeting_id,),
                )
                slot_dict = dict(cur.fetchone())
                slot_dict["slot_members_count"], slot_dict["confirmed_checkin_count"] = self._slot_counts(cur, meeting_id)

                updated_app_rating: Optional[float] = None
                try:
                    pid_int = int(slot["place_id"])
                    cur.execute(
                        "SELECT AVG(satisfaction::float) AS avg_sat FROM meeting_feedbacks WHERE place_id = %s",
                        (str(pid_int),),
                    )
                    avg_row = cur.fetchone()
                    if avg_row and avg_row.get("avg_sat") is not None:
                        updated_app_rating = round(float(avg_row["avg_sat"]), 2)
                        cur.execute(
                            "UPDATE places SET nota_app = %s WHERE place_id = %s",
                            (updated_app_rating, pid_int),
                        )
                except ValueError:
                    pass
            conn.commit()

        member_state = self.get_member_state(member_id)
        meeting_schema = self._assemble_meeting(slot_dict, member_row, fb_row)
        return FeedbackResponse(
            message="Avaliação registrada com sucesso.",
            meeting=meeting_schema,
            updatedAppRating=updated_app_rating,
            commitmentPoints=int(member_state.get("commitment_points", 100)),
            accountStatus=member_state.get("account_status", "ativo"),
        )


class InMemoryMeetingRepository:
    """Repositório em memória para testes unitários rápidos (mesmas regras de acesso e pareamento)."""

    def __init__(self, member_repo: Optional[Any] = None, known_place_ids: Optional[set] = None,
                 gerador_pauta: Optional[GeradorPauta] = None, relogio: Optional[Any] = None) -> None:
        self._member_repo = member_repo
        self._gerador_pauta = gerador_pauta or (lambda gostos, atividade, lugar: _gerar_pauta([g for g, _ in gostos]))
        self._relogio = relogio or (lambda: datetime.now(timezone.utc))
        self.pautas: Dict[str, List[str]] = {}
        # None = qualquer place_id conta como verificado (testes que não simulam o catálogo).
        self._known_place_ids = known_place_ids
        self.meetings: Dict[str, ScheduledMeetingSchema] = {}
        self.participants: Dict[str, Dict[str, str]] = {}  # meeting_id -> {member_id: participation_status}
        self.slot_keys: Dict[str, Tuple[str, str, datetime]] = {}  # meeting_id -> (place_id, turno, início)
        self.feedbacks: List[Dict[str, Any]] = []

    def _member_profile(self, member_id: str) -> Dict[str, Any]:
        if self._member_repo is not None:
            row = self._member_repo.get_by_id(member_id)
            if row:
                return row
        return {
            "interests": ["Cafés & conversas", "Livros & leitura"],
            "commitment_points": 100,
            "no_show_count": 0,
            "account_status": "ativo",
        }

    def _counts(self, meeting_id: str) -> Tuple[int, int]:
        parts = self.participants.get(meeting_id, {})
        active = sum(1 for s in parts.values() if s != "desistencia_previa")
        checked = sum(1 for s in parts.values() if s == "confirmado_checkin")
        return max(1, active), checked

    def _require_member(self, meeting_id: str, member_id: str) -> ScheduledMeetingSchema:
        current = self.meetings.get(meeting_id)
        if not current or member_id not in self.participants.get(meeting_id, {}):
            raise MeetingNotFoundError(f"Encontro '{meeting_id}' não encontrado.")
        return current

    def _view(self, meeting_id: str, member_id: str, **update: Any) -> ScheduledMeetingSchema:
        active, checked = self._counts(meeting_id)
        status = self.participants[meeting_id][member_id]
        base = self.meetings[meeting_id].model_copy(
            update={"slot_members_count": active, "confirmed_checkin_count": checked, **update}
        )
        self.meetings[meeting_id] = base
        visto = base.model_copy(
            update={
                "checked_in": status == "confirmado_checkin",
                **({"status": "cancelado"} if status == "desistencia_previa" else {}),
            }
        )
        inicio = self.slot_keys[meeting_id][2]
        pauta = None
        if _pauta_visivel(visto.status, inicio, self._relogio()):
            if meeting_id not in self.pautas:
                ativos = [m for m, s in self.participants[meeting_id].items() if s != "desistencia_previa"]
                gostos = gostos_do_grupo(self._member_profile(m).get("interests") or [] for m in ativos)
                self.pautas[meeting_id] = self._gerador_pauta(gostos, base.activity, base.venue.name)[:3]
            pauta = self.pautas[meeting_id]
        return _com_pauta(visto, inicio, pauta)

    def list_meetings(self, member_id: str) -> List[ScheduledMeetingSchema]:
        return [self._view(mid, member_id) for mid, parts in self.participants.items() if member_id in parts]

    def join_slot(
        self,
        member_id: str,
        place_id: str,
        activity: str,
        venue_hint: Optional[VerifiedVenueSchema] = None,
    ) -> ScheduledMeetingSchema:
        prof = self._member_profile(member_id)
        if _suspension_active(prof):
            raise AccountSuspendedError("Conta temporariamente suspensa por No-Show.")
        if self._known_place_ids is not None and str(place_id) not in self._known_place_ids:
            raise VenueNotVerifiedError(f"Local '{place_id}' não está no catálogo de Locais Verificados.")

        hint = venue_hint if venue_hint is not None and venue_hint.place_id == str(place_id) else None
        turno, inicio = horario_do_slot(hint or _fallback_venue(place_id, activity), datetime.now(timezone.utc))
        chave = (str(place_id), turno, inicio)
        for mid, meeting in self.meetings.items():
            parts = self.participants[mid]
            if self.slot_keys.get(mid) != chave or meeting.status != "em_formacao":
                continue
            if member_id in parts and parts[member_id] != "desistencia_previa":
                return self._view(mid, member_id)
            if self._counts(mid)[0] < 8 or member_id in parts:
                parts[member_id] = "alocado"
                return self._view(mid, member_id)

        db_venue = _fallback_venue(place_id, activity)
        venue = _verified_venue(db_venue, venue_hint)
        interests = list(dict.fromkeys([*(prof.get("interests") or []), venue.kind, venue.vibe]))[:4]
        meeting_id = str(uuid.uuid4())
        self.meetings[meeting_id] = ScheduledMeetingSchema(
            id=meeting_id,
            venue=venue,
            activity=activity.strip(),
            status="em_formacao",
            slotMembersCount=1,
            confirmedCheckinCount=0,
            checkedIn=False,
            groupInterests=interests,
        )
        self.participants[meeting_id] = {member_id: "alocado"}
        self.slot_keys[meeting_id] = chave
        return self._view(meeting_id, member_id)

    def confirm_checkin(
        self,
        member_id: str,
        meeting_id: str,
        coordinates: Optional[CoordinatesSchema] = None,
    ) -> ScheduledMeetingSchema:
        self._require_member(meeting_id, member_id)
        if self.participants[meeting_id][member_id] not in _ACTIVE_PARTICIPATION:
            raise MeetingNotFoundError(f"Encontro '{meeting_id}' não encontrado.")
        self.participants[meeting_id][member_id] = "confirmado_checkin"
        return self._view(meeting_id, member_id)

    def cancel_early(self, member_id: str, meeting_id: str) -> ScheduledMeetingSchema:
        self._require_member(meeting_id, member_id)
        self.participants[meeting_id][member_id] = "desistencia_previa"
        return self._view(meeting_id, member_id)

    def submit_feedback(
        self,
        member_id: str,
        meeting_id: str,
        payload: FeedbackRequest,
    ) -> FeedbackResponse:
        current = self._require_member(meeting_id, member_id)
        if self.participants[meeting_id][member_id] == "desistencia_previa":
            raise MeetingNotFoundError(f"Encontro '{meeting_id}' não encontrado.")
        self.feedbacks.append({"meeting_id": meeting_id, "member_id": member_id, **payload.model_dump()})
        updated = self._view(
            meeting_id,
            member_id,
            status="concluido",
            satisfaction=payload.satisfaction,
            safety=payload.safety,
            safety_incident=payload.incident,
        )
        prof = self._member_profile(member_id)
        new_app = round((float(current.venue.app_rating) * 0.7) + (float(payload.satisfaction) * 0.3), 2)
        return FeedbackResponse(
            message="Avaliação registrada com sucesso.",
            meeting=updated,
            updatedAppRating=new_app,
            commitmentPoints=int(prof.get("commitment_points", 100)),
            accountStatus=prof.get("account_status", "ativo"),
        )


_default_meeting_repo = PostgresMeetingRepository()


def get_meeting_repository() -> MeetingRepository:
    return _default_meeting_repo
