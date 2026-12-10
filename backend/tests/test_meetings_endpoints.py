"""Testes dos endpoints de Encontros, Check-in Final, Desistência Prévia e Feedback."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from backend.app.main import create_app
from backend.app.services.meeting_service import InMemoryMeetingRepository, get_meeting_repository
from backend.app.services.member_repository import InMemoryMemberRepository, get_member_repository

FEEDBACK = {"satisfaction": 5, "safety": 5, "attendedCount": 4, "incident": "nenhum", "meetAgain": True}


@pytest.fixture
def client():
    member_repo = InMemoryMemberRepository()
    meeting_repo = InMemoryMeetingRepository(member_repo=member_repo, known_place_ids={"2723", "101"})
    app = create_app()
    app.dependency_overrides[get_member_repository] = lambda: member_repo
    app.dependency_overrides[get_meeting_repository] = lambda: meeting_repo
    with TestClient(app) as test_client:
        yield test_client, member_repo, meeting_repo


def _signup(test_client: TestClient, email: str) -> tuple[str, dict]:
    r = test_client.post(
        "/api/auth/signup",
        json={"name": f"Membro {email.split('@')[0]}", "email": email, "password": "senha-123-segura"},
    )
    assert r.status_code == 201, r.text
    body = r.json()
    return body["memberId"], {"Authorization": f"Bearer {body['accessToken']}"}


def test_ciclo_completo_slot_checkin_e_feedback(client):
    test_client, _, _ = client
    _, h = _signup(test_client, "ana@bubbles.df.br")

    r_slot = test_client.post("/api/meetings/slots", headers=h, json={"placeId": "2723", "activity": "conversa e café"})
    assert r_slot.status_code == 201
    slot = r_slot.json()
    meeting_id = slot["id"]
    assert slot["slotMembersCount"] == 1  # contagem real: só ela por enquanto
    assert len(slot["venue"]["icebreakers"]) == 3

    r_checkin = test_client.post(
        f"/api/meetings/{meeting_id}/checkin",
        headers=h,
        json={"coordinates": {"latitude": -15.81, "longitude": -47.90}},
    )
    assert r_checkin.status_code == 200
    assert r_checkin.json()["checkedIn"] is True
    assert r_checkin.json()["confirmedCheckinCount"] == 1

    r_fb = test_client.post(f"/api/meetings/{meeting_id}/feedback", headers=h, json=FEEDBACK)
    assert r_fb.status_code == 200
    fb_data = r_fb.json()
    assert fb_data["meeting"]["status"] == "concluido"
    assert fb_data["meeting"]["satisfaction"] == 5
    assert fb_data["updatedAppRating"] is not None


def test_encontros_exigem_login(client):
    test_client, _, _ = client
    assert test_client.get("/api/meetings").status_code == 401
    assert test_client.post("/api/meetings/slots", json={"placeId": "2723", "activity": "café"}).status_code == 401


def test_membros_do_mesmo_local_caem_no_mesmo_slot(client):
    test_client, _, _ = client
    _, h1 = _signup(test_client, "a@bubbles.df.br")
    _, h2 = _signup(test_client, "b@bubbles.df.br")
    _, h3 = _signup(test_client, "c@bubbles.df.br")

    s1 = test_client.post("/api/meetings/slots", headers=h1, json={"placeId": "2723", "activity": "café"}).json()
    s2 = test_client.post("/api/meetings/slots", headers=h2, json={"placeId": "2723", "activity": "café"}).json()
    s3 = test_client.post("/api/meetings/slots", headers=h3, json={"placeId": "2723", "activity": "café"}).json()
    assert s1["id"] == s2["id"] == s3["id"]
    assert s3["slotMembersCount"] == 3

    # Entrar de novo é idempotente: mesmo slot, sem duplicar o Membro.
    again = test_client.post("/api/meetings/slots", headers=h1, json={"placeId": "2723", "activity": "café"}).json()
    assert again["id"] == s1["id"]
    assert again["slotMembersCount"] == 3

    # Outro local abre outro slot.
    other = test_client.post("/api/meetings/slots", headers=h1, json={"placeId": "101", "activity": "caminhada"}).json()
    assert other["id"] != s1["id"]


def test_quem_nao_esta_no_slot_recebe_404(client):
    test_client, _, _ = client
    _, h_dono = _signup(test_client, "dono@bubbles.df.br")
    _, h_intruso = _signup(test_client, "intruso@bubbles.df.br")
    meeting_id = test_client.post(
        "/api/meetings/slots", headers=h_dono, json={"placeId": "2723", "activity": "café"}
    ).json()["id"]

    assert test_client.post(f"/api/meetings/{meeting_id}/checkin", headers=h_intruso, json={}).status_code == 404
    assert test_client.post(f"/api/meetings/{meeting_id}/cancel-early", headers=h_intruso).status_code == 404
    assert test_client.post(f"/api/meetings/{meeting_id}/feedback", headers=h_intruso, json=FEEDBACK).status_code == 404
    assert test_client.get("/api/meetings", headers=h_intruso).json() == []


def test_local_fora_do_catalogo_nao_vira_encontro(client):
    test_client, _, _ = client
    _, h = _signup(test_client, "x@bubbles.df.br")
    r = test_client.post("/api/meetings/slots", headers=h, json={"placeId": "999999", "activity": "café"})
    assert r.status_code == 404


def test_cliente_nao_troca_a_identidade_do_local(client):
    test_client, _, _ = client
    _, h = _signup(test_client, "y@bubbles.df.br")
    base = test_client.post("/api/meetings/slots", headers=h, json={"placeId": "101", "activity": "café"}).json()
    test_client.post(f"/api/meetings/{base['id']}/cancel-early", headers=h)

    forjado = {**base["venue"], "placeId": "2723", "name": "Bar Inventado", "wheelchair": "yes", "address": "Rua Falsa"}
    r = test_client.post(
        "/api/meetings/slots", headers=h, json={"placeId": "2723", "activity": "café", "venue": forjado}
    )
    assert r.status_code == 201
    venue = r.json()["venue"]
    assert venue["name"] != "Bar Inventado"
    assert venue["address"] != "Rua Falsa"


def test_desistencia_previa_sem_penalidade_e_conta_suspensa_bloqueada(client):
    test_client, member_repo, _ = client
    _, h = _signup(test_client, "z@bubbles.df.br")
    meeting_id = test_client.post(
        "/api/meetings/slots", headers=h, json={"placeId": "101", "activity": "caminhada leve"}
    ).json()["id"]

    r_cancel = test_client.post(f"/api/meetings/{meeting_id}/cancel-early", headers=h)
    assert r_cancel.status_code == 200
    assert r_cancel.json()["status"] == "cancelado"
    assert r_cancel.headers.get("X-Commitment-Penalty") == "0"

    member_id, h_susp = _signup(test_client, "suspenso@bubbles.df.br")
    member_repo.members[member_id]["account_status"] = "suspenso_temporario"
    member_repo.members[member_id]["suspended_until"] = datetime.now(timezone.utc) + timedelta(days=3)
    r_blocked = test_client.post(
        "/api/meetings/slots", headers=h_susp, json={"placeId": "101", "activity": "caminhada leve"}
    )
    assert r_blocked.status_code == 403

    # A suspensão é temporária: depois do prazo, volta a poder entrar em slots.
    member_repo.members[member_id]["suspended_until"] = datetime.now(timezone.utc) - timedelta(minutes=1)
    r_ok = test_client.post(
        "/api/meetings/slots", headers=h_susp, json={"placeId": "101", "activity": "caminhada leve"}
    )
    assert r_ok.status_code == 201
