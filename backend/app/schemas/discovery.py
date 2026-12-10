"""Schemas Pydantic de Descoberta (Intenção, Recomendações Híbridas e Zero-Turn)."""

from __future__ import annotations

from typing import List, Literal, Optional, Tuple

from pydantic import Field

from .member import CamelModel, MemberProfileSchema, NoiseToleranceType

NoiseLevelType = Literal["baixo", "moderado", "alto"]
WheelchairType = Literal["yes", "limited", "no"]
ToneType = Literal["orange", "yellow", "brown"]
IntentStatusType = Literal["VALID", "OUT_OF_SCOPE", "NO_RESULTS"]


class CoordinatesSchema(CamelModel):
    latitude: float = Field(ge=-90.0, le=90.0)
    longitude: float = Field(ge=-180.0, le=180.0)


class ScoreDecompositionSchema(CamelModel):
    vector: float = Field(ge=0.0, le=1.0)
    distance: float = Field(ge=0.0, le=1.0)
    reputation: float = Field(ge=0.0, le=1.0)
    compatibility: float = Field(ge=0.0, le=1.0)
    total: float = Field(ge=0.0, le=1.0)


class VerifiedVenueSchema(CamelModel):
    """Contrato exato de VerifiedVenue consumido pelos frontends Web e Mobile."""

    place_id: str = Field(alias="placeId")
    name: str
    amenity: str
    kind: str
    region: str
    address: str
    distance_km: float = Field(alias="distanceKm", ge=0.0)
    distance_label: str = Field(alias="distanceLabel")
    time: str
    date_day: str = Field(alias="dateDay")
    date_month: str = Field(alias="dateMonth")
    date_weekday: str = Field(alias="dateWeekday")
    hours_range: str = Field(alias="hoursRange")
    open_until: str = Field(alias="openUntil")
    rating: str
    google_rating: float = Field(alias="googleRating", ge=0.0, le=5.0)
    app_rating: float = Field(alias="appRating", ge=0.0, le=5.0)
    group_size: int = Field(alias="groupSize", ge=3, le=8)
    tone: ToneType
    tag: str
    vibe: str
    noise_level: NoiseLevelType = Field(alias="noiseLevel")
    wheelchair: WheelchairType
    is_public_verified: Literal[True] = Field(default=True, alias="isPublicVerified")
    osm_url: str = Field(alias="osmUrl")
    osm_label: str = Field(alias="osmLabel")
    match_reason: str = Field(alias="matchReason")
    icebreakers: Tuple[str, str, str]
    categories: List[str] = Field(default_factory=list)
    score_decomposition: ScoreDecompositionSchema = Field(alias="scoreDecomposition")
    # Quantas pessoas já estão no Slot de Pareamento em formação deste local, no dia e turno do card.
    # Só a contagem: quem são nunca sai da API. None = nenhum slot aberto compatível.
    open_slot_members: Optional[int] = Field(default=None, alias="openSlotMembers", ge=1, le=8)


class InterpretedIntentSchema(CamelModel):
    """Contrato exato de InterpretedIntent consumido pelos frontends Web e Mobile."""

    status: IntentStatusType
    reason: Optional[str] = None
    activity: str
    vibe: str
    noise_tolerance: NoiseToleranceType = Field(alias="noiseTolerance")
    when: str
    region: str
    max_radius_km: float = Field(alias="maxRadiusKm", gt=0.0)
    wheelchair_required: bool = Field(alias="wheelchairRequired")
    target_category: str = Field(alias="targetCategory")


class IntentRequest(CamelModel):
    """Payload de POST /api/intent (rawText é descartado após interpretação — RNF02)."""

    raw_text: str = Field(alias="rawText", min_length=1, max_length=500)
    profile: MemberProfileSchema = Field(default_factory=MemberProfileSchema)


class TranscriptionResponse(CamelModel):
    """Resposta de POST /api/intent/transcribe. O áudio é descartado após a transcrição (RNF02)."""

    text: str
    duration_ms: int = Field(alias="durationMs", ge=0)


class RecommendationsRequest(CamelModel):
    """Payload de POST /api/recommendations."""

    intent: InterpretedIntentSchema
    page_offset: int = Field(default=0, alias="pageOffset", ge=0, le=20)
    coordinates: Optional[CoordinatesSchema] = None


class RecommendationsV2Request(RecommendationsRequest):
    """Payload de POST /api/recommendations/v2: o mesmo da v1 + interesses do Perfil Base (para a pauta do grupo)."""

    interests: List[str] = Field(default_factory=list, max_length=10)


class RecommendationsResultSchema(CamelModel):
    """Resposta de POST /api/recommendations/v2: os cards + o que o Group_Agent e o Communication_Agent fizeram."""

    venues: List[VerifiedVenueSchema]
    # Resposta do Communication_Agent: só fatos auditados, avisos obrigatórios e a frase do grupo.
    message: Optional[str] = None
    # Card que o Group_Agent destacou para formar grupo (um dos `venues`) e por quê.
    highlight_place_id: Optional[str] = Field(default=None, alias="highlightPlaceId")
    highlight_reason: Optional[str] = Field(default=None, alias="highlightReason")


class ZeroTurnRequest(CamelModel):
    """Payload de POST /api/recommendations/zero-turn."""

    profile: MemberProfileSchema = Field(default_factory=MemberProfileSchema)
    coordinates: Optional[CoordinatesSchema] = None
