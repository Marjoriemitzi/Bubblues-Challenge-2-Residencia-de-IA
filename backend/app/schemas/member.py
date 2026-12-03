"""Schemas Pydantic para autenticação, Perfil Base (ADR-0002 / LGPD) e Push Tokens."""

from __future__ import annotations

from datetime import date, datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

SociabilityType = Literal["introvertido", "extrovertido", "ambivertido"]
ConversationStyleType = Literal["profundas", "leves", "tanto_faz"]
FrequencyType = Literal["semanal", "mensal", "ocasional"]
NoiseToleranceType = Literal["baixo", "moderado", "indiferente"]
AccountStatusType = Literal["ativo", "alerta", "suspenso_temporario"]

_MESES_PT = (
    "jan", "fev", "mar", "abr", "mai", "jun",
    "jul", "ago", "set", "out", "nov", "dez",
)


def make_initials(full_name: str) -> str:
    """Espelha makeInitials() do frontend Web/Mobile."""
    parts = [p for p in (full_name or "").strip().split() if p]
    if not parts:
        return "MB"
    if len(parts) == 1:
        return parts[0][:2].upper()
    return f"{parts[0][0]}{parts[-1][0]}".upper()


def format_member_since(created_at: Optional[datetime]) -> str:
    if not created_at:
        return "Membro Bubbles"
    mes = _MESES_PT[created_at.month - 1]
    return f"Membro desde {mes}/{created_at.year}"


class CamelModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="ignore")


class MemberProfileSchema(CamelModel):
    """Contrato exato de MemberProfile consumido pelo Web e pelo Mobile."""

    name: str = ""
    initials: str = "MB"
    since: str = "Membro Bubbles"
    region: str = "Asa Sul"
    max_radius_km: float = Field(default=5.0, alias="maxRadiusKm", gt=0)
    interests: List[str] = Field(default_factory=list)
    sociability: SociabilityType = "ambivertido"
    conversation_style: ConversationStyleType = Field(default="leves", alias="conversationStyle")
    frequency: FrequencyType = "semanal"
    wheelchair_required: bool = Field(default=False, alias="wheelchairRequired")
    noise_tolerance: NoiseToleranceType = Field(default="baixo", alias="noiseTolerance")
    large_text: bool = Field(default=False, alias="largeText")
    commitment_points: int = Field(default=100, alias="commitmentPoints", ge=0, le=100)
    no_show_count: int = Field(default=0, alias="noShowCount", ge=0)
    account_status: AccountStatusType = Field(default="ativo", alias="accountStatus")

    @classmethod
    def from_row(cls, row: dict) -> "MemberProfileSchema":
        name = row.get("name") or ""
        return cls(
            name=name,
            initials=make_initials(name),
            since=format_member_since(row.get("created_at")),
            region=row.get("region") or "Asa Sul",
            maxRadiusKm=float(row.get("max_radius_km", 5.0)),
            interests=list(row.get("interests") or []),
            sociability=row.get("sociability") or "ambivertido",
            conversationStyle=row.get("conversation_style") or "leves",
            frequency=row.get("frequency") or "semanal",
            wheelchairRequired=bool(row.get("wheelchair_required", False)),
            noiseTolerance=row.get("noise_tolerance") or "baixo",
            largeText=bool(row.get("large_text", False)),
            commitmentPoints=int(row.get("commitment_points", 100)),
            noShowCount=int(row.get("no_show_count", 0)),
            accountStatus=row.get("account_status") or "ativo",
        )


class SignupRequest(CamelModel):
    name: str = Field(min_length=3, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    birthdate: Optional[date] = None

    @field_validator("birthdate", mode="before")
    @classmethod
    def parse_birthdate(cls, value):
        """Aceita YYYY-MM-DD (Web) e DD/MM/AAAA (Mobile)."""
        if value in (None, ""):
            return None
        if isinstance(value, date):
            return value
        text = str(value).strip()
        if "/" in text:
            parts = text.split("/")
            if len(parts) == 3:
                day, month, year = (int(p) for p in parts)
                return date(year, month, day)
        return date.fromisoformat(text)


class LoginRequest(CamelModel):
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)


class AuthResponse(CamelModel):
    access_token: str = Field(alias="accessToken")
    token_type: str = Field(default="bearer", alias="tokenType")
    member_id: str = Field(alias="memberId")
    email: EmailStr
    profile: MemberProfileSchema


class ForgotPasswordRequest(CamelModel):
    email: EmailStr


class ForgotPasswordResponse(CamelModel):
    message: str
    # Exposto apenas em APP_ENV=development/test para facilitar validação local sem servidor SMTP
    dev_reset_token: Optional[str] = Field(default=None, alias="devResetToken")


class ResetPasswordRequest(CamelModel):
    token: str = Field(min_length=16)
    new_password: str = Field(alias="newPassword", min_length=8, max_length=128)


class ProfileUpdateRequest(CamelModel):
    """Atualização parcial ou completa do Perfil Base (sem dados clínicos ou textos livres)."""

    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    region: Optional[str] = Field(default=None, min_length=2, max_length=100)
    max_radius_km: Optional[float] = Field(default=None, alias="maxRadiusKm", gt=0, le=50)
    interests: Optional[List[str]] = None
    sociability: Optional[SociabilityType] = None
    conversation_style: Optional[ConversationStyleType] = Field(default=None, alias="conversationStyle")
    frequency: Optional[FrequencyType] = None
    wheelchair_required: Optional[bool] = Field(default=None, alias="wheelchairRequired")
    noise_tolerance: Optional[NoiseToleranceType] = Field(default=None, alias="noiseTolerance")
    large_text: Optional[bool] = Field(default=None, alias="largeText")


class PushTokenRequest(CamelModel):
    token: str = Field(min_length=10, max_length=512)
    platform: Literal["ios", "android", "web", "unknown"] = "unknown"


class MessageResponse(CamelModel):
    message: str
