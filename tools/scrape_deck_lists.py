"""
scrape_deck_lists.py
~~~~~~~~~~~~~~~~~~~~
Scrapes individual deck list pages from RiftDecks and stores them in the
deck_lists table of riftdecks_tournaments.db.

Run this OFFLINE (before starting the agent server) to populate deck lists.
The agent will then query the DB rather than making live HTTP calls.

Usage:
    # Scrape top 20 Irelia Unleashed decks
    .venv/bin/python tools/scrape_deck_lists.py --legend irelia --meta Unleashed --limit 20

    # Scrape all legends, top 5 per legend per meta
    .venv/bin/python tools/scrape_deck_lists.py --all --limit 5

    # Force re-scrape (ignore already scraped)
    .venv/bin/python tools/scrape_deck_lists.py --legend irelia --force
"""
import argparse
import json
import os
import re
import sqlite3
import sys
import time
from datetime import datetime
from typing import Optional

import requests
from bs4 import BeautifulSoup

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(ROOT, "data", "riftdecks_tournaments.db")
BASE_URL = "https://riftdecks.com"

SESSION_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": "https://riftdecks.com/",
}

# Unpoly header causes Cloudflare to serve rendered content
UNPOLY_HEADERS = {**SESSION_HEADERS, "X-Up-Target": "body", "X-Up-Version": "3.0.0"}


def _make_session() -> requests.Session:
    """Create a session that visits the homepage first to get cookies."""
    s = requests.Session()
    s.headers.update(SESSION_HEADERS)
    try:
        s.get(BASE_URL, timeout=15)  # get initial cookies
        time.sleep(1)
    except Exception:
        pass
    return s


_NON_MAIN   = {"legend", "battlefields", "sideboard"}
_MAIN_SECTS = {"champion", "unit", "gear", "spell", "rune"}


def _parse_deck_html(html: str) -> Optional[dict]:
    """Parse card tables from a RiftDecks deck page."""
    soup = BeautifulSoup(html, "html.parser")

    result = {
        "legend": "", "main_deck": [], "battlefields": [],
        "runes": [], "sideboard": [], "total_main": 0,
    }

    # Section headings appear in <th> spanning a full row
    tables = soup.find_all("table")
    if not tables:
        return None

    current_section = None
    for table in tables:
        for row in table.find_all("tr"):
            cells = row.find_all(["td", "th"])
            if not cells:
                continue

            # Check for section heading row (single merged cell with section name)
            if len(cells) == 1 or (cells[0].get("colspan")):
                text = cells[0].get_text(strip=True).upper()
                m = re.match(r"([A-Z][A-Z\s/]+?)\s*\(\d+\)", text)
                if m:
                    current_section = m.group(1).strip().lower().replace(" ", "_")
                    continue

            if current_section is None:
                continue

            # Skip rows with too few cells (headers, dividers)
            if len(cells) < 3:
                continue

            # Row format: rarity | count | name | price | colors
            try:
                rarity = cells[0].get_text(strip=True).lower()
                count  = int(cells[1].get_text(strip=True))
                name   = cells[2].get_text(strip=True)
                colors = cells[4].get_text(strip=True) if len(cells) > 4 else ""
            except (ValueError, IndexError):
                continue

            card = {"count": count, "name": name, "rarity": rarity, "colors": colors}

            if current_section == "legend":
                result["legend"] = name
            elif current_section == "battlefields":
                result["battlefields"].append(card)
            elif current_section == "sideboard":
                result["sideboard"].append(card)
            elif current_section == "rune":
                result["runes"].append(card)
                result["main_deck"].append(card)
            elif current_section in _MAIN_SECTS:
                result["main_deck"].append(card)

    result["total_main"] = sum(c["count"] for c in result["main_deck"])
    return result if (result["legend"] or result["main_deck"]) else None


def scrape_deck(deck_url: str, session: requests.Session) -> Optional[dict]:
    """Fetch and parse a single deck page. Returns None on failure."""
    for attempt in range(3):
        try:
            r = session.get(deck_url, headers=UNPOLY_HEADERS, timeout=20)
            if r.status_code == 403:
                time.sleep(3 * (attempt + 1))
                continue
            r.raise_for_status()
            parsed = _parse_deck_html(r.text)
            if parsed:
                return parsed
            # Fallback: try regex-based parse (some pages have different structure)
            print(f"  ⚠️  BeautifulSoup parse failed for {deck_url}, page length: {len(r.text)}")
            return None
        except Exception as e:
            print(f"  ❌ Attempt {attempt+1} failed: {e}")
            time.sleep(2 * (attempt + 1))
    return None


