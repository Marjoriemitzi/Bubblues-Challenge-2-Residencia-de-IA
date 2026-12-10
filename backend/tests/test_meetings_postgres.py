"""Encontros no PostgreSQL real: pareamento em slots, acesso só de quem participa e catálogo verificado.

Pulado sem banco. Cria locais e Membros próprios e apaga tudo no fim.
"""

from __future__ import annotations

import uuid
from datetime import timedelta, timezone

import psycopg
import pytest

from backend.app.db import get_connection
from backend.app.schemas.meetings import FeedbackRequest
from backend.app.services.meeting_service import (
    MeetingNotFoundError,
    PostgresMeetingRepository,
    VenueNotVerifiedError,
)
from backend.app.services.member_repository import PostgresMemberRepository

BRT = timezone(timedelta(hours=-3))
MESES = ("JAN", "FEV", "MAR", "ABR", "MAI", "JUN", "JUL", "AGO", "SET", "OUT", "NOV", "DEZ")


@pytest.fixture
def db():
    try:
        with get_connection(autocommit=True) as conn:
            conn.execute("SELECT 1 FROM places LIMIT 1")
            conn.execute("SELECT 1 FROM pairing_slots LIMIT 1")
    except (psycopg.Error, RuntimeError) as err:
        pytest.skip(f"PostgreSQL indisponível neste ambiente: {err}")

    tag = uuid.uuid4().hex[:8]
    place_ids = []
    with get_connection(autocommit=True) as conn:
        for nome in (f"Café Teste {tag}", f"Parque Teste {tag}"):
            row = conn.execute(
                """
                INSERT INTO places (nome, categoria, latitude, longitude, geom, osm_id, osm_type,
                                    osm_ids_origem, quantidade_origens, tags)
                VALUES (%s, 'cafe', -15.81, -47.90, ST_SetSRID(ST_MakePoint(-47.90, -15.81), 4326),
                        %s, 'node', '[]'::jsonb, 1, '{"wheelchair": "no"}'::jsonb)
                RETURNING place_id
                """,
                (nome, int(uuid.uuid4().int % 10**9)),
            ).fetchone()
            place_ids.append(str(row["place_id"]))

    members_repo = PostgresMemberRepository()
    members = [
        str(
            members_repo.create_member(
                name=f"Membro {i}", email=f"m{i}-{tag}@teste.bubbles", password_hash="x"
            )["member_id"]
        )
        for i in range(10)
    ]
    yield PostgresMeetingRepository(), place_ids, members

    with get_connection(autocommit=True) as conn:
        conn.execute("DELETE FROM pairing_slots WHERE place_id = ANY(%s)", (place_ids,))
        conn.execute("DELETE FROM meeting_feedbacks WHERE place_id = ANY(%s)", (place_ids,))
        conn.execute("DELETE FROM members WHERE member_id = ANY(%s::uuid[])", (members,))
        conn.execute("DELETE FROM places WHERE place_id = ANY(%s::bigint[])", (place_ids,))


def test_tres_membros_no_mesmo_local_formam_um_slot(db):
    repo, (cafe, parque), m = db
    s = [repo.join_slot(m[i], cafe, "café") for i in range(3)]
    assert s[0].id == s[1].id == s[2].id
    assert s[2].slot_members_count == 3

    again = repo.join_slot(m[0], cafe, "café")
    assert again.id == s[0].id and again.slot_members_count == 3

    assert repo.join_slot(m[0], parque, "caminhada").id != s[0].id


def test_slot_lotado_abre_outro(db):
    repo, (cafe, _), m = db
    ids = {repo.join_slot(m[i], cafe, "café").id for i in range(8)}
    assert len(ids) == 1
    nono = repo.join_slot(m[8], cafe, "café")
    assert nono.id not in ids
    assert nono.slot_members_count == 1


def test_quem_nao_participa_nao_mexe_no_slot(db):
    repo, (cafe, _), m = db
    meeting = repo.join_slot(m[0], cafe, "café")
    fb = FeedbackRequest(satisfaction=1, safety=1, attendedCount=1)
    with pytest.raises(MeetingNotFoundError):
        repo.confirm_checkin(m[9], meeting.id)
    with pytest.raises(MeetingNotFoundError):
        repo.cancel_early(m[9], meeting.id)
    with pytest.raises(MeetingNotFoundError):
        repo.submit_feedback(m[9], meeting.id, fb)
    with pytest.raises(MeetingNotFoundError):
        repo.confirm_checkin(m[0], "nao-e-uuid")
    assert repo.list_meetings(m[9]) == []


