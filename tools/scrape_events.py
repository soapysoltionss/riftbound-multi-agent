#!/usr/bin/env python3
"""
scrape_events.py
~~~~~~~~~~~~~~~~
Fetches all Riftbound events from the UVS Games Events Locator API and
stores them in data/riftbound_events.db (SQLite) and data/events.csv.

API: https://api.riftbound.uvsgames.com/api/v2/events/?game_id=3
     game_id=3 → Riftbound (202,000+ events globally)

Usage:
    .venv/bin/python tools/scrape_events.py [--max-pages N] [--page-size 100]
"""

import argparse
import csv
import json
import os
import sqlite3
import time
from datetime import datetime, timezone

import requests

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
API_BASE = "https://api.riftbound.uvsgames.com"
EVENTS_ENDPOINT = "/api/v2/events/"
GAME_ID = 3  # Riftbound
DEFAULT_PAGE_SIZE = 100  # API supports up to 100

HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; RiftboundScraper/1.0)",
    "Accept": "application/json",
    "Referer": "https://locator.riftbound.uvsgames.com/",
    "Origin": "https://locator.riftbound.uvsgames.com",
}

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "data")
DB_PATH = os.path.join(DATA_DIR, "riftbound_events.db")
CSV_PATH = os.path.join(DATA_DIR, "events.csv")

# ---------------------------------------------------------------------------
# DB helpers
# ---------------------------------------------------------------------------
CREATE_TABLES_SQL = """
CREATE TABLE IF NOT EXISTS events (
    event_id        INTEGER PRIMARY KEY,
    name            TEXT,
    start_datetime  TEXT,
    end_datetime    TEXT,
    event_status    TEXT,
    event_format    TEXT,
    event_type      TEXT,
    rules_enforcement_level TEXT,
    full_address    TEXT,
    latitude        REAL,
    longitude       REAL,
    timezone        TEXT,
    registered_user_count  INTEGER,
    starting_player_count  INTEGER,
    capacity        INTEGER,
    cost_in_cents   INTEGER,
    currency        TEXT,
    description     TEXT,
    store_id        INTEGER,
    store_name      TEXT,
    gameplay_format TEXT,
    is_headlining_event INTEGER,
    number_of_rounds INTEGER,
    top_cut_size    INTEGER,
    prizes_awarded  INTEGER,
    winner_name     TEXT,
    created_at      TEXT,
    updated_at      TEXT,
    raw_json        TEXT
);

CREATE INDEX IF NOT EXISTS idx_events_status ON events(event_status);
CREATE INDEX IF NOT EXISTS idx_events_start   ON events(start_datetime);
CREATE INDEX IF NOT EXISTS idx_events_format  ON events(event_format);
"""

CSV_FIELDS = [
    "event_id", "name", "start_datetime", "end_datetime",
    "event_status", "event_format", "event_type", "rules_enforcement_level",
    "full_address", "latitude", "longitude", "timezone",
    "registered_user_count", "starting_player_count", "capacity",
    "cost_in_cents", "currency", "description",
    "store_id", "store_name", "gameplay_format",
    "is_headlining_event", "number_of_rounds", "top_cut_size",
    "prizes_awarded", "winner_name", "created_at", "updated_at",
]


def parse_event(ev: dict) -> dict:
    """Extract flat fields from a raw event API object."""
    store = ev.get("store") or {}
    gf = ev.get("gameplay_format") or {}
    coords = ev.get("coordinates") or {}
    lat = ev.get("latitude")
    lon = ev.get("longitude")
    if not lat and coords.get("coordinates"):
        try:
            lon, lat = coords["coordinates"]
        except (TypeError, ValueError):
            pass

    return {
        "event_id": ev.get("id"),
        "name": ev.get("name"),
        "start_datetime": ev.get("start_datetime"),
        "end_datetime": ev.get("end_datetime") or ev.get("heuristic_end_datetime"),
        "event_status": ev.get("event_status"),
        "event_format": ev.get("event_format"),
        "event_type": ev.get("event_type"),
        "rules_enforcement_level": ev.get("rules_enforcement_level"),
        "full_address": ev.get("full_address"),
        "latitude": lat,
        "longitude": lon,
        "timezone": ev.get("timezone"),
        "registered_user_count": ev.get("registered_user_count"),
        "starting_player_count": ev.get("starting_player_count"),
        "capacity": ev.get("capacity"),
        "cost_in_cents": ev.get("cost_in_cents"),
        "currency": ev.get("currency"),
        "description": (ev.get("description") or "").strip()[:500],
        "store_id": store.get("id"),
        "store_name": store.get("name"),
        "gameplay_format": gf.get("name") if isinstance(gf, dict) else None,
        "is_headlining_event": int(bool(ev.get("is_headlining_event"))),
        "number_of_rounds": ev.get("number_of_rounds"),
        "top_cut_size": ev.get("top_cut_size"),
        "prizes_awarded": ev.get("prizes_awarded"),
        "winner_name": ev.get("winner_name"),
        "created_at": ev.get("created_at"),
        "updated_at": ev.get("updated_at"),
        "raw_json": json.dumps(ev),
    }


