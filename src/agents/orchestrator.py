from typing import Dict, Any
from src.schemas.pydantic_models import OrchestratorOutput
from src.agents.collectibility import collectibility_agent
from src.agents.deck_building import deck_building_agent
from src.agents.marketplace import marketplace_agent

try:
    from langgraph.graph import StateGraph, END
except Exception:
    StateGraph = None
    END = "END"


def _simple_route(prompt: str) -> Dict[str, Any]:
    # Very small heuristic router for offline unit tests
    p = prompt.lower()
    if "sell" in p or "market" in p or "price" in p:
        return {"primary_intent": "MARKET_ECONOMY", "target_agents": ["marketplace_agent"], "sanatized_query": p}
    if "deck" in p or "win" in p or "synergy" in p:
        return {"primary_intent": "DECK_BUILDING", "target_agents": ["deck_building_agent"], "sanatized_query": p}
    return {"primary_intent": "COLLECTIBILITY", "target_agents": ["collectibility_agent"], "sanatized_query": p}


def run_agent_mesh(prompt: str) -> Dict[str, Any]:
    # Orchestrator decides which agents to call and merges results
    routing = _simple_route(prompt)
    results = {}
    for t in routing["target_agents"]:
        if t == "collectibility_agent":
            results["collectibility_agent"] = collectibility_agent(routing["sanatized_query"])
        if t == "deck_building_agent":
            results["deck_building_agent"] = deck_building_agent(routing["sanatized_query"])
        if t == "marketplace_agent":
            results["marketplace_agent"] = marketplace_agent(routing["sanatized_query"])

    return {"routing": routing, "agent_responses": results}
