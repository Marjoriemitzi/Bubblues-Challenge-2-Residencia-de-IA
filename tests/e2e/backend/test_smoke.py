"""Smoke: saude, auth, Perfil Base, NLU e Zero-Turn. Seguro contra producao."""

from __future__ import annotations

import os

import httpx
import pytest

pytestmark = pytest.mark.smoke


def test_health_e_ready(client: httpx.Client) -> None:
    assert client.get("/health").status_code == 200
    ready = client.get("/ready")
    assert ready.status_code == 200
    assert ready.headers.get("x-request-id")


def test_signup_login_e_perfil(client: httpx.Client, member: dict) -> None:
    assert member["profile"]["name"] == "Membro E2E Teste"
    assert member["profile"]["initials"] == "MT"

    r = client.post("/api/auth/login", json={"email": member["email"], "password": member["password"]})
    assert r.status_code == 200, r.text
    assert r.json()["memberId"] == member["member_id"]

    r = client.get("/api/profile", headers=member["headers"])
    assert r.status_code == 200
    assert r.json()["accountStatus"] == "ativo"

    r = client.put(
        "/api/profile",
        headers=member["headers"],
        json={"interests": ["cafe", "leitura"], "noiseTolerance": "baixo", "region": "Asa Sul"},
    )
    assert r.status_code == 200, r.text
    assert r.json()["interests"] == ["cafe", "leitura"]

    # Persistiu de verdade no Postgres
    assert client.get("/api/profile", headers=member["headers"]).json()["region"] == "Asa Sul"


def test_erros_de_auth(client: httpx.Client, member: dict) -> None:
    assert client.get("/api/profile").status_code == 401
    assert client.get("/api/profile", headers={"Authorization": "Bearer invalido"}).status_code == 401
    r = client.post("/api/auth/login", json={"email": member["email"], "password": "senha-errada"})
    assert r.status_code == 401
    r = client.post("/api/auth/signup", json={**{k: member[k] for k in ("name", "email", "password")}})
    assert r.status_code == 409


def test_intent_descarta_texto_livre(client: httpx.Client, member: dict) -> None:
    r = client.post(
        "/api/intent",
        json={"rawText": "Quero um café tranquilo na Asa Sul no sábado à tarde", "profile": member["profile"]},
    )
    assert r.status_code == 200, r.text
    intent = r.json()
    assert intent["status"] == "VALID"
    assert "rawText" not in intent  # RNF02 (LGPD)


def test_intent_fora_de_escopo(client: httpx.Client, member: dict) -> None:
    r = client.post("/api/intent", json={"rawText": "preciso de um frete para mudança", "profile": member["profile"]})
    assert r.status_code == 200
    assert r.json()["status"] == "OUT_OF_SCOPE"


def test_zero_turn_retorna_locais_verificados(client: httpx.Client, member: dict) -> None:
    r = client.post(
        "/api/recommendations/zero-turn",
        json={"profile": member["profile"], "coordinates": {"latitude": -15.82, "longitude": -47.90}},
    )
    assert r.status_code == 200, r.text
    venues = r.json()
    assert len(venues) >= 1
    for v in venues:
        assert v["isPublicVerified"] is True
        assert v["osmUrl"].startswith("https://www.openstreetmap.org/")


def test_cors_preflight(client: httpx.Client) -> None:
    origin = os.environ.get("E2E_ORIGIN", "http://localhost:8081")
    r = client.options(
        "/api/intent",
        headers={"Origin": origin, "Access-Control-Request-Method": "POST"},
    )
    assert r.status_code == 200
    assert r.headers.get("access-control-allow-origin") == origin


def test_regiao_do_perfil_aceita_ras_do_df_e_recusa_fora_do_df(client, member):
    r = client.put("/api/profile", headers=member["headers"], json={"region": "sol nascente"})
    assert r.status_code == 200
    assert r.json()["region"] == "Sol Nascente/Pôr do Sol"
    r = client.put("/api/profile", headers=member["headers"], json={"region": "Copacabana"})
    assert r.status_code == 422