def init_db(conn: sqlite3.Connection):
    conn.executescript(CREATE_TABLES_SQL)
    conn.commit()


def upsert_events(conn: sqlite3.Connection, rows: list[dict]):
    placeholders = ", ".join("?" for _ in (CSV_FIELDS + ["raw_json"]))
    cols = ", ".join(CSV_FIELDS + ["raw_json"])
    sql = f"""
    INSERT OR REPLACE INTO events ({cols})
    VALUES ({placeholders})
    """
    data = [tuple(r[c] for c in CSV_FIELDS + ["raw_json"]) for r in rows]
    conn.executemany(sql, data)
    conn.commit()


# ---------------------------------------------------------------------------
# Fetching
# ---------------------------------------------------------------------------

def fetch_page(session: requests.Session, page: int, page_size: int) -> dict:
    url = f"{API_BASE}{EVENTS_ENDPOINT}"
    params = {"game_id": GAME_ID, "page": page, "page_size": page_size}
    for attempt in range(3):
        try:
            r = session.get(url, params=params, headers=HEADERS, timeout=30)
            r.raise_for_status()
            return r.json()
        except requests.RequestException as e:
            print(f"  [warn] page {page} attempt {attempt + 1} failed: {e}")
            time.sleep(2 ** attempt)
    raise RuntimeError(f"Failed to fetch page {page} after 3 attempts")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="Scrape Riftbound events from UVS Games API")
    parser.add_argument("--max-pages", type=int, default=None,
                        help="Stop after this many pages (default: all pages)")
    parser.add_argument("--page-size", type=int, default=DEFAULT_PAGE_SIZE,
                        help=f"Results per page (default: {DEFAULT_PAGE_SIZE})")
    parser.add_argument("--delay", type=float, default=0.3,
                        help="Seconds to wait between requests (default: 0.3)")
    parser.add_argument("--start-page", type=int, default=1,
                        help="Resume from this page number (default: 1)")
    args = parser.parse_args()

    os.makedirs(DATA_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    init_db(conn)

    session = requests.Session()
    session.headers.update(HEADERS)

    # First request to discover total
    print("[*] Fetching page 1 to discover total event count...")
    first = fetch_page(session, 1, args.page_size)
    total = first.get("total", 0)
    page_size = first.get("page_size", args.page_size)
    import math
    total_pages = math.ceil(total / page_size)
    max_pages = args.max_pages or total_pages

    print(f"[*] Total Riftbound events: {total:,}")
    print(f"[*] Page size: {page_size} | Total pages: {total_pages:,} | Will fetch: {max_pages:,}")
    print(f"[*] Writing to: {DB_PATH}")
    print()

    # Write CSV header
    write_header = not os.path.exists(CSV_PATH) or args.start_page == 1
    csv_file = open(CSV_PATH, "w" if args.start_page == 1 else "a", newline="", encoding="utf-8")
    writer = csv.DictWriter(csv_file, fieldnames=CSV_FIELDS)
    if write_header:
        writer.writeheader()

    total_saved = 0
    start = args.start_page

    # Process page 1 if it's our start
    if start == 1:
        rows = [parse_event(ev) for ev in first.get("results", [])]
        upsert_events(conn, rows)
        writer.writerows({k: r[k] for k in CSV_FIELDS} for r in rows)
        total_saved += len(rows)
        print(f"  Page 1/{max_pages}: {len(rows)} events (total saved: {total_saved:,})")
        start = 2

    for page in range(start, max_pages + 1):
        try:
            data = fetch_page(session, page, args.page_size)
        except RuntimeError as e:
            print(f"[error] {e} — stopping.")
            break

        results = data.get("results", [])
        if not results:
            print(f"  Page {page}: empty — stopping.")
            break

        rows = [parse_event(ev) for ev in results]
        upsert_events(conn, rows)
        writer.writerows({k: r[k] for k in CSV_FIELDS} for r in rows)
        total_saved += len(rows)

        if page % 50 == 0 or page == max_pages:
            print(f"  Page {page}/{max_pages}: {len(rows)} events (total saved: {total_saved:,})")

        time.sleep(args.delay)

    csv_file.close()
    conn.close()

    print(f"\n[✓] Done! Saved {total_saved:,} events")
    print(f"    SQLite: {DB_PATH}")
    print(f"    CSV:    {CSV_PATH}")


if __name__ == "__main__":
    main()
