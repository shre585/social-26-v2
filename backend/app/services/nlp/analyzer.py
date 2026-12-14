import logging
import math
import re
from typing import Any, Dict, List, Optional, Tuple
from app.services.ai_providers import AITopicAnalysisResponse, ProviderError, get_ai_provider

logger = logging.getLogger("repurposer.analysis")

SYSTEM_PROMPT = """You are an elite video editor, curriculum analyst, and social media strategist.
Your task is to understand the actual meaning and context of a timestamped transcript and identify major topics, subtopics, and self-contained moments.

Critical Rules:
1. Group complete thoughts, concepts, and explanations; NEVER cut mid-sentence.
2. Timestamps MUST come strictly from the provided transcript lines and fit within the requested min and max duration.
3. Do NOT fabricate timestamps or duplicate overlapping clips.
4. Return ONLY valid JSON matching the exact schema requested."""

STOPWORDS = {
    "the", "and", "is", "in", "to", "of", "a", "it", "this", "that", "for", "with",
    "on", "at", "by", "from", "as", "be", "are", "was", "were", "an", "so", "if",
    "you", "we", "i", "they", "he", "she", "or", "but", "not", "what", "all", "our",
    "can", "will", "just", "now", "then", "also", "very", "have", "has", "had",
    "there", "here", "when", "where", "which", "who", "how", "why", "their", "them",
    "these", "those", "about", "into", "over", "than", "more", "some", "such", "like",
    "let", "lets", "today", "going", "actually", "really", "basically", "well", "okay",
}

TRANSITION_PHRASES = (
    "now let's", "now let us", "next,", "next ", "moving on", "let's understand",
    "let us understand", "another ", "the second ", "the third ", "the first ",
    "finally,", "in summary", "to summarize", "on the other hand", "however,",
    "today we are", "welcome to", "chapter ", "part ", "step ",
)


async def query_llm(prompt: str, system_prompt: str = SYSTEM_PROMPT, schema_model=None) -> Tuple[Optional[Dict[str, Any]], str]:
    provider = get_ai_provider()
    if not provider:
        return None, "mock"
    try:
        res = await provider.generate_json(prompt=prompt, system_prompt=system_prompt, schema_model=schema_model, timeout=25.0, max_retries=2)
        return res, provider.name
    except ProviderError as pe:
        logger.warning("LLM query failed (%s): %s", provider.name, pe.message)
        return None, provider.name
    except Exception as exc:
        logger.warning("Unexpected LLM error (%s): %s", provider.name, exc)
        return None, provider.name


