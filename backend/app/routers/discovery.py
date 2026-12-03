"""Endpoints de Descoberta: NLU (/api/intent), Busca Híbrida e Zero-Turn."""

from __future__ import annotations

import logging
from typing import List

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Request, status

from ..schemas.discovery import (
    IntentRequest,
    InterpretedIntentSchema,
    RecommendationsRequest,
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
