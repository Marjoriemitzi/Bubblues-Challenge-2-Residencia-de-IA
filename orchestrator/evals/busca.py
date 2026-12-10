"""Avaliacao offline da busca: as recomendacoes servidas pela API contra o pedido e o Perfil Base.

Nao roda a cada pedido: e para teste e para comparar versoes (runner: scripts/avaliacao/avaliar_busca.py).

Duas camadas, como no eval do Communication:
  1. Codigo (deterministico): veio resultado, raio respeitado e acessibilidade exigida (hard filter).
  2. Juiz LLM com rubrica fechada, por local (aderencia ao pedido e ao perfil, restricoes violadas) e do
     conjunto (interpretacao do pedido e utilidade do trio). O juiz padrao e o mesmo modelo que interpreta
     e busca (vies de autoavaliacao): as regras objetivas ficam no codigo e o modelo do juiz pode ser trocado.
"""

from __future__ import annotations

import json
from typing import Any, Dict, List, Optional, Sequence

from . import Nota, media

CRITERIOS_LOCAL = ("pedido", "perfil")
CRITERIOS_CONJUNTO = ("intencao", "conjunto")
RESTRICOES = ("acessibilidade", "ruido", "regiao", "horario", "categoria")


# ------------------------------------------------------------------ codigo
def avaliar_codigo(perfil: Dict[str, Any], intencao: Dict[str, Any], locais: Sequence[Dict[str, Any]]) -> List[Nota]:
    """Scores deterministicos sobre o que a API devolveu (VerifiedVenue em camelCase)."""
    notas = [Nota("busca_tem_resultado", 1.0 if locais else 0.0, f"{len(locais)} locais")]
    if not locais:
        return notas

    raio = float(intencao.get("maxRadiusKm") or perfil.get("maxRadiusKm") or 5.0)
    dentro = [l for l in locais if float(l.get("distanceKm") or 0.0) <= raio + 0.05]
    notas.append(Nota("busca_dentro_do_raio", len(dentro) / len(locais),
                      f"{len(dentro)}/{len(locais)} ate {raio:g} km: " + ", ".join(f"{l.get('distanceKm')}" for l in locais)))

    if intencao.get("wheelchairRequired") or perfil.get("wheelchairRequired"):
        ok = [l for l in locais if l.get("wheelchair") == "yes"]
        notas.append(Nota("busca_acessibilidade_exigida", len(ok) / len(locais),
                          f"{len(ok)}/{len(locais)} com acesso para cadeira de rodas"))
    return notas


# ------------------------------------------------------------------ juiz LLM
SISTEMA_JUIZ = """Voce e um avaliador rigoroso de um sistema que recomenda espacos publicos do Distrito Federal
para encontros presenciais de grupos pequenos (3 a 8 pessoas). Recebe o PERFIL BASE do membro, o PEDIDO dele, a
INTERPRETACAO que o sistema fez do pedido e os LOCAIS recomendados (dados verificados do catalogo).

Avalie SOMENTE com esses dados. Nao premie nome famoso nem descricao elogiosa; o motivo (matchReason) foi escrito
pelo proprio sistema e nao e prova. Na duvida entre duas notas, de a menor.

Para cada local (pelo placeId), notas de 1 a 5:
- pedido: atende a atividade, o clima (vibe), o horario e a regiao pedidos. 1 = nada a ver; 5 = exatamente o pedido.
- perfil: combina com os interesses, a tolerancia a ruido, a sociabilidade e o estilo de conversa do perfil.
- violacoes: lista das restricoes duras violadas, dentre "acessibilidade" (cadeira de rodas exigida e local sem
  acesso "yes"), "ruido" (local mais barulhento que o tolerado), "regiao" (fora da regiao/raio pedidos),
  "horario" (fechado no horario pedido) e "categoria" (tipo de lugar incompativel com a atividade). [] se nenhuma.

Para o conjunto, notas de 1 a 5:
- intencao: a INTERPRETACAO captou o pedido (atividade, clima, quando, onde, acessibilidade) sem inventar.
- conjunto: o trio e util para decidir (opcoes boas, ordem faz sentido, nao repete o mesmo tipo sem motivo).

Responda SOMENTE com JSON no formato:
{"locais": [{"placeId": "...", "pedido": {"nota": 1-5, "motivo": "..."}, "perfil": {"nota": 1-5, "motivo": "..."},
  "violacoes": []}],
 "intencao": {"nota": 1-5, "motivo": "..."}, "conjunto": {"nota": 1-5, "motivo": "..."}}"""

_CAMPOS_PERFIL = ("region", "maxRadiusKm", "interests", "sociability", "conversationStyle", "frequency",
                  "wheelchairRequired", "noiseTolerance")
_CAMPOS_INTENCAO = ("status", "reason", "activity", "vibe", "noiseTolerance", "when", "region", "maxRadiusKm",
                    "wheelchairRequired", "targetCategory")
_CAMPOS_LOCAL = ("placeId", "name", "kind", "amenity", "categories", "region", "address", "distanceKm", "hoursRange",
                 "openUntil", "noiseLevel", "wheelchair", "googleRating", "vibe", "matchReason")


