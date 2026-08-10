from pydantic import BaseModel, Field
from typing import List, Literal, Optional


class OrchestratorOutput(BaseModel):
    primary_intent: Literal["DECK_BUILDING", "COLLECTIBILITY", "MARKET_ECONOMY", "MULTI_DOMAIN"] = Field(
        description="The primary domain intent inferred from the user query."
    )
    target_agents: List[Literal["collectibility_agent", "deck_building_agent", "marketplace_agent"]]
    sanatized_query: str = Field(description="The user's query rewritten to maximize Vector DB retrieval.")


class MarketplaceOutput(BaseModel):
    action: Literal["BUY", "SELL", "HOLD"]
    confidence_score: float
    risk_factor: str
    token_cost_efficiency: Optional[float] = None
    market_note: Optional[str] = None


class CollectibilityOutput(BaseModel):
    card_id: str
    rarity_tier: str
    scarcity_score: float
    historical_volatility: float
    evaluation_summary: str


class DeckOutput(BaseModel):
    # Core deck structure (standard legal)
    legend: Optional[str] = None                     # 1 legend
    main_deck: Optional[List[str]] = None            # 40 cards with "Nx Name" format
    battlefields: Optional[List[str]] = None         # exactly 3
    sideboard: Optional[List[str]] = None            # exactly 8
    # LLM analysis fields
    recommended_additions: List[str] = Field(default_factory=list)   # backward compat
    synergy_score: float = 0.0
    weakness_analysis: str = ""
    tactical_guide: str = ""
    # Source attribution
    source_deck_url: Optional[str] = None
    source_player: Optional[str] = None
    source_rank: Optional[str] = None
