"""
youtube_context.py — BM25 retrieval over ingested YouTube video transcripts.

Reads all JSON files from data/youtube_content/ at import time and indexes
every chunk. Agents call get_youtube_context(query) to inject relevant
video transcript snippets into their prompts.
"""
import os
import json
from typing import List, Tuple
from collections import Counter

_CONTENT_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "data", "youtube_content")


# ── Load all chunks at import time ────────────────────────────────────────

def _load_chunks() -> List[dict]:
    """Return all chunks from every ingested video JSON file."""
    chunks = []
    content_dir = os.path.abspath(_CONTENT_DIR)
    if not os.path.isdir(content_dir):
        return chunks
    for fname in os.listdir(content_dir):
        if fname == "index.json" or not fname.endswith(".json"):
            continue
        fpath = os.path.join(content_dir, fname)
        try:
            with open(fpath, encoding="utf-8") as f:
                doc = json.load(f)
            meta = doc.get("metadata", {})
            # Include the summary as a synthetic first chunk
            summary = doc.get("summary", "")
            if summary:
                chunks.append({
                    "text": summary,
                    "chunk_index": -1,
                    "video_id": meta.get("video_id", fname[:-5]),
                    "title": meta.get("title", ""),
                    "url": meta.get("url", ""),
                    "is_summary": True,
                })
            for chunk in doc.get("chunks", []):
                chunks.append({**chunk, "is_summary": False})
        except Exception:
            pass
    return chunks


_CHUNKS = _load_chunks()


# ── BM25-style scoring ────────────────────────────────────────────────────

def get_youtube_context(query: str, top_k: int = 3) -> str:
    """
    Return the top_k most relevant YouTube transcript chunks for the query,
    formatted as a block ready to inject into an LLM prompt.
    Returns empty string if no videos have been ingested yet.
    """
    if not _CHUNKS:
        return ""

    q_tokens = Counter(query.lower().split())

    scored: List[Tuple[float, dict]] = []
    for chunk in _CHUNKS:
        text = chunk.get("text", "")
        d_tokens = Counter(text.lower().split())
        score = sum((q_tokens & d_tokens).values())
        # Boost summaries 2×
        if chunk.get("is_summary"):
            score *= 2
        if score > 0:
            scored.append((score, chunk))

    scored.sort(key=lambda x: x[0], reverse=True)

    if not scored:
        return ""

    seen_videos = set()
    lines = ["RELEVANT YOUTUBE CONTENT:"]
    added = 0
    for _, chunk in scored:
        if added >= top_k:
            break
        vid = chunk.get("video_id", "")
        title = chunk.get("title", "Unknown video")
        url = chunk.get("url", "")
        text = chunk.get("text", "")
        label = "📋 Summary" if chunk.get("is_summary") else f"Chunk {chunk.get('chunk_index', '?')}"

        header = f"\n[{title}] {label}"
        if url and vid not in seen_videos:
            header += f" — {url}"
            seen_videos.add(vid)

        lines.append(header)
        lines.append((text[:600] + "…") if len(text) > 600 else text)
        added += 1

    return "\n".join(lines)


def youtube_videos_loaded() -> int:
    """Return the number of unique videos currently indexed."""
    return len({c["video_id"] for c in _CHUNKS})
