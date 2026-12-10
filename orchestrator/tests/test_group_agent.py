"""Group_Agent: destaque para formar grupo, Pauta Quebra-Gelo do grupo e o que o modelo pode dizer. Sem rede (LLMFalso)."""

import json

import pytest

from orchestrator.communication import communication_agent as formatador
from orchestrator.communication_agent import CommunicationAgent, montar_fatos, verificar as verificar_texto
from orchestrator.contracts import GroupPlan
from orchestrator.graph import COMMUNICATION, GROUP, RETRIEVAL, build_graph, run
from orchestrator.group_agent import (
    GroupAgent, criar_grupo, gerar_pauta, lugares_da_pagina, pauta_padrao, plano_deterministico, verificar,
    verificar_pauta,
)
from orchestrator.llm_client import LLMError
from orchestrator.llm_fake import LLMFalso, texto

LINKS = {str(i): f"https://www.openstreetmap.org/node/{i}" for i in range(1, 7)}


def ev(pid, nome, score):
    return {"place_id": pid, "place_name": nome, "total_score": score, "integrity_test": {"passed": True},
            "osm_reference": {"osm_link": LINKS[pid]}, "grounding_notes": [], "matched_tags": ["amenity=cafe"]}


def estado(n=3, plano=None):
    nomes = ["Cafe Alfa", "Cafe Beta", "Cafe Gama", "Cafe Delta", "Cafe Eta", "Cafe Teta"]
    s = {
        "structured_request": {"out_of_scope": False, "impossible_criteria": False, "clarification_needed": None,
                               "activity": "café tranquilo", "vibe": "tranquilo",
                               "spatial_constraints": {"max_radius_km": 5.0},
                               "temporal_constraints": {"preferred_time_slot": None, "specific_hours": None}},
        "search_response": {"applied_filters": {"radius_km": 5.0, "expanded_once": False},
                            "items": [{"place_id": str(i), "name": nomes[i - 1], "amenity": "cafe",
                                       "distance_km": float(i), "address": None} for i in range(1, n + 1)]},
        "evidence_records": [ev(str(i), nomes[i - 1], 1 - i / 10) for i in range(1, n + 1)],
    }
    if plano is not None:
        s["group_plan"] = plano
    return s


def resposta(destaque="2", motivo="2 pessoas já entraram no grupo deste café."):
    return texto(json.dumps({"destaque": destaque, "motivo": motivo}, ensure_ascii=False))


# ------------------------------------------------------------------ deterministico
def test_sem_slot_aberto_destaca_o_primeiro():
    lugares = lugares_da_pagina(estado())
    p = plano_deterministico(lugares, {})
    assert p["highlight_place_id"] == "1" and p["source"] == "deterministic"


def test_destaca_o_card_com_mais_gente_no_slot():
    p = plano_deterministico(lugares_da_pagina(estado()), {"2": 1, "3": 2})
    assert p["highlight_place_id"] == "3" and "2 pessoas já entraram" in p["highlight_reason"]


def test_pagina_dois_so_ve_os_cards_dela():
    assert [l["place_id"] for l in lugares_da_pagina(estado(6), offset=1)] == ["4", "5", "6"]


def test_sem_llm_o_agente_usa_o_plano_deterministico():
    r = GroupAgent(None, contar_slots=lambda ids: {"2": 3})(estado())
    assert r["group_plan"]["highlight_place_id"] == "2" and r["group_plan"]["open_slots"] == {"2": 3}


def test_falha_ao_contar_slots_nao_derruba():
    def quebra(ids):
        raise RuntimeError("banco fora")
    assert GroupAgent(None, contar_slots=quebra)(estado())["group_plan"]["highlight_place_id"] == "1"


# ------------------------------------------------------------------ llm
def test_llm_destaca_o_slot_com_gente():
    llm = LLMFalso(resposta())
    r = GroupAgent(llm, contar_slots=lambda ids: {"2": 2})(estado())
    p = GroupPlan.model_validate(r["group_plan"])
    assert (p.highlight_place_id, p.source) == ("2", "llm")
    enviado = json.loads(llm.mensagens_recebidas[0][1]["content"])
    assert enviado["lugares"][1]["pessoas_no_grupo"] == 2 and "pauta" not in llm.mensagens_recebidas[0][0]["content"]
    assert llm.parametros[0]["json_mode"] is True


