import subprocess
from pathlib import Path

import pytest


def _make_video(path: Path, audio: bool) -> Path:
    """6s vertical clip: black -> white -> navy (two hard cuts), optional tone."""
    colors = ["black", "white", "navy"]
    args = ["ffmpeg", "-y", "-v", "error"]
    for c in colors:
        args += ["-f", "lavfi", "-i", f"color=c={c}:s=360x640:d=2:r=25"]
    filt = "".join(f"[{i}:v]" for i in range(3)) + "concat=n=3:v=1:a=0[v]"
    if audio:
        args += ["-f", "lavfi", "-i", "sine=frequency=440:duration=6"]
    args += ["-filter_complex", filt, "-map", "[v]"]
    if audio:
        args += ["-map", "3:a", "-c:a", "aac", "-shortest"]
    args += ["-c:v", "libx264", "-pix_fmt", "yuv420p", str(path)]
    subprocess.run(args, check=True)
    return path


@pytest.fixture(scope="session")
def video_with_audio(tmp_path_factory):
    return _make_video(tmp_path_factory.mktemp("v") / "with_audio.mp4", audio=True)


@pytest.fixture(scope="session")
def video_no_audio(tmp_path_factory):
    return _make_video(tmp_path_factory.mktemp("v") / "no_audio.mp4", audio=False)


@pytest.fixture(autouse=True)
def isolated_cache(tmp_path, monkeypatch):
    monkeypatch.setenv("VIDEO_ANALYZER_CACHE", str(tmp_path / "cache"))
