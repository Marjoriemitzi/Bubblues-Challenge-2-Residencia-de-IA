"""Transcrição local de áudio usando Whisper e FFmpeg."""

import os
import shutil
import tempfile
import threading
from functools import lru_cache
from pathlib import Path


_ffmpeg_lock = threading.Lock()
_ffmpeg_dir = None


def _ensure_ffmpeg() -> None:
    """Disponibiliza o FFmpeg no PATH para o Whisper."""
    global _ffmpeg_dir

    if shutil.which("ffmpeg"):
        return

    with _ffmpeg_lock:
        if shutil.which("ffmpeg"):
            return

        if _ffmpeg_dir is None:
            import imageio_ffmpeg  # noqa: PLC0415 (opcional: so sem ffmpeg no PATH)

            ffmpeg_exe = Path(imageio_ffmpeg.get_ffmpeg_exe())
            _ffmpeg_dir = tempfile.mkdtemp(prefix="bubblues-ffmpeg-")

            link = Path(_ffmpeg_dir) / "ffmpeg"
            link.symlink_to(ffmpeg_exe)

        os.environ["PATH"] = (
            _ffmpeg_dir + os.pathsep + os.environ.get("PATH", "")
        )


@lru_cache(maxsize=2)
def _get_model(model_name: str):
    """Carrega e mantém o modelo Whisper em cache."""
    import whisper  # noqa: PLC0415 (pesado: torch; so carrega quando ha audio)

    return whisper.load_model(model_name)


def transcribe_audio(
    audio_path: str | Path,
    language: str = "pt",
) -> str:
    """
    Transcreve um arquivo de áudio e retorna o texto reconhecido.

    O modelo pode ser configurado pela variável WHISPER_MODEL.
    O padrão é 'small'.
    """
    path = Path(audio_path)

    if not path.is_file():
        raise FileNotFoundError(f"Arquivo de áudio não encontrado: {path}")

    _ensure_ffmpeg()

    model_name = os.getenv("WHISPER_MODEL", "small")
    model = _get_model(model_name)

    result = model.transcribe(
        str(path),
        language=language,
        fp16=False,
        temperature=0.0,
        condition_on_previous_text=False,
    )

    return result.get("text", "").strip()
