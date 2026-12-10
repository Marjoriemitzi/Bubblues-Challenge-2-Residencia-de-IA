"""Endpoints de Descoberta: NLU (/api/intent), Busca Híbrida e Zero-Turn."""

from __future__ import annotations

import logging
import os
import tempfile
import threading
import time
from pathlib import Path
from typing import Any, List, Optional

import psycopg
from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status

from orchestrator.observabilidade import contexto_trace, observar

from ..config import get_settings
from ..schemas.discovery import (
    IntentRequest,
    InterpretedIntentSchema,
    RecommendationsRequest,
    RecommendationsResultSchema,
    RecommendationsV2Request,
    TranscriptionResponse,
    VerifiedVenueSchema,
    ZeroTurnRequest,
)
from ..services.orchestrator_adapter import DiscoveryService, get_discovery_service
from ..tracing import plataforma as plataforma_do_pedido

logger = logging.getLogger("bubbles.discovery")

router = APIRouter(prefix="/api", tags=["Descoberta e IA"])


@router.post("/intent", response_model=InterpretedIntentSchema)
def interpret_intent_endpoint(
    payload: IntentRequest,
    request: Request,
    service: DiscoveryService = Depends(get_discovery_service),
) -> InterpretedIntentSchema:
    """Interpreta a Intenção de Encontro (texto/voz transcrita) e descarta o texto livre (RNF02)."""
    request_id = getattr(request.state, "request_id", None)
    with contexto_trace("intencao", tags=["nlu"], metadata={"request_id": str(request_id)}):
        with observar("api.intent", "chain", metadata={"request_id": request_id, "caracteres": len(payload.raw_text)}) as obs:
            intent = service.interpret_intent(
                raw_text=payload.raw_text,
                profile=payload.profile,
                request_id=request_id,
            )
            obs.update(output={"atividade": getattr(intent, "activity", None), "regiao": getattr(intent, "region", None)})
            return intent


# Formatos aceitos: gravação do app (m4a/aac, 3gp, caf), navegador (webm/ogg) e wav/mp3.
_AUDIO_EXTENSIONS = {".m4a", ".mp4", ".aac", ".3gp", ".caf", ".webm", ".ogg", ".opus", ".wav", ".mp3"}
_MIME_TO_EXT = {
    "audio/mp4": ".m4a", "audio/m4a": ".m4a", "audio/x-m4a": ".m4a", "audio/aac": ".aac",
    "audio/3gpp": ".3gp", "audio/x-caf": ".caf", "audio/webm": ".webm", "audio/ogg": ".ogg",
    "audio/wav": ".wav", "audio/x-wav": ".wav", "audio/wave": ".wav", "audio/mpeg": ".mp3",
}
# Uma transcrição por vez (2 vCPU); as demais esperam na fila até o timeout.
_transcription_slot = threading.BoundedSemaphore(1)


def _audio_suffix(upload: UploadFile) -> str:
    ext = Path(upload.filename or "").suffix.lower()
    if ext in _AUDIO_EXTENSIONS:
        return ext
    mime = (upload.content_type or "").split(";")[0].strip().lower()
    if mime in _MIME_TO_EXT:
        return _MIME_TO_EXT[mime]
    raise HTTPException(
        status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
        detail="Formato de áudio não suportado. Envie m4a, webm, ogg, wav ou mp3.",
    )


def _rejeitar(obs: Any, codigo: int, detalhe: str, etapa: str) -> HTTPException:
    """Registra no trace por que o áudio foi recusado e devolve a HTTPException a levantar."""
    obs.update(
        level="ERROR" if codigo >= 500 and codigo != 503 else "WARNING",
        status_message=f"{etapa}: HTTP {codigo}",
        output={"status": codigo, "etapa": etapa, "detalhe": detalhe},
    )
    return HTTPException(status_code=codigo, detail=detalhe)


@router.post("/intent/transcribe", response_model=TranscriptionResponse)
def transcribe_intent_audio(request: Request, audio: UploadFile = File(...)) -> TranscriptionResponse:
    """Transcreve o pedido falado (Whisper local) para preencher o texto do pedido.

    O áudio serve apenas para interpretação: é gravado em arquivo temporário, transcrito e
    apagado em seguida. O áudio nunca vai para logs nem para o Langfuse; o texto transcrito só
    vai para o trace se LANGFUSE_LOG_TRANSCRIPTS=1 (para auditar o que foi captado).
    """
    settings = get_settings()
    request_id = getattr(request.state, "request_id", None)
    plataforma = plataforma_do_pedido(request.headers.get("user-agent", ""))
    meta = {"request_id": request_id, "plataforma": plataforma, "arquivo": audio.filename,
            "content_type": audio.content_type}

    with contexto_trace("voz", tags=["voz", plataforma], metadata={"request_id": str(request_id)}):
        with observar("voz.transcrever_pedido", "chain", metadata=meta) as obs:
            return _transcrever(audio, settings, obs, meta)


