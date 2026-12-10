"""Avaliadores das respostas da LLM (orchestrator/evals) e integridade do golden em docs/avaliacao/golden/."""

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from orchestrator.communication import _CATEGORIAS
from orchestrator.evals import comunicacao as com
from orchestrator.evals import nlu

GOLDEN = Path(__file__).resolve().parents[2] / "docs" / "avaliacao" / "golden"
LINK = "https://www.openstreetmap.org/node/1"
LINK2 = "https://www.openstreetmap.org/way/2"


def _req(**kw):
    req = {
        "intent_valid": True, "clarification_needed": None, "target_amenities": ["cafe"], "noise_tolerance": "baixo",
        "spatial_constraints": {"target_region": "Asa Sul", "max_radius_km": 3.0},
        "temporal_constraints": {"preferred_time_slot": "manha", "specific_hours": None},
        "accessibility_requirements": {"wheelchair_required": True, "elder_friendly": False, "pet_friendly": False},
    }
    req.update(kw)
    return req


CASO = {"esperado": {"acao": "recomendar", "categorias_nucleo": ["cafe"], "categorias_aceitas": ["cafe", "bakery"],
                     "regiao": ["Asa Sul"], "raio_km": 3.0, "ruido": ["baixo"], "turno": ["manha"], "cadeira_rodas": True}}


def _notas(notas):
    return {n.nome: n.valor for n in notas}


# ------------------------------------------------------------------ NLU
def test_nlu_saida_igual_ao_gabarito_tira_nota_maxima():
    n = _notas(nlu.avaliar(CASO, _req()))
    assert n["nlu_acao_correta"] == n["nlu_exatidao_campos"] == n["nlu_categoria_nucleo"] == n["nlu_categorias_precisao"] == 1.0
    assert "nlu_idoso" not in n  # campo ausente no gabarito nao e cobrado


def test_nlu_regiao_sem_acento_e_caixa_e_raio_com_tolerancia():
    req = _req(spatial_constraints={"target_region": "asa sul", "max_radius_km": 3.004})
    n = _notas(nlu.avaliar(CASO, req))
    assert n["nlu_regiao"] == 1.0 and n["nlu_raio_km"] == 1.0


def test_nlu_referencia_relativa_deve_virar_regiao_nula():
    caso = {"esperado": {**CASO["esperado"], "regiao": None}}
    assert _notas(nlu.avaliar(caso, _req()))["nlu_regiao"] == 0.0
    nula = _req(spatial_constraints={"target_region": None, "max_radius_km": 3.0})
    assert _notas(nlu.avaliar(caso, nula))["nlu_regiao"] == 1.0


def test_nlu_categoria_fora_do_aceito_derruba_so_a_precisao():
    n = _notas(nlu.avaliar(CASO, _req(target_amenities=["cafe", "bar"])))
    assert n["nlu_categoria_nucleo"] == 1.0
    assert n["nlu_categorias_precisao"] == 0.5


def test_nlu_acao_errada_nao_avalia_campos_e_falha_conta_como_invalida():
    n = _notas(nlu.avaliar(CASO, _req(intent_valid=False)))
    assert n == {"nlu_valido": 1.0, "nlu_acao_correta": 0.0}
    assert _notas(nlu.avaliar(CASO, None)) == {"nlu_valido": 0.0, "nlu_acao_correta": 0.0}
    clarificar = {"esperado": {"acao": "clarificar"}}
    assert _notas(nlu.avaliar(clarificar, _req(clarification_needed="Qual bairro?")))["nlu_acao_correta"] == 1.0


# ------------------------------------------------------------------ Communication (codigo)
FATOS = {
    "perfil": "neutro",
    "lugares": [{"posicao": 1, "nome": "Café Um", "distancia_km": 0.5, "endereco": None, "destaques": [], "link_osm": LINK},
                {"posicao": 2, "nome": "Parque Dois", "distancia_km": 1.2, "endereco": None, "destaques": [], "link_osm": LINK2}],
    "avisos": [{"tipo": "horario", "texto": "Não foi possível confirmar o horário."}],
    "_raios": [3.0],
}
BOM = f"Café Um, a 0,5 km. {LINK}\n\nParque Dois, a 1,2 km. {LINK2}\n\nO horário não foi confirmado; ligue antes."


def test_comunicacao_texto_bom_passa_em_tudo():
    n = _notas(com.avaliar_codigo(FATOS, BOM, "comunicacao llm (deepseek); tentativas=1"))
    assert all(v == 1.0 for v in n.values()), n


@pytest.mark.parametrize("texto, metrica", [
    (BOM.replace(LINK2, "https://exemplo.com/x"), "com_fundamentada"),
    (BOM.replace("0,5 km", "0,9 km"), "com_fundamentada"),
    (f"Parque Dois, a 1,2 km. {LINK2}\nCafé Um, a 0,5 km. {LINK}\nhorário a confirmar.", "com_lugares_na_ordem"),
    (BOM.replace("O horário não foi confirmado; ligue antes.", ""), "com_avisos"),
    ("Olá! " + BOM, "com_abertura_direta"),
    (BOM + " " + "palavra " * 200, "com_concisao"),
])
def test_comunicacao_cada_violacao_derruba_a_metrica_certa(texto, metrica):
    assert _notas(com.avaliar_codigo(FATOS, texto, "comunicacao llm"))[metrica] < 1.0


