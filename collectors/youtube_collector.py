import os
from datetime import datetime
from typing import Iterable, List

import requests

from .models import ContentItem


class YouTubeCollector:
    BASE_URL = "https://www.googleapis.com/youtube/v3"

    def __init__(self, api_key: str | None = None, max_results: int = 20) -> None:
        self.api_key = api_key or os.getenv("YOUTUBE_API_KEY")
        if not self.api_key:
            raise ValueError("YouTube API key not provided. Set YOUTUBE_API_KEY or pass api_key.")
        self.max_results = max_results

    def fetch_channel_videos(
        self,
        category: str,
        creator: str,
        channel_id: str,
    ) -> List[ContentItem]:
        videos = self._list_channel_videos(channel_id)
        return [self._normalize_video(category, creator, v) for v in videos]

    def _list_channel_videos(self, channel_id: str) -> Iterable[dict]:
        # Step 1: get uploads playlist id for the channel
        params = {
            "part": "contentDetails",
            "id": channel_id,
            "key": self.api_key,
        }
        resp = requests.get(f"{self.BASE_URL}/channels", params=params, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        items = data.get("items") or []
        if not items:
            return []
        uploads_playlist_id = items[0]["contentDetails"]["relatedPlaylists"]["uploads"]

        # Step 2: fetch videos from playlist
        params = {
            "part": "snippet,contentDetails",
            "playlistId": uploads_playlist_id,
            "maxResults": self.max_results,
            "key": self.api_key,
        }
        resp = requests.get(f"{self.BASE_URL}/playlistItems", params=params, timeout=10)
        resp.raise_for_status()
        return resp.json().get("items") or []

    def _normalize_video(self, category: str, creator: str, item: dict) -> ContentItem:
        snippet = item.get("snippet", {})
        content_details = item.get("contentDetails", {})
        video_id = content_details.get("videoId") or snippet.get("resourceId", {}).get("videoId", "")
        published_at_raw = snippet.get("publishedAt")
        published_at = None
        if published_at_raw:
            try:
                published_at = datetime.fromisoformat(published_at_raw.replace("Z", "+00:00"))
            except ValueError:
                published_at = None

        return ContentItem(
            category=category,
            creator=creator,
            platform="youtube",
            content_id=video_id,
            title=snippet.get("title"),
            caption=snippet.get("description"),
            published_at=published_at,
            views=None,  # requires extra API call; omit per requirements (no analytics)
            likes=None,
            comments=None,
            shares=None,
            url=f"https://www.youtube.com/watch?v={video_id}" if video_id else "",
        )

