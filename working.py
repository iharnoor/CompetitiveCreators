from __future__ import annotations

from collections import defaultdict
from statistics import median
from typing import Dict, List, Tuple

import sqlite3

from collectors.models import ContentItem
import classification as _cls


def _compute_engagement_score(item: ContentItem) -> float:
    views = item.views or 0
    likes = item.likes or 0
    comments = item.comments or 0
    shares = item.shares or 0
    return views * 0.2 + likes * 1.0 + comments * 2.0 + shares * 3.0


def compute_working_content(items: List[ContentItem]) -> List[ContentItem]:
    """
    Compute engagement score and working flag per creator per platform.

    Engagement score:
        views * 0.2 + likes * 1 + comments * 2 + shares * 3

    A post is "working" if:
        engagement_score > 1.5 × creator's median engagement
    calculated per (creator, platform) group.
    """
    if not items:
        return items

    # First compute engagement scores for each item.
    for item in items:
        item.engagement_score = _compute_engagement_score(item)

    # Group scores per (creator, platform) to compute medians.
    groups: Dict[Tuple[str, str], List[float]] = defaultdict(list)
    for item in items:
        if item.engagement_score is not None:
            key = (item.creator, item.platform)
            groups[key].append(item.engagement_score)

    baselines: Dict[Tuple[str, str], float] = {}
    for key, scores in groups.items():
        if scores:
            baselines[key] = float(median(scores))

    # Mark working posts using 1.5x median threshold.
    for item in items:
        key = (item.creator, item.platform)
        baseline = baselines.get(key)
        if baseline is None or item.engagement_score is None:
            item.working = False
        else:
            item.working = item.engagement_score > 1.5 * baseline

    return items


def update_db_with_working(items: List[ContentItem]) -> None:
    """
    Persist engagement_score and working flag to the SQLite database
    for the given items.
    """
    if not items:
        return

    db_path_str = str(_cls.DB_PATH)
    conn = sqlite3.connect(db_path_str)
    try:
        # Ensure table and columns exist.
        _cls._ensure_table(conn)  # type: ignore[attr-defined]

        for item in items:
            conn.execute(
                """
                UPDATE content
                SET engagement_score = ?, working = ?
                WHERE category = ? AND creator = ? AND platform = ? AND content_id = ?
                """,
                (
                    item.engagement_score,
                    int(item.working) if item.working is not None else None,
                    item.category,
                    item.creator,
                    item.platform,
                    item.content_id,
                ),
            )
        conn.commit()
    finally:
        conn.close()

