"""A busca favorece locais com Slot de Pareamento em formação e com vaga (sem banco).

O sinal só muda a ORDEM dos candidatos que a busca já achou dentro do raio do Membro; o card mostra quantas
pessoas já estão no slot, nunca quem são.
"""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from backend.app.schemas.discovery import InterpretedIntentSchema
from backend.app.services import orchestrator_adapter as adapter
from backend.app.services.meeting_service import horario_do_slot
from backend.app.services.orchestrator_adapter import (
    DiscoveryService,
    search_item_to_verified_venue,
    slot_do_pedido,
)
from backend.app.services.slots_abertos import (
    BONUS_MAXIMO,
    MemoriaSlotsAbertos,
    SemSlotsAbertos,
    bonus_slot_aberto,
)
from orchestrator.contracts import ScoreDecomposition, SearchItem, SearchResponse

AGORA = datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc)


def item(place_id: str, rank: int = 1, score: float = 0.6) -> SearchItem:
    return SearchItem(
        rank=rank, place_id=place_id, name=f"Café {place_id}", amenity="cafe", distance_km=1.0,
        cosine_similarity=0.8, final_score=score,
        score_decomposition=ScoreDecomposition(vector_contribution=score, distance_contribution=0.0,
                                               reputation_contribution=0.0, compatibility_contribution=0.0,
                                               sum_check=score),
        osm_id=1000 + int(place_id), osm_type="node", osm_tags={}, is_public_verified=True,
    )


def intent(when: str = "Sábado à tarde") -> InterpretedIntentSchema:
    return InterpretedIntentSchema(
        status="VALID", activity="café", vibe="tranquilo", noiseTolerance="baixo", when=when,
        region="Guará · até 5 km", maxRadiusKm=5, wheelchairRequired=False, targetCategory="cafe",
    )


# ------------------------------------------------------------------ bonus
def test_bonus_cresce_com_quem_ja_entrou_e_tem_teto():
    assert bonus_slot_aberto(0) == 0.0
    assert 0 < bonus_slot_aberto(1) < bonus_slot_aberto(2) < bonus_slot_aberto(3)
    assert bonus_slot_aberto(7) == BONUS_MAXIMO


def test_memoria_so_conta_slot_com_vaga_no_mesmo_dia_e_turno():
    slots = MemoriaSlotsAbertos(max_membros=3)
    turno, inicio = slot_do_pedido("Sábado à tarde", AGORA)
    slots.entrar("1", turno, inicio)
    for _ in range(3):
        slots.entrar("2", turno, inicio)  # lotado
    slots.entrar("3", "manha", inicio)  # outro turno
    assert slots.contar(["1", "2", "3", "4"], turno, inicio) == {"1": 1}


# ------------------------------------------------------------------ chave do slot
@pytest.mark.parametrize("when", ["Sábado à tarde", "Domingo pela manhã", "Sexta à noite", "Manhã (09h — 12h)"])
def test_slot_do_pedido_e_o_mesmo_de_quem_entra_pelo_card(when):
    """A busca procura o slot com a mesma chave que `join_slot` usa ao entrar pelo card."""
    card = search_item_to_verified_venue(item("7"), None, rank_index=0, when_label=when, vibe="x",
                                         region_fallback="Guará")
    agora = datetime.now(timezone.utc)
    assert slot_do_pedido(when, agora) == horario_do_slot(card, agora)


# ------------------------------------------------------------------ buscar_fn com prioridade
def test_buscar_fn_passa_bonus_dos_slots_abertos(monkeypatch):
    slots = MemoriaSlotsAbertos()
    turno, inicio = slot_do_pedido("Sábado à tarde")
    slots.entrar("10", turno, inicio)
    slots.entrar("10", turno, inicio)
    slots.entrar("11", "manha", inicio)  # outro turno: não conta

    recebido = {}

    def buscar_falso(conexao, lat, lon, emb, prioridade=None, **kw):
        recebido["bonus"] = prioridade(["10", "11", "12"])
        recebido["kw"] = kw
        return {"ok": True}

    class Busca:
        buscar = staticmethod(buscar_falso)

    monkeypatch.setattr(adapter, "_data_pipeline", lambda: (Busca, None, None))
    fn = DiscoveryService(slots_abertos=slots)._buscar_com_prioridade(turno, inicio)
    assert fn("con", -15.8, -47.9, [0.1], raio_m=5000, k=3) == {"ok": True}
    assert recebido["bonus"] == {"10": bonus_slot_aberto(2)}
    assert recebido["kw"] == {"raio_m": 5000, "k": 3}


def test_falha_ao_ler_slots_nao_derruba_a_busca():
    class Quebrado:
        def contar(self, *a, **k):
            raise RuntimeError("banco fora")

    assert DiscoveryService(slots_abertos=Quebrado())._contar_slots(["1"], "tarde", AGORA) == {}


def test_sinal_desligado_por_configuracao(monkeypatch):
    monkeypatch.setenv("BUSCA_FAVORECER_SLOT_ABERTO", "false")
    adapter.get_settings.cache_clear()
    try:
        assert isinstance(DiscoveryService()._slots(), SemSlotsAbertos)
    finally:
        monkeypatch.delenv("BUSCA_FAVORECER_SLOT_ABERTO")
        adapter.get_settings.cache_clear()


# ------------------------------------------------------------------ card
def _servico_com_grafo_falso(monkeypatch, slots, itens):
    capturado = {}

    def montar(nlu, modo=None, **kw):
        capturado.update(kw)
        return "grafo"

    def rodar(grafo, texto, req_id, audio_enabled=False):
        resp = SearchResponse(query_id=req_id, status="SUCCESS", applied_filters={"radius_km": 5.0, "expanded_once": False, "amenities": ["cafe"]},
                              results_count=len(itens), items=itens)
        return {"search_response": resp, "evidence_records": []}

    monkeypatch.setattr(adapter, "montar_grafo", montar)
    monkeypatch.setattr(adapter, "run_graph", rodar)
    monkeypatch.setattr(adapter, "PostgresEvidenceStore", lambda: None)
    return DiscoveryService(slots_abertos=slots), capturado


def test_card_mostra_quantas_pessoas_ja_entraram(monkeypatch):
    slots = MemoriaSlotsAbertos()
    turno, inicio = slot_do_pedido("Sábado à tarde")
    slots.entrar("2", turno, inicio)
    slots.entrar("2", turno, inicio)
    servico, capturado = _servico_com_grafo_falso(monkeypatch, slots, [item("1", 1), item("2", 2), item("3", 3)])

    cards = servico.recommend(intent())

    assert [c.open_slot_members for c in cards] == [None, 2, None]
    assert callable(capturado["buscar_fn"])  # o sinal entra no grafo pela busca, não depois do gate
    corpo = cards[1].model_dump(by_alias=True)
    assert corpo["openSlotMembers"] == 2
    # só a contagem: nenhum dado de quem está no slot
    assert not any(k in corpo for k in ("members", "memberIds", "participants"))


def test_sem_slot_aberto_o_card_fica_como_antes(monkeypatch):
    servico, _ = _servico_com_grafo_falso(monkeypatch, MemoriaSlotsAbertos(), [item("1")])
    assert servico.recommend(intent())[0].open_slot_members is None
