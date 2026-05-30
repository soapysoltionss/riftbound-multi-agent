from typing import Dict, Any


def collectibility_agent(sanitized_query: str) -> Dict[str, Any]:
    # Placeholder deterministic logic: returns UNKNOWN_ASSET for unknown
    if "unknown" in sanitized_query:
        return {"code": "UNKNOWN_ASSET"}
    return {"card_id": "vex-foil-001", "rarity_tier": "RARE", "scarcity_score": 0.78, "historical_volatility": 0.12, "evaluation_summary": "Stable demand"}
