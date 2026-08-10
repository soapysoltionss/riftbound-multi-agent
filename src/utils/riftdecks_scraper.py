"""
riftdecks_scraper.py — Fetches and parses a deck list page from RiftDecks.

Returns a structured dict:
{
  "legend": str,
  "main_deck": [{"count": int, "name": str, "rarity": str, "colors": str}],
  "battlefields": [{"count": int, "name": str}],
  "runes": [{"count": int, "name": str}],
  "sideboard": [{"count": int, "name": str, "rarity": str}],
  "total_main": int,
  "player": str,
  "tournament": str,
  "deck_url": str,
}

Main deck = all sections EXCEPT legend, battlefields, sideboard, runes.
Runes are tracked separately (they are part of the 40-card main deck in Riftbound).
"""
import re
import json
import sqlite3
import os
import requests
from typing import Optional

_DB_PATH = os.path.join(os.path.dirname(__file__), "..", "..", "data", "riftdecks_tournaments.db")
_HEADERS  = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html",
    # Unpoly headers trick the server into rendering the full page content
    "X-Up-Target": "body",
    "X-Up-Version": "3.0.0",
    "Referer": "https://riftdecks.com/",
}
_TIMEOUT  = 15

# Sections that are NOT part of the 40-card main deck
_NON_MAIN = {"legend", "battlefields", "sideboard"}
# Sections included in the 40-card count
_MAIN_SECTIONS = {"champion", "unit", "gear", "spell", "rune"}


def _parse_deck_page(html: str) -> dict:
    """Parse the text decklist table from a RiftDecks page."""
    result: dict = {
        "legend": "",
        "main_deck": [],
        "battlefields": [],
        "runes": [],
        "sideboard": [],
        "total_main": 0,
        "player": "",
        "tournament": "",
        "deck_url": "",
    }

    # Extract player + tournament from the page header
    player_m = re.search(r"by\s+([A-Za-z0-9_\-]+)\s", html)
    if player_m:
        result["player"] = player_m.group(1)

    tourn_m = re.search(r"at\s+(.+?)\s+on\s+\d{4}-\d{2}-\d{2}", html)
    if tourn_m:
        result["tournament"] = tourn_m.group(1).strip()

    # Split into sections by the heading pattern: SECTION_NAME (count)
    section_blocks = re.split(r"\|\s+([A-Z][A-Z\s/]+)\s+\(\d+\)\s+\|", html)

    current_section = None
    for block in section_blocks:
        # Check if block is a section heading
        heading = block.strip().upper()
        if re.fullmatch(r"[A-Z][A-Z\s/]+", heading):
            current_section = heading.lower().replace(" ", "_")
            continue

        if current_section is None:
            continue

        # Parse card rows: | rarity | count  | Card Name | $price | colors |
        rows = re.findall(
            r"\|\s*(\w+)\s*\|\s*(\d+)\s*\|\s*([^|]+?)\s*\|\s*\$?[\d\.]+\s*\|\s*([^|]*?)\s*\|",
            block,
        )

        for rarity, count_str, name, colors in rows:
            count = int(count_str)
            name  = name.strip()
            card  = {"count": count, "name": name, "rarity": rarity.strip(), "colors": colors.strip()}

            if current_section == "legend":
                result["legend"] = name
            elif current_section == "battlefields":
                result["battlefields"].append({"count": count, "name": name})
            elif current_section == "sideboard":
                result["sideboard"].append(card)
            elif current_section == "rune":
                result["runes"].append(card)
                result["main_deck"].append(card)
            elif current_section in _MAIN_SECTIONS:
                result["main_deck"].append(card)

    result["total_main"] = sum(c["count"] for c in result["main_deck"])
    return result


def fetch_deck(deck_url: str) -> Optional[dict]:
    """Fetch a deck page from RiftDecks and return parsed deck dict. None on failure."""
    try:
        r = requests.get(deck_url, headers=_HEADERS, timeout=_TIMEOUT)
        r.raise_for_status()
        parsed = _parse_deck_page(r.text)
        parsed["deck_url"] = deck_url
        return parsed if parsed["legend"] or parsed["main_deck"] else None
    except Exception as e:
        print(f"[riftdecks_scraper] Failed to fetch {deck_url}: {e}")
        return None


