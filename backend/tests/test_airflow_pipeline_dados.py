"""Testes unitários da DAG de pipeline de dados e embeddings do Apache Airflow."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

DAG_FILE = Path(__file__).resolve().parents[2] / "airflow" / "dags" / "bubbles_pipeline_dados_osm.py"


def _load_dag_module():
    spec = importlib.util.spec_from_file_location("bubbles_pipeline_dados_osm", DAG_FILE)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["bubbles_pipeline_dados_osm"] = mod
    spec.loader.exec_module(mod)
    return mod


class _Cursor:
    def __init__(self, row):
        self._row = row

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def execute(self, sql, params=()):
        return None

    def fetchone(self):
        return self._row


class _Conn:
    def __init__(self, row):
        self._row = row

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def cursor(self):
        return _Cursor(self._row)


def test_verify_catalog_integrity_aprova_e_reprova_quando_vazio():
    mod = _load_dag_module()

    ok_row = {"total_places": 120, "verified_places": 120, "embedded_places": 120}
    res = mod.verify_catalog_integrity(conn_factory=lambda: _Conn(ok_row), min_places=1)
    assert res["status"] == "ok"
    assert res["embedded_places"] == 120

    empty_row = {"total_places": 0, "verified_places": 0, "embedded_places": 0}
    with pytest.raises(RuntimeError):
        mod.verify_catalog_integrity(conn_factory=lambda: _Conn(empty_row), min_places=1)


def test_run_enrich_google_reviews_faz_skip_sem_chave(monkeypatch):
    mod = _load_dag_module()
    monkeypatch.delenv("GOOGLE_PLACES_API_KEY", raising=False)
    chamado = {"count": 0}

    def fake_runner(*args, **kwargs):
        chamado["count"] += 1
        raise AssertionError("Nao deveria executar enriquecer_google.py sem chave")

    res = mod.run_enrich_google_reviews(runner=fake_runner)
    assert res["status"] == "skipped"
    assert chamado["count"] == 0


def test_run_enrich_google_reviews_executa_quando_ha_chave():
    mod = _load_dag_module()
    comandos = []

    class _Proc:
        returncode = 0
        stderr = ""

    def fake_runner(cmd, **kwargs):
        comandos.append(cmd)
        return _Proc()

    res = mod.run_enrich_google_reviews(runner=fake_runner, api_key="fake-key", limite=15)
    assert res["status"] == "ok"
    assert res["limite"] == 15
    assert any("enriquecer_google.py" in part for part in comandos[0])
    assert "--limite" in comandos[0] and "15" in comandos[0]
