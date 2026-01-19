from dataclasses import dataclass
from datetime import datetime
from typing import Optional


@dataclass
class ContentItem:
    category: str
    creator: str
    platform: str
    content_id: str
    title: Optional[str]
    caption: Optional[str]
    published_at: Optional[datetime]
    views: Optional[int]
    likes: Optional[int]
    comments: Optional[int]
    shares: Optional[int]
    url: str
    content_format: Optional[str] = None
    hook_type: Optional[str] = None
    topic: Optional[str] = None
    engagement_score: Optional[float] = None
    working: Optional[bool] = None
