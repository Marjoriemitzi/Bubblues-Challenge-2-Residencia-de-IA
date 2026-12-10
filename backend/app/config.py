"""Configuração centralizada do backend Bubbles via variáveis de ambiente."""

from __future__ import annotations

import sys
from functools import lru_cache
from pathlib import Path
from typing import List

from dotenv import load_dotenv
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = BACKEND_DIR.parent
DATA_PIPELINE_DIR = REPO_ROOT / "data-pipeline"
ORCHESTRATOR_DIR = REPO_ROOT / "orchestrator"


def ensure_repo_paths() -> None:
    """Garante que a raiz do repositório e data-pipeline estejam no sys.path."""
    for path in (REPO_ROOT, DATA_PIPELINE_DIR):
        path_str = str(path)
        if path.exists() and path_str not in sys.path:
            sys.path.insert(0, path_str)


def load_project_envs() -> None:
    """Carrega .env da raiz (prioritário) e data-pipeline/.env sem sobrescrever variáveis do SO."""
    for env_file in (REPO_ROOT / ".env", DATA_PIPELINE_DIR / ".env"):
        if env_file.is_file():
            load_dotenv(env_file, override=False)


ensure_repo_paths()
load_project_envs()


DEV_JWT_SECRET = "bubbles-dev-secret-change-in-production"
# Valores de exemplo que nunca podem assinar tokens fora de desenvolvimento/teste.
_INSECURE_JWT_SECRETS = {
    DEV_JWT_SECRET,
    "troque-esta-chave-por-uma-string-aleatoria-longa-em-producao",
}
_MIN_JWT_SECRET_LEN = 32


class InsecureConfigError(RuntimeError):
    """Configuracao insegura para o ambiente atual (ex.: segredo JWT de exemplo em producao)."""


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(REPO_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Aplicação
    app_name: str = "Bubbles API"
    app_version: str = "1.0.0"
    # Padrao seguro: sem APP_ENV, o backend se comporta como producao (sem token de reset na resposta,
    # sem segredo JWT de exemplo). O .env.example define APP_ENV=development para rodar localmente.
    app_env: str = Field(default="production", alias="APP_ENV")
    app_debug: bool = Field(default=False, alias="APP_DEBUG")
    api_host: str = Field(default="0.0.0.0", alias="API_HOST")
    api_port: int = Field(default=8000, alias="API_PORT")
    cors_origins_raw: str = Field(
        default="http://localhost:5173,http://127.0.0.1:5173,http://localhost:8081,http://localhost:19006",
        alias="CORS_ORIGINS",
    )

    # JWT / Segurança
    jwt_secret_key: str = Field(default=DEV_JWT_SECRET, alias="JWT_SECRET_KEY")
    jwt_algorithm: str = Field(default="HS256", alias="JWT_ALGORITHM")
    jwt_expire_minutes: int = Field(default=10080, alias="JWT_EXPIRE_MINUTES")

    # PostgreSQL (PostGIS + pgvector)
    db_host: str = Field(default="localhost", alias="DB_HOST")
    db_port: int = Field(default=5432, alias="DB_PORT")
    db_name: str = Field(default="pipeline_brasilia", alias="DB_NAME")
    db_user: str = Field(default="postgres", alias="DB_USER")
    db_password: str = Field(default="", alias="DB_PASSWORD")
    db_pool_min_size: int = Field(default=1, alias="DB_POOL_MIN_SIZE")
    db_pool_max_size: int = Field(default=10, alias="DB_POOL_MAX_SIZE")

    # Orquestrador / IA
    retrieval_mode: str = Field(default="llm", alias="RETRIEVAL_MODE")
    # Busca favorece locais com Slot de Pareamento em formação e com vaga no dia/turno pedido
    busca_favorecer_slot_aberto: bool = Field(default=True, alias="BUSCA_FAVORECER_SLOT_ABERTO")
    communication_mode: str = Field(default="llm", alias="COMMUNICATION_MODE")
    communication_audio_enabled: bool = Field(default=False, alias="COMMUNICATION_AUDIO_ENABLED")
    warmup_embeddings_on_start: bool = Field(default=False, alias="WARMUP_EMBEDDINGS_ON_START")

    # Entrada por voz (Speech-to-Text local com Whisper): o áudio só serve para interpretar o pedido
    whisper_enabled: bool = Field(default=True, alias="WHISPER_ENABLED")
    warmup_whisper_on_start: bool = Field(default=False, alias="WARMUP_WHISPER_ON_START")
    transcription_max_bytes: int = Field(default=10 * 1024 * 1024, alias="TRANSCRIPTION_MAX_BYTES")
    transcription_queue_timeout_s: float = Field(default=45.0, alias="TRANSCRIPTION_QUEUE_TIMEOUT_S")
    deepseek_api_key: str = Field(default="", alias="DEEPSEEK_API_KEY")
    deepseek_model: str = Field(default="deepseek-flash", alias="DEEPSEEK_MODEL")

    # Notificações Push (Expo)
    expo_push_api_url: str = Field(
        default="https://exp.host/--/api/v2/push/send",
        alias="EXPO_PUSH_API_URL",
    )

    @property
    def cors_origins(self) -> List[str]:
        origins = [o.strip() for o in self.cors_origins_raw.split(",") if o.strip()]
        return origins or ["*"]

    @property
    def is_dev_or_test(self) -> bool:
        return self.app_env.strip().lower() in ("development", "test")

    def validate_security(self) -> None:
        """Falha cedo se o segredo JWT for o de exemplo (ou curto) fora de desenvolvimento/teste.

        Com o segredo publico do repositorio, qualquer um forjaria tokens de qualquer Membro.
        """
        if self.is_dev_or_test:
            return
        secret = self.jwt_secret_key.strip()
        if secret in _INSECURE_JWT_SECRETS or len(secret) < _MIN_JWT_SECRET_LEN:
            raise InsecureConfigError(
                f"JWT_SECRET_KEY ausente, de exemplo ou com menos de {_MIN_JWT_SECRET_LEN} caracteres "
                f"com APP_ENV={self.app_env!r}. Gere um com: python -c \"import secrets; print(secrets.token_urlsafe(48))\""
            )

    @property
    def has_deepseek_key(self) -> bool:
        key = self.deepseek_api_key.strip()
        return bool(key and "sua_chave" not in key.lower())

    @property
    def database_dsn(self) -> str:
        return (
            f"host={self.db_host} "
            f"port={self.db_port} "
            f"dbname={self.db_name} "
            f"user={self.db_user} "
            f"password={self.db_password}"
        )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
