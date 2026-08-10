"""
rules_context.py — Loads and indexes the official Riftbound rules reference
so agents can inject relevant rules snippets into prompts.

The rules_reference.md file is parsed into sections keyed by heading.
A keyword-based search returns the most relevant sections for a given query.
"""
import os
import re
from typing import List, Tuple
from collections import Counter

_RULES_PATH = os.path.join(os.path.dirname(__file__), "..", "..", "data", "rules_reference.md")

# ---------------------------------------------------------------------------
# Load + parse rules once at import time
# ---------------------------------------------------------------------------

def _load_sections() -> List[Tuple[str, str]]:
    """Return list of (heading, body_text) tuples from the markdown file."""
    sections: List[Tuple[str, str]] = []
    try:
        with open(os.path.abspath(_RULES_PATH), encoding="utf-8") as f:
            content = f.read()
        # Split on ## or ### headings
        parts = re.split(r"\n(#{2,3} .+)\n", content)
        # parts = [preamble, heading1, body1, heading2, body2, ...]
        i = 0
        while i < len(parts):
            chunk = parts[i].strip()
            if chunk.startswith("#"):
                heading = chunk.lstrip("#").strip()
                body = parts[i + 1].strip() if i + 1 < len(parts) else ""
                sections.append((heading, body))
                i += 2
            else:
                if chunk:
                    sections.append(("General", chunk))
                i += 1
    except Exception:
        pass
    return sections

_SECTIONS = _load_sections()


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def get_rules_context(query: str, top_k: int = 3) -> str:
    """
    Return the top_k most relevant rules sections for the query, formatted
    as a block ready to inject into an LLM prompt.
    """
    if not _SECTIONS:
        return ""

    q_tokens = Counter(query.lower().split())

    scored: List[Tuple[float, str, str]] = []
    for heading, body in _SECTIONS:
        combined = (heading + " " + body).lower()
        d_tokens = Counter(combined.split())
        score = sum((q_tokens & d_tokens).values())
        # Boost headings that directly match query words
        heading_tokens = Counter(heading.lower().split())
        score += sum((q_tokens & heading_tokens).values()) * 3
        if score > 0:
            scored.append((score, heading, body))

    scored.sort(key=lambda x: x[0], reverse=True)

    lines = ["RELEVANT RULES:"]
    for _, heading, body in scored[:top_k]:
        lines.append(f"\n### {heading}")
        # Truncate very long sections
        lines.append(body[:800] if len(body) > 800 else body)

    return "\n".join(lines)


def is_rules_question(query: str) -> bool:
    """Heuristic: does this look like a rules/mechanics question?"""
    rules_signals = (
        "how does",
        "when does",
        "is it legal",
        "ruling",
        "errata",
        "banned card",
        "hot fepr",
        "stack",
        "chain lock",
        "showdown",
        "deathknell",
        "legion",
        "ambush",
        "hunt trigger",
        "replacement effect",
        "triggered ability",
        "can i play",
        "can i use",
        "does this interact",
        "silver rule",
    )
    q = query.lower()
    return any(sig in q for sig in rules_signals)
