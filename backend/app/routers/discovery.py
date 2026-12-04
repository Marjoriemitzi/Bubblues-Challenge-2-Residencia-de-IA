"""Endpoints de Descoberta: NLU (/api/intent), Busca Híbrida e Zero-Turn."""

from __future__ import annotations

import logging
import os
import tempfile
import threading
import time
from pathlib import Path
from typing import List

import psycopg
from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status

from ..config import get_settings

from ..schemas.discovery import (
    IntentRequest,
    InterpretedIntentSchema,
    RecommendationsRequest,
    TranscriptionResponse,
    VerifiedVenueSchema,
    ZeroTurnRequest,
)
from ..services.orchestrator_adapter import DiscoveryService, get_discovery_service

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
    return service.interpret_intent(
        raw_text=payload.raw_text,
        profile=payload.profile,
        request_id=request_id,
    )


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


@router.post("/intent/transcribe", response_model=TranscriptionResponse)
def transcribe_intent_audio(audio: UploadFile = File(...)) -> TranscriptionResponse:
    """Transcreve o pedido falado (Whisper local) para preencher o texto do pedido.

    O áudio serve apenas para interpretação: é gravado em arquivo temporário, transcrito e
    apagado em seguida, e nem o áudio nem o texto são registrados em log (RNF02).
    """
    settings = get_settings()
    if not settings.whisper_enabled:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Entrada por voz desativada.")

    suffix = _audio_suffix(audio)
    fd, tmp_name = tempfile.mkstemp(prefix="bubbles-voz-", suffix=suffix)
    tmp_path = Path(tmp_name)
    try:
        size = 0
        with os.fdopen(fd, "wb") as out:
            while chunk := audio.file.read(1024 * 1024):
                size += len(chunk)
                if size > settings.transcription_max_bytes:
                    raise HTTPException(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        detail="Áudio muito longo. Grave um pedido de até 1 minuto.",
                    )
                out.write(chunk)
        if size == 0:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Áudio vazio.")

        if not _transcription_slot.acquire(timeout=settings.transcription_queue_timeout_s):
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Muitas transcrições ao mesmo tempo. Tente de novo em instantes ou digite o pedido.",
            )
        started = time.perf_counter()
        try:
            from orchestrator.audio_input import transcribe_audio  # noqa: PLC0415

            text = transcribe_audio(tmp_path, language="pt")
        except HTTPException:
            raise
        except Exception as exc:
            logger.warning("Falha na transcrição: %s", type(exc).__name__)
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Não consegui entender o áudio. Tente de novo ou digite o pedido.",
            ) from exc
        finally:
            _transcription_slot.release()

        if not text:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Não consegui entender o áudio. Tente de novo ou digite o pedido.",
            )
        logger.info("Pedido por voz transcrito (%d bytes de áudio, %d caracteres).", size, len(text))
        return TranscriptionResponse(text=text, durationMs=int((time.perf_counter() - started) * 1000))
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
