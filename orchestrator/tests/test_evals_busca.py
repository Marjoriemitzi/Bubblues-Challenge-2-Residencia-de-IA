"""Avaliadores offline da busca: regras em codigo, juiz LLM (com LLM falso) e metricas de convergencia."""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from orchestrator.evals.busca import avaliar_codigo, interpretar_juiz, julgar, mensagens_juiz, resumo
from orchestrator.evals.convergencia import (
    chance_grupo,
    chance_mesmo_slot,
    convergencia,
    estabilidade,
    jaccard,
    resumo_grupo,
)

PERFIL = {"region": "Ceilândia", "maxRadiusKm": 5, "interests": ["Ao ar livre"], "wheelchairRequired": True,
          "noiseTolerance": "baixo", "email": "nao-vai@para.o.juiz"}
INTENCAO = {"status": "VALID", "activity": "caminhada", "region": "Ceilândia · até 5 km", "maxRadiusKm": 5,
            "wheelchairRequired": True}
LOCAIS = [
    {"placeId": "1", "name": "Parque A", "distanceKm": 1.2, "wheelchair": "yes", "matchReason": "perto"},
    {"placeId": "2", "name": "Parque B", "distanceKm": 7.5, "wheelchair": "no", "matchReason": "verde"},
]


def _juiz_json(**extra):
    base = {
        "locais": [
            {"placeId": "1", "pedido": {"nota": 5, "motivo": "ok"}, "perfil": {"nota": 4, "motivo": "ok"}, "violacoes": []},
            {"placeId": "2", "pedido": {"nota": 2, "motivo": "longe"}, "perfil": {"nota": 1, "motivo": "sem acesso"},
             "violacoes": ["acessibilidade", "regiao"]},
        ],
        "intencao": {"nota": 5, "motivo": "fiel"},
        "conjunto": {"nota": 3, "motivo": "um ruim"},
    }
    base.update(extra)
    return json.dumps(base)


class LLMFalso:
    def __init__(self, respostas):
        self.respostas = list(respostas)
        self.chamadas = []

    def chat(self, mensagens, **kw):
        self.chamadas.append((mensagens, kw))
        return SimpleNamespace(content=self.respostas.pop(0))


def test_codigo_mede_raio_e_acessibilidade():
    notas = {n.nome: n.valor for n in avaliar_codigo(PERFIL, INTENCAO, LOCAIS)}
    assert notas == {"busca_tem_resultado": 1.0, "busca_dentro_do_raio": 0.5, "busca_acessibilidade_exigida": 0.5}
    assert {n.nome: n.valor for n in avaliar_codigo(PERFIL, INTENCAO, [])} == {"busca_tem_resultado": 0.0}


def test_juiz_recebe_so_campos_da_avaliacao():
    corpo = mensagens_juiz(PERFIL, "parque pra caminhar", INTENCAO, LOCAIS)[1]["content"]
    assert "Ceilândia" in corpo and "parque pra caminhar" in corpo and "Parque B" in corpo
    assert "nao-vai@para.o.juiz" not in corpo


def test_interpreta_notas_do_juiz():
    notas = {n.nome: n.valor for n in interpretar_juiz(_juiz_json(), ["1", "2"])}
    assert notas["juiz_pedido"] == pytest.approx((1.0 + 0.25) / 2)
    assert notas["juiz_perfil"] == pytest.approx((0.75 + 0.0) / 2)
    assert notas["juiz_sem_violacao"] == 0.5
    assert notas["juiz_intencao"] == 1.0 and notas["juiz_conjunto"] == 0.5
    assert notas["juiz_media"] == pytest.approx((0.625 + 0.375 + 1.0 + 0.5) / 4, abs=1e-4)
    assert notas["juiz_local_pedido:2"] == 0.25


@pytest.mark.parametrize(
    "conteudo",
    [
        _juiz_json(locais=[]),
        _juiz_json(intencao={"nota": 9, "motivo": "x"}),
        json.dumps({**json.loads(_juiz_json()), "locais": [
            {**json.loads(_juiz_json())["locais"][0], "violacoes": ["clima"]}, json.loads(_juiz_json())["locais"][1]]}),
        "nao e json",
    ],
)
def test_formato_invalido_do_juiz(conteudo):
    with pytest.raises((ValueError, KeyError, TypeError)):
        interpretar_juiz(conteudo, ["1", "2"])


