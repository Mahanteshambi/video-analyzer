"""Speech-to-text with faster-whisper (runs locally, no API key)."""

from __future__ import annotations

import sys
import wave
from functools import lru_cache
from pathlib import Path

from . import config


# Whisper's stock outputs on music or noise. If a transcript is made only of these,
# there was no real speech (seen on a music-only X video: "Bye.").
HALLUCINATIONS = {
    "bye", "bye bye", "thank you", "thanks", "thank you for watching", "thanks for watching",
    "thank you so much for watching", "please subscribe", "subscribe", "you", "oh", "music",
    "applause", "silence", "so",
}


def _normal(text: str) -> str:
    return "".join(c for c in text.lower() if c.isalnum() or c == " ").strip()


def drop_hallucinations(segments: list[dict]) -> list[dict]:
    if segments and all(_normal(s["text"]) in HALLUCINATIONS for s in segments):
        return []
    return segments


@lru_cache(maxsize=2)
def _model(size: str):
    from faster_whisper import WhisperModel

    print(f"[video-analyzer] loading Whisper model '{size}' (first run downloads it)...", file=sys.stderr)
    return WhisperModel(size, device="cpu", compute_type="int8")


def load_wav(path: Path):
    """Read the 16 kHz mono 16-bit WAV from media.extract_audio as float32 in [-1, 1].

    We decode it ourselves instead of letting faster-whisper do it, because its
    PyAV-based decoder breaks on newer PyAV releases (open() lost metadata_errors).
    """
    import numpy as np

    with wave.open(str(path), "rb") as w:
        if w.getsampwidth() != 2 or w.getnchannels() != 1 or w.getframerate() != 16000:
            raise ValueError(
                f"expected 16 kHz mono 16-bit WAV, got {w.getframerate()} Hz, "
                f"{w.getnchannels()} ch, {8 * w.getsampwidth()}-bit"
            )
        raw = w.readframes(w.getnframes())
    return np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0


def transcribe(audio: Path) -> dict:
    model = _model(config.whisper_model())
    segments, info = model.transcribe(
        load_wav(audio),
        vad_filter=True,          # skips music/silence, which cuts hallucinated "lyrics"
        beam_size=5,
        condition_on_previous_text=False,
    )
    out = []
    for seg in segments:
        text = seg.text.strip()
        if not text or seg.no_speech_prob > 0.6:
            continue
        out.append({"start": round(seg.start, 2), "end": round(seg.end, 2), "text": text})
    out = drop_hallucinations(out)
    return {
        "language": info.language,
        "language_probability": round(info.language_probability, 3),
        "segments": out,
        "text": " ".join(s["text"] for s in out),
    }