def get_top_deck_for_legend(legend_fragment: str, meta: str = "Unleashed") -> Optional[dict]:
    """
    Return a parsed deck dict for the best tournament deck matching this legend + meta.

    Priority:
      1. deck_lists table in DB (pre-scraped offline)
      2. Live HTTP scrape of RiftDecks (may fail due to Cloudflare)
    """
    db_path = os.path.abspath(_DB_PATH)
    if not os.path.exists(db_path):
        return None

    conn = sqlite3.connect(db_path)

    # ── 1. Check pre-scraped deck_lists table ────────────────────────────
    try:
        row = conn.execute(
            """
            SELECT dl.deck_id, dl.deck_url, dl.legend, dl.player_name, dl.rank,
                   dl.main_deck, dl.battlefields, dl.runes, dl.sideboard, dl.total_main
            FROM deck_lists dl
            WHERE dl.meta = ?
              AND lower(dl.legend) LIKE ?
            ORDER BY rowid ASC
            LIMIT 1
            """,
            (meta, f"%{legend_fragment.lower()}%"),
        ).fetchone()
        if row:
            _, deck_url, legend, player, rank, \
                main_json, bf_json, runes_json, sb_json, total_main = row
            conn.close()
            print(f"[riftdecks_scraper] Using pre-scraped deck: {rank} by {player}")
            return {
                "legend":      legend,
                "main_deck":   json.loads(main_json or "[]"),
                "battlefields": json.loads(bf_json or "[]"),
                "runes":       json.loads(runes_json or "[]"),
                "sideboard":   json.loads(sb_json or "[]"),
                "total_main":  total_main or 0,
                "player":      player,
                "rank":        rank,
                "deck_url":    deck_url,
            }
    except Exception as e:
        print(f"[riftdecks_scraper] DB lookup error: {e}")

    # ── 2. Live HTTP fallback ────────────────────────────────────────────
    try:
        rows = conn.execute(
            """
            SELECT deck_url, player_name, rank, rank_num
            FROM standings
            WHERE meta = ?
              AND lower(legend) LIKE ?
              AND deck_url != ''
              AND deck_url IS NOT NULL
            ORDER BY rank_num ASC, id ASC
            LIMIT 5
            """,
            (meta, f"%{legend_fragment.lower()}%"),
        ).fetchall()
    except Exception as e:
        print(f"[riftdecks_scraper] standings query error: {e}")
        conn.close()
        return None
    conn.close()

    for deck_url, player, rank, _ in rows:
        print(f"[riftdecks_scraper] Trying live fetch: {rank} by {player} — {deck_url}")
        deck = fetch_deck(deck_url)
        if deck:
            deck["player"] = player
            deck["rank"]   = rank
            return deck

    return None


def format_deck_for_output(deck: dict) -> dict:
    """
    Convert a parsed deck dict into a format suitable for DeckOutput / agent response.

    Returns:
        legend (str), main_deck (list of "Nx Card Name"), battlefields (list of names),
        sideboard (list of "1x Card Name"), total_main (int)
    """
    def fmt(cards):
        return [f"{c['count']}x {c['name']}" for c in cards]

    # Separate runes from non-rune main deck for display
    non_rune = [c for c in deck["main_deck"] if "rune" not in c["name"].lower()]
    runes    = [c for c in deck["main_deck"] if "rune"     in c["name"].lower()]

    return {
        "legend":      deck.get("legend", ""),
        "main_deck":   fmt(non_rune) + fmt(runes),
        "battlefields": [c["name"] for c in deck.get("battlefields", [])],
        "sideboard":   fmt(deck.get("sideboard", [])),
        "total_main":  deck.get("total_main", 0),
        "player":      deck.get("player", ""),
        "rank":        deck.get("rank", ""),
        "tournament":  deck.get("tournament", ""),
        "deck_url":    deck.get("deck_url", ""),
    }
