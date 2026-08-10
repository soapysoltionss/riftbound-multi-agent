#!/usr/bin/env python3
"""
scrape_riftdecks.py
~~~~~~~~~~~~~~~~~~~
Scrapes tournament results and deck standings from riftdecks.com.

Collects:
  - All tournaments (name, date, store, URL, deck count)
  - All standings per tournament (rank, legend, player, archetype, price, deck_url)
  - Legend/archetype meta share per tournament

Outputs:
  data/riftdecks_tournaments.db  — SQLite with 3 tables
  data/riftdecks_tournaments.csv — flat tournament list
  data/riftdecks_standings.csv   — flat standings (one row per player per tournament)

Usage:
    .venv/bin/python tools/scrape_riftdecks.py
    .venv/bin/python tools/scrape_riftdecks.py --max-pages 5   # test run
    .venv/bin/python tools/scrape_riftdecks.py --start-page 20 # resume
"""

import argparse
import csv
import os
import re
import sqlite3
import time
from typing import Optional

import requests
from bs4 import BeautifulSoup

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
BASE_URL = "https://riftdecks.com"
TOURNAMENTS_PATH = "/riftbound-tournaments"

SESSION_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": "https://riftdecks.com/",
}

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "data")
DB_PATH = os.path.join(DATA_DIR, "riftdecks_tournaments.db")
TOURNAMENTS_CSV = os.path.join(DATA_DIR, "riftdecks_tournaments.csv")
STANDINGS_CSV = os.path.join(DATA_DIR, "riftdecks_standings.csv")

