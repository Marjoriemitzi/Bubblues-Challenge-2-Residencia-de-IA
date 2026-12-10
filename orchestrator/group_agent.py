"""Group_Agent (LLM): entre o Retrieval e o Communication, ajuda o Membro a FORMAR grupo.

    nlu -> retrieval (+ gate RNF01) -> group_agent -> communication_agent

Recebe os lugares ja auditados que o Membro vai ver (os 3 cards da pagina) e quantas pessoas ja estao no Slot de
Pareamento em formacao de cada um (mesmo dia e turno, `contar_slots`, injetado pelo backend). Devolve um
`GroupPlan`:
  - qual card destacar e por que (o 1o da busca, ou um com gente no slot: e onde o grupo se forma mais rapido);
  - uma pauta de quebra-gelo (3 perguntas) para o local em destaque, ligada a atividade e aos interesses.

O que o modelo pode dizer e controlado em codigo, como no Communication:
  - o destaque so pode ser o 1o card ou um card com slot aberto;
  - o motivo so cita numeros que existem nos dados (pessoas no slot, distancias) e nenhum link;
  - a pauta tem 3 perguntas curtas, sem link.
Reprovou: o modelo recebe o motivo e tenta de novo; esgotou ou o LLM falhou: plano deterministico (sem LLM).
O agente nunca levanta excecao: sem plano de grupo a busca continua valendo (o Communication responde sem ele).
Contagens apenas: quem esta no slot nunca chega aqui.
"""

from __future__ import annotations

import json
import os
import re
from typing import Any, Callable, Dict, List, Optional, Sequence

from .communication import _get
from .contracts import GroupPlan
from .state import AgentState

CARDS_POR_PAGINA = 3
MAX_MOTIVO = 200
MAX_PERGUNTA = 160

SISTEMA = """Voce e o Group Agent do Bubbles, que forma grupos de 3 a 8 pessoas para encontros presenciais em espacos
publicos do Distrito Federal. Recebe os lugares que o Membro vai ver (ja verificados) e quantas pessoas ja estao no
grupo em formacao de cada um, no mesmo dia e turno do pedido.

Responda SOMENTE um JSON: {"destaque": "<place_id>", "motivo": "<texto>", "pauta": ["<p1>", "<p2>", "<p3>"]}

REGRAS (inviolaveis)
1. `destaque` e o place_id do 1o lugar da lista OU de um lugar com pessoas_no_grupo > 0. Entre esses, prefira o que
   ja tem gente (o grupo se forma mais rapido), a menos que o 1o seja claramente mais adequado ao pedido.
2. `motivo`: uma frase curta (ate 200 caracteres) para o Membro, em portugues do Brasil. Use so os dados recebidos.
   Se citar numero, use exatamente o que veio (pessoas_no_grupo ou distancia_km). Nunca diga quem sao as pessoas,
   nunca invente caracteristica do lugar, nunca escreva link.
3. `pauta`: 3 perguntas abertas e curtas (ate 160 caracteres cada) para quebrar o gelo no encontro, ligadas a
   atividade e aos interesses. Nada de dado pessoal, nada de pergunta intima, nada de link."""

_RE_URL = re.compile(r"https?://|www\.", re.I)
_RE_NUM = re.compile(r"\d+(?:[.,]\d+)?")


def _seguro(contar_slots: Optional[Callable[[Sequence[str]], Dict[str, int]]], ids: List[str]) -> Dict[str, int]:
    if contar_slots is None or not ids:
        return {}
    try:
        return {str(k): int(v) for k, v in (contar_slots(ids) or {}).items() if str(k) in ids and int(v) > 0}
    except Exception:  # noqa: BLE001 - sem contagem o plano so perde o sinal de grupo
        return {}


def lugares_da_pagina(state: AgentState, offset: int = 0) -> List[Dict[str, Any]]:
    """Os cards que o Membro vai ver: itens da busca com evidencia aprovada, na ordem da busca."""
    aprovados = {_get(e, "place_id") for e in (state.get("evidence_records") or [])
                 if _get(_get(e, "integrity_test", {}), "passed", False)}
    itens = [i for i in (_get(state.get("search_response"), "items", []) or []) if _get(i, "place_id") in aprovados]
    pagina = itens[offset * CARDS_POR_PAGINA:(offset + 1) * CARDS_POR_PAGINA]
    return [{"place_id": str(_get(i, "place_id")), "nome": _get(i, "name"), "tipo": _get(i, "amenity"),
             "distancia_km": round(float(_get(i, "distance_km", 0) or 0), 2)} for i in pagina]


def plano_deterministico(lugares: List[Dict[str, Any]], slots: Dict[str, int]) -> Dict[str, Any]:
    """Destaca o card com mais gente no slot (empate: o da frente); sem slot aberto, o 1o card."""
    if not lugares:
        return GroupPlan(open_slots=slots).model_dump()
    com_gente = sorted((l for l in lugares if slots.get(l["place_id"])), key=lambda l: -slots[l["place_id"]])
    if com_gente:
        alvo, n = com_gente[0], slots[com_gente[0]["place_id"]]
        motivo = (f"{n} pessoa já entrou no grupo deste local para o mesmo dia e turno." if n == 1
                  else f"{n} pessoas já entraram no grupo deste local para o mesmo dia e turno.")
    else:
        alvo, motivo = lugares[0], "É o local mais alinhado ao seu pedido; você pode abrir o grupo dele."
    return GroupPlan(highlight_place_id=alvo["place_id"], highlight_reason=motivo, open_slots=slots).model_dump()


