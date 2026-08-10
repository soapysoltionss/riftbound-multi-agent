import csv
import os
import re
from typing import Dict, Any, List

from src.schemas.pydantic_models import MarketplaceOutput
from src.utils.agent_runner import run_agent_with_schema
from src.database.retrieval import RetrievalService
from src.utils.meta_context import get_meta_context

_CARDS_CSV = os.path.join(os.path.dirname(__file__), "..", "..", "data", "cards_sample_full.csv")
_retrieval = RetrievalService()

# Rarity tiers → rough price/demand signals
_RARITY_DEMAND = {
    "Showcase": ("HIGH", "Alternate-art showcase variants command premium prices and hold value well."),
    "Epic":     ("HIGH", "Epic rarity cards are top-tier collectibles with strong long-term demand."),
    "Rare":     ("MEDIUM", "Rare cards have moderate liquidity; price depends on competitive play."),
    "Common":   ("LOW", "Common cards are widely available and typically low in value."),
}


def _load_matching_cards(query: str) -> List[Dict]:
    """Return rows from cards_sample_full.csv whose name appears in the query."""
    query_lower = query.lower()
    # Extract candidate words (3+ chars) to match against card names
    words = set(re.findall(r"[a-z]{3,}", query_lower))
    matches = []
    try:
        with open(_CARDS_CSV, newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                name_lower = row.get("name", "").lower()
                if any(w in name_lower for w in words):
                    matches.append(row)
    except FileNotFoundError:
        pass
    return matches


def _build_fallback(query: str, cards: List[Dict]) -> Dict[str, Any]:
    """Build a query-grounded market response from matched card rows."""
    if not cards:
        return {
            "action": "HOLD",
            "confidence_score": 0.40,
            "token_cost_efficiency": 0.50,
            "risk_factor": "UNKNOWN",
            "market_note": (
                f"No Riftbound cards matching '{query}' were found in the card database. "
                "Please check the card name and try again."
            ),
        }

    # Deduplicate by name+rarity
    seen = set()
    unique = []
    for c in cards:
        key = (c.get("name", ""), c.get("rarity", ""))
        if key not in seen:
            seen.add(key)
            unique.append(c)

    lines = []
    overall_action = "HOLD"
    overall_risk = "MEDIUM"

    for c in unique:
        name    = c.get("name", "Unknown")
        rarity  = c.get("rarity", "")
        set_    = c.get("set", "")
        card_id = c.get("card_id", "")
        _, _ = _RARITY_DEMAND.get(rarity, ("MEDIUM", ""))

        if rarity == "Showcase":
            action  = "HOLD"
            note    = f"{name} ({card_id}) is a Showcase variant — foil/alt-art premiums are resilient. Hold unless you need liquidity now."
        elif rarity == "Epic":
            action  = "HOLD"
            note    = f"{name} ({card_id}) is Epic rarity from {set_}. Strong collector demand; only sell if the card sees no competitive play."
        elif rarity == "Rare":
            action  = "SELL" if "sell" in query.lower() else "HOLD"
            note    = f"{name} ({card_id}) is Rare from {set_}. Foil copies sell best at peak meta relevance — time with tournament results."
        else:
            action  = "SELL"
            note    = f"{name} ({card_id}) is {rarity} — low collector demand; sell if you have excess copies."
            overall_risk = "LOW"

        lines.append(f"• [{action}] {note}")
        if action == "SELL":
            overall_action = "SELL"

    return {
        "action": overall_action,
        "confidence_score": 0.72,
        "token_cost_efficiency": 0.80,
        "risk_factor": overall_risk,
        "market_note": "\n".join(lines),
    }


def marketplace_agent(sanitized_query: str) -> Dict[str, Any]:
    card_context = _retrieval.get_card_context(sanitized_query, top_k=4)
    meta_context = get_meta_context(sanitized_query, top_n=3)

    prompt = f"""Riftbound TCG market expert.
CARDS: {card_context}
META: {meta_context}
Q: {sanitized_query}
Return JSON: action(BUY/SELL/HOLD), confidence_score(float), risk_factor(str), token_cost_efficiency(float), market_note(str)."""

    ok, data = run_agent_with_schema(prompt, MarketplaceOutput)
    if ok:
        return data

    # Ollama unavailable — fall back to card-data-grounded response
    matched_cards = _load_matching_cards(sanitized_query)
    return _build_fallback(sanitized_query, matched_cards)
