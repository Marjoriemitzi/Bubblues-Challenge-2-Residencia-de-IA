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


def test_v2_destaca_o_card_com_gente_no_slot_e_traz_a_resposta(client: httpx.Client, member: dict) -> None:
    """Agente de grupo + agente de comunicação: o card com gente no slot é o destaque e a resposta cita a contagem."""
    intent, venues = _recommend(client, member)
    assert venues
    alvo = venues[-1]
    r = client.post("/api/meetings/slots", headers=member["headers"],
                    json={"placeId": alvo["placeId"], "activity": intent["activity"], "venue": alvo})
    assert r.status_code == 201, r.text

    r = client.post("/api/recommendations/v2", json={
        "intent": intent, "pageOffset": 0, "coordinates": {"latitude": -15.82, "longitude": -47.90},
        "interests": member["profile"].get("interests") or []})
    assert r.status_code == 200, r.text
    corpo = r.json()
    ids = [v["placeId"] for v in corpo["venues"]]
    assert corpo["highlightPlaceId"] in ids
    com_gente = {v["placeId"]: v.get("openSlotMembers") or 0 for v in corpo["venues"]}
    assert com_gente[corpo["highlightPlaceId"]] == max(com_gente.values()) >= 1
    assert corpo["message"] and "já entr" in corpo["message"]
    # A v1 continua como antes (clientes Expo já publicados)
    _, v1 = _recommend(client, member)
    assert isinstance(v1, list) and v1


def test_pauta_do_grupo_fica_bloqueada_ate_30_min_antes(client: httpx.Client, member: dict) -> None:
    """A Pauta Quebra-Gelo só sai da API a partir de 30 min antes do encontro (nem pelo `venue`)."""
    from datetime import datetime, timezone  # noqa: PLC0415

    intent, venues = _recommend(client, member)
    r = client.post("/api/meetings/slots", headers=member["headers"],
                    json={"placeId": venues[0]["placeId"], "activity": intent["activity"], "venue": venues[0]})
    assert r.status_code == 201, r.text
    encontro = r.json()
    libera = datetime.fromisoformat(encontro["icebreakersReleaseAt"].replace("Z", "+00:00"))
    if libera > datetime.now(timezone.utc):
        assert encontro["icebreakers"] == []
        assert "liberada 30 minutos antes" in encontro["venue"]["icebreakers"][0]
        lista = client.get("/api/meetings", headers=member["headers"]).json()
        assert all(m["icebreakers"] == [] for m in lista if m["id"] == encontro["id"])
    else:  # encontro já dentro da janela: pauta do grupo com 3 tópicos
        assert len(encontro["icebreakers"]) == 3
