"""Pauta Quebra-Gelo do grupo: liberada só 30 min antes do encontro e feita com os gostos de quem está no grupo."""

from __future__ import annotations

from datetime import timedelta

from fastapi.testclient import TestClient

from backend.app.main import create_app
from backend.app.services.meeting_service import InMemoryMeetingRepository, get_meeting_repository
from backend.app.services.member_repository import InMemoryMemberRepository, get_member_repository
from backend.app.services.pauta_grupo import PAUTA_BLOQUEADA, gostos_do_grupo, liberada


def test_gostos_do_grupo_conta_sem_dizer_quem():
    g = gostos_do_grupo([["Cafés", "Jogos"], ["cafés", "Livros"], ["Jogos", "Cafés", "Cafés"], None])
    assert g == [("Cafés", 3), ("Jogos", 2), ("Livros", 1)]


class Relogio:
    def __init__(self):
        self.t = None

    def __call__(self):
        from datetime import datetime, timezone  # noqa: PLC0415
        return self.t or datetime.now(timezone.utc)


def _cliente(relogio, gerador):
    members = InMemoryMemberRepository()
    meetings = InMemoryMeetingRepository(member_repo=members, known_place_ids={"2723"},
                                         gerador_pauta=gerador, relogio=relogio)
    app = create_app()
    app.dependency_overrides[get_member_repository] = lambda: members
    app.dependency_overrides[get_meeting_repository] = lambda: meetings
    return TestClient(app), members, meetings


def _membro(c: TestClient, email: str, gostos: list[str]) -> dict:
    r = c.post("/api/auth/signup", json={"name": "Membro " + email.split("@")[0], "email": email, "password": "senha-123-segura"})
    assert r.status_code == 201, r.text
    h = {"Authorization": f"Bearer {r.json()['accessToken']}"}
    perfil = c.get("/api/profile", headers=h).json()
    r = c.put("/api/profile", headers=h, json={**perfil, "interests": gostos})
    assert r.status_code == 200, r.text
    return h


def test_api_esconde_a_pauta_ate_30_min_antes_e_depois_mostra_a_do_grupo():
    relogio, chamadas = Relogio(), []

    def gerador(gostos, atividade, lugar):
        chamadas.append(gostos)
        return ["Tópico 1?", "Tópico 2?", "Tópico 3?"]

    c, _, meetings = _cliente(relogio, gerador)
    with c:
        hs = [_membro(c, f"m{i}@bubbles.df.br", g) for i, g in
              enumerate([["Cafés & conversas", "Jogos de tabuleiro"], ["Cafés & conversas"], ["Livros & leitura"]])]
        for h in hs:
            r = c.post("/api/meetings/slots", headers=h, json={"placeId": "2723", "activity": "café"})
            assert r.status_code == 201, r.text
        corpo = r.json()
        assert corpo["icebreakers"] == [] and tuple(corpo["venue"]["icebreakers"]) == PAUTA_BLOQUEADA
        assert corpo["icebreakersReleaseAt"] and not chamadas

        inicio = next(iter(meetings.slot_keys.values()))[2]
        relogio.t = inicio - timedelta(minutes=31)
        assert c.get("/api/meetings", headers=hs[0]).json()[0]["icebreakers"] == []

        relogio.t = inicio - timedelta(minutes=30)
        vistos = [c.get("/api/meetings", headers=h).json()[0] for h in hs]
        assert all(v["icebreakers"] == ["Tópico 1?", "Tópico 2?", "Tópico 3?"] for v in vistos)
        assert vistos[0]["venue"]["icebreakers"] == vistos[0]["icebreakers"]
        assert chamadas == [[("Cafés & conversas", 2), ("Jogos de tabuleiro", 1), ("Livros & leitura", 1)]]


def test_liberada_exatamente_30_min_antes():
    from datetime import datetime, timezone  # noqa: PLC0415
    inicio = datetime(2026, 12, 12, 18, tzinfo=timezone.utc)
    assert not liberada(inicio, inicio - timedelta(minutes=30, seconds=1))
    assert liberada(inicio, inicio - timedelta(minutes=30))
