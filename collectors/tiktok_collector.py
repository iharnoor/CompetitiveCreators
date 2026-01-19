from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import datetime
from typing import List, Optional

import requests

from .models import ContentItem


@dataclass
class _TikTokPost:
    id: str
    desc: str
    create_time: Optional[int]
    stats: dict
    share_url: str


class TikTokCollector:
    """
    TikTok collector with multiple methods:
    1. yt-dlp library (most reliable)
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

    def fetch_creator_posts(
        self,
        category: str,
        creator: str,
        handle: str,
    ) -> List[ContentItem]:
        """Fetch posts using yt-dlp first, then web scraping fallback."""
        # Try yt-dlp first
        posts = self._fetch_with_ytdlp(handle)

        # Fallback to web scraping
        if not posts:
            posts = self._fetch_user_feed(handle)

        items: List[ContentItem] = []
        for p in posts[: self.max_results]:
            normalized = self._normalize_post(category, creator, p)
            if normalized:
                items.append(normalized)
        return items

    def _fetch_with_ytdlp(self, handle: str) -> List[_TikTokPost]:
        """Use yt-dlp to fetch TikTok posts."""
        try:
            import yt_dlp

            ydl_opts = {
                'quiet': True,
                'no_warnings': True,
                'extract_flat': True,
                'playlist_items': f'1-{self.max_results}',
            }

            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                url = f"https://www.tiktok.com/@{handle}"
                info = ydl.extract_info(url, download=False)

                if not info:
                    return []

                posts = []
                entries = info.get('entries', [])

                for entry in entries[:self.max_results]:
                    if entry is None:
                        continue

                    # Get detailed info for each video
                    try:
                        video_info = ydl.extract_info(entry.get('url', ''), download=False)
                        if video_info:
                            posts.append(_TikTokPost(
                                id=str(video_info.get('id', '')),
                                desc=video_info.get('description', '') or video_info.get('title', ''),
                                create_time=video_info.get('timestamp'),
                                stats={
                                    'playCount': video_info.get('view_count'),
                                    'diggCount': video_info.get('like_count'),
                                    'commentCount': video_info.get('comment_count'),
                                    'shareCount': video_info.get('repost_count'),
                                },
                                share_url=video_info.get('webpage_url', f"https://www.tiktok.com/@{handle}/video/{video_info.get('id', '')}")
                            ))
                    except Exception:
                        # If detailed extraction fails, use flat info
                        posts.append(_TikTokPost(
                            id=str(entry.get('id', '')),
                            desc=entry.get('title', ''),
                            create_time=None,
                            stats={},
                            share_url=entry.get('url', '')
                        ))

                return posts

        except ImportError:
            print("yt-dlp not installed, falling back to web scraping")
            return []
        except Exception as e:
            print(f"yt-dlp failed for TikTok @{handle}: {e}")
            return []

    def _fetch_user_feed(self, handle: str) -> List[_TikTokPost]:
        """Fallback web scraping method."""
        url = f"https://www.tiktok.com/@{handle}"
        try:
            resp = self.session.get(url, timeout=15)
            resp.raise_for_status()
            html = resp.text

            # Try multiple patterns for TikTok's embedded data
            patterns = [
                r'id="SIGI_STATE"[^>]*>(.*?)</script>',
                r'id="__UNIVERSAL_DATA_FOR_REHYDRATION__"[^>]*>(.*?)</script>',
                r'"ItemModule":\s*({[^}]+})',
            ]

            for pattern in patterns:
                match = re.search(pattern, html, re.DOTALL)
                if match:
                    try:
                        data = json.loads(match.group(1))
                        item_module = data.get("ItemModule") or data.get("__DEFAULT_SCOPE__", {}).get("webapp.video-detail", {}).get("itemInfo", {})

                        if isinstance(item_module, dict):
                            posts: List[_TikTokPost] = []
                            for item_id, item in item_module.items():
                                if isinstance(item, dict):
                                    posts.append(
                                        _TikTokPost(
                                            id=item_id,
                                            desc=item.get("desc", ""),
                                            create_time=item.get("createTime"),
                                            stats=item.get("stats") or {},
                                            share_url=item.get("shareMeta", {}).get("shareUrl")
                                            or f"https://www.tiktok.com/@{handle}/video/{item_id}",
                                        )
                                    )
                            if posts:
                                return posts
                    except json.JSONDecodeError:
                        continue

            return []
        except Exception as e:
            print(f"Web scraping failed for TikTok @{handle}: {e}")
            return []

    def _normalize_post(
        self,
        category: str,
        creator: str,
        post: _TikTokPost,
    ) -> Optional[ContentItem]:
        published_at = None
        if post.create_time:
            try:
                published_at = datetime.utcfromtimestamp(int(post.create_time))
            except (ValueError, TypeError):
                published_at = None

        stats = post.stats or {}
        views = stats.get("playCount")
        likes = stats.get("diggCount")
        comments = stats.get("commentCount")
        shares = stats.get("shareCount")

        return ContentItem(
            category=category,
            creator=creator,
            platform="tiktok",
            content_id=post.id,
            title=None,
            caption=post.desc,
            published_at=published_at,
            views=views,
            likes=likes,
            comments=comments,
            shares=shares,
            url=post.share_url,
        )
