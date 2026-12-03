"""Testes dos endpoints de Encontros, Check-in Final, Desistência Prévia e Feedback."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from backend.app.main import create_app
from backend.app.services.meeting_service import InMemoryMeetingRepository, get_meeting_repository
from backend.app.services.member_repository import InMemoryMemberRepository, get_member_repository


@pytest.fixture
def client():
    member_repo = InMemoryMemberRepository()
    meeting_repo = InMemoryMeetingRepository(member_repo=member_repo)
    app = create_app()
    app.dependency_overrides[get_member_repository] = lambda: member_repo
    app.dependency_overrides[get_meeting_repository] = lambda: meeting_repo
    with TestClient(app) as test_client:
        yield test_client, member_repo, meeting_repo


def test_ciclo_completo_slot_checkin_e_feedback(client):
    test_client, _, _ = client

    # 1. Entrar no Slot de Pareamento
    r_slot = test_client.post(
        "/api/meetings/slots",
        json={"placeId": "2723", "activity": "conversa e café"},
    )
    assert r_slot.status_code == 201
    slot = r_slot.json()
    meeting_id = slot["id"]
    assert slot["slotMembersCount"] >= 3
    assert len(slot["venue"]["icebreakers"]) == 3

    # 2. Confirmar Check-in Final (com coordenadas opcionais do Mobile)
    r_checkin = test_client.post(
        f"/api/meetings/{meeting_id}/checkin",
        json={"coordinates": {"latitude": -15.81, "longitude": -47.90}},
    )
    assert r_checkin.status_code == 200
    assert r_checkin.json()["checkedIn"] is True
    assert r_checkin.json()["confirmedCheckinCount"] >= 1

    # 3. Enviar Feedback pós-encontro
    r_fb = test_client.post(
        f"/api/meetings/{meeting_id}/feedback",
        json={
            "satisfaction": 5,
            "safety": 5,
            "attendedCount": 4,
            "incident": "nenhum",
            "comment": "Grupo muito acolhedor e local acessível.",
            "meetAgain": True,
        },
    )
    assert r_fb.status_code == 200
    fb_data = r_fb.json()
    assert fb_data["meeting"]["status"] == "concluido"
    assert fb_data["meeting"]["satisfaction"] == 5
    assert fb_data["updatedAppRating"] is not None


def test_desistencia_previa_sem_penalidade_e_conta_suspensa_bloqueada(client):
    test_client, member_repo, _ = client

    r_slot = test_client.post(
        "/api/meetings/slots",
        json={"placeId": "101", "activity": "caminhada leve"},
    )
    meeting_id = r_slot.json()["id"]

    # Desistência prévia -> cancelado, sem penalidade
    r_cancel = test_client.post(f"/api/meetings/{meeting_id}/cancel-early")
    assert r_cancel.status_code == 200
    assert r_cancel.json()["status"] == "cancelado"
    assert r_cancel.headers.get("X-Commitment-Penalty") == "0"

    # Membro suspenso por No-Show -> bloqueado em POST /api/meetings/slots (403)
    signup = test_client.post(
        "/api/auth/signup",
        json={"name": "Usuário Suspenso", "email": "suspenso@bubbles.df.br", "password": "senha-123-segura"},
    ).json()
    member_id = signup["memberId"]
    member_repo.members[member_id]["account_status"] = "suspenso_temporario"

    r_blocked = test_client.post(
        "/api/meetings/slots",
        headers={"Authorization": f"Bearer {signup['accessToken']}"},
        json={"placeId": "101", "activity": "caminhada leve"},
    )
    assert r_blocked.status_code == 403