def test_julgar_tenta_de_novo_e_desiste():
    llm = LLMFalso(["{}", _juiz_json()])
    notas = julgar(llm, PERFIL, "pedido", INTENCAO, LOCAIS)
    assert any(n.nome == "juiz_media" for n in notas)
    assert llm.chamadas[0][1]["temperature"] == 0.0 and llm.chamadas[0][1]["json_mode"] is True

    falhou = julgar(LLMFalso(["{}", "{}"]), PERFIL, "pedido", INTENCAO, LOCAIS)
    assert [n.nome for n in falhou] == ["juiz_falhou"]
    assert julgar(LLMFalso([]), PERFIL, "pedido", INTENCAO, []) == []


def test_provedor_fora_do_ar_vira_juiz_falhou():
    class Quebrado:
        def chat(self, *_a, **_k):
            raise RuntimeError("erro do provedor (402)")

    notas = julgar(Quebrado(), PERFIL, "pedido", INTENCAO, LOCAIS)
    assert [n.nome for n in notas] == ["juiz_falhou"] and "402" in notas[0].comentario


def test_resumo_ignora_notas_por_local():
    notas = interpretar_juiz(_juiz_json(), ["1", "2"])
    r = resumo({"a": notas, "b": notas})
    assert "juiz_local_pedido:1" not in r and r["juiz_intencao"] == 1.0


# ------------------------------------------------------------------ convergencia
def ex(texto, *ids, rodada=0, **intencao):
    return {"texto": texto, "rodada": rodada, "intencao": intencao, "cards": [{"slot": i} for i in ids]}


def test_jaccard_e_chance_de_par():
    assert jaccard(["a", "b"], ["b", "c"]) == pytest.approx(1 / 3, abs=1e-4)
    assert chance_mesmo_slot(["a", "b", "c"], ["a", "x", "y"], "top1") == 1.0
    assert chance_mesmo_slot(["a", "b", "c"], ["c", "x", "y"], "top1") == 0.0
    assert chance_mesmo_slot(["a", "b", "c"], ["c", "x", "y"], "acaso") == pytest.approx(1 / 9)
    assert chance_mesmo_slot([], ["a"], "acaso") == 0.0


def test_estabilidade_compara_so_a_mesma_frase():
    exs = [ex("f1", "a", "b", activity="cafe"), ex("f1", "a", "c", rodada=1, activity="cafe"), ex("f2", "z", activity="bar")]
    e = estabilidade(exs)
    assert e["pares"] == 1 and e["top1_igual"] == 1.0 and e["jaccard"] == pytest.approx(1 / 3, abs=1e-4)
    assert e["intencao_igual"] == 1.0


def test_convergencia_entre_frases_diferentes():
    exs = [ex("f1", "a", "b", activity="cafe", region="Asa Sul"), ex("f2", "a", "c", activity="cafe", region="Asa Norte"),
           ex("f3", "x", "y", activity="bar", region="Asa Sul")]
    c = convergencia(exs)
    assert c["pares"] == 3
    assert c["algum_slot_em_comum"] == pytest.approx(1 / 3, abs=1e-4)
    assert c["chance_par_top1"] == pytest.approx(1 / 3, abs=1e-4)
    assert c["intencao_campos"]["activity"] == pytest.approx(1 / 3, abs=1e-4)
    assert c["intencao_campos"]["region"] == pytest.approx(1 / 3, abs=1e-4)


def test_chance_de_grupo():
    todos_iguais = [ex(f"f{i}", "a", "b", "c") for i in range(5)]
    assert chance_grupo(todos_iguais, membros=5, escolha="top1") == 1.0
    todos_diferentes = [ex(f"f{i}", f"s{i}") for i in range(5)]
    assert chance_grupo(todos_diferentes, membros=3, escolha="top1") < 0.1
    assert chance_grupo([ex("f", )], membros=5) == 0.0
    assert chance_grupo([]) is None


def test_resumo_do_grupo():
    r = resumo_grupo([ex("f1", "a", "b"), ex("f2", "a"), ex("f3")], membros=4)
    assert r["sem_resultado"] == 1 and r["slots_distintos"] == 2 and r["slot_mais_comum"] == ("a", 2)
    assert "chance_grupo_4_top1" in r and "chance_grupo_4_acaso" in r
