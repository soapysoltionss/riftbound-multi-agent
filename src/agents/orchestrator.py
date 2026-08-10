from typing import Dict, Any
from src.schemas.pydantic_models import OrchestratorOutput
from src.agents.collectibility import collectibility_agent
from src.agents.deck_building import deck_building_agent
from src.agents.marketplace import marketplace_agent
from src.utils.query_rewrite import rewrite_query
from src.utils.rules_context import get_rules_context, is_rules_question
import json
from typing import TypedDict


class AgentState(TypedDict):
    user_query: str
    sanatized_query: str
    routing_targets: list
    agent_responses: dict
    current_agent: str


def _simple_route(prompt: str) -> Dict[str, Any]:
    # Heuristic router — ordered from most specific to least specific
    p = prompt.lower()

    # DECK_MATH: probability / statistics questions — check BEFORE deck_building
    math_keywords = (
        "probability", "hypergeometric", "binomial", "odds of drawing",
        "opening hand", "mulligan", "mana curve", "sample size",
        "win rate", "statistical", "statistically", "power analysis",
        "copies of", "draw it", "see it", "cumulative", "distribution",
        "best-of-3", "best of 3", "effective copies",
    )
    if any(w in p for w in math_keywords):
        return {"primary_intent": "DECK_BUILDING", "target_agents": ["deck_building_agent"], "sanatized_query": p}

    # GENERAL/RULES: explicit rules mechanics — check BEFORE market/deck
    rules_keywords = (
        "how does", "when does", "is it legal",
        "ruling", "errata", "banned card",
        "hot fepr", "chain lock", "showdown rule",
        "deathknell", "legion", "ambush",
        "replacement effect", "triggered ability",
        "does this interact", "silver rule",
    )
    if any(w in p for w in rules_keywords) or is_rules_question(p):
        return {"primary_intent": "GENERAL", "target_agents": ["general_agent"], "sanatized_query": p}

    # COLLECTIBILITY: strong signals — check BEFORE market/deck to avoid misroute
    strong_collectibility = ("foil", "scarce", "reprint", "collectib", "print run", "chasing")
    if any(w in p for w in strong_collectibility):
        return {"primary_intent": "COLLECTIBILITY", "target_agents": ["collectibility_agent"], "sanatized_query": p}

    # MARKET_ECONOMY: explicit buy/sell/price signals
    if any(w in p for w in ("sell", "buy", "market", "price", "trend", "expensive", "cheap", "singles")):
        return {"primary_intent": "MARKET_ECONOMY", "target_agents": ["marketplace_agent"], "sanatized_query": p}

    # DECK_BUILDING: deck construction, meta, legend/tier queries
    deck_keywords = (
        "deck", "build", "list", "synergy", "combo", "add to my",
        "legend", "tier", "meta", "best ", "top ", "wins", "tournament",
        "unleashed", "spiritforged", "origins", "control", "aggro", "tempo",
        "conversion", "breakdown", "metagame", "sets",
        "investment", "track record",
    )
    if any(w in p for w in deck_keywords):
        return {"primary_intent": "DECK_BUILDING", "target_agents": ["deck_building_agent"], "sanatized_query": p}

    # COLLECTIBILITY: hold/invest/scarce/foil/reprint signals
    if any(w in p for w in ("hold", "invest", "foil", "scarce", "worth", "reprint", "collectib", "chasing", "print run")):
        return {"primary_intent": "COLLECTIBILITY", "target_agents": ["collectibility_agent"], "sanatized_query": p}

    # GENERAL: factual questions about the game/scene (catch-all for info queries)
    general_keywords = (
        "how many", "how much", "events", "competitive scene", "overall",
        "what sets", "currently", "scene run", "total",
    )
    if any(w in p for w in general_keywords):
        return {"primary_intent": "GENERAL", "target_agents": ["general_agent"], "sanatized_query": p}

    # Default to COLLECTIBILITY
    return {"primary_intent": "COLLECTIBILITY", "target_agents": ["collectibility_agent"], "sanatized_query": p}


def _validate_orchestrator_output(raw: Dict[str, Any]) -> Dict[str, Any]:
    # Validate and coerce using Pydantic OrchestratorOutput where possible.
    try:
        parsed = OrchestratorOutput(**raw)
        return parsed.model_dump()
    except Exception:
        # If validation fails, attempt minimal fallback: force MULTI_DOMAIN and empty agents
        return {"primary_intent": "MULTI_DOMAIN", "target_agents": [], "sanatized_query": raw.get("sanatized_query", "")}


def run_agent_mesh(prompt: str) -> Dict[str, Any]:
    # Query rewrite step to reduce token cost and sanitize the input
    sanitized, summary = rewrite_query(prompt)

    # Routing decision (could call master LLM here; fallback to heuristic)
    routing = _simple_route(sanitized)

    # Ensure routing obeys Orchestrator schema
    routing = _validate_orchestrator_output(routing)

    results = {}
    for t in routing["target_agents"]:
        if t == "collectibility_agent":
            results["collectibility_agent"] = collectibility_agent(routing["sanatized_query"])
        if t == "deck_building_agent":
            results["deck_building_agent"] = deck_building_agent(routing["sanatized_query"])
        if t == "marketplace_agent":
            results["marketplace_agent"] = marketplace_agent(routing["sanatized_query"])
        if t == "general_agent":
            rules_text = get_rules_context(routing["sanatized_query"], top_k=4)
            results["general_agent"] = {"rules_context": rules_text}

    return {"routing": routing, "agent_responses": results, "summary": summary}


# Optional LangGraph wiring: compile a small graph if langgraph is available
try:
    from langgraph.graph import StateGraph, END

    workflow = StateGraph(AgentState)

    def orchestrator_node(state: AgentState) -> dict:
        # Use the same run_agent_mesh for now as a node
        res = run_agent_mesh(state["user_query"])
        return {"agent_responses": res.get("agent_responses", {}), "routing_targets": res.get("routing", {}).get("target_agents", [])}

    def route_next_agent(state: AgentState) -> str:
        targets = state.get("routing_targets", [])
        if not targets:
            return END
        next_step = targets.pop(0)
        return next_step

    workflow.add_node("orchestrator", orchestrator_node)
    workflow.set_entry_point("orchestrator")
    workflow.add_conditional_edges(
        "orchestrator",
        route_next_agent,
        {END: END}
    )

    riftbound_agent_mesh_graph = workflow.compile()
except Exception:
    riftbound_agent_mesh_graph = None