def _transcrever(audio: UploadFile, settings: Any, obs: Any, meta: dict) -> TranscriptionResponse:
    if not settings.whisper_enabled:
        raise _rejeitar(obs, 503, "Entrada por voz desativada.", "desativada")

    try:
        suffix = _audio_suffix(audio)
    except HTTPException as exc:
        raise _rejeitar(obs, exc.status_code, str(exc.detail), "formato") from None

    fd, tmp_name = tempfile.mkstemp(prefix="bubbles-voz-", suffix=suffix)
    tmp_path = Path(tmp_name)
    size = 0
    espera_ms: Optional[int] = None
    try:
        with os.fdopen(fd, "wb") as out:
            while chunk := audio.file.read(1024 * 1024):
                size += len(chunk)
                if size > settings.transcription_max_bytes:
                    raise _rejeitar(obs, 413, "Áudio muito longo. Grave um pedido de até 1 minuto.", "tamanho")
                out.write(chunk)
        if size == 0:
            raise _rejeitar(obs, 400, "Áudio vazio.", "vazio")

        t_fila = time.perf_counter()
        if not _transcription_slot.acquire(timeout=settings.transcription_queue_timeout_s):
            raise _rejeitar(
                obs, 503,
                "Muitas transcrições ao mesmo tempo. Tente de novo em instantes ou digite o pedido.", "fila",
            )
        espera_ms = int((time.perf_counter() - t_fila) * 1000)
        started = time.perf_counter()
        try:
            from orchestrator.audio_input import transcribe_audio  # noqa: PLC0415

            text = transcribe_audio(tmp_path, language="pt")
        except Exception as exc:
            logger.warning("Falha na transcrição: %s", type(exc).__name__)
            obs.update(metadata={**meta, "bytes": size, "formato": suffix, "erro": type(exc).__name__})
            raise _rejeitar(
                obs, 422, "Não consegui entender o áudio. Tente de novo ou digite o pedido.",
                f"whisper ({type(exc).__name__})",
            ) from exc
        finally:
            _transcription_slot.release()

        duracao_ms = int((time.perf_counter() - started) * 1000)
        obs.update(metadata={**meta, "bytes": size, "formato": suffix, "fila_ms": espera_ms, "duracao_ms": duracao_ms})
        if not text:
            raise _rejeitar(obs, 422, "Não consegui entender o áudio. Tente de novo ou digite o pedido.", "sem_fala")
        logger.info("Pedido por voz transcrito (%d bytes de áudio, %d caracteres).", size, len(text))
        obs.update(output={"status": 200, "caracteres": len(text)})
        return TranscriptionResponse(text=text, durationMs=duracao_ms)
    finally:
        tmp_path.unlink(missing_ok=True)  # RNF02: o áudio nunca fica no servidor
        audio.file.close()


@router.post("/recommendations", response_model=List[VerifiedVenueSchema])
def recommendations_endpoint(
    payload: RecommendationsRequest,
    request: Request,
    service: DiscoveryService = Depends(get_discovery_service),
) -> List[VerifiedVenueSchema]:
    """Executa o Retrieval Híbrido (PostGIS + pgvector) + Gate de Auditoria (RNF01)."""
    request_id = getattr(request.state, "request_id", None)
    try:
        with contexto_trace("recomendacao", tags=["busca"], metadata={"request_id": str(request_id)}):
            return service.recommend(
                intent=payload.intent,
                page_offset=payload.page_offset,
                coordinates=payload.coordinates,
                request_id=request_id,
            )
    except (psycopg.OperationalError, RuntimeError) as exc:
        logger.warning("Banco indisponível em /api/recommendations: %s", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Serviço de busca geoespacial temporariamente indisponível. Verifique o PostgreSQL.",
        ) from exc


@router.post("/recommendations/v2", response_model=RecommendationsResultSchema)
def recommendations_v2_endpoint(
    payload: RecommendationsV2Request,
    request: Request,
    service: DiscoveryService = Depends(get_discovery_service),
) -> RecommendationsResultSchema:
    """Busca auditada (RNF01) + Group_Agent (destaque e pauta para formar grupo) + resposta do Communication_Agent."""
    request_id = getattr(request.state, "request_id", None)
    try:
        with contexto_trace("recomendacao_v2", tags=["busca", "grupo"], metadata={"request_id": str(request_id)}):
            return service.recommend_v2(
                intent=payload.intent,
                page_offset=payload.page_offset,
                coordinates=payload.coordinates,
                request_id=request_id,
                interests=payload.interests,
            )
    except (psycopg.OperationalError, RuntimeError) as exc:
        logger.warning("Banco indisponível em /api/recommendations/v2: %s", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Serviço de busca geoespacial temporariamente indisponível. Verifique o PostgreSQL.",
        ) from exc


@router.post("/recommendations/zero-turn", response_model=List[VerifiedVenueSchema])
def zero_turn_recommendations_endpoint(
    payload: ZeroTurnRequest,
    service: DiscoveryService = Depends(get_discovery_service),
) -> List[VerifiedVenueSchema]:
    """Retorna 3 Locais Verificados de categorias distintas aderentes ao Perfil Base (ADR-0003)."""
    try:
        return service.recommend_zero_turn(
            profile=payload.profile,
            coordinates=payload.coordinates,
        )
    except (psycopg.OperationalError, RuntimeError) as exc:
        logger.warning("Banco indisponível em /api/recommendations/zero-turn: %s", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Serviço de recomendações Zero-Turn temporariamente indisponível. Verifique o PostgreSQL.",
        ) from exc
