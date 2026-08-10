"""
scrape_cards.py
---------------
Extracts Riftbound card data from the embedded __NEXT_DATA__ JSON on the official
card gallery page, stores into a local SQLite database, then exports to CSV.

The page ships all card data in the server-rendered JSON blob — no auth required,
no JS execution needed, just a plain HTTP GET.

Usage:
    python tools/scrape_cards.py

Outputs:
    data/riftbound_cards.db   — SQLite database (source of truth)
    data/cards_sample_full.csv — CSV used by the retrieval service
"""

import csv
import json
import csv
import json
import re
import sqlite3
import sys
import time
from pathlib import Path

try:
    import requests
except ImportError:
    print("Missing dependency. Run:  pip install requests")
    sys.exit(1)

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "data" / "riftbound_cards.db"
CSV_PATH = ROOT / "data" / "cards_sample_full.csv"
GALLERY_URL = "https://riftbound.leagueoflegends.com/en-us/card-gallery/"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
}


# ---------------------------------------------------------------------------
# Fetch + extract __NEXT_DATA__
# ---------------------------------------------------------------------------

def fetch_next_data(url: str) -> dict:
    print(f"Fetching {url} …")
    resp = requests.get(url, headers=HEADERS, timeout=30)
    resp.raise_for_status()
    html = resp.text
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', html, re.DOTALL)
    if not m:
        raise RuntimeError("__NEXT_DATA__ not found — site structure may have changed.")
    return json.loads(m.group(1))


# ---------------------------------------------------------------------------
# Parse card objects
# ---------------------------------------------------------------------------

_MECHANIC_KEYWORDS = {
    "Deflect", "Ambush", "Ganking", "Accelerate", "Temporary", "Assault",
    "Shield", "Tank", "Hidden", "Deathknell", "Hunt", "Hunt 2", "Hunt 3",
    "Backline", "Vision", "Weaponmaster", "Legion", "Reaction", "Action",
    "Repeat", "Stun", "Buff", "Predict", "Predict 2", "Equip",
    "Level 3", "Level 6", "Level 11", "Level 16",
}
_KW_RE = re.compile(r"\[([A-Z][a-zA-Z0-9 ]+?)\]")
_HTML_TAG = re.compile(r"<[^>]+>")


def _strip_html(text: str) -> str:
    text = _HTML_TAG.sub("", text or "")
    return " ".join(text.split())


def _extract_keywords(text: str) -> str:
    found, seen = [], set()
    for m in _KW_RE.finditer(text):
        kw = m.group(1).strip()
        if kw in _MECHANIC_KEYWORDS and kw not in seen:
            found.append(kw)
            seen.add(kw)
    return ",".join(found)


def _nested_label(obj) -> str:
    """Resolve {label: ..., value: {label: ...}} Sanity reference fields."""
    if not obj:
        return ""
    if isinstance(obj, str):
        return obj
    if isinstance(obj, dict):
        inner = obj.get("value") or obj
        if isinstance(inner, dict):
            return inner.get("label", "") or inner.get("value", "")
        return str(inner)
    return ""


def _slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def _normalise(raw: dict) -> dict:
    card_id = raw.get("id") or raw.get("publicCode") or _slug(raw.get("name", "unknown"))
    name = raw.get("name", "")

    # card type: {label: "Card Type", type: [{id: "spell", label: "Spell"}, ...]}
    ct_field = raw.get("cardType") or {}
    ct_list = ct_field.get("type") or []
    card_type = ct_list[0].get("label", "Unknown") if ct_list else "Unknown"

    # set: {label: "Card Set", value: {id: "UNL", label: "Unleashed"}}
    set_name = _nested_label(raw.get("set")) or "Unleashed"

    # rarity: {label: "Rarity", value: {id: "uncommon", label: "Uncommon"}}
    rarity = _nested_label(raw.get("rarity")) or ""

    # ability text: {label: "Ability", richText: {type: "html", body: "<p>...</p>"}}
    raw_text = raw.get("text") or {}
    if isinstance(raw_text, dict):
        rich = raw_text.get("richText") or {}
        ability = _strip_html(rich.get("body", "") or raw_text.get("content", ""))
    else:
        ability = _strip_html(str(raw_text))

    keywords = _extract_keywords(ability)

    might_val = _nested_label(raw.get("might"))
    energy_val = _nested_label(raw.get("energy"))
    tags = ",".join(
        t.get("label", "") for t in (raw.get("tags") or []) if isinstance(t, dict)
    )

    return {
        "card_id": card_id,
        "name": name,
        "type": card_type,
        "set": set_name,
        "rarity": rarity,
        "keywords": keywords,
        "ability": ability,
        "might": might_val,
        "energy": energy_val,
        "tags": tags,
        "public_code": raw.get("publicCode", ""),
    }


