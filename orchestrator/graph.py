
"""Orquestrador LangGraph do Bubbles.

Fluxo:

    START -> nlu --(intent_valid=false | clarification_needed)--> communication -> END
              |                                                        ^
              +--(ok)--> retrieval ------------------------------------+

O loop de busca, auditoria e reconsulta acontece dentro do nó retrieval.
O Validation é uma ferramenta, não um agente.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Callable

from langgraph.graph import END, START, StateGraph

from .contracts import EvidenceRecord, SearchResponse, StructuredRequest, ValidationFeedback
from .observabilidade import observar
from .state import AgentState, TraceEntry
from .audio_input import transcribe_audio

MAX_RETRIES = 2

NLU = "nlu_guardrail_agent"
RETRIEVAL = "retrieval"
COMMUNICATION = "communication_agent"

FALLBACK_MESSAGE = (
    "Não consegui processar seu pedido agora. Tente novamente em instantes."
)

Agent = Callable[[AgentState], dict]


@dataclass(frozen=True)
class Decision:
    next: str
    reason: str


# --------------------------------------------------------------------------
# Roteamento
# --------------------------------------------------------------------------

def route_after_nlu(state: AgentState) -> Decision:
    req = state["structured_request"]

    if not req.intent_valid:
        why = (
            "out_of_scope" if req.out_of_scope else "impossible_criteria"
        )
        return Decision(
            COMMUNICATION,
            f"intent_valid=false ({why}): abstencao precoce",
        )

    if req.clarification_needed:
        return Decision(
            COMMUNICATION,
            "clarification_needed: pergunta ao usuario antes de buscar",
        )

    return Decision(RETRIEVAL, "intent_valid=true: segue para busca")


def route_after_retrieval(state: AgentState) -> Decision:
    """Depois do Retrieval, o destino é sempre Communication."""

    if state.get("evidence_records"):
        return Decision(
            COMMUNICATION,
            "evidencias aprovadas pelo gate de auditoria",
        )

    req = state.get("structured_request")
    resp = state.get("search_response")
    fb = state.get("validation_feedback")

    if req is not None and req.clarification_needed:
        return Decision(
            COMMUNICATION,
            "clarification_needed: pergunta ao usuario antes de buscar",
        )

    if fb is not None and not fb.approved:
        return Decision(
            COMMUNICATION,
            f"reprovado pelo gate apos {state.get('retry_count', 0)} reconsulta(s): abstencao",
        )

    if resp is None or resp.status in ("NO_RESULTS", "OUT_OF_SCOPE") or resp.results_count == 0:
        return Decision(
            COMMUNICATION,
            f"busca sem candidatos ({resp.status if resp else 'sem resposta'}): abstencao",
        )

    return Decision(
        COMMUNICATION,
        "sem evidencias aprovadas: abstencao",
    )


def _guard(
    route: Callable[[AgentState], Decision],
) -> Callable[[AgentState], Decision]:
    """Desvia para abstencao segura quando algum agente falha."""

    def guarded(state: AgentState) -> Decision:
        if state.get("error"):
            return Decision(
                COMMUNICATION,
                f"falha de agente ({state['error']}): abstencao segura",
            )

        return route(state)

    return guarded


# --------------------------------------------------------------------------
# Instrumentação dos agentes
# --------------------------------------------------------------------------

def _coerce(update: dict) -> dict:
    """Converte os dados recebidos em modelos Pydantic."""

    models = {
        "structured_request": StructuredRequest,
        "search_response": SearchResponse,
        "validation_feedback": ValidationFeedback,
    }

    out = dict(update)

    for key, model in models.items():
        if out.get(key) is not None:
            out[key] = model.model_validate(out[key])

    if "evidence_records" in out:
        out["evidence_records"] = [
            EvidenceRecord.model_validate(e)
            for e in out["evidence_records"]
        ]

    return out



def _node(
    name: str,
    agent: Agent,
    decide: Callable[[AgentState], Decision] | None,
    post: Callable[[AgentState, dict], dict] | None = None,
):
    def _executar(state: AgentState) -> dict:
        try:
            raw = agent(state)
        except Exception as exc:
            kind = type(exc).__name__
            update: dict = {"error": f"{name}: {kind}"}
            note = f"falha do agente ({kind})"

            if name == NLU:
                update["raw_query"] = None

            if name == COMMUNICATION:
                update["final_response"] = FALLBACK_MESSAGE
        else:
            update = _coerce(raw)
            note = update.pop("note", "")

            if post:
                update = post(state, update)

        merged = {**state, **update}
        decision = decide(merged) if decide else Decision(END, "fim do fluxo")

        update["agent_trace"] = [
            TraceEntry(
                timestamp=datetime.now(timezone.utc),
                agent=name,
                input_keys=sorted(
                    k for k, v in state.items()
                    if v not in (None, [], "") and k != "agent_trace"
                ),
                output_keys=sorted(
                    k for k in update if k != "agent_trace"
                ),
                note=note,
                next_agent=decision.next,
                justification=decision.reason,
            )
        ]
        return update

    def executar_com_observabilidade(state: AgentState) -> dict:
        tipo = "agent" if name in (NLU, COMMUNICATION) else "chain"

        entrada = sorted(
            k for k, v in state.items()
            if v not in (None, [], "") and k != "agent_trace"
        )

        with observar(
            f"no.{name}",
            tipo,
            metadata={"input_keys": entrada},
        ) as obs:
            update = _executar(state)
            trace = update["agent_trace"][0]

            obs.update(
                output={
                    "output_keys": trace.output_keys,
                    "next_agent": trace.next_agent,
                    "justificativa": trace.justification,
                    "nota": trace.note,
                },
                **(
                    {"level": "ERROR", "status_message": update["error"]}
                    if update.get("error")
                    else {}
                ),
            )

            return update

        def executar_com_observabilidade(state: AgentState) -> dict:
         tipo = "agent" if name in (NLU, COMMUNICATION) else "chain"

        entrada = sorted(
            k for k, v in state.items()
            if v not in (None, [], "") and k != "agent_trace"
        )

        with observar(
            f"no.{name}",
            tipo,
            metadata={"input_keys": entrada},
        ) as obs:
            update = _executar(state)
            trace = update["agent_trace"][0]

            obs.update(
                output={
                    "output_keys": trace.output_keys,
                    "next_agent": trace.next_agent,
                    "justificativa": trace.justification,
                    "nota": trace.note,
                },
                **(
                    {"level": "ERROR", "status_message": update["error"]}
                    if update.get("error")
                    else {}
                ),
            )

            return update

    return executar_com_observabilidade

    # Registro individual de observabilidade de cada nó.
def run(state: AgentState) -> dict:
        tipo = "agent" if name in (NLU, COMMUNICATION) else "chain"

        entrada = sorted(
            k for k, v in state.items()
            if v not in (None, [], "") and k != "agent_trace"
        )

        with observar(
            f"no.{name}",
            tipo,
            metadata={"input_keys": entrada},
        ) as obs:
            update = _executar(state)
            t = update["agent_trace"][0]

            obs.update(
                output={
                    "output_keys": t.output_keys,
                    "next_agent": t.next_agent,
                    "justificativa": t.justification,
                    "nota": t.note,
                },
                **(
                    {
                        "level": "ERROR",
                        "status_message": update["error"],
                    }
                    if update.get("error")
                    else {}
                ),
            )

            return update

        return run


# --------------------------------------------------------------------------
# Integração de áudio e execução do grafo
# --------------------------------------------------------------------------

def run(
    graph,
    raw_query: str,
    request_id: str,
    *,
    user_profile: str | None = None,
    audio_enabled: bool | None = None,
    audio_path: str | None = None,
) -> AgentState:
    """Executa o grafo, transcrevendo áudio de entrada quando fornecido."""

    if audio_path:
        if raw_query and raw_query.strip():
            raise ValueError(
                "Informe raw_query ou audio_path, não os dois."
            )

        raw_query = transcribe_audio(audio_path)

        if not raw_query:
            raise ValueError(
                "Não foi possível identificar fala no áudio."
            )

    inicial = {
        "request_id": request_id,
        "raw_query": raw_query,
        "retry_count": 0,
        "agent_trace": [],
    }

    opcoes = {
        "user_profile": user_profile,
        "audio_enabled": audio_enabled,
    }

    inicial.update({
        k: v for k, v in opcoes.items()
        if v is not None
    })

    with observar(
        "pedido",
        "agent",
        metadata={"request_id": request_id},
    ) as obs:
        estado = graph.invoke(inicial)

        obs.update(
            output={
                "retry_count": estado.get("retry_count"),
                "erro": estado.get("error"),
                "n_evidencias": len(
                    estado.get("evidence_records") or []
                ),
                "caminho": [
                    t.agent for t in estado["agent_trace"]
                ],
            }
        )

        return estado


# --------------------------------------------------------------------------
# Proteção de dados
# --------------------------------------------------------------------------

def _scrub_raw_query(
    state: AgentState,
    update: dict,
) -> dict:
    """RNF02: descarta o texto livre assim que o NLU termina."""

    update["raw_query"] = None

    req = update.get("structured_request")

    if req is not None:
        update["structured_request"] = req.model_copy(
            update={"raw_query": None}
        )

    return update


# --------------------------------------------------------------------------
# Montagem do grafo
# --------------------------------------------------------------------------

def build_graph(
    nlu: Agent,
    retrieval: Agent,
    communication: Agent,
):
    """Monta e compila o grafo NLU -> Retrieval -> Communication."""

    r_nlu = _guard(route_after_nlu)
    r_retrieval = _guard(route_after_retrieval)

    g = StateGraph(AgentState)

    g.add_node(
        NLU,
        _node(NLU, nlu, r_nlu, post=_scrub_raw_query),
    )

    g.add_node(
        RETRIEVAL,
        _node(RETRIEVAL, retrieval, r_retrieval),
    )

    g.add_node(
        COMMUNICATION,
        _node(COMMUNICATION, communication, None),
    )

    g.add_edge(START, NLU)

    g.add_conditional_edges(
        NLU,
        lambda s: r_nlu(s).next,
        [RETRIEVAL, COMMUNICATION],
    )

    g.add_edge(RETRIEVAL, COMMUNICATION)
    g.add_edge(COMMUNICATION, END)

    return g.compile()