def _numeros_permitidos(lugares: List[Dict[str, Any]], slots: Dict[str, int]) -> set:
    ok = {str(n) for n in slots.values()} | {"3", "8"}  # 3 a 8 pessoas: tamanho do grupo
    for l in lugares:
        d = l["distancia_km"]
        for v in {f"{d:g}", f"{d:.1f}", f"{d:.2f}"}:
            ok |= {v, v.replace(".", ",")}
    return ok


def verificar(resposta: Dict[str, Any], lugares: List[Dict[str, Any]], slots: Dict[str, int]) -> Optional[str]:
    """None se o plano do modelo respeita as regras; senao, o motivo (volta ao modelo)."""
    if not isinstance(resposta, dict):
        return "a resposta deve ser um objeto JSON"
    destaque, motivo, pauta = resposta.get("destaque"), resposta.get("motivo"), resposta.get("pauta")
    permitidos = {lugares[0]["place_id"]} | {pid for pid, n in slots.items() if n > 0}
    if str(destaque) not in permitidos:
        return f"destaque deve ser um destes place_id: {sorted(permitidos)}"
    if not isinstance(motivo, str) or not motivo.strip() or len(motivo) > MAX_MOTIVO:
        return f"motivo deve ser uma frase de ate {MAX_MOTIVO} caracteres"
    if _RE_URL.search(motivo):
        return "motivo nao pode ter link"
    ok = _numeros_permitidos(lugares, slots)
    for num in _RE_NUM.findall(motivo):
        if num not in ok:
            return f"o numero {num} do motivo nao existe nos dados"
    if not isinstance(pauta, list) or len(pauta) != 3:
        return "pauta deve ter exatamente 3 perguntas"
    for p in pauta:
        if not isinstance(p, str) or not 8 <= len(p.strip()) <= MAX_PERGUNTA or _RE_URL.search(p):
            return f"cada pergunta da pauta deve ter de 8 a {MAX_PERGUNTA} caracteres, sem link"
    return None


class GroupAgent:
    """Callable `AgentState -> {"group_plan": ...}`. `llm=None` = so o plano deterministico."""

    def __init__(self, llm: Any = None, contar_slots: Optional[Callable[[Sequence[str]], Dict[str, int]]] = None,
                 interesses: Sequence[str] = (), offset: int = 0, max_tentativas: int = 2):
        self.llm = llm
        self.contar_slots = contar_slots
        self.interesses = [str(i) for i in interesses][:6]
        self.offset = offset
        self.max_tentativas = max_tentativas

    def __call__(self, state: AgentState) -> Dict[str, Any]:
        lugares = lugares_da_pagina(state, self.offset)
        slots = _seguro(self.contar_slots, [l["place_id"] for l in lugares])
        base = plano_deterministico(lugares, slots)
        if not lugares:
            return {"group_plan": base, "note": "grupo: sem lugares aprovados"}
        if self.llm is None:
            return {"group_plan": base, "note": f"grupo: deterministico; com_slot={len(slots)}"}

        req = state.get("structured_request")
        fatos = {
            "pedido": {"atividade": _get(req, "activity"), "vibe": _get(req, "vibe"),
                       "turno": _get(_get(req, "temporal_constraints", {}), "preferred_time_slot")},
            "interesses": self.interesses,
            "lugares": [{**l, "pessoas_no_grupo": slots.get(l["place_id"], 0)} for l in lugares],
        }
        mensagens: List[Dict[str, Any]] = [{"role": "system", "content": SISTEMA},
                                           {"role": "user", "content": json.dumps(fatos, ensure_ascii=False)}]
        problema = ""
        for tentativa in range(1, self.max_tentativas + 1):
            try:
                msg = self.llm.chat(mensagens, json_mode=True, temperature=0.2, max_tokens=500)
            except Exception as exc:  # noqa: BLE001 - LLM fora do ar: plano deterministico
                return {"group_plan": base, "note": f"grupo: deterministico (llm falhou: {type(exc).__name__})"}
            texto = (msg.content or "").strip()
            try:
                resposta = json.loads(texto)
            except json.JSONDecodeError:
                resposta, problema = None, "JSON invalido"
            else:
                problema = verificar(resposta, lugares, slots) or ""
            if resposta is not None and not problema:
                plano = GroupPlan(highlight_place_id=str(resposta["destaque"]), highlight_reason=resposta["motivo"].strip(),
                                  open_slots=slots, icebreakers=[p.strip() for p in resposta["pauta"]], source="llm")
                return {"group_plan": plano.model_dump(),
                        "note": f"grupo llm ({getattr(self.llm, 'model', '?')}); tentativas={tentativa}; com_slot={len(slots)}"}
            mensagens += [{"role": "assistant", "content": texto},
                          {"role": "user", "content": f"Reprovado na verificacao: {problema}. Responda o JSON inteiro de novo."}]
        return {"group_plan": base, "note": f"grupo: deterministico (reprovado: {problema[:60]})"}


def criar_grupo(modo: Optional[str] = None, llm: Any = None, **kw: Any) -> GroupAgent:
    """`GROUP_AGENT_MODE=llm` (padrao; sem DEEPSEEK_API_KEY cai no deterministico) ou `deterministic`."""
    explicito = bool(modo or os.getenv("GROUP_AGENT_MODE"))
    modo = (modo or os.getenv("GROUP_AGENT_MODE") or "llm").strip().lower()
    if modo not in ("llm", "deterministic"):
        raise ValueError(f"GROUP_AGENT_MODE invalido: {modo!r}; use 'llm' ou 'deterministic'")
    if modo == "llm" and llm is None:
        from .llm_client import LLMClient, LLMError  # noqa: PLC0415

        try:
            llm = LLMClient()
        except LLMError:
            if explicito:
                raise
            llm = None
    return GroupAgent(llm if modo == "llm" else None, **kw)
