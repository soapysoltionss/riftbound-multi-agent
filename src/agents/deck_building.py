from typing import Dict, Any, List, Optional
from src.schemas.pydantic_models import DeckOutput
from src.utils.agent_runner import run_agent_with_schema
from src.database.retrieval import RetrievalService
from src.utils.meta_context import get_meta_context
from src.utils.rules_context import get_rules_context, is_rules_question
from src.utils.youtube_context import get_youtube_context, youtube_videos_loaded
from src.utils.riftdecks_scraper import get_top_deck_for_legend, format_deck_for_output

_retrieval = RetrievalService()

_DECK_RULES = """RIFTBOUND STANDARD DECK RULES:
1 Legend | 40-card main deck (max 3 copies per non-legend card) | 3 Battlefields | 8 Sideboard cards.
Rune identity: cards must match the legend's rune colors (rainbow cards fit any deck).
Runes count toward the 40. Battlefields, legend, and sideboard do NOT count toward 40."""

# Known legend name fragments for query detection
_LEGEND_FRAGS = [
    "irelia", "draven", "kai'sa", "kaisa", "annie", "master yi", "viktor",
    "miss fortune", "leblanc", "diana", "ezreal", "azir", "ahri", "jinx",
    "sett", "nami", "sivir", "urgot", "jayce", "vi", "caitlyn", "vex",
    "ekko", "kennen", "teemo", "garen", "lux", "jax", "rengar",
]


def _detect_legend_frag(query: str) -> Optional[str]:
    """Return the first legend name fragment found in the query."""
    q = query.lower()
    for frag in _LEGEND_FRAGS:
        if frag in q:
            return frag
    return None


def _detect_legend_in_query(query: str) -> Optional[Dict]:
    frag = _detect_legend_frag(query)
    if frag:
        return _retrieval.find_legend(frag)
    return None


def _detect_meta_in_query(query: str) -> Optional[str]:
    q = query.lower()
    if "unleashed" in q:
        return "Unleashed"
    if "spiritforged" in q:
        return "Spiritforged"
    if "origins" in q:
        return "Origins"
    return None


def _format_pool_for_prompt(pool_data: Dict) -> str:
    pool   = pool_data["deck_pool"]
    bfs    = pool_data["battlefields"]
    colors = pool_data["legend_colors"]
    lines  = []

    color_str = ",".join(sorted(colors)) if colors else "rainbow"
    lines.append(f"Rune identity: {color_str}")

    bf_parts = [f"{bf.get('name','?')}({(bf.get('ability') or '')[:60]})" for bf in bfs[:5]]
    lines.append("BF: " + " | ".join(bf_parts))

    for bucket, cards in pool.items():
        if not cards:
            continue
        lines.append(f"{bucket}:")
        for c in cards[:6]:
            name     = c.get("name", "?")
            card_id  = c.get("card_id", "")
            kw       = (c.get("keywords", "") or "").replace(" ", "")[:20]
            ability  = (c.get("ability") or "")[:50].replace("\n", " ")
            runes    = c.get("rune_colors") or set()
            rune_str = ",".join(sorted(runes)) if runes else "any"
            lines.append(f"  {name}({card_id})[{rune_str}]{' kw:'+kw if kw else ''} {ability}")

    return "\n".join(lines)


def _build_real_deck_response(scraped: dict, meta_context: str, query: str) -> Dict[str, Any]:
    """Build the agent response from a real scraped RiftDecks deck + LLM analysis."""
    fmt    = format_deck_for_output(scraped)
    legend = fmt["legend"]

    # Build a compact representation for the LLM to analyse
    main_preview = "\n".join(fmt["main_deck"][:20])
    bf_str       = ", ".join(fmt["battlefields"])
    sb_str       = ", ".join(fmt["sideboard"])

    rules_section = ""
    if is_rules_question(query):
        rt = get_rules_context(query, top_k=2)
        if rt:
            rules_section = f"\nRULES:\n{rt}\n"

    yt_section = ""
    if youtube_videos_loaded() > 0:
        yt = get_youtube_context(query, top_k=1)
        if yt:
            yt_section = f"\nYT INSIGHTS:\n{yt}\n"

    prompt = f"""Riftbound TCG analyst. Analyse this real tournament deck.
{rules_section}{yt_section}
LEGEND: {legend}
MAIN DECK ({fmt['total_main']} cards): {main_preview}...
BATTLEFIELDS: {bf_str}
SIDEBOARD: {sb_str}
META: {meta_context}
Q: {query}

Provide: synergy_score(float 0-10), weakness_analysis(str), tactical_guide(str — gameplan, key combos, sideboard usage).
Return JSON with those 3 fields only.

IMPORTANT: Respond with raw JSON only. No markdown, no code fences, no explanation."""

    ok, analysis = run_agent_with_schema(prompt, DeckOutput)

    return {
        # Real deck structure
        "legend":       legend,
        "main_deck":    fmt["main_deck"],
        "battlefields": fmt["battlefields"],
        "sideboard":    fmt["sideboard"],
        "total_main":   fmt["total_main"],
        # LLM analysis (or sensible defaults)
        "synergy_score":    analysis.get("synergy_score", 8.0) if ok else 8.0,
        "weakness_analysis": analysis.get("weakness_analysis", "") if ok else "",
        "tactical_guide":   analysis.get("tactical_guide", "") if ok else "",
        # Attribution
        "source_deck_url": fmt["deck_url"],
        "source_player":   fmt["player"],
        "source_rank":     fmt.get("rank", ""),
        # Backward compat
        "recommended_additions": fmt["main_deck"],
    }


