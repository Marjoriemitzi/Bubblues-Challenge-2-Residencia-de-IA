"""Endpoints de autenticação de Membros (/api/auth/*)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status

from ..config import get_settings
from ..schemas.member import (
    AuthResponse,
    ForgotPasswordRequest,
    ForgotPasswordResponse,
    LoginRequest,
    MemberProfileSchema,
    MessageResponse,
    ResetPasswordRequest,
    SignupRequest,
)
from ..security import (
    create_access_token,
    generate_reset_token,
    hash_password,
    hash_token,
    verify_password,
)
from ..services.member_repository import (
    DuplicateEmailError,
    MemberRepository,
    get_member_repository,
)

router = APIRouter(prefix="/api/auth", tags=["Autenticação"])


@router.post("/signup", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def signup(
    payload: SignupRequest,
    repo: MemberRepository = Depends(get_member_repository),
) -> AuthResponse:
    """Cria a conta de um novo Membro e retorna o JWT + Perfil Base inicial."""
    try:
        member = repo.create_member(
            name=payload.name,
            email=str(payload.email),
            password_hash=hash_password(payload.password),
            birthdate=payload.birthdate,
        )
    except DuplicateEmailError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Já existe uma conta cadastrada com este e-mail.",
        ) from exc

    member_id = str(member["member_id"])
    token = create_access_token(member_id=member_id, email=member["email"])
    return AuthResponse(
        accessToken=token,
        memberId=member_id,
        email=member["email"],
        profile=MemberProfileSchema.from_row(member),
    )


@router.post("/login", response_model=AuthResponse)
def login(
    payload: LoginRequest,
    repo: MemberRepository = Depends(get_member_repository),
) -> AuthResponse:
    """Autentica um Membro existente via e-mail e senha."""
    member = repo.get_by_email(str(payload.email))
    if not member or not verify_password(payload.password, member["password_hash"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="E-mail ou senha inválidos.",
        )

    member_id = str(member["member_id"])
    token = create_access_token(member_id=member_id, email=member["email"])
    return AuthResponse(
        accessToken=token,
        memberId=member_id,
        email=member["email"],
        profile=MemberProfileSchema.from_row(member),
    )


@router.post("/forgot-password", response_model=ForgotPasswordResponse)
def forgot_password(
    payload: ForgotPasswordRequest,
    repo: MemberRepository = Depends(get_member_repository),
) -> ForgotPasswordResponse:
    """Inicia recuperação de senha sem revelar se o e-mail existe na base."""
    settings = get_settings()
    member = repo.get_by_email(str(payload.email))
    dev_token = None

    if member:
        raw_token, token_hash = generate_reset_token()
        repo.create_password_reset_token(str(member["member_id"]), token_hash)
        if settings.app_env in ("development", "test"):
            dev_token = raw_token

    return ForgotPasswordResponse(
        message="Se o e-mail estiver cadastrado, enviaremos as instruções de recuperação em instantes.",
        devResetToken=dev_token,
    )


@router.post("/reset-password", response_model=MessageResponse)
def reset_password(
    payload: ResetPasswordRequest,
    repo: MemberRepository = Depends(get_member_repository),
) -> MessageResponse:
    """Consome o token de recuperação e define uma nova senha."""
    ok = repo.consume_password_reset_token(
        token_hash=hash_token(payload.token),
        new_password_hash=hash_password(payload.new_password),
    )
    if not ok:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Token de recuperação inválido ou expirado.",
        )
    return MessageResponse(message="Senha atualizada com sucesso.")
