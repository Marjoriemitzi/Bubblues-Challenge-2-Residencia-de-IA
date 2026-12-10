"""Group_Agent (LLM): ajuda o Membro a FORMAR grupo, em dois momentos.

1) Na busca (no do grafo, entre o Retrieval e o Communication): qual card destacar.
2) Perto do encontro (`gerar_pauta`, chamado pelo backend quando a pauta e liberada, 30 min antes): a Pauta
   Quebra-Gelo do grupo, a partir dos gostos das pessoas que estao nele (contagens, nunca quem gosta de que).


    nlu -> retrieval (+ gate RNF01) -> group_agent -> communication_agent

Recebe os lugares ja auditados que o Membro vai ver (os 3 cards da pagina) e quantas pessoas ja estao no Slot de
Pareamento em formacao de cada um (mesmo dia e turno, `contar_slots`, injetado pelo backend). Devolve um
`GroupPlan`: qual card destacar e por que (o 1o da busca, ou um com gente no slot: e onde o grupo se forma
mais rapido).

O que o modelo pode dizer e controlado em codigo, como no Communication:
  - o destaque so pode ser o 1o card ou um card com slot aberto;
  - o motivo so cita numeros que existem nos dados (pessoas no slot, distancias) e nenhum link.
Reprovou: o modelo recebe o motivo e tenta de novo; esgotou ou o LLM falhou: plano deterministico (sem LLM).
O agente nunca levanta excecao: sem plano de grupo a busca continua valendo (o Communication responde sem ele).
Contagens apenas: quem esta no slot nunca chega aqui.
"""

from __future__ import annotations

import json
import os
import re
import time
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from .communication import _get
from .contracts import GroupPlan
from .state import AgentState

CARDS_POR_PAGINA = 3
MAX_MOTIVO = 200
MAX_PERGUNTA = 160

SISTEMA = """Voce e o Group Agent do Bubbles, que forma grupos de 3 a 8 pessoas para encontros presenciais em espacos
publicos do Distrito Federal. Recebe os lugares que o Membro vai ver (ja verificados) e quantas pessoas ja estao no
grupo em formacao de cada um, no mesmo dia e turno do pedido.

Responda SOMENTE um JSON: {"destaque": "<place_id>", "motivo": "<texto>"}

REGRAS (inviolaveis)
1. `destaque` e o place_id do 1o lugar da lista OU de um lugar com pessoas_no_grupo > 0. Entre esses, prefira o que
   ja tem gente (o grupo se forma mais rapido), a menos que o 1o seja claramente mais adequado ao pedido.
2. `motivo`: uma frase curta (ate 200 caracteres) para o Membro, em portugues do Brasil. Use so os dados recebidos.
   Se citar numero, use exatamente o que veio (pessoas_no_grupo ou distancia_km). Nunca diga quem sao as pessoas,
   nunca invente caracteristica do lugar, nunca escreva link."""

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
    destaque, motivo = resposta.get("destaque"), resposta.get("motivo")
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
    return None


class GroupAgent:
    """Callable `AgentState -> {"group_plan": ...}`. `llm=None` = so o plano deterministico."""

    def __init__(self, llm: Any = None, contar_slots: Optional[Callable[[Sequence[str]], Dict[str, int]]] = None,
                 offset: int = 0, max_tentativas: int = 2):
        self.llm = llm
        self.contar_slots = contar_slots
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
            "lugares": [{**l, "pessoas_no_grupo": slots.get(l["place_id"], 0)} for l in lugares],
        }
        mensagens: List[Dict[str, Any]] = [{"role": "system", "content": SISTEMA},
                                           {"role": "user", "content": json.dumps(fatos, ensure_ascii=False)}]
        problema = ""
        for tentativa in range(1, self.max_tentativas + 1):
            try:
                msg = self.llm.chat(mensagens, json_mode=True, temperature=0.2, max_tokens=300)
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
                                  open_slots=slots, source="llm")
                return {"group_plan": plano.model_dump(),
                        "note": f"grupo llm ({getattr(self.llm, 'model', '?')}); tentativas={tentativa}; com_slot={len(slots)}"}
            mensagens += [{"role": "assistant", "content": texto},
                          {"role": "user", "content": f"Reprovado na verificacao: {problema}. Responda o JSON inteiro de novo."}]
        return {"group_plan": base, "note": f"grupo: deterministico (reprovado: {problema[:60]})"}


# ---------------------------------------------------------------------------------------------- pauta do grupo
SISTEMA_PAUTA = """Voce e o Group Agent do Bubbles. Um grupo de 3 a 8 pessoas vai se encontrar daqui a pouco num espaco
publico do Distrito Federal. Escreva a Pauta Quebra-Gelo: 3 perguntas para a conversa comecar leve.

Voce recebe a atividade, o tipo de lugar e os gostos do grupo, cada um com quantas pessoas do grupo o marcaram no
perfil (nunca quem). Responda SOMENTE um JSON:
{"pauta": [{"pergunta": "<texto>", "gosto": "<um gosto da lista, exatamente como veio>"}, ... 3 itens]}

REGRAS (inviolaveis)
1. Cada pergunta parte de um gosto da lista (campo `gosto`). Prefira os gostos marcados por mais pessoas: sao o que o
   grupo tem em comum. Use gostos diferentes quando houver mais de um.
2. Perguntas abertas, curtas (ate 160 caracteres), leves, em portugues do Brasil, para o grupo todo.
3. Nunca peca dado pessoal (endereco, trabalho, idade, contato, redes), nada intimo, politico ou religioso.
4. Nunca diga quem gosta de que nem quantas pessoas marcaram cada gosto. Nada de link."""

