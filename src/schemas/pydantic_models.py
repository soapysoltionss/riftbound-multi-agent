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