# ---------------------------------------------------------------------------
# DB schema
# ---------------------------------------------------------------------------
SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS tournaments (
    tournament_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    slug            TEXT UNIQUE,
    name            TEXT,
    store           TEXT,
    date            TEXT,
    url             TEXT,
    player_count    INTEGER,
    scraped_at      TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS standings (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    tournament_slug TEXT,
    rank            TEXT,
    rank_num        INTEGER,
    legend          TEXT,
    player_name     TEXT,
    meta            TEXT,
    archetype       TEXT,
    price_usd       TEXT,
    spiciness_pct   TEXT,
    deck_url        TEXT,
    deck_slug       TEXT,
    deck_id         TEXT,
    FOREIGN KEY (tournament_slug) REFERENCES tournaments(slug)
);

CREATE TABLE IF NOT EXISTS legend_meta (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    tournament_slug TEXT,
    legend          TEXT,
    deck_count      INTEGER,
    share_pct       TEXT,
    avg_price       TEXT
);

CREATE INDEX IF NOT EXISTS idx_standings_tournament ON standings(tournament_slug);
CREATE INDEX IF NOT EXISTS idx_standings_legend     ON standings(legend);
CREATE INDEX IF NOT EXISTS idx_legend_meta_tourney  ON legend_meta(tournament_slug);
"""


def init_db(conn: sqlite3.Connection):
    conn.executescript(SCHEMA_SQL)
    conn.commit()


# ---------------------------------------------------------------------------
# Parsing helpers
# ---------------------------------------------------------------------------

def parse_rank_num(rank_str: str) -> int:
    """'1st' → 1, '12th' → 12"""
    m = re.match(r"(\d+)", rank_str or "")
    return int(m.group(1)) if m else 0


def parse_deck_id(url: str) -> tuple[str, str]:
    """'/riftbound-metagame/deck-some-name-12345' → ('some-name-12345', '12345')"""
    if not url:
        return ("", "")
    m = re.search(r"/deck-(.+?)-(\d+)$", url)
    if m:
        return (m.group(0).lstrip("/"), m.group(2))
    return (url.split("/")[-1], "")


def parse_tournament_page(html: str, tournament_url: str) -> dict:
    """
    Returns {
        'name': str, 'store': str, 'date': str,
        'standings': [...], 'legend_meta': [...]
    }
    """
    soup = BeautifulSoup(html, "html.parser")

    # Title: "Tournament Name @ Store Name"
    h1 = soup.find("h1")
    raw_title = h1.get_text(strip=True) if h1 else ""
    # Strip trailing " Riftbound Top Decks"
    raw_title = re.sub(r"\s*Riftbound Top Decks$", "", raw_title, flags=re.IGNORECASE).strip()

    if " @ " in raw_title:
        name, store = raw_title.split(" @ ", 1)
    else:
        name, store = raw_title, ""

    # Date from meta description or JSON-LD
    date = ""
    date_match = re.search(r'"startDate"\s*:\s*"([^"]+)"', html)
    if not date_match:
        date_match = re.search(r'took place on (\d{4}-\d{2}-\d{2})', html)
    if date_match:
        date = date_match.group(1)

    tables = soup.find_all("table")
    standings = []
    legend_meta_rows = []

    # Table 0 is the desktop standings table — has clean individual cells + links
    if tables:
        for row in tables[0].find_all("tr")[1:]:  # skip header
            cells = [td.get_text(strip=True) for td in row.find_all("td")]
            if len(cells) < 3:
                continue
            links_in_row = [a["href"] for a in row.find_all("a", href=True)]
            deck_url = links_in_row[0] if links_in_row else ""
            if deck_url and not deck_url.startswith("http"):
                deck_url = BASE_URL + deck_url

            # cells: [rank, legend_img, "Name\nby Player", "MetaArchetype", legend_name?, price, spiciness, action]
            rank = cells[0]
            # Name + player are merged in cell[2]: "Deck Nameby PlayerName"
            name_cell = cells[2]
            name_player_m = re.match(r"^(.*?)\s*by\s+(.+)$", name_cell, re.DOTALL)
            deck_name = name_player_m.group(1).strip() if name_player_m else name_cell
            player_name = name_player_m.group(2).strip() if name_player_m else ""

            # Meta cell: "UnleashedConstructed" → split on known keywords
            meta_cell = cells[3] if len(cells) > 3 else ""
            meta_m = re.match(r"(Unleashed|Spiritforged|Origins|Banned)(.*)", meta_cell)
            meta = meta_m.group(1) if meta_m else meta_cell
            archetype = meta_m.group(2).strip() if meta_m else ""

            price = cells[5] if len(cells) > 5 else ""
            spiciness = cells[6] if len(cells) > 6 else ""

            # Legend name: extract from the name_cell or fall back to deck_name heuristic
            # The legend is shown as an image in the table - get it from legend_meta table instead
            deck_slug, deck_id = parse_deck_id(deck_url)

            standings.append({
                "rank": rank,
                "rank_num": parse_rank_num(rank),
                "legend": deck_name,   # deck_name is actually the legend/deck name on riftdecks
                "player_name": player_name,
                "meta": meta,
                "archetype": archetype,
                "price_usd": price,
                "spiciness_pct": spiciness,
                "deck_url": deck_url,
                "deck_slug": deck_slug,
                "deck_id": deck_id,
            })

    # Table 2 is legend meta share (if present)
    if len(tables) > 2:
        for row in tables[2].find_all("tr"):
            cells = [td.get_text(strip=True) for td in row.find_all("td")]
            if not cells:
                continue
            # cell[1]: "Irelia, Blade Dancer17 Decks"
            legend_cell = cells[1] if len(cells) > 1 else cells[0]
            legend_m = re.match(r"(.+?)\s*(\d+)\s*Decks", legend_cell)
            if legend_m:
                legend_meta_rows.append({
                    "legend": legend_m.group(1).strip(),
                    "deck_count": int(legend_m.group(2)),
                    "share_pct": cells[2] if len(cells) > 2 else "",
                    "avg_price": cells[5] if len(cells) > 5 else "",
                })

    return {
        "name": name,
        "store": store,
        "date": date,
        "player_count": len(standings),
        "standings": standings,
        "legend_meta": legend_meta_rows,
    }


def get_tournament_slug(url: str) -> str:
    return url.rstrip("/").split("/")[-1]


# ---------------------------------------------------------------------------
# Fetching
# ---------------------------------------------------------------------------

def make_session() -> requests.Session:
    s = requests.Session()
    s.headers.update(SESSION_HEADERS)
    s.get(BASE_URL, timeout=10)  # warm up cookies
    return s


def fetch_page(session: requests.Session, url: str, retries: int = 3) -> Optional[str]:
    for attempt in range(retries):
        try:
            r = session.get(url, timeout=20)
            if r.status_code == 200:
                return r.text
            if r.status_code == 403:
                print(f"  [403] {url} — skipping")
                return None
            print(f"  [{r.status_code}] {url} — attempt {attempt+1}")
        except requests.RequestException as e:
            print(f"  [err] {url}: {e} — attempt {attempt+1}")
        time.sleep(2 ** attempt)
    return None


def get_total_tournament_pages(session: requests.Session) -> int:
    html = fetch_page(session, f"{BASE_URL}{TOURNAMENTS_PATH}")
    if not html:
        return 88  # fallback
    pages = re.findall(r'page=(\d+)', html)
    return max(int(p) for p in pages) if pages else 88


def get_tournament_urls_on_page(html: str) -> list[str]:
    return re.findall(
        r'https://riftdecks\.com/riftbound-tournaments/[^\s"\']+',
        html
    )


# ---------------------------------------------------------------------------
# DB writers
# ---------------------------------------------------------------------------

def upsert_tournament(conn: sqlite3.Connection, slug: str, data: dict, url: str):
    conn.execute("""
        INSERT OR REPLACE INTO tournaments (slug, name, store, date, url, player_count)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (slug, data["name"], data["store"], data["date"], url, data["player_count"]))


