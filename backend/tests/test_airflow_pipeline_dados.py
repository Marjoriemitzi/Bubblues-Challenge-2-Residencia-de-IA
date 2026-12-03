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
