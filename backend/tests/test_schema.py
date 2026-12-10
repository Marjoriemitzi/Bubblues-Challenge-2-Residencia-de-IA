"""Testes do schema do backend (estrutura, conformidade LGPD/ADRs e idempotência)."""

from __future__ import annotations

import uuid
from unittest.mock import MagicMock

import psycopg
import pytest

from backend.app.db import get_connection
from backend.app.migrations import (
    BACKEND_SCHEMA_PATH,
    PIPELINE_SCHEMA_PATH,
    apply_schemas,
    load_schema_sql,
)

EXPECTED_TABLES = (
    "members",
    "password_reset_tokens",
    "device_tokens",
    "pairing_slots",
    "slot_members",
    "meeting_feedbacks",
    "notifications",
)


def test_schema_backend_contem_todas_as_tabelas_e_e_idempotente():
    sql = load_schema_sql(BACKEND_SCHEMA_PATH)
    for table in EXPECTED_TABLES:
        assert f"CREATE TABLE IF NOT EXISTS {table}" in sql


def test_schema_backend_respeita_rnf02_e_nao_tem_fk_para_places():
    sql = load_schema_sql(BACKEND_SCHEMA_PATH).lower()
    # RNF02 / ADR-0002: nunca persistir texto livre de pedidos ou rótulos clínicos
    assert "raw_query" not in sql
    assert "ficha_clinica" not in sql
    # curadoria.sql trunca places; não pode haver FK rígida apontando para places
    assert "references places" not in sql
    # ADR-0003: piso absoluto de 3 confirmados
    assert "check (min_quorum >= 3)" in sql


def test_apply_schemas_executa_pipeline_e_backend_em_ordem():
    fake_conn = MagicMock()
    applied = apply_schemas(conn=fake_conn)
    assert applied == [PIPELINE_SCHEMA_PATH.name, BACKEND_SCHEMA_PATH.name]
    assert fake_conn.execute.call_count == 2


def test_schema_idempotente_no_postgres_real():
    """Executa ambos os schemas duas vezes num schema temporário se o Postgres estiver no ar."""
    try:
        ctx = get_connection(autocommit=True, dict_cursor=False)
        conn = ctx.__enter__()
    except (psycopg.OperationalError, RuntimeError) as err:
        pytest.skip(f"PostgreSQL indisponível neste ambiente: {err}")

    schema = f"teste_backend_{uuid.uuid4().hex[:12]}"
    try:
        conn.execute(f"CREATE SCHEMA {schema}")
        conn.execute(f"SET search_path TO {schema}, public")
        # Aplica duas vezes seguidas para provar idempotência
        apply_schemas(conn=conn)
        apply_schemas(conn=conn)

        rows = conn.execute(
            """
            SELECT table_name
            FROM information_schema.tables
            WHERE table_schema = %s
            """,
            (schema,),
        ).fetchall()
        created = {r[0] for r in rows}
        for table in EXPECTED_TABLES:
            assert table in created
    finally:
        conn.execute(f"DROP SCHEMA IF EXISTS {schema} CASCADE")
        ctx.__exit__(None, None, None)
