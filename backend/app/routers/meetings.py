"""Endpoints de Slots de Pareamento, Encontros, Check-in, Desistência e Feedback."""

from __future__ import annotations

import logging
from typing import List, Optional

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Response, status

from ..schemas.meetings import (
    CheckinRequest,
    FeedbackRequest,
    FeedbackResponse,
    JoinSlotRequest,
    ScheduledMeetingSchema,
)
from ..security import get_current_member_id
from ..services.meeting_service import (
    AccountSuspendedError,
    MeetingNotFoundError,
    MeetingRepository,
    MemberNotFoundError,
    VenueNotVerifiedError,
    get_meeting_repository,
)

logger = logging.getLogger("bubbles.meetings")

# Todas as rotas exigem login: encontro, check-in, desistência e avaliação são sempre de um Membro
# identificado, e só de quem está no Slot de Pareamento (os outros recebem 404).
router = APIRouter(prefix="/api/meetings", tags=["Encontros e Pareamento"])


def _member_gone() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Sessão inválida: membro não encontrado. Entre novamente.",
        headers={"WWW-Authenticate": "Bearer"},
    )


def _handle_db_err(exc: Exception) -> HTTPException:
    logger.warning("Erro de banco em /api/meetings: %s", type(exc).__name__)
    return HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail="Serviço de encontros temporariamente indisponível. Verifique o PostgreSQL.",
    )


@router.get("", response_model=List[ScheduledMeetingSchema])
def list_meetings_endpoint(
    member_id: str = Depends(get_current_member_id),
    repo: MeetingRepository = Depends(get_meeting_repository),
) -> List[ScheduledMeetingSchema]:
    try:
        return repo.list_meetings(member_id)
    except (psycopg.OperationalError, RuntimeError) as exc:
        raise _handle_db_err(exc) from exc


@router.post("/slots", response_model=ScheduledMeetingSchema, status_code=status.HTTP_201_CREATED)
def join_pairing_slot_endpoint(
    payload: JoinSlotRequest,
    member_id: str = Depends(get_current_member_id),
    repo: MeetingRepository = Depends(get_meeting_repository),
) -> ScheduledMeetingSchema:
    """Aloca o Membro em um Slot de Pareamento (3 a 8 pessoas) para o Local Verificado."""
    try:
        return repo.join_slot(
            member_id=member_id,
            place_id=payload.place_id,
            activity=payload.activity,
            venue_hint=payload.venue,
        )
    except VenueNotVerifiedError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except MemberNotFoundError as exc:
        raise _member_gone() from exc
    except AccountSuspendedError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Conta temporariamente suspensa por No-Show. Verifique seu status no Perfil.",
        ) from exc
    except (psycopg.OperationalError, RuntimeError) as exc:
        raise _handle_db_err(exc) from exc


@router.post("/{meeting_id}/checkin", response_model=ScheduledMeetingSchema)
def confirm_checkin_endpoint(
    meeting_id: str,
    payload: Optional[CheckinRequest] = None,
    member_id: str = Depends(get_current_member_id),
    repo: MeetingRepository = Depends(get_meeting_repository),
) -> ScheduledMeetingSchema:
    """Registra ou alterna a confirmação de Check-in Final do Membro."""
    try:
        return repo.confirm_checkin(
            member_id=member_id,
            meeting_id=meeting_id,
            coordinates=payload.coordinates if payload else None,
        )
    except MeetingNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except (psycopg.OperationalError, RuntimeError) as exc:
        raise _handle_db_err(exc) from exc


@router.post("/{meeting_id}/cancel-early", response_model=ScheduledMeetingSchema)
def cancel_early_endpoint(
    meeting_id: str,
    response: Response,
    member_id: str = Depends(get_current_member_id),
    repo: MeetingRepository = Depends(get_meeting_repository),
) -> ScheduledMeetingSchema:
    """Registra Desistência Prévia sem penalidade de compromisso nem registro de No-Show."""
    try:
        updated = repo.cancel_early(member_id=member_id, meeting_id=meeting_id)
        response.headers["X-Commitment-Penalty"] = "0"
        return updated
    except MeetingNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except (psycopg.OperationalError, RuntimeError) as exc:
        raise _handle_db_err(exc) from exc


@router.post("/{meeting_id}/feedback", response_model=FeedbackResponse)
def submit_feedback_endpoint(
    meeting_id: str,
    payload: FeedbackRequest,
    member_id: str = Depends(get_current_member_id),
    repo: MeetingRepository = Depends(get_meeting_repository),
) -> FeedbackResponse:
    """Registra avaliação pós-encontro e atualiza a reputação comunitária."""
    try:
        return repo.submit_feedback(member_id=member_id, meeting_id=meeting_id, payload=payload)
    except MemberNotFoundError as exc:
        raise _member_gone() from exc
    except MeetingNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except (psycopg.OperationalError, RuntimeError) as exc:
        raise _handle_db_err(exc) from exc
