"""Jornada completa com escrita em Encontros. NAO e smoke: cria slots no banco."""

from __future__ import annotations

import httpx


def _recommend(client: httpx.Client, member: dict) -> tuple[dict, list[dict]]:
    intent = client.post(
        "/api/intent",
        json={"rawText": "Quero um café tranquilo na Asa Sul no sábado à tarde", "profile": member["profile"]},
    ).json()
    r = client.post(
        "/api/recommendations",
        json={"intent": intent, "pageOffset": 0, "coordinates": {"latitude": -15.82, "longitude": -47.90}},
    )
    assert r.status_code == 200, r.text
    return intent, r.json()


def test_jornada_completa(client: httpx.Client, member: dict) -> None:
    h = member["headers"]
    intent, venues = _recommend(client, member)
    assert venues, "Nenhuma recomendação: o seed/embeddings foram aplicados?"
    venue = venues[0]
    assert venue["isPublicVerified"] is True
    assert len(venue["icebreakers"]) == 3

    r = client.post(
        "/api/meetings/slots",
        headers=h,
        json={"placeId": venue["placeId"], "activity": intent["activity"], "venue": venue},
    )
    assert r.status_code == 201, r.text
    meeting = r.json()
    assert meeting["status"] in ("em_formacao", "confirmado")

    listed = client.get("/api/meetings", headers=h)
    assert listed.status_code == 200
    assert meeting["id"] in [m["id"] for m in listed.json()]

    r = client.post(f"/api/meetings/{meeting['id']}/checkin", headers=h, json={})
    assert r.status_code == 200, r.text
    assert r.json()["checkedIn"] is True

    r = client.post(
        f"/api/meetings/{meeting['id']}/feedback",
        headers=h,
        json={"satisfaction": 5, "safety": 5, "attendedCount": 3, "incident": "nenhum", "meetAgain": True},
    )
    assert r.status_code == 200, r.text
    fb = r.json()
    assert fb["meeting"]["status"] == "concluido"
    assert fb["accountStatus"] == "ativo"


def test_desistencia_previa_sem_penalidade(client: httpx.Client, member: dict) -> None:
    h = member["headers"]
    intent, venues = _recommend(client, member)
    assert venues
    meeting = client.post(
        "/api/meetings/slots",
        headers=h,
        json={"placeId": venues[0]["placeId"], "activity": intent["activity"], "venue": venues[0]},
    ).json()

    r = client.post(f"/api/meetings/{meeting['id']}/cancel-early", headers=h)
    assert r.status_code == 200, r.text
    assert r.headers.get("x-commitment-penalty") == "0"
    assert client.get("/api/profile", headers=h).json()["commitmentPoints"] == 100


def test_meeting_inexistente_404(client: httpx.Client, member: dict) -> None:
    r = client.post("/api/meetings/00000000-0000-0000-0000-000000000000/checkin", headers=member["headers"], json={})
    assert r.status_code == 404


def test_reset_de_senha_em_ambiente_de_teste(client: httpx.Client, member: dict) -> None:
    r = client.post("/api/auth/forgot-password", json={"email": member["email"]})
    assert r.status_code == 200
    token = r.json().get("devResetToken")
    assert token, "devResetToken só é exposto com APP_ENV=test/development"
    r = client.post("/api/auth/reset-password", json={"token": token, "newPassword": "NovaSenha#2026"})
    assert r.status_code == 200
    r = client.post("/api/auth/login", json={"email": member["email"], "password": "NovaSenha#2026"})
    assert r.status_code == 200


def test_busca_mostra_quantas_pessoas_ja_estao_no_slot(client: httpx.Client, member: dict) -> None:
    """Depois que alguém entra no slot de um card, a mesma busca mostra a contagem (nunca quem é)."""
    intent, venues = _recommend(client, member)
    assert venues
    venue = venues[0]
    r = client.post(
        "/api/meetings/slots",
        headers=member["headers"],
        json={"placeId": venue["placeId"], "activity": intent["activity"], "venue": venue},
    )
    assert r.status_code == 201, r.text

    _, depois = _recommend(client, member)
    mesmo = next((v for v in depois if v["placeId"] == venue["placeId"]), None)
    assert mesmo is not None, "o local com slot aberto saiu do top-3"
    assert (mesmo.get("openSlotMembers") or 0) >= 1
    assert not any(k in mesmo for k in ("members", "memberIds", "participants"))
