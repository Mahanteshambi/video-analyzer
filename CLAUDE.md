# video-analyzer — context for Claude Code

## What this is
Free, open-source (MIT) local tool that lets Claude "watch" short videos from a link
(Instagram Reels first; also YouTube Shorts, X, TikTok via yt-dlp). Packaged three ways:
1. Core Python package + CLI (`video-analyzer <url>`) in `src/video_analyzer/`
2. MCP server (`video-analyzer-mcp`, stdio) with tools `analyze_video`, `get_transcript`, `list_videos`
3. Claude plugin: `.claude-plugin/plugin.json` (MCP server declared inline there), `.claude-plugin/marketplace.json`,
   `skills/video-analysis/SKILL.md`, `commands/analyze-reel.md`

Key design decision: the server does NO LLM calls. It returns metadata, caption, timestamped
Whisper transcript and keyframe images; Claude does the analysis and reads on-screen text.
Zero running cost; users run analysis on their own Claude plan.

Positioning: free local tool first. A paid hosted/freemium version only later, if adoption
justifies it (would need server-side downloads, auth, ToS risk review).

## Pipeline
fetch.py (yt-dlp, 720p cap, optional browser cookies) → media.py (ffprobe, scene-cut detection
via ffmpeg `select=gt(scene,0.15)`, auto_frames + pick_times, 512px JPEGs) → transcribe.py (faster-whisper, CPU int8, VAD on, drops
no_speech_prob > 0.6) → pipeline.py (cache at ~/.cache/video-analyzer/<sha1>/result.json,
deletes video+wav unless --keep-media; transcription failure keeps frames).

Stdout is the MCP protocol channel: never print to stdout in library code (use stderr).
Uses mcp SDK 2.x: `from mcp.server.mcpserver import MCPServer, Image` (FastMCP was renamed);
CallToolResult fields are snake_case (`is_error`, `mime_type`).

## Status (2026-12-06)
- 16 unit tests pass (`uv run pytest`; Whisper mocked); CI on Linux + macOS. Real YouTube download + real Whisper verified;
  MCP stdio smoke test passes on a real URL.
- Fixed: faster-whisper 1.2.1's PyAV decoder breaks on av 19 (`metadata_errors`), so
  transcribe.py now loads the 16 kHz WAV itself (`load_wav`) and passes a numpy array.
- Instagram Reel download works without cookies (tested on a 100s Hinglish talking-head Reel).
- Default Whisper model is now large-v3-turbo: 30s vs 61s for "small" on that Reel, and
  readable (it outputs English for Hinglish; small gave garbled Devanagari).
- Keyframes: default count scales with length (media.auto_frames: ~1 per second or 1 per scene, 8-20); frames are
  spread in equal time slots, snapped 0.8s after a scene cut (threshold 0.15), plus the ending.
  Old 0.3 threshold + 8 frames caught 1 of ~15 overlays on that Reel; now most of them.
- If all scenes fit (<=20), auto mode takes one frame per scene: a 19s music-only Short with
  9 text cards now gets 9/9 (was 7/9 with dupes). Music-only gives empty transcript, no
  hallucinated lyrics.
- X video (19s scrolling screen recording, no scene cuts) works; needed ~1 frame/s to catch
  its cards, hence the denser default. Whisper said "Bye." on its music: transcripts made
  only of stock hallucinations are now dropped (transcribe.drop_hallucinations).
- Installed as a plugin in the user's Claude Code (user scope, marketplace = this folder);
  verified from a fresh `claude -p` session. The root `.mcp.json` was removed: Claude Code
  also read it as project MCP config when opened in this folder and failed on
  ${CLAUDE_PLUGIN_ROOT}.
- list_videos (MCP tool + `--list N [--popular]` CLI): YouTube channel (bare link -> /shorts),
  playlists, TikTok profiles work. Instagram profiles: yt-dlp extractor broken; X profiles:
  unsupported. Both give a clear "paste the links" error.
- Possible later: detect gradual content change (scrolls) instead of only hard cuts; a naive
  pixel-diff detector was too noisy on camera motion.

## Learning mode (branch learning-mode, 2026-12-09, unreleased)
- /learn-reel: teach, link to earlier videos, rate claims, 2-3 question check, save, suggest next.
  knowledge.py (SQLite) + MCP tools recall_knowledge / save_learning; skill skills/video-learning.
  Design: docs/learning-mode.md. Inspired by LearnHarness (AGPL): no code copied.
- Concept matching is word-stem overlap (first 4 letters) + known_concepts list for synonyms;
  exact phrase matching missed obvious links in a real run.
- Verified end to end with `claude -p --plugin-dir .` on two thewise_analyst Reels: linked
  concepts across them, re-explained the missed one, saved checks.

## Next steps
- Consider YouTube's own captions to skip Whisper; Instagram carousel posts (multiple videos).
- Gradual-change (scroll) detection for keyframes.
- Promote: share the GitHub link.

## Conventions
- `uv` for everything; Python >= 3.10.
- Keep the tool dependency-light and one-command to install; setup friction kills free tools.
- Config only via VIDEO_ANALYZER_* env vars (see config.py / README).

## Publishing (2026-12-06)
- GitHub: https://github.com/Mahanteshambi/video-analyzer (public). CI: .github/workflows/ci.yml.
- PyPI: `vidlens` (video-analyzer* names taken/too similar). Trusted publishing, no tokens.
- MCP registry: io.github.Mahanteshambi/video-analyzer (server.json; description <= 100 chars).
- Release: bump version in pyproject.toml, server.json (2 places), .claude-plugin/plugin.json,
  then push tag vX.Y.Z -> release.yml publishes PyPI then MCP registry.
- Anthropic plugin directory: REFUSED. It only accepts local MCP servers / bundled code from
  Verified organizations. Decision (user, 2026-12-06): distribute via GitHub marketplace + PyPI +
  MCP registry only. Revisit if an org gets verified or a hosted version is built.
