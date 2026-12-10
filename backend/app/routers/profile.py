"""Endpoints do Perfil Base (LGPD/ADR-0002) e registro de Push Tokens Mobile."""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status

from ..regions import RegionLookup, canonical_region, get_region_lookup
from ..schemas.member import (
    MemberProfileSchema,
    MessageResponse,
    ProfileUpdateRequest,
    PushTokenRequest,
)
from ..security import get_current_member_id
from ..services.member_repository import MemberRepository, get_member_repository

router = APIRouter(prefix="/api", tags=["Perfil e Dispositivos"])


@router.get("/profile", response_model=MemberProfileSchema)
def get_profile(
    member_id: str = Depends(get_current_member_id),
    repo: MemberRepository = Depends(get_member_repository),
) -> MemberProfileSchema:
    """Retorna o Perfil Base do Membro autenticado."""
    member = repo.get_by_id(member_id)
    if not member:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Membro não encontrado.")
    return MemberProfileSchema.from_row(member)


@router.put("/profile", response_model=MemberProfileSchema)
def update_profile(
    payload: ProfileUpdateRequest,
    member_id: str = Depends(get_current_member_id),
    repo: MemberRepository = Depends(get_member_repository),
    region_lookup: Optional[RegionLookup] = Depends(get_region_lookup),
) -> MemberProfileSchema:
    """Atualiza interesses, acessibilidade física e tolerância sensorial do Perfil Base."""
    updates = payload.model_dump(exclude_unset=True)
    if updates.get("region") is not None:
        region = canonical_region(updates["region"], region_lookup)
        if region is None:
            raise HTTPException(
                status_code=422,
                detail="Região não encontrada no DF. Escolha uma Região Administrativa ou um bairro do DF.",
            )
        updates["region"] = region
    updated = repo.update_profile(member_id, updates)
    if not updated:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Membro não encontrado.")
    return MemberProfileSchema.from_row(updated)


@router.post("/devices/push-token", response_model=MessageResponse, status_code=status.HTTP_201_CREATED)
def register_push_token(
    payload: PushTokenRequest,
    member_id: str = Depends(get_current_member_id),
    repo: MemberRepository = Depends(get_member_repository),
) -> MessageResponse:
    """Registra o Expo Push Token do dispositivo para lembretes enviados pelo Apache Airflow."""
    repo.upsert_device_token(
        member_id=member_id,
        expo_push_token=payload.token,
        platform=payload.platform,
    )
    return MessageResponse(message="Token de notificação registrado com sucesso.")
