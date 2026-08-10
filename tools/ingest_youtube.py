"""
YouTube content ingestion for riftbound-multi-agent RAG.

Pulls transcripts + metadata from Riftbound YouTube videos using the
youtube-ai-extraction pipeline, then saves chunked text to
data/youtube_content/ as JSON so agents can retrieve it via BM25.

Usage:
    # Ingest one video
    .venv/bin/python tools/ingest_youtube.py --url "https://youtu.be/VIDEO_ID"

    # Ingest from a list file (one URL per line)
    .venv/bin/python tools/ingest_youtube.py --file tools/riftbound_videos.txt

    # Dry-run: show what would be ingested without writing
    .venv/bin/python tools/ingest_youtube.py --url "..." --dry-run

Output files (data/youtube_content/):
    <video_id>.json  →  { metadata, summary, chunks: [{text, start_time?, end_time?}] }
    index.json       →  [ { video_id, title, channel, url, chunk_count } ]
"""

import argparse
import json
import os
import sys
import re
import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

try:
    from dotenv import load_dotenv
    load_dotenv(os.path.join(ROOT, ".env"))
except ImportError:
    pass

OUTPUT_DIR = os.path.join(ROOT, "data", "youtube_content")
os.makedirs(OUTPUT_DIR, exist_ok=True)

# ── Try importing from youtube-ai-extraction if it's on the path ──────────
# If not available, use lightweight inline implementations below.
try:
    sys.path.insert(0, os.path.join(ROOT, "..", "youtube-ai-extraction"))
    from src.extractor import get_video_metadata, get_transcript, extract_plain_text
    from src.chunker import chunk_text
    _YT_LIB = True
    print("[ingest_youtube] Using youtube-ai-extraction library")
except ImportError:
    _YT_LIB = False
    print("[ingest_youtube] youtube-ai-extraction not found — using inline implementations")


# ── Inline fallbacks ───────────────────────────────────────────────────────

def _extract_video_id(url: str) -> str | None:
    for pattern in [r"(?:v=|\/)([0-9A-Za-z_-]{11})", r"youtu\.be\/([0-9A-Za-z_-]{11})"]:
        m = re.search(pattern, url)
        if m:
            return m.group(1)
    return None


def _get_video_metadata(url: str) -> dict:
    try:
        import yt_dlp
        with yt_dlp.YoutubeDL({"quiet": True, "skip_download": True, "nocheckcertificate": True}) as ydl:
            info = ydl.extract_info(url, download=False)
            return {
                "title": info.get("title", ""),
                "channel": info.get("uploader", ""),
                "upload_date": info.get("upload_date", ""),
                "duration": info.get("duration", 0),
                "url": url,
                "video_id": info.get("id", ""),
            }
    except Exception as e:
        vid = _extract_video_id(url) or "unknown"
        return {"title": "", "channel": "", "upload_date": "", "duration": 0, "url": url, "video_id": vid}


def _get_transcript(video_id: str) -> list[dict]:
    try:
        from youtube_transcript_api import YouTubeTranscriptApi
        t = YouTubeTranscriptApi().fetch(video_id, languages=["en"])
        return [{"text": s.text, "start": s.start, "duration": s.duration} for s in t]
    except Exception as e:
        print(f"  [transcript] {e}")
        return []


def _extract_plain_text(transcript: list[dict]) -> str:
    return " ".join(e["text"] for e in transcript)


def _chunk_text(text: str, chunk_size: int = 1000, overlap: int = 200) -> list[str]:
    """Simple overlapping chunker."""
    if not text:
        return []
    chunks = []
    start = 0
    while start < len(text):
        end = start + chunk_size
        chunks.append(text[start:end])
        start += chunk_size - overlap
    return chunks


def _summarise(text: str) -> str:
    """Call Gemini (or Groq) to summarise transcript for RAG."""
    if not text:
        return ""
    from src.integrations.llm_client import call_llm
    snippet = text[:8000]
    prompt = (
        "You are an expert Riftbound TCG content analyst. "
        "Summarise this YouTube video transcript into a concise, information-dense paragraph "
        "optimised for Retrieval Augmented Generation. Focus on: deck strategies mentioned, "
        "legends discussed, card recommendations, meta insights, and tournament advice.\n\n"
        f"Transcript:\n{snippet}\n\nSummary:"
    )
    return call_llm(prompt)


