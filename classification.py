from __future__ import annotations

import os
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Optional

from collectors.models import ContentItem


DB_PATH = Path(os.getenv("CONTENT_DB_PATH", "content.db"))


def set_db_path(path: Path) -> None:
    """Configure the SQLite database path used for storage."""
    global DB_PATH
    DB_PATH = path


def classify_content(post: ContentItem) -> ContentItem:
    """
    Classify a post using only its title/caption text.

    Returns the same ContentItem instance enriched with:
      - content_format
      - hook_type
      - topic
    and persists it to the SQLite database.
    """
    text_parts = []
    if post.title:
        text_parts.append(post.title)
    if post.caption:
        text_parts.append(post.caption)
    full_text = " ".join(text_parts).strip()
    lower = full_text.lower()

    post.content_format = _infer_content_format(lower)
    post.hook_type = _infer_hook_type(lower)
    post.topic = _infer_topic(lower)

    _store_in_db(post)
    return post


def _infer_content_format(text: str) -> str:
    if not text:
        return "Personal"

    # Case study first since it's very specific.
    if "case study" in text or "case-study" in text:
        return "CaseStudy"

    # Tutorials and how-to content.
    if text.startswith("how to ") or "how to " in text:
        return "Tutorial"
    if "tutorial" in text or "guide" in text or "step by step" in text or "step-by-step" in text:
        return "Tutorial"

    # Story / personal narrative.
    if "story time" in text or "storytime" in text:
        return "Story"
    if "my story" in text or "my journey" in text or "from zero to" in text:
        return "Story"

    # Explanations / breakdowns.
    if "breakdown" in text or "explained" in text or "deep dive" in text or "deep-dive" in text:
        return "Breakdown"

    # Opinion pieces.
    if "unpopular opinion" in text or "my opinion" in text or "in my opinion" in text:
        return "Opinion"
    if "i think" in text or "i believe" in text or "i feel like" in text:
        return "Opinion"

    # News / updates.
    if "breaking" in text or "update" in text or "announcing" in text or "just dropped" in text:
        return "News"
    if "launching" in text or "we're live" in text or "now available" in text:
        return "News"

    # Memes / humorous content.
    if "meme" in text or "lol" in text or "😂" in text or "🤣" in text:
        return "Meme"
    if "relatable" in text and "meme" in text:
        return "Meme"

    # Case study based on results wording.
    if "results" in text or "case study" in text or "case-study" in text:
        return "CaseStudy"

    # Personal reflections.
    if "my experience" in text or "what i learned" in text or "lessons learned" in text:
        return "Personal"

    return "Personal"


def _infer_hook_type(text: str) -> str:
    if not text:
        return "Curiosity"

    hook_zone = text[:160]

    # Contrarian hooks.
    if "unpopular opinion" in hook_zone:
        return "Contrarian"
    if "everyone says" in hook_zone and "but" in hook_zone:
        return "Contrarian"
    if "actually wrong" in hook_zone or "everyone is wrong" in hook_zone:
        return "Contrarian"

    # Shock hooks.
    if "you won't believe" in hook_zone or "you wont believe" in hook_zone:
        return "Shock"
    if "i can't believe" in hook_zone or "this is insane" in hook_zone or "this is crazy" in hook_zone:
        return "Shock"
    if "insane" in hook_zone or "crazy" in hook_zone or "shocking" in hook_zone:
        return "Shock"

    # Fear hooks.
    if "warning" in hook_zone or "read this before" in hook_zone:
        return "Fear"
    if "mistakes" in hook_zone or "biggest mistake" in hook_zone or "common mistakes" in hook_zone:
        return "Fear"
    if "avoid this" in hook_zone or "stop doing this" in hook_zone or "never do this" in hook_zone:
        return "Fear"
    if "red flag" in hook_zone or "red flags" in hook_zone:
        return "Fear"

    # Opportunity hooks.
    if "how to" in hook_zone or "here's how" in hook_zone or "here is how" in hook_zone:
        return "Opportunity"
    if "get hired" in hook_zone or "land your" in hook_zone or "land a job" in hook_zone:
        return "Opportunity"
    if "make money" in hook_zone or "earn more" in hook_zone or "level up" in hook_zone:
        return "Opportunity"
    if "opportunity" in hook_zone or "now is the best time" in hook_zone:
        return "Opportunity"

    # Authority hooks.
    if "as a " in hook_zone:
        return "Authority"
    if "after 10 years" in hook_zone or "after 5 years" in hook_zone:
        return "Authority"
    if "here's what you need to know" in hook_zone or "here is what you need to know" in hook_zone:
        return "Authority"

    # Curiosity hooks (questions, open loops).
    if "what if" in hook_zone or "no one talks about" in hook_zone or "nobody talks about" in hook_zone:
        return "Curiosity"
    first_sentence = hook_zone.split(".")[0]
    if "?" in first_sentence:
        return "Curiosity"

    return "Curiosity"


