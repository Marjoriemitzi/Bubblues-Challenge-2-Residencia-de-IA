"""Regiões do DF no Perfil Base: lista oficial, apelidos, busca no banco e listas iguais no web e no app."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.app.main import create_app
from backend.app.regions import (
    REGIOES_ADMINISTRATIVAS,
    REGIOES_SUGERIDAS,
    canonical_region,
    find_region_in_text,
    get_region_lookup,
)
from backend.app.services.member_repository import InMemoryMemberRepository, get_member_repository

RAIZ = Path(__file__).resolve().parents[2]
BANCO_FALSO = {"setor de industrias graficas": "Setor de Indústrias Gráficas", "taguatinga norte": "Taguatinga Norte"}


def test_35_regioes_administrativas_sem_repeticao():
    assert len(REGIOES_ADMINISTRATIVAS) == 35
    assert len(set(REGIOES_SUGERIDAS)) == len(REGIOES_SUGERIDAS)


@pytest.mark.parametrize(
    "digitado, esperado",
    [
        ("Ceilândia", "Ceilândia"),
        ("ceilandia", "Ceilândia"),
        ("  SAO SEBASTIAO ", "São Sebastião"),
        ("riacho fundo ii", "Riacho Fundo II"),
        ("Sudoeste", "Sudoeste e Octogonal"),
        ("Estrutural", "SCIA"),
        ("noroeste", "Setor Noroeste"),
        ("Asa Sul", "Asa Sul"),
    ],
)
def test_nome_canonico_sem_banco(digitado, esperado):
    assert canonical_region(digitado, lookup=None) == esperado


def test_nome_fora_da_lista_vem_do_banco_ou_e_recusado():
    lookup = BANCO_FALSO.get
    assert canonical_region("Taguatinga Norte", lookup) == "Taguatinga Norte"
    assert canonical_region("Nárnia", lookup) is None
    assert canonical_region("", lookup) is None
    assert canonical_region("Taguatinga Norte", lookup=None) is None


def test_banco_fora_do_ar_aceita_so_a_lista():
    def quebrado(_chave):
        raise RuntimeError("sem banco")

    assert canonical_region("Gama", quebrado) == "Gama"
    assert canonical_region("Taguatinga Norte", quebrado) is None


@pytest.mark.parametrize(
    "texto, esperado",
    [
        ("um café tranquilo no Riacho Fundo II à tarde", "Riacho Fundo II"),
        ("algo perto do riacho fundo", "Riacho Fundo"),
        ("parque em aguas claras", "Águas Claras"),
        ("quero um bar no sudoeste", "Sudoeste e Octogonal"),
        ("um café tranquilo", None),
        ("gamado em jogos", None),
    ],
)
def test_regiao_citada_no_texto(texto, esperado):
    assert find_region_in_text(texto) == esperado


@pytest.mark.parametrize("arquivo", ["frontend/src/data/regioes.ts", "mobile/src/data/regioes.ts"])
def test_listas_do_web_e_do_app_iguais_a_do_backend(arquivo):
    if not (RAIZ / arquivo).is_file():
        pytest.skip(f"{arquivo} não está neste ambiente (imagem da API sem o front)")
    fonte = (RAIZ / arquivo).read_text(encoding="utf-8")
    bloco = re.search(r"REGIOES_SUGERIDAS[^=]*=\s*\[(.*?)\]", fonte, re.S)
    assert bloco, f"REGIOES_SUGERIDAS não encontrada em {arquivo}"
    assert tuple(re.findall(r"'([^']+)'", bloco.group(1))) == REGIOES_SUGERIDAS


@pytest.fixture
def client():
    repo = InMemoryMemberRepository()
    app = create_app()
    app.dependency_overrides[get_member_repository] = lambda: repo
    app.dependency_overrides[get_region_lookup] = lambda: BANCO_FALSO.get
    with TestClient(app) as test_client:
        r = test_client.post(
            "/api/auth/signup",
            json={"name": "Membro Regiao", "email": "regiao@bubbles.df.br", "password": "senha-segura-123"},
        )
        headers = {"Authorization": f"Bearer {r.json()['accessToken']}"}
        yield test_client, headers


def test_perfil_grava_o_nome_canonico(client):
    test_client, headers = client
    r = test_client.put("/api/profile", json={"region": "sao sebastiao"}, headers=headers)
    assert r.status_code == 200
    assert r.json()["region"] == "São Sebastião"

    r = test_client.put("/api/profile", json={"region": "taguatinga norte"}, headers=headers)
    assert r.status_code == 200
    assert r.json()["region"] == "Taguatinga Norte"


def test_perfil_recusa_regiao_fora_do_df(client):
    test_client, headers = client
    r = test_client.put("/api/profile", json={"region": "Copacabana"}, headers=headers)
    assert r.status_code == 422
    assert "Região não encontrada" in r.json()["detail"]
    assert test_client.get("/api/profile", headers=headers).json()["region"] == "Asa Sul"
