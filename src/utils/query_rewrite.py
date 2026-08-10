import re
from typing import Tuple

# Filler words / greetings to strip from the front of queries
_STRIP_PREFIXES = re.compile(
    r"^(hi|hello|hey|ok|okay|so|well|um|uh|can you|could you|please|thanks)[,\s]*",
    re.IGNORECASE,
)

# Riftbound card type synonyms → canonical names for better BM25 matching
_TYPE_SYNONYMS = {
    r"\baction spell\b":   "Spell Action",
    r"\breaction spell\b": "Spell Reaction",
    r"\bspell\b":          "Spell",
    r"\bitem\b":           "Gear",
    r"\bequipment\b":      "Gear",
    r"\bweapon\b":         "Gear",
    r"\barmor\b":          "Gear",
    r"\bunit\b":           "Unit",
    r"\bcreature\b":       "Unit",
    r"\bminion\b":         "Unit",
    r"\brune\b":           "Rune",
}


def rewrite_query(prompt: str) -> Tuple[str, str]:
    """
    Returns (sanitized_query, short_summary).
    - Strips greetings and filler words
    - Normalises Riftbound card-type synonyms for better retrieval
    - Lowercases for consistent matching
    """
    s = prompt.strip()
    # Strip leading greetings
    s = _STRIP_PREFIXES.sub("", s).strip()
    # Normalise card-type synonyms
    s_lower = s.lower()
    for pattern, replacement in _TYPE_SYNONYMS.items():
        s_lower = re.sub(pattern, replacement, s_lower, flags=re.IGNORECASE)
    sanitized = " ".join(s_lower.split())
    summary   = sanitized if len(sanitized) < 200 else sanitized[:197] + "..."
    return sanitized, summary

