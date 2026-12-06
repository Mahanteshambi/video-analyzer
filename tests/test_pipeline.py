import json
import sys
import types

import pytest

from video_analyzer import pipeline
from video_analyzer.fetch import FetchError


@pytest.fixture
def fake_whisper(monkeypatch):
    calls = []
    mod = types.ModuleType("video_analyzer.transcribe")

    def transcribe(audio):
        calls.append(audio)
        return {"language": "en", "language_probability": 0.99,
                "segments": [{"start": 0.0, "end": 1.5, "text": "Stop scrolling."}],
                "text": "Stop scrolling."}

    mod.transcribe = transcribe
    monkeypatch.setitem(sys.modules, "video_analyzer.transcribe", mod)
    return calls


def test_local_file_end_to_end(video_with_audio, fake_whisper):
    r = pipeline.analyze(str(video_with_audio), max_frames=5)
    assert r["has_audio"] and r["transcript"]["text"] == "Stop scrolling."
    assert r["frames"][0]["time"] == 0.5
    times = [f["time"] for f in r["frames"]]
    assert any(2.0 < t < 4.0 for t in times) and any(t > 4.0 for t in times)  # every scene seen
    assert r["cached"] is False and len(fake_whisper) == 1

    again = pipeline.analyze(str(video_with_audio), max_frames=5)
    assert again["cached"] is True and len(fake_whisper) == 1

    md = pipeline.to_markdown(r)
    assert "[0.0s] Stop scrolling." in md and "Keyframes" in md


def test_no_audio_track(video_no_audio, fake_whisper):
    r = pipeline.analyze(str(video_no_audio), max_frames=3)
    assert r["transcript"] is None and not fake_whisper
    assert "no audio track" in r["notes"][0]
    json.dumps(r)  # serialisable


def test_transcription_failure_keeps_frames(video_with_audio, monkeypatch):
    mod = types.ModuleType("video_analyzer.transcribe")
    def boom(audio): raise RuntimeError("model download blocked")
    mod.transcribe = boom
    monkeypatch.setitem(sys.modules, "video_analyzer.transcribe", mod)
    r = pipeline.analyze(str(video_with_audio), max_frames=3, refresh=True)
    assert r["frames"] and "Transcription failed" in r["notes"][0]


def test_bad_source():
    with pytest.raises(FetchError):
        pipeline.analyze("/nope/missing.mp4")


def test_list_videos_rejects_unlistable_profiles_with_a_clear_message():
    from video_analyzer.fetch import _channel_tab, list_videos

    for url in ("https://www.instagram.com/someone/", "https://x.com/someone"):
        with pytest.raises(FetchError, match="Paste"):
            list_videos(url)
    assert _channel_tab("https://www.youtube.com/@creator") == "https://www.youtube.com/@creator/shorts"
    assert _channel_tab("https://www.youtube.com/@creator/videos") == "https://www.youtube.com/@creator/videos"
