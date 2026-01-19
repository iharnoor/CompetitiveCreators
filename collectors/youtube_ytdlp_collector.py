from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from .models import ContentItem


class YouTubeDLPCollector:
    """
    YouTube collector using yt-dlp (no API key needed).
    Falls back to web scraping if yt-dlp unavailable.
    """

    def __init__(self, max_results: int = 15) -> None:
        self.max_results = max_results

    def fetch_channel_videos(
        self,
        category: str,
        creator: str,
        channel_id: str,
    ) -> List[ContentItem]:
        """Fetch videos using yt-dlp."""
        try:
            import yt_dlp

            ydl_opts = {
                'quiet': True,
                'no_warnings': True,
                'extract_flat': 'in_playlist',
                'playlist_items': f'1-{self.max_results}',
                'skip_download': True,
            }

            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                # Handle different channel ID formats
                if channel_id.startswith('@'):
                    # Already has @, use as-is
                    url = f"https://www.youtube.com/{channel_id}/videos"
                elif channel_id.startswith('UC'):
                    # Channel ID format
                    url = f"https://www.youtube.com/channel/{channel_id}/videos"
                else:
                    # Plain handle, add @
                    url = f"https://www.youtube.com/@{channel_id}/videos"

                try:
                    info = ydl.extract_info(url, download=False)
                except Exception as e:
                    # If first attempt fails, try alternate format
                    if channel_id.startswith('@'):
                        # Try without @
                        url = f"https://www.youtube.com/channel/{channel_id[1:]}/videos"
                    else:
                        # Try with @
                        url = f"https://www.youtube.com/@{channel_id}/videos"
                    info = ydl.extract_info(url, download=False)

                if not info:
                    print(f"No info found for {channel_id}")
                    return []

                entries = info.get('entries', [])
                items: List[ContentItem] = []

                for i, entry in enumerate(entries[:self.max_results]):
                    if entry is None:
                        continue

                    # Get detailed info for each video
                    try:
                        video_url = entry.get('url') or entry.get('webpage_url') or f"https://www.youtube.com/watch?v={entry.get('id')}"

                        # Extract detailed metadata
                        video_info = ydl.extract_info(video_url, download=False)

                        if not video_info:
                            continue

                        # Parse timestamp
                        published_at = None
                        timestamp = video_info.get('timestamp') or video_info.get('upload_date')
                        if timestamp:
                            try:
                                if isinstance(timestamp, str):
                                    # Format: YYYYMMDD
                                    published_at = datetime.strptime(timestamp, '%Y%m%d')
                                else:
                                    published_at = datetime.utcfromtimestamp(timestamp)
                            except (ValueError, TypeError):
                                pass

                        # Get description (caption)
                        description = video_info.get('description', '')
                        if description and len(description) > 500:
                            description = description[:500] + '...'

                        # Calculate engagement score
                        views = video_info.get('view_count', 0) or 0
                        likes = video_info.get('like_count', 0) or 0
                        comments = video_info.get('comment_count', 0) or 0

                        engagement_score = None
                        if views > 0:
                            engagement_score = (likes * 1.0 + comments * 2.0) / views * 1000

                        items.append(ContentItem(
                            category=category,
                            creator=creator,
                            platform="youtube",
                            content_id=video_info.get('id', ''),
                            title=video_info.get('title', ''),
                            caption=description,
                            published_at=published_at,
                            views=views,
                            likes=likes,
                            comments=comments,
                            shares=None,
                            url=video_info.get('webpage_url', video_url),
                            engagement_score=engagement_score,
                        ))

                    except Exception as e:
                        print(f"Failed to get video details: {e}")
                        # Use basic info if detailed extraction fails
                        if entry.get('id'):
                            items.append(ContentItem(
                                category=category,
                                creator=creator,
                                platform="youtube",
                                content_id=entry.get('id', ''),
                                title=entry.get('title', ''),
                                caption=entry.get('description', ''),
                                published_at=None,
                                views=None,
                                likes=None,
                                comments=None,
                                shares=None,
                                url=f"https://www.youtube.com/watch?v={entry.get('id')}",
                            ))

                print(f"Collected {len(items)} YouTube videos for {creator}")
                return items

        except ImportError:
            print("yt-dlp not installed")
            return []
        except Exception as e:
            print(f"YouTube collection failed for {creator}: {e}")
            return []