def extract_cards(data: dict) -> list[dict]:
    """Walk page.blades[*].cards.items and collect all unique cards."""
    blades = data["props"]["pageProps"]["page"].get("blades", [])
    seen: dict[str, dict] = {}

    for blade in blades:
        items = blade.get("cards", {}).get("items", [])
        for raw in items:
            card = _normalise(raw)
            existing = seen.get(card["card_id"])
            if not existing or len(card["ability"]) > len(existing["ability"]):
                seen[card["card_id"]] = card

    result = sorted(seen.values(), key=lambda c: (c["type"], c["name"]))
    print(f"  → Extracted {len(result)} unique cards.")
    return result


# ---------------------------------------------------------------------------
# SQLite
# ---------------------------------------------------------------------------
CREATE_TABLE = """
CREATE TABLE IF NOT EXISTS cards (
    card_id     TEXT PRIMARY KEY,
    name        TEXT NOT NULL,
    type        TEXT,
    set_name    TEXT,
    rarity      TEXT,
    keywords    TEXT,
    ability     TEXT,
    might       TEXT,
    energy      TEXT,
    tags        TEXT,
    public_code TEXT
);
"""

UPSERT = """
INSERT INTO cards
    (card_id, name, type, set_name, rarity, keywords, ability, might, energy, tags, public_code)
VALUES
    (:card_id, :name, :type, :set, :rarity, :keywords, :ability, :might, :energy, :tags, :public_code)
ON CONFLICT(card_id) DO UPDATE SET
    name        = excluded.name,
    type        = excluded.type,
    set_name    = excluded.set_name,
    rarity      = excluded.rarity,
    keywords    = excluded.keywords,
    ability     = excluded.ability,
    might       = excluded.might,
    energy      = excluded.energy,
    tags        = excluded.tags,
    public_code = excluded.public_code;
"""


def save_to_db(cards: list[dict], db_path: Path) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(db_path)
    con.execute(CREATE_TABLE)
    con.executemany(UPSERT, cards)
    con.commit()
    con.close()
    print(f"  → Saved to SQLite: {db_path}")


def load_from_db(db_path: Path) -> list[dict]:
    con = sqlite3.connect(db_path)
    con.row_factory = sqlite3.Row
    rows = con.execute(
        "SELECT card_id, name, type, set_name AS [set], rarity, keywords, ability, "
        "       might, energy, tags, public_code "
        "FROM cards ORDER BY type, name"
    ).fetchall()
    con.close()
    return [dict(r) for r in rows]


# ---------------------------------------------------------------------------
# CSV export
# ---------------------------------------------------------------------------
CSV_FIELDS = [
    "card_id", "name", "type", "set", "rarity",
    "keywords", "ability", "might", "energy", "tags", "public_code",
]


def export_csv(cards: list[dict], csv_path: Path) -> None:
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(cards)
    print(f"  → Exported {len(cards)} rows to CSV: {csv_path}")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main() -> None:
    next_data = fetch_next_data(GALLERY_URL)
    time.sleep(0.3)

    cards = extract_cards(next_data)
    if not cards:
        print("ERROR: No cards extracted — check blade path.")
        sys.exit(1)

    save_to_db(cards, DB_PATH)
    all_cards = load_from_db(DB_PATH)
    export_csv(all_cards, CSV_PATH)

    print(f"\nDone! {len(all_cards)} cards in DB + CSV.")
    print(f"  DB : {DB_PATH}")
    print(f"  CSV: {CSV_PATH}")

    print("\nSample (first 5):")
    for c in all_cards[:5]:
        print(f"  [{c['public_code']}] {c['name']} ({c['type']}, {c['rarity']}) "
              f"keywords={c['keywords'] or 'none'}")


if __name__ == "__main__":
    main()
