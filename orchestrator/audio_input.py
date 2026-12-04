"""Transcrição local de áudio (Speech-to-Text) com Whisper.

O áudio do Membro é usado APENAS para interpretar o pedido: vira texto, que segue para o NLU
(/api/intent). Nada é enviado a terceiros e o arquivo é apagado pelo chamador logo após a
transcrição (RNF02 - LGPD).

Motor: faster-whisper (CTranslate2, int8 em CPU), o mesmo modelo Whisper com ~3x menos latência
e ~metade da memória do pacote `openai-whisper` (medido em 2 vCPU: `small` transcreve 10 s de fala
em ~4,5 s usando ~0,8 GB). A decodificação usa PyAV (embutido), então aceita WAV, M4A/AAC
(gravação do app) e WebM/Opus (navegador) sem FFmpeg instalado.

Variáveis de ambiente:
  WHISPER_MODEL         tiny | base | small (padrão) | medium
  WHISPER_COMPUTE_TYPE  int8 (padrão) | int8_float32 | float32
  WHISPER_CPU_THREADS   threads de CPU (padrão: 2, igual à VM B2as_v2)
  WHISPER_BEAM_SIZE     1 (padrão, mais rápido) a 5 (um pouco mais preciso)
"""

from __future__ import annotations

import os
import threading
from functools import lru_cache
from pathlib import Path
from typing import Any

# Vocabulário do domínio para orientar o reconhecimento (ex.: "Asa Sul" em vez de "Esosu").
# Só termos genéricos: não é um texto esperado, apenas contexto.
DOMAIN_PROMPT = (
    "Pedido de encontro em grupo em Brasília, no Distrito Federal. Regiões: Asa Sul, Asa Norte, "
    "Plano Piloto, Sudoeste, Noroeste, Octogonal, Cruzeiro, Lago Sul, Lago Norte, Águas Claras, "
    "Taguatinga, Guará. Lugares: café, cafeteria, padaria, parque, biblioteca, museu, teatro, "
    "cinema, restaurante, centro cultural."
)

_transcribe_lock = threading.Lock()


def _ensure_ffmpeg() -> None:
    """Mantido por compatibilidade: o faster-whisper decodifica com PyAV e dispensa FFmpeg."""
    return None


@lru_cache(maxsize=2)
def _get_model(model_name: str) -> Any:
    """Carrega e mantém o modelo Whisper em cache (download único para HF_HOME)."""
    from faster_whisper import WhisperModel  # noqa: PLC0415 (import pesado e opcional)

    return WhisperModel(
        model_name,
        device="cpu",
        compute_type=os.getenv("WHISPER_COMPUTE_TYPE", "int8"),
        cpu_threads=int(os.getenv("WHISPER_CPU_THREADS", "2")),
    )


def model_name() -> str:
    return os.getenv("WHISPER_MODEL", "small")


def preload_model() -> None:
    """Carrega o modelo antecipadamente (evita ~10 s de espera na primeira transcrição)."""
    _get_model(model_name())


def _segments_text(result: Any) -> str:
    """Aceita o retorno do faster-whisper `(segmentos, info)` ou um dict `{"text": ...}`."""
    if isinstance(result, dict):
        return str(result.get("text", ""))
    segments = result[0] if isinstance(result, tuple) else result
    return " ".join(getattr(seg, "text", "").strip() for seg in segments)


def transcribe_audio(
    audio_path: str | Path,
    language: str = "pt",
) -> str:
    """
    Transcreve um arquivo de áudio e retorna o texto reconhecido.

    O modelo pode ser configurado pela variável WHISPER_MODEL. O padrão é 'small'.
    Transcrições são serializadas: em 2 vCPU, rodar duas ao mesmo tempo só deixaria ambas lentas.
    """
    path = Path(audio_path)

    if not path.is_file():
        raise FileNotFoundError(f"Arquivo de áudio não encontrado: {path}")

    _ensure_ffmpeg()

    model = _get_model(model_name())

    with _transcribe_lock:
        result = model.transcribe(
            str(path),
            language=language,
            beam_size=int(os.getenv("WHISPER_BEAM_SIZE", "1")),
            temperature=0.0,
            condition_on_previous_text=False,
            vad_filter=True,
            initial_prompt=DOMAIN_PROMPT,
        )
        text = _segments_text(result)

    return " ".join(text.split()).strip()
