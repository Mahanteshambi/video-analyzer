# video-analyzer

[![tests](https://github.com/Mahanteshambi/video-analyzer/actions/workflows/ci.yml/badge.svg)](https://github.com/Mahanteshambi/video-analyzer/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/vidlens)](https://pypi.org/project/vidlens/)

**Ask Claude about any Instagram Reel, X, TikTok or YouTube video. Free, runs on your laptop.**
(Installs as [`vidlens`](https://pypi.org/project/vidlens/); works with anything [yt-dlp](https://github.com/yt-dlp/yt-dlp) supports.)

NotebookLM, ChatGPT and Claude can't open an Instagram Reel link. This can: it downloads the video on your machine,
transcribes it and grabs keyframes, then Claude watches and answers. No API keys.

> **Works in Claude Code and Claude Desktop** (and any MCP client). It does not work on the claude.ai website,
> because the video is processed on your own computer.

<!-- mcp-name: io.github.Mahanteshambi/video-analyzer -->

![30-second demo: install, paste a link, the tool watches the video, Claude answers](https://raw.githubusercontent.com/Mahanteshambi/video-analyzer/main/docs/demo.gif)

<sub>[Watch as MP4](docs/demo.mp4)</sub>

### 30-second quick start (Claude Code)

Needs [uv](https://docs.astral.sh/uv/) and ffmpeg (`brew install uv ffmpeg` on macOS).

```
/plugin marketplace add Mahanteshambi/video-analyzer
/plugin install video-analyzer@video-analyzer
```

Start a new session and paste a Reel link: *"why did this go viral?"*. Claude Desktop and terminal setup are under [Install](#install).

Paste a link into Claude and ask anything: *"summarise this Reel"*, *"why does the hook work?"*,
*"fact-check this claim"*, *"what do this channel's 10 most-viewed Shorts have in common?"*

![Two real examples: listing the camera angles in a music-only Short, and comparing a channel's top Shorts](https://raw.githubusercontent.com/Mahanteshambi/video-analyzer/main/docs/examples.png)

<sub>Real answers from real runs. The left video has no speech at all: every angle came from the text on screen.</sub>

## How it works

![How it works: you paste a link, your computer downloads the video, transcribes it and picks keyframes, then Claude reads both and answers](https://raw.githubusercontent.com/Mahanteshambi/video-analyzer/main/docs/how-it-works.png)

- **Listen:** [faster-whisper](https://github.com/SYSTRAN/faster-whisper) transcribes speech with timestamps, in any language. Music-only videos come back empty instead of with made-up lyrics.
- **Look:** a frame is taken just after every scene cut or text change (about one per second, up to 20), so text overlays and listicle cards are captured.
- **Claude does the thinking:** the tool makes no AI calls of its own. Analysis runs on your own Claude plan.
- **Cached:** asking about the same link again is instant.

## Install

You need [uv](https://docs.astral.sh/uv/) and ffmpeg. On macOS: `brew install uv ffmpeg`
(Linux: your package manager's `ffmpeg`, plus uv). The first run downloads the Whisper speech model (about 1.6 GB).

### Claude Code (plugin)

```
/plugin marketplace add Mahanteshambi/video-analyzer
/plugin install video-analyzer@video-analyzer
```

Start a new session, then paste a link, or run `/video-analyzer:analyze-reel <url> hook`.

### Claude Desktop (or any MCP client)

Add this to `~/Library/Application Support/Claude/claude_desktop_config.json` and restart Claude
(use the full path from `which uvx`; desktop apps don't see your shell PATH):

```json
{
  "mcpServers": {
    "video-analyzer": {
      "command": "/opt/homebrew/bin/uvx",
      "args": ["--from", "vidlens", "video-analyzer-mcp"]
    }
  }
}
```

### Terminal

```bash
uvx --from vidlens video-analyzer "https://www.instagram.com/reel/XXXXXXXXX/"
uvx --from vidlens video-analyzer "https://www.youtube.com/@somechannel" --list 10 --popular
```

## Tools

| Tool | Returns |
|---|---|
| `analyze_video(url, max_frames=None, refresh=False)` | metadata, caption, timestamped transcript, keyframe images |
| `get_transcript(url)` | metadata, caption and transcript as JSON (no images, cheaper) |
| `list_videos(url, limit=10, sort="recent")` | a YouTube channel's Shorts (or playlist, TikTok profile) with views; `sort="popular"` for most viewed. Not Instagram/X profiles |

## Settings (environment variables)

| Variable | Default | Purpose |
|---|---|---|
| `VIDEO_ANALYZER_WHISPER_MODEL` | `large-v3-turbo` | `small` = 480 MB download but slower and much worse on mixed-language speech; `tiny`/`base` = smallest |
| `VIDEO_ANALYZER_COOKIES_BROWSER` | unset | `chrome`, `safari` or `firefox`: use your logged-in session when a site asks for login or rate-limits |
| `VIDEO_ANALYZER_CACHE` | `~/.cache/video-analyzer` | where results and keyframes are stored |
| `VIDEO_ANALYZER_MAX_DURATION` | `900` | refuse videos longer than this (seconds) |

For Claude Desktop, put these in an `"env": { ... }` block next to `"args"`.

## Troubleshooting

- **Instagram says login required / rate-limited:** set `VIDEO_ANALYZER_COOKIES_BROWSER=chrome`
  and be logged in to Instagram in that browser. Update yt-dlp often: `uv lock --upgrade-package yt-dlp && uv sync`.
- **`ffmpeg not found`:** `brew install ffmpeg`.
- **Transcript of a music-only video is empty:** expected. Claude uses the keyframes and caption.

## Development

```bash
git clone https://github.com/Mahanteshambi/video-analyzer && cd video-analyzer
uv sync --group dev
uv run pytest                                      # unit tests on generated sample videos
uv run python scripts/smoke_mcp.py <url-or-file>   # end-to-end through the MCP protocol
```

## Responsible use

This tool downloads publicly accessible videos for personal analysis, on your machine, with your
connection. Platforms' terms of service (including Instagram's) restrict automated access. You
are responsible for how you use it. Respect creators' copyright; don't republish their content. For personal use.

MIT licensed.

---

If it saved you a download-transcribe-screenshot loop, a star helps other people find it.
Built by [@aicfohq](https://instagram.com/aicfohq).
