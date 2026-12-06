---
name: video-analysis
user-invocable: false
description: Analyze a short-form video (Instagram Reel, YouTube Short or video, X/Twitter video, TikTok) from a link the user shares. Use whenever the user pastes such a link and asks what it says, wants a summary, a breakdown of why it works, a fact-check, notes, or a script based on it. Also when they give a YouTube channel or TikTok profile and want its videos analysed together.
---

# Analyzing a short video

1. Call `analyze_video` with the link. Leave `max_frames` unset (it scales with length: about one frame per second, 8–20); set it lower to save tokens or to 20 for dense text-heavy videos; `get_transcript` instead when the user only wants the words.
2. Read **both** the transcript and the keyframes. Many Reels are music-only with the message in on-screen text: read the overlay text from the frames. Keyframe times line up with transcript timestamps.
3. If the tool reports a login/rate-limit error, tell the user to set `VIDEO_ANALYZER_COOKIES_BROWSER` (see the README) rather than retrying.

## A whole channel

When the user gives a channel/profile link and wants patterns across its videos:
1. `list_videos` with `sort="popular"` for "what works" questions, else `"recent"`. Default 10 videos; each takes 10-40s to process, so say so before going past ~10.
2. Use `get_transcript` per video when the words carry the content; `analyze_video` with `max_frames` 4-6 when on-screen text or visuals matter (keeps image tokens down).
3. Answer across videos: recurring hooks, formats, topics, lengths, and what the top performers do differently from the rest, citing specific videos.

Instagram and X profiles can't be listed: ask the user to paste the post links.

## Default answer (when the user just shares a link)

- **One-line gist**: what the video is saying or selling.
- **Key points**: the actual content, including on-screen text, in order.
- **Hook (first 3s)**: what's said and shown in the opening frame, and why it stops the scroll.
- **Structure**: e.g. hook → problem → 3 tips → CTA, with rough timestamps.
- **CTA**: what the creator asks viewers to do.
- **Numbers**: views/likes/comments if available.

## When asked

- **Fact-check**: list each factual claim with its timestamp and say whether it holds up; search the web for anything checkable. Be plain about claims that are misleading, especially health and finance advice.
- **Why it works / recreate it**: hook pattern, pacing (cuts per second from keyframe spacing), text-overlay style, emotional angle, then a script template the user can reuse.
- **Notes / summary**: concise bullet notes; quote the speaker only briefly.

Don't reproduce a song's lyrics if the audio is music; describe the track instead.
