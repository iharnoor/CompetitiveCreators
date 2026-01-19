from __future__ import annotations

import re
from datetime import datetime
from typing import List, Optional

import requests

from .models import ContentItem


class InstagramCollector:
    """
    Instagram collector with multiple fallback methods:
    1. Instaloader library (most reliable)
    2. Web scraping fallback
    """

    USER_AGENT = (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0 Safari/537.36"
    )

    def __init__(self, max_results: int = 15) -> None:
        self.max_results = max_results
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": self.USER_AGENT})
        self._instaloader = None

    def _get_instaloader(self):
        """Lazy-load instaloader to avoid import errors if not installed."""
        if self._instaloader is None:
            try:
                import instaloader
                self._instaloader = instaloader.Instaloader(
                    download_pictures=False,
                    download_videos=False,
                    download_video_thumbnails=False,
                    download_geotags=False,
                    download_comments=False,
                    save_metadata=False,
                    compress_json=False,
                )
            except ImportError:
                self._instaloader = False  # Mark as unavailable
        return self._instaloader if self._instaloader else None

    def fetch_user_posts(
        self,
        category: str,
        creator: str,
        username: str,
    ) -> List[ContentItem]:
        """Fetch posts using instaloader, with web scraping fallback."""
        # Try instaloader first (more reliable)
        posts = self._fetch_with_instaloader(username)

        # Fallback to web scraping if instaloader fails
        if not posts:
            posts = self._scrape_profile(username)

        items: List[ContentItem] = []
        for p in posts[: self.max_results]:
            normalized = self._normalize_post(category, creator, p)
            if normalized:
                items.append(normalized)
        return items

    def _fetch_with_instaloader(self, username: str) -> List[dict]:
        """Use instaloader library to fetch posts."""
        loader = self._get_instaloader()
        if not loader:
            return []

        try:
            import instaloader
            profile = instaloader.Profile.from_username(loader.context, username)
            posts = []

            for i, post in enumerate(profile.get_posts()):
                if i >= self.max_results:
                    break
                posts.append({
                    "shortcode": post.shortcode,
                    "caption": post.caption or "",
                    "timestamp": post.date_utc,
                    "likes": post.likes,
                    "comments": post.comments,
                    "views": post.video_view_count if post.is_video else None,
                    "is_video": post.is_video,
                    "url": f"https://www.instagram.com/p/{post.shortcode}/",
                })
            return posts
        except Exception as e:
            print(f"Instaloader failed for {username}: {e}")
            return []

    def _scrape_profile(self, username: str) -> List[dict]:
        """Fallback web scraping method."""
        url = f"https://www.instagram.com/{username}/"
        try:
            resp = self.session.get(url, timeout=10)
            resp.raise_for_status()
            html = resp.text

            # Try multiple patterns for data extraction
            patterns = [
                r'"edge_owner_to_timeline_media":\s*({.*?})\s*[,}]',
                r'"edge_felix_video_timeline":\s*({.*?})\s*[,}]',
            ]

            for pattern in patterns:
                match = re.search(pattern, html)
                if match:
                    import json
                    try:
                        media_obj = json.loads("{" + match.group(1) + "}")
                        edges = media_obj.get("edges") or []
                        return [edge.get("node") or {} for edge in edges]
                    except json.JSONDecodeError:
                        continue
            return []
        except Exception as e:
            print(f"Web scraping failed for {username}: {e}")
            return []

    def _normalize_post(
        self,
        category: str,
        creator: str,
        node: dict,
    ) -> Optional[ContentItem]:
        """Normalize post data from either instaloader or web scraping."""
        # Handle instaloader format
        if "shortcode" in node and "timestamp" in node:
            return ContentItem(
                category=category,
                creator=creator,
                platform="instagram",
                content_id=node["shortcode"],
                title=None,
                caption=node.get("caption", ""),
                published_at=node.get("timestamp"),
                views=node.get("views"),
                likes=node.get("likes"),
                comments=node.get("comments"),
                shares=None,
                url=node.get("url", f"https://www.instagram.com/p/{node['shortcode']}/"),
            )

        # Handle web scraping format
        shortcode = node.get("shortcode")
        if not shortcode:
            return None

        caption_edges = (
            (node.get("edge_media_to_caption") or {}).get("edges") or []
        )
        caption_text = ""
        if caption_edges:
            caption_text = caption_edges[0].get("node", {}).get("text", "") or ""

        taken_at_timestamp = node.get("taken_at_timestamp")
        published_at = None
        if taken_at_timestamp:
            try:
                published_at = datetime.utcfromtimestamp(taken_at_timestamp)
            except (ValueError, TypeError):
                published_at = None

        views = None
        if node.get("is_video"):
            views = node.get("video_view_count")

        likes = None
        edge_liked_by = node.get("edge_liked_by") or node.get("edge_media_preview_like")
        if edge_liked_by:
            likes = edge_liked_by.get("count")

        comments = None
        edge_comments = node.get("edge_media_to_comment")
        if edge_comments:
            comments = edge_comments.get("count")

        return ContentItem(
            category=category,
            creator=creator,
            platform="instagram",
            content_id=str(node.get("id") or shortcode),
            title=None,
            caption=caption_text,
            published_at=published_at,
            views=views,
            likes=likes,
            comments=comments,
            shares=None,
            url=f"https://www.instagram.com/p/{shortcode}/",
        )
