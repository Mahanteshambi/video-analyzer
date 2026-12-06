from video_analyzer import media


def test_probe(video_with_audio, video_no_audio):
    info = media.probe(video_with_audio)
    assert 5.5 < info["duration"] < 6.5
    assert info["has_audio"] and (info["width"], info["height"]) == (360, 640)
    assert media.probe(video_no_audio)["has_audio"] is False


def test_scene_changes_find_both_cuts(video_with_audio):
    cuts = media.scene_changes(video_with_audio)
    assert any(1.8 < t < 2.2 for t in cuts) and any(3.8 < t < 4.2 for t in cuts)


def test_pick_times_hook_first_ending_last_and_capped():
    times = media.pick_times(30.0, [2.0, 2.3, 5.0, 9.0, 12.0, 20.0, 25.0], max_frames=4)
    assert times[0] == 0.5 and times[-1] == 29.0 and len(times) == 4 and times == sorted(times)
    assert 2.0 < times[1] < 5.0  # just after the first cut, before the next real one


def test_pick_times_spreads_over_time_not_bunched_at_dense_cuts():
    dense = [1.0 + 0.6 * i for i in range(15)]  # 15 cuts packed into the first 10s
    times = media.pick_times(60.0, dense, max_frames=6)
    assert len(times) == 6 and sum(t > 15 for t in times) >= 3


def test_pick_times_one_frame_per_scene_when_they_fit():
    # a 19s music Short with 9 text cards: every card must get a frame
    cuts = [1.5, 3.2, 5.1, 7.0, 8.1, 9.5, 11.9, 16.2]
    times = media.pick_times(19.2, cuts, max_frames=9)
    bounds = [0.0] + cuts + [19.2]
    for a, b in zip(bounds, bounds[1:]):
        assert any(a <= t < b for t in times), (a, b, times)


def test_pick_times_tops_up_when_few_cuts():
    times = media.pick_times(60.0, [], max_frames=6)
    assert len(times) == 6 and times[0] == 0.5 and times[-1] == 59.0


def test_pick_times_edge_cases():
    assert media.pick_times(0, [1.0], 5) == []
    assert media.pick_times(10.0, [], 0) == []
    assert media.pick_times(10.0, [], 1) == [0.5]
    assert len(media.pick_times(1.0, [], 8)) >= 1


def test_auto_frames_scales_with_length():
    assert media.auto_frames(5) == 8 and media.auto_frames(15) == 15 and media.auto_frames(300) == 20
    assert media.auto_frames(6, [1.0, 2.0, 3.0, 4.0, 4.6, 5.0, 5.5, 5.8, 5.9]) == 10  # one per scene


def test_extract_frames(video_with_audio, tmp_path):
    frames = media.extract_frames(video_with_audio, [0.5, 2.5, 4.5], tmp_path)
    assert len(frames) == 3
    assert all(f["path"].endswith(".jpg") for f in frames)


def test_extract_audio_loads_for_whisper(video_with_audio, tmp_path):
    from video_analyzer.transcribe import load_wav

    wav = media.extract_audio(video_with_audio, tmp_path / "a.wav")
    samples = load_wav(wav)
    assert samples.dtype.name == "float32"
    assert 5.5 * 16000 < len(samples) < 6.5 * 16000
    assert float(abs(samples).max()) <= 1.0


def test_music_only_hallucinations_dropped():
    from video_analyzer.transcribe import drop_hallucinations

    assert drop_hallucinations([{"text": "Bye."}]) == []
    assert drop_hallucinations([{"text": "Thanks for watching!"}, {"text": "you"}]) == []
    real = [{"text": "Bye."}, {"text": "See you in the next video, where we cook dal."}]
    assert drop_hallucinations(real) == real
