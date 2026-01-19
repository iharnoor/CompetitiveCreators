import argparse
import json
from pathlib import Path
from typing import Any, Dict, List

import yaml

from collectors import (
    ContentItem,
    InstagramCollector,
    TikTokCollector,
    TwitterCollector,
)
from collectors.youtube_ytdlp_collector import YouTubeDLPCollector
from classification import classify_content, set_db_path
from working import compute_working_content, update_db_with_working


def load_config(path: Path) -> Dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def run_collectors(config: Dict[str, Any]) -> List[ContentItem]:
    # Initialize collectors lazily - only when needed
    yt_collector = None
    ig_collector = None
    tt_collector = None
    tw_collector = None

    items: List[ContentItem] = []

    for category_cfg in config.get("categories", []):
        category_name = category_cfg.get("name")
        for creator_cfg in category_cfg.get("creators", []):
            creator_name = creator_cfg.get("name")
            print(f"Collecting content for {creator_name} in {category_name}...")

            channel_id = creator_cfg.get("youtube_channel_id")
            if channel_id:
                if yt_collector is None:
                    yt_collector = YouTubeDLPCollector()
                try:
                    yt_items = yt_collector.fetch_channel_videos(
                        category=category_name,
                        creator=creator_name,
                        channel_id=channel_id,
                    )
                    items.extend(yt_items)
                    print(f"  YouTube: {len(yt_items)} videos")
                except Exception as e:
                    print(f"  YouTube failed: {e}")

            ig_handle = creator_cfg.get("instagram_handle")
            if ig_handle:
                if ig_collector is None:
                    ig_collector = InstagramCollector()
                try:
                    ig_items = ig_collector.fetch_user_posts(
                        category=category_name,
                        creator=creator_name,
                        username=ig_handle,
                    )
                    items.extend(ig_items)
                    print(f"  Instagram: {len(ig_items)} posts")
                except Exception as e:
                    print(f"  Instagram failed: {e}")

            tt_handle = creator_cfg.get("tiktok_handle")
            if tt_handle:
                if tt_collector is None:
                    tt_collector = TikTokCollector()
                try:
                    tt_items = tt_collector.fetch_creator_posts(
                        category=category_name,
                        creator=creator_name,
                        handle=tt_handle,
                    )
                    items.extend(tt_items)
                    print(f"  TikTok: {len(tt_items)} posts")
                except Exception as e:
                    print(f"  TikTok failed: {e}")

            tw_handle = creator_cfg.get("twitter_handle")
            if tw_handle:
                if tw_collector is None:
                    tw_collector = TwitterCollector()
                try:
                    tw_items = tw_collector.fetch_user_tweets(
                        category=category_name,
                        creator=creator_name,
                        username=tw_handle,
                    )
                    items.extend(tw_items)
                    print(f"  Twitter: {len(tw_items)} tweets")
                except Exception as e:
                    print(f"  Twitter failed: {e}")

    print(f"\nTotal collected: {len(items)} content items")
    return items


def content_item_to_dict(item: ContentItem) -> Dict[str, Any]:
    return {
        "category": item.category,
        "creator": item.creator,
        "platform": item.platform,
        "content_id": item.content_id,
        "title": item.title,
        "caption": item.caption,
        "published_at": item.published_at.isoformat() if item.published_at else None,
        "views": item.views,
        "likes": item.likes,
        "comments": item.comments,
        "shares": item.shares,
        "url": item.url,
        "content_format": item.content_format,
        "hook_type": item.hook_type,
        "topic": item.topic,
        "engagement_score": item.engagement_score,
        "working": item.working,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Collect normalized creator content.")
    parser.add_argument(
        "--config",
        type=str,
        default="config.yaml",
        help="Path to config.yaml",
    )
    parser.add_argument(
        "--output",
        type=str,
        default="-",
        help="Output file path, or '-' for stdout (JSON).",
    )
    parser.add_argument(
        "--db",
        type=str,
        default="content.db",
        help="Path to SQLite database file for storing classifications.",
    )
    args = parser.parse_args()

    config_path = Path(args.config)
    db_path = Path(args.db) if args.db else Path("content.db")

    # Configure DB path for classification storage.
    set_db_path(db_path)

    config = load_config(config_path)
    items = run_collectors(config)

    # Classify and persist each post, then compute working content.
    classified_items = [classify_content(i) for i in items]
    working_items = compute_working_content(classified_items)
    update_db_with_working(working_items)

    serialized = [content_item_to_dict(i) for i in working_items]

    if args.output == "-":
        print(json.dumps(serialized, indent=2))
    else:
        out_path = Path(args.output)
        out_path.write_text(json.dumps(serialized, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
