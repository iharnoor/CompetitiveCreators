#!/usr/bin/env python3
"""Create sample data for testing the analytics dashboard."""

import random
import sqlite3
from datetime import datetime, timedelta

# Sample data
CREATORS = {
    "study_abroad": [
        ("Deedy Das", "youtube"),
        ("Murrad Beigh", "instagram"),
        ("Yudi J", "youtube"),
    ],
    "software_dev": [
        ("Ishan Sharma", "youtube"),
        ("Fireship", "youtube"),
        ("ThePrimeagen", "youtube"),
        ("Tech With Tim", "youtube"),
    ],
}

TOPICS = {
    "study_abroad": [
        "Visa Process", "University Applications", "Scholarships",
        "Student Life", "Job Search", "Interview Prep", "Resume Tips"
    ],
    "software_dev": [
        "JavaScript Tutorial", "Python Coding", "System Design",
        "Data Structures", "Web Development", "Career Advice",
        "Coding Interview", "AI/ML", "DevOps", "React Tutorial"
    ],
}

CONTENT_FORMATS = ["Tutorial", "Vlog", "Interview", "Tips", "Story", "Q&A", "Tutorial"]
HOOK_TYPES = ["Question", "Story", "Statistic", "Statement", "Challenge"]

def create_sample_content():
    conn = sqlite3.connect("content.db")
    cursor = conn.cursor()

    # Create table if not exists
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS content (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            category TEXT,
            creator TEXT,
            platform TEXT,
            content_id TEXT UNIQUE,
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
    """)

    # Clear existing data
    cursor.execute("DELETE FROM content")

    # Generate sample posts
    post_id = 1
    for category, creators in CREATORS.items():
        for creator, platform in creators:
            # Generate 30-50 posts per creator
            num_posts = random.randint(30, 50)
            for i in range(num_posts):
                # Random date in last 90 days
                days_ago = random.randint(0, 90)
                published_at = datetime.now() - timedelta(days=days_ago)

                # Random topic for this category
                topic = random.choice(TOPICS[category])

                # Generate engagement metrics
                if platform == "youtube":
                    views = random.randint(5000, 500000)
                    likes = int(views * random.uniform(0.02, 0.08))
                    comments = int(views * random.uniform(0.001, 0.01))
                    shares = int(views * random.uniform(0.0005, 0.003))
                else:  # instagram
                    views = random.randint(1000, 100000)
                    likes = int(views * random.uniform(0.05, 0.15))
                    comments = int(views * random.uniform(0.005, 0.02))
                    shares = int(views * random.uniform(0.001, 0.005))

                # Calculate engagement score
                engagement_score = (likes * 1.0 + comments * 2.0 + shares * 3.0) / max(views, 1) * 1000

                # Determine if "working" (high performing)
                # Top 40% are considered "working"
                working = 1 if engagement_score > 50 or random.random() < 0.4 else 0

                content_format = random.choice(CONTENT_FORMATS)
                hook_type = random.choice(HOOK_TYPES)

                title = f"{topic} - {content_format} by {creator}"
                caption = f"Learn about {topic.lower()} in this {content_format.lower()}! #tech #learning"

                cursor.execute("""
                    INSERT INTO content (
                        category, creator, platform, content_id, title, caption,
                        published_at, views, likes, comments, shares, url,
                        content_format, hook_type, topic, engagement_score, working
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    category, creator, platform, f"{platform}_{post_id}",
                    title, caption, published_at.isoformat(), views, likes,
                    comments, shares, f"https://{platform}.com/watch/{post_id}",
                    content_format, hook_type, topic, engagement_score, working
                ))

                post_id += 1

    conn.commit()

    # Print stats
    cursor.execute("SELECT COUNT(*) FROM content")
    total = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM content WHERE working = 1")
    working_count = cursor.fetchone()[0]

    print(f"Created {total} sample content items")
    print(f"{working_count} are marked as 'working' ({working_count/total*100:.1f}%)")

    conn.close()

if __name__ == "__main__":
    create_sample_content()
