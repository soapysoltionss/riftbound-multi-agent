# How We Scraped the Riftbound Card Gallery

A step-by-step breakdown of how we extracted 950+ real Riftbound cards from the official Riot gallery into a local SQLite database and CSV — with no API key, no headless browser, and no third-party scraping service.

---

## The Problem

The official card gallery lives at:

```
https://riftbound.leagueoflegends.com/en-us/card-gallery/
```

A standard `requests` + `BeautifulSoup` approach returned blank content because the page is a **Next.js SPA** — the card grid is rendered client-side after JavaScript runs. There is no public REST API.

---

## Step 1 — Discover the Data Source

We made a raw HTTP GET to the gallery and searched the HTML for a known card name (`"Arena Kingpin"`):

```python
import requests, re

r = requests.get("https://riftbound.leagueoflegends.com/en-us/card-gallery/", headers={"User-Agent": "Mozilla/5.0"})
idx = r.text.find("Arena Kingpin")
print(r.text[idx-200:idx+400])
```

**Finding:** The string appeared inside a `<script id="__NEXT_DATA__">` block — a JSON blob that Next.js embeds server-side so the first paint is fast. This blob contains **all page data** before any client JS runs.

---

## Step 2 — Extract the `__NEXT_DATA__` JSON

```python
import json

nd = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', html, re.DOTALL)
data = json.loads(nd.group(1))
```

The blob was **2.5 MB** of nested JSON. We then traversed it to find where cards lived:

```python
def find_path(obj, target_key, target_val, path=""):
    if isinstance(obj, dict):
        if obj.get(target_key) == target_val:
            print(f"Found at: {path}, keys={list(obj.keys())}")
        for k, v in obj.items():
            find_path(v, target_key, target_val, path + "." + k)
    elif isinstance(obj, list):
        for i, item in enumerate(obj):
            find_path(item, target_key, target_val, path + f"[{i}]")

find_path(data, "name", "Arena Kingpin")
# → Found at: .props.pageProps.page.blades[2].cards.items[34]
```

---

## Step 3 — Understand the Card Schema

Each item in `page.blades[*].cards.items` is a Sanity CMS document:

```json
{
  "id": "unl-001-219",
  "name": "Arena Kingpin",
  "set": { "label": "Card Set", "value": { "id": "UNL", "label": "Unleashed" } },
  "rarity": { "label": "Rarity", "value": { "id": "common", "label": "Common" } },
  "cardType": { "label": "Card Type", "type": [{ "id": "unit", "label": "Unit" }] },
  "text": {
    "label": "Ability",
    "richText": { "type": "html", "body": "<p>I enter ready. [T]: Give a unit +3 Might this turn.</p>" }
  },
  "might":      { "label": "Might", "value": { "label": "3" } },
  "energy":     { "label": "Energy", "value": { "label": "2" } },
  "tags":       [{ "id": "unleashed", "label": "Unleashed" }],
  "publicCode": "UNL-001/219"
}
```

Key resolver patterns used:

| Field | Path |
|-------|------|
| Card type | `cardType.type[0].label` |
| Set name | `set.value.label` |
| Rarity | `rarity.value.label` |
| Ability text | `text.richText.body` (strip HTML tags) |
| Public code | `publicCode` |

---

## Step 4 — Walk All Blades

The page splits cards into multiple "blade" sections (one per set, or filtered view). We walked every blade to ensure full coverage:

```python
def extract_cards(data):
    blades = data["props"]["pageProps"]["page"]["blades"]
    seen = {}  # card_id → card dict

    for blade in blades:
        for raw in blade.get("cards", {}).get("items", []):
            card = normalise(raw)
            # Keep the version with the longest ability text (most detail)
            if card["card_id"] not in seen or len(card["ability"]) > len(seen[card["card_id"]]["ability"]):
                seen[card["card_id"]] = card

    return sorted(seen.values(), key=lambda c: (c["type"], c["name"]))
```

Deduplication was necessary because some cards appear in multiple blades (e.g. Showcase variants alongside regular art).

---

## Step 5 — Keyword Extraction

Ability text uses bracket notation for mechanics: `[Deflect]`, `[Ganking]`, `[Hunt 2]`, etc.

```python
_KW_RE = re.compile(r"\[([A-Z][a-zA-Z0-9 ]+?)\]")
_MECHANICS = {"Deflect", "Ambush", "Ganking", "Accelerate", "Temporary", "Assault",
              "Shield", "Tank", "Hidden", "Deathknell", "Hunt", "Hunt 2", "Hunt 3",
              "Backline", "Vision", "Weaponmaster", "Legion", "Repeat", "Stun", ...}

def extract_keywords(text):
    found, seen = [], set()
    for m in _KW_RE.finditer(text):
        kw = m.group(1).strip()
        if kw in _MECHANICS and kw not in seen:
            found.append(kw)
            seen.add(kw)
    return ",".join(found)
```

