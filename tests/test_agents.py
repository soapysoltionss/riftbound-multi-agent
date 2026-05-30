from src.agents.orchestrator import run_agent_mesh


def test_routing_deck_building():
    res = run_agent_mesh("What cards should I add to my tempo deck?")
    assert res["routing"]["primary_intent"] == "DECK_BUILDING"


def test_routing_market():
    res = run_agent_mesh("Should I sell my Vex now based on market trends?")
    assert res["routing"]["primary_intent"] == "MARKET_ECONOMY"
