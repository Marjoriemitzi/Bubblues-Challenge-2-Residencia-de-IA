"""Sintese de audio (Text-to-Speech) para o Communication_Agent do Bubbles.

Cadeia de provedores com degradacao graciosa (RNF03 - acessibilidade):
  1. OpenAI TTS (`tts-1`), quando ha chave OpenAI configurada (`TTS_API_KEY` ou
     `OPENAI_API_KEY`). Chaves de outros usos (ex.: `LLM_API_KEY`) nunca sao usadas.
  2. Fallback local, sem enviar o texto a terceiros:
     - `pyttsx3` (opcional, se instalado);
     - `say` nativo do macOS (verificando que o arquivo gerado contem frames reais).
Sem nenhuma voz disponivel, o resultado e `success=False` (`provider="unavailable"`) e a resposta segue so em texto.

Nada do texto livre original do usuario (`raw_query`) e usado para nomear
arquivos ou registrar logs (RNF02).
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
import wave
from pathlib import Path
from typing import Any, Callable, Optional, Tuple

from pydantic import BaseModel, Field

from .perfil import resolver_perfil

DEFAULT_AUDIO_DIR = "audio_outputs"
DEFAULT_OPENAI_TTS_MODEL = "tts-1"
DEFAULT_AUDIO_FORMAT = "mp3"

_RE_MARKDOWN_DECORATION = re.compile(r"[*_`#]+")
_RE_MARKDOWN_LINK = re.compile(r"\[([^\]]+)\]\((https?://[^)]+)\)")
_RE_PAREN_URL = re.compile(r"\(\s*https?://[^)\s]+\s*\)")
# A URL sai junto com o rotulo que a apresenta; a pontuacao final da frase fica.
_RE_URL = re.compile(
    r"(?:\b(?:Link|Fonte|Refer[êe]ncia|Mapa)(?:\s+(?:(?:do|no)\s+)?(?:OSM|OpenStreetMap))?\s*:\s*)?"
    r"https?://[^\s)\]>\"']*[^\s)\]>\"'.,;:!?]",
    re.IGNORECASE,
)
_RE_EMPTY_PARENS = re.compile(r"\(\s*\)")
# Lista bruta de tags dos formatadores deterministicos: vai ate o fim da linha.
_RE_TAG_LIST = re.compile(r"Caracter[íi]sticas registradas no OpenStreetMap:.*", re.IGNORECASE)
_RE_OSM_TAG = re.compile(r"\b([a-z][a-z_:]*)=(não especificado|não informado|[\w;:+-]+)")
# So traducoes que dizem o mesmo que a tag; as demais ficam fora da fala (e seguem no texto).
_TAGS_FALADAS = {
    ("wheelchair", "yes"): "acessível para cadeira de rodas",
    ("wheelchair", "limited"): "acesso limitado para cadeira de rodas",
    ("wheelchair", "no"): "sem acesso para cadeira de rodas",
    ("wheelchair", "não especificado"): "acesso para cadeira de rodas não especificado",
    ("outdoor_seating", "yes"): "com assentos ao ar livre",
    ("outdoor_seating", "no"): "sem assentos ao ar livre",
}
_DIAS_OSM = {
    "Mo": "segunda", "Tu": "terça", "We": "quarta", "Th": "quinta",
    "Fr": "sexta", "Sa": "sábado", "Su": "domingo", "PH": "feriados",
}
_DIA = "(?:" + "|".join(_DIAS_OSM) + ")"
# Abreviacoes so contam como dias quando vem antes de um horario ou de "off" ("Tu" tambem e portugues).
_RE_DIAS = re.compile(rf"\b{_DIA}(?:\s*[-,]\s*{_DIA})*(?=\s+(?:\d|off\b))")
_RE_OFF = re.compile(rf"({'|'.join(_DIAS_OSM.values())})\s+off\b")
_RE_EMPTY_LABEL_LINE = re.compile(r"^(?:Destaques|Por que foi recomendado|Fonte(?: OSM)?|Link(?: OSM)?)\s*:\s*\.?$", re.IGNORECASE)
_RE_OSM_PARENS = re.compile(r"\(\s*OSM:\s*[^)]+\)", re.IGNORECASE)
_RE_MULTI_NEWLINE = re.compile(r"\n{2,}")
_RE_WHITESPACE = re.compile(r"[ \t]{2,}")
_RE_KM = re.compile(r"(\d+(?:[.,]\d+)?)\s*km\b", re.IGNORECASE)
_RE_SAFE_ID = re.compile(r"[^A-Za-z0-9_-]+")


class AudioSynthesisResult(BaseModel):
    """Metadados da sintese de audio gerada pelo Communication_Agent."""

    enabled: bool = True
    success: bool = False
    provider: str = "disabled"
    file_path: Optional[str] = None
    audio_format: Optional[str] = None
    voice: Optional[str] = None
    model: Optional[str] = None
    speed: Optional[float] = None
    size_bytes: int = Field(default=0, ge=0)
    text_spoken: str = ""
    fallback_used: bool = False
    error: Optional[str] = None


def _sanitize_request_id(request_id: str) -> str:
    cleaned = _RE_SAFE_ID.sub("_", (request_id or "req").strip()).strip("_")
    return cleaned[:64] or "req"


def _dias_por_extenso(trecho: re.Match) -> str:
    texto = re.sub(r"\s*-\s*", " a ", trecho.group(0))
    texto = re.sub(r"\s*,\s*", " e ", texto)
    return re.sub(_DIA, lambda dia: _DIAS_OSM[dia.group(0)], texto)


def prepare_text_for_speech(text: str) -> str:
    """Converte a resposta textual em texto limpo para leitura em voz alta.

    Preserva nomes, distancias e avisos sem adicionar dados novos (RNF01). Saem da fala o que so faz sentido
    escrito: marcacoes, URLs com seus rotulos, a lista bruta de tags e tags do OSM sem traducao segura.
    """
    if not text:
        return ""

    spoken = _RE_MARKDOWN_LINK.sub(r"\1", text)
    spoken = _RE_OSM_PARENS.sub("", spoken)
    spoken = _RE_PAREN_URL.sub("", spoken)
    spoken = _RE_URL.sub("", spoken)
    spoken = _RE_TAG_LIST.sub("", spoken)
    # Antes de limpar o Markdown, que apagaria o "_" de nomes como outdoor_seating.
    spoken = _RE_OSM_TAG.sub(lambda tag: _TAGS_FALADAS.get((tag.group(1), tag.group(2)), ""), spoken)
    spoken = _RE_DIAS.sub(_dias_por_extenso, spoken)
    spoken = _RE_OFF.sub(r"\1 fechado", spoken)
    spoken = _RE_EMPTY_PARENS.sub("", spoken)
    spoken = _RE_MARKDOWN_DECORATION.sub("", spoken)
    spoken = _RE_KM.sub(lambda m: f"{m.group(1)} quilômetro{'' if m.group(1) == '1' else 's'}", spoken)

    # Transforma marcadores de lista em pausas naturais de fala
    lines = []
    for raw_line in spoken.splitlines():
        line = raw_line.strip()
        if not line or _RE_EMPTY_LABEL_LINE.match(line):
            continue
        line = re.sub(r"^[•\-–—]\s*", "", line)
        line = re.sub(r"\s*\|\s*", ". ", line)
        line = re.sub(r"\s+([.,!?;:])", r"\1", line)
        if line and line[-1] not in ".!?:;":
            line += "."
        lines.append(line)

    joined = " ".join(lines)
    joined = _RE_MULTI_NEWLINE.sub(" ", joined)
    joined = _RE_WHITESPACE.sub(" ", joined)
    joined = re.sub(r"\s+([.,!?;:])", r"\1", joined)
    joined = re.sub(r"(?<!\.)\.(?:\s*\.)(?!\.)", ".", joined)  # ponto que sobrou ao remover um link
    return joined.strip()


def select_voice_for_profile(profile: str, provider: str = "openai_tts") -> Tuple[str, float]:
    """Seleciona voz e velocidade adequadas a persona (RNF03)."""
    prof = (profile or "neutro").strip().lower()
    if provider == "macos_say":
        if "helena" in prof:
            return "Luciana", 165.0
        if "carla" in prof:
            return "Luciana", 195.0
        return "Luciana", 180.0

    # Padrao OpenAI TTS (`tts-1`)
    if "helena" in prof:
        return "nova", 0.92  # Tom calmo, acolhedor e ritmo pausado
    if "carla" in prof:
        return "alloy", 1.05  # Tom objetivo e direto
    return "nova", 1.0


def _resolve_openai_tts_key(explicit_key: Optional[str] = None) -> Optional[str]:
    """Chave para o TTS da OpenAI: a passada no codigo, `TTS_API_KEY` ou `OPENAI_API_KEY`.

    Nao tenta adivinhar o dono de outras chaves: enviar a de outro provedor a OpenAI a exporia.
    """
    for raw in (explicit_key, os.getenv("TTS_API_KEY"), os.getenv("OPENAI_API_KEY")):
        key = (raw or "").strip()
        if key and "sua_chave" not in key and "sk-..." not in key:
            return key
    return None


def _wav_has_audio_frames(path: Path) -> bool:
    try:
        with wave.open(str(path), "rb") as wf:
            return wf.getnframes() > 0 and wf.getframerate() > 0
    except Exception:
        return False


class AudioSynthesizer:
    """Sintetizador TTS com OpenAI `tts-1` e fallback local offline."""

    def __init__(
        self,
        output_dir: str | Path = DEFAULT_AUDIO_DIR,
        api_key: Optional[str] = None,
        model: str = DEFAULT_OPENAI_TTS_MODEL,
        voice: Optional[str] = None,
        response_format: str = DEFAULT_AUDIO_FORMAT,
        enable_local_fallback: bool = True,
        client: Any = None,
    ):
        self.output_dir = Path(output_dir)
        self.api_key = _resolve_openai_tts_key(api_key)
        self.model = model
        self.voice_override = voice
        self.response_format = response_format
        self.enable_local_fallback = enable_local_fallback
        self.client = client

    def _synthesize_openai(
        self,
        spoken_text: str,
        target_path: Path,
        voice: str,
        speed: float,
    ) -> AudioSynthesisResult:
        client = self.client
        if client is None:
            if not self.api_key:
                raise RuntimeError("Chave OpenAI TTS nao configurada")
            from openai import OpenAI  # noqa: PLC0415

            client = OpenAI(api_key=self.api_key)

        response = client.audio.speech.create(
            model=self.model,
            voice=voice,
            input=spoken_text,
            response_format=self.response_format,
            speed=speed,
        )

        if hasattr(response, "stream_to_file"):
            response.stream_to_file(str(target_path))
        elif hasattr(response, "write_to_file"):
            response.write_to_file(str(target_path))
        elif hasattr(response, "read"):
            target_path.write_bytes(response.read())
        else:
            content = getattr(response, "content", None)
            if not isinstance(content, (bytes, bytearray)):
                raise TypeError("Resposta TTS sem conteudo binario suportado")
            target_path.write_bytes(bytes(content))

        size = target_path.stat().st_size if target_path.exists() else 0
        if size == 0:
            raise RuntimeError("Arquivo de audio vazio retornado pelo OpenAI TTS")

        return AudioSynthesisResult(
            enabled=True,
            success=True,
            provider="openai_tts",
            file_path=str(target_path),
            audio_format=self.response_format,
            voice=voice,
            model=self.model,
            speed=speed,
            size_bytes=size,
            text_spoken=spoken_text,
            fallback_used=False,
        )

    def _synthesize_pyttsx3(self, spoken_text: str, base_path: Path, rate_wpm: float) -> Optional[AudioSynthesisResult]:
        try:
            import pyttsx3  # noqa: PLC0415
        except ImportError:
            return None

        target = base_path.with_suffix(".wav")
        try:
            engine = pyttsx3.init()
            engine.setProperty("rate", int(rate_wpm))
            engine.save_to_file(spoken_text, str(target))
            engine.runAndWait()
            if target.exists() and _wav_has_audio_frames(target):
                return AudioSynthesisResult(
                    enabled=True,
                    success=True,
                    provider="pyttsx3",
                    file_path=str(target),
                    audio_format="wav",
                    voice="local",
                    model="pyttsx3",
                    speed=round(rate_wpm / 180.0, 2),
                    size_bytes=target.stat().st_size,
                    text_spoken=spoken_text,
                    fallback_used=True,
                )
        except Exception:
            pass
        if target.exists():
            target.unlink(missing_ok=True)
        return None

    def _synthesize_macos_say(
        self,
        spoken_text: str,
        base_path: Path,
        voice: str,
        rate_wpm: float,
    ) -> Optional[AudioSynthesisResult]:
        say_bin = shutil.which("say")
        if not say_bin:
            return None

        target = base_path.with_suffix(".wav")
        try:
            with tempfile.NamedTemporaryFile("w", suffix=".txt", encoding="utf-8", delete=False) as tf:
                tf.write(spoken_text)
                txt_path = Path(tf.name)
            try:
                cmd = [
                    say_bin,
                    "-v",
                    voice,
                    "-r",
                    str(int(rate_wpm)),
                    "--file-format=WAVE",
                    "--data-format=LEI16@22050",
                    "-o",
                    str(target),
                    "-f",
                    str(txt_path),
                ]
                proc = subprocess.run(cmd, capture_output=True, text=True, timeout=20, check=False)
            finally:
                txt_path.unlink(missing_ok=True)

            if proc.returncode == 0 and target.exists() and _wav_has_audio_frames(target):
                return AudioSynthesisResult(
                    enabled=True,
                    success=True,
                    provider="macos_say",
                    file_path=str(target),
                    audio_format="wav",
                    voice=voice,
                    model="macos_say",
                    speed=round(rate_wpm / 180.0, 2),
                    size_bytes=target.stat().st_size,
                    text_spoken=spoken_text,
                    fallback_used=True,
                )
        except Exception:
            pass
        if target.exists():
            target.unlink(missing_ok=True)
        return None

    def synthesize(
        self,
        text: str,
        request_id: str = "req",
        profile: str = "neutro",
        enabled: bool = True,
    ) -> AudioSynthesisResult:
        """Sintetiza `text` em audio, aplicando fallback local em caso de indisponibilidade."""
        if not enabled:
            return AudioSynthesisResult(enabled=False, success=False, provider="disabled", text_spoken="")

        spoken_text = prepare_text_for_speech(text)
        if not spoken_text:
            return AudioSynthesisResult(
                enabled=True,
                success=False,
                provider="error",
                error="Texto vazio para sintese de audio",
            )

        try:
            self.output_dir.mkdir(parents=True, exist_ok=True)
        except Exception as exc:
            return AudioSynthesisResult(
                enabled=True,
                success=False,
                provider="error",
                text_spoken=spoken_text,
                error=f"Falha ao criar diretorio de audio: {type(exc).__name__}",
            )

        safe_id = _sanitize_request_id(request_id)
        base_path = self.output_dir / f"{safe_id}_response"

        voice_openai, speed_openai = select_voice_for_profile(profile, provider="openai_tts")
        if self.voice_override:
            voice_openai = self.voice_override

        openai_error: Optional[str] = None
        if self.client is not None or self.api_key:
            try:
                openai_target = base_path.with_suffix(f".{self.response_format}")
                return self._synthesize_openai(spoken_text, openai_target, voice_openai, speed_openai)
            except Exception as exc:
                openai_error = f"{type(exc).__name__}: {exc}"
                openai_target.unlink(missing_ok=True)  # nao deixa arquivo parcial ou vazio

        if not self.enable_local_fallback:
            return AudioSynthesisResult(
                enabled=True,
                success=False,
                provider="openai_tts",
                text_spoken=spoken_text,
                error=openai_error or "Provedor OpenAI TTS indisponivel e fallback local desabilitado",
            )

        say_voice, say_rate = select_voice_for_profile(profile, provider="macos_say")

        for attempt in (
            lambda: self._synthesize_pyttsx3(spoken_text, base_path, say_rate),
            lambda: self._synthesize_macos_say(spoken_text, base_path, say_voice, say_rate),
        ):
            res = attempt()
            if res is not None:
                if openai_error:
                    res.error = f"Fallback acionado apos falha OpenAI TTS ({openai_error})"
                return res

        # Sem voz disponivel: falha explicita. Um som sem fala nao conta como audio (RNF03).
        return AudioSynthesisResult(
            enabled=True,
            success=False,
            provider="unavailable",
            text_spoken=spoken_text,
            error="; ".join(x for x in ("Nenhuma voz disponivel para sintese de audio", openai_error) if x),
        )


def audio_habilitado_por_ambiente() -> bool:
    """`COMMUNICATION_AUDIO_ENABLED` (padrao: ligado)."""
    flag = (os.getenv("COMMUNICATION_AUDIO_ENABLED") or "true").strip().lower()
    return flag not in ("0", "false", "no", "off")


def com_audio(
    agente: Callable[[Any], dict],
    sintetizador: Optional[AudioSynthesizer] = None,
    habilitado: Optional[bool] = None,
) -> Callable[[Any], dict]:
    """Envolve um agente de comunicacao: fala o `final_response` pronto e acrescenta `audio_output`.

    O texto do agente nunca e alterado. Falha de audio nao levanta excecao, porque o grafo trocaria
    uma resposta boa pela mensagem fixa de falha. `state["audio_enabled"]`, quando presente, vale
    mais que `habilitado` (ou a variavel de ambiente).
    """
    if habilitado is None:
        habilitado = audio_habilitado_por_ambiente()

    def comunicacao_com_audio(state: Any) -> dict:
        saida = dict(agente(state))
        texto = saida.get("final_response")
        if not texto:
            return saida
        pedido = state.get("audio_enabled")
        falar = habilitado if pedido is None else bool(pedido)
        try:
            # Criado na hora do uso, quando o .env ja foi carregado.
            sintese = (sintetizador or AudioSynthesizer()).synthesize(
                text=str(texto),
                request_id=str(state.get("request_id") or "req"),
                profile=resolver_perfil(state),
                enabled=falar,
            )
        except Exception as exc:  # so o tipo: a mensagem pode conter texto do usuario (RNF02)
            sintese = AudioSynthesisResult(
                enabled=True, success=False, provider="error",
                error=f"Falha na sintese de audio: {type(exc).__name__}",
            )
        saida["audio_output"] = sintese.model_dump()
        saida["note"] = "; ".join(x for x in (saida.get("note"), f"audio={sintese.provider}") if x)
        return saida

    return comunicacao_com_audio
