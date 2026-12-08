"""DAG do Apache Airflow: orquestra o pipeline de dados OSM, curadoria e embeddings."""

from __future__ import annotations

import logging
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, Optional

import psycopg
from psycopg.rows import dict_row

_DEFAULT_ROOT = Path("/opt/bubbles") if Path("/opt/bubbles/data-pipeline").is_dir() else Path(__file__).resolve().parents[2]
REPO_ROOT = Path(os.getenv("BUBBLES_REPO_ROOT", str(_DEFAULT_ROOT)))
DATA_PIPELINE_DIR = REPO_ROOT / "data-pipeline"

logger = logging.getLogger("bubbles.airflow.pipeline_dados")

ConnectionFactory = Callable[[], psycopg.Connection]
CommandRunner = Callable[..., subprocess.CompletedProcess]


def default_connection_factory() -> psycopg.Connection:
    return psycopg.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", "5432")),
        dbname=os.getenv("DB_NAME", "pipeline_brasilia"),
        user=os.getenv("DB_USER", "postgres"),
        password=os.getenv("DB_PASSWORD", ""),
        row_factory=dict_row,
        connect_timeout=5,
    )


def _run_script(
    script_name: str,
    runner: CommandRunner = subprocess.run,
    extra_args: Optional[list[str]] = None,
) -> None:
    script_path = DATA_PIPELINE_DIR / script_name
    if not script_path.is_file():
        raise FileNotFoundError(f"Script do pipeline não encontrado: {script_path}")
    env = os.environ.copy()
    existing_pp = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = f"{REPO_ROOT}:{DATA_PIPELINE_DIR}:{existing_pp}".strip(":")
    cmd = [sys.executable, str(script_path), *(extra_args or [])]
    proc = runner(
        cmd,
        cwd=str(DATA_PIPELINE_DIR),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"Falha em {script_name} (exit={proc.returncode}): {proc.stderr[-400:]}")
    logger.info("Script %s concluído com sucesso.", script_name)


def run_extract_and_regions(runner: CommandRunner = subprocess.run) -> Dict[str, str]:
    _run_script("extract.py", runner=runner)
    _run_script("extract_regioes.py", runner=runner)
    return {"stage": "extract_and_regions", "status": "ok"}


def run_transform_and_load(runner: CommandRunner = subprocess.run) -> Dict[str, str]:
    _run_script("transform.py", runner=runner)
    _run_script("load.py", runner=runner)
    _run_script("load_regioes.py", runner=runner)
    return {"stage": "transform_and_load", "status": "ok"}


def run_enrich_google_reviews(
    runner: CommandRunner = subprocess.run,
    api_key: Optional[str] = None,
    limite: Optional[int] = None,
) -> Dict[str, Any]:
    """Executa o enriquecimento via Google Places quando houver chave configurada."""
    key = (api_key if api_key is not None else os.getenv("GOOGLE_PLACES_API_KEY", "")).strip()
    if not key:
        logger.warning("GOOGLE_PLACES_API_KEY ausente; pulando enriquecimento do Google Places.")
        return {"stage": "enrich_google_reviews", "status": "skipped", "reason": "missing_api_key"}

    max_lote = limite if limite is not None else int(os.getenv("GOOGLE_ENRICH_LIMIT", "50"))
    _run_script("enriquecer_google.py", runner=runner, extra_args=["--limite", str(max_lote)])
    return {"stage": "enrich_google_reviews", "status": "ok", "limite": max_lote}


def run_curation_and_embeddings(
    conn_factory: ConnectionFactory = default_connection_factory,
    runner: CommandRunner = subprocess.run,
) -> Dict[str, Any]:
    curadoria_path = DATA_PIPELINE_DIR / "curadoria.sql"
    if curadoria_path.is_file():
        sql = curadoria_path.read_text(encoding="utf-8")
        with conn_factory() as conn:
            with conn.cursor() as cur:
                cur.execute(sql)
            conn.commit()
        logger.info("curadoria.sql aplicada com sucesso.")
    google_res = run_enrich_google_reviews(runner=runner)
    _run_script("gerar_embeddings.py", runner=runner)
    return {
        "stage": "curation_and_embeddings",
        "status": "ok",
        "google_reviews": google_res["status"],
    }


def verify_catalog_integrity(
    conn_factory: ConnectionFactory = default_connection_factory,
    min_places: int = 1,
) -> Dict[str, Any]:
    """Valida que há POIs verificados com embeddings prontos para o Retrieval (PostGIS + pgvector)."""
    with conn_factory() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    COUNT(*) AS total_places,
                    COUNT(*) FILTER (WHERE osm_id IS NOT NULL) AS verified_places,
                    COUNT(*) FILTER (WHERE embedding IS NOT NULL) AS embedded_places,
                    COUNT(*) FILTER (WHERE nota_google IS NOT NULL) AS google_rated_places
                FROM places
                """
            )
            stats = dict(cur.fetchone() or {})

    total_places = int(stats.get("total_places", 0))
    verified_places = int(stats.get("verified_places", 0))
    embedded_places = int(stats.get("embedded_places", 0))
    google_rated_places = int(stats.get("google_rated_places", 0))

    if total_places < min_places or verified_places < min_places or embedded_places < min_places:
        raise RuntimeError(
            f"Integridade do catálogo insuficiente: total={total_places}, "
            f"verificados={verified_places}, embeddings={embedded_places}"
        )

    return {
        "status": "ok",
        "total_places": total_places,
        "verified_places": verified_places,
        "embedded_places": embedded_places,
        "google_rated_places": google_rated_places,
    }


try:
    from airflow import DAG  # noqa: E402
    from airflow.operators.python import PythonOperator  # noqa: E402

    with DAG(
        dag_id="bubbles_pipeline_dados_osm",
        description="ETL geoespacial (OSM/PostGIS), curadoria e geração de embeddings (pgvector)",
        schedule="0 4 * * 0",
        start_date=datetime(2026, 1, 1, tzinfo=timezone.utc),
        catchup=False,
        max_active_runs=1,
        tags=["bubbles", "data-pipeline", "postgis", "pgvector", "ml"],
    ) as dag:
        t_extract = PythonOperator(
            task_id="extract_osm_and_regions",
            python_callable=run_extract_and_regions,
        )
        t_load = PythonOperator(
            task_id="transform_and_load_places",
            python_callable=run_transform_and_load,
        )
        t_embed = PythonOperator(
            task_id="curate_and_generate_embeddings",
            python_callable=run_curation_and_embeddings,
        )
        t_verify = PythonOperator(
            task_id="verify_catalog_integrity",
            python_callable=verify_catalog_integrity,
        )

        t_extract >> t_load >> t_embed >> t_verify
except ImportError:
    dag = None