"""Communication_Agent (LLM): escreve a resposta final ao usuario a partir das evidencias auditadas.

Evolui o formatador do PR #15 (`communication.py`, deterministico), que continua sendo o FALLBACK e o caminho dos
desvios (fora de escopo, impossivel, esclarecimento, sem evidencia aprovada): neles a mensagem ja vem pronta do NLU.

Com evidencias aprovadas, o DeepSeek redige a resposta, mas o codigo controla o que ele pode dizer (RNF01):
  - o modelo recebe SO fatos vindos de `evidence_records` e `search_response` (nome, distancia, notas, tags, link OSM);
  - `avisos` calculados em codigo (`calcular_avisos`: raio ampliado, horario nao confirmado) sao obrigatorios no texto;
  - a resposta e VERIFICADA: todo lugar e todo link citados existem nas evidencias, nenhuma URL fora delas, toda
    distancia em km bate com os dados, e cada aviso aparece. Reprovou: o modelo recebe o motivo e tenta de novo;
    esgotou as tentativas ou o LLM falhou: formatador do PR #15, que inclui os mesmos avisos.

Nada do texto do usuario vai para `note` (RNF02).
"""

from __future__ import annotations

import json
import os
import re
from typing import Any, Callable, Dict, List, Optional

from .communication import (
    _CATEGORIAS, _get, _get_profile, calcular_avisos, communication_agent as formatador, destaque_de_grupo,
    incluir_resumo, raios_da_busca,
)
from .state import AgentState

MAX_LUGARES = 3

SISTEMA = """Voce e o Communication do Bubbles, um sistema que recomenda ESPACOS PUBLICOS do Distrito Federal
(dados do OpenStreetMap). Escreva a resposta final ao usuario em portugues do Brasil, em texto simples (sem Markdown pesado).

REGRAS (inviolaveis)
1. Use SOMENTE os dados do JSON recebido. Nunca invente nome, endereco, horario, nota, preco ou caracteristica.
2. Cite TODOS os lugares recebidos, na ordem dada, cada um com nome, distancia (km, como veio) e o que `destaques`
   diz dele, e termine cada lugar com o link OSM exatamente como veio. Diga so o que esta em `destaques`: se ali so
   ha o tipo do lugar, diga o tipo e pare. Nao complete com uso, clima ou qualidade ("boa opcao para uma pausa",
   "tranquilo", "ideal para criancas", "com aulas"): isso e inventar.
3. Se um dado nao veio (ex.: endereco nulo), nao fale dele. Nunca escreva "nao informado", "nao especificado" nem que
   o lugar e "verificado no OpenStreetMap".
4. Os `avisos` sao obrigatorios: incorpore cada um ao texto com clareza, sem minimizar. Para o aviso de raio use a palavra
   "raio"; para o de horario use a palavra "horário".
5. Tom conforme `perfil`: "helena" = calmo e simples, frases curtas; "carla" = objetivo e direto; "neutro" = cordial.
6. Comece DIRETO no primeiro lugar. Nao escreva saudacao, introducao, resumo nem descricao do pedido ou da busca:
   o sistema ja abre a resposta dizendo o que entendeu do pedido.
7. Seja breve (ate ~150 palavras no total, alem dos links). Nao faca perguntas e nao prometa nada que o sistema nao fez.
8. Escreva para ser lido em voz alta: nada de sintaxe tecnica (como "amenity=cafe" ou "Mo-Fr 08:00-18:00"; diga
   "de segunda a sexta, das 8h as 18h"), nada de rotulo antes do link (como "Link:") e nao repita a mesma frase
   em cada lugar. Se um aviso vale para todos os lugares, diga-o uma vez so, no fim.
9. Se vier `grupo`, termine com UMA frase sobre ele: cite o lugar `destaque` e, se `pessoas_no_grupo` > 0, diga
   exatamente quantas pessoas ja entraram no grupo do mesmo dia e turno (o numero como veio). Pode usar o `motivo`.
   Nunca diga quem sao as pessoas nem prometa que o grupo vai se formar."""

_RE_URL = re.compile(r"https?://[^\s)\]>\"']+")
_RE_KM = re.compile(r"(\d+(?:[.,]\d+)?)\s*km", re.I)
_RE_PESSOAS = re.compile(r"(\d+)\s+pessoas?", re.I)


class ComunicacaoReprovada(Exception):
    """O texto do modelo violou as regras de fundamentacao dentro do limite de tentativas."""


# Notas do Validation_Tool que valem para todo lugar aprovado ou so dizem que o dado falta: no texto viram repeticao.
_NOTAS_SEM_INFORMACAO = ("Estabelecimento verificado", "Acessibilidade: wheelchair=não especificado",
                         "Nível de ruído: não informado")