# ── Main ingestion pipeline ────────────────────────────────────────────────

def ingest_video(url: str, dry_run: bool = False, summarise: bool = True) -> dict | None:
    vid = _extract_video_id(url) if not _YT_LIB else None

    print(f"\n🎬  {url}")

    # 1. Metadata
    print("  📋 Fetching metadata...")
    if _YT_LIB:
        meta = get_video_metadata(url)
    else:
        meta = _get_video_metadata(url)

    video_id = meta.get("video_id") or _extract_video_id(url) or "unknown"
    print(f"  Title  : {meta.get('title', '(unknown)')}")
    print(f"  Channel: {meta.get('channel', '(unknown)')}")

    # Check if already ingested
    out_path = os.path.join(OUTPUT_DIR, f"{video_id}.json")
    if os.path.exists(out_path):
        print(f"  ⏭  Already ingested — skipping ({video_id}.json)")
        return None

    # 2. Transcript
    print("  📝 Fetching transcript...")
    if _YT_LIB:
        transcript = get_transcript(video_id)
        plain = extract_plain_text(transcript) if transcript else ""
    else:
        transcript = _get_transcript(video_id)
        plain = _extract_plain_text(transcript)

    if not plain:
        print("  ⚠️  No transcript — skipping")
        return None
    print(f"  Words  : {len(plain.split())}")

    # 3. Chunk
    print("  ✂️  Chunking...")
    if _YT_LIB:
        chunks_text = chunk_text(plain)
    else:
        chunks_text = _chunk_text(plain)
    print(f"  Chunks : {len(chunks_text)}")

    # 4. Summary
    summary = ""
    if summarise:
        print("  🤖 Summarising (Gemini/Groq)...")
        summary = _summarise(plain)
        if summary:
            print(f"  Summary: {summary[:120]}...")

    # 5. Build output doc
    doc = {
        "metadata": meta,
        "summary": summary,
        "chunks": [
            {"text": c, "chunk_index": i, "video_id": video_id,
             "title": meta.get("title", ""), "url": url}
            for i, c in enumerate(chunks_text)
        ],
    }

    if dry_run:
        print("  🔍 Dry run — not writing")
        return doc

    with open(out_path, "w") as f:
        json.dump(doc, f, indent=2)
    print(f"  ✅ Saved → {out_path}")

    _update_index(video_id, meta, len(chunks_text))
    return doc


def _update_index(video_id: str, meta: dict, chunk_count: int):
    index_path = os.path.join(OUTPUT_DIR, "index.json")
    index = []
    if os.path.exists(index_path):
        with open(index_path) as f:
            index = json.load(f)
    # Remove old entry if exists
    index = [e for e in index if e.get("video_id") != video_id]
    index.append({
        "video_id": video_id,
        "title": meta.get("title", ""),
        "channel": meta.get("channel", ""),
        "url": meta.get("url", ""),
        "chunk_count": chunk_count,
    })
    with open(index_path, "w") as f:
        json.dump(index, f, indent=2)


# ── CLI ────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Ingest Riftbound YouTube videos into RAG")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--url", help="Single YouTube video URL")
    group.add_argument("--file", help="Text file with one URL per line")
    parser.add_argument("--dry-run", action="store_true", help="Don't write files")
    parser.add_argument("--no-summary", action="store_true", help="Skip LLM summarisation")
    args = parser.parse_args()

    urls = []
    if args.url:
        urls = [args.url]
    else:
        with open(args.file) as f:
            urls = [line.strip() for line in f if line.strip() and not line.startswith("#")]

    print(f"\nIngesting {len(urls)} video(s)...")
    ok, skipped, failed = 0, 0, 0
    for url in urls:
        try:
            result = ingest_video(url, dry_run=args.dry_run, summarise=not args.no_summary)
            if result is None:
                skipped += 1
            else:
                ok += 1
        except Exception as e:
            print(f"  ❌ ERROR: {e}")
            failed += 1

    print(f"\n{'='*50}")
    print(f"Done — {ok} ingested, {skipped} skipped, {failed} failed")
    index_path = os.path.join(OUTPUT_DIR, "index.json")
    if os.path.exists(index_path):
        with open(index_path) as f:
            idx = json.load(f)
        print(f"Total videos in index: {len(idx)}")
