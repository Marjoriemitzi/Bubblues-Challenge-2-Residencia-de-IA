"""POST /api/recommendations/v2: cards + destaque e pauta do Group_Agent + resposta do Communication_Agent (sem banco)."""

from __future__ import annotations

from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.schemas.discovery import InterpretedIntentSchema, RecommendationsResultSchema
from backend.app.services import orchestrator_adapter as adapter
from backend.app.services.orchestrator_adapter import DiscoveryService, get_discovery_service
from backend.app.services.slots_abertos import MemoriaSlotsAbertos
from orchestrator.contracts import GroupPlan, ScoreDecomposition, SearchItem, SearchResponse

PAUTA = ("Qual café você indicaria?", "O que torna um lugar acolhedor?", "Que assunto rende uma boa conversa?")


def item(pid: str) -> SearchItem:
    return SearchItem(
        rank=int(pid), place_id=pid, name=f"Café {pid}", amenity="cafe", distance_km=1.0, cosine_similarity=0.8,
        final_score=0.6, score_decomposition=ScoreDecomposition(vector_contribution=0.6, distance_contribution=0.0,
                                                                reputation_contribution=0.0,
                                                                compatibility_contribution=0.0, sum_check=0.6),
        osm_id=1000 + int(pid), osm_type="node", osm_tags={}, is_public_verified=True,
    )


def intent() -> InterpretedIntentSchema:
    return InterpretedIntentSchema(status="VALID", activity="café", vibe="tranquilo", noiseTolerance="baixo",
                                   when="Sábado à tarde", region="Guará · até 5 km", maxRadiusKm=5,
                                   wheelchairRequired=False, targetCategory="cafe")


def servico(monkeypatch, plano=None, mensagem="Resposta auditada."):
    capturado = {}

    def montar(nlu, modo=None, **kw):
        capturado.update(kw)
        return "grafo"

    def rodar(grafo, texto, req_id, audio_enabled=False):
        itens = [item("1"), item("2"), item("3")]
        resp = SearchResponse(query_id=req_id, status="SUCCESS", results_count=3, items=itens,
                              applied_filters={"radius_km": 5.0, "expanded_once": False, "amenities": ["cafe"]})
        estado = {"search_response": resp, "evidence_records": [], "final_response": mensagem}
        if plano is not None and "grupo" in capturado:
            estado["group_plan"] = GroupPlan.model_validate(plano)
        return estado

    monkeypatch.setattr(adapter, "montar_grafo", montar)
    monkeypatch.setattr(adapter, "run_graph", rodar)
    monkeypatch.setattr(adapter, "PostgresEvidenceStore", lambda: None)
    monkeypatch.setattr(adapter, "criar_comunicacao", lambda: COMUNICACAO_LLM)
    return DiscoveryService(slots_abertos=MemoriaSlotsAbertos()), capturado


def COMUNICACAO_LLM(state):  # marcador: o Communication_Agent que a v2 deve usar
    return {}


PLANO = {"highlight_place_id": "2", "highlight_reason": "2 pessoas já entraram no grupo deste local.",
         "open_slots": {"2": 2}, "icebreakers": list(PAUTA), "source": "llm"}


def test_v2_traz_mensagem_destaque_e_pauta_do_grupo(monkeypatch):
    s, capturado = servico(monkeypatch, PLANO)
    r = s.recommend_v2(intent(), interests=["Cafés & conversas"])

    assert "grupo" in capturado and capturado["comunicacao"] is COMUNICACAO_LLM  # Communication_Agent (LLM se houver chave), sem áudio
    assert r.message == "Resposta auditada."
    assert (r.highlight_place_id, r.highlight_reason) == ("2", PLANO["highlight_reason"])
    assert [v.open_slot_members for v in r.venues] == [None, 2, None]
    assert r.venues[1].icebreakers == PAUTA  # a pauta do Group_Agent vai para o card (e dele para o encontro)
    assert r.venues[0].icebreakers != PAUTA


def test_v2_ignora_destaque_fora_dos_cards(monkeypatch):
    s, _ = servico(monkeypatch, {**PLANO, "highlight_place_id": "9", "open_slots": {}})
    r = s.recommend_v2(intent())
    assert r.highlight_place_id is None and r.highlight_reason is None


def test_v1_continua_so_com_cards_e_sem_llm_de_comunicacao(monkeypatch):
    s, capturado = servico(monkeypatch, PLANO)
    venues = s.recommend(intent())
    assert "grupo" not in capturado and capturado["comunicacao"] is adapter.formatador_comunicacao
    assert len(venues) == 3 and all(v.icebreakers != PAUTA for v in venues)


def test_intencao_invalida_nao_busca(monkeypatch):
    s, capturado = servico(monkeypatch, PLANO)
    r = s.recommend_v2(intent().model_copy(update={"status": "OUT_OF_SCOPE"}))
    assert r.venues == [] and not capturado


def test_endpoint_v2_em_camelcase():
    class Falso(DiscoveryService):
        def recommend_v2(self, intent, *, page_offset=0, coordinates=None, request_id=None, interests=()):
            assert list(interests) == ["Cafés & conversas"]
            return RecommendationsResultSchema(venues=[], message="ok", highlightPlaceId="2", highlightReason="porque")

    app.dependency_overrides[get_discovery_service] = lambda: Falso()
    try:
        r = TestClient(app).post("/api/recommendations/v2", json={
            "intent": intent().model_dump(by_alias=True), "pageOffset": 0, "interests": ["Cafés & conversas"]})
    finally:
        app.dependency_overrides.pop(get_discovery_service, None)
    assert r.status_code == 200, r.text
    assert r.json() == {"venues": [], "message": "ok", "highlightPlaceId": "2", "highlightReason": "porque"}
