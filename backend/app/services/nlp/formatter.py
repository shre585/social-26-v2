import re
from typing import Any, Dict, List, Optional

PLATFORM_SPECS: Dict[str, Dict[str, Any]] = {
    "instagram": {
        "id": "instagram", "label": "Instagram Reels", "emoji": "📸", "aspect": "9:16",
        "width": 1080, "height": 1920, "max_seconds": 90,
        "caption_limit": 2200, "title_limit": 100, "post_limit": 2200, "hashtag_limit": 10,
        "best_times": ["Tue-Thu 7-9 PM", "Sat 11 AM"],
        "tip": "Use high-energy hooks in the first 3 seconds with on-screen text.",
    },
    "youtube": {
        "id": "youtube", "label": "YouTube Shorts", "emoji": "▶️", "aspect": "9:16",
        "width": 1080, "height": 1920, "max_seconds": 60,
        "caption_limit": 5000, "title_limit": 100, "post_limit": 5000, "hashtag_limit": 5,
        "best_times": ["Mon-Fri 2-4 PM", "Sat-Sun 9-11 AM"],
        "tip": "Keep viewers looping by connecting the end sentence to the opening hook.",
    },
    "youtube_long": {
        "id": "youtube_long", "label": "YouTube Video", "emoji": "📺", "aspect": "16:9",
        "width": 1920, "height": 1080, "max_seconds": 3600,
        "caption_limit": 5000, "title_limit": 100, "post_limit": 5000, "hashtag_limit": 5,
        "best_times": ["Thu-Fri 3-5 PM", "Sat 10 AM"],
        "tip": "Optimize for search keywords and add chapter timestamps in the description.",
    },
    "facebook": {
        "id": "facebook", "label": "Facebook Reels", "emoji": "👥", "aspect": "4:5",
        "width": 1080, "height": 1350, "max_seconds": 120,
        "caption_limit": 2200, "title_limit": 100, "post_limit": 2200, "hashtag_limit": 4,
        "best_times": ["Wed-Fri 1-4 PM"],
        "tip": "Focus on relatable or educational storytelling that sparks comment debates.",
    },
    "x": {
        "id": "x", "label": "X (Twitter)", "emoji": "🐦", "aspect": "16:9",
        "width": 1280, "height": 720, "max_seconds": 140,
        "caption_limit": 280, "title_limit": 70, "post_limit": 280, "hashtag_limit": 3,
        "best_times": ["Mon-Fri 8-10 AM", "Wed 12-2 PM"],
        "tip": "Punchy one-liner or contrarian hook performs best for retweets.",
    },
    "snapchat": {
        "id": "snapchat", "label": "Snapchat Spotlight", "emoji": "👻", "aspect": "9:16",
        "width": 1080, "height": 1920, "max_seconds": 60,
        "caption_limit": 80, "title_limit": 60, "post_limit": 80, "hashtag_limit": 3,
        "best_times": ["Daily 8-11 PM"],
        "tip": "Fast pacing, vertical fullscreen audio, and concise visual punchlines.",
    },
    "linkedin": {
        "id": "linkedin", "label": "LinkedIn Post", "emoji": "💼", "aspect": "1:1",
        "width": 1080, "height": 1080, "max_seconds": 120,
        "caption_limit": 3000, "title_limit": 100, "post_limit": 3000, "hashtag_limit": 5,
        "best_times": ["Tue-Thu 8-10 AM", "Wed 12 PM"],
        "tip": "Professional takeaway for founders, engineers, and executives ending with a reflective question.",
    },
}

NEUTRAL_BACKUP_TAGS = ["#KeyTakeaways", "#Highlights", "#Insights"]


def to_camel_case_hashtag(tag: str) -> str:
    cleaned = re.sub(r"[^\w\s]", "", tag).strip()
    if not cleaned:
        return ""
    return "#" + "".join(w.capitalize() for w in cleaned.split())


def normalize_hashtags(raw_tags: List[str], platform_id: str) -> List[str]:
    spec = PLATFORM_SPECS.get(platform_id, PLATFORM_SPECS["instagram"])
    limit = spec["hashtag_limit"]
    seen = set()
    result: List[str] = []
    if platform_id == "youtube":
        result.append("#Shorts")
        seen.add("#shorts")
    for tag in raw_tags:
        norm = to_camel_case_hashtag(tag)
        if norm and len(norm) > 2 and norm.lower() not in seen:
            seen.add(norm.lower())
            result.append(norm)
    # Only backfill domain-neutral tags if fewer than 2 topic tags exist
    for backup in NEUTRAL_BACKUP_TAGS:
        if len(result) >= min(2, limit):
            break
        if backup.lower() not in seen:
            seen.add(backup.lower())
            result.append(backup)
    return result[:limit]


