"""MCP server: lets Claude 'watch' a short video from a link.

The server does no AI analysis itself. It hands Claude the transcript, caption,
metadata and keyframe images; Claude does the reasoning and the vision.
"""

from __future__ import annotations

import asyncio
import json

from mcp.server.mcpserver import Image, MCPServer

from . import knowledge
from .fetch import FetchError, list_videos as _list_videos
from .media import MediaError
from .pipeline import analyze, to_markdown

mcp = MCPServer(
    "video-analyzer",
    instructions=(
        "Use analyze_video when the user shares an Instagram Reel, YouTube Short/video, X or TikTok "
        "link (or a local video path) and wants it summarised, analysed, fact-checked or broken down. "
        "Read the transcript AND look at the keyframes: many short videos carry their message in "
        "on-screen text with music only. Use get_transcript when only the words are needed. "
        "For a whole channel (YouTube, TikTok), call list_videos first, then analyse the videos. "
        "In learning mode (/learn-reel), call recall_knowledge before teaching and save_learning after."
    ),
)


def _run(source: str, **kw) -> dict:
    try:
        return analyze(source, **kw)
    except (FetchError, MediaError) as exc:
        raise ValueError(str(exc)) from exc


@mcp.tool(structured_output=False)
async def analyze_video(url: str, max_frames: int | None = None, refresh: bool = False) -> list:
    """Watch a short video: returns metadata, caption, timestamped transcript and keyframe images.

    Args:
        url: Video link (Instagram, YouTube, X, TikTok, ...) or a local file path.
        max_frames: Keyframes to return, 1-20. Leave unset for the default: about one per second
            of video (or one per scene), 8 to 20. The first is the opening hook, the last is the ending.
        refresh: Re-download and re-process even if a cached result exists.
    """
    result = await asyncio.to_thread(_run, url, max_frames=max_frames, refresh=refresh)
    content: list = [to_markdown(result)]
    for frame in result["frames"][:max_frames or None]:
        content.append(f"Keyframe at {frame['time']:.1f}s:")
        content.append(Image(path=frame["path"]))
    return content


@mcp.tool(structured_output=False)
async def get_transcript(url: str) -> str:
    """Only the words: metadata, caption and timestamped transcript as JSON (no images, cheaper).

    Args:
        url: Video link or local file path.
    """
    result = await asyncio.to_thread(_run, url, max_frames=1)
    slim = {k: result.get(k) for k in ("source", "metadata", "duration", "transcript", "notes")}
    return json.dumps(slim, ensure_ascii=False, indent=2)


@mcp.tool(structured_output=False)
async def list_videos(url: str, limit: int = 10, sort: str = "recent") -> str:
    """List a channel's or playlist's videos (links, titles, views) without downloading them.

    Works for YouTube channels (a bare channel link lists its Shorts; add /videos for long
    videos), YouTube playlists and TikTok profiles. Not Instagram or X profiles.

    Args:
        url: Channel, profile or playlist link.
        limit: How many to return, 1-100. Default 10.
        sort: "recent" (newest first) or "popular" (most viewed first).
    """
    try:
        result = await asyncio.to_thread(_list_videos, url, limit=limit, sort=sort)
    except FetchError as exc:
        raise ValueError(str(exc)) from exc
    return json.dumps(result, ensure_ascii=False, indent=2)


@mcp.tool(structured_output=False)
async def recall_knowledge(topics: list[str] | None = None) -> str:
    """Learning mode: what the user already learned from earlier videos (local knowledge map).

    Call before teaching a new video, with its main topics, to link new ideas to old ones and
    reuse existing concept names. With no topics: an overview (all concept names, concepts the
    user got wrong in comprehension checks, recent videos, claims flagged as shaky or hype).

    Args:
        topics: Words or concept names to look up, e.g. ["compound interest", "index funds"].
    """
    result = await asyncio.to_thread(knowledge.recall, topics)
    return json.dumps(result, ensure_ascii=False, indent=2)


@mcp.tool(structured_output=False)
async def save_learning(url: str, title: str = "", author: str = "", gist: str = "",
                        concepts: list[dict] | None = None, claims: list[dict] | None = None,
                        checks: list[dict] | None = None) -> str:
    """Learning mode: save what the user learned from a video to their local knowledge map.

    Reuse concept names that recall_knowledge returned, so videos link up. Saving the same
    url again updates it.

    Args:
        url: The video link.
        title: Video title. author: Creator. gist: One-sentence takeaway.
        concepts: [{"name": "Compound interest", "summary": "one line", "related": ["Inflation"]}]
        claims: [{"text": "...", "time": 12.5, "verdict": "solid|shaky|hype|unverified",
                  "note": "why", "sources": ["https://..."]}]
        checks: Comprehension-check results: [{"concept": "Compound interest",
                  "question": "...", "correct": true}]
    """
    result = await asyncio.to_thread(knowledge.save_lesson, url, title, author, gist,
                                     concepts, claims, checks)
    return json.dumps(result)


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
