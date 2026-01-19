from __future__ import annotations

import os
import sqlite3
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path
from statistics import mean, median
from typing import Any, Dict, List, Optional

from flask import Flask, jsonify, request, send_from_directory

from classification import DB_PATH, set_db_path
from ideas import generate_content_ideas
from summarizer import generate_summary, extract_key_points


BASE_DIR = Path(__file__).parent


def create_app(
    config_path: Optional[Path] = None,
    db_path: Optional[Path] = None,
) -> Flask:
    app = Flask(__name__, static_folder="static", static_url_path="")

    cfg_path = config_path or Path(os.getenv("CONTENT_CONFIG_PATH", "config.yaml"))
    db_file = db_path or Path(os.getenv("CONTENT_DB_PATH", "content.db"))

    # Configure DB path for all downstream modules.
    set_db_path(db_file)

    @app.route("/")
    def index() -> Any:
        # Serve the static frontend.
        return send_from_directory(app.static_folder, "index.html")

    @app.route("/api/ideas", methods=["GET"])
    def api_ideas() -> Any:
        """
        Generate content ideas from competitor data stored in the DB.

        Query params:
          - categories: comma-separated list, e.g. "study_abroad,software_dev"
          - your_creators: comma-separated list of your creator names
        """
        categories_param = request.args.get("categories")
        your_creators_param = request.args.get("your_creators")

        categories: Optional[List[str]]
        if categories_param:
            categories = [c.strip() for c in categories_param.split(",") if c.strip()]
        else:
            categories = None

        your_creators: Optional[List[str]]
        if your_creators_param:
            your_creators = [
                c.strip() for c in your_creators_param.split(",") if c.strip()
            ]
        else:
            your_creators = None

        data: List[Dict[str, Any]] = generate_content_ideas(
            categories=categories,
            your_creators=your_creators,
        )
        return jsonify(data)

    @app.route("/api/analytics/overview", methods=["GET"])
    def api_analytics_overview() -> Any:
        """Get overall analytics overview."""
        conn = sqlite3.connect(str(DB_PATH))
        try:
            # Total content count
            total_content = conn.execute("SELECT COUNT(*) FROM content").fetchone()[0]

            # Working content count
            working_content = conn.execute(
                "SELECT COUNT(*) FROM content WHERE working = 1"
            ).fetchone()[0]

            # Categories
            categories = conn.execute(
                "SELECT DISTINCT category FROM content WHERE category IS NOT NULL"
            ).fetchall()
            category_count = len(categories)

            # Creators
            creators = conn.execute(
                "SELECT DISTINCT creator FROM content WHERE creator IS NOT NULL"
            ).fetchall()
            creator_count = len(creators)

            # Platforms
            platforms = conn.execute(
                "SELECT DISTINCT platform FROM content WHERE platform IS NOT NULL"
            ).fetchall()
            platform_count = len(platforms)

            # Average engagement
            avg_engagement = conn.execute(
                "SELECT AVG(engagement_score) FROM content WHERE engagement_score IS NOT NULL"
            ).fetchone()[0] or 0

            return jsonify({
                "total_content": total_content,
                "working_content": working_content,
                "working_percentage": round((working_content / total_content * 100) if total_content > 0 else 0, 1),
                "category_count": category_count,
                "creator_count": creator_count,
                "platform_count": platform_count,
                "avg_engagement": round(avg_engagement, 2)
            })
        finally:
            conn.close()

    @app.route("/api/analytics/competitors", methods=["GET"])
    def api_analytics_competitors() -> Any:
        """Get competitor performance comparison."""
        category = request.args.get("category")

        conn = sqlite3.connect(str(DB_PATH))
        try:
            query = """
                SELECT
                    creator,
                    category,
                    COUNT(*) as total_posts,
                    SUM(CASE WHEN working = 1 THEN 1 ELSE 0 END) as working_posts,
                    AVG(engagement_score) as avg_engagement,
                    AVG(views) as avg_views,
                    AVG(likes) as avg_likes,
                    platform
                FROM content
                WHERE creator IS NOT NULL
            """

            params = []
            if category:
                query += " AND category = ?"
                params.append(category)

            query += " GROUP BY creator, category, platform ORDER BY avg_engagement DESC"

            rows = conn.execute(query, params).fetchall()

            competitors = []
            for row in rows:
                competitors.append({
                    "creator": row[0],
                    "category": row[1],
                    "total_posts": row[2],
                    "working_posts": row[3],
                    "working_rate": round((row[3] / row[2] * 100) if row[2] > 0 else 0, 1),
                    "avg_engagement": round(row[4] if row[4] else 0, 2),
                    "avg_views": round(row[5] if row[5] else 0, 0),
                    "avg_likes": round(row[6] if row[6] else 0, 0),
                    "platform": row[7]
                })

            return jsonify(competitors)
        finally:
            conn.close()

    @app.route("/api/analytics/trends", methods=["GET"])
    def api_analytics_trends() -> Any:
        """Get trends over time."""
        category = request.args.get("category")

        conn = sqlite3.connect(str(DB_PATH))
        try:
            query = """
                SELECT
                    DATE(published_at) as date,
                    COUNT(*) as post_count,
                    AVG(engagement_score) as avg_engagement,
                    SUM(CASE WHEN working = 1 THEN 1 ELSE 0 END) as working_count
                FROM content
                WHERE published_at IS NOT NULL
            """

            params = []
            if category:
                query += " AND category = ?"
                params.append(category)

            query += " GROUP BY DATE(published_at) ORDER BY DATE(published_at) DESC LIMIT 90"

            rows = conn.execute(query, params).fetchall()

            trends = []
            for row in rows:
                trends.append({
                    "date": row[0],
                    "post_count": row[1],
                    "avg_engagement": round(row[2] if row[2] else 0, 2),
                    "working_count": row[3]
                })

            # Reverse to show oldest to newest
            trends.reverse()

            return jsonify(trends)
        finally:
            conn.close()

    @app.route("/api/analytics/platforms", methods=["GET"])
    def api_analytics_platforms() -> Any:
        """Get platform breakdown."""
        category = request.args.get("category")

        conn = sqlite3.connect(str(DB_PATH))
        try:
            query = """
                SELECT
                    platform,
                    COUNT(*) as total_posts,
                    SUM(CASE WHEN working = 1 THEN 1 ELSE 0 END) as working_posts,
                    AVG(engagement_score) as avg_engagement
                FROM content
                WHERE platform IS NOT NULL
            """

            params = []
            if category:
                query += " AND category = ?"
                params.append(category)

            query += " GROUP BY platform ORDER BY total_posts DESC"

            rows = conn.execute(query, params).fetchall()

            platforms = []
            for row in rows:
                platforms.append({
                    "platform": row[0],
                    "total_posts": row[1],
                    "working_posts": row[2],
                    "working_rate": round((row[2] / row[1] * 100) if row[1] > 0 else 0, 1),
                    "avg_engagement": round(row[3] if row[3] else 0, 2)
                })

            return jsonify(platforms)
        finally:
            conn.close()

    @app.route("/api/analytics/content-types", methods=["GET"])
    def api_analytics_content_types() -> Any:
        """Get content format and topic breakdown."""
        category = request.args.get("category")

        conn = sqlite3.connect(str(DB_PATH))
        try:
            # Content formats
            format_query = """
                SELECT
                    content_format,
                    COUNT(*) as count,
                    AVG(engagement_score) as avg_engagement
                FROM content
                WHERE content_format IS NOT NULL
            """

            params = []
            if category:
                format_query += " AND category = ?"
                params.append(category)

            format_query += " GROUP BY content_format ORDER BY count DESC"

            format_rows = conn.execute(format_query, params).fetchall()

            formats = []
            for row in format_rows:
                formats.append({
                    "format": row[0],
                    "count": row[1],
                    "avg_engagement": round(row[2] if row[2] else 0, 2)
                })

            # Topics
            topic_query = """
                SELECT
                    topic,
                    COUNT(*) as count,
                    AVG(engagement_score) as avg_engagement
                FROM content
                WHERE topic IS NOT NULL
            """

            params2 = []
            if category:
                topic_query += " AND category = ?"
                params2.append(category)

            topic_query += " GROUP BY topic ORDER BY count DESC LIMIT 20"

            topic_rows = conn.execute(topic_query, params2).fetchall()

            topics = []
            for row in topic_rows:
                topics.append({
                    "topic": row[0],
                    "count": row[1],
                    "avg_engagement": round(row[2] if row[2] else 0, 2)
                })

            return jsonify({
                "formats": formats,
                "topics": topics
            })
        finally:
            conn.close()

    # ============================================
    # CONTENT INTELLIGENCE ENDPOINTS
    # ============================================

    @app.route("/api/content/creators/<category>", methods=["GET"])
    def api_content_creators(category: str) -> Any:
        """Get all creators for a specific category."""
        conn = sqlite3.connect(str(DB_PATH))
        try:
            rows = conn.execute(
                """
                SELECT DISTINCT creator, platform, COUNT(*) as post_count
                FROM content
                WHERE category = ?
                GROUP BY creator, platform
                ORDER BY creator
                """,
                (category,)
            ).fetchall()

            creators = []
            for row in rows:
                creators.append({
                    "name": row[0],
                    "platform": row[1],
                    "post_count": row[2]
                })

            return jsonify(creators)
        finally:
            conn.close()

    @app.route("/api/content/posts", methods=["GET"])
    def api_content_posts() -> Any:
        """
        Get recent posts for analysis.

        Query params:
          - category: filter by category
          - creator: filter by creator name
          - limit: number of posts (default 10)
        """
        category = request.args.get("category")
        creator = request.args.get("creator")
        limit = request.args.get("limit", "10", type=str)

        try:
            limit_int = int(limit)
        except ValueError:
            limit_int = 10

        conn = sqlite3.connect(str(DB_PATH))
        try:
            query = """
                SELECT
                    id, category, creator, platform, content_id,
                    title, caption, published_at, views, likes,
                    comments, shares, url, content_format,
                    hook_type, topic, engagement_score, working
                FROM content
                WHERE 1=1
            """
            params: List[Any] = []

            if category:
                query += " AND category = ?"
                params.append(category)

            if creator:
                query += " AND creator = ?"
                params.append(creator)

            query += " ORDER BY published_at DESC LIMIT ?"
            params.append(limit_int)

            rows = conn.execute(query, params).fetchall()

            posts = []
            for row in rows:
                posts.append({
                    "id": row[0],
                    "category": row[1],
                    "creator": row[2],
                    "platform": row[3],
                    "content_id": row[4],
                    "title": row[5],
                    "caption": row[6],
                    "published_at": row[7],
                    "views": row[8],
                    "likes": row[9],
                    "comments": row[10],
                    "shares": row[11],
                    "url": row[12],
                    "content_format": row[13],
                    "hook_type": row[14],
                    "topic": row[15],
                    "engagement_score": round(row[16], 0) if row[16] else 0,
                    "working": bool(row[17])
                })

            return jsonify(posts)
        finally:
            conn.close()

    @app.route("/api/content/trends/<category>", methods=["GET"])
    def api_content_trends(category: str) -> Any:
        """Get content trends and patterns for a category."""
        conn = sqlite3.connect(str(DB_PATH))
        try:
            # Top topics by engagement
            topic_rows = conn.execute(
                """
                SELECT topic, COUNT(*) as count,
                       AVG(engagement_score) as avg_engagement,
                       SUM(CASE WHEN working = 1 THEN 1 ELSE 0 END) as working_count
                FROM content
                WHERE category = ? AND topic IS NOT NULL
                GROUP BY topic
                ORDER BY avg_engagement DESC
                LIMIT 10
                """,
                (category,)
            ).fetchall()

            topics = []
            for row in topic_rows:
                topics.append({
                    "topic": row[0],
                    "count": row[1],
                    "avg_engagement": round(row[2] or 0, 0),
                    "working_rate": round((row[3] / row[1] * 100) if row[1] > 0 else 0, 1)
                })

            # Top content formats
            format_rows = conn.execute(
                """
                SELECT content_format, COUNT(*) as count,
                       AVG(engagement_score) as avg_engagement
                FROM content
                WHERE category = ? AND content_format IS NOT NULL
                GROUP BY content_format
                ORDER BY avg_engagement DESC
                """,
                (category,)
            ).fetchall()

            formats = []
            for row in format_rows:
                formats.append({
                    "format": row[0],
                    "count": row[1],
                    "avg_engagement": round(row[2] or 0, 0)
                })

            # Top hook types
            hook_rows = conn.execute(
                """
                SELECT hook_type, COUNT(*) as count,
                       AVG(engagement_score) as avg_engagement
                FROM content
                WHERE category = ? AND hook_type IS NOT NULL
                GROUP BY hook_type
                ORDER BY avg_engagement DESC
                """,
                (category,)
            ).fetchall()

            hooks = []
            for row in hook_rows:
                hooks.append({
                    "hook": row[0],
                    "count": row[1],
                    "avg_engagement": round(row[2] or 0, 0)
                })

            # Extract common themes from captions
            caption_rows = conn.execute(
                """
                SELECT caption FROM content
                WHERE category = ? AND caption IS NOT NULL AND caption != ''
                ORDER BY engagement_score DESC
                LIMIT 50
                """,
                (category,)
            ).fetchall()

            # Simple keyword extraction
            word_freq: Dict[str, int] = defaultdict(int)
            stop_words = {'the', 'a', 'an', 'is', 'are', 'was', 'were', 'be', 'been',
                         'being', 'have', 'has', 'had', 'do', 'does', 'did', 'will',
                         'would', 'could', 'should', 'may', 'might', 'must', 'shall',
                         'can', 'need', 'dare', 'ought', 'used', 'to', 'of', 'in',
                         'for', 'on', 'with', 'at', 'by', 'from', 'as', 'into',
                         'through', 'during', 'before', 'after', 'above', 'below',
                         'between', 'under', 'again', 'further', 'then', 'once',
                         'here', 'there', 'when', 'where', 'why', 'how', 'all',
                         'each', 'few', 'more', 'most', 'other', 'some', 'such',
                         'no', 'nor', 'not', 'only', 'own', 'same', 'so', 'than',
                         'too', 'very', 'just', 'and', 'but', 'if', 'or', 'because',
                         'until', 'while', 'this', 'that', 'these', 'those', 'i',
                         'me', 'my', 'myself', 'we', 'our', 'you', 'your', 'he',
                         'him', 'his', 'she', 'her', 'it', 'its', 'they', 'them',
                         'what', 'which', 'who', 'whom', 'get', 'got', 'like', 'dont',
                         "don't", 'im', "i'm", 'youre', "you're", 'ive', "i've"}

            for row in caption_rows:
                caption = row[0].lower()
                # Remove URLs, hashtags, mentions
                import re
                caption = re.sub(r'http\S+', '', caption)
                caption = re.sub(r'@\w+', '', caption)
                caption = re.sub(r'#\w+', '', caption)
                words = re.findall(r'\b[a-z]{4,}\b', caption)
                for word in words:
                    if word not in stop_words:
                        word_freq[word] += 1

            # Get top keywords
            keywords = sorted(word_freq.items(), key=lambda x: x[1], reverse=True)[:20]

            return jsonify({
                "topics": topics,
                "formats": formats,
                "hooks": hooks,
                "keywords": [{"word": k, "count": v} for k, v in keywords]
            })
        finally:
            conn.close()

    @app.route("/api/content/summary/<category>", methods=["GET"])
    def api_content_summary(category: str) -> Any:
        """Get content summary grouped by creator."""
        conn = sqlite3.connect(str(DB_PATH))
        try:
            # Get creators in this category
            creator_rows = conn.execute(
                """
                SELECT DISTINCT creator FROM content WHERE category = ?
                """,
                (category,)
            ).fetchall()

            summaries = []
            for creator_row in creator_rows:
                creator = creator_row[0]

                # Get last 10 posts for this creator
                posts = conn.execute(
                    """
                    SELECT caption, content_format, hook_type, topic,
                           engagement_score, working, url, published_at,
                           views, likes, platform, title
                    FROM content
                    WHERE category = ? AND creator = ?
                    ORDER BY published_at DESC
                    LIMIT 10
                    """,
                    (category, creator)
                ).fetchall()

                # Analyze patterns
                formats_used = defaultdict(int)
                hooks_used = defaultdict(int)
                topics_covered = defaultdict(int)
                total_engagement = 0
                working_count = 0

                post_list = []
                for post in posts:
                    if post[1]:
                        formats_used[post[1]] += 1
                    if post[2]:
                        hooks_used[post[2]] += 1
                    if post[3]:
                        topics_covered[post[3]] += 1
                    if post[4]:
                        total_engagement += post[4]
                    if post[5]:
                        working_count += 1

                    # Get full caption and title
                    caption = post[0] or ""
                    title = post[11] or ""
                    platform = post[10]

                    # Generate summary
                    summary = generate_summary(title, caption, platform)

                    # Extract key points
                    key_points = extract_key_points(caption, max_points=3)

                    post_list.append({
                        "title": title,
                        "caption": caption,
                        "summary": summary,
                        "key_points": key_points,
                        "format": post[1],
                        "hook": post[2],
                        "topic": post[3],
                        "engagement": round(post[4] or 0, 0),
                        "working": bool(post[5]),
                        "url": post[6],
                        "date": post[7],
                        "views": post[8],
                        "likes": post[9],
                        "platform": post[10]
                    })

                summaries.append({
                    "creator": creator,
                    "post_count": len(posts),
                    "avg_engagement": round(total_engagement / len(posts), 0) if posts else 0,
                    "working_rate": round((working_count / len(posts) * 100), 1) if posts else 0,
                    "top_formats": sorted(formats_used.items(), key=lambda x: x[1], reverse=True)[:3],
                    "top_hooks": sorted(hooks_used.items(), key=lambda x: x[1], reverse=True)[:3],
                    "top_topics": sorted(topics_covered.items(), key=lambda x: x[1], reverse=True)[:3],
                    "recent_posts": post_list
                })

            # Sort by avg engagement
            summaries.sort(key=lambda x: x["avg_engagement"], reverse=True)

            return jsonify(summaries)
        finally:
            conn.close()

    @app.route("/api/content/top-working/<category>", methods=["GET"])
    def api_content_top_working(category: str) -> Any:
        """Get top 10 working content for a category."""
        conn = sqlite3.connect(str(DB_PATH))
        try:
            rows = conn.execute(
                """
                SELECT creator, platform, title, caption, url,
                       engagement_score, views, likes, published_at
                FROM content
                WHERE category = ? AND working = 1
                  AND published_at >= datetime('now', '-30 days')
                ORDER BY engagement_score DESC
                LIMIT 10
                """,
                (category,)
            ).fetchall()

            top_content = []
            for row in rows:
                creator, platform, title, caption, url, engagement, views, likes, published_at = row

                # Generate summary
                summary = generate_summary(title, caption, platform)

                top_content.append({
                    "creator": creator,
                    "platform": platform,
                    "title": title,
                    "summary": summary,
                    "url": url,
                    "engagement": round(engagement or 0, 0),
                    "views": views,
                    "likes": likes,
                    "date": published_at
                })

            return jsonify(top_content)
        finally:
            conn.close()

    @app.route("/content")
    def content_dashboard() -> Any:
        """Serve the content intelligence dashboard."""
        return send_from_directory(app.static_folder, "content.html")

    return app


if __name__ == "__main__":
    application = create_app()
    application.run(host="127.0.0.1", port=int(os.getenv("PORT", "5000")), debug=True)