def save_deck(conn: sqlite3.Connection, deck_id: str, deck_url: str, legend: str,
              meta: str, player: str, rank: str, tournament: str, parsed: dict):
    """Upsert a parsed deck into the deck_lists table."""
    conn.execute(
        """
        INSERT OR REPLACE INTO deck_lists
          (deck_id, deck_url, legend, meta, player_name, rank, tournament,
           main_deck, battlefields, runes, sideboard, total_main, scraped_at)
        VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)
        """,
        (
            deck_id, deck_url, legend, meta, player, rank, tournament,
            json.dumps(parsed["main_deck"]),
            json.dumps(parsed["battlefields"]),
            json.dumps(parsed["runes"]),
            json.dumps(parsed["sideboard"]),
            parsed["total_main"],
            datetime.utcnow().isoformat(),
        ),
    )
    conn.commit()


def get_pending_decks(conn: sqlite3.Connection, legend_frag: str,
                      meta: str, limit: int, force: bool) -> list:
    """Return standings rows that have deck URLs and haven't been scraped yet."""
    already = set()
    if not force:
        already = {r[0] for r in conn.execute("SELECT deck_id FROM deck_lists").fetchall()}

    rows = conn.execute(
        """
        SELECT s.deck_id, s.deck_url, s.legend, s.meta, s.player_name, s.rank,
               t.name as tournament
        FROM standings s
        JOIN tournaments t ON s.tournament_slug = t.slug
        WHERE s.meta = ?
          AND lower(s.legend) LIKE ?
          AND s.deck_url != ''
          AND s.deck_id != ''
        ORDER BY s.rank_num ASC
        LIMIT ?
        """,
        (meta, f"%{legend_frag.lower()}%", limit * 3),  # over-fetch to allow skipping
    ).fetchall()

    pending = []
    for r in rows:
        if len(pending) >= limit:
            break
        deck_id = r[0]
        if deck_id not in already:
            pending.append(r)
    return pending


def scrape_legend(legend_frag: str, meta: str, limit: int, force: bool):
    conn = sqlite3.connect(DB_PATH)
    session = _make_session()

    pending = get_pending_decks(conn, legend_frag, meta, limit, force)
    print(f"\nScraping {len(pending)} {legend_frag} decks from {meta}...")

    ok = skipped = failed = 0
    for deck_id, deck_url, legend, deck_meta, player, rank, tournament in pending:
        print(f"  [{rank}] {player} — {deck_url}")
        parsed = scrape_deck(deck_url, session)
        if parsed:
            save_deck(conn, deck_id, deck_url, legend, deck_meta, player, rank, tournament, parsed)
            print(f"    ✅ {parsed['total_main']} main cards | {len(parsed['battlefields'])} BFs | {len(parsed['sideboard'])} SB")
            ok += 1
        else:
            print("    ❌ Failed")
            failed += 1
        time.sleep(2)  # be polite

    print(f"\nDone: {ok} scraped, {skipped} skipped, {failed} failed")
    total = conn.execute("SELECT COUNT(*) FROM deck_lists").fetchone()[0]
    print(f"Total deck lists in DB: {total}")
    conn.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Scrape RiftDecks deck lists into DB")
    parser.add_argument("--legend", default="irelia", help="Legend name fragment to scrape")
    parser.add_argument("--meta",   default="Unleashed", help="Meta name (Unleashed/Spiritforged/Origins)")
    parser.add_argument("--limit",  type=int, default=10, help="Max decks to scrape per legend")
    parser.add_argument("--all",    action="store_true", help="Scrape all legends")
    parser.add_argument("--force",  action="store_true", help="Re-scrape already-stored decks")
    args = parser.parse_args()

    ALL_LEGENDS = [
        "irelia", "draven", "kai'sa", "annie", "master yi", "viktor",
        "miss fortune", "leblanc", "diana", "ezreal", "azir", "ahri",
        "jinx", "sett", "nami", "sivir", "urgot", "jayce", "caitlyn",
    ]

    if args.all:
        for leg in ALL_LEGENDS:
            scrape_legend(leg, args.meta, args.limit, args.force)
    else:
        scrape_legend(args.legend, args.meta, args.limit, args.force)
