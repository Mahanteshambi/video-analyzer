---
name: video-learning
user-invocable: false
description: Learning mode for short videos. Use when the user wants to learn from a Reel, Short, X or TikTok video (not just summarise it), asks to be quizzed on a video, wants to know what they've learned from videos so far, or runs /learn-reel. Teaches the video, links it to what they learned before, checks understanding, separates solid claims from hype, and saves it to a local knowledge map.
---

# Learning from a video

The goal is that the user *remembers and understands* the video, and can tell what in it is true.
Keep every step short: these are 30-90s videos, the lesson should take a few minutes, not an essay.

## /learn-reel <url>

1. **Watch**: `analyze_video` on the link. Read transcript and keyframes (on-screen text counts).
2. **Recall**: `recall_knowledge` with the video's 2-5 main topics. Note which concepts the user
   has met before, in which videos, and whether they got them wrong last time. Also scan
   `known_concepts` for the same idea under another name ("moat" = "Barriers to entry") and
   use the existing name.
3. **Teach** (under ~150 words):
   - The one idea of the video, in plain words.
   - 2-4 key concepts, each one line. Where a concept is already in their map, say so and
     connect it ("you saw this in <title>: this video adds ...").
   - If they missed this concept in an earlier check, re-explain it a different way.
4. **Reality check**: list the video's factual claims with timestamp and a verdict:
   **solid** (well supported), **shaky** (partly true, missing context), **hype** (misleading
   or unsupported), **unverified** (can't check). Search the web for anything checkable and cite it.
   Be plain about health and finance claims.
5. **Check understanding**: ask 2-3 short questions, one per key concept. Prefer "why" and
   "apply it" questions over recall of trivia; include one on a shaky/hype claim when there is
   one ("the video says X, what's missing?"). Then **stop and wait** for their answers.
6. **Grade**: say briefly what they got right, correct what they missed (one line each).
7. **Save**: `save_learning` with the url, title, author, gist, concepts (reuse names from
   step 2 exactly; add `related` links to earlier concepts), claims with verdicts, and one
   `checks` entry per question with `correct` true/false. If they skip the questions, save
   without checks.
8. **Next**: suggest 1-2 things to watch or read next that fill a gap (a weak concept, a
   claim that needs the full picture, the next step up). Prefer real, specific sources.

## /learn-reel review

`recall_knowledge` with no topics. Quiz them on 3 concepts from `to_review` (or older ones if
empty), grade, then `save_learning` for each concept's video url with the new `checks`.

## /learn-reel map

`recall_knowledge` with no topics (or the topic they name). Show what they've learned grouped
into a few themes, how the concepts connect, what's weak, and claims they were warned about.
