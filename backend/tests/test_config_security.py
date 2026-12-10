"""O backend não sobe fora de dev/test com o segredo JWT de exemplo (tokens forjáveis)."""

from __future__ import annotations

import pytest

from backend.app.config import DEV_JWT_SECRET, InsecureConfigError, Settings


@pytest.mark.parametrize(
    "secret",
    [DEV_JWT_SECRET, "troque-esta-chave-por-uma-string-aleatoria-longa-em-producao", "curta"],
)
def test_producao_recusa_segredo_de_exemplo_ou_curto(monkeypatch, secret):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("JWT_SECRET_KEY", secret)
    with pytest.raises(InsecureConfigError):
        Settings().validate_security()


def test_sem_app_env_o_padrao_e_producao(monkeypatch):
    monkeypatch.delenv("APP_ENV", raising=False)
    monkeypatch.delenv("JWT_SECRET_KEY", raising=False)
    settings = Settings(_env_file=None)
    assert settings.app_env == "production"
    with pytest.raises(InsecureConfigError):
        settings.validate_security()


def test_producao_aceita_segredo_forte(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("JWT_SECRET_KEY", "x" * 48)
    Settings().validate_security()


@pytest.mark.parametrize("env", ["development", "test"])
def test_dev_e_teste_aceitam_o_segredo_de_exemplo(monkeypatch, env):
    monkeypatch.setenv("APP_ENV", env)
    monkeypatch.delenv("JWT_SECRET_KEY", raising=False)
    Settings(_env_file=None).validate_security()