def _infer_topic(text: str) -> str:
    if not text:
        return "general"

    # Simple keyword-based topic detection. First match wins.
    topic_keywords = [
        (
            "visas",
            [
                "visa",
                "h1b",
                "h-1b",
                "f1",
                "f-1",
                "green card",
                "immigration",
                "work permit",
            ],
        ),
        (
            "internships",
            [
                "internship",
                "intern role",
                "summer intern",
                "off-cycle intern",
                "return offer",
            ],
        ),
        (
            "DSA",
            [
                "dsa",
                "data structures",
                "algorithms",
                "binary tree",
                "linked list",
                "dynamic programming",
                "leetcode",
                "coding interview",
            ],
        ),
        (
            "AI tools",
            [
                "chatgpt",
                "gpt-4",
                "gpt4",
                "llm",
                "ai tool",
                "ai tools",
                "prompt engineering",
                "prompting",
                "midjourney",
                "stable diffusion",
                "copilot",
            ],
        ),
        (
            "startup ideas",
            [
                "startup",
                "startup idea",
                "business idea",
                "saas",
                "founder",
                "mrr",
                "side hustle",
            ],
        ),
        (
            "careers",
            [
                "job search",
                "get hired",
                "resume",
                "cv",
                "cover letter",
                "interview tips",
            ],
        ),
        (
            "productivity",
            [
                "productivity",
                "time management",
                "focus",
                "deep work",
                "habits",
            ],
        ),
    ]

    for label, keywords in topic_keywords:
        for kw in keywords:
            if kw in text:
                return label

    return "general"


def _store_in_db(post: ContentItem) -> None:
    db_path_str = str(DB_PATH)
    conn = sqlite3.connect(db_path_str)
    try:
        _ensure_table(conn)
        published_at_value: Optional[str]
        if post.published_at and isinstance(post.published_at, datetime):
            published_at_value = post.published_at.isoformat()
        else:
            published_at_value = None

        conn.execute(
            """
            INSERT INTO content (
                category,
                creator,
                platform,
                content_id,
                title,
                caption,
                published_at,
                views,
                likes,
                comments,
                shares,
                url,
                content_format,
                hook_type,
                topic,
                engagement_score,
                working
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                post.category,
                post.creator,
                post.platform,
                post.content_id,
                post.title,
                post.caption,
                published_at_value,
                post.views,
                post.likes,
                post.comments,
                post.shares,
                post.url,
                post.content_format,
                post.hook_type,
                post.topic,
                post.engagement_score,
                int(post.working) if post.working is not None else None,
            ),
        )
        conn.commit()
    finally:
        conn.close()


def _ensure_table(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS content (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            category TEXT,
            creator TEXT,
            platform TEXT,
            content_id TEXT,
            title TEXT,
            caption TEXT,
            published_at TEXT,
            views INTEGER,
            likes INTEGER,
            comments INTEGER,
            shares INTEGER,
            url TEXT,
            content_format TEXT,
            hook_type TEXT,
            topic TEXT,
            engagement_score REAL,
            working INTEGER
        )
        """
    )

    # Ensure newer columns exist when using an older DB.
    existing_cols = {
        row[1] for row in conn.execute("PRAGMA table_info(content)").fetchall()
    }
    if "engagement_score" not in existing_cols:
        conn.execute("ALTER TABLE content ADD COLUMN engagement_score REAL")
    if "working" not in existing_cols:
        conn.execute("ALTER TABLE content ADD COLUMN working INTEGER")