_CADEIRA = {"yes": "Acessível para cadeira de rodas.", "limited": "Acesso parcial para cadeira de rodas.",
            "no": "Sem acesso para cadeira de rodas."}
_CULINARIA = {"coffee_shop": "cafeteria", "sandwich": "sanduíches", "breakfast": "café da manhã",
              "dessert": "sobremesas", "crepe": "crepes", "japanese": "japonesa", "sushi": "sushi",
              "pizza": "pizza", "burger": "hambúrguer", "brazilian": "brasileira", "italian": "italiana",
              "regional": "regional", "ice_cream": "sorvete", "chinese": "chinesa", "arab": "árabe"}


def destaques_legiveis(notas: List[Any], tags: List[Any]) -> List[str]:
    """`grounding_notes` + `matched_tags` em frases simples, sem as notas que nao informam nada sobre o lugar.

    Nao acrescenta fato: so traduz a tag (amenity/leisure -> categoria, cuisine -> culinaria) e omite o que falta.
    """
    out: List[str] = []
    for n in (str(x) for x in notas if x):
        if n.startswith(_NOTAS_SEM_INFORMACAO):
            continue
        if n.startswith("Acessibilidade: wheelchair="):
            valor = n.split("=", 1)[1].rstrip(".")
            out.append(_CADEIRA.get(valor, f"Acesso para cadeira de rodas: {valor}."))
            continue
        out.append(n)
    tipos, extras = [], []
    for t in (str(x) for x in tags):
        chave, _, valor = t.partition("=")
        if chave in ("amenity", "leisure", "shop") and valor:
            tipos.append(_CATEGORIAS.get(valor, valor.replace("_", " ")))
        elif chave == "cuisine" and valor:
            extras.append("culinária: " + ", ".join(_CULINARIA.get(c.strip(), c.strip().replace("_", " "))
                                                       for c in valor.split(";") if c.strip()))
        elif chave == "outdoor_seating" and valor == "yes":
            extras.append("mesas ao ar livre")
    partes = ([", ".join(tipos)] if tipos else []) + extras
    if partes:
        out.append("Tipo de lugar: " + "; ".join(partes) + ".")
    return out


def montar_fatos(state: AgentState) -> Optional[Dict[str, Any]]:
    """Fatos permitidos ao modelo, ou None quando o caso e um desvio/sem evidencia (caminho deterministico)."""
    req = state.get("structured_request")
    if req is None or state.get("error"):
        return None
    if _get(req, "out_of_scope", False) or _get(req, "impossible_criteria", False) or _get(req, "clarification_needed"):
        return None
    sr = state.get("search_response")
    itens = {_get(i, "place_id"): i for i in (_get(sr, "items", []) or [])}
    aprovadas = [e for e in (state.get("evidence_records") or []) if _get(_get(e, "integrity_test", {}), "passed", False)]
    aprovadas.sort(key=lambda e: float(_get(e, "total_score", 0) or 0), reverse=True)
    lugares: List[Dict[str, Any]] = []
    escolhidas: List[Any] = []
    for e in aprovadas:
        item = itens.get(_get(e, "place_id"))
        link = _get(_get(e, "osm_reference", {}), "osm_link")
        nome = _get(e, "place_name")
        if item is None or not nome or not link:
            continue
        destaques = destaques_legiveis(_get(e, "grounding_notes", []) or [], _get(e, "matched_tags", []) or [])
        lugares.append({
            "posicao": len(lugares) + 1, "nome": nome, "distancia_km": round(float(_get(item, "distance_km", 0) or 0), 2),
            "endereco": _get(item, "address"), "destaques": destaques, "link_osm": link,
        })
        escolhidas.append(e)
        if len(lugares) == MAX_LUGARES:
            break
    if not lugares:
        return None

    pedido, aplicado = raios_da_busca(state)
    fatos = {"perfil": _get_profile(state), "lugares": lugares, "avisos": calcular_avisos(state, escolhidas),
             "_raios": [x for x in (pedido, aplicado) if x is not None]}
    grupo = destaque_de_grupo(state)
    if grupo is not None and any(l["nome"] == grupo[0] for l in lugares):
        fatos["grupo"] = {"destaque": grupo[0], "pessoas_no_grupo": grupo[1], "motivo": grupo[2]}
    return fatos


