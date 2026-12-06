"""ffmpeg helpers: probe, audio extraction, scene-aware keyframes."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path


class MediaError(RuntimeError):
    pass


# Apps launched from the macOS Dock (e.g. Claude Desktop) often don't have Homebrew on PATH.
_FALLBACK_DIRS = ["/opt/homebrew/bin", "/usr/local/bin", "/usr/bin"]


def _require(tool: str) -> str:
    path = shutil.which(tool) or next(
        (str(Path(d) / tool) for d in _FALLBACK_DIRS if (Path(d) / tool).exists()), None)
    if not path:
        raise MediaError(f"{tool} not found. Install it (macOS: `brew install ffmpeg`).")
    return path


def _run(args: list[str]) -> subprocess.CompletedProcess:
    proc = subprocess.run(args, capture_output=True, text=True)
    if proc.returncode != 0:
        raise MediaError(f"{Path(args[0]).name} failed: {proc.stderr.strip()[-500:]}")
    return proc


def probe(video: Path) -> dict:
    proc = _run([_require("ffprobe"), "-v", "error", "-print_format", "json",
                 "-show_format", "-show_streams", str(video)])
    data = json.loads(proc.stdout)
    streams = data.get("streams", [])
    vstream = next((s for s in streams if s.get("codec_type") == "video"), {})
    return {
        "duration": float(data.get("format", {}).get("duration") or 0),
        "has_audio": any(s.get("codec_type") == "audio" for s in streams),
        "width": vstream.get("width"),
        "height": vstream.get("height"),
    }


SETTLE = 0.8  # seconds after a cut before grabbing the frame (typewriter titles need ~0.6s)
SCENE_THRESHOLD = 0.15  # 0.3 missed most text overlays appearing over a talking head


def extract_audio(video: Path, out: Path) -> Path:
    """16 kHz mono WAV, which is what Whisper wants."""
    _run([_require("ffmpeg"), "-y", "-v", "error", "-i", str(video),
          "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(out)])
    return out


def scene_changes(video: Path, threshold: float = SCENE_THRESHOLD) -> list[float]:
    """Timestamps (s) where the picture changes a lot: cuts, new slides, new overlays."""
    proc = subprocess.run(
        [_require("ffmpeg"), "-v", "info", "-i", str(video), "-an",
         "-vf", f"select='gt(scene,{threshold})',showinfo", "-f", "null", "-"],
        capture_output=True, text=True,
    )
    return [float(m) for m in re.findall(r"pts_time:([0-9.]+)", proc.stderr)]


def auto_frames(duration: float, scenes: list[float] | None = None) -> int:
    """Default keyframe count: about one per second (or one per scene if more), 8 to 20.

    Short videos change their on-screen text every 1-2s (text cards, scrolling screen
    recordings that scene detection can't see). Fewer frames missed most of it in
    testing; 20 frames at 512px cost roughly 9k tokens.
    """
    per_scene = len([t for t in (scenes or []) if 0.5 < t < duration]) + 1
    return max(8, min(20, max(round(duration), per_scene)))


def _settled(cut: float, next_cut: float) -> float:
    """A moment just after a cut, once an overlay has animated in, but still in that scene."""
    return min(cut + SETTLE, next_cut - 0.1)


def _dedupe(times: list[float]) -> list[float]:
    picked: list[float] = []
    for t in sorted(times):
        if not picked or t - picked[-1] >= 0.5:
            picked.append(round(t, 2))
    return picked


def pick_times(duration: float, scenes: list[float], max_frames: int) -> list[float]:
    """Choose keyframe times. The first is always the hook (0.5s).

    If every scene fits in the budget, take one frame per scene (so no text card is
    missed), then spend any leftover frames on the longest stretches, ending included.
    Otherwise split the video into equal time slots and take one frame per slot,
    snapped to just after the slot's first cut, plus the ending. That spreads frames
    over the whole video instead of bunching them where cuts are dense.
    """
    if duration <= 0 or max_frames <= 0:
        return []
    end = max(duration - 0.1, 0.0)
    hook = min(0.5, end)
    cuts: list[float] = []
    for t in sorted(scenes):
        if hook + 0.5 < t < end - 0.3 and (not cuts or t - cuts[-1] >= 0.5):
            cuts.append(t)

    if len(cuts) + 1 <= max_frames:
        bounds = cuts + [duration]
        times = [hook] + [_settled(c, bounds[i + 1]) for i, c in enumerate(cuts)]
        while len(times) < max_frames:
            edges = sorted(times) + [duration]
            gap, i = max((edges[i + 1] - edges[i], i) for i in range(len(edges) - 1))
            if gap < 1.0:
                break
            last = i == len(edges) - 2
            # the last stretch gets its ending frame; others get their midpoint
            times.append(duration - 1.0 if last else edges[i] + gap / 2)
        return _dedupe(times)

    times = [hook]
    tail = duration - 1.0 if duration >= 4 and max_frames >= 2 else None
    slots = max_frames - 1 - (1 if tail is not None else 0)
    hi = tail if tail is not None else end
    if slots > 0 and hi > hook:
        width = (hi - hook) / slots
        for i in range(slots):
            a, b = hook + i * width, hook + (i + 1) * width
            in_slot = [t for t in cuts if a <= t < b]
            if in_slot:
                nxt = next((t for t in cuts if t > in_slot[0]), b + SETTLE)
                times.append(_settled(in_slot[0], nxt))
            else:
                times.append((a + b) / 2)
    if tail is not None:
        times.append(tail)
    return _dedupe(times)


def extract_frames(video: Path, times: list[float], outdir: Path, width: int = 512) -> list[dict]:
    outdir.mkdir(parents=True, exist_ok=True)
    frames = []
    for i, t in enumerate(times):
        out = outdir / f"frame_{i:02d}_{t:07.2f}s.jpg"
        _run([_require("ffmpeg"), "-y", "-v", "error", "-ss", f"{t}", "-i", str(video),
              "-frames:v", "1", "-vf", f"scale={width}:-2", "-q:v", "4", str(out)])
        if out.exists():
            frames.append({"time": t, "path": str(out)})
    return frames
