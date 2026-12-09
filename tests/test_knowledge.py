from video_analyzer import knowledge


def test_save_and_recall_links_videos(tmp_path):
    db = tmp_path / "k.db"
    knowledge.save_lesson(
        "u1", title="Why index funds win", gist="Low fees compound",
        concepts=[{"name": "Index funds", "summary": "Buy the whole market", "related": ["Expense ratio"]},
                  {"name": "Expense ratio", "summary": "Yearly fee"}],
        claims=[{"text": "Beat 90% of pros", "time": 4.0, "verdict": "shaky"},
                {"text": "x", "verdict": "nonsense"}],
        checks=[{"concept": "Expense ratio", "question": "Why does 1% matter?", "correct": False}],
        path=db)
    knowledge.save_lesson("u2", title="Compounding", concepts=[{"name": "index funds", "summary": ""}],
                          checks=[{"concept": "Index funds", "question": "q", "correct": True}], path=db)

    r = knowledge.recall(["index"], path=db)
    idx = next(m for m in r["matches"] if m["name"] == "Index funds")
    assert [v["url"] for v in idx["videos"]] == ["u1", "u2"]  # same concept, two videos
    assert idx["summary"] == "Buy the whole market"  # empty summary doesn't overwrite
    assert idx["related"] == ["Expense ratio"]
    assert idx["mastery"] == {"checked": 1, "correct": 1}

    o = knowledge.recall(path=db)
    assert o["stats"] == {"videos": 2, "concepts": 2, "claims": 2}
    assert o["to_review"][0]["name"] == "Expense ratio"
    assert {c["verdict"] for c in o["flagged_claims"]} == {"shaky"}


def test_resave_updates(tmp_path):
    db = tmp_path / "k.db"
    knowledge.save_lesson("u1", title="old", path=db)
    knowledge.save_lesson("u1", title="new", path=db)
    assert knowledge.recall(path=db)["recent_videos"] == [{"url": "u1", "title": "new", "gist": ""}]


def test_review_clears_when_latest_check_right(tmp_path):
    db = tmp_path / "k.db"
    c = [{"name": "Moat"}]
    knowledge.save_lesson("u1", concepts=c, checks=[{"concept": "Moat", "correct": False}], path=db)
    assert [w["name"] for w in knowledge.recall(path=db)["to_review"]] == ["Moat"]
    knowledge.save_lesson("u2", concepts=c, checks=[{"concept": "Moat", "correct": True}], path=db)
    assert knowledge.recall(path=db)["to_review"] == []
