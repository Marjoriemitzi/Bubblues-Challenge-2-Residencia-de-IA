"""Gerenciamento de conexões e healthcheck do PostgreSQL (PostGIS + pgvector)."""

from __future__ import annotations

import logging
from contextlib import contextmanager
from typing import Any, Dict, Iterator, Optional

import psycopg
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from .config import get_settings

logger = logging.getLogger("bubbles.db")

_pool: Optional[ConnectionPool] = None


def init_pool() -> Optional[ConnectionPool]:
    """Inicializa o pool de conexões sob demanda sem travar o boot quando o banco está offline."""
    global _pool
    settings = get_settings()
    if not settings.db_password:
        logger.warning("DB_PASSWORD não configurada; pool do PostgreSQL não inicializado.")
        return None
    if _pool is None:
        min_size = 0 if settings.app_env == "development" else settings.db_pool_min_size
        _pool = ConnectionPool(
            conninfo=settings.database_dsn,
            min_size=min_size,
            max_size=settings.db_pool_max_size,
            open=True,
            kwargs={"autocommit": False, "row_factory": dict_row},
            timeout=10.0,
        )
    return _pool


def close_pool() -> None:
    """Encerra graciosamente o pool de conexões no shutdown da API."""
    global _pool
    if _pool is not None:
        _pool.close()
        _pool = None


@contextmanager
def get_connection(*, autocommit: bool = False, dict_cursor: bool = True) -> Iterator[psycopg.Connection]:
    """Abre uma conexão do pool (ou direta, se o pool ainda não foi aberto)."""
    global _pool
    settings = get_settings()
    if not settings.db_password:
        raise RuntimeError("Configure DB_PASSWORD no arquivo .env para conectar ao PostgreSQL.")

    if _pool is not None and not autocommit and dict_cursor:
        with _pool.connection() as conn:
            yield conn
        return

    row_factory = dict_row if dict_cursor else None
    with psycopg.connect(
        host=settings.db_host,
        port=settings.db_port,
        dbname=settings.db_name,
        user=settings.db_user,
        password=settings.db_password,
        autocommit=autocommit,
        row_factory=row_factory,
        connect_timeout=5,
    ) as conn:
        yield conn


def check_database_health() -> Dict[str, Any]:
    """Verifica conectividade, extensões PostGIS/pgvector e tabelas essenciais."""
    try:
        with get_connection(autocommit=True, dict_cursor=True) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT extname
                    FROM pg_extension
                    WHERE extname IN ('postgis', 'vector')
                    """
                )
                extensions = sorted(row["extname"] for row in cur.fetchall())

                cur.execute(
                    """
                    SELECT table_name
                    FROM information_schema.tables
                    WHERE table_schema = 'public'
                      AND table_name IN (
                          'places', 'regioes', 'members', 'pairing_slots',
                          'slot_members', 'meeting_feedbacks', 'notifications'
                      )
                    """
                )
                found_tables = sorted(row["table_name"] for row in cur.fetchall())

                places_total = 0
                places_with_embedding = 0
                if "places" in found_tables:
                    cur.execute(
                        "SELECT count(*) AS total, count(embedding) AS com_embedding FROM places"
                    )
                    counts = cur.fetchone() or {}
                    places_total = int(counts.get("total", 0))
                    places_with_embedding = int(counts.get("com_embedding", 0))

                regioes_total = 0
                if "regioes" in found_tables:
                    cur.execute("SELECT count(*) AS total FROM regioes")
                    regioes_total = int((cur.fetchone() or {}).get("total", 0))

        ready = (
            "postgis" in extensions
            and "vector" in extensions
            and "places" in found_tables
        )
        return {
            "status": "ok" if ready else "degraded",
            "connected": True,
            "extensions": extensions,
            "tables": found_tables,
            "places_total": places_total,
            "places_with_embedding": places_with_embedding,
            "regioes_total": regioes_total,
        }
    except Exception as exc:
        return {
            "status": "error",
            "connected": False,
            "error_type": type(exc).__name__,
        }
