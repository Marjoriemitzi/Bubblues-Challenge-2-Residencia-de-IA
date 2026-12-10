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
import time
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict

# Vocabulário do domínio para orientar o reconhecimento (ex.: "Asa Sul" em vez de "Esosu").
# Só termos genéricos: não é um texto esperado, apenas contexto.
DOMAIN_PROMPT = (
    "Pedido de encontro em grupo em Brasília, no Distrito Federal. Regiões: Asa Sul, Asa Norte, "
    "Plano Piloto, Sudoeste, Noroeste, Octogonal, Cruzeiro, Lago Sul, Lago Norte, Águas Claras, "
    "Taguatinga, Guará. Lugares: café, cafeteria, padaria, parque, biblioteca, museu, teatro, "
    "cinema, restaurante, centro cultural."
)

_transcribe_lock = threading.Lock()


def _observabilidade():
    """Import tardio: o modulo funciona isolado (sem o pacote de observabilidade carregado)."""
    from . import observabilidade  # noqa: PLC0415

    return observabilidade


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


def _segmentos(result: Any) -> tuple[list, Any]:
    """Normaliza o retorno: faster-whisper devolve `(gerador_de_segmentos, info)`; aceita dict `{"text": ...}`."""
    if isinstance(result, dict):
        return [_Seg(str(result.get("text", "")))], None
    if isinstance(result, tuple):
        return list(result[0]), result[1] if len(result) > 1 else None
    return list(result), None


class _Seg:
    def __init__(self, text: str):
        self.text = text


def _diagnostico(segs: list, info: Any, incluir_texto: bool) -> Dict[str, Any]:
    """O que foi captado: duracao, idioma, fala detectada e confianca por segmento (texto so se permitido)."""
    dados: Dict[str, Any] = {"n_segmentos": len(segs)}
    if info is not None:
        for campo in ("duration", "duration_after_vad", "language", "language_probability"):
            valor = getattr(info, campo, None)
            if valor is not None:
                dados[campo] = round(valor, 3) if isinstance(valor, float) else valor
    detalhes = []
    for seg in segs[:30]:
        item: Dict[str, Any] = {}
        for campo in ("start", "end", "avg_logprob", "no_speech_prob", "compression_ratio"):
            valor = getattr(seg, campo, None)
            if valor is not None:
                item[campo] = round(float(valor), 3)
        if incluir_texto:
            item["text"] = getattr(seg, "text", "").strip()
        if item:
            detalhes.append(item)
    if detalhes:
        dados["segmentos"] = detalhes
    return dados


def transcribe_audio(
    audio_path: str | Path,
    language: str = "pt",
) -> str:
    """
    Transcreve um arquivo de áudio e retorna o texto reconhecido.

    O modelo pode ser configurado pela variável WHISPER_MODEL. O padrão é 'small'.
    Transcrições são serializadas: em 2 vCPU, rodar duas ao mesmo tempo só deixaria ambas lentas.
    Cada chamada vira uma observação "whisper.transcrever" no Langfuse (quando habilitado), com
    duração do áudio, idioma, confiança por segmento e, se LANGFUSE_LOG_TRANSCRIPTS=1, o texto.
    """
    path = Path(audio_path)

    if not path.is_file():
        raise FileNotFoundError(f"Arquivo de áudio não encontrado: {path}")

    _ensure_ffmpeg()

    obs_mod = _observabilidade()
    incluir_texto = obs_mod.logar_transcricoes()
    nome_modelo = model_name()
    beam = int(os.getenv("WHISPER_BEAM_SIZE", "1"))
    meta = {"formato": path.suffix.lower(), "bytes": path.stat().st_size, "language": language,
            "beam_size": beam, "compute_type": os.getenv("WHISPER_COMPUTE_TYPE", "int8")}

    with obs_mod.observar("whisper.transcrever", "generation", model=f"faster-whisper-{nome_modelo}",
                          metadata=meta) as obs:
        t0 = time.perf_counter()
        model = _get_model(nome_modelo)
        carga_ms = int((time.perf_counter() - t0) * 1000)

        with _transcribe_lock:
            t1 = time.perf_counter()
            result = model.transcribe(
                str(path),
                language=language,
                beam_size=beam,
                temperature=0.0,
                condition_on_previous_text=False,
                vad_filter=True,
                initial_prompt=DOMAIN_PROMPT,
            )
            segs, info = _segmentos(result)  # consome o gerador: a transcricao acontece aqui
            transcricao_ms = int((time.perf_counter() - t1) * 1000)

        text = " ".join(" ".join(getattr(seg, "text", "").strip() for seg in segs).split()).strip()
        diag = _diagnostico(segs, info, incluir_texto)
        diag.update({"carga_modelo_ms": carga_ms, "transcricao_ms": transcricao_ms, "caracteres": len(text)})
        aviso = {} if text else {"level": "WARNING", "status_message": "nenhuma fala reconhecida"}
        obs.update(output=text if incluir_texto else {"caracteres": len(text)}, metadata={**meta, **diag}, **aviso)

    return text