def test_local_fora_do_catalogo_e_recusado(db):
    repo, _, m = db
    with pytest.raises(VenueNotVerifiedError):
        repo.join_slot(m[0], "999999999", "café")


def test_checkin_desistencia_e_volta(db):
    repo, (cafe, _), m = db
    meeting = repo.join_slot(m[0], cafe, "café")
    repo.join_slot(m[1], cafe, "café")

    chk = repo.confirm_checkin(m[0], meeting.id)
    assert chk.checked_in and chk.confirmed_checkin_count == 1 and chk.slot_members_count == 2

    canc = repo.cancel_early(m[0], meeting.id)
    assert canc.status == "cancelado" and canc.slot_members_count == 1 and canc.confirmed_checkin_count == 0
    with pytest.raises(MeetingNotFoundError):
        repo.confirm_checkin(m[0], meeting.id)  # desistiu: precisa entrar de novo

    volta = repo.join_slot(m[0], cafe, "café")
    assert volta.id == meeting.id and volta.slot_members_count == 2 and not volta.checked_in

    listed = {x.id: x for x in repo.list_meetings(m[1])}
    assert listed[meeting.id].slot_members_count == 2


def test_feedback_de_participante_atualiza_nota_do_local(db):
    repo, (cafe, _), m = db
    meeting = repo.join_slot(m[0], cafe, "café")
    out = repo.submit_feedback(m[0], meeting.id, FeedbackRequest(satisfaction=4, safety=5, attendedCount=3))
    assert out.updated_app_rating == 4.0
    assert out.meeting.satisfaction == 4
    with get_connection(autocommit=True) as conn:
        nota = conn.execute("SELECT nota_app FROM places WHERE place_id = %s", (int(cafe),)).fetchone()["nota_app"]
    assert float(nota) == 4.0


def test_slot_separa_dia_e_turno_do_mesmo_local(db):
    repo, (cafe, _), m = db
    base = repo.lookup_venue_from_db(cafe)
    manha = base.model_copy(update={"hours_range": "09:30 — 11:30"})
    noite = base.model_copy(update={"hours_range": "18:30 — 20:30"})

    a = repo.join_slot(m[0], cafe, "café", venue_hint=manha)
    b = repo.join_slot(m[1], cafe, "café", venue_hint=manha)
    c = repo.join_slot(m[2], cafe, "café", venue_hint=noite)
    assert a.id == b.id and b.slot_members_count == 2
    assert c.id != a.id and c.slot_members_count == 1

    with get_connection(autocommit=True) as conn:
        turnos = conn.execute(
            "SELECT slot_id::text AS id, turno, scheduled_at FROM pairing_slots WHERE place_id = %s", (cafe,)
        ).fetchall()
    por_id = {t["id"]: t for t in turnos}
    assert por_id[a.id]["turno"] == "manha" and por_id[c.id]["turno"] == "noite"
    assert por_id[a.id]["scheduled_at"] < por_id[c.id]["scheduled_at"]


def test_slots_abertos_conta_quem_entrou_pelo_card_da_busca(db):
    """A busca acha, com a chave do pedido, o slot em que Membros entraram pelo card (mesmo dia e turno)."""
    from backend.app.services.orchestrator_adapter import slot_do_pedido
    from backend.app.services.slots_abertos import PostgresSlotsAbertos

    repo, (cafe, parque), m = db
    slots = PostgresSlotsAbertos()
    base = repo.lookup_venue_from_db(cafe)
    turno, inicio = slot_do_pedido("Sábado à tarde")
    sabado = base.model_copy(update={"hours_range": "15:00 — 17:00", "date_day": f"{inicio.astimezone(BRT).day:02d}",
                                     "date_month": MESES[inicio.astimezone(BRT).month - 1]})
    assert slots.contar([cafe, parque], turno, inicio) == {}

    a = repo.join_slot(m[0], cafe, "café", venue_hint=sabado)
    repo.join_slot(m[1], cafe, "café", venue_hint=sabado)
    repo.join_slot(m[2], cafe, "café", venue_hint=sabado.model_copy(update={"hours_range": "09:30 — 11:30"}))
    assert slots.contar([cafe, parque], turno, inicio) == {cafe: 2}
    assert slots.contar([cafe], "manha", inicio) == {}  # mesmo local, outro horário: outra chave

    repo.cancel_early(m[1], a.id)  # desistência não conta
    assert slots.contar([cafe], turno, inicio) == {cafe: 1}
    repo.cancel_early(m[0], a.id)  # slot vazio não atrai ninguém
    assert slots.contar([cafe], turno, inicio) == {}


