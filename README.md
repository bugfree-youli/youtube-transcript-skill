# YouTube Transcript Skill for Claude Code

A [Claude Code](https://claude.ai/code) skill that downloads YouTube video subtitles and automatically cleans up the repeated sliding-window captions, producing a readable transcript with timestamps.

## What it does

YouTube auto-generated captions use a sliding-window format where every phrase appears roughly 3 times:

```
[0:02] all right so I'll be recording
[0:03] all right so I'll be recording everything and we're going to be
[0:05] everything and we're going to be
[0:05] everything and we're going to be uploading this to the school
```

This skill detects and removes the overlap, then groups the result into 2-minute paragraphs — each paragraph starts with its video timestamp so you can still locate exactly where something was said.

**Output format:**
```
[0:02] all right so I'll be recording everything and we're going to be uploading
this to the school Community immediately after the call...

[2:05] next section of the video starting around the 2-minute mark...
```

This reduces file size by ~66%, making the transcript much cheaper to summarize with an LLM.

---

## Prerequisites

| Tool | Install |
|------|---------|
| [Claude Code](https://claude.ai/code) | See claude.ai/code |
| Python 3.10+ | `python3 --version` |
| yt-dlp | `brew install yt-dlp` (macOS) or `pip install yt-dlp` |

---

## Cookie Setup (Required)

yt-dlp reads session cookies directly from your browser — **no manual export or cookie files needed**.

You just need to be signed into YouTube in your browser before running the skill.

**Step-by-step:**

1. Open **Google Chrome** (or your preferred browser — see [Browser Options](#browser-options) below)
2. Go to [youtube.com](https://youtube.com) and sign in with your Google account
3. That's it — yt-dlp will read the active session automatically

> **Why is this needed?**
> Many YouTube videos have age-restricted or member-only subtitles. Being signed in ensures yt-dlp can access all available caption tracks.

---

## Installation

### 1. Install the skill

Copy the skill files into your Claude Code skills directory:

```bash
# Create the skill directory
mkdir -p ~/.claude/skills/youtube-transcript/scripts

# Copy the files
cp SKILL.md ~/.claude/skills/youtube-transcript/SKILL.md
cp scripts/yt_transcript.py ~/.claude/skills/youtube-transcript/scripts/yt_transcript.py
```

Or clone this repo directly:

```bash
git clone https://github.com/your-username/youtube-transcript-skill.git
mkdir -p ~/.claude/skills/youtube-transcript/scripts
cp youtube-transcript-skill/SKILL.md ~/.claude/skills/youtube-transcript/SKILL.md
cp youtube-transcript-skill/scripts/yt_transcript.py ~/.claude/skills/youtube-transcript/scripts/yt_transcript.py
```

### 2. Restart Claude Code

The skill will appear in Claude Code after restarting the session.

---

## Usage

### Via Claude Code (recommended)

Just tell Claude what you want in plain language:

**Single video:**
```
Download the transcript for this YouTube video: https://youtube.com/watch?v=...
```

**Batch from a Markdown file:**
```
Download transcripts for all the YouTube videos listed in /path/to/links.md
and save them to /path/to/output/
```

Claude will automatically trigger the `youtube-transcript` skill, ask for the output directory if you haven't specified one, and report the results.

### Direct script usage

You can also run the script directly without Claude:

```bash
# Single URL
python3 scripts/yt_transcript.py \
  --url "https://youtube.com/watch?v=VIDEO_ID" \
  --output-dir ./transcripts

# Batch from a Markdown file
python3 scripts/yt_transcript.py \
  --md /path/to/links.md \
  --output-dir ./transcripts

# Use Firefox instead of Chrome
python3 scripts/yt_transcript.py \
  --url "https://youtube.com/watch?v=VIDEO_ID" \
  --output-dir ./transcripts \
  --browser firefox
```

---

## Markdown File Format

The `--md` input accepts any Markdown file containing YouTube URLs. Both plain links and table formats are supported:

**Plain links:**
```markdown
# My Video List

- https://youtube.com/watch?v=abc123
- https://youtu.be/def456
```

**Table format (with sequence numbers):**
```markdown
| # | Video | URL |
|---|-------|-----|
| 001 | Video Title | https://youtube.com/watch?v=abc123 |
| 002 | Another Video | https://youtu.be/def456 |
```

When sequence numbers are present in the table (`| 001 |`), the script uses them for the output filename and skips files that already exist — making it safe to re-run.

---

## Browser Options

The `--browser` flag accepts any browser supported by yt-dlp:

| Value | Browser |
|-------|---------|
| `chrome` | Google Chrome (default) |
| `chrome-beta` | Chrome Beta |
| `firefox` | Mozilla Firefox |
| `edge` | Microsoft Edge |
| `safari` | Safari (macOS) |
| `brave` | Brave |
| `chromium` | Chromium |

---

## Output

Each transcript is saved as `{NNN}.{Video Title}.md`:

```markdown
# [001] Weekly Community Call

Source: https://youtube.com/watch?v=...
Published: 2025-01-15
Channel: Channel Name
Tags:

---

[0:02] opening content of the video goes here in clean readable text without
any of the sliding window repetition...

[2:05] content from around the 2-minute mark continues here...
```

Already-existing files are automatically skipped on re-runs.

---

## How it works

The deduplication algorithm uses a **longest suffix-prefix overlap** approach:

For each pair of consecutive subtitle lines, it finds the longest suffix of line N that matches the beginning of line N+1, then appends only the non-overlapping new content. This reconstructs the original spoken text without any repeated phrases.

The merged text is then split into paragraphs at 2-minute video-time boundaries, with each paragraph prefixed by its starting timestamp.

---

## License

MIT
