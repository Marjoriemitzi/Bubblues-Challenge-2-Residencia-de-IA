"""Testes da sintese de audio (TTS)."""

from __future__ import annotations

import wave
from pathlib import Path

from orchestrator.audio import AudioSynthesizer, prepare_text_for_speech, select_voice_for_profile


class _FakeSpeechResponse:
    def __init__(self, payload: bytes):
        self.content = payload

    def stream_to_file(self, path: str) -> None:
        Path(path).write_bytes(self.content)


class _FakeSpeechEndpoint:
    def __init__(self, payload: bytes = b"ID3FAKEAUDIOBYTES", fail: bool = False):
        self.payload = payload
        self.fail = fail
        self.calls: list[dict] = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        if self.fail:
            raise RuntimeError("OpenAI TTS timeout simulado")
        return _FakeSpeechResponse(self.payload)


class _FakeOpenAIClient:
    def __init__(self, payload: bytes = b"ID3FAKEAUDIOBYTES", fail: bool = False):
        self.speech_endpoint = _FakeSpeechEndpoint(payload=payload, fail=fail)
        self.audio = type("_Audio", (), {"speech": self.speech_endpoint})()


def test_prepare_text_for_speech_removes_urls_and_markdown():
    raw = (
        "**1. Café Central** (OSM: node/123)\n"
        "• Distância: 1.50 km\n"
        "Verificado no OpenStreetMap (https://www.openstreetmap.org/node/123).\n"
        "Referência OSM: https://www.openstreetmap.org/node/123"
    )
    spoken = prepare_text_for_speech(raw)
    assert "**" not in spoken
    assert "https://" not in spoken
    assert "OSM: node/123" not in spoken
    assert "(" not in spoken
    assert "Referência OSM" not in spoken
    assert "1.50 quilômetros" in spoken
    assert "Café Central" in spoken


def test_select_voice_for_profile_adapts_cadence():
    voice_h, speed_h = select_voice_for_profile("dona_helena")
    voice_c, speed_c = select_voice_for_profile("carla")
    assert voice_h == "nova"
    assert speed_h < 1.0
    assert voice_c == "alloy"
    assert speed_c > 1.0


def test_audio_synthesizer_openai_tts_mock(tmp_path):
    fake_client = _FakeOpenAIClient(payload=b"FAKE_MP3_STREAM")
    synth = AudioSynthesizer(output_dir=tmp_path, client=fake_client)

    res = synth.synthesize("Olá! Café tranquilo encontrado.", request_id="../req/unsafe?1", profile="helena")

    assert res.success is True
    assert res.provider == "openai_tts"
    assert res.fallback_used is False
    assert res.audio_format == "mp3"
    assert res.voice == "nova"
    assert res.speed < 1.0
    assert res.file_path is not None
    out_file = Path(res.file_path)
    assert out_file.exists()
    assert out_file.parent == tmp_path
    assert out_file.read_bytes() == b"FAKE_MP3_STREAM"
    assert fake_client.speech_endpoint.calls[0]["model"] == "tts-1"


def test_audio_synthesizer_falls_back_locally_when_openai_fails(tmp_path):
    failing_client = _FakeOpenAIClient(fail=True)
    synth = AudioSynthesizer(output_dir=tmp_path, client=failing_client)

    res = synth.synthesize("Locais verificados na Asa Sul.", request_id="req-fallback", profile="neutro")

    assert res.success is True
    assert res.fallback_used is True
    assert res.provider in ("gtts", "pyttsx3", "macos_say", "offline_wav")
    assert res.file_path is not None
    out_file = Path(res.file_path)
    assert out_file.exists()
    assert res.size_bytes > 0
    if res.audio_format == "wav":
        with wave.open(str(out_file), "rb") as wf:
            assert wf.getnframes() > 0


def test_audio_synthesizer_disabled(tmp_path):
    synth = AudioSynthesizer(output_dir=tmp_path)
    res = synth.synthesize("Texto qualquer", request_id="req-off", enabled=False)

    assert res.enabled is False
    assert res.success is False
    assert res.provider == "disabled"
    assert res.file_path is None
