"""Schemas Pydantic para Slots de Pareamento, Encontros, Check-in e Feedback."""

from __future__ import annotations

from typing import List, Literal, Optional

from pydantic import Field

from .discovery import CoordinatesSchema, VerifiedVenueSchema
from .member import CamelModel

MeetingStatusType = Literal[
    "em_formacao",
    "confirmado",
    "concluido",
    "cancelado",
    "cancelado_quorum",
]
AccountStatusType = Literal["ativo", "alerta", "suspenso_temporario"]


class ScheduledMeetingSchema(CamelModel):
    """Contrato exato de ScheduledMeeting consumido pelo Web e pelo Mobile."""

    id: str
    venue: VerifiedVenueSchema
    activity: str
    status: MeetingStatusType
    slot_members_count: int = Field(alias="slotMembersCount", ge=1, le=8)
    confirmed_checkin_count: int = Field(alias="confirmedCheckinCount", ge=0, le=8)
    checked_in: bool = Field(default=False, alias="checkedIn")
    group_interests: List[str] = Field(default_factory=list, alias="groupInterests")
    satisfaction: Optional[int] = Field(default=None, ge=1, le=5)
    safety: Optional[int] = Field(default=None, ge=1, le=5)
    safety_incident: Optional[str] = Field(default=None, alias="safetyIncident")


class JoinSlotRequest(CamelModel):
    """Payload de POST /api/meetings/slots."""

    place_id: str = Field(alias="placeId", min_length=1)
    activity: str = Field(min_length=1, max_length=200)
    venue: Optional[VerifiedVenueSchema] = None


class CheckinRequest(CamelModel):
    """Payload opcional de POST /api/meetings/{meeting_id}/checkin."""

    coordinates: Optional[CoordinatesSchema] = None


class FeedbackRequest(CamelModel):
    """Payload de POST /api/meetings/{meeting_id}/feedback."""

    satisfaction: int = Field(ge=1, le=5)
    safety: int = Field(ge=1, le=5)
    attended_count: int = Field(alias="attendedCount", ge=1, le=8)
    incident: Optional[str] = Field(default=None, max_length=120)
    comment: Optional[str] = Field(default=None, max_length=1000)
    meet_again: bool = Field(default=False, alias="meetAgain")


class FeedbackResponse(CamelModel):
    message: str
    meeting: ScheduledMeetingSchema
    updated_app_rating: Optional[float] = Field(default=None, alias="updatedAppRating")
    commitment_points: int = Field(default=100, alias="commitmentPoints")
    account_status: AccountStatusType = Field(default="ativo", alias="accountStatus")
