from __future__ import annotations

from collections import Counter, defaultdict
from statistics import median
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple

import sqlite3

import classification as _cls


def generate_content_ideas(
    categories: Optional[Iterable[str]] = None,
    your_creators: Optional[Iterable[str]] = None,
) -> List[Dict[str, Any]]:
    """
    Generate content ideas per category from competitor data.

    - Computes top 5 content formats and topics (by median engagement_score)
      among competitor posts marked as working.
    - Suggests format+topic combinations that work for competitors but have
      not been used by your creators.
    """
    your_set: Set[str] = set(your_creators or [])

    conn = sqlite3.connect(str(_cls.DB_PATH))
    try:
        _cls._ensure_table(conn)  # type: ignore[attr-defined]

        cats: List[str]
        if categories:
            cats = list(categories)
        else:
            rows = conn.execute("SELECT DISTINCT category FROM content").fetchall()
            cats = [r[0] for r in rows if r[0] is not None]

        if not cats:
            return []

        placeholder = ",".join("?" for _ in cats)
        query = f"""
            SELECT
                category,
                creator,
                content_format,
                topic,
                hook_type,
                engagement_score,
                working
            FROM content
            WHERE category IN ({placeholder})
        """
        rows = conn.execute(query, cats).fetchall()
    finally:
        conn.close()

    posts_by_category: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for (
        category,
        creator,
        content_format,
        topic,
        hook_type,
        engagement_score,
        working,
    ) in rows:
        posts_by_category[category].append(
            {
                "category": category,
                "creator": creator,
                "format": content_format,
                "topic": topic,
                "hook_type": hook_type,
                "engagement_score": float(engagement_score)
                if engagement_score is not None
                else None,
                "working": bool(working) if working is not None else False,
            }
        )

    results: List[Dict[str, Any]] = []

    for category in cats:
        posts = posts_by_category.get(category, [])
        if not posts:
            results.append(
                {
                    "category": category,
                    "winning_formats": [],
                    "winning_topics": [],
                    "suggested_content_ideas": [],
                }
            )
            continue

        competitor_posts = [
            p
            for p in posts
            if p["creator"] not in your_set
            and p["working"]
            and p["engagement_score"] is not None
            and p["format"]
            and p["topic"]
        ]
        your_posts = [
            p
            for p in posts
            if p["creator"] in your_set and p["format"] and p["topic"]
        ]

        # Top formats by median engagement.
        format_scores: Dict[str, List[float]] = defaultdict(list)
        for p in competitor_posts:
            format_scores[p["format"]].append(p["engagement_score"])  # type: ignore[arg-type]

        winning_formats = _top_n_with_median(format_scores, key_name="format", n=5)

        # Top topics by median engagement.
        topic_scores: Dict[str, List[float]] = defaultdict(list)
        for p in competitor_posts:
            topic_scores[p["topic"]].append(p["engagement_score"])  # type: ignore[arg-type]

        winning_topics = _top_n_with_median(topic_scores, key_name="topic", n=5)

        # Missing combinations: format+topic that work for competitors but you don't use.
        competitor_combos: Set[Tuple[str, str]] = {
            (p["format"], p["topic"])  # type: ignore[list-item]
            for p in competitor_posts
        }
        your_combos: Set[Tuple[str, str]] = {
            (p["format"], p["topic"])  # type: ignore[list-item]
            for p in your_posts
        }
        missing_combos = competitor_combos - your_combos

        suggested_ideas: List[Dict[str, Any]] = []
        for fmt, topic in sorted(missing_combos):
            relevant = [
                p
                for p in competitor_posts
                if p["format"] == fmt and p["topic"] == topic
            ]
            if not relevant:
                continue

            scores = [p["engagement_score"] for p in relevant if p["engagement_score"] is not None]
            if not scores:
                continue
            combo_median = float(median(scores))

            hooks = [p["hook_type"] for p in relevant if p["hook_type"]]
            hook_type = _most_common_or_default(hooks, default="Curiosity")
            example_hook = _example_hook_for(hook_type, topic)

            suggested_ideas.append(
                {
                    "format": fmt,
                    "topic": topic,
                    "hook_type": hook_type,
                    "example_hook": example_hook,
                    "median_engagement": combo_median,
                }
            )

        # Sort suggested ideas by median engagement descending and keep top few.
        suggested_ideas.sort(
            key=lambda x: x["median_engagement"], reverse=True
        )
        suggested_ideas = suggested_ideas[:10]

        results.append(
            {
                "category": category,
                "winning_formats": winning_formats,
                "winning_topics": winning_topics,
                "suggested_content_ideas": suggested_ideas,
            }
        )

    return results


def _top_n_with_median(
    groups: Dict[str, List[float]],
    key_name: str,
    n: int,
) -> List[Dict[str, Any]]:
    entries: List[Tuple[str, float]] = []
    for name, scores in groups.items():
        if not scores:
            continue
        entries.append((name, float(median(scores))))

    entries.sort(key=lambda x: x[1], reverse=True)
    top_entries = entries[:n]

    return [{key_name: name, "median_engagement": med} for name, med in top_entries]


def _most_common_or_default(values: List[str], default: str) -> str:
    if not values:
        return default
    counter = Counter(values)
    most_common = counter.most_common()
    # Deterministic tie-breaking by alphabetical order.
    max_count = most_common[0][1]
    candidates = sorted([v for v, c in most_common if c == max_count])
    return candidates[0] if candidates else default


def _example_hook_for(hook_type: str, topic: str) -> str:
    t = topic or "this"
    ht = hook_type or "Curiosity"

    if ht == "Shock":
        return f"You won't believe what happens if you focus on {t}."
    if ht == "Curiosity":
        return f"What nobody tells you about {t}."
    if ht == "Authority":
        return f"After years in {t}, here’s what actually works."
    if ht == "Fear":
        return f"Avoid these mistakes most people make with {t}."
    if ht == "Opportunity":
        return f"Here’s how to turn {t} into your unfair advantage."
    if ht == "Contrarian":
        return f"Everyone is wrong about {t} — here’s why."

    # Fallback to curiosity-style hook.
    return f"The hidden truth about {t}."
