"""Learning mode: a local knowledge map of what the user learned from videos.

Plain SQLite, no LLM calls. Claude extracts concepts, rates claims and grades the
comprehension check; this module only stores them and answers "what do I already know
about X?" so later videos can build on earlier ones.
"""

from __future__ import annotations

import re
import sqlite3
import time
from contextlib import closing
from pathlib import Path

from . import config

VERDICTS = ("solid", "shaky", "hype", "unverified")

SCHEMA = """
CREATE TABLE IF NOT EXISTS videos (
    url TEXT PRIMARY KEY, title TEXT, author TEXT, gist TEXT, watched_at REAL);
CREATE TABLE IF NOT EXISTS concepts (
    slug TEXT PRIMARY KEY, name TEXT NOT NULL, summary TEXT, first_seen REAL);
CREATE TABLE IF NOT EXISTS video_concepts (
    url TEXT, slug TEXT, PRIMARY KEY (url, slug));
CREATE TABLE IF NOT EXISTS concept_links (
    a TEXT, b TEXT, PRIMARY KEY (a, b));
CREATE TABLE IF NOT EXISTS claims (
    url TEXT, text TEXT, time REAL, verdict TEXT, note TEXT, sources TEXT,
    PRIMARY KEY (url, text));
CREATE TABLE IF NOT EXISTS checks (
    url TEXT, slug TEXT, question TEXT, correct INTEGER, at REAL);
"""


def slugify(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


STOPWORDS = {"the", "and", "for", "with", "from", "that", "this", "how", "what", "why", "into", "your"}


def _stems(text: str) -> set[str]:
    """Crude word stems (first 4 letters) so 'filtering' meets 'filtration', 'chains' meets 'chain'."""
    words = re.findall(r"[a-z0-9]+", text.lower())
    return {w[:4] for w in words if len(w) >= 3 and w not in STOPWORDS}


def _connect(path: Path | None = None) -> sqlite3.Connection:
    conn = sqlite3.connect(path or config.knowledge_db())
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn


def save_lesson(url: str, title: str = "", author: str = "", gist: str = "",
                concepts: list[dict] | None = None, claims: list[dict] | None = None,
                checks: list[dict] | None = None, path: Path | None = None) -> dict:
    """Store one watched video. Saving the same url again updates it (re-watch)."""
    now = time.time()
    concepts, claims, checks = concepts or [], claims or [], checks or []
    with closing(_connect(path)) as conn, conn:
        conn.execute(
            "INSERT INTO videos VALUES (?,?,?,?,?) ON CONFLICT(url) DO UPDATE SET "
            "title=excluded.title, author=excluded.author, gist=excluded.gist, watched_at=excluded.watched_at",
            (url, title, author, gist, now))
        saved = []
        for c in concepts:
            name = (c.get("name") or "").strip()
            slug = slugify(name)
            if not slug:
                continue
            conn.execute(
                "INSERT INTO concepts VALUES (?,?,?,?) ON CONFLICT(slug) DO UPDATE SET "
                "summary=COALESCE(NULLIF(excluded.summary,''), concepts.summary)",
                (slug, name, c.get("summary", ""), now))
            conn.execute("INSERT OR IGNORE INTO video_concepts VALUES (?,?)", (url, slug))
            for other in c.get("related", []) or []:
                o = slugify(other)
                if o and o != slug:
                    a, b = sorted((slug, o))
                    conn.execute("INSERT OR IGNORE INTO concept_links VALUES (?,?)", (a, b))
            saved.append(slug)
        for cl in claims:
            verdict = cl.get("verdict", "unverified")
            if verdict not in VERDICTS:
                verdict = "unverified"
            conn.execute("INSERT OR REPLACE INTO claims VALUES (?,?,?,?,?,?)",
                         (url, cl.get("text", ""), cl.get("time"), verdict, cl.get("note", ""),
                          "\n".join(cl.get("sources", []) or [])))
        for ch in checks:
            conn.execute("INSERT INTO checks VALUES (?,?,?,?,?)",
                         (url, slugify(ch.get("concept", "")), ch.get("question", ""),
                          1 if ch.get("correct") else 0, now))
    return {"saved_concepts": saved, "claims": len(claims), "checks": len(checks)}


def _mastery(conn: sqlite3.Connection, slug: str) -> dict:
    row = conn.execute("SELECT COUNT(*) n, COALESCE(SUM(correct),0) ok FROM checks WHERE slug=?",
                       (slug,)).fetchone()
    return {"checked": row["n"], "correct": row["ok"]}


def _concept(conn: sqlite3.Connection, row: sqlite3.Row) -> dict:
    slug = row["slug"]
    videos = conn.execute(
        "SELECT v.url, v.title, v.watched_at FROM video_concepts vc JOIN videos v ON v.url=vc.url "
        "WHERE vc.slug=? ORDER BY v.watched_at", (slug,)).fetchall()
    links = conn.execute(
        "SELECT COALESCE(c.name, o.other) name FROM "
        "(SELECT CASE WHEN a=? THEN b ELSE a END other FROM concept_links WHERE a=? OR b=?) o "
        "LEFT JOIN concepts c ON c.slug=o.other", (slug, slug, slug)).fetchall()
    return {"name": row["name"], "summary": row["summary"],
            "videos": [{"url": v["url"], "title": v["title"]} for v in videos],
            "related": sorted(r["name"] for r in links),
            "mastery": _mastery(conn, slug)}


def recall(topics: list[str] | None = None, path: Path | None = None, limit: int = 30) -> dict:
    """What the user already learned. With topics: matching concepts (name or summary),
    their videos, related concepts and quiz record. Without: an overview."""
    with closing(_connect(path)) as conn:
        stats = {t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
                 for t in ("videos", "concepts", "claims")}
        all_names = [r["name"] for r in conn.execute("SELECT name FROM concepts ORDER BY name")]
        if topics:
            stems = _stems(" ".join(topics))
            scored = []
            for row in conn.execute("SELECT * FROM concepts"):
                hay = _stems(f"{row['name']} {row['summary'] or ''}")
                hits = len(stems & hay)
                if hits:
                    scored.append((hits, row))
            scored.sort(key=lambda x: -x[0])
            # known_concepts lets Claude spot a match that shares no words ("moat" vs "barriers to entry").
            return {"stats": stats, "matches": [_concept(conn, r) for _, r in scored[:limit]],
                    "known_concepts": all_names[:200]}
        # To review: concepts whose latest check was wrong (getting it right later clears it).
        weak = conn.execute(
            "SELECT c.name, COUNT(*) n, SUM(k.correct) ok, "
            "(SELECT correct FROM checks WHERE slug=k.slug ORDER BY at DESC, rowid DESC LIMIT 1) last "
            "FROM checks k JOIN concepts c ON c.slug=k.slug GROUP BY k.slug "
            "HAVING last = 0 ORDER BY MAX(k.at) LIMIT 10").fetchall()
        recent = conn.execute("SELECT url, title, gist FROM videos ORDER BY watched_at DESC LIMIT 5").fetchall()
        shaky = conn.execute(
            "SELECT url, text, verdict FROM claims WHERE verdict IN ('shaky','hype') LIMIT 10").fetchall()
        return {"stats": stats,
                "concepts": all_names[:200],
                "to_review": [{"name": w["name"], "correct": w["ok"], "checked": w["n"]} for w in weak],
                "recent_videos": [dict(r) for r in recent],
                "flagged_claims": [dict(r) for r in shaky]}
