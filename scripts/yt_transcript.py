#!/usr/bin/env python3
"""
Download YouTube subtitles and deduplicate sliding-window captions.

yt-dlp reads cookies directly from your browser — no manual export needed.
Just make sure you are signed into YouTube in your browser before running.

Usage:
  # Single URL
  python3 yt_transcript.py --url "https://youtube.com/watch?v=..." --output-dir ./transcripts

  # Batch from a Markdown file containing YouTube URLs
  python3 yt_transcript.py --md /path/to/links.md --output-dir ./transcripts

  # Specify browser (default: chrome)
  python3 yt_transcript.py --url "..." --output-dir ./transcripts --browser firefox
"""

import re
import os
import sys
import glob
import argparse
import subprocess
import tempfile

# ── Constants ─────────────────────────────────────────────────────────────────

URL_RE = re.compile(
    r'(https?://(?:www\.)?(?:youtube\.com/watch\S+|youtu\.be/\S+))'
)
VTT_TIMESTAMP_RE = re.compile(r'(\d{2}:\d{2}:\d{2})\.\d+ --> ')
HTML_TAG_RE = re.compile(r'<[^>]+>')

CHUNK_SECONDS = 120   # seconds per output paragraph


# ── Metadata & download ───────────────────────────────────────────────────────

def get_metadata(url: str, browser: str) -> tuple[str, str, str]:
    """Return (title, upload_date, channel) for a YouTube URL."""
    result = subprocess.run(
        ["yt-dlp",
         "--print", "title",
         "--print", "upload_date",
         "--print", "channel",
         "--no-playlist",
         "--cookies-from-browser", browser,
         url],
        capture_output=True, text=True, timeout=30,
    )
    lines = result.stdout.strip().splitlines()
    if result.returncode != 0 and len(lines) < 2:
        raise RuntimeError(result.stderr.strip() or "yt-dlp metadata failed")
    title = lines[0] if lines else "Unknown"
    raw = lines[1] if len(lines) > 1 else ""
    channel = lines[2] if len(lines) > 2 else "unknown"
    date = f"{raw[:4]}-{raw[4:6]}-{raw[6:]}" if (raw and len(raw) == 8 and raw.isdigit()) else raw
    return title, date, channel


def download_subtitles(url: str, browser: str, out_template: str) -> str | None:
    """Download English subtitles (manual first, then auto-generated). Returns VTT path or None."""
    for extra in [[], ["--write-auto-sub"]]:
        cmd = [
            "yt-dlp",
            "--write-sub", *extra,
            "--sub-lang", "en.*",
            "--sub-format", "vtt",
            "--skip-download",
            "--no-playlist",
            "--no-check-formats",
            "--cookies-from-browser", browser,
            "--output", out_template,
            url,
        ]
        subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        vtts = glob.glob(out_template + "*.vtt")
        if vtts:
            return vtts[0]
    return None


def parse_vtt(vtt_path: str) -> list[tuple[str, str]]:
    """Parse a VTT file into [(timestamp_str, text), ...], keeping duplicates for dedup."""
    entries = []
    current_time = None
    current_text: list[str] = []

    with open(vtt_path, encoding="utf-8") as f:
        for raw in f:
            line = raw.strip()
            if line.startswith(("WEBVTT", "NOTE", "Kind:", "Language:")):
                continue
            m = VTT_TIMESTAMP_RE.match(line)
            if m:
                if current_time and current_text:
                    text = HTML_TAG_RE.sub("", " ".join(current_text)).strip()
                    if text:
                        entries.append((current_time, text))
                h, mi, s = m.group(1).split(":")
                current_time = f"{int(mi)}:{s}" if h == "00" else f"{int(h)}:{mi}:{s}"
                current_text = []
                continue
            if not line or re.match(r'^\d+$', line):
                continue
            if current_time is not None:
                current_text.append(line)

    if current_time and current_text:
        text = HTML_TAG_RE.sub("", " ".join(current_text)).strip()
        if text:
            entries.append((current_time, text))

    return entries


# ── Deduplication ─────────────────────────────────────────────────────────────

def _parse_seconds(ts: str) -> int:
    parts = ts.strip("[]").split(":")
    if len(parts) == 2:
        return int(parts[0]) * 60 + int(parts[1])
    return int(parts[0]) * 3600 + int(parts[1]) * 60 + int(parts[2])


def _fmt_ts(seconds: int) -> str:
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    return f"[{h}:{m:02d}:{s:02d}]" if h else f"[{m}:{s:02d}]"


def _find_overlap(s1: str, s2: str) -> int:
    tail = s1[-200:]
    for k in range(min(len(tail), len(s2)), 0, -1):
        if tail.endswith(s2[:k]):
            return k
    return 0