def test_slots_abertos_ignora_slot_lotado(db):
    from backend.app.services.orchestrator_adapter import slot_do_pedido
    from backend.app.services.slots_abertos import PostgresSlotsAbertos

    repo, (cafe, _), m = db
    turno, inicio = slot_do_pedido("Sábado à tarde")
    sabado = repo.lookup_venue_from_db(cafe).model_copy(update={
        "hours_range": "15:00 — 17:00", "date_day": f"{inicio.astimezone(BRT).day:02d}",
        "date_month": MESES[inicio.astimezone(BRT).month - 1]})
    for i in range(8):
        repo.join_slot(m[i], cafe, "café", venue_hint=sabado)
    assert PostgresSlotsAbertos().contar([cafe], turno, inicio) == {}  # lotado: não aceita mais ninguém
    repo.join_slot(m[8], cafe, "café", venue_hint=sabado)  # abre outro slot, com 1 pessoa
    assert PostgresSlotsAbertos().contar([cafe], turno, inicio) == {cafe: 1}


def test_pauta_do_grupo_so_e_liberada_30_min_antes_e_usa_os_gostos_de_quem_esta_no_grupo(db):
    _, (cafe, _parque), m = db
    from backend.app.services.pauta_grupo import PAUTA_BLOQUEADA  # noqa: PLC0415

    gostos = {0: ["Cafés & conversas", "Jogos de tabuleiro"], 1: ["Cafés & conversas", "Livros & leitura"],
              2: ["Cafés & conversas", "Jogos de tabuleiro"], 3: ["Trilhas"]}
    with get_connection(autocommit=True) as conn:
        for i, g in gostos.items():
            conn.execute("UPDATE members SET interests = %s::jsonb WHERE member_id = %s::uuid",
                         (__import__("json").dumps(g), m[i]))

    chamadas = []

    def gerador(g, atividade, lugar):
        chamadas.append((g, atividade, lugar))
        return ["Pergunta A?", "Pergunta B?", "Pergunta C?"]

    agora = {"t": None}
    from datetime import datetime  # noqa: PLC0415
    repo = PostgresMeetingRepository(gerador_pauta=gerador, relogio=lambda: agora["t"] or datetime.now(timezone.utc))
    slot = [repo.join_slot(m[i], cafe, "café") for i in range(4)][-1]
    repo.cancel_early(m[3], slot.id)  # desistiu: os gostos dele não entram

    # Antes da liberação: nada da pauta, nem no banco, nem pelo venue
    antes = repo.list_meetings(m[0])[0]
    assert antes.icebreakers == [] and tuple(antes.venue.icebreakers) == PAUTA_BLOQUEADA
    with get_connection(autocommit=True) as conn:
        row = conn.execute("SELECT scheduled_at, icebreakers FROM pairing_slots WHERE slot_id = %s::uuid",
                           (slot.id,)).fetchone()
    assert row["icebreakers"] == [] and not chamadas
    assert antes.icebreakers_release_at == row["scheduled_at"] - timedelta(minutes=30)

    # 30 min antes: gerada uma vez, com os gostos do grupo, e a mesma para todos
    agora["t"] = row["scheduled_at"] - timedelta(minutes=30)
    a = repo.list_meetings(m[0])[0]
    b = repo.list_meetings(m[1])[0]
    assert a.icebreakers == b.icebreakers == ["Pergunta A?", "Pergunta B?", "Pergunta C?"]
    assert list(a.venue.icebreakers) == a.icebreakers
    assert len(chamadas) == 1
    g, atividade, lugar = chamadas[0]
    assert g[0] == ("Cafés & conversas", 3) and ("Jogos de tabuleiro", 2) in g and all(x != "Trilhas" for x, _ in g)
    assert atividade == "café" and lugar.startswith("Café Teste")

    # Quem desistiu não vê a pauta
    assert repo.list_meetings(m[3])[0].icebreakers == []