def verificar(texto: str, fatos: Dict[str, Any]) -> Optional[str]:
    """None se o texto esta fundamentado; senao, o motivo (volta ao modelo)."""
    t = (texto or "").strip()
    if not t:
        return "resposta vazia"
    links = {l["link_osm"] for l in fatos["lugares"]}
    for url in _RE_URL.findall(t):
        if url.rstrip(".,;") not in links:
            return f"URL que nao esta nas evidencias: {url}"
    for l in fatos["lugares"]:
        if l["link_osm"] not in t:
            return f"falta o link OSM de {l['nome']}"
        if l["nome"].lower() not in t.lower():
            return f"falta o lugar {l['nome']}"
    permitidos = [l["distancia_km"] for l in fatos["lugares"]] + fatos["_raios"]
    for m in _RE_KM.findall(t):
        v = float(m.replace(",", "."))
        if not any(abs(v - p) <= 0.011 for p in permitidos):
            return f"distancia {m} km nao existe nos dados"
    grupo = fatos.get("grupo")
    if grupo:
        n = grupo["pessoas_no_grupo"]
        for m in _RE_PESSOAS.findall(t):
            if int(m) not in ({n} if n else set()) | {3, 8}:  # "3 a 8 pessoas" e o tamanho do grupo
                return f"{m} pessoas nao bate com os dados do grupo"
        if n and not re.search(rf"\b{n}\s+pessoas?", t, re.I):
            return f"falta dizer que {n} pessoa(s) ja entraram no grupo de {grupo['destaque']}"
    baixo = t.lower()
    for a in fatos["avisos"]:
        palavra = "raio" if a["tipo"] == "raio" else "horário"
        if palavra not in baixo and not (a["tipo"] == "horario" and "horario" in baixo):
            return f"falta o aviso obrigatorio de {a['tipo']}"
    return None


class CommunicationAgent:
    def __init__(self, llm: Any, fallback: Callable[[AgentState], Dict[str, Any]] = formatador, max_tentativas: int = 2):
        self.llm = llm
        self.fallback = fallback
        self.max_tentativas = max_tentativas

    def _fallback(self, state: AgentState, motivo: str) -> Dict[str, Any]:
        base = dict(self.fallback(state))  # o formatador ja inclui os avisos
        base["note"] = f"comunicacao: formatador deterministico ({motivo})"
        return base

    def __call__(self, state: AgentState) -> Dict[str, Any]:
        fatos = montar_fatos(state)
        if fatos is None:
            return {**self.fallback(state), "note": "comunicacao: desvio ou sem evidencia (deterministico)"}
        publico = {k: v for k, v in fatos.items() if not k.startswith("_")}
        mensagens: List[Dict[str, Any]] = [
            {"role": "system", "content": SISTEMA},
            {"role": "user", "content": json.dumps(publico, ensure_ascii=False)},
        ]
        problema = ""
        for tentativa in range(1, self.max_tentativas + 1):
            try:
                msg = self.llm.chat(mensagens, temperature=0.2, max_tokens=900)
            except Exception as exc:  # LLM fora do ar: o usuario ainda recebe a resposta auditada
                return self._fallback(state, f"llm falhou: {type(exc).__name__}")
            texto = (msg.content or "").strip()
            problema = verificar(texto, fatos) or ""
            if not problema:
                # O resumo do pedido entra depois da verificacao: e do codigo, o modelo nao o altera.
                return {"final_response": incluir_resumo(texto, state), "note": f"comunicacao llm ({getattr(self.llm, 'model', '?')}); tentativas={tentativa}"}
            mensagens += [{"role": "assistant", "content": texto},
                          {"role": "user", "content": f"Reprovado na verificacao: {problema}. Reescreva a resposta inteira respeitando as regras."}]
        return self._fallback(state, f"texto reprovado: {problema[:60]}")


def criar_comunicacao(modo: Optional[str] = None, llm: Any = None) -> Callable[[AgentState], Dict[str, Any]]:
    """`COMMUNICATION_MODE=llm` (padrao) cria o agente LLM (sem DEEPSEEK_API_KEY e sem pedir `llm`, cai no formatador); `deterministic` devolve o formatador do PR #15."""
    explicito = bool(modo or os.getenv("COMMUNICATION_MODE"))
    modo = (modo or os.getenv("COMMUNICATION_MODE") or "llm").strip().lower()
    if modo == "deterministic":
        return formatador
    if modo != "llm":
        raise ValueError(f"COMMUNICATION_MODE invalido: {modo!r}; use 'llm' ou 'deterministic'")
    if llm is None:
        from .llm_client import LLMClient, LLMError  # noqa: PLC0415

        try:
            llm = LLMClient()
        except LLMError:
            if explicito:
                raise
            return formatador  # sem chave do DeepSeek e sem pedir llm: degrada para o formatador, sem quebrar
    return CommunicationAgent(llm)
