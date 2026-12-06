"""Command line: `video-analyzer <url>`."""

from __future__ import annotations

import argparse
import json
import sys

from .fetch import FetchError, list_videos
from .media import MediaError
from .pipeline import analyze, to_markdown


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="video-analyzer",
                                description="Transcript + keyframes + metadata for a short video URL or file.")
    p.add_argument("source", help="Instagram/YouTube/X/TikTok URL, or a local video file")
    p.add_argument("--frames", type=int, default=None,
                   help="max keyframes, up to 20 (default: about one per second, 8-20)")
    p.add_argument("--no-transcript", action="store_true", help="skip Whisper")
    p.add_argument("--refresh", action="store_true", help="ignore cache")
    p.add_argument("--keep-media", action="store_true", help="keep the downloaded video in the cache folder")
    p.add_argument("--json", action="store_true", help="print raw JSON instead of markdown")
    p.add_argument("--list", type=int, metavar="N",
                   help="source is a channel/playlist: list its N videos instead of analysing")
    p.add_argument("--popular", action="store_true", help="with --list: most viewed first")
    args = p.parse_args(argv)
    if args.list:
        try:
            r = list_videos(args.source, limit=args.list, sort="popular" if args.popular else "recent")
        except FetchError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1
        if args.json:
            print(json.dumps(r, indent=2, ensure_ascii=False))
        else:
            for v in r["videos"]:
                views = f'{v["view_count"]:,} views' if v.get("view_count") else ""
                print(f'{v["url"]}  {views}  {(v.get("title") or "")[:70]}')
        return 0
    try:
        result = analyze(args.source, max_frames=args.frames, transcript=not args.no_transcript,
                         refresh=args.refresh, keep_media=args.keep_media)
    except (FetchError, MediaError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2, ensure_ascii=False) if args.json else to_markdown(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