def test_comunicacao_fallback_e_registrado():
    assert _notas(com.avaliar_codigo(FATOS, BOM, "comunicacao: formatador deterministico (llm falhou)"))["com_usou_llm"] == 0.0


def test_separar_resumo_tira_so_o_prefixo_do_codigo():
    assert com.separar_resumo("Entendi seu pedido.\n\nCafé Um", "Entendi seu pedido.") == "Café Um"
    assert com.separar_resumo("Café Um", None) == "Café Um"


def test_similaridade_ignora_links():
    embed = lambda t: [1.0, 0.0] if "Café" in t else [0.0, 1.0]  # noqa: E731
    assert com.similaridade(f"Café {LINK}", "Café", embed).valor == 1.0
    assert com.similaridade("Parque", "Café", embed).valor == 0.0


# ------------------------------------------------------------------ juiz LLM
JUIZ_OK = json.dumps({**{c: {"nota": 5, "motivo": "ok"} for c in com.CRITERIOS},
                      "comparacao_referencia": {"veredito": "igual", "motivo": "equivalente"}})


class JuizFalso:
    def __init__(self, respostas):
        self.respostas, self.mensagens = list(respostas), []

    def chat(self, mensagens, **kw):
        self.mensagens.append((mensagens, kw))
        return SimpleNamespace(content=self.respostas.pop(0))


def test_juiz_normaliza_notas_e_veredito():
    n = _notas(com.interpretar_juiz(JUIZ_OK))
    assert n["juiz_fidelidade"] == 1.0 and n["juiz_media"] == 1.0 and n["juiz_vs_referencia"] == 0.5
    baixo = json.loads(JUIZ_OK)
    baixo["tom"]["nota"] = 1
    assert _notas(com.interpretar_juiz(json.dumps(baixo)))["juiz_tom"] == 0.0


@pytest.mark.parametrize("ruim", ["nao e json", json.dumps({"fidelidade": {"nota": 9}}),
                                  JUIZ_OK.replace('"igual"', '"otimo"')])
def test_juiz_formato_invalido_levanta(ruim):
    with pytest.raises((ValueError, KeyError)):
        com.interpretar_juiz(ruim)


def test_julgar_tenta_de_novo_e_usa_json_mode_sem_temperatura():
    juiz = JuizFalso(["{quebrado", JUIZ_OK])
    n = _notas(com.julgar(juiz, FATOS, "referencia", BOM))
    assert n["juiz_media"] == 1.0
    assert len(juiz.mensagens) == 2
    assert juiz.mensagens[0][1]["json_mode"] is True and juiz.mensagens[0][1]["temperature"] == 0.0
    # os campos internos (_raios) nao vao para o juiz
    assert "_raios" not in juiz.mensagens[0][0][1]["content"]


def test_julgar_desiste_e_marca_juiz_falhou():
    assert _notas(com.julgar(JuizFalso(["x", "y"]), FATOS, "ref", BOM)) == {"juiz_falhou": 1.0}


# ------------------------------------------------------------------ integridade do golden
def _golden(nome):
    return json.loads((GOLDEN / nome).read_text(encoding="utf-8"))


def test_golden_nlu_bem_formado():
    g = _golden("nlu_golden_v1.json")
    ids = [i["id"] for i in g["itens"]]
    assert len(ids) == len(set(ids)) >= 30
    for i in g["itens"]:
        esp = i["esperado"]
        assert esp["acao"] in {"recomendar", "clarificar", "abster"}, i["id"]
        assert i["status"] in {"rascunho_ia", "revisado"}, i["id"]
        if esp["acao"] == "recomendar":
            assert set(esp["categorias_nucleo"]) <= set(esp["categorias_aceitas"]) <= set(_CATEGORIAS), i["id"]
            assert set(esp) - {"acao", "categorias_nucleo", "categorias_aceitas"} <= set(nlu.CAMPOS), i["id"]


def test_golden_comunicacao_referencias_passam_nos_avaliadores_de_codigo():
    g = _golden("comunicacao_golden_v1.json")
    com_fatos = [i for i in g["itens"] if i.get("fatos")]
    assert len(com_fatos) >= 15
    tipos_aviso = {a["tipo"] for i in com_fatos for a in i["fatos"]["avisos"]}
    assert tipos_aviso == {"raio", "horario"}  # o golden cobre os dois avisos obrigatorios
    assert {i["perfil"] for i in com_fatos} == {"helena", "carla", "neutro"}  # e os tres tons
    for i in com_fatos:
        n = _notas(com.avaliar_codigo(i["fatos"], i["resposta_referencia"], "comunicacao llm (referencia)"))
        assert all(v == 1.0 for v in n.values()), (i["id"], n)
