from types import SimpleNamespace

import pytest

from orchestrator import audio_input


@pytest.fixture(autouse=True)
def _sem_modelo_real(monkeypatch):
    monkeypatch.setattr(audio_input, "_ensure_ffmpeg", lambda: None)


def test_transcribe_audio_success(monkeypatch, tmp_path):
    audio_file = tmp_path / "teste.wav"
    audio_file.write_bytes(b"audio de teste")

    class FakeModel:
        def transcribe(self, path, **kwargs):
            assert path == str(audio_file)
            assert kwargs["language"] == "pt"
            assert kwargs["vad_filter"] is True
            assert "Asa Sul" in kwargs["initial_prompt"]
            return {"text": "  Olá, preciso de ajuda.  "}

    monkeypatch.setattr(audio_input, "_get_model", lambda name: FakeModel())

    result = audio_input.transcribe_audio(audio_file)

    assert result == "Olá, preciso de ajuda."


def test_transcribe_audio_junta_segmentos_do_faster_whisper(monkeypatch, tmp_path):
    audio_file = tmp_path / "pedido.m4a"
    audio_file.write_bytes(b"audio de teste")
    segmentos = iter([SimpleNamespace(text=" Quero um café "), SimpleNamespace(text=" na Asa Sul. ")])

    class FakeModel:
        def transcribe(self, path, **kwargs):
            return segmentos, SimpleNamespace(language="pt")

    monkeypatch.setattr(audio_input, "_get_model", lambda name: FakeModel())

    assert audio_input.transcribe_audio(audio_file) == "Quero um café na Asa Sul."


def test_modelo_configuravel_por_ambiente(monkeypatch, tmp_path):
    audio_file = tmp_path / "a.wav"
    audio_file.write_bytes(b"x")
    pedidos = []

    class FakeModel:
        def transcribe(self, path, **kwargs):
            return {"text": "ok"}

    def fake_get_model(name):
        pedidos.append(name)
        return FakeModel()

    monkeypatch.setattr(audio_input, "_get_model", fake_get_model)
    monkeypatch.setenv("WHISPER_MODEL", "base")

    audio_input.transcribe_audio(audio_file)

    assert pedidos == ["base"]


def test_transcribe_audio_file_not_found(tmp_path):
    audio_file = tmp_path / "inexistente.wav"

    with pytest.raises(FileNotFoundError):
        audio_input.transcribe_audio(audio_file)
