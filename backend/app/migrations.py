"""Aplicação idempotente dos schemas SQL (data-pipeline + backend) no PostgreSQL."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, List, Optional

from .config import BACKEND_DIR, DATA_PIPELINE_DIR
from .db import get_connection

logger = logging.getLogger("bubbles.migrations")

PIPELINE_SCHEMA_PATH = DATA_PIPELINE_DIR / "db" / "schema.sql"
BACKEND_SCHEMA_PATH = BACKEND_DIR / "db" / "schema_backend.sql"


def load_schema_sql(path: Path) -> str:
    if not path.is_file():
        raise FileNotFoundError(f"Arquivo de schema não encontrado: {path}")
    return path.read_text(encoding="utf-8")


def apply_schemas(
    conn: Optional[Any] = None,
    *,
    include_pipeline: bool = True,
    include_backend: bool = True,
) -> List[str]:
    """Executa os scripts SQL idempotentes na ordem correta e retorna os arquivos aplicados."""
    files: List[Path] = []
    if include_pipeline and PIPELINE_SCHEMA_PATH.is_file():
        files.append(PIPELINE_SCHEMA_PATH)
    if include_backend:
        files.append(BACKEND_SCHEMA_PATH)

    applied: List[str] = []

    def _run(active_conn: Any) -> None:
        for schema_file in files:
            sql = load_schema_sql(schema_file)
            active_conn.execute(sql)
            applied.append(str(schema_file.name))
            logger.info("Schema aplicado com sucesso: %s", schema_file)

    if conn is not None:
        _run(conn)
        return applied

    with get_connection(autocommit=True, dict_cursor=False) as active_conn:
        _run(active_conn)
    return applied


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
    applied = apply_schemas()
    print(f"Schemas aplicados com sucesso: {', '.join(applied)}")


if __name__ == "__main__":
    main()