def insert_standings(conn: sqlite3.Connection, slug: str, standings: list[dict]):
    conn.execute("DELETE FROM standings WHERE tournament_slug = ?", (slug,))
    conn.executemany("""
        INSERT INTO standings
            (tournament_slug, rank, rank_num, legend, player_name, meta, archetype,
             price_usd, spiciness_pct, deck_url, deck_slug, deck_id)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, [(slug, s["rank"], s["rank_num"], s["legend"], s["player_name"],
           s["meta"], s["archetype"], s["price_usd"], s["spiciness_pct"],
           s["deck_url"], s["deck_slug"], s["deck_id"]) for s in standings])


def insert_legend_meta(conn: sqlite3.Connection, slug: str, rows: list[dict]):
    conn.execute("DELETE FROM legend_meta WHERE tournament_slug = ?", (slug,))
    conn.executemany("""
        INSERT INTO legend_meta (tournament_slug, legend, deck_count, share_pct, avg_price)
        VALUES (?, ?, ?, ?, ?)
    """, [(slug, r["legend"], r["deck_count"], r["share_pct"], r["avg_price"]) for r in rows])


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="Scrape RiftDecks tournament data")
    parser.add_argument("--max-pages", type=int, default=None)
    parser.add_argument("--start-page", type=int, default=1)
    parser.add_argument("--delay", type=float, default=0.5,
                        help="Seconds between requests (default: 0.5)")
    args = parser.parse_args()

    os.makedirs(DATA_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    init_db(conn)

    session = make_session()

    print("[*] Discovering total tournament pages...")
    total_pages = get_total_tournament_pages(session)
    max_pages = args.max_pages or total_pages
    print(f"[*] Tournament pages: {total_pages} | Will fetch: {max_pages}")
    print(f"[*] Writing to: {DB_PATH}\n")

    # Open CSV files
    t_csv = open(TOURNAMENTS_CSV, "w", newline="", encoding="utf-8")
    s_csv = open(STANDINGS_CSV, "w", newline="", encoding="utf-8")
    t_writer = csv.DictWriter(t_csv, fieldnames=["slug", "name", "store", "date", "url", "player_count"])
    s_writer = csv.DictWriter(s_csv, fieldnames=[
        "tournament_slug", "tournament_name", "tournament_date",
        "rank", "rank_num", "legend", "player_name",
        "meta", "archetype", "price_usd", "spiciness_pct",
        "deck_url", "deck_id",
    ])
    t_writer.writeheader()
    s_writer.writeheader()

    total_tournaments = 0
    total_standings = 0

    for page_num in range(args.start_page, max_pages + 1):
        list_url = f"{BASE_URL}{TOURNAMENTS_PATH}?page={page_num}" if page_num > 1 else f"{BASE_URL}{TOURNAMENTS_PATH}"
        list_html = fetch_page(session, list_url)
        if not list_html:
            print(f"  Page {page_num}: failed to fetch listing")
            continue

        tournament_urls = get_tournament_urls_on_page(list_html)
        # Deduplicate while preserving order
        seen = set()
        tournament_urls = [u for u in tournament_urls if not (u in seen or seen.add(u))]

        page_tournaments = 0
        page_standings = 0

        for t_url in tournament_urls:
            slug = get_tournament_slug(t_url)
            t_html = fetch_page(session, t_url)
            if not t_html:
                continue

            data = parse_tournament_page(t_html, t_url)

            upsert_tournament(conn, slug, data, t_url)
            insert_standings(conn, slug, data["standings"])
            insert_legend_meta(conn, slug, data["legend_meta"])
            conn.commit()

            t_writer.writerow({
                "slug": slug, "name": data["name"], "store": data["store"],
                "date": data["date"], "url": t_url, "player_count": data["player_count"],
            })
            for s in data["standings"]:
                s_writer.writerow({
                    "tournament_slug": slug,
                    "tournament_name": data["name"],
                    "tournament_date": data["date"],
                    **{k: s[k] for k in ["rank", "rank_num", "legend", "player_name",
                                          "meta", "archetype", "price_usd", "spiciness_pct",
                                          "deck_url", "deck_id"]},
                })

            page_tournaments += 1
            page_standings += len(data["standings"])
            total_tournaments += 1
            total_standings += len(data["standings"])
            time.sleep(args.delay)

        print(f"  Page {page_num}/{max_pages}: {page_tournaments} tournaments, "
              f"{page_standings} standings  (total: {total_tournaments} / {total_standings})")

    t_csv.close()
    s_csv.close()
    conn.close()

    print("\n[✓] Done!")
    print(f"    Tournaments: {total_tournaments}")
    print(f"    Standings:   {total_standings}")
    print(f"    SQLite: {DB_PATH}")
    print(f"    CSVs:   {TOURNAMENTS_CSV}")
    print(f"            {STANDINGS_CSV}")


if __name__ == "__main__":
    main()