@pytest.mark.parametrize("ruim, erro", [
    (dict(destaque="3"), "destaque deve ser"),               # nem o 1o, nem tem gente no slot
    (dict(destaque="9"), "destaque deve ser"),               # nao esta na busca
    (dict(motivo="5 pessoas já entraram."), "o numero 5"),   # numero inventado
    (dict(motivo="Veja https://x.com"), "link"),
])
def test_plano_fora_das_regras_e_reprovado(ruim, erro):
    lugares = lugares_da_pagina(estado())
    base = {"destaque": "2", "motivo": "2 pessoas já entraram."}
    assert erro in verificar({**base, **ruim}, lugares, {"2": 2})


def test_modelo_corrige_depois_de_reprovado():
    llm = LLMFalso(resposta(destaque="3"), resposta())
    r = GroupAgent(llm, contar_slots=lambda ids: {"2": 2})(estado())
    assert r["group_plan"]["highlight_place_id"] == "2" and "tentativas=2" in r["note"]
    assert "Reprovado" in llm.mensagens_recebidas[1][-1]["content"]


def test_reprovado_duas_vezes_ou_llm_fora_cai_no_deterministico():
    r = GroupAgent(LLMFalso(resposta(destaque="3"), texto("nao e json")), contar_slots=lambda ids: {"2": 2})(estado())
    assert r["group_plan"]["source"] == "deterministic" and r["group_plan"]["highlight_place_id"] == "2"
    r = GroupAgent(LLMFalso(LLMError("402")), contar_slots=lambda ids: {})(estado())
    assert r["group_plan"]["source"] == "deterministic" and "llm falhou" in r["note"]


def test_criar_grupo_sem_chave_degrada(monkeypatch):
    import orchestrator.llm_client as llm_client  # noqa: PLC0415

    class SemChave:
        def __init__(self, *a, **k):
            raise LLMError("sem chave")

    monkeypatch.setattr(llm_client, "LLMClient", SemChave)
    monkeypatch.delenv("GROUP_AGENT_MODE", raising=False)
    assert criar_grupo().llm is None
    with pytest.raises(LLMError):
        criar_grupo("llm")  # pediu llm explicitamente: sem chave e erro
    assert criar_grupo("deterministic", llm=LLMFalso()).llm is None


# ------------------------------------------------------------------ communication usa o plano
PLANO = {"highlight_place_id": "2", "highlight_reason": "2 pessoas já entraram.", "open_slots": {"2": 2},
         "source": "llm"}
BOA = " ".join(f"Cafe {n}, a {i}.00 km. {LINKS[str(i)]}" for i, n in ((1, "Alfa"), (2, "Beta"), (3, "Gama")))


def test_communication_recebe_o_grupo_e_exige_a_contagem_certa():
    f = montar_fatos(estado(plano=GroupPlan.model_validate(PLANO)))
    assert f["grupo"] == {"destaque": "Cafe Beta", "pessoas_no_grupo": 2, "motivo": "2 pessoas já entraram."}
    assert "falta dizer" in verificar_texto(BOA, f)
    assert "nao bate" in verificar_texto(BOA + " No Cafe Beta, 4 pessoas já entraram.", f)
    assert verificar_texto(BOA + " No Cafe Beta, 2 pessoas já entraram no grupo.", f) is None


def test_formatador_inclui_a_frase_de_grupo():
    r = formatador(estado(plano=GroupPlan.model_validate(PLANO)))
    assert "no Cafe Beta, 2 pessoas já entraram no grupo do mesmo dia e turno." in r["final_response"]
    assert "pessoas já entraram" not in formatador(estado())["final_response"]


# ------------------------------------------------------------------ grafo
def _caminho(state):
    return [t.agent for t in state["agent_trace"]]


def test_grafo_passa_pelo_grupo_so_com_evidencias():
    from orchestrator.stubs import stub_communication, stub_nlu, stub_retrieval  # noqa: PLC0415
    from orchestrator.tests.test_orchestrator import retrieval_vazio  # noqa: PLC0415

    vistos = []

    def grupo(state):
        vistos.append(True)
        return {"group_plan": {"highlight_place_id": None}}

    com = run(build_graph(stub_nlu(), stub_retrieval, stub_communication, grupo), "café", "r1")
    assert _caminho(com) == ["nlu_guardrail_agent", RETRIEVAL, GROUP, COMMUNICATION]
    assert isinstance(com["group_plan"], GroupPlan)
    sem = run(build_graph(stub_nlu(), retrieval_vazio, stub_communication, grupo), "café", "r2")
    assert GROUP not in _caminho(sem) and len(vistos) == 1
    # sem Group_Agent o grafo fica como antes
    assert _caminho(run(build_graph(stub_nlu(), stub_retrieval, stub_communication), "café", "r3")) == [
        "nlu_guardrail_agent", RETRIEVAL, COMMUNICATION]


