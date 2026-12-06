"""Download a video (or accept a local file) and collect its public metadata."""

from __future__ import annotations

import re
import shutil
from pathlib import Path

from . import config

METADATA_KEYS = [
    "title", "description", "uploader", "uploader_id", "channel", "upload_date",
    "duration", "view_count", "like_count", "comment_count", "repost_count",
    "tags", "webpage_url", "extractor_key",
]


class FetchError(RuntimeError):
    pass


def is_url(source: str) -> bool:
    return source.startswith(("http://", "https://"))


def fetch(source: str, workdir: Path) -> tuple[Path, dict]:
    """Return (video_path, metadata). `source` is a URL or a local file path."""
    workdir.mkdir(parents=True, exist_ok=True)
    if not is_url(source):
        path = Path(source).expanduser()
        if not path.is_file():
            raise FetchError(f"Not a URL and no such file: {source}")
        dest = workdir / f"video{path.suffix or '.mp4'}"
        shutil.copyfile(path, dest)
        return dest, {"title": path.name, "source": "local_file"}

    from yt_dlp import YoutubeDL
    from yt_dlp.utils import DownloadError

    opts = {
        "outtmpl": str(workdir / "video.%(ext)s"),
        # 720p is plenty for keyframes and keeps downloads small.
        "format": "bv*[height<=720]+ba/b[height<=720]/bv*+ba/b",
        "merge_output_format": "mp4",
        "quiet": True,
        "no_warnings": True,
        "noprogress": True,
        "noplaylist": True,
        "logger": _QuietLogger(),
    }
    if browser := config.cookies_browser():
        opts["cookiesfrombrowser"] = (browser,)

    try:
        with YoutubeDL(opts) as ydl:
            info = ydl.extract_info(source, download=False)
            if info.get("_type") == "playlist":
                entries = [e for e in info.get("entries") or [] if e]
                if not entries:
                    raise FetchError("That link has no downloadable video.")
                info = entries[0]
            duration = info.get("duration") or 0
            if duration > config.max_duration_seconds():
                raise FetchError(
                    f"Video is {int(duration)}s long; limit is {config.max_duration_seconds()}s "
                    "(set VIDEO_ANALYZER_MAX_DURATION to change)."
                )
            info = ydl.process_ie_result(info, download=True)
    except DownloadError as exc:
        msg = str(exc)
        hint = ""
        if "login" in msg.lower() or "rate" in msg.lower() or "cookies" in msg.lower():
            hint = (" The site wants a logged-in session: set VIDEO_ANALYZER_COOKIES_BROWSER=chrome "
                    "(or safari/firefox) and make sure you're logged in there.")
        raise FetchError(f"Download failed: {msg}{hint}") from exc

    candidates = sorted(p for p in workdir.glob("video.*") if p.suffix not in {".part", ".ytdl"})
    if not candidates:
        raise FetchError("Download finished but no video file was produced.")
    metadata = {k: info.get(k) for k in METADATA_KEYS if info.get(k) not in (None, "", [])}
    return candidates[0], metadata


class _QuietLogger:
    """Keep yt-dlp off stdout: stdout is the MCP protocol channel."""

    def debug(self, msg): pass
    def info(self, msg): pass
    def warning(self, msg): pass
    def error(self, msg): pass


def _channel_tab(url: str) -> str:
    """A bare YouTube channel link lists its Shorts; links to a specific tab are kept."""
    m = re.match(r"(https?://(?:www\.|m\.)?youtube\.com/(?:@[^/?#]+|channel/[^/?#]+|c/[^/?#]+|user/[^/?#]+))/?$",
                 url.split("?")[0])
    return f"{m.group(1)}/shorts" if m else url


def list_videos(url: str, limit: int = 20, sort: str = "recent") -> dict:
    """List the videos on a channel/profile/playlist page without downloading them.

    sort="popular" ranks by views (scans up to 300 recent videos to do so).
    """
    if not is_url(url):
        raise FetchError("Give a channel, profile or playlist link.")
    if re.search(r"instagram\.com/(?!(p|reel|reels|tv)/)[^/?#]+", url) and not re.search(r"/(p|reel|tv)/", url):
        raise FetchError(
            "Instagram profile pages can't be listed (Instagram blocks it and yt-dlp's support "
            "is broken). Paste the individual Reel links instead; each one works with analyze_video."
        )
    if re.match(r"https?://(www\.)?(x|twitter)\.com/[^/?#]+/?$", url.split("?")[0]):
        raise FetchError("X profile pages can't be listed. Paste the individual post links instead.")
    from yt_dlp import YoutubeDL
    from yt_dlp.utils import DownloadError

    limit = max(1, min(int(limit), 100))
    scan = 300 if sort == "popular" else limit
    opts = {"extract_flat": "in_playlist", "playlistend": scan, "quiet": True,
            "no_warnings": True, "logger": _QuietLogger()}
    if browser := config.cookies_browser():
        opts["cookiesfrombrowser"] = (browser,)
    page = _channel_tab(url)
    try:
        with YoutubeDL(opts) as ydl:
            info = ydl.extract_info(page, download=False)
    except DownloadError as exc:
        raise FetchError(f"Couldn't list that page: {exc}") from exc
    if info.get("_type") != "playlist":
        raise FetchError("That link is a single video, not a channel or playlist: use analyze_video.")

    videos = []
    for e in info.get("entries") or []:
        if not e or not (e.get("url") or e.get("webpage_url")):
            continue
        videos.append({k: v for k, v in {
            "url": e.get("webpage_url") or e.get("url"),
            "title": e.get("title"),
            "duration": e.get("duration"),
            "view_count": e.get("view_count"),
            "upload_date": e.get("upload_date"),
        }.items() if v not in (None, "")})
    if sort == "popular":
        videos.sort(key=lambda v: v.get("view_count") or 0, reverse=True)
    return {
        "source": url,
        "listed_from": page,
        "channel": info.get("channel") or info.get("uploader") or info.get("title"),
        "sort": sort,
        "scanned": len(info.get("entries") or []),
        "videos": videos[:limit],
    }
