# Learning mode (`/learn-reel`): design

Status: prototype on branch `learning-mode`. Not released.

## Why

People already use vidlens to "watch" Reels and Shorts with Claude. Most of those videos are
trying to teach something (investing, health, coding, history). Watching 50 of them leaves little
behind: no check that you understood, no filter for hype, no link between video 12 and video 37.

Learning mode turns a video into a short lesson that sticks, and keeps a local map of what you
learned so the next video builds on it. The idea is inspired by LearnHarness (diagnose, teach,
check, remember across sessions), applied to short videos. No code from it is used (it is AGPL;
vidlens is MIT).

## What the user gets

`/learn-reel <url>`:

1. **Teach**: the one idea of the video plus 2-4 key concepts, in under ~150 words.
2. **Connect**: "you saw this concept in <earlier video>; this one adds ...". Concepts you got
   wrong before are re-explained a different way.
3. **Reality check**: each factual claim with timestamp, rated **solid / shaky / hype /
   unverified**, with web sources for checkable ones.
4. **Check understanding**: 2-3 "why / apply it" questions, one aimed at a shaky claim when there
   is one. Claude waits for answers, then grades briefly.
5. **Save** to the knowledge map, then **suggest** 1-2 things to watch or read next that fill a gap.

`/learn-reel review`: quiz on concepts you got wrong (spaced-review lite).
`/learn-reel map`: what you've learned, grouped into themes, what's weak, which claims you were warned about.

## Design

Same principle as the rest of vidlens: **the server makes no LLM calls**. Claude does the
teaching, fact-checking and grading on the user's own plan; the server only stores and recalls.

- `knowledge.py`: SQLite (stdlib, no new dependency) at
  `~/.local/share/video-analyzer/knowledge.db` (`VIDEO_ANALYZER_KNOWLEDGE` to override). Not in
  the cache folder, so clearing the cache never wipes what you learned.
  Tables: `videos`, `concepts` (keyed by slug), `video_concepts`, `concept_links`, `claims`
  (with verdict), `checks` (question, correct). Mastery = correct / checked per concept.
- Two MCP tools:
  - `recall_knowledge(topics?)`: matching concepts with their videos, related concepts and
    quiz record; with no topics, an overview (concept names, `to_review`, recent videos,
    flagged claims).
  - `save_learning(url, title, author, gist, concepts, claims, checks)`: upsert one video.
- Linking across videos works because Claude calls `recall_knowledge` first and reuses the
  existing concept names; names are normalised to slugs so "Index funds" = "index funds".
- `skills/video-learning/SKILL.md` holds the lesson flow; `commands/learn-reel.md` is the entry.

## Not in the prototype (possible next steps)

- Real spaced repetition (due dates per concept) instead of "got it wrong last time".
- Fuzzy / semantic concept matching (now: substring + slug). Embeddings would add a heavy dependency.
- A CLI view (`video-analyzer --knowledge`) and an export of the map (Markdown or Obsidian graph).
- Learning paths: "teach me X" that picks videos from a channel via `list_videos` in order.

## Open questions for the owner

1. Name and entry point: `/learn-reel` as a separate command (current), or a `learn` option on
   `/analyze-reel`?
2. Release as 0.2.0 once tried on a few real videos?