def dedup_entries(entries: list[tuple[str, str]]) -> list[tuple[str, str]]:
    """
    YouTube auto-captions use a sliding-window format where each phrase appears
    ~3 times. This function merges the overlaps and splits output into paragraphs
    every CHUNK_SECONDS of video time, preserving one timestamp per paragraph.

    Returns [(timestamp_str, paragraph_text), ...].
    """
    if not entries:
        return []

    merged = ""
    anchors: list[tuple[int, int]] = []  # (video_seconds, char_pos_in_merged)

    for ts_str, text in entries:
        ts_sec = _parse_seconds(ts_str)
        overlap = _find_overlap(merged, text)
        new_part = text[overlap:].strip()
        if new_part:
            pos = len(merged) + (1 if merged else 0)
            anchors.append((ts_sec, pos))
            merged += (" " + new_part) if merged else new_part

    if not anchors:
        return []

    paragraphs: list[tuple[str, str]] = []
    chunk_start_pos = 0
    chunk_start_sec = anchors[0][0]
    next_boundary = chunk_start_sec + CHUNK_SECONDS

    for ts_sec, char_pos in anchors[1:]:
        if ts_sec >= next_boundary:
            para = merged[chunk_start_pos:char_pos].strip()
            if para:
                paragraphs.append((_fmt_ts(chunk_start_sec), para))
            chunk_start_pos = char_pos
            chunk_start_sec = ts_sec
            next_boundary = ts_sec + CHUNK_SECONDS

    remaining = merged[chunk_start_pos:].strip()
    if remaining:
        paragraphs.append((_fmt_ts(chunk_start_sec), remaining))

    return paragraphs


# ── File helpers ──────────────────────────────────────────────────────────────

def _sanitize(name: str) -> str:
    name = re.sub(r'[\\/*?:"<>|]', "", name)
    return name.strip(". ")[:200]


def _next_seq(output_dir: str) -> int:
    existing = glob.glob(os.path.join(output_dir, "[0-9][0-9][0-9].*.md"))
    if not existing:
        return 1
    return max(int(os.path.basename(p)[:3]) for p in existing) + 1


def _build_md(seq: int, title: str, url: str, date: str,
              channel: str, paragraphs: list[tuple[str, str]]) -> str:
    header = [
        f"# [{seq:03d}] {title}", "",
        f"Source: {url}",
        f"Published: {date}",
        f"Channel: {channel}",
        "Tags:", "", "---",
    ]
    body = "\n\n".join(f"{ts} {text}" for ts, text in paragraphs)
    return "\n".join(header) + "\n\n" + body + "\n"


# ── Core processor ────────────────────────────────────────────────────────────

def process_url(url: str, output_dir: str, seq: int, browser: str) -> bool:
    print(f"\n[{seq:03d}] {url}")
    try:
        title, date, channel = get_metadata(url, browser)
        print(f"  Title  : {title}")
        print(f"  Date   : {date}  |  {channel}")
    except Exception as e:
        print(f"  FAILED (metadata): {e}")
        return False

    safe = _sanitize(title)
    out_path = os.path.join(output_dir, f"{seq:03d}.{safe}.md")

    with tempfile.TemporaryDirectory() as tmp:
        tmpl = os.path.join(tmp, f"{seq:03d}.{safe}")
        vtt = download_subtitles(url, browser, tmpl)
        if not vtt:
            print("  FAILED: no subtitles found")
            return False
        entries = parse_vtt(vtt)

    if not entries:
        print("  FAILED: empty transcript")
        return False

    paragraphs = dedup_entries(entries)
    content = _build_md(seq, title, url, date, channel, paragraphs)

    with open(out_path, "w", encoding="utf-8") as f:
        f.write(content)

    words = sum(len(p.split()) for _, p in paragraphs)
    print(f"  Saved  : {os.path.basename(out_path)}")
    print(f"  Stats  : {len(entries)} subtitle cues → {len(paragraphs)} paragraphs, {words} words")
    return True


def extract_urls_from_md(md_path: str) -> list[tuple[int | None, str]]:
    """Parse a Markdown file and return [(seq_or_None, url), ...]."""
    results = []
    with open(md_path, encoding="utf-8") as f:
        for line in f:
            m = URL_RE.search(line)
            if not m:
                continue
            url = m.group(1).rstrip(")")
            seq_m = re.match(r'\|\s*(\d+)\s*\|', line)
            seq = int(seq_m.group(1)) if seq_m else None
            results.append((seq, url))
    return results


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="Download & deduplicate YouTube transcripts via yt-dlp",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    src = parser.add_mutually_exclusive_group(required=True)
    src.add_argument("--url", help="Single YouTube URL")
    src.add_argument("--md", metavar="FILE", help="Markdown file containing YouTube URLs")
    parser.add_argument("--output-dir", required=True, metavar="DIR",
                        help="Directory to save transcript .md files")
    parser.add_argument("--browser", default="chrome",
                        choices=["chrome", "chrome-beta", "firefox", "edge", "safari",
                                 "chromium", "brave", "vivaldi", "opera"],
                        help="Browser to read cookies from (default: chrome)")
    args = parser.parse_args()

    os.makedirs(args.output_dir, exist_ok=True)

    if args.url:
        seq = _next_seq(args.output_dir)
        ok = process_url(args.url, args.output_dir, seq, args.browser)
        sys.exit(0 if ok else 1)

    entries = extract_urls_from_md(args.md)
    if not entries:
        print("No YouTube URLs found in the file.", file=sys.stderr)
        sys.exit(1)

    print(f"Found {len(entries)} URL(s) in {args.md}")
    ok_count = fail_count = skip_count = 0

    for seq_hint, url in entries:
        if seq_hint is not None:
            existing = glob.glob(os.path.join(args.output_dir, f"{seq_hint:03d}.*.md"))
            if existing:
                print(f"\n[{seq_hint:03d}] SKIP (exists): {os.path.basename(existing[0])}")
                skip_count += 1
                continue
            seq = seq_hint
        else:
            seq = _next_seq(args.output_dir)

        if process_url(url, args.output_dir, seq, args.browser):
            ok_count += 1
        else:
            fail_count += 1

    print(f"\n{'─' * 50}")
    print(f"Done — {ok_count} saved, {skip_count} skipped, {fail_count} failed")


if __name__ == "__main__":
    main()