def test_falha_no_grupo_nao_derruba_a_resposta():
    from orchestrator.stubs import stub_communication, stub_nlu, stub_retrieval  # noqa: PLC0415

    def grupo(state):
        raise RuntimeError("bug")

    s = run(build_graph(stub_nlu(), stub_retrieval, stub_communication, grupo), "café", "r4")
    assert not s.get("error") and s["final_response"] == "top-3 auditado"
    assert "segue sem plano de grupo" in [e for e in s["agent_trace"] if e.agent == GROUP][0].note


def test_comunicacao_llm_com_plano_de_grupo():
    llm = LLMFalso(texto(BOA + " No Cafe Beta, 2 pessoas já entraram no grupo."))
    r = CommunicationAgent(llm)(estado(plano=GroupPlan.model_validate(PLANO)))
    assert "2 pessoas já entraram" in r["final_response"] and "tentativas=1" in r["note"]
    assert json.loads(llm.mensagens_recebidas[0][1]["content"])["grupo"]["destaque"] == "Cafe Beta"


# ------------------------------------------------------------------ pauta do grupo (liberada 30 min antes)
GOSTOS = [("Cafés & conversas", 3), ("Jogos de tabuleiro", 2), ("Livros & leitura", 1)]


def pauta(*itens):
    return texto(json.dumps({"pauta": [{"pergunta": p, "gosto": g} for p, g in itens]}, ensure_ascii=False))


BOA_PAUTA = [("Qual café da cidade vale a visita?", "Cafés & conversas"),
             ("Que jogo de tabuleiro sempre rende risada?", "Jogos de tabuleiro"),
             ("Que livro você indicaria para o grupo?", "Livros & leitura")]


def test_pauta_llm_parte_dos_gostos_do_grupo():
    llm = LLMFalso(pauta(*BOA_PAUTA))
    perguntas, origem = gerar_pauta(GOSTOS, "café tranquilo", "Café Alfa", llm=llm)
    assert origem == "llm" and perguntas == [p for p, _ in BOA_PAUTA]
    enviado = json.loads(llm.mensagens_recebidas[0][1]["content"])
    assert enviado["gostos_do_grupo"][0] == {"gosto": "Cafés & conversas", "pessoas": 3}
    assert "member" not in json.dumps(enviado) and llm.parametros[0]["prazo"] is not None


@pytest.mark.parametrize("itens, erro", [
    (BOA_PAUTA[:2], "exatamente 3"),
    ([*BOA_PAUTA[:2], ("Qual seu filme favorito?", "Cinema")], "nao esta na lista"),
    ([*BOA_PAUTA[:2], ("Qual seu Instagram para o grupo?", "Livros & leitura")], "dado pessoal"),
    ([*BOA_PAUTA[:2], ("Veja https://x.com e comente", "Livros & leitura")], "link"),
    ([*BOA_PAUTA[:2], ("Por que 3 de vocês gostam de café?", "Livros & leitura")], "numeros"),
    ([*BOA_PAUTA[:2], BOA_PAUTA[0]], "diferentes"),
])
def test_pauta_fora_das_regras_e_reprovada(itens, erro):
    r = {"pauta": [{"pergunta": p, "gosto": g} for p, g in itens]}
    assert erro in verificar_pauta(r, [g for g, _ in GOSTOS])


def test_pauta_reprovada_duas_vezes_ou_llm_fora_usa_a_padrao_com_os_gostos_mais_comuns():
    ruim = pauta(*BOA_PAUTA[:2])
    perguntas, origem = gerar_pauta(GOSTOS, "café", llm=LLMFalso(ruim, ruim))
    assert origem == "deterministic" and "Cafés & conversas" in perguntas[0] and "Jogos de tabuleiro" in perguntas[1]
    assert gerar_pauta(GOSTOS, "café", llm=LLMFalso(LLMError("402")))[1] == "deterministic"
    assert gerar_pauta(GOSTOS, "café", llm=None)[1] == "deterministic"


def test_pauta_padrao_completa_tres_perguntas_sem_gostos():
    assert len(pauta_padrao([], "caminhada")) == 3 and "caminhada" in pauta_padrao([], "caminhada")[0]
    assert len(set(pauta_padrao(["Cafés", "cafés"], ""))) == 3
