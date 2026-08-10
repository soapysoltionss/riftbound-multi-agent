"""
meta_context.py — Pulls tournament meta data from riftdecks_tournaments.db
and formats it as a prompt-injectable string for the deck_building agent.
"""
import os
import re
import sqlite3
from typing import Optional

_DB_PATH = os.path.join(os.path.dirname(__file__), "..", "..", "data", "riftdecks_tournaments.db")

_META_KEYWORDS = {
    "unleashed": "Unleashed",
    "spiritforged": "Spiritforged",
    "origins": "Origins",
}


def _detect_meta(query: str) -> Optional[str]:
    """Return the meta name if the query explicitly mentions one."""
    q = query.lower()
    for kw, meta in _META_KEYWORDS.items():
        if kw in q:
            return meta
    return None


def get_meta_context(query: str, top_n: int = 5) -> str:
    """
    Return a formatted string of top legends from meta_legend_summary
    relevant to the query, for injection into LLM prompts.
    """
    db_path = os.path.abspath(_DB_PATH)
    if not os.path.exists(db_path):
        return "Tournament meta data not available."

    try:
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        detected_meta = _detect_meta(query)

        if detected_meta:
            rows = conn.execute(
                """
                SELECT legend, wins, top4, top8, avg_rank, total_appearances
                FROM meta_legend_summary
                WHERE meta = ?
                ORDER BY wins DESC
                LIMIT ?
                """,
                (detected_meta, top_n),
            ).fetchall()
            if rows:
                lines = [f"Top legends in {detected_meta} meta (from {sum(r['total_appearances'] for r in rows)}+ appearances):"]
                for r in rows:
                    lines.append(
                        f"  • {r['legend']}: {r['wins']} wins, {r['top4']} top-4, {r['top8']} top-8, avg rank {r['avg_rank']}"
                    )
                conn.close()
                return "\n".join(lines)

        # No specific meta detected — return summary across all metas
        rows = conn.execute(
            """
            SELECT meta, legend, wins, top4
            FROM meta_legend_summary
            WHERE wins > 0
            ORDER BY wins DESC
            LIMIT ?
            """,
            (top_n * 2,),
        ).fetchall()
        conn.close()

        if not rows:
            return "No tournament results found."

        lines = ["Top legends across all metas (by tournament wins):"]
        for r in rows:
            lines.append(f"  • [{r['meta']}] {r['legend']}: {r['wins']} wins, {r['top4']} top-4")
        return "\n".join(lines)

    except Exception as e:
        return f"Meta data unavailable: {e}"
