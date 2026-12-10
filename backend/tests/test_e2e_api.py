"""Testes E2E de fluxo completo da API, CORS, RNF02 (LGPD) e tarefas adicionais do Airflow."""

from __future__ import annotations

import importlib.util
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List

from fastapi.testclient import TestClient

from backend.app.main import create_app
from backend.app.schemas.discovery import ScoreDecompositionSchema, VerifiedVenueSchema
from backend.app.services.meeting_service import InMemoryMeetingRepository, get_meeting_repository
from backend.app.services.member_repository import InMemoryMemberRepository, get_member_repository
from backend.app.services.orchestrator_adapter import DiscoveryService, get_discovery_service

AGENDAMENTO_DAG_FILE = Path(__file__).resolve().parents[2] / "airflow" / "dags" / "bubbles_agendamento_encontros.py"


def _load_agendamento_mod():
    spec = importlib.util.spec_from_file_location("bubbles_agendamento_encontros", AGENDAMENTO_DAG_FILE)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["bubbles_agendamento_encontros"] = mod
    spec.loader.exec_module(mod)
    return mod


def test_jornada_completa_e2e_do_membro_ate_feedback():
    member_repo = InMemoryMemberRepository()
    meeting_repo = InMemoryMeetingRepository(member_repo=member_repo)

    venue = VerifiedVenueSchema(
        placeId="2723",
        name="Saboretto Cafés Especiais",
        amenity="cafe",
        kind="Cafeteria",
        region="Asa Sul",
        address="CLSW 300B, Brasília - DF",
        distanceKm=1.8,
        distanceLabel="1.8 km de distância",
        time="Sábado à tarde · 15:00 — 17:00",
        dateDay="05",
        dateMonth="DEZ",
        dateWeekday="SÁB",
        hoursRange="15:00 — 17:00",
        openUntil="20:00",
        rating="4.8",
        googleRating=4.7,
        appRating=4.9,
        groupSize=4,
        tone="orange",
        tag="Alinhamento ótimo",
        vibe="tranquilo",
        noiseLevel="baixo",
        wheelchair="yes",
        isPublicVerified=True,
        osmUrl="https://www.openstreetmap.org/node/11913506269",
        osmLabel="OSM node/11913506269",
        matchReason="Local público verificado compatível com café tranquilo e acessibilidade.",
        icebreakers=("Tópico 1", "Tópico 2", "Tópico 3"),
        categories=["cafe"],
        scoreDecomposition=ScoreDecompositionSchema(
            vector=0.34,
            distance=0.20,
            reputation=0.14,
            compatibility=0.18,
            total=0.86,
        ),
    )

    class _E2EDiscovery(DiscoveryService):
        def recommend(self, intent, *, page_offset=0, coordinates=None, request_id=None):
            return [venue]

    app = create_app()
    app.dependency_overrides[get_member_repository] = lambda: member_repo
    app.dependency_overrides[get_discovery_service] = lambda: _E2EDiscovery(
        categories_loader=lambda: ["cafe", "park"]
    )
    app.dependency_overrides[get_meeting_repository] = lambda: meeting_repo

    with TestClient(app) as client:
        r_auth = client.post(
            "/api/auth/signup",
            json={
                "name": "Mariana Lima",
                "email": "mariana@bubbles.df.br",
                "password": "senha-forte-mariana",
                "birthdate": "1999-08-20",
            },
        )
        assert r_auth.status_code == 201
        headers = {"Authorization": f"Bearer {r_auth.json()['accessToken']}"}

        r_prof = client.put(
            "/api/profile",
            headers=headers,
            json={
                "region": "Asa Sul",
                "wheelchairRequired": True,
                "noiseTolerance": "baixo",
                "interests": ["Cafés & conversas", "Livros & leitura", "Arte & cultura"],
            },
        )
        assert r_prof.status_code == 200
        profile = r_prof.json()

        r_intent = client.post(
            "/api/intent",
            json={"rawText": "Quero um café tranquilo na Asa Sul no sábado à tarde", "profile": profile},
        )
        assert r_intent.status_code == 200
        intent = r_intent.json()
        assert intent["status"] == "VALID"
        assert "rawText" not in intent
        assert "raw_query" not in intent

        r_rec = client.post(
            "/api/recommendations",
            json={"intent": intent, "pageOffset": 0},
        )
        assert r_rec.status_code == 200
        venues = r_rec.json()
        assert len(venues) == 1
        assert venues[0]["placeId"] == "2723"

        r_slot = client.post(
            "/api/meetings/slots",
            headers=headers,
            json={"placeId": venues[0]["placeId"], "activity": intent["activity"], "venue": venues[0]},
        )
        assert r_slot.status_code == 201
        meeting_id = r_slot.json()["id"]

        r_chk = client.post(f"/api/meetings/{meeting_id}/checkin", headers=headers, json={})
        assert r_chk.status_code == 200
        assert r_chk.json()["checkedIn"] is True

        r_fb = client.post(
            f"/api/meetings/{meeting_id}/feedback",
            headers=headers,
            json={"satisfaction": 5, "safety": 5, "attendedCount": 4, "incident": "nenhum", "meetAgain": True},
        )
        assert r_fb.status_code == 200
        assert r_fb.json()["meeting"]["status"] == "concluido"


