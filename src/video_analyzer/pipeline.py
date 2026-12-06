"""URL -> {metadata, transcript, keyframes}. Results are cached per source."""

from __future__ import annotations

import hashlib
import json
import shutil
import sys
import time
from pathlib import Path

from . import config, media
from .fetch import fetch

RESULT_FILE = "result.json"


def _workdir(source: str) -> Path:
    key = hashlib.sha1(source.strip().encode()).hexdigest()[:16]
    return config.cache_dir() / key


def analyze(source: str, max_frames: int | None = None, transcript: bool = True,
            refresh: bool = False, keep_media: bool = False) -> dict:
    """max_frames=None picks a count from the video's length (media.auto_frames)."""
    if max_frames is not None:
        max_frames = max(0, min(int(max_frames), 20))
    work = _workdir(source)
    result_path = work / RESULT_FILE

    if result_path.exists() and not refresh:
        cached = json.loads(result_path.read_text())
        wanted = max_frames if max_frames is not None else media.auto_frames(cached.get("duration") or 0, cached.get("scene_cuts", []))
        enough_frames = len(cached.get("frames", [])) >= wanted or cached.get("frames_exhausted")
        has_transcript = cached.get("transcript") is not None or not cached.get("has_audio", True)
        if enough_frames and (has_transcript or not transcript):
            cached["cached"] = True
            return cached

    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)
    t0 = time.time()

    video, metadata = fetch(source, work)
    info = media.probe(video)

    scenes = media.scene_changes(video)
    if max_frames is None:
        max_frames = media.auto_frames(info["duration"], scenes)
    times = media.pick_times(info["duration"], scenes, max_frames)
    frames = media.extract_frames(video, times, work / "frames")

    result: dict = {
        "source": source,
        "metadata": metadata,
        "duration": round(info["duration"], 2),
        "resolution": f'{info["width"]}x{info["height"]}' if info["width"] else None,
        "has_audio": info["has_audio"],
        "frames": frames,
        "frames_exhausted": len(frames) < max_frames,
        "scene_cuts": [round(t, 2) for t in scenes],
        "transcript": None,
        "notes": [],
    }

    if transcript and info["has_audio"]:
        audio = media.extract_audio(video, work / "audio.wav")
        try:
            from .transcribe import transcribe as run_whisper
            result["transcript"] = run_whisper(audio)
            if not result["transcript"]["segments"]:
                result["notes"].append("No speech detected (likely music-only). Rely on keyframes and caption.")
        except Exception as exc:  # transcription failing shouldn't lose the frames
            print(f"[video-analyzer] transcription failed: {exc}", file=sys.stderr)
            result["notes"].append(f"Transcription failed: {exc}")
        finally:
            audio.unlink(missing_ok=True)
    elif not info["has_audio"]:
        result["notes"].append("Video has no audio track.")

    if not keep_media:
        video.unlink(missing_ok=True)

    result["processing_seconds"] = round(time.time() - t0, 1)
    result["cached"] = False
    result_path.write_text(json.dumps(result, indent=2, ensure_ascii=False))
    return result


def to_markdown(result: dict) -> str:
    md = result.get("metadata", {})
    lines = [f"# {md.get('title') or 'Video'}", ""]
    facts = {
        "Platform": md.get("extractor_key"), "Creator": md.get("uploader") or md.get("channel"),
        "Uploaded": md.get("upload_date"), "Duration": f"{result.get('duration')}s",
        "Views": md.get("view_count"), "Likes": md.get("like_count"),
        "Comments": md.get("comment_count"), "URL": md.get("webpage_url") or result.get("source"),
    }
    lines += [f"- **{k}:** {v}" for k, v in facts.items() if v not in (None, "", "Nones")]
    if md.get("description"):
        lines += ["", "## Caption", md["description"].strip()]
    tr = result.get("transcript")
    lines += ["", "## Transcript"]
    if tr and tr.get("segments"):
        lines.append(f"_Language: {tr['language']} ({tr['language_probability']:.0%})_")
        lines += [f"- [{s['start']:.1f}s] {s['text']}" for s in tr["segments"]]
    else:
        lines.append("_No speech transcript._")
    lines += ["", "## Keyframes"]
    lines += [f"- {f['time']:.1f}s → {f['path']}" for f in result.get("frames", [])]
    for note in result.get("notes", []):
        lines += ["", f"> {note}"]
    return "\n".join(lines)
