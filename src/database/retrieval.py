from typing import List, Dict, Any, Optional, Set
import os
import csv
import re
from .qdrant_client import QdrantWrapper
from collections import Counter

_CSV_PATH = os.path.join(os.path.dirname(__file__), "../../data/cards_sample_full.csv")

# Card types that belong in a 40-card deck (excludes Legend and Battlefield)
DECK_LEGAL_TYPES = {"Unit", "Spell", "Gear", "Rune"}
RUNE_COLORS = {"fury", "mind", "calm", "body", "chaos", "order"}

# Sanctioned tournament ban list (as of Rules Hub, updated 3/30/26 + 4/29/26)
BANNED_CARDS: Set[str] = {
    "called shot",
    "draven",          # the standalone spell "Draven", not the champion unit
    "vanquisher",
    "fight or flight",
    "scrapheap",
}
BANNED_BATTLEFIELDS: Set[str] = {
    "dreaming tree",
    "obelisk of power",
    "reaver's row",
}

# Errata: updated ability text keyed by lowercase card name (latest wording only)
CARD_ERRATA: Dict[str, str] = {
    # Origins errata
    "dark child, starter":     "At the end of your turn, ready up to 2 runes.",
    "sona, harmonious":        "At the end of your turn, if I'm at a battlefield, ready up to 4 friendly runes.",
    "targon's peak":           "When you conquer here, ready up to 2 runes at the end of this turn.",
    "the boss":                "If a buffed unit you control would die, you may pay [C], exhaust me, and spend its buff to heal it, exhaust it, and recall it instead. When you conquer, ready me.",
    "the dreaming tree":       "When a player chooses a friendly unit here with a spell for the first time each turn, they draw 1.",
    # Spiritforged errata
    "jax, unmatched":          "Opponents must pay [A] to choose me with a spell or ability. Your Equipment everywhere have Quick-Draw.",
    "rek'sai, swarm queen":    "When I attack, you may reveal the top 2 cards of your Main Deck. You may banish one, then play it. If it is a unit, you may play it here. Recycle the rest.",
    "void burrower":           "When you conquer, you may exhaust me to reveal the top 2 cards of your Main Deck. You may banish one, then play it. Recycle the rest.",
    "tianna crownguard":       "Opponents can't gain points while I'm at a battlefield.",
    # Unleashed errata
    "leblanc, deceiver":       "When you conquer or hold, you may discard 1 and exhaust me to play a ready Reflection unit token there. Then do this: It becomes a copy of another unit there. Give it [Temporary].",
    "rengar, trophy hunter":   "[Ambush]. I can Ambush to a battlefield where there are enemy units, even if you don't have units there.",
}

# Legend title → champion first name mapping
# Legend cards use epithets; champion units use "FirstName, Epithet" format
LEGEND_TITLE_TO_CHAMPION: Dict[str, str] = {
    "blade dancer":          "irelia",
    "glorious executioner":  "draven",
    "daughter of the void":  "kai",      # kai'sa
    "dark child":            "annie",
    "dark child - starter":  "annie",
    "wuju bladesman":        "master yi",
    "wuju bladesman - starter": "master yi",
    "wuju master":           "master yi",
    "herald of the arcane":  "viktor",
    "scorn of the moon":     "diana",
    "prodigal explorer":     "ezreal",
    "nine-tailed fox":       "ahri",
    "emperor of the sands":  "azir",
    "deceiver":              "leblanc",
    "bounty hunter":         "miss fortune",
    "loose cannon":          "jinx",
    "pridestalker":          "rengar",
    "blind monk":            "lee sin",
    "virtuoso":              "jhin",
    "the boss":              "sett",
    "grand duelist":         "fiora",
    "purifier":              "lucian",
    "radiant dawn":          "leona",
    "relentless storm":      "kennen",
    "swift scout":           "teemo",
    "hand of noxus":         "darius",
    "unforgiven":            "riven",
    "piltover enforcer":     "vi",
    "mechanized menace":     "jayce",
    "grandmaster at arms":   "jax",
    "chem-baroness":         "jinx",
    "void burrower":         "rek'sai",
    "voidreaver":            "kha'zix",
    "green father":          "maokai",
    "fire below the mountain": "malphite",
    "gloomist":              "hecarim",
    "bloodharbor ripper":    "pyke",
    "keeper of the hammer":  "poppy",
    "bashful bloom":         "lulu",
    "battle mistress":       "sivir",
    "lady of luminosity - starter": "lux",
    "might of demacia - starter":   "garen",
}


def _spell_subtype(keywords: str) -> str:
    kw = keywords or ""
    if "Reaction" in kw:
        return "Spell (Reaction)"
    return "Spell (Action)"


def _extract_rune_colors(ability: str) -> Set[str]:
    """Extract non-rainbow rune color requirements from an ability string."""
    found = set(re.findall(r":rb_rune_(\w+):", ability or ""))
    return found & RUNE_COLORS


