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


# --- Tracing no Langfuse -----------------------------------------------------------------------


class _FakeObs:
    def __init__(self, registro, nome, kw):
        self.registro = {"nome": nome, **kw, "updates": []}
        registro.append(self.registro)

    def update(self, **kw):
        self.registro["updates"].append(kw)


class _FakeLangfuse:
    def __init__(self):
        self.observacoes = []

    def start_as_current_observation(self, name, **kw):
        obs = _FakeObs(self.observacoes, name, kw)

        class _CM:
            def __enter__(self_inner):
                return obs

            def __exit__(self_inner, *a):
                return False

        return _CM()


@pytest.fixture()
def langfuse_falso():
    from orchestrator import observabilidade

    fake = _FakeLangfuse()
    observabilidade.configurar(fake)
    yield fake
    observabilidade.configurar(None)


def _modelo_com_segmentos():
    segs = [
        SimpleNamespace(text=" Quero um café ", start=0.0, end=1.8, avg_logprob=-0.21, no_speech_prob=0.01),
        SimpleNamespace(text=" na Asa Sul. ", start=1.8, end=3.1, avg_logprob=-0.35, no_speech_prob=0.02),
    ]
    info = SimpleNamespace(duration=3.4, duration_after_vad=3.1, language="pt", language_probability=0.98)

    class FakeModel:
        def transcribe(self, path, **kwargs):
            return iter(segs), info

    return FakeModel()


def test_trace_registra_o_que_foi_captado_com_texto(monkeypatch, tmp_path, langfuse_falso):
    audio_file = tmp_path / "pedido.m4a"
    audio_file.write_bytes(b"x" * 1234)
    monkeypatch.setattr(audio_input, "_get_model", lambda name: _modelo_com_segmentos())
    monkeypatch.setenv("LANGFUSE_LOG_TRANSCRIPTS", "1")

    assert audio_input.transcribe_audio(audio_file) == "Quero um café na Asa Sul."

    (obs,) = langfuse_falso.observacoes
    assert obs["nome"] == "whisper.transcrever" and obs["as_type"] == "generation"
    assert obs["model"] == "faster-whisper-small"
    final = obs["updates"][-1]
    assert final["output"] == "Quero um café na Asa Sul."
    meta = final["metadata"]
    assert meta["bytes"] == 1234 and meta["formato"] == ".m4a"
    assert meta["duration"] == 3.4 and meta["language_probability"] == 0.98
    assert meta["segmentos"][0] == {"start": 0.0, "end": 1.8, "avg_logprob": -0.21, "no_speech_prob": 0.01,
                                    "text": "Quero um café"}
    assert "level" not in final


def test_trace_sem_flag_nao_grava_texto(monkeypatch, tmp_path, langfuse_falso):
    audio_file = tmp_path / "pedido.webm"
    audio_file.write_bytes(b"x")
    monkeypatch.setattr(audio_input, "_get_model", lambda name: _modelo_com_segmentos())
    monkeypatch.delenv("LANGFUSE_LOG_TRANSCRIPTS", raising=False)

    audio_input.transcribe_audio(audio_file)

    final = langfuse_falso.observacoes[0]["updates"][-1]
    assert final["output"] == {"caracteres": len("Quero um café na Asa Sul.")}
    assert all("text" not in s for s in final["metadata"]["segmentos"])


def test_trace_marca_aviso_quando_nada_e_reconhecido(monkeypatch, tmp_path, langfuse_falso):
    audio_file = tmp_path / "silencio.wav"
    audio_file.write_bytes(b"x")

    class Mudo:
        def transcribe(self, path, **kwargs):
            return iter([]), SimpleNamespace(duration=2.0, duration_after_vad=0.0, language="pt",
                                             language_probability=0.5)

    monkeypatch.setattr(audio_input, "_get_model", lambda name: Mudo())

    assert audio_input.transcribe_audio(audio_file) == ""
    final = langfuse_falso.observacoes[0]["updates"][-1]
    assert final["level"] == "WARNING" and final["status_message"] == "nenhuma fala reconhecida"
    assert final["metadata"]["duration_after_vad"] == 0.0


def test_trace_marca_erro_do_whisper(monkeypatch, tmp_path, langfuse_falso):
    audio_file = tmp_path / "corrompido.m4a"
    audio_file.write_bytes(b"x")

    class Quebrado:
        def transcribe(self, path, **kwargs):
            raise RuntimeError("Invalid data found when processing input")

    monkeypatch.setattr(audio_input, "_get_model", lambda name: Quebrado())

    with pytest.raises(RuntimeError):
        audio_input.transcribe_audio(audio_file)
    ultimo = langfuse_falso.observacoes[0]["updates"][-1]
    assert ultimo == {"level": "ERROR", "status_message": "RuntimeError"}