def build_sentence_units(segments: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    if not segments:
        return []
    units: List[Dict[str, Any]] = []
    buf_texts: List[str] = []
    buf_start: Optional[float] = None
    buf_end = 0.0

    for idx, seg in enumerate(segments):
        txt = (seg.get("text") or "").strip()
        if not txt:
            continue
        s_start, s_end = float(seg.get("start", 0.0)), float(seg.get("end", 0.0))
        if buf_start is None:
            buf_start = s_start
        buf_texts.append(txt)
        buf_end = max(buf_end, s_end)
        if re.search(r"[.!?][\"')\]]*$", txt) or (buf_end - buf_start) >= 22.0 or idx == len(segments) - 1:
            units.append({"start": round(buf_start, 2), "end": round(buf_end, 2), "text": " ".join(buf_texts).strip()})
            buf_texts, buf_start = [], None
    if buf_texts and buf_start is not None:
        units.append({"start": round(buf_start, 2), "end": round(buf_end, 2), "text": " ".join(buf_texts).strip()})
    return units


def chunk_transcript(sentence_units: List[Dict[str, Any]], max_chars: int = 8500, overlap_units: int = 3) -> List[Dict[str, Any]]:
    if not sentence_units:
        return []
    chunks: List[Dict[str, Any]] = []
    i, n = 0, len(sentence_units)
    while i < n:
        items: List[Dict[str, Any]] = []
        char_len = 0
        j = i
        while j < n:
            u = sentence_units[j]
            line = f"[{u['start']:.2f}-{u['end']:.2f}] {u['text']}"
            if items and (char_len + len(line) + 1) > max_chars:
                break
            items.append(u)
            char_len += len(line) + 1
            j += 1
        prev_tail = " ".join(p["text"] for p in chunks[-1]["units"][-2:])[:350] if chunks else ""
        chunks.append({"chunk_index": len(chunks), "units": items, "previous_context": prev_tail, "start": items[0]["start"], "end": items[-1]["end"]})
        if j >= n:
            break
        i = max(i + 1, j - overlap_units)
    return chunks


def _tokenize(text: str) -> List[str]:
    return [w for w in re.findall(r"\b[a-zA-Z][a-zA-Z0-9_]{2,}\b", text.lower()) if w not in STOPWORDS]


def _jaccard(a: List[str], b: List[str]) -> float:
    sa, sb = set(a), set(b)
    return len(sa & sb) / len(sa | sb) if sa and sb else 0.0


def merge_chunk_topics(raw_topics: List[Dict[str, Any]], max_clip_seconds: int) -> List[Dict[str, Any]]:
    if not raw_topics:
        return []
    ordered = sorted(raw_topics, key=lambda t: (float(t.get("start", 0.0)), -float(t.get("importance", 0.5))))
    merged: List[Dict[str, Any]] = []
    for cand in ordered:
        cs, ce = float(cand.get("start", 0.0)), float(cand.get("end", 0.0))
        if ce <= cs:
            continue
        cd = ce - cs
        c_toks = _tokenize(f"{cand.get('topic', '')} {cand.get('subtopic', '')} {cand.get('title', '')}")
        matched = False
        for idx, ex in enumerate(merged):
            es, ee = float(ex["start"]), float(ex["end"])
            overlap = max(0.0, min(ce, ee) - max(cs, es))
            if (overlap / max(0.1, min(cd, ee - es))) > 0.45:
                if (float(cand.get("importance", 0.8)) * float(cand.get("confidence", 0.85))) > (float(ex.get("importance", 0.8)) * float(ex.get("confidence", 0.85))):
                    merged[idx] = cand
                matched = True
                break
            e_toks = _tokenize(f"{ex.get('topic', '')} {ex.get('subtopic', '')} {ex.get('title', '')}")
            if -5.0 <= (cs - ee) <= 3.0 and _jaccard(c_toks, e_toks) >= 0.5 and (max(ee, ce) - min(es, cs)) <= max_clip_seconds:
                ex["end"] = round(max(ee, ce), 2)
                ex["key_points"] = list(dict.fromkeys((ex.get("key_points") or []) + (cand.get("key_points") or [])))[:5]
                ex["keywords"] = list(dict.fromkeys((ex.get("keywords") or []) + (cand.get("keywords") or [])))[:8]
                ex["importance"] = max(float(ex.get("importance", 0.8)), float(cand.get("importance", 0.8)))
                matched = True
                break
        if not matched:
            merged.append(cand)
    return merged


def _extract_top_terms(text: str, limit: int = 5) -> List[str]:
    freq: Dict[str, int] = {}
    for tok in _tokenize(text):
        freq[tok] = freq.get(tok, 0) + 1
    return [k for k, _ in sorted(freq.items(), key=lambda kv: (-kv[1], kv[0]))[:limit]]


def _derive_labels(block_text: str, tone: str, language: str) -> Dict[str, Any]:
    sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", block_text) if len(s.strip()) > 10] or [block_text.strip()]
    terms = _extract_top_terms(block_text, limit=5)
    p_kw = terms[0].capitalize() if terms else "Core Concept"
    s_kw = terms[1].capitalize() if len(terms) > 1 else ""
    topic_name = f"{p_kw} & {s_kw}" if s_kw else p_kw
    m = re.search(r"(?:learning|understand|about|covering|explore|called|is)\s+([A-Za-z0-9\s\-]{3,36}?)(?:[.,;!?]|$)", sents[0], re.IGNORECASE)
    if m and len(m.group(1).split()) <= 5:
        topic_name = m.group(1).strip().title()
    clean_first = sents[0].rstrip(".!?")
    title = clean_first[:60] if len(clean_first) <= 58 else f"{topic_name}: Key Breakdown"[:60]
    hook = (
        f"Samjho {topic_name} ka core concept: {sents[0][:80]}" if language == "hinglish"
        else f"Wait until you hear this breakdown of {topic_name}:" if tone == "genz"
        else f"Key takeaway on {topic_name}:" if tone == "professional"
        else f"Understanding {topic_name}: {sents[0][:95]}"
    )
    cap = " ".join(sents[:2])
    return {
        "topic": topic_name,
        "subtopic": f"{p_kw} ({s_kw})" if s_kw else p_kw,
        "title": title,
        "hook": hook,
        "caption": (cap[:317] + "...") if len(cap) > 320 else cap,
        "hashtags": [f"#{re.sub(r'[^A-Za-z0-9]', '', k).capitalize()}" for k in terms[:5] if k] or ["#Learning", "#Insights"],
        "keywords": terms or ["concept"],
        "key_points": [s.rstrip(".!?") for s in sents[:3]],
    }


def analyze_transcript_heuristic(
    segments: List[Dict[str, Any]],
    tone: str,
    language: str,
    min_clip_seconds: int,
    max_clip_seconds: int,
    max_clips: int,
) -> Dict[str, Any]:
    units = build_sentence_units(segments)
    if not units:
        return {"summary": "No complete sentences detected in transcript.", "keywords": [], "topics": []}
    global_kws = _extract_top_terms(" ".join(u["text"] for u in units), limit=8)
    blocks: List[List[Dict[str, Any]]] = [[units[0]]]
    for idx in range(1, len(units)):
        prev, curr = units[idx - 1], units[idx]
        cur_blk = blocks[-1]
        if (curr["end"] - cur_blk[0]["start"]) > max_clip_seconds:
            blocks.append([curr])
        elif (prev["end"] - cur_blk[0]["start"]) >= min_clip_seconds and (
            (curr["start"] - prev["end"]) >= 1.5
            or any(curr["text"].lower().startswith(p) for p in TRANSITION_PHRASES)
            or _jaccard(_tokenize(prev["text"]), _tokenize(curr["text"])) < 0.08
        ):
            blocks.append([curr])
        else:
            cur_blk.append(curr)

    topics: List[Dict[str, Any]] = []
    for blk in blocks:
        bs, be = blk[0]["start"], blk[-1]["end"]
        if (be - bs) < min(5.0, float(min_clip_seconds)) and len(blocks) > 1:
            continue
        blk_text = " ".join(u["text"] for u in blk)
        meta = _derive_labels(blk_text, tone, language)
        richness = min(0.92, 0.55 + len(set(_tokenize(blk_text))) * 0.025)
        topics.append({
            **meta,
            "start": round(bs, 2),
            "end": round(be, 2),
            "importance": round(richness, 2),
            "confidence": 0.6,
            "reason": f"Heuristic sentence-aligned segmentation ({len(blk)} sentence units).",
        })
    if len(topics) > max_clips:
        topics = sorted(sorted(topics, key=lambda t: t["importance"], reverse=True)[:max_clips], key=lambda t: t["start"])
    summary_terms = ", ".join(global_kws[:4]) if global_kws else "spoken content"
    return {"summary": f"Heuristic breakdown covering {summary_terms} across {len(topics)} detected segments.", "keywords": global_kws, "topics": topics}


async def analyze_transcript(
    segments: List[Dict[str, Any]],
    purpose: str = "general",
    tone: str = "educational",
    language: str = "english",
    min_clip_seconds: int = 15,
    max_clip_seconds: int = 60,
    max_clips: int = 5,
) -> Tuple[Dict[str, Any], Optional[str]]:
    if not segments:
        return {"summary": "No speech transcript found.", "keywords": [], "topics": []}, "No speech segments available."
    provider = get_ai_provider()
    if provider is None:
        return (
            analyze_transcript_heuristic(segments, tone, language, min_clip_seconds, max_clip_seconds, max_clips),
            "AI API key not configured. Running in local heuristic fallback mode.",
        )

    units = build_sentence_units(segments)
    chunks = chunk_transcript(units, max_chars=8500, overlap_units=3)
    mode_instruction = (
        "Focus on EDUCATIONAL VALUE: teaching moments, definitions, formulas, and cause-effect breakdowns."
        if purpose == "educational"
        else "Focus on GENERAL AUDIENCE IMPACT: self-contained insights, compelling stories, and strong viral hooks."
    )

    all_topics: List[Dict[str, Any]] = []
    summaries: List[str] = []
    all_kws: List[str] = []
    failed = 0
    last_err = ""
    per_chunk = max(2, min(max_clips, math.ceil((max_clips * 1.5) / max(1, len(chunks)))))

    for ch in chunks:
        lines = [f"[{u['start']:.2f}-{u['end']:.2f}] {u['text']}" for u in ch["units"]]
        prev_ctx = f"Previous context:\n{ch['previous_context']}\n\n" if ch["previous_context"] else ""
        prompt = f"""Analyze transcript chunk {ch['chunk_index'] + 1}/{len(chunks)} and extract up to {per_chunk} meaningful clips.
Purpose: {purpose.upper()} ({mode_instruction})
Tone: {tone} | Language: {language} | Duration: {min_clip_seconds}s-{max_clip_seconds}s.
{prev_ctx}Lines:
{chr(10).join(lines)}
Return ONLY JSON matching:
{{"summary": "...", "keywords": ["..."], "confidence_warning": null, "topics": [{{"topic": "...", "subtopic": "...", "start": 0.0, "end": 15.0, "title": "...", "hook": "...", "caption": "...", "hashtags": ["#Tag"], "keywords": ["kw"], "key_points": ["pt"], "importance": 0.9, "confidence": 0.92, "reason": "..."}}]}}"""
        try:
            resp = await provider.generate_json(prompt=prompt, system_prompt=SYSTEM_PROMPT, schema_model=AITopicAnalysisResponse, timeout=25.0, max_retries=2)
            if resp.get("summary"):
                summaries.append(resp["summary"])
            all_kws.extend(resp.get("keywords") or [])
            all_topics.extend(resp.get("topics") or [])
        except Exception as exc:
            failed += 1
            last_err = str(exc)

    if failed == len(chunks):
        return (
            analyze_transcript_heuristic(segments, tone, language, min_clip_seconds, max_clip_seconds, max_clips),
            f"AI analysis ({provider.name}) failed ({last_err}). Showing local heuristic fallback results.",
        )
    merged = merge_chunk_topics(all_topics, max_clip_seconds=max_clip_seconds)
    warn = f"{failed}/{len(chunks)} chunks fell back ({last_err})." if failed else None
    comb_sum = " ".join(summaries[:3]).strip()
    return {
        "summary": (comb_sum[:447] + "...") if len(comb_sum) > 450 else (comb_sum or "Context-aware topic breakdown completed."),
        "keywords": list(dict.fromkeys(k.strip() for k in all_kws if k and k.strip()))[:10],
        "topics": merged,
    }, warn