This filters out cost symbols (`[1]`, `[C]`, `[A]`) and only keeps real keyword mechanics.

---

## Step 6 — Persist to SQLite

```python
import sqlite3

con = sqlite3.connect("data/riftbound_cards.db")
con.execute("""
    CREATE TABLE IF NOT EXISTS cards (
        card_id TEXT PRIMARY KEY,
        name TEXT, type TEXT, set_name TEXT, rarity TEXT,
        keywords TEXT, ability TEXT, might TEXT, energy TEXT,
        tags TEXT, public_code TEXT
    )
""")
con.executemany("INSERT INTO cards ... ON CONFLICT(card_id) DO UPDATE SET ...", cards)
con.commit()
```

Using `ON CONFLICT ... DO UPDATE` means re-running the script is safe — it's an **upsert**, so new cards from future sets get added without wiping the database.

---

## Step 7 — Export to CSV

The retrieval service reads a flat CSV for its in-memory fallback search:

```python
import csv

with open("data/cards_sample_full.csv", "w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=["card_id","name","type","set","rarity",
                                           "keywords","ability","might","energy",
                                           "tags","public_code"])
    writer.writeheader()
    writer.writerows(cards)
```

---

## Results

```
Total cards:  950
────────────────────────────
By type:
  Unit:        491
  Spell:       192
  Legend:      100
  Gear:        99
  Battlefield: 56
  Rune:        12

By set:
  Origins:         352
  Spiritforged:    288
  Unleashed:       286
  Proving Grounds: 24
```

---

## Re-running the Scraper

To refresh the database (e.g. after a new set releases):

```bash
cd riftbound-multi-agent
.venv/bin/python tools/scrape_cards.py
```

The scraper is idempotent — safe to run at any time. No rate-limiting is needed since it's a single GET request to a public page.

---

## Why This Works Long-Term

- **No API key required** — `__NEXT_DATA__` is public by design (it's what powers the initial HTML render for SEO and accessibility)
- **Always up-to-date** — the blob reflects whatever Riot has published to the CMS
- **Deterministic** — same URL, same schema, reproducible output
- The only breaking change would be if Riot migrates away from Next.js static generation, which is easy to detect (the `__NEXT_DATA__` script tag would be absent)

---

# Scraping the Riftbound Events Locator

The [UVS Games Events Locator](https://locator.riftbound.uvsgames.com/events) exposes **202,000+ Riftbound events** via an open, unauthenticated REST API.

## Discovering the API

The locator is also a Next.js app (served from `/_next/static/chunks/`). We fetched the JS bundles and found the base URL referenced in the React Query setup:

```
baseUrl: "https://api.riftbound.uvsgames.com"
```

Standard endpoint probing then revealed:

```
GET https://api.riftbound.uvsgames.com/api/v2/events/?game_id=3&page=1&page_size=100
```

Returns paginated JSON with `total`, `page_size`, `next_page_number`, and `results[]`.
`game_id=3` is Riftbound. No authentication required.

## Event Schema (key fields)

| Field | Description |
|---|---|
| `id` | Unique integer event ID |
| `name` | Event name |
| `start_datetime` / `end_datetime` | ISO 8601 timestamps |
| `event_status` | `SCHEDULED`, `COMPLETED`, `CANCELLED`, etc. |
| `event_format` | `OTHER`, `CONSTRUCTED`, etc. |
| `event_type` | `LOCALS`, `REGIONALS`, `CHAMPIONSHIP`, etc. |
| `rules_enforcement_level` | `CASUAL`, `COMPETITIVE`, etc. |
| `full_address` | Full street address string |
| `latitude` / `longitude` | Geo coordinates |
| `store` | Nested store object (`id`, `name`) |
| `registered_user_count` | Players registered |
| `starting_player_count` | Final player count |
| `capacity` | Event cap |
| `gameplay_format` | Format name (nested object) |
| `tournament_phases` | Round/phase structure with results |
| `prizes_awarded` | Boolean |

## Running the Scraper

```bash
# All 202,000+ events (takes ~20 minutes at default 0.3s delay)
.venv/bin/python tools/scrape_events.py

# Quick test — 1,000 events
.venv/bin/python tools/scrape_events.py --max-pages 10 --page-size 100

# Resume from a specific page
.venv/bin/python tools/scrape_events.py --start-page 500

# Adjust request rate
.venv/bin/python tools/scrape_events.py --delay 0.5
```

Output files:
- `data/riftbound_events.db` — SQLite with indexed `events` table
- `data/events.csv` — flat CSV for analysis / import
