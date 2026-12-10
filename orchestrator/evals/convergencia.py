"""Convergencia do pareamento: pedidos parecidos chegam aos mesmos Slots de Pareamento?

O grupo so se forma quando Membros escolhem o mesmo local, no mesmo dia e turno (ADR-0003). Por isso a
pergunta "as pessoas vao achar par?" vira: parafrases do mesmo desejo (e a mesma frase repetida) devolvem
os mesmos cards?

Cada execucao e um dict com:
  texto, rodada, intencao (campos da InterpretedIntent) e cards: [{"slot": "placeId|dia|turno", "placeId": ...}]

Metricas (todas em [0, 1]):
  estabilidade  mesma frase repetida: Jaccard dos slots e top-1 igual (efeito da temperatura / nao determinismo).
  convergencia  frases diferentes do mesmo grupo: ha slot em comum, Jaccard, top-1 igual e concordancia de
                cada campo da intencao.
  chance_par    probabilidade de 2 Membros cairem no mesmo slot, se cada um escolhe o 1o card ou um dos cards
                ao acaso.
  chance_grupo  simulacao: N Membros com frases do grupo; chance de algum slot juntar o quorum minimo (3).
"""

from __future__ import annotations

import random
from collections import Counter
from itertools import combinations
from typing import Any, Dict, List, Optional, Sequence

CAMPOS_INTENCAO = ("activity", "targetCategory", "when", "region", "noiseTolerance", "wheelchairRequired")


def jaccard(a: Sequence[str], b: Sequence[str]) -> float:
    sa, sb = set(a), set(b)
    return len(sa & sb) / len(sa | sb) if sa | sb else 1.0


def slots(execucao: Dict[str, Any]) -> List[str]:
    return [c["slot"] for c in execucao.get("cards") or []]


def _media(valores: Sequence[float]) -> Optional[float]:
    return round(sum(valores) / len(valores), 4) if valores else None


def chance_mesmo_slot(a: Sequence[str], b: Sequence[str], escolha: str) -> float:
    """P(dois Membros no mesmo slot). escolha='top1': cada um pega o 1o card; 'acaso': um card qualquer."""
    if not a or not b:
        return 0.0
    if escolha == "top1":
        return 1.0 if a[0] == b[0] else 0.0
    pa, pb = Counter(a), Counter(b)
    return sum(pa[s] / len(a) * pb[s] / len(b) for s in pa)


def _pares(execucoes: Sequence[Dict[str, Any]], mesma_frase: bool) -> List[tuple]:
    return [(x, y) for x, y in combinations(execucoes, 2) if (x["texto"] == y["texto"]) == mesma_frase]


def estabilidade(execucoes: Sequence[Dict[str, Any]]) -> Dict[str, Optional[float]]:
    pares = _pares(execucoes, mesma_frase=True)
    return {
        "pares": len(pares),
        "jaccard": _media([jaccard(slots(x), slots(y)) for x, y in pares]),
        "top1_igual": _media([chance_mesmo_slot(slots(x), slots(y), "top1") for x, y in pares]),
        "intencao_igual": _media([
            1.0 if all(x["intencao"].get(c) == y["intencao"].get(c) for c in CAMPOS_INTENCAO) else 0.0
            for x, y in pares
        ]),
    }


def convergencia(execucoes: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    pares = _pares(execucoes, mesma_frase=False)
    campos = {
        c: _media([1.0 if x["intencao"].get(c) == y["intencao"].get(c) else 0.0 for x, y in pares])
        for c in CAMPOS_INTENCAO
    }
    return {
        "pares": len(pares),
        "algum_slot_em_comum": _media([1.0 if set(slots(x)) & set(slots(y)) else 0.0 for x, y in pares]),
        "jaccard": _media([jaccard(slots(x), slots(y)) for x, y in pares]),
        "chance_par_top1": _media([chance_mesmo_slot(slots(x), slots(y), "top1") for x, y in pares]),
        "chance_par_acaso": _media([chance_mesmo_slot(slots(x), slots(y), "acaso") for x, y in pares]),
        "intencao_campos": campos,
    }


def chance_grupo(execucoes: Sequence[Dict[str, Any]], membros: int = 5, quorum: int = 3,
                 escolha: str = "acaso", simulacoes: int = 4000, semente: int = 7) -> Optional[float]:
    """Simula `membros` pessoas, cada uma com uma execucao sorteada do grupo, escolhendo um card.

    Devolve a fracao das simulacoes em que algum slot junta `quorum` ou mais pessoas.
    """
    com_cards = [e for e in execucoes if slots(e)]
    if not com_cards:
        return 0.0 if execucoes else None
    rng = random.Random(semente)
    sucesso = 0
    for _ in range(simulacoes):
        escolhidos = Counter()
        for _m in range(membros):
            s = slots(rng.choice(com_cards))
            escolhidos[s[0] if escolha == "top1" else rng.choice(s)] += 1
        if max(escolhidos.values()) >= quorum:
            sucesso += 1
    return round(sucesso / simulacoes, 4)


def resumo_grupo(execucoes: Sequence[Dict[str, Any]], membros: int = 5) -> Dict[str, Any]:
    distintos = Counter(s for e in execucoes for s in slots(e))
    return {
        "execucoes": len(execucoes),
        "sem_resultado": sum(1 for e in execucoes if not slots(e)),
        "slots_distintos": len(distintos),
        "slot_mais_comum": distintos.most_common(1)[0] if distintos else None,
        "estabilidade": estabilidade(execucoes),
        "convergencia": convergencia(execucoes),
        f"chance_grupo_{membros}_top1": chance_grupo(execucoes, membros, escolha="top1"),
        f"chance_grupo_{membros}_acaso": chance_grupo(execucoes, membros, escolha="acaso"),
    }
