"""Ponto de entrada da API REST do Bubbles (FastAPI)."""

from __future__ import annotations

import logging
import threading
import time
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Any, Dict

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .config import ensure_repo_paths, get_settings
from .db import check_database_health, close_pool, init_pool
from .routers import auth as auth_router
from .routers import discovery as discovery_router
from .routers import meetings as meetings_router
from .routers import profile as profile_router
from .tracing import rastrear_requisicao

ensure_repo_paths()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("bubbles.api")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Inicializa recursos na subida e fecha conexões no encerramento."""
    settings = get_settings()
    logger.info("Iniciando %s v%s (env=%s)", settings.app_name, settings.app_version, settings.app_env)
    try:
        init_pool()
    except Exception as exc:
        logger.warning(
            "Pool PostgreSQL indisponível no boot (%s); reconexão será tentada por requisição.",
            type(exc).__name__,
        )

    if settings.warmup_embeddings_on_start:
        try:
            from orchestrator.retrieval_tools import aquecer_modelo  # noqa: PLC0415

            logger.info("Aquecendo modelo de embeddings sentence-transformers...")
            aquecer_modelo()
            logger.info("Modelo de embeddings carregado.")
        except Exception as exc:
            logger.warning("Não foi possível aquecer modelo de embeddings: %s", type(exc).__name__)

    if settings.whisper_enabled and settings.warmup_whisper_on_start:
        # Em segundo plano: a API já responde enquanto o modelo (~10 s) carrega.
        def _aquecer_whisper() -> None:
            try:
                from orchestrator.audio_input import preload_model  # noqa: PLC0415

                preload_model()
                logger.info("Modelo Whisper carregado.")
            except Exception as exc:
                logger.warning("Não foi possível aquecer o Whisper: %s", type(exc).__name__)

        threading.Thread(target=_aquecer_whisper, name="whisper-warmup", daemon=True).start()

    yield

    try:
        from orchestrator.observabilidade import descarregar  # noqa: PLC0415

        descarregar()  # envia traces pendentes do Langfuse antes de encerrar
    except Exception:  # noqa: BLE001
        pass
    close_pool()
    logger.info("Backend Bubbles encerrado.")


def create_app() -> FastAPI:
    settings = get_settings()
    settings.validate_security()

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "API REST do Bubbles — mediação logística para encontros presenciais seguros "
            "em locais públicos verificados no DF (PostGIS + pgvector + LangGraph + Airflow)."
        ),
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def request_context_middleware(request: Request, call_next):
        request_id = request.headers.get("X-Request-ID") or f"req-{uuid.uuid4().hex[:12]}"
        request.state.request_id = request_id
        start = time.perf_counter()
        try:
            # Rotas /api sem trace próprio (auth, perfil, encontros, zero-turn) ganham um trace no Langfuse.
            response = await rastrear_requisicao(request, call_next, request_id)
        except Exception as exc:
            # RNF02: loga apenas o tipo da exceção, nunca o body/raw_query do usuário.
            logger.error(
                "Erro não tratado em %s %s [request_id=%s]: %s",
                request.method,
                request.url.path,
                request_id,
                type(exc).__name__,
            )
            return JSONResponse(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                content={
                    "detail": "Erro interno ao processar a solicitação.",
                    "request_id": request_id,
                },
                headers={"X-Request-ID": request_id},
            )

        elapsed_ms = round((time.perf_counter() - start) * 1000, 1)
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Process-Time-Ms"] = str(elapsed_ms)
        logger.info(
            "%s %s -> %s (%.1fms) [request_id=%s]",
            request.method,
            request.url.path,
            response.status_code,
            elapsed_ms,
            request_id,
        )
        return response

    app.include_router(auth_router.router)
    app.include_router(profile_router.router)
    app.include_router(discovery_router.router)
    app.include_router(meetings_router.router)

    @app.get("/", tags=["Sistema"])
    def root() -> Dict[str, Any]:
        return {
            "service": settings.app_name,
            "version": settings.app_version,
            "docs": "/docs",
            "health": "/health",
            "ready": "/ready",
        }

    @app.get("/health", tags=["Sistema"])
    def health() -> Dict[str, Any]:
        """Liveness probe: confirma que o processo FastAPI está de pé."""
        return {
            "status": "ok",
            "service": settings.app_name,
            "version": settings.app_version,
            "environment": settings.app_env,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    @app.get("/ready", tags=["Sistema"])
    def ready() -> JSONResponse:
        """Readiness probe: verifica banco (PostGIS + pgvector) e configuração dos agentes."""
        db_status = check_database_health()
        effective_retrieval = (
            settings.retrieval_mode if settings.has_deepseek_key else "deterministic (fallback sem chave)"
        )
        effective_comm = (
            settings.communication_mode if settings.has_deepseek_key else "deterministic (fallback sem chave)"
        )
        payload = {
            "status": "ready" if db_status["status"] == "ok" else "not_ready",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "database": db_status,
            "ai": {
                "deepseek_configured": settings.has_deepseek_key,
                "deepseek_model": settings.deepseek_model,
                "retrieval_mode": effective_retrieval,
                "communication_mode": effective_comm,
                "audio_enabled": settings.communication_audio_enabled,
            },
        }
        code = status.HTTP_200_OK if db_status["status"] == "ok" else status.HTTP_503_SERVICE_UNAVAILABLE
        return JSONResponse(status_code=code, content=payload)

    return app


app = create_app()
