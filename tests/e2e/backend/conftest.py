"""E2E contra uma API real (stack docker-compose.e2e.yml ou producao).

Variaveis:
  E2E_BASE_URL   raiz da API, sem /api (padrao: http://localhost:18000)
  E2E_ORIGIN     origem esperada no CORS (padrao: http://localhost:8081)
"""

from __future__ import annotations

import os
import uuid

import httpx
import pytest

BASE_URL = os.environ.get("E2E_BASE_URL", "http://localhost:18000").rstrip("/")


@pytest.fixture(scope="session")
def base_url() -> str:
    return BASE_URL


@pytest.fixture(scope="session")
def client() -> httpx.Client:
    # Timeout generoso: a primeira busca carrega o modelo de embeddings.
    with httpx.Client(base_url=BASE_URL, timeout=httpx.Timeout(180.0, connect=10.0)) as c:
        yield c


@pytest.fixture(scope="session", autouse=True)
def api_ready(client: httpx.Client) -> None:
    try:
        r = client.get("/ready")
    except httpx.HTTPError as exc:  # pragma: no cover - ambiente fora do ar
        pytest.exit(f"API inacessivel em {BASE_URL}: {exc}", returncode=2)
    if r.status_code != 200:
        pytest.exit(f"/ready retornou {r.status_code} em {BASE_URL}: {r.text}", returncode=2)


def new_member_payload() -> dict:
    tag = uuid.uuid4().hex[:10]
    return {
        "name": "Membro E2E Teste",
        "email": f"e2e-{tag}@example.com",
        "password": "SenhaForte#2026",
        "birthdate": "15/05/1995",
    }


@pytest.fixture()
def member(client: httpx.Client) -> dict:
    """Cria um Membro descartavel e devolve credenciais + headers autenticados."""
    payload = new_member_payload()
    r = client.post("/api/auth/signup", json=payload)
    assert r.status_code == 201, r.text
    body = r.json()
    return {
        **payload,
        "member_id": body["memberId"],
        "token": body["accessToken"],
        "headers": {"Authorization": f"Bearer {body['accessToken']}"},
        "profile": body["profile"],
    }