_RE_PESSOAL = re.compile(r"\b(telefone|whats|zap|instagram|endere[cç]o|onde voc[eê] mora|sal[aá]rio|idade|"
                         r"religi|pol[ií]tic|partido|@)", re.I)


def pauta_padrao(gostos: Sequence[str], atividade: str) -> List[str]:
    """Sem LLM: 1 pergunta por gosto (os mais comuns primeiro) e perguntas leves para completar 3."""
    out, vistos = [], set()
    for g in gostos:
        g = str(g).strip()
        if g and g.casefold() not in vistos:
            vistos.add(g.casefold())
            out.append(f"O que mais tem despertado seu interesse em {g} ultimamente?")
        if len(out) == 3:
            return out
    extras = [f"O que fez você topar {atividade} hoje?" if atividade else "O que fez você topar este encontro hoje?",
              "Qual foi uma boa descoberta recente em Brasília que vale compartilhar?",
              "Que lugar da cidade você indicaria para o próximo encontro do grupo?"]
    return (out + extras)[:3]


def verificar_pauta(resposta: Any, gostos: Sequence[str]) -> Optional[str]:
    """None se a pauta respeita as regras; senao, o motivo (volta ao modelo)."""
    itens = resposta.get("pauta") if isinstance(resposta, dict) else None
    if not isinstance(itens, list) or len(itens) != 3:
        return "pauta deve ter exatamente 3 itens"
    permitidos = {str(g).casefold() for g in gostos}
    perguntas = []
    for it in itens:
        p = it.get("pergunta") if isinstance(it, dict) else None
        g = it.get("gosto") if isinstance(it, dict) else None
        if not isinstance(p, str) or not 8 <= len(p.strip()) <= MAX_PERGUNTA:
            return f"cada pergunta deve ter de 8 a {MAX_PERGUNTA} caracteres"
        if permitidos and (not isinstance(g, str) or g.casefold() not in permitidos):
            return f"o gosto {g!r} nao esta na lista recebida"
        if _RE_URL.search(p) or _RE_PESSOAL.search(p):
            return "pergunta com link ou dado pessoal"
        if _RE_NUM.search(p):
            return "a pergunta nao pode citar numeros (nem quantas pessoas marcaram um gosto)"
        perguntas.append(p.strip())
    if len({p.casefold() for p in perguntas}) != 3:
        return "as 3 perguntas devem ser diferentes"
    return None


def gerar_pauta(gostos: Sequence[Tuple[str, int]], atividade: str, lugar: str = "", llm: Any = None,
                max_tentativas: int = 2, prazo_s: float = 25.0) -> Tuple[List[str], str]:
    """(3 perguntas, origem "llm" | "deterministic"). `gostos`: [(gosto, quantas pessoas do grupo o marcaram)].

    Nunca levanta excecao: sem LLM, LLM fora do ar ou pauta reprovada duas vezes -> `pauta_padrao`.
    """
    ordenados = [str(g) for g, _ in sorted(gostos, key=lambda x: -int(x[1]))][:8]
    base = pauta_padrao(ordenados, atividade)
    if llm is None:
        return base, "deterministic"
    fatos = {"atividade": atividade, "lugar": lugar,
             "gostos_do_grupo": [{"gosto": str(g), "pessoas": int(n)} for g, n in gostos if str(g) in ordenados]}
    mensagens: List[Dict[str, Any]] = [{"role": "system", "content": SISTEMA_PAUTA},
                                       {"role": "user", "content": json.dumps(fatos, ensure_ascii=False)}]
    prazo = time.monotonic() + prazo_s
    for _ in range(max_tentativas):
        try:
            msg = llm.chat(mensagens, json_mode=True, temperature=0.4, max_tokens=400, prazo=prazo)
        except Exception:  # noqa: BLE001 - LLM fora do ar: pauta padrao
            return base, "deterministic"
        texto = (msg.content or "").strip()
        try:
            resposta = json.loads(texto)
        except json.JSONDecodeError:
            resposta, problema = None, "JSON invalido"
        else:
            problema = verificar_pauta(resposta, ordenados) or ""
        if resposta is not None and not problema:
            return [it["pergunta"].strip() for it in resposta["pauta"]], "llm"
        mensagens += [{"role": "assistant", "content": texto},
                      {"role": "user", "content": f"Reprovado na verificacao: {problema}. Responda o JSON inteiro de novo."}]
    return base, "deterministic"


def criar_llm_de_grupo(modo: Optional[str] = None) -> Any:
    """LLM do Group_Agent conforme `GROUP_AGENT_MODE` (padrao llm); None = deterministico (ou sem DEEPSEEK_API_KEY)."""
    explicito = bool(modo or os.getenv("GROUP_AGENT_MODE"))
    modo = (modo or os.getenv("GROUP_AGENT_MODE") or "llm").strip().lower()
    if modo not in ("llm", "deterministic"):
        raise ValueError(f"GROUP_AGENT_MODE invalido: {modo!r}; use 'llm' ou 'deterministic'")
    if modo == "deterministic":
        return None
    from .llm_client import LLMClient, LLMError  # noqa: PLC0415

    try:
        return LLMClient()
    except LLMError:
        if explicito:
            raise
        return None


def criar_grupo(modo: Optional[str] = None, llm: Any = None, **kw: Any) -> GroupAgent:
    """`GROUP_AGENT_MODE=llm` (padrao; sem DEEPSEEK_API_KEY cai no deterministico) ou `deterministic`."""
    modo_efetivo = (modo or os.getenv("GROUP_AGENT_MODE") or "llm").strip().lower()
    if modo_efetivo == "deterministic":
        return GroupAgent(None, **kw)
    return GroupAgent(llm if llm is not None else criar_llm_de_grupo(modo), **kw)