def _build_fallback(legend_meta: Optional[Dict], pool_data: Dict, meta_context: str) -> Dict[str, Any]:
    pool   = pool_data["deck_pool"]
    bfs    = pool_data["battlefields"]
    colors = pool_data["legend_colors"]

    deck: List[str] = []
    targets = {"Unit": 18, "Spell (Action)": 8, "Spell (Reaction)": 6, "Gear": 6, "Rune": 2}
    for bucket, count in targets.items():
        for c in pool.get(bucket, [])[:count]:
            name = c.get("name", "")
            if name:
                deck.append(f"1x {name}")

    bf_names   = [bf.get("name", "") for bf in bfs[:3]]
    color_str  = ", ".join(sorted(colors)) if colors else "rainbow (any)"
    legend_name = legend_meta.get("name", "Unknown") if legend_meta else "Kai'sa"

    return {
        "legend":       legend_name,
        "main_deck":    deck[:40],
        "battlefields": bf_names,
        "sideboard":    [],
        "recommended_additions": deck[:40],
        "synergy_score": 6.0,
        "weakness_analysis": f"Hard removal and reaction spells counter this {color_str} build.",
        "tactical_guide": f"LEGEND: {legend_name} | Runes: {color_str} | BFs: {', '.join(bf_names)}",
    }


def deck_building_agent(sanitized_query: str) -> Dict[str, Any]:
    legend_frag = _detect_legend_frag(sanitized_query)
    legend_meta = _detect_legend_in_query(sanitized_query)
    meta_name   = _detect_meta_in_query(sanitized_query)

    if not legend_meta:
        legend_meta = _retrieval.get_top_tournament_legend(meta_name)

    meta_context = get_meta_context(sanitized_query, top_n=3)

    # ── Step 1: try to fetch a real tournament deck ───────────────────────
    if legend_frag:
        scraped = get_top_deck_for_legend(legend_frag, meta=meta_name or "Unleashed")
        if scraped and scraped.get("main_deck"):
            print(f"[deck_building] Using real deck: {scraped.get('rank','?')} by {scraped.get('player','?')}")
            return _build_real_deck_response(scraped, meta_context, sanitized_query)

    # ── Step 2: LLM-generated deck from card pool ─────────────────────────
    pool_data = _retrieval.get_deck_pool(sanitized_query, legend_meta=legend_meta)
    pool_text = _format_pool_for_prompt(pool_data)

    legend_name    = legend_meta.get("name", "Unknown") if legend_meta else "best meta legend"
    legend_ability = (legend_meta.get("ability") or "")[:150] if legend_meta else ""

    rules_section = ""
    if is_rules_question(sanitized_query):
        rt = get_rules_context(sanitized_query, top_k=3)
        if rt:
            rules_section = f"\nRULES:\n{rt}\n"

    yt_section = ""
    if youtube_videos_loaded() > 0:
        yt = get_youtube_context(sanitized_query, top_k=2)
        if yt:
            yt_section = f"\nYT:\n{yt}\n"

    prompt = f"""Riftbound TCG deck expert. {_DECK_RULES}
{rules_section}{yt_section}
LEGEND: {legend_name} | Ability: {legend_ability}

CARD POOL:
{pool_text}

META: {meta_context}

Q: {sanitized_query}

Build a legal deck. Return JSON:
legend(str), main_deck(list of "Nx Card Name", exactly 40 cards total),
battlefields(list of 3 names), sideboard(list of 8 "1x Card Name"),
synergy_score(float), weakness_analysis(str), tactical_guide(str)."""

    ok, data = run_agent_with_schema(prompt, DeckOutput)
    if ok:
        # Ensure backward compat field
        if "recommended_additions" not in data or not data["recommended_additions"]:
            data["recommended_additions"] = data.get("main_deck", [])
        return data

    return _build_fallback(legend_meta, pool_data, meta_context)

