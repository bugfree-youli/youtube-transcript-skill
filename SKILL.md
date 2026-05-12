---
name: youtube-transcript
description: Download YouTube video subtitles and automatically deduplicate sliding-window captions into clean timestamped transcripts. Use when the user provides a YouTube URL or a Markdown file containing multiple YouTube URLs.
allowed-tools: Bash, Read, Write
---

# YouTube Transcript — Download & Deduplicate

## Script location

```
~/.claude/skills/youtube-transcript/scripts/yt_transcript.py
```

## When to trigger

- User pastes a YouTube URL and asks for a transcript
- User says "download this video's transcript"
- User provides a Markdown file path with multiple YouTube URLs for batch download

## Steps

### Step 1 — Identify input type

| Input | How to detect |
|-------|--------------|
| Single YouTube URL | Starts with `https://youtube.com` or `https://youtu.be` |
| Markdown file | Ends with `.md` or user says "batch" / "all videos in this file" |

### Step 2 — Confirm output directory

If the user has not specified where to save the files, ask:
> "Where would you like to save the transcripts? (reply with a path, or say 'current directory')"

### Step 3 — Run the script

**Single URL:**
```bash
python3 ~/.claude/skills/youtube-transcript/scripts/yt_transcript.py \
  --url "USER_URL" \
  --output-dir "OUTPUT_DIR"
```

**Batch from Markdown file:**
```bash
python3 ~/.claude/skills/youtube-transcript/scripts/yt_transcript.py \
  --md "MD_FILE_PATH" \
  --output-dir "OUTPUT_DIR"
```

**Using a different browser** (if user is not using Chrome):
```bash
python3 ~/.claude/skills/youtube-transcript/scripts/yt_transcript.py \
  --url "USER_URL" \
  --output-dir "OUTPUT_DIR" \
  --browser firefox
```

### Step 4 — Report results

After the script completes, summarize:
- How many files were saved and their filenames
- How many were skipped (already existed)
- Any failures and their URLs

## Output format

Each transcript is saved as `{NNN}.{Video Title}.md` with this structure:

```markdown
# [001] Video Title

Source: https://youtube.com/watch?v=...
Published: 2025-01-15
Channel: Channel Name
Tags:

---

[0:02] clean deduplicated text grouped into 2-minute paragraphs...

[2:05] next paragraph with its video timestamp...
```

## Notes

- Requires the user to be signed into YouTube in Chrome (or specified browser)
- Requires `yt-dlp` to be installed (`brew install yt-dlp`)
- Already-existing files are skipped automatically — safe to re-run
- The script tries manual subtitles first, then falls back to auto-generated captions
