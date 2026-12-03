
import pytest

from orchestrator import audio_input


def test_transcribe_audio_success(monkeypatch, tmp_path):
    audio_file = tmp_path / "teste.wav"
    audio_file.write_bytes(b"audio de teste")

    class FakeModel:
        def transcribe(self, path, **kwargs):
            assert path == str(audio_file)
            assert kwargs["language"] == "pt"
            assert kwargs["fp16"] is False
            return {"text": "  Olá, preciso de ajuda.  "}

    monkeypatch.setattr(audio_input, "_ensure_ffmpeg", lambda: None)
    monkeypatch.setattr(
        audio_input, "_get_model", lambda name: FakeModel()
    )

    result = audio_input.transcribe_audio(audio_file)

    assert result == "Olá, preciso de ajuda."


def test_transcribe_audio_file_not_found(tmp_path):
    audio_file = tmp_path / "inexistente.wav"

    with pytest.raises(FileNotFoundError):
        audio_input.transcribe_audio(audio_file)
