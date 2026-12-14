from typing import Any, Dict, List
from app.config import settings
from app.services.nlp.analyzer import query_llm


def _fmt_display_time(seconds: float) -> str:
    s = max(0, int(round(seconds)))
    m, sec = divmod(s, 60)
    return f"{m}:{sec:02d}"


def build_carousel_slides(title: str, hook: str, key_points: List[str], keywords: List[str]) -> List[str]:
    kw_str = ", ".join(keywords[:3]) if keywords else "Core Architecture"
    p1 = key_points[0] if len(key_points) > 0 else "Understanding foundational mechanics and core concepts."
    p2 = key_points[1] if len(key_points) > 1 else "Eliminating bottlenecks with clean, modular workflows."
    p3 = key_points[2] if len(key_points) > 2 else "Automating repetitive steps to maximize clarity and reach."
    return [
        f"🎯 {title}\n\nSwipe to see how this works ➔",
        f"💡 THE HOOK\n\n{hook or 'Why does this matter?'}\n\nKey focus: {kw_str}.",
        f"⚡ PILLAR 1: FOUNDATION\n\n{p1}",
        f"🛠️ PILLAR 2: EXECUTION\n\n{p2}",
        f"🚀 PILLAR 3: OUTCOME\n\n{p3}",
        "📌 SUMMARY & ACTION\n\n• Bookmark this guide\n• Share with a peer\n• Ask questions below!",
    ]


def build_youtube_chapters(clips: List[Dict[str, Any]]) -> List[str]:
    chapters = ["0:00 Introduction & Overview"]
    for c in clips:
        title = str(c.get("title", "Key Highlight")).split("\n")[0].strip()
        chapters.append(f"{_fmt_display_time(float(c.get('start', 0.0)))} {title}")
    return chapters


def build_fallback_extras(summary: str, keywords: List[str], clips: List[Dict[str, Any]], purpose: str = "general", tone: str = "educational") -> Dict[str, Any]:
    primary = keywords[0].capitalize() if keywords else "Core Concepts"
    kw_list = keywords[:6] if keywords else ["learning", "insights", "strategy", "growth"]

    blog_lines = [f"# Complete Guide: {primary} Explained", "", f"**Executive Overview:** {summary}", "", "## Key Breakdowns"]
    for idx, c in enumerate(clips, 1):
        blog_lines.extend([f"### {idx}. {c.get('title', 'Core Concept')}", c.get("hook", ""), c.get("caption", ""), *[f"- {p}" for p in c.get("key_points", [])], ""])
    blog_lines.extend(["## Action Checklist", "- Distill ideas into self-contained mental models", "- Validate understanding with active recall", ""])

    thread = [f"1/5 Master {primary} fast. Here is the distilled breakdown 🧵👇"[:275]]
    for idx, c in enumerate(clips[:3], 2):
        txt = f"{idx}/5 {c.get('title', primary)}: {c.get('hook', '')} {c.get('caption', '')}"
        thread.append((txt[:272] + "...") if len(txt) > 275 else txt)
    thread.append("5/5 Bookmark this thread & follow for more practical breakdowns! ⚡"[:275])

    linkedin_post = (
        f"Distilling complex ideas on {primary} into clear, actionable takeaways:\n\n"
        f"{summary}\n\n"
        f"How does your team apply {primary} today?\n\n"
        + " ".join(f"#{k.capitalize()}" for k in kw_list[:4])
    )

    quiz = [
        {
            "question": f"What is the most effective way to master {primary}?",
            "options": [
                "Break concepts into modular, self-contained principles with real examples",
                "Memorize terminology without context",
                "Skip core fundamentals completely",
                "Restrict learning to a single passive format",
            ],
            "correct_index": 0,
            "explanation": f"Modular deconstruction turns dense topics on {primary} into clear mental models.",
        },
        {
            "question": "Why does repurposing across clips, threads, and articles improve retention?",
            "options": [
                "It reinforces concepts across multiple learning modalities",
                "It removes important details automatically",
                "It works only for silent videos",
                "It prevents active recall",
            ],
            "correct_index": 0,
            "explanation": "Multi-modal summaries paired with quiz checkpoints improve long-term recall.",
        },
        {
            "question": "What ensures highlight clips remain self-contained and clear?",
            "options": [
                "Aligning cuts to complete sentence boundaries and topic transitions",
                "Cutting every fixed 10 seconds regardless of speech",
                "Dropping context hooks completely",
                "Ignoring transcript punctuation",
            ],
            "correct_index": 0,
            "explanation": "Sentence-aligned cuts keep explanations intact without trailing cut-offs.",
        },
    ]

    takeaways = [
        f"Foundation: High-leverage {primary} starts with clear modular concepts.",
        "Execution: Focus on the highest-signal 20% of principles.",
        "Distribution: Tailor aspect ratio, speed, and tone per platform.",
        "Retention: Active quiz checkpoints reinforce understanding.",
    ]

    hook_matrix = [
        {"style": "Curiosity", "hook": f"Most people miss this core principle of {primary}:", "platform": "X / Threads"},
        {"style": "Value", "hook": f"How to understand {primary} step-by-step in under 60 seconds:", "platform": "Instagram Reels"},
        {"style": "Contrarian", "hook": f"Why conventional advice on {primary} slows teams down:", "platform": "LinkedIn"},
        {"style": "Story", "hook": f"The exact mental model that makes {primary} click immediately:", "platform": "YouTube Shorts"},
    ]

    newsletter = f"Subject: ⚡ {primary} Breakdown in 5 Minutes\n\n{summary}\n\nKey Takeaways:\n" + "\n".join(f"- {t}" for t in takeaways)
    return {
        "blog": "\n".join(blog_lines),
        "x_thread": thread,
        "linkedin_post": linkedin_post,
        "seo": {"title": f"{primary} Essentials Guide"[:60], "meta_description": f"Master {primary} with concise clips, takeaways, and study checkpoints."[:155], "keywords": kw_list},
        "study_quiz": quiz,
        "key_takeaways": takeaways,
        "viral_hook_matrix": hook_matrix,
        "newsletter_edition": newsletter,
    }


