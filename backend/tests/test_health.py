"""Testes da fundação do backend (healthcheck, readiness e headers de rastreabilidade)."""

from __future__ import annotations

from fastapi.testclient import TestClient

from backend.app import main as main_module
from backend.app.main import create_app


def test_root_e_health_respondem_200():
    with TestClient(create_app()) as client:
        r_root = client.get("/")
        assert r_root.status_code == 200
        assert r_root.json()["service"] == "Bubbles API"

        r_health = client.get("/health")
        assert r_health.status_code == 200
        body = r_health.json()
        assert body["status"] == "ok"
        assert "X-Request-ID" in r_health.headers
        assert "X-Process-Time-Ms" in r_health.headers


def test_ready_retorna_200_quando_banco_saudavel(monkeypatch):
    monkeypatch.setattr(
        main_module,
        "check_database_health",
        lambda: {
            "status": "ok",
            "connected": True,
            "extensions": ["postgis", "vector"],
            "places_total": 4526,
            "places_with_embedding": 4526,
            "regioes_total": 120,
        },
    )
    with TestClient(create_app()) as client:
        r = client.get("/ready")
        assert r.status_code == 200
        data = r.json()
        assert data["status"] == "ready"
        assert data["database"]["places_total"] == 4526
        assert "ai" in data


def test_ready_retorna_503_quando_banco_indisponivel(monkeypatch):
    monkeypatch.setattr(
        main_module,
        "check_database_health",
        lambda: {"status": "error", "connected": False, "error_type": "OperationalError"},
    )
    with TestClient(create_app()) as client:
        r = client.get("/ready")
        assert r.status_code == 503
        assert r.json()["status"] == "not_ready"
