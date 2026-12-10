"""Slot de Pareamento por local + dia + turno, a partir do card que o Membro escolheu."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from backend.app.services.meeting_service import (
    InMemoryMeetingRepository,
    _fallback_venue,
    horario_do_slot,
)

BRT = timezone(timedelta(hours=-3))
MESES = ("JAN", "FEV", "MAR", "ABR", "MAI", "JUN", "JUL", "AGO", "SET", "OUT", "NOV", "DEZ")
AGORA = datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc)  # quinta, 09:00 em Brasília


def card(dia: str, mes: str, faixa: str, place_id: str = "42"):
    return _fallback_venue(place_id, "café").model_copy(
        update={"date_day": dia, "date_month": mes, "hours_range": faixa}
    )


@pytest.mark.parametrize(
    "faixa, turno, hora",
    [("09:30 — 11:30", "manha", 9), ("15:00 — 17:00", "tarde", 15), ("18:30 — 20:30", "noite", 18), ("", "tarde", 15)],
)
def test_turno_e_hora_vem_da_faixa_do_card(faixa, turno, hora):
    t, inicio = horario_do_slot(card("12", "DEZ", faixa), AGORA)
    assert t == turno
    local = inicio.astimezone(BRT)
    assert (local.year, local.month, local.day, local.hour) == (2026, 12, 12, hora)


def test_virada_de_ano():
    _, inicio = horario_do_slot(card("03", "JAN", "15:00 — 17:00"), AGORA)
    assert inicio.astimezone(BRT).date().isoformat() == "2027-01-03"


@pytest.mark.parametrize("dia, mes", [("10", "DEZ"), ("xx", "DEZ"), ("12", "???"), ("20", "MAR")])
def test_card_no_passado_ilegivel_ou_distante_vira_daqui_a_2_dias(dia, mes):
    # 10/DEZ 09:30 já está a menos de 90 min de agora; março passa do horizonte de 31 dias
    turno, inicio = horario_do_slot(card(dia, mes, "09:30 — 11:30"), AGORA)
    assert turno == "manha"
    assert inicio.astimezone(BRT).date().isoformat() == "2026-12-12"


def test_mesmo_local_em_dias_ou_turnos_diferentes_forma_grupos_diferentes():
    repo = InMemoryMeetingRepository()
    alvo = datetime.now(BRT) + timedelta(days=3)
    dia, mes = f"{alvo.day:02d}", MESES[alvo.month - 1]
    manha = card(dia, mes, "09:30 — 11:30")
    noite = card(dia, mes, "18:30 — 20:30")

    a = repo.join_slot("m1", "42", "café", venue_hint=manha)
    b = repo.join_slot("m2", "42", "café", venue_hint=manha)
    c = repo.join_slot("m3", "42", "café", venue_hint=noite)
    assert a.id == b.id and b.slot_members_count == 2
    assert c.id != a.id
    assert repo.join_slot("m1", "42", "café", venue_hint=manha).id == a.id  # idempotente
