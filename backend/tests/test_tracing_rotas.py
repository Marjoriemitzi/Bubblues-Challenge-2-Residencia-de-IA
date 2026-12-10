"""Tracing no Langfuse das rotas /api sem trace próprio (auth, perfil, encontros, zero-turn)."""

from __future__ import annotations

from contextlib import contextmanager

import pytest
from fastapi.testclient import TestClient

from backend.app import tracing
from backend.app.main import create_app
from backend.app.services.meeting_service import InMemoryMeetingRepository, get_meeting_repository
from backend.app.services.member_repository import InMemoryMemberRepository, get_member_repository
from backend.app.services.orchestrator_adapter import DiscoveryService, get_discovery_service
from orchestrator import observabilidade as obs
from orchestrator.tests.test_observabilidade import FakeLangfuse

EMAIL = "helena@bubbles.df.br"
SENHA = "senha-segura-123"
UA_ANDROID = {"User-Agent": "okhttp/4.12.0"}

CATALOGO = [
    {"place_id": "10", "nome": "Café Acessível", "categoria": "cafe", "osm_id": 100, "osm_type": "node",
     "tags": {"wheelchair": "yes", "noise_level": "baixo"}, "distancia_m": 200.0, "is_public_verified": True},
    {"place_id": "11", "nome": "Parque da Cidade", "categoria": "park", "osm_id": 101, "osm_type": "way",
     "tags": {"wheelchair": "yes", "noise_level": "moderado"}, "distancia_m": 500.0, "is_public_verified": True},
    {"place_id": "12", "nome": "CCBB Brasília", "categoria": "arts_centre", "osm_id": 102, "osm_type": "way",
     "tags": {"wheelchair": "yes", "noise_level": "baixo"}, "distancia_m": 900.0, "is_public_verified": True},
]


@pytest.fixture
def lf(monkeypatch):
    """Cliente Langfuse falso + registro dos traces abertos pelo middleware (nome e tags)."""
    falso = FakeLangfuse()
    falso.traces = []

    @contextmanager
    def contexto_falso(nome, *, tags=None, metadata=None, **_):
        falso.traces.append({"nome": nome, "tags": tags, "metadata": metadata})
        yield

    monkeypatch.setattr(tracing, "contexto_trace", contexto_falso)
    obs.configurar(falso)
    yield falso
    obs.configurar(None)


@pytest.fixture
def client(lf):
    member_repo = InMemoryMemberRepository()
    meeting_repo = InMemoryMeetingRepository(member_repo=member_repo)
    app = create_app()
    app.dependency_overrides[get_member_repository] = lambda: member_repo
    app.dependency_overrides[get_meeting_repository] = lambda: meeting_repo
    app.dependency_overrides[get_discovery_service] = lambda: DiscoveryService(
        zero_turn_catalog_loader=lambda _p, _c: CATALOGO
    )
    with TestClient(app) as test_client:
        yield test_client


def _nome(e):
    """Nome final da observação (o middleware renomeia api.requisicao pela rota no fim)."""
    return e.get("update", {}).get("name", e["nome"])


def _api(lf):
    return [e for e in lf.eventos if e["nome"] == "api.requisicao"]


def _meta(e):
    return e["update"]["metadata"]


def test_auth_gera_trace_com_rota_status_e_sem_credenciais(client, lf):
    r = client.post("/api/auth/signup", headers=UA_ANDROID,
                    json={"name": "Helena Souza", "email": EMAIL, "password": SENHA})
    assert r.status_code == 201
    r_bad = client.post("/api/auth/login", json={"email": EMAIL, "password": "senha-errada"})
    assert r_bad.status_code == 401

    signup, login = _api(lf)
    assert _nome(signup) == "api.signup" and signup["tipo"] == "span" and signup["pai"] is None
    assert _meta(signup)["rota"] == "/api/auth/signup"
    assert _meta(signup)["metodo"] == "POST"
    assert signup["update"]["output"] == {"status": 201}
    assert "duracao_ms" in _meta(signup)
    assert "level" not in signup["update"]

    assert _nome(login) == "api.login"
    assert login["update"]["level"] == "WARNING"
    assert login["update"]["status_message"] == "HTTP 401"

    assert lf.traces[0] == {"nome": "auth", "tags": ["auth", "android"],
                            "metadata": {"request_id": signup["metadata"]["request_id"]}}
    # RNF02/LGPD: nem e-mail, nem senha, nem o JWT devolvido vão para o trace
    tudo = repr(lf.eventos) + repr(lf.traces)
    for segredo in (EMAIL, SENHA, "senha-errada", r.json()["accessToken"]):
        assert segredo not in tudo


