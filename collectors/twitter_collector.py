from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import datetime
from typing import List, Optional

import requests

from .models import ContentItem


@dataclass
class _Tweet:
    id: str
    text: str
    created_at: Optional[datetime]
    views: Optional[int]
    likes: Optional[int]
    retweets: Optional[int]
    replies: Optional[int]
    url: str


class TwitterCollector:
    """
    Twitter/X collector using multiple methods:
    1. yt-dlp library (most reliable for public profiles)
    2. Nitter instances as fallback (open-source Twitter frontend)
    3. Direct web scraping as last resort
    """

    USER_AGENT = (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0 Safari/537.36"
    )

    # Nitter instances that might be available
    NITTER_INSTANCES = [
        "nitter.net",
        "nitter.privacydev.net",
        "nitter.poast.org",
    ]

    def __init__(self, max_results: int = 15) -> None:
        self.max_results = max_results
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": self.USER_AGENT})

    def fetch_user_tweets(
        self,
        category: str,
        creator: str,
        username: str,
    ) -> List[ContentItem]:
        """Fetch tweets using multiple methods with fallbacks."""
        # Try yt-dlp first
        tweets = self._fetch_with_ytdlp(username)

        # Fallback to Nitter
        if not tweets:
            tweets = self._fetch_from_nitter(username)

        items: List[ContentItem] = []
        for tweet in tweets[: self.max_results]:
            normalized = self._normalize_tweet(category, creator, tweet)
            if normalized:
                items.append(normalized)
        return items

    def _fetch_with_ytdlp(self, username: str) -> List[_Tweet]:
        """Use yt-dlp to fetch tweets."""
        try:
            import yt_dlp

            ydl_opts = {
                'quiet': True,
                'no_warnings': True,
                'extract_flat': True,
                'playlist_items': f'1-{self.max_results}',
            }

            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                url = f"https://twitter.com/{username}"
                info = ydl.extract_info(url, download=False)

                if not info:
                    return []

                tweets = []
                entries = info.get('entries', [])

                for entry in entries[:self.max_results]:
                    if entry is None:
                        continue

                    try:
                        # Get detailed info if available
                        tweet_url = entry.get('url', '')
                        if tweet_url:
                            video_info = ydl.extract_info(tweet_url, download=False)
                            if video_info:
                                # Parse timestamp
                                created_at = None
                                timestamp = video_info.get('timestamp')
                                if timestamp:
                                    try:
                                        created_at = datetime.utcfromtimestamp(timestamp)
                                    except (ValueError, TypeError):
                                        pass

                                tweets.append(_Tweet(
                                    id=str(video_info.get('id', '')),
                                    text=video_info.get('description', '') or video_info.get('title', ''),
                                    created_at=created_at,
                                    views=video_info.get('view_count'),
                                    likes=video_info.get('like_count'),
                                    retweets=video_info.get('repost_count'),
                                    replies=video_info.get('comment_count'),
                                    url=video_info.get('webpage_url', tweet_url)
                                ))
                                continue
                    except Exception:
                        pass

                    # Use basic info if detailed extraction fails
                    tweets.append(_Tweet(
                        id=str(entry.get('id', '')),
                        text=entry.get('title', ''),
                        created_at=None,
                        views=None,
                        likes=None,
                        retweets=None,
                        replies=None,
                        url=entry.get('url', f"https://twitter.com/{username}/status/{entry.get('id', '')}")
                    ))

                return tweets

        except ImportError:
            print("yt-dlp not installed, falling back to Nitter")
            return []
        except Exception as e:
            print(f"yt-dlp failed for Twitter @{username}: {e}")
            return []

    def _fetch_from_nitter(self, username: str) -> List[_Tweet]:
        """Fallback: Fetch from Nitter instances."""
        for instance in self.NITTER_INSTANCES:
            try:
                url = f"https://{instance}/{username}"
                resp = self.session.get(url, timeout=10)
                if resp.status_code != 200:
                    continue

                html = resp.text
                tweets = self._parse_nitter_html(html, username)
                if tweets:
                    return tweets

            except Exception as e:
                print(f"Nitter {instance} failed for @{username}: {e}")
                continue

        return []

    def _parse_nitter_html(self, html: str, username: str) -> List[_Tweet]:
        """Parse tweets from Nitter HTML."""
        tweets = []

        # Find tweet containers
        tweet_pattern = r'<div class="timeline-item[^"]*"[^>]*>(.*?)</div>\s*</div>\s*</div>'
        tweet_matches = re.findall(tweet_pattern, html, re.DOTALL)

        for match in tweet_matches[:self.max_results]:
            try:
                # Extract tweet ID from link
                id_match = re.search(r'/status/(\d+)', match)
                if not id_match:
                    continue
                tweet_id = id_match.group(1)

                # Extract text
                text_match = re.search(r'<div class="tweet-content[^"]*"[^>]*>(.*?)</div>', match, re.DOTALL)
                text = ""
                if text_match:
                    text = re.sub(r'<[^>]+>', '', text_match.group(1)).strip()

                # Extract stats
                likes = self._extract_stat(match, r'icon-heart[^"]*"[^>]*></span>\s*(\d+[,.\d]*)')
                retweets = self._extract_stat(match, r'icon-retweet[^"]*"[^>]*></span>\s*(\d+[,.\d]*)')
                replies = self._extract_stat(match, r'icon-comment[^"]*"[^>]*></span>\s*(\d+[,.\d]*)')

                # Extract date
                date_match = re.search(r'<span class="tweet-date"[^>]*><a[^>]*title="([^"]+)"', match)
                created_at = None
                if date_match:
                    try:
                        date_str = date_match.group(1)
                        # Nitter format: "Jan 15, 2024 · 3:45 PM UTC"
                        created_at = datetime.strptime(date_str.split('·')[0].strip(), "%b %d, %Y")
                    except (ValueError, IndexError):
                        pass

                tweets.append(_Tweet(
                    id=tweet_id,
                    text=text,
                    created_at=created_at,
                    views=None,  # Nitter doesn't show view counts
                    likes=likes,
                    retweets=retweets,
                    replies=replies,
                    url=f"https://twitter.com/{username}/status/{tweet_id}"
                ))

            except Exception:
                continue

        return tweets

    def _extract_stat(self, html: str, pattern: str) -> Optional[int]:
        """Extract a numeric stat from HTML using regex."""
        match = re.search(pattern, html)
        if match:
            try:
                # Handle formats like "1,234" or "1.2K"
                value_str = match.group(1).replace(',', '')
                if 'K' in value_str.upper():
                    return int(float(value_str.upper().replace('K', '')) * 1000)
                elif 'M' in value_str.upper():
                    return int(float(value_str.upper().replace('M', '')) * 1000000)
                return int(value_str)
            except (ValueError, AttributeError):
                pass
        return None

    def _normalize_tweet(
        self,
        category: str,
        creator: str,
        tweet: _Tweet,
    ) -> Optional[ContentItem]:
        """Normalize tweet to ContentItem."""
        if not tweet.id:
            return None

        # Calculate engagement score if we have metrics
        engagement_score = None
        if tweet.likes is not None and tweet.views is not None and tweet.views > 0:
            engagement_score = (
                (tweet.likes or 0) * 1.0 +
                (tweet.replies or 0) * 2.0 +
                (tweet.retweets or 0) * 3.0
            ) / tweet.views * 1000

        return ContentItem(
            category=category,
            creator=creator,
            platform="twitter",
            content_id=tweet.id,
            title=None,
            caption=tweet.text,
            published_at=tweet.created_at,
            views=tweet.views,
            likes=tweet.likes,
            comments=tweet.replies,
            shares=tweet.retweets,
            url=tweet.url,
            engagement_score=engagement_score,
        )