async def generate_extras(
    summary: str,
    keywords: List[str],
    clips: List[Dict[str, Any]],
    total_duration: float,
    purpose: str = "general",
    tone: str = "educational",
) -> Dict[str, Any]:
    chapters = build_youtube_chapters(clips)
    fallback = build_fallback_extras(summary, keywords, clips, purpose, tone)
    fallback["youtube_chapters"] = chapters
    if not settings.is_ai_enabled:
        return fallback

    clips_brief = "\n".join(f"- {c.get('title')}: {c.get('hook')}" for c in clips)
    prompt = f"""Generate multi-channel & educational assets in JSON.
Purpose: {purpose.upper()} | Tone: {tone}
Summary: {summary}
Keywords: {', '.join(keywords)}
Clips:
{clips_brief}
Return JSON with keys: blog (markdown), x_thread (4-5 tweets <=275 chars), linkedin_post (ending with question + hashtags), seo ({{title<=60, meta_description<=155, keywords}}), study_quiz ([3 MCQs with question, 4 options, correct_index 0-3, explanation]), key_takeaways (4 bullets), viral_hook_matrix (4 objects {{style, hook, platform}}), newsletter_edition (Subject + body)."""

    llm_res, _ = await query_llm(prompt)
    if llm_res and isinstance(llm_res, dict) and "blog" in llm_res and "x_thread" in llm_res:
        seo = llm_res.get("seo") if isinstance(llm_res.get("seo"), dict) else {}
        return {
            "blog": llm_res.get("blog", fallback["blog"]),
            "x_thread": [str(t)[:275] for t in (llm_res.get("x_thread") or [])] or fallback["x_thread"],
            "linkedin_post": llm_res.get("linkedin_post", fallback["linkedin_post"]),
            "seo": {
                "title": str(seo.get("title") or fallback["seo"]["title"])[:60],
                "meta_description": str(seo.get("meta_description") or fallback["seo"]["meta_description"])[:155],
                "keywords": seo.get("keywords") or keywords,
            },
            "youtube_chapters": chapters,
            "study_quiz": llm_res.get("study_quiz") or fallback["study_quiz"],
            "key_takeaways": llm_res.get("key_takeaways") or fallback["key_takeaways"],
            "viral_hook_matrix": llm_res.get("viral_hook_matrix") or fallback["viral_hook_matrix"],
            "newsletter_edition": llm_res.get("newsletter_edition") or fallback["newsletter_edition"],
        }
    return fallback