def test_encontros_usam_o_modelo_da_rota_e_nao_o_id(client, lf):
    # Encontros exigem login: cadastra antes e descarta o trace do cadastro.
    token = client.post(
        "/api/auth/signup",
        json={"name": "Membro Tracing", "email": "tracing@bubbles.df.br", "password": "senha-123-segura"},
    ).json()["accessToken"]
    h = {"Authorization": f"Bearer {token}"}
    lf.eventos.clear()
    lf.traces.clear()

    r_slot = client.post("/api/meetings/slots", headers=h, json={"placeId": "2723", "activity": "conversa e café"})
    assert r_slot.status_code == 201
    meeting_id = r_slot.json()["id"]
    assert client.post(f"/api/meetings/{meeting_id}/checkin", headers=h).status_code == 200
    assert client.post("/api/meetings/nao-existe/checkin", headers=h).status_code == 404

    slot, checkin, inexistente = _api(lf)
    assert _meta(slot)["rota"] == "/api/meetings/slots"
    assert _nome(checkin) == "api.confirm_checkin_endpoint"
    assert _meta(checkin)["rota"] == "/api/meetings/{meeting_id}/checkin"
    assert meeting_id not in repr(checkin)
    assert inexistente["update"]["level"] == "WARNING"
    assert {t["nome"] for t in lf.traces} == {"encontros"}


def test_perfil_sem_token_fica_registrado_como_aviso(client, lf):
    assert client.get("/api/profile").status_code in (401, 403)
    (perfil,) = _api(lf)
    assert _nome(perfil) == "api.get_profile"
    assert perfil["update"]["level"] == "WARNING"
    assert lf.traces[0]["nome"] == "perfil"


def test_zero_turn_aninha_catalogo_e_selecao_sem_dados_do_perfil(client, lf):
    r = client.post("/api/recommendations/zero-turn",
                    json={"profile": {"wheelchairRequired": True, "noiseTolerance": "baixo",
                                      "interests": ["xadrez"]}})
    assert r.status_code == 200
    assert lf.traces[0]["nome"] == "recomendacao_zero_turn"

    nomes = {_nome(e): e for e in lf.eventos}
    raiz = nomes["api.zero_turn_recommendations_endpoint"]
    catalogo, selecao = nomes["zero_turn.carregar_catalogo"], nomes["zero_turn.selecionar"]
    assert catalogo["pai"] == raiz["nome"] and catalogo["tipo"] == "retriever"
    assert catalogo["update"]["output"] == {"candidatos": 3}
    assert selecao["pai"] == raiz["nome"]
    assert sorted(selecao["update"]["output"]["place_ids"]) == ["10", "11", "12"]
    assert "xadrez" not in repr(lf.eventos)


def test_rotas_com_trace_proprio_e_sondas_ficam_de_fora(client, lf):
    assert client.get("/health").status_code == 200
    assert client.get("/ready").status_code in (200, 503)
    client.post("/api/intent", json={"rawText": "quero um café tranquilo na Asa Sul"})
    # /api/intent continua só com o trace dele (api.intent), sem a observação genérica do middleware
    assert _api(lf) == []
    assert lf.traces == []


def test_rota_api_inexistente_vira_aviso(client, lf):
    assert client.get("/api/nao-existe").status_code == 404
    (desconhecida,) = _api(lf)
    assert _nome(desconhecida) == "api.rota_inexistente"
    assert _meta(desconhecida)["rota"] is None
    assert desconhecida["update"]["level"] == "WARNING"
    assert lf.traces[0]["nome"] == "api"


def test_excecao_nao_tratada_marca_erro_e_api_responde_500(lf):
    class Quebrado(DiscoveryService):
        def recommend_zero_turn(self, profile, coordinates=None):
            raise ValueError("dado interno sensível")

    app = create_app()
    app.dependency_overrides[get_discovery_service] = lambda: Quebrado()
    with TestClient(app, raise_server_exceptions=False) as test_client:
        r = test_client.post("/api/recommendations/zero-turn", json={"profile": {}})
    assert r.status_code == 500
    (raiz,) = _api(lf)
    assert raiz["saiu_com_erro"] is True
    assert _nome(raiz) == "api.zero_turn_recommendations_endpoint"
    assert raiz["update"]["level"] == "ERROR" and raiz["update"]["status_message"] == "ValueError"
    assert "dado interno sensível" not in repr(lf.eventos)