def _load_card_corpus() -> List[Dict[str, Any]]:
    corpus = []
    try:
        with open(os.path.abspath(_CSV_PATH), newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                card_type    = row.get("type", "").strip()
                keywords     = row.get("keywords", "").strip()
                ability      = row.get("ability", "").strip()
                display_type = _spell_subtype(keywords) if card_type == "Spell" else card_type
                rune_colors  = _extract_rune_colors(ability)
                # Apply official errata to ability text
                errata_key = row.get("name", "").strip().lower()
                if errata_key in CARD_ERRATA:
                    row["ability"] = CARD_ERRATA[errata_key]
                row["display_type"] = display_type
                row["rune_colors"]  = rune_colors
                text = " ".join(filter(None, [
                    row.get("name", ""),
                    display_type,
                    row.get("set", ""),
                    row.get("rarity", ""),
                    keywords,
                    ability,
                    " ".join(rune_colors),
                ]))
                corpus.append({"text": text, "meta": dict(row)})
    except Exception:
        pass
    return corpus


def _build_legend_index(corpus: List[Dict]) -> Dict[str, Dict]:
    index: Dict[str, Dict] = {}
    for doc in corpus:
        m = doc["meta"]
        if m.get("type") == "Legend":
            name = m.get("name", "").strip().lower()
            if name not in index:
                index[name] = m
    return index


class RetrievalService:
    def __init__(self):
        self.qdrant        = QdrantWrapper()
        self.corpus        = _load_card_corpus()
        self._legend_index = _build_legend_index(self.corpus)

    # ------------------------------------------------------------------
    # Champion ↔ Legend resolution
    # ------------------------------------------------------------------

    def find_legend(self, name_fragment: str) -> Optional[Dict]:
        """
        Find a legend card by:
        1. Direct title match (e.g. 'blade dancer')
        2. Partial title match
        3. Champion first-name → resolve to title via LEGEND_TITLE_TO_CHAMPION reverse map
        """
        frag = name_fragment.strip().lower()

        # Direct title lookup
        if frag in self._legend_index:
            return self._legend_index[frag]
        for key, meta in self._legend_index.items():
            if frag in key:
                return meta

        # Champion first-name → find legends whose title maps to this champion
        reverse = {v: k for k, v in LEGEND_TITLE_TO_CHAMPION.items()}
        title = reverse.get(frag)
        if title and title in self._legend_index:
            return self._legend_index[title]

        # Partial champion name match through reverse map
        for champ_name, title in reverse.items():
            if frag in champ_name and title in self._legend_index:
                return self._legend_index[title]

        return None

    def get_champion_name(self, legend_meta: Dict) -> Optional[str]:
        """Return the champion's first name for a given legend card."""
        title = legend_meta.get("name", "").strip().lower()
        return LEGEND_TITLE_TO_CHAMPION.get(title)

    def get_legend_rune_colors(self, legend_meta: Dict) -> Set[str]:
        """
        Infer rune color identity from:
        1. The champion's unit cards (same champion name prefix) — primary source
        2. The legend card's own ability text — secondary
        Returns the union of rune colors found. Empty = open/rainbow deck.
        """
        champ_name = self.get_champion_name(legend_meta)
        colors: Set[str] = set()

        if champ_name:
            # Collect rune colors from ALL unit cards for this champion
            for doc in self.corpus:
                m = doc["meta"]
                if m.get("type") == "Unit" and champ_name in m.get("name", "").lower():
                    colors |= m.get("rune_colors", set())

        # Also check legend's own ability
        colors |= _extract_rune_colors(legend_meta.get("ability", ""))

        return colors  # empty set means rainbow (any color ok)

    def get_top_tournament_legend(self, meta: Optional[str] = None) -> Optional[Dict]:
        import sqlite3
        db = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../data/riftdecks_tournaments.db"))
        if not os.path.exists(db):
            return None
        try:
            conn = sqlite3.connect(db)
            if meta:
                row = conn.execute(
                    "SELECT legend FROM meta_legend_summary WHERE meta=? ORDER BY wins DESC LIMIT 1",
                    (meta,)
                ).fetchone()
            else:
                row = conn.execute(
                    "SELECT legend FROM meta_legend_summary ORDER BY wins DESC LIMIT 1"
                ).fetchone()
            conn.close()
            if row:
                # Tournament legend names are like "Irelia, Blade Dancer" — split on comma
                legend_name = row[0]
                # Try title part (after comma)
                if "," in legend_name:
                    title = legend_name.split(",", 1)[1].strip()
                    result = self.find_legend(title)
                    if result:
                        return result
                # Try champion part (before comma)
                champ = legend_name.split(",")[0].strip()
                return self.find_legend(champ)
        except Exception:
            pass
        return None

    # ------------------------------------------------------------------
    # Deck pool builder
    # ------------------------------------------------------------------

    def get_deck_pool(self, query: str, legend_meta: Optional[Dict] = None) -> Dict[str, Any]:
        """
        Return color-filtered card pool bucketed by type + 3 battlefield picks.
        Champion units for the selected legend are ALWAYS included.
        """
        legend_colors: Set[str] = set()
        champ_name: Optional[str] = None

        if legend_meta:
            legend_colors = self.get_legend_rune_colors(legend_meta)
            champ_name    = self.get_champion_name(legend_meta)

        pool: Dict[str, List[Dict]] = {
            "Unit":             [],
            "Spell (Action)":   [],
            "Spell (Reaction)": [],
            "Gear":             [],
            "Rune":             [],
        }

        q_tokens = Counter((
            query + " " + (legend_meta.get("ability", "") if legend_meta else "")
        ).lower().split())

        scored = []
        for doc in self.corpus:
            m = doc["meta"]
            if m.get("type") not in DECK_LEGAL_TYPES:
                continue

            # Exclude sanctioned-banned cards
            if m.get("name", "").lower().strip() in BANNED_CARDS:
                continue

            # Always include champion's own unit cards regardless of rune filter
            is_champion_unit = (
                champ_name and
                m.get("type") == "Unit" and
                champ_name in m.get("name", "").lower()
            )

            if not is_champion_unit and legend_colors:
                # Filter out cards that require colors outside the legend's identity
                card_colors = m.get("rune_colors", set())
                if card_colors and not (card_colors & legend_colors):
                    continue

            d_tokens = Counter(doc["text"].lower().split())
            score    = sum((q_tokens & d_tokens).values())
            # Boost champion unit cards to top
            if is_champion_unit:
                score += 100
            scored.append((score, doc))

        scored.sort(key=lambda x: x[0], reverse=True)

        for _, doc in scored[:80]:
            m  = doc["meta"]
            dt = m.get("display_type", m.get("type", "Unit"))
            bucket = dt if dt in pool else "Unit"
            if len(pool[bucket]) < 15:
                pool[bucket].append(m)

        battlefields = self._recommend_battlefields(legend_meta, query)

        return {
            "deck_pool":     pool,
            "battlefields":  battlefields,
            "legend_colors": legend_colors,
            "champ_name":    champ_name,
        }

    def _recommend_battlefields(self, legend_meta: Optional[Dict], query: str) -> List[Dict]:
        legend_ability = legend_meta.get("ability", "") if legend_meta else ""
        q_tokens = Counter((query + " " + legend_ability).lower().split())

        bf_scored = []
        for doc in self.corpus:
            if doc["meta"].get("type") != "Battlefield":
                continue
            if doc["meta"].get("name", "").lower().strip() in BANNED_BATTLEFIELDS:
                continue
            d_tokens = Counter(doc["text"].lower().split())
            score    = sum((q_tokens & d_tokens).values())
            bf_scored.append((score, doc["meta"]))

        bf_scored.sort(key=lambda x: x[0], reverse=True)
        seen: set = set()
        result = []
        for _, m in bf_scored:
            name = m.get("name", "")
            if name and name not in seen:
                seen.add(name)
                result.append(m)
            if len(result) == 3:
                break

        # Generic fallbacks
        for fallback in ["Hall of Legends", "Navori Fighting Pit", "Trifarian War Camp"]:
            if len(result) >= 3:
                break
            if fallback not in seen:
                card = self.find_card_by_name(fallback)
                if card:
                    result.append(card)
                    seen.add(fallback)

        return result[:3]

    # ------------------------------------------------------------------
    # Context formatters
    # ------------------------------------------------------------------

    def get_card_context(self, query: str, top_k: int = 5, deck_only: bool = False) -> str:
        allowed = DECK_LEGAL_TYPES if deck_only else None
        results = self.hybrid_search_text("riftbound_cards", query, top_k=top_k, allowed_types=allowed)
        if not results:
            return "No relevant cards found."
        lines = []
        for r in results:
            m            = r.get("meta", {})
            display_type = m.get("display_type") or m.get("type", "?")
            lines.append(
                f"- {m.get('name','?')} [{display_type} | {m.get('set','?')} | {m.get('rarity','?')}]"
                f" Keywords: {m.get('keywords','none')} — {m.get('ability','')[:120]}"
            )
        return "\n".join(lines)

    def hybrid_search_text(
        self,
        collection: str,
        query: str,
        top_k: int = 5,
        allowed_types: Optional[set] = None,
        rune_filter: Optional[Set[str]] = None,
    ) -> List[Dict[str, Any]]:
        try:
            hits = self.qdrant.hybrid_search(collection, query_vector=[], top_k=top_k)
            if hits:
                return hits
        except Exception:
            pass

        q_tokens = Counter(query.lower().split())
        scored   = []
        for doc in self.corpus:
            m = doc["meta"]
            if allowed_types and m.get("type") not in allowed_types:
                continue
            if rune_filter is not None:
                card_colors = m.get("rune_colors", set())
                if card_colors and not (card_colors & rune_filter):
                    continue
            d_tokens = Counter(doc["text"].lower().split())
            score    = sum((q_tokens & d_tokens).values())
            if score > 0:
                scored.append((score, doc))
        scored.sort(key=lambda x: x[0], reverse=True)
        return [s[1] for s in scored[:top_k]]

    def find_card_by_name(self, name: str) -> Optional[Dict]:
        name_lower = name.lower()
        for doc in self.corpus:
            if doc["meta"].get("name", "").lower() == name_lower:
                return doc["meta"]
        return None


