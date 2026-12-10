"""Tracing no Langfuse das rotas /api que não abrem trace próprio.

Intenção, voz e recomendação já montam traces detalhados nos próprios endpoints (routers/discovery.py).
As demais rotas (auth, perfil, encontros, zero-turn) ganham aqui um trace por requisição, com uma
observação `api.<endpoint>`: método, rota (o modelo, ex.: /api/meetings/{meeting_id}), status e duração.

A rota só é conhecida depois do roteamento (o FastAPI grava `scope["route"]`), então a observação abre
como `api.requisicao` e é renomeada no fim. Rotas /api inexistentes ficam como `api.rota_inexistente`.

RNF02/LGPD: nada do corpo, da query string nem dos cabeçalhos vai para o trace: nem e-mail, senha,
token, nem os dados do Perfil Base. Sondas (/health, /ready) e documentação não geram trace.
"""

from __future__ import annotations

import time
from typing import Any, Awaitable, Callable, Tuple

from starlette.requests import Request
from starlette.responses import Response

from orchestrator.observabilidade import contexto_trace, observar

# Endpoints que abrem o próprio trace (com observações de negócio): o middleware não os envolve.
ROTAS_COM_TRACE_PROPRIO = frozenset({"/api/intent", "/api/intent/transcribe", "/api/recommendations"})

# Prefixo do caminho -> nome do trace (e tag). O primeiro que casar vence.
_AREAS: Tuple[Tuple[str, str], ...] = (
    ("/api/auth", "auth"),
    ("/api/profile", "perfil"),
    ("/api/devices", "perfil"),
    ("/api/meetings", "encontros"),
    ("/api/recommendations/zero-turn", "recomendacao_zero_turn"),
)


def plataforma(user_agent: str) -> str:
    """Origem do pedido pelo User-Agent: android, ios, web ou outro."""
    ua = user_agent.lower()
    if "okhttp" in ua or "android" in ua:
        return "android"
    if "darwin" in ua or "cfnetwork" in ua or "iphone" in ua:
        return "ios"
    return "web" if "mozilla" in ua else "outro"


def deve_rastrear(caminho: str) -> bool:
    caminho = caminho.rstrip("/") or "/"
    return caminho.startswith("/api/") and caminho not in ROTAS_COM_TRACE_PROPRIO


def area_da_rota(caminho: str) -> str:
    for prefixo, area in _AREAS:
        if caminho == prefixo or caminho.startswith(prefixo + "/"):
            return area
    return "api"


def _nivel(status: int) -> dict:
    if status >= 500:
        return {"level": "ERROR", "status_message": f"HTTP {status}"}
    if status >= 400:
        return {"level": "WARNING", "status_message": f"HTTP {status}"}
    return {}


async def rastrear_requisicao(
    request: Request,
    call_next: Callable[[Request], Awaitable[Response]],
    request_id: str,
) -> Response:
    """Envolve o pedido num trace do Langfuse quando a rota é /api e ainda não tem trace próprio."""
    if not deve_rastrear(request.url.path):
        return await call_next(request)

    area = area_da_rota(request.url.path)
    origem = plataforma(request.headers.get("user-agent", ""))
    meta: dict[str, Any] = {"request_id": request_id, "metodo": request.method}

    with contexto_trace(area, tags=[area, origem], metadata={"request_id": str(request_id)}):
        with observar("api.requisicao", "span", metadata=meta) as obs:
            inicio = time.perf_counter()
            try:
                response = await call_next(request)
            finally:
                # Mesmo com exceção, renomeia pela rota (o observar() marca o erro e repassa a exceção)
                rota = request.scope.get("route")
                caminho = getattr(rota, "path", None)
                nome = f"api.{getattr(rota, 'name', None) or 'rota_inexistente'}"
                meta = {**meta, "rota": caminho, "duracao_ms": round((time.perf_counter() - inicio) * 1000, 1)}
                obs.update(name=nome, metadata=meta)
            obs.update(output={"status": response.status_code}, **_nivel(response.status_code))
            return response
