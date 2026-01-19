"""Generate summaries for content items."""

from typing import Optional


def generate_summary(title: Optional[str], caption: Optional[str], platform: str) -> str:
    """
    Generate a detailed summary from title and caption (3-4 lines).

    For YouTube: Use title + extract key sentences from caption
    For Instagram/TikTok: Extract key points from caption
    """
    import re

    if platform == "youtube":
        # For YouTube, start with title and try to add description context
        summary_parts = []

        if title:
            summary_parts.append(title.strip())

        # For YouTube, if we only have title, pad it with context to make it 3-4 lines
        if caption:
            # Clean caption - remove all URLs and links first
            text = caption.strip()
            text = re.sub(r'http\S+', '', text)
            text = re.sub(r'www\.\S+', '', text)
            text = re.sub(r'ssh\s+\S+', '', text)

            # Remove common promotional phrases
            promo_phrases = [
                r'become backend dev:.*?\n',
                r'thank you.*?sponsor.*?\n',
                r'need to hire\?.*?\n',
                r'check out.*?\n',
                r'i stream on twitch.*?\n',
                r'want to order.*?\n',
                r'great news\?.*?\n',
                r'\(plus i make courses.*?\)',
                r'this is also the best way to support.*?\n',
                r'arch christmas sweater.*?\n'
            ]

            for pattern in promo_phrases:
                text = re.sub(pattern, '', text, flags=re.IGNORECASE)

            # Clean up whitespace
            text = re.sub(r'\n\s*\n', ' ', text)
            text = re.sub(r'\s+', ' ', text).strip()

            # If we have meaningful text left, add it
            if len(text) > 50:
                # Take up to 250 chars of cleaned description
                description_part = text[:250].strip()
                if description_part:
                    summary_parts.append(description_part)

        # Build final summary
        full_summary = '. '.join(summary_parts)

        # Ensure minimum length for better readability (aim for 200+ chars for 3-4 lines)
        if len(full_summary) < 200 and title:
            # Add natural-sounding context based on title keywords
            title_lower = title.lower()

            # Try to add intelligent context (longer for 3-4 lines)
            if any(word in title_lower for word in ['error', 'bug', 'fix', 'problem', 'issue']):
                context = "The creator walks through troubleshooting steps, debugging techniques, and common pitfalls to avoid. They provide practical solutions and workarounds that developers can apply immediately to similar issues in their own projects."
            elif any(word in title_lower for word in ['new', 'announced', 'released', 'update', 'breaking']):
                context = "This covers the latest developments, breaking changes, and new features. The video explains what's changing, why it matters, and how it impacts developers working in this technology stack or ecosystem."
            elif any(word in title_lower for word in ['vs', 'versus', 'better', 'worse', 'compared']):
                context = "The video compares different approaches, technologies, or methodologies side by side. It weighs the pros and cons of each option to help viewers make informed technical decisions for their specific use cases."
            elif any(word in title_lower for word in ['how', 'build', 'create', 'make', 'tutorial']):
                context = "A practical, hands-on walkthrough showing step-by-step implementation. The creator demonstrates the process with code examples, best practices, and tips for avoiding common mistakes along the way."
            else:
                context = "The creator breaks down the topic with clear explanations, real-world examples, and actionable insights. They share perspectives from hands-on experience and discuss implications for developers working in this space."

            full_summary = f"{full_summary}. {context}"

        # Limit to ~300-400 chars (3-4 lines)
        if len(full_summary) > 400:
            full_summary = full_summary[:397] + "..."

        return full_summary if full_summary else "No summary available"

    else:
        # For Instagram/TikTok, extract from caption
        if not caption:
            return "No caption available"

        # Clean caption
        text = caption.strip()

        # Remove excessive newlines
        text = re.sub(r'\n\s*\n', '\n', text)

        # Remove hashtags at the end
        lines = text.split('\n')
        clean_lines = []
        for line in lines:
            # Stop at lines that are mostly hashtags
            if line.strip().startswith('#') or line.count('#') > 3:
                break
            clean_lines.append(line)

        text = '\n'.join(clean_lines).strip()

        # Remove URLs
        text = re.sub(r'http\S+', '', text)
        text = re.sub(r'www\.\S+', '', text)

        # Remove mentions
        text = re.sub(r'@\w+', '', text)

        # Take first 3-4 sentences for longer summary
        sentences = re.split(r'[.!?]\s+', text)
        if sentences:
            # Get up to 3 sentences for better context
            summary_sentences = [s.strip() for s in sentences[:3] if s.strip()]
            summary = '. '.join(summary_sentences)
            if summary:
                # Limit to ~300-400 chars (3-4 lines)
                if len(summary) > 400:
                    summary = summary[:397] + "..."
                return summary

        # Fallback to first 300 chars
        if len(text) > 300:
            return text[:297] + "..."
        return text if text else "No summary available"


def extract_key_points(caption: Optional[str], max_points: int = 3) -> list[str]:
    """
    Extract key points from caption.
    Looks for numbered lists, bullet points, or important sentences.
    """
    if not caption:
        return []

    import re

    points = []

    # Look for numbered lists (1., 2., 3. etc)
    numbered = re.findall(r'(?:^|\n)\s*(\d+[\.\)]\s*[^\n]+)', caption, re.MULTILINE)
    if numbered:
        points.extend([p.strip() for p in numbered[:max_points]])
        return points

    # Look for bullet points (-, *, •)
    bullets = re.findall(r'(?:^|\n)\s*[-*•]\s*([^\n]+)', caption, re.MULTILINE)
    if bullets:
        points.extend([p.strip() for p in bullets[:max_points]])
        return points

    # Look for sentences with strong indicators
    sentences = re.split(r'[.!?]\n', caption)
    strong_indicators = ['how to', 'learn', 'tip', 'trick', 'secret', 'best', 'top', 'must', 'important']

    for sentence in sentences:
        sentence = sentence.strip()
        if any(indicator in sentence.lower() for indicator in strong_indicators):
            points.append(sentence)
            if len(points) >= max_points:
                break

    # If still no points, take first few sentences
    if not points:
        sentences = [s.strip() for s in re.split(r'[.!?]\s+', caption)]
        points = sentences[:max_points]

    return [p[:200] for p in points if p][:max_points]
