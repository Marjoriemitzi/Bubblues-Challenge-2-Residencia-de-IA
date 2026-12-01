"""Testes da sintese de audio (TTS)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from orchestrator.audio import AudioSynthesisResult, AudioSynthesizer, com_audio, prepare_text_for_speech, select_voice_for_profile
from orchestrator.communication import communication_agent
from orchestrator.communication_agent import CommunicationAgent
from orchestrator.graph import build_graph, run
from orchestrator.llm_client import LLMError
from orchestrator.llm_fake import LLMFalso, texto
from orchestrator.stubs import stub_nlu, stub_retrieval


LINK_FALA = "https://www.openstreetmap.org/node/123"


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


@pytest.mark.parametrize("escrito, falado", [
    (f"Fica a 2 km. Link: {LINK_FALA}", "Fica a 2 quilômetros."),
    (f"Abre cedo. Link OSM: {LINK_FALA}. Vale ir.", "Abre cedo. Vale ir."),
    (f"Café Alfa\nFonte OSM: {LINK_FALA}", "Café Alfa."),
    (f"Verificado no OpenStreetMap ({LINK_FALA}).", "Verificado no OpenStreetMap."),
    ("Acessibilidade: wheelchair=yes.", "Acessibilidade: acessível para cadeira de rodas."),
    ("Acessibilidade: wheelchair=limited.", "Acessibilidade: acesso limitado para cadeira de rodas."),
    ("Acessibilidade: wheelchair=no.", "Acessibilidade: sem acesso para cadeira de rodas."),
    ("Acessibilidade: wheelchair=não especificado.", "Acessibilidade: acesso para cadeira de rodas não especificado."),
    ("Área externa: outdoor_seating=no.", "Área externa: sem assentos ao ar livre."),
    ("Café Alfa (amenity=cafe) abre.", "Café Alfa abre."),
    ("Destaques: Características registradas no OpenStreetMap: amenity=cafe, wheelchair=no\nFim", "Fim."),
    ("Horário: Mo-Su 09:00-19:00.", "Horário: segunda a domingo 09:00-19:00."),
    ("Horário: Mo-Fr 08:00-18:00; Sa,Su off.", "Horário: segunda a sexta 08:00-18:00; sábado e domingo fechado."),
    ("Tu pode ir.", "Tu pode ir."),
    ("Distância máxima: 1 km.", "Distância máxima: 1 quilômetro."),
    ("Fica a 11 km.", "Fica a 11 quilômetros."),
])
def test_fala_sem_termos_tecnicos_e_sem_inverter_fatos(escrito, falado):
    assert prepare_text_for_speech(escrito) == falado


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


def _sem_voz_local(monkeypatch):
    """Ambiente sem pyttsx3 e sem o comando `say` (ex.: servidor Linux)."""
    monkeypatch.setitem(sys.modules, "pyttsx3", None)
    monkeypatch.setattr("orchestrator.audio.shutil.which", lambda nome: None)
    for variavel in ("TTS_API_KEY", "OPENAI_API_KEY", "LLM_API_KEY"):
        monkeypatch.delenv(variavel, raising=False)


def test_audio_synthesizer_falls_back_to_local_voice_when_openai_fails(tmp_path, monkeypatch):
    def say_falso(self, texto_falado, base, voz, ritmo):
        alvo = base.with_suffix(".wav")
        alvo.write_bytes(b"VOZ")
        return AudioSynthesisResult(success=True, provider="macos_say", file_path=str(alvo), size_bytes=3,
                                    fallback_used=True)

    _sem_voz_local(monkeypatch)
    monkeypatch.setattr(AudioSynthesizer, "_synthesize_macos_say", say_falso)
    synth = AudioSynthesizer(output_dir=tmp_path, client=_FakeOpenAIClient(fail=True))

    res = synth.synthesize("Locais verificados na Asa Sul.", request_id="req-fallback")

    assert res.success is True and res.provider == "macos_say" and res.fallback_used
    assert "timeout simulado" in res.error


@pytest.mark.parametrize("cliente", [None, _FakeOpenAIClient(fail=True), _FakeOpenAIClient(payload=b"")])
def test_sem_voz_disponivel_a_falha_e_explicita(tmp_path, monkeypatch, cliente):
    _sem_voz_local(monkeypatch)

    res = AudioSynthesizer(output_dir=tmp_path, client=cliente).synthesize("Recomendo o Café X.", request_id="req-mudo")

    assert res.success is False and res.provider == "unavailable"
    assert res.file_path is None and res.size_bytes == 0 and "Nenhuma voz" in res.error
    assert list(tmp_path.iterdir()) == []  # nem bipe, nem arquivo parcial


def test_sem_voz_o_grafo_ainda_entrega_o_texto(tmp_path, monkeypatch):
    _sem_voz_local(monkeypatch)
    agente = com_audio(lambda s: {"final_response": "resposta boa"}, AudioSynthesizer(output_dir=tmp_path), habilitado=True)

    estado = run(build_graph(stub_nlu(), stub_retrieval, agente), "x", "req-mudo")

    assert estado["final_response"] == "resposta boa" and not estado.get("error")
    assert estado["audio_output"]["success"] is False


@pytest.mark.parametrize("variaveis, esperada", [
    ({"LLM_API_KEY": "chave-de-outro-provedor"}, None),
    ({"DEEPSEEK_API_KEY": "chave-deepseek"}, None),
    ({"OPENAI_API_KEY": "sua_chave_openai_aqui"}, None),
    ({"OPENAI_API_KEY": "chave-openai"}, "chave-openai"),
    ({"TTS_API_KEY": "chave-tts", "OPENAI_API_KEY": "chave-openai"}, "chave-tts"),
])
def test_tts_so_usa_chave_destinada_a_ele(tmp_path, monkeypatch, variaveis, esperada):
    for nome in ("TTS_API_KEY", "OPENAI_API_KEY", "LLM_API_KEY", "LLM_BASE_URL", "DEEPSEEK_API_KEY"):
        monkeypatch.delenv(nome, raising=False)
    for nome, valor in variaveis.items():
        monkeypatch.setenv(nome, valor)

    assert AudioSynthesizer(output_dir=tmp_path).api_key == esperada


def test_audio_synthesizer_disabled(tmp_path):
    synth = AudioSynthesizer(output_dir=tmp_path)
    res = synth.synthesize("Texto qualquer", request_id="req-off", enabled=False)

    assert res.enabled is False
    assert res.success is False
    assert res.provider == "disabled"
    assert res.file_path is None


# ------------------------------------------------------------------ camada com_audio no Communication Agent

LINK = "https://www.openstreetmap.org/node/1"
BOA = f"Local POI-01 fica a 1.2 km e é acessível. O raio foi ampliado de 3 km para 5 km. {LINK}"


def _sintetizador(tmp_path, **kw):
    return AudioSynthesizer(output_dir=tmp_path, client=_FakeOpenAIClient(**kw))


def _grafo(tmp_path, agente, **nlu):
    return build_graph(stub_nlu(temporal_constraints={}, **nlu), stub_retrieval,
                       com_audio(agente, _sintetizador(tmp_path), habilitado=True))


@pytest.mark.parametrize("llm, nota", [
    (LLMFalso(texto(BOA)), "comunicacao llm"),
    (LLMFalso(LLMError("fora do ar")), "formatador deterministico"),
])
def test_audio_no_grafo_com_llm_e_com_a_reserva(tmp_path, llm, nota):
    estado = run(_grafo(tmp_path, CommunicationAgent(llm)), "pedido sigiloso", "req-audio")

    assert LINK in estado["final_response"]
    assert estado["audio_output"]["success"] and Path(estado["audio_output"]["file_path"]).exists()
    assert "Local POI-01" in estado["audio_output"]["text_spoken"]
    ultima = estado["agent_trace"][-1].note
    assert nota in ultima and "audio=openai_tts" in ultima and "sigiloso" not in ultima


def test_audio_no_desvio_deterministico(tmp_path):
    grafo = _grafo(tmp_path, CommunicationAgent(LLMFalso()), intent_valid=False, out_of_scope=True,
                   out_of_scope_reason="Frete não faz parte do Bubbles.")

    estado = run(grafo, "frete", "req-oos")

    assert "fora do escopo" in estado["final_response"]
    assert "Frete" in estado["audio_output"]["text_spoken"]


def test_falha_do_tts_preserva_o_texto(tmp_path):
    class Quebrado:
        def synthesize(self, **kw):
            raise OSError("disco cheio")

    agente = com_audio(lambda s: {"final_response": "resposta boa", "note": "n"}, Quebrado(), habilitado=True)
    estado = run(build_graph(stub_nlu(), stub_retrieval, agente), "x", "req-falha")

    assert estado["final_response"] == "resposta boa" and not estado.get("error")
    assert estado["audio_output"]["success"] is False
    assert "OSError" in estado["audio_output"]["error"] and "disco cheio" not in estado["audio_output"]["error"]


@pytest.mark.parametrize("padrao, no_pedido, esperado", [
    (True, False, False), (False, True, True), (False, None, False), (True, None, True),
])
def test_run_liga_e_desliga_o_audio_por_pedido(tmp_path, padrao, no_pedido, esperado):
    agente = com_audio(lambda s: {"final_response": "ok"}, _sintetizador(tmp_path), habilitado=padrao)
    estado = run(build_graph(stub_nlu(), stub_retrieval, agente), "x", "req-flag", audio_enabled=no_pedido)

    assert estado["audio_output"]["enabled"] is esperado


def test_run_repassa_o_perfil_para_a_voz(tmp_path):
    agente = com_audio(lambda s: {"final_response": "ok"}, _sintetizador(tmp_path), habilitado=True)
    grafo = build_graph(stub_nlu(), stub_retrieval, agente)

    assert run(grafo, "x", "req-carla", user_profile="Carla Mendes")["audio_output"]["voice"] == "alloy"
    assert run(grafo, "x", "req-acess")["audio_output"]["speed"] < 1.0  # wheelchair_required => helena


def test_formatador_trata_erro_e_pedido_nao_interpretado():
    assert "tente novamente" in communication_agent({"error": "retrieval: TimeoutError"})["final_response"]
    assert "reformular" in communication_agent({})["final_response"]
