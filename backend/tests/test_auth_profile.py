"""Testes dos endpoints de autenticação JWT, Perfil Base (LGPD) e Push Tokens."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from backend.app.main import create_app
from backend.app.services.member_repository import InMemoryMemberRepository, get_member_repository


@pytest.fixture
def client():
    repo = InMemoryMemberRepository()
    app = create_app()
    app.dependency_overrides[get_member_repository] = lambda: repo
    with TestClient(app) as test_client:
        yield test_client, repo


def test_signup_login_e_duplicidade_email(client):
    test_client, _ = client

    # Cadastro no formato de data do Mobile (DD/MM/AAAA)
    r_signup = test_client.post(
        "/api/auth/signup",
        json={
            "name": "Helena Souza",
            "email": "helena@bubbles.df.br",
            "password": "senha-segura-123",
            "birthdate": "12/09/1958",
        },
    )
    assert r_signup.status_code == 201
    data = r_signup.json()
    assert data["tokenType"] == "bearer"
    assert data["accessToken"]
    assert data["profile"]["name"] == "Helena Souza"
    assert data["profile"]["initials"] == "HS"
    assert data["profile"]["commitmentPoints"] == 100
    assert data["profile"]["accountStatus"] == "ativo"

    # E-mail duplicado -> 409
    r_dup = test_client.post(
        "/api/auth/signup",
        json={
            "name": "Outra Helena",
            "email": "HELENA@bubbles.df.br",
            "password": "outra-senha-123",
        },
    )
    assert r_dup.status_code == 409

    # Login com senha errada -> 401
    r_bad = test_client.post(
        "/api/auth/login",
        json={"email": "helena@bubbles.df.br", "password": "senha-errada"},
    )
    assert r_bad.status_code == 401

    # Login válido -> 200
    r_login = test_client.post(
        "/api/auth/login",
        json={"email": "helena@bubbles.df.br", "password": "senha-segura-123"},
    )
    assert r_login.status_code == 200
    assert r_login.json()["memberId"] == data["memberId"]


def test_profile_exige_token_e_persiste_hard_filters(client):
    test_client, _ = client

    # Sem token -> 401
    assert test_client.get("/api/profile").status_code == 401

    token = test_client.post(
        "/api/auth/signup",
        json={
            "name": "Carla Mendes",
            "email": "carla@bubbles.df.br",
            "password": "senha-carla-123",
            "birthdate": "1997-05-10",
        },
    ).json()["accessToken"]
    headers = {"Authorization": f"Bearer {token}"}

    # Atualiza Perfil Base (formato camelCase do Web/Mobile)
    r_put = test_client.put(
        "/api/profile",
        headers=headers,
        json={
            "region": "Asa Norte",
            "maxRadiusKm": 6.5,
            "interests": ["Cafés & conversas", "Livros & leitura", "Arte & cultura"],
            "sociability": "introvertido",
            "conversationStyle": "profundas",
            "wheelchairRequired": True,
            "noiseTolerance": "baixo",
            "largeText": True,
        },
    )
    assert r_put.status_code == 200
    updated = r_put.json()
    assert updated["region"] == "Asa Norte"
    assert updated["maxRadiusKm"] == 6.5
    assert updated["wheelchairRequired"] is True
    assert updated["noiseTolerance"] == "baixo"
    assert updated["largeText"] is True
    assert len(updated["interests"]) == 3

    # Confirma persistência no GET
    r_get = test_client.get("/api/profile", headers=headers)
    assert r_get.status_code == 200
    assert r_get.json()["wheelchairRequired"] is True


def test_fluxo_forgot_e_reset_password(client):
    test_client, _ = client

    test_client.post(
        "/api/auth/signup",
        json={
            "name": "João Silva",
            "email": "joao@bubbles.df.br",
            "password": "senha-antiga-123",
        },
    )

    r_forgot = test_client.post(
        "/api/auth/forgot-password",
        json={"email": "joao@bubbles.df.br"},
    )
    assert r_forgot.status_code == 200
    reset_token = r_forgot.json()["devResetToken"]
    assert reset_token

    r_reset = test_client.post(
        "/api/auth/reset-password",
        json={"token": reset_token, "newPassword": "senha-nova-super-segura"},
    )
    assert r_reset.status_code == 200

    # Token reutilizado deve falhar
    r_reuse = test_client.post(
        "/api/auth/reset-password",
        json={"token": reset_token, "newPassword": "outra-senha-123"},
    )
    assert r_reuse.status_code == 400

    # Senha antiga rejeitada, nova aceita
    assert (
        test_client.post(
            "/api/auth/login",
            json={"email": "joao@bubbles.df.br", "password": "senha-antiga-123"},
        ).status_code
        == 401
    )
    assert (
        test_client.post(
            "/api/auth/login",
            json={"email": "joao@bubbles.df.br", "password": "senha-nova-super-segura"},
        ).status_code
        == 200
    )


def test_registro_push_token_mobile(client):
    test_client, repo = client

    token = test_client.post(
        "/api/auth/signup",
        json={
            "name": "Maria Clara",
            "email": "maria@bubbles.df.br",
            "password": "senha-maria-123",
        },
    ).json()["accessToken"]

    expo_token = "ExponentPushToken[xxxxxxxxxxxxxxxxxxxxxx]"
    r_push = test_client.post(
        "/api/devices/push-token",
        headers={"Authorization": f"Bearer {token}"},
        json={"token": expo_token, "platform": "ios"},
    )
    assert r_push.status_code == 201
    assert expo_token in repo.device_tokens
    assert repo.device_tokens[expo_token]["platform"] == "ios"
