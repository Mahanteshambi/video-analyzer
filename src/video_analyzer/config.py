"""Settings, all overridable with environment variables."""

from __future__ import annotations

import os
from pathlib import Path


def cache_dir() -> Path:
    default = Path.home() / ".cache" / "video-analyzer"
    path = Path(os.environ.get("VIDEO_ANALYZER_CACHE", default)).expanduser()
    path.mkdir(parents=True, exist_ok=True)
    return path


def whisper_model() -> str:
    # tiny | base | small | medium | large-v3 | large-v3-turbo.
    # large-v3-turbo: on an M-series CPU it was 2x faster than "small" on a 100s Hindi/English
    # Reel and far more accurate (small produced garbled Devanagari). Cost: ~1.6 GB one-time download.
    return os.environ.get("VIDEO_ANALYZER_WHISPER_MODEL", "large-v3-turbo")


def cookies_browser() -> str | None:
    # e.g. "chrome", "safari", "firefox". Lets yt-dlp use your logged-in session for content that needs login.
    return os.environ.get("VIDEO_ANALYZER_COOKIES_BROWSER") or None


def max_duration_seconds() -> int:
    # Guard against someone pasting a 2-hour video into a "short" analyzer.
    return int(os.environ.get("VIDEO_ANALYZER_MAX_DURATION", "900"))


def knowledge_db() -> Path:
    # Learning mode's knowledge map. Not under the cache dir: clearing the cache must not wipe it.
    default = Path.home() / ".local" / "share" / "video-analyzer" / "knowledge.db"
    path = Path(os.environ.get("VIDEO_ANALYZER_KNOWLEDGE", default)).expanduser()
    path.parent.mkdir(parents=True, exist_ok=True)
    return path
