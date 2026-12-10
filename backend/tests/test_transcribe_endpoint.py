"""Testes de POST /api/intent/transcribe (entrada por voz com Whisper local)."""

from __future__ import annotations

import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.app.main import create_app
from orchestrator import audio_input


@pytest.fixture()
def client():
    with TestClient(create_app()) as c:
        yield c


@pytest.fixture()
def capturado(monkeypatch):
    """Substitui o Whisper: registra o arquivo recebido e devolve um texto fixo."""
    info: dict = {}

    def fake_transcribe(path, language="pt"):
        p = Path(path)
        info["path"] = p
        info["existia"] = p.exists()
        info["bytes"] = p.read_bytes()
        info["language"] = language
        return info.get("texto", "Quero um café tranquilo na Asa Sul")

    monkeypatch.setattr(audio_input, "transcribe_audio", fake_transcribe)
    return info


def test_transcreve_e_apaga_o_audio(client, capturado):
    r = client.post(
        "/api/intent/transcribe",
        files={"audio": ("pedido.m4a", b"AUDIO-M4A", "audio/m4a")},
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["text"] == "Quero um café tranquilo na Asa Sul"
    assert body["durationMs"] >= 0
    assert capturado["existia"] and capturado["bytes"] == b"AUDIO-M4A"
    assert capturado["language"] == "pt"
    assert capturado["path"].suffix == ".m4a"
    assert not capturado["path"].exists()  # RNF02: áudio apagado após a transcrição


def test_extensao_vem_do_mime_do_navegador(client, capturado):
    r = client.post(
        "/api/intent/transcribe",
        files={"audio": ("blob", b"OPUS", "audio/webm;codecs=opus")},
    )
    assert r.status_code == 200
    assert capturado["path"].suffix == ".webm"


def test_formato_nao_suportado(client, capturado):
    r = client.post("/api/intent/transcribe", files={"audio": ("x.txt", b"oi", "text/plain")})
    assert r.status_code == 415
    assert "path" not in capturado


def test_audio_vazio(client, capturado):
    r = client.post("/api/intent/transcribe", files={"audio": ("a.wav", b"", "audio/wav")})
    assert r.status_code == 400


def test_audio_grande_demais(client, capturado, monkeypatch):
    monkeypatch.setenv("TRANSCRIPTION_MAX_BYTES", "10")
    from backend.app.config import get_settings

    get_settings.cache_clear()
    try:
        r = client.post("/api/intent/transcribe", files={"audio": ("a.wav", b"x" * 11, "audio/wav")})
    finally:
        get_settings.cache_clear()
    assert r.status_code == 413
    # Nenhum arquivo temporário de voz sobra no servidor
    assert not list(Path(tempfile.gettempdir()).glob("bubbles-voz-*"))


def test_nada_reconhecido_vira_422(client, capturado):
    capturado["texto"] = ""
    r = client.post("/api/intent/transcribe", files={"audio": ("a.wav", b"RIFF", "audio/wav")})
    assert r.status_code == 422
    assert "digite" in r.json()["detail"]


def test_falha_do_whisper_vira_422_sem_vazar_detalhes(client, monkeypatch):
    def quebra(path, language="pt"):
        raise RuntimeError("detalhe interno com texto do usuário")

    monkeypatch.setattr(audio_input, "transcribe_audio", quebra)
    r = client.post("/api/intent/transcribe", files={"audio": ("a.wav", b"RIFF", "audio/wav")})
    assert r.status_code == 422
    assert "detalhe interno" not in r.text


def test_entrada_por_voz_desativada(client, capturado, monkeypatch):
    monkeypatch.setenv("WHISPER_ENABLED", "false")
    from backend.app.config import get_settings

    get_settings.cache_clear()
    try:
        r = client.post("/api/intent/transcribe", files={"audio": ("a.wav", b"RIFF", "audio/wav")})
    finally:
        get_settings.cache_clear()
    assert r.status_code == 503


def test_trace_registra_motivo_da_recusa(client, capturado):
    from orchestrator import observabilidade
    from orchestrator.tests.test_audio_input import _FakeLangfuse

    fake = _FakeLangfuse()
    observabilidade.configurar(fake)
    try:
        r = client.post("/api/intent/transcribe", files={"audio": ("x.txt", b"oi", "text/plain")},
                        headers={"user-agent": "okhttp/4.12"})
    finally:
        observabilidade.configurar(None)
    assert r.status_code == 415
    (obs,) = [o for o in fake.observacoes if o["nome"] == "voz.transcrever_pedido"]
    assert obs["metadata"]["plataforma"] == "android"
    final = obs["updates"][-1]
    assert final["level"] == "WARNING" and final["status_message"] == "formato: HTTP 415"
    assert final["output"]["etapa"] == "formato"


def test_trace_de_sucesso_tem_status_e_duracao(client, capturado):
    from orchestrator import observabilidade
    from orchestrator.tests.test_audio_input import _FakeLangfuse

    fake = _FakeLangfuse()
    observabilidade.configurar(fake)
    try:
        r = client.post("/api/intent/transcribe", files={"audio": ("p.m4a", b"AUDIO", "audio/m4a")})
    finally:
        observabilidade.configurar(None)
    assert r.status_code == 200
    (obs,) = [o for o in fake.observacoes if o["nome"] == "voz.transcrever_pedido"]
    metas = [u["metadata"] for u in obs["updates"] if "metadata" in u]
    assert metas[-1]["bytes"] == 5 and metas[-1]["formato"] == ".m4a" and "fila_ms" in metas[-1]
    assert obs["updates"][-1]["output"] == {"status": 200, "caracteres": len("Quero um café tranquilo na Asa Sul")}
