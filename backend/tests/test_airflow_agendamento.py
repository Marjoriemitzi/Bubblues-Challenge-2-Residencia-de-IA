"""Testes unitários das tarefas da DAG de agendamento do Apache Airflow."""

from __future__ import annotations

import importlib.util
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List

DAG_FILE = Path(__file__).resolve().parents[2] / "airflow" / "dags" / "bubbles_agendamento_encontros.py"


def _load_dag_module():
    spec = importlib.util.spec_from_file_location("bubbles_agendamento_encontros", DAG_FILE)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["bubbles_agendamento_encontros"] = mod
    spec.loader.exec_module(mod)
    return mod


class _FakeCursor:
    def __init__(self, db: Dict[str, Any]):
        self.db = db
        self._last_rows: List[Dict[str, Any]] = []

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def execute(self, sql: str, params=()):
        q = " ".join(sql.split()).lower()
        if "from pairing_slots" in q and "reminder_24h_sent = false" in q:
            horizon = params[0]
            self._last_rows = [
                s for s in self.db["slots"]
                if not s["reminder_24h_sent"] and s["scheduled_at"] <= horizon
            ]
        elif "from pairing_slots" in q and "checkin_closes_at <= %s" in q:
            ref_now = params[0]
            self._last_rows = [
                s for s in self.db["slots"]
                if s["quorum_evaluated_at"] is None and s["checkin_closes_at"] <= ref_now
            ]
        elif "count(*) as confirmed_total" in q:
            slot_id = params[0]
            cnt = sum(
                1 for sm in self.db["slot_members"]
                if sm["slot_id"] == slot_id and sm["checked_in"] and sm["participation_status"] != "desistencia_previa"
            )
            self._last_rows = [{"confirmed_total": cnt}]
        elif "select member_id from slot_members" in q:
            slot_id = params[0]
            self._last_rows = [
                {"member_id": sm["member_id"]}
                for sm in self.db["slot_members"]
                if sm["slot_id"] == slot_id and sm["participation_status"] != "desistencia_previa"
            ]
        elif "select expo_push_token" in q:
            mid = params[0]
            self._last_rows = [
                {"expo_push_token": d["expo_push_token"]}
                for d in self.db["device_tokens"]
                if d["member_id"] == mid and d["active"]
            ]
        elif "insert into notifications" in q:
            self.db["notifications"].append(params)
        elif "update pairing_slots set reminder_24h_sent = true" in q:
            ref_now, slot_id = params
            for s in self.db["slots"]:
                if s["slot_id"] == slot_id:
                    s["reminder_24h_sent"] = True
                    s["updated_at"] = ref_now
        elif "update pairing_slots set status = 'cancelado_quorum'" in q:
            ref_now, _, slot_id = params
            for s in self.db["slots"]:
                if s["slot_id"] == slot_id:
                    s["status"] = "cancelado_quorum"
                    s["quorum_evaluated_at"] = ref_now
        elif "update pairing_slots set status = 'confirmado'" in q:
            assert "icebreakers" not in q  # a pauta do grupo é da API (liberação 30 min antes)
            ref_now, _, slot_id = params
            for s in self.db["slots"]:
                if s["slot_id"] == slot_id:
                    s["status"] = "confirmado"
                    s["quorum_evaluated_at"] = ref_now

    def fetchall(self):
        return list(self._last_rows)

    def fetchone(self):
        return self._last_rows[0] if self._last_rows else None


class _FakeConn:
    def __init__(self, db: Dict[str, Any]):
        self.db = db

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def cursor(self):
        return _FakeCursor(self.db)

    def commit(self):
        return None


def test_quorum_cancela_abaixo_de_3_e_confirma_com_3_ou_mais():
    mod = _load_dag_module()
    now = datetime(2026, 12, 5, 17, 35, tzinfo=timezone.utc)

    slot_insuficiente = str(uuid.uuid4())
    slot_quorum_ok = str(uuid.uuid4())
    m1, m2, m3 = str(uuid.uuid4()), str(uuid.uuid4()), str(uuid.uuid4())

    fake_db = {
        "slots": [
            {
                "slot_id": slot_insuficiente,
                "activity": "café tranquilo",
                "scheduled_at": now + timedelta(minutes=30),
                "checkin_closes_at": now - timedelta(minutes=5),
                "status": "em_formacao",
                "min_quorum": 3,
                "group_interests": ["café"],
                "venue_snapshot": {"name": "Ernesto Cafés"},
                "reminder_24h_sent": False,
                "quorum_evaluated_at": None,
            },
            {
                "slot_id": slot_quorum_ok,
                "activity": "leitura no parque",
                "scheduled_at": now + timedelta(minutes=30),
                "checkin_closes_at": now - timedelta(minutes=5),
                "status": "em_formacao",
                "min_quorum": 3,
                "group_interests": ["livros"],
                "venue_snapshot": {"name": "Parque da Cidade"},
                "reminder_24h_sent": False,
                "quorum_evaluated_at": None,
            },
        ],
        "slot_members": [
            {"slot_id": slot_insuficiente, "member_id": m1, "checked_in": True, "participation_status": "confirmado_checkin"},
            {"slot_id": slot_insuficiente, "member_id": m2, "checked_in": True, "participation_status": "confirmado_checkin"},
            {"slot_id": slot_quorum_ok, "member_id": m1, "checked_in": True, "participation_status": "confirmado_checkin"},
            {"slot_id": slot_quorum_ok, "member_id": m2, "checked_in": True, "participation_status": "confirmado_checkin"},
            {"slot_id": slot_quorum_ok, "member_id": m3, "checked_in": True, "participation_status": "confirmado_checkin"},
        ],
        "device_tokens": [],
        "notifications": [],
    }

    res = mod.run_evaluate_checkin_quorum(conn_factory=lambda: _FakeConn(fake_db), now=now)
    assert res["cancelled_quorum"] == 1
    assert res["confirmed"] == 1

    slots_by_id = {s["slot_id"]: s for s in fake_db["slots"]}
    assert slots_by_id[slot_insuficiente]["status"] == "cancelado_quorum"
    assert slots_by_id[slot_quorum_ok]["status"] == "confirmado"