def _so(d: Dict[str, Any], campos: Sequence[str]) -> Dict[str, Any]:
    return {c: d.get(c) for c in campos if c in d}


def mensagens_juiz(perfil: Dict[str, Any], pedido: str, intencao: Dict[str, Any],
                   locais: Sequence[Dict[str, Any]]) -> List[Dict[str, str]]:
    corpo = (
        f"PERFIL BASE:\n{json.dumps(_so(perfil, _CAMPOS_PERFIL), ensure_ascii=False)}\n\n"
        f"PEDIDO:\n{pedido}\n\n"
        f"INTERPRETACAO:\n{json.dumps(_so(intencao, _CAMPOS_INTENCAO), ensure_ascii=False)}\n\n"
        f"LOCAIS:\n{json.dumps([_so(l, _CAMPOS_LOCAL) for l in locais], ensure_ascii=False, indent=1)}"
    )
    return [{"role": "system", "content": SISTEMA_JUIZ}, {"role": "user", "content": corpo}]


def _nota(bloco: Any, nome: str) -> int:
    bruto = int(bloco[nome]["nota"])
    if not 1 <= bruto <= 5:
        raise ValueError(f"nota fora de 1-5 em {nome}: {bruto}")
    return bruto


def interpretar_juiz(conteudo: str, place_ids: Sequence[str]) -> List[Nota]:
    """JSON do juiz -> notas em [0, 1]. Levanta ValueError se faltar local ou campo."""
    dados = json.loads(conteudo)
    por_id = {str(l.get("placeId")): l for l in dados.get("locais") or []}
    faltando = [p for p in place_ids if str(p) not in por_id]
    if faltando:
        raise ValueError(f"juiz nao avaliou os locais {faltando}")

    notas: List[Nota] = []
    medias: Dict[str, List[float]] = {c: [] for c in CRITERIOS_LOCAL}
    violacoes: List[str] = []
    for pid in place_ids:
        bloco = por_id[str(pid)]
        for c in CRITERIOS_LOCAL:
            v = (_nota(bloco, c) - 1) / 4
            medias[c].append(v)
            notas.append(Nota(f"juiz_local_{c}:{pid}", v, str(bloco[c].get("motivo", ""))[:300]))
        for item in bloco.get("violacoes") or []:
            if str(item) not in RESTRICOES:
                raise ValueError(f"violacao desconhecida: {item}")
            violacoes.append(f"{pid}:{item}")

    for c in CRITERIOS_LOCAL:
        notas.append(Nota(f"juiz_{c}", round(media(medias[c]) or 0.0, 4)))
    notas.append(Nota("juiz_sem_violacao", 1.0 - len({v.split(':')[0] for v in violacoes}) / len(place_ids),
                      ", ".join(violacoes) or "nenhuma"))
    for c in CRITERIOS_CONJUNTO:
        notas.append(Nota(f"juiz_{c}", (_nota(dados, c) - 1) / 4, str(dados[c].get("motivo", ""))[:300]))
    principais = [n.valor for n in notas if n.nome in {"juiz_pedido", "juiz_perfil", "juiz_intencao", "juiz_conjunto"}]
    notas.append(Nota("juiz_media", round(media(principais) or 0.0, 4)))
    return notas


def julgar(llm: Any, perfil: Dict[str, Any], pedido: str, intencao: Dict[str, Any],
           locais: Sequence[Dict[str, Any]], tentativas: int = 2) -> List[Nota]:
    """Chama o juiz (json_mode, temperatura 0). Sem locais nao ha o que julgar; formato invalido: tenta de novo."""
    if not locais:
        return []
    mensagens = mensagens_juiz(perfil, pedido, intencao, locais)
    ids = [str(l["placeId"]) for l in locais]
    erro = ""
    for _ in range(tentativas):
        try:
            msg = llm.chat(mensagens, json_mode=True, temperature=0.0, max_tokens=1600)
        except Exception as exc:  # provedor fora do ar ou sem saldo: registra e segue para o proximo caso
            return [Nota("juiz_falhou", 1.0, f"{type(exc).__name__}: {str(exc)[:160]}")]
        try:
            return interpretar_juiz(msg.content, ids)
        except (ValueError, KeyError, TypeError) as exc:
            erro = f"{type(exc).__name__}: {str(exc)[:120]}"
            mensagens = mensagens + [{"role": "assistant", "content": msg.content or ""},
                                     {"role": "user", "content": f"Formato invalido ({erro}). Responda so com o JSON pedido."}]
    return [Nota("juiz_falhou", 1.0, erro)]


def resumo(notas_por_caso: Dict[str, List[Nota]], nomes: Optional[Sequence[str]] = None) -> Dict[str, float]:
    """Media de cada nota (sem as notas por local) sobre os casos."""
    acumulado: Dict[str, List[float]] = {}
    for notas in notas_por_caso.values():
        for n in notas:
            if ":" in n.nome or (nomes and n.nome not in nomes):
                continue
            acumulado.setdefault(n.nome, []).append(n.valor)
    return {k: round(media(v) or 0.0, 4) for k, v in sorted(acumulado.items())}