def get_tone_cta(tone: str) -> str:
    t = tone.lower()
    if t == "genz":
        return "Drop a comment or share with your mutuals! ⚡"
    if t == "professional":
        return "Save this post and share your perspective in the comments below."
    if t == "funny":
        return "Tag a friend who definitely needs to see this 😂"
    if t == "storytelling":
        return "What stood out most to you in this breakdown? Tell us below."
    if t == "inspirational":
        return "Keep building and share this with someone who needs the spark today."
    return "Bookmark this breakdown and follow for more insights! 📌"


def compose_post(
    platform_id: str,
    title: str,
    caption: str,
    hashtags: List[str],
    tone: str = "educational",
    key_points: Optional[List[str]] = None,
) -> Dict[str, Any]:
    spec = PLATFORM_SPECS.get(platform_id, PLATFORM_SPECS["instagram"])
    tags = normalize_hashtags(hashtags, platform_id)
    tag_str = " ".join(tags)
    cta = get_tone_cta(tone)
    bullets = [p.strip() for p in (key_points or []) if isinstance(p, str) and p.strip()][:3]

    if platform_id == "instagram":
        text = f"{title}\n\n{caption}\n\n{cta}\n\n.\n.\n{tag_str}"
        return {"title": title[:spec["title_limit"]], "caption": caption[:spec["caption_limit"]], "hashtags": tags, "description": None, "text": text, "char_limit": spec["post_limit"]}
    if platform_id == "youtube":
        yt_title = f"{title} #Shorts" if len(f"{title} #Shorts") <= 100 else f"{title[:90]} #Shorts"
        text = f"{yt_title}\n\n{caption}\n\n{tag_str}"
        return {"title": yt_title, "caption": caption[:spec["caption_limit"]], "hashtags": tags, "description": f"{caption}\n\n{tag_str}", "text": text, "char_limit": spec["post_limit"]}
    if platform_id == "youtube_long":
        yt_title = title[:100]
        kp_block = "\n".join(f"• {b}" for b in bullets) if bullets else "• Core topic breakdown & actionable takeaways"
        desc = f"{caption}\n\nKey Takeaways:\n{kp_block}\n\n{tag_str}"
        return {"title": yt_title, "caption": caption, "hashtags": tags, "description": desc, "text": f"{yt_title}\n\n{desc}", "char_limit": spec["post_limit"]}
    if platform_id == "facebook":
        return {"title": title[:spec["title_limit"]], "caption": caption[:spec["caption_limit"]], "hashtags": tags, "description": None, "text": f"{title}\n\n{caption}\n\n{cta}\n\n{tag_str}", "char_limit": spec["post_limit"]}
    if platform_id == "x":
        tag_suffix = f" {tag_str}" if tag_str else ""
        max_body = 280 - len(tag_suffix) - 5
        body = f"{title}: {caption}" if len(title) < 50 else caption
        if len(body) > max_body:
            body = body[:max_body - 3] + "..."
        return {"title": title[:spec["title_limit"]], "caption": body, "hashtags": tags[:spec["hashtag_limit"]], "description": None, "text": f"{body}{tag_suffix}", "char_limit": 280}
    if platform_id == "snapchat":
        short_cap = caption if len(caption) <= 75 else (title if len(title) <= 75 else caption[:72] + "...")
        return {"title": title[:spec["title_limit"]], "caption": short_cap, "hashtags": tags, "description": None, "text": f"{short_cap} {tag_str}", "char_limit": 80}
    if platform_id == "linkedin":
        kp_lines = [f"• {b}" for b in bullets] if bullets else [
            "• Distills the central concept into immediately usable principles.",
            "• Focuses directly on high-signal takeaways verified from this segment.",
        ]
        lines = [
            f"💡 {title.upper()}", "", caption, "",
            "Key Takeaways:",
            *kp_lines,
            "", "How are you applying these insights? Share your perspective below.", "", tag_str,
        ]
        return {"title": title[:spec["title_limit"]], "caption": caption, "hashtags": tags, "description": None, "text": "\n".join(lines), "char_limit": spec["post_limit"]}
    return {"title": title, "caption": caption, "hashtags": tags, "description": None, "text": f"{title}\n\n{caption}\n\n{tag_str}", "char_limit": 2000}