def test_cors_preflight_para_web_e_mobile():
    with TestClient(create_app()) as client:
        r_web = client.options(
            "/api/intent",
            headers={
                "Origin": "http://localhost:5173",
                "Access-Control-Request-Method": "POST",
            },
        )
        assert r_web.status_code == 200
        assert r_web.headers.get("access-control-allow-origin") == "http://localhost:5173"

        r_mob = client.options(
            "/api/intent",
            headers={
                "Origin": "http://localhost:8081",
                "Access-Control-Request-Method": "POST",
            },
        )
        assert r_mob.status_code == 200
        assert r_mob.headers.get("access-control-allow-origin") == "http://localhost:8081"


def test_lembretes_e_apuracao_pos_encontro_na_dag():
    mod = _load_agendamento_mod()
    now = datetime(2026, 12, 5, 20, 0, tzinfo=timezone.utc)

    slot_future = str(uuid.uuid4())
    slot_past = str(uuid.uuid4())
    m_present = str(uuid.uuid4())
    m_withdrew = str(uuid.uuid4())
    m_small_group = str(uuid.uuid4())

    pushed: List[Dict[str, Any]] = []
    fake_db: Dict[str, Any] = {
        "slots": [
            {
                "slot_id": slot_future,
                "place_id": "2723",
                "activity": "café da manhã",
                "scheduled_at": now + timedelta(hours=1, minutes=50),
                "checkin_closes_at": now + timedelta(hours=1, minutes=20),
                "status": "confirmado",
                "reminder_24h_sent": True,
                "reminder_2h_sent": False,
                "reminder_60m_sent": False,
                "quorum_evaluated_at": now,
                "presence_audited_at": None,
                "venue_snapshot": {"name": "Ernesto Cafés"},
                "updated_at": None,
            },
            {
                "slot_id": slot_past,
                "place_id": "2723",
                "activity": "café concluído",
                "scheduled_at": now - timedelta(hours=3),
                "checkin_closes_at": now - timedelta(hours=3, minutes=30),
                "status": "confirmado",
                "reminder_24h_sent": True,
                "reminder_2h_sent": True,
                "reminder_60m_sent": True,
                "quorum_evaluated_at": now - timedelta(hours=3, minutes=30),
                "presence_audited_at": None,
                "venue_snapshot": {"name": "Ernesto Cafés"},
                "updated_at": None,
            },
        ],
        "slot_members": [
            {"slot_id": slot_future, "member_id": m_present, "checked_in": True, "participation_status": "confirmado_checkin"},
            {"slot_id": slot_past, "member_id": m_present, "checked_in": True, "participation_status": "confirmado_checkin"},
            {"slot_id": slot_past, "member_id": m_withdrew, "checked_in": False, "participation_status": "desistencia_previa"},
            {"slot_id": slot_past, "member_id": m_small_group, "checked_in": True, "participation_status": "confirmado_checkin"},
        ],
        "members": [
            {"member_id": m_present, "commitment_points": 95, "no_show_count": 0, "account_status": "ativo"},
            {"member_id": m_withdrew, "commitment_points": 100, "no_show_count": 0, "account_status": "ativo"},
            {"member_id": m_small_group, "commitment_points": 100, "no_show_count": 1, "account_status": "alerta"},
        ],
        "meeting_feedbacks": [
            {"slot_id": slot_past, "member_id": m_present, "attended_count": 4},
            # Relatou que só 2 pessoas apareceram: ele esteve lá, não pode levar No-Show (nem suspensão).
            {"slot_id": slot_past, "member_id": m_small_group, "attended_count": 2},
        ],
        "device_tokens": [
            {"member_id": m_present, "expo_push_token": "ExponentPushToken[abc123]", "active": True},
        ],
        "notifications": [],
    }

    class _E2ECursor:
        def __init__(self, db):
            self.db = db
            self._rows = []

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def execute(self, sql, params=()):
            q = " ".join(sql.split()).lower()
            if "from pairing_slots" in q and "reminder_2h_sent = false" in q:
                horizon = params[0]
                self._rows = [
                    s for s in self.db["slots"]
                    if not s["reminder_2h_sent"] and s["status"] in ("em_formacao", "confirmado") and s["scheduled_at"] <= horizon
                ]
            elif "from pairing_slots" in q and "reminder_24h_sent = false" in q:
                horizon = params[0]
                self._rows = [
                    s for s in self.db["slots"]
                    if not s["reminder_24h_sent"] and s["status"] in ("em_formacao", "confirmado") and s["scheduled_at"] <= horizon
                ]
            elif "from pairing_slots" in q and "reminder_60m_sent = false" in q:
                horizon = params[0]
                self._rows = [
                    s for s in self.db["slots"]
                    if not s["reminder_60m_sent"] and s["status"] in ("em_formacao", "confirmado") and s["scheduled_at"] <= horizon
                ]
            elif "select member_id from slot_members" in q:
                self._rows = [
                    {"member_id": sm["member_id"]}
                    for sm in self.db["slot_members"]
                    if sm["slot_id"] == params[0] and sm["participation_status"] != "desistencia_previa"
                ]
            elif "select expo_push_token from device_tokens" in q:
                self._rows = [
                    {"expo_push_token": d["expo_push_token"]}
                    for d in self.db["device_tokens"]
                    if d["member_id"] == params[0] and d["active"]
                ]
            elif "insert into notifications" in q:
                self.db["notifications"].append(params)
            elif "update pairing_slots set reminder_2h_sent = true" in q:
                for s in self.db["slots"]:
                    if s["slot_id"] == params[1]:
                        s["reminder_2h_sent"] = True
            elif "update pairing_slots set reminder_60m_sent = true" in q:
                for s in self.db["slots"]:
                    if s["slot_id"] == params[1]:
                        s["reminder_60m_sent"] = True
            elif "from pairing_slots where status = 'confirmado' and presence_audited_at is null" in q:
                cutoff = params[0]
                self._rows = [
                    s for s in self.db["slots"]
                    if s["status"] == "confirmado" and s["presence_audited_at"] is None and s["scheduled_at"] <= cutoff
                ]
            elif "from slot_members sm join members m" in q:
                sid = params[0]
                out = []
                for sm in self.db["slot_members"]:
                    if sm["slot_id"] == sid:
                        m = next(x for x in self.db["members"] if x["member_id"] == sm["member_id"])
                        mf = next((x for x in self.db["meeting_feedbacks"] if x["slot_id"] == sid and x["member_id"] == sm["member_id"]), None)
                        out.append({**sm, **m, "attended_count": mf["attended_count"] if mf else None})
                self._rows = out
            elif "update slot_members set participation_status = %s" in q:
                part_st, sid, mid = params
                for sm in self.db["slot_members"]:
                    if sm["slot_id"] == sid and sm["member_id"] == mid:
                        sm["participation_status"] = part_st
            elif "update members set commitment_points = %s" in q:
                pts, ns, acc_st, acc_st_case, until, _, mid = params
                for m in self.db["members"]:
                    if m["member_id"] == mid:
                        m["commitment_points"] = pts
                        m["no_show_count"] = ns
                        m["account_status"] = acc_st
                        m["suspended_until"] = until if acc_st_case == "suspenso_temporario" else None
            elif "update pairing_slots set status = 'concluido'" in q:
                for s in self.db["slots"]:
                    if s["slot_id"] == params[2]:
                        s["status"] = "concluido"
                        s["presence_audited_at"] = params[0]

        def fetchall(self):
            return list(self._rows)

        def fetchone(self):
            return self._rows[0] if self._rows else None

    class _E2EConn:
        def __init__(self, db):
            self.db = db

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def cursor(self):
            return _E2ECursor(self.db)

        def commit(self):
            return None

    rem_res = mod.run_dispatch_reminders(
        conn_factory=lambda: _E2EConn(fake_db),
        push_sender=lambda msgs: pushed.extend(msgs),
        now=now,
    )
    assert rem_res["reminder_2h"] == 1
    assert len(pushed) == 1
    assert pushed[0]["to"] == "ExponentPushToken[abc123]"

    aud_res = mod.run_audit_post_meetings(conn_factory=lambda: _E2EConn(fake_db), now=now)
    assert aud_res["audited_slots"] == 1

    small_group = next(m for m in fake_db["members"] if m["member_id"] == m_small_group)
    assert small_group["no_show_count"] == 1
    assert small_group["account_status"] == "ativo"
    assert small_group["suspended_until"] is None

    withdrew_member = next(m for m in fake_db["members"] if m["member_id"] == m_withdrew)
    assert withdrew_member["commitment_points"] == 100
    assert withdrew_member["no_show_count"] == 0
