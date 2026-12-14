import logging
import math
import re
from typing import Any, Dict, List, Optional, Set, Tuple
from app.services.ai_providers import AITopicAnalysisResponse, ProviderError, get_ai_provider

logger = logging.getLogger("repurposer.analysis")

SYSTEM_PROMPT = """You are an elite video editor, curriculum analyst, and social media strategist.
Your task is to analyze a timestamped transcript using a strict TOPIC -> MAIN KEYWORDS -> CLIP CUT workflow:

1. Identify each distinct topic and extract its 3-5 core domain keywords/keyphrases (real concepts, nouns, methods, or named entities—NEVER generic filler words like "using", "let", "next", "today", "video").
2. Determine clip start/end timestamps cleanly around complete explanations of those main keywords. NEVER cut mid-sentence or mix unrelated topics into one clip.
3. Ground every clip's title, hook, caption, and hashtags directly in its verified topic and main keywords.
4. Timestamps MUST come strictly from the provided transcript lines and fit within the requested min and max duration.
5. Return ONLY valid JSON matching the exact schema requested."""

STOPWORDS: Set[str] = {
    # Articles, pronouns, prepositions, conjunctions
    "the", "and", "for", "with", "that", "this", "these", "those", "from", "into", "onto",
    "upon", "over", "under", "about", "above", "below", "between", "through", "during",
    "before", "after", "while", "where", "when", "which", "who", "whom", "whose", "what",
    "why", "how", "are", "was", "were", "been", "being", "have", "has", "had", "having",
    "will", "would", "shall", "should", "can", "could", "may", "might", "must", "does",
    "did", "doing", "done", "you", "your", "yours", "they", "their", "theirs", "them",
    "our", "ours", "his", "her", "hers", "its", "not", "but", "nor", "yet", "also",
    "only", "just", "very", "more", "most", "some", "such", "many", "much", "each",
    "every", "both", "few", "other", "another", "than", "then", "now", "here", "there",
    # Conversational fillers & weak discourse verbs/nouns
    "let", "lets", "using", "use", "used", "uses", "make", "makes", "making", "made",
    "get", "gets", "getting", "got", "give", "gives", "giving", "gave", "take", "takes",
    "taking", "took", "come", "comes", "coming", "came", "want", "wants", "need", "needs",
    "know", "knows", "knowing", "think", "thinks", "look", "looks", "looking", "see",
    "sees", "seeing", "say", "says", "saying", "said", "tell", "tells", "talk", "talks",
    "talking", "show", "shows", "showing", "keep", "keeps", "start", "starts", "work",
    "works", "working", "today", "hello", "welcome", "guys", "everyone", "someone",
    "something", "anything", "everything", "nothing", "thing", "things", "way", "ways",
    "really", "actually", "basically", "literally", "simply", "probably", "maybe",
    "especially", "particularly", "usually", "often", "always", "never", "still",
    "even", "well", "okay", "right", "yeah", "first", "second", "third", "next",
    "last", "finally", "already", "soon", "again", "back", "down", "inside", "outside",
    "without", "within", "around", "because", "since", "although", "though", "however",
    "therefore", "instead", "almost", "enough", "either", "neither", "able", "different",
    "important", "understand", "covering", "covered", "cover", "explore", "exploring",
    "comprehensive", "deep", "dive", "video", "clip", "session", "lecture", "episode",
    "part", "step", "chapter", "example", "called", "mean", "means", "meaning",
}

ANCHOR_WORDS: Set[str] = {
    "architecture", "algorithm", "management", "optimization", "pipeline", "framework",
    "principle", "strategy", "performance", "security", "database", "protocol",
    "theorem", "equation", "formula", "mechanism", "workflow", "pattern", "design",
    "analysis", "retention", "analytics", "automation", "scalability", "latency",
}

TRANSITION_PHRASES = (
    "now let's", "now let us", "moving on", "let's understand", "let us understand",
    "another ", "the second ", "the third ", "the first ", "first,", "second,", "third,",
    "finally,", "in summary", "to summarize", "on the other hand", "however,",
    "today we cover", "next,", "chapter ", "part ", "step ",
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
    tokens = re.findall(r"\b[a-zA-Z][a-zA-Z0-9_-]{2,}\b", (text or "").lower())
    return [t.strip("-_") for t in tokens if len(t.strip("-_")) >= 3 and t.strip("-_") not in STOPWORDS]


def _extract_candidate_phrases(text: str) -> List[str]:
    """Extract clean single domain tokens + meaningful adjacent 2-word keyphrases."""
    raw_words = re.findall(r"\b[a-zA-Z][a-zA-Z0-9_-]{1,}\b", (text or ""))
    unigrams = _tokenize(text)
    bigrams: List[str] = []
    for i in range(len(raw_words) - 1):
        w1 = raw_words[i].lower().strip("-_")
        w2 = raw_words[i + 1].lower().strip("-_")
        if (
            len(w1) >= 3
            and len(w2) >= 3
            and w1 not in STOPWORDS
            and w2 not in STOPWORDS
            and w1 != w2
        ):
            bigrams.append(f"{w1} {w2}")
    return unigrams + bigrams


def build_idf_map(units: List[Dict[str, Any]]) -> Dict[str, float]:
    """Compute smoothed IDF across transcript sentence units to downweight generic terms."""
    n_docs = max(1, len(units))
    df: Dict[str, int] = {}
    for u in units:
        terms = set(_extract_candidate_phrases(u.get("text", "")))
        for term in terms:
            df[term] = df.get(term, 0) + 1
    return {term: math.log((n_docs + 1.0) / (cnt + 1.0)) + 1.0 for term, cnt in df.items()}


def extract_main_keywords(
    text: str,
    idf_map: Optional[Dict[str, float]] = None,
    limit: int = 5,
) -> List[str]:
    """
    Score and extract main domain keywords & bi-gram concepts using TF-IDF + phrase boost,
    keeping non-overlapping high-signal concepts ordered by relevance.
    """
    if not text or not text.strip():
        return []
    candidates = _extract_candidate_phrases(text)
    if not candidates:
        return []

    tf: Dict[str, int] = {}
    for c in candidates:
        tf[c] = tf.get(c, 0) + 1

    # Detect capitalized Proper/Technical terms in original text for bonus
    proper_terms = {w.lower() for w in re.findall(r"\b[A-Z][A-Za-z0-9]{2,}\b", text)}

    scored: Dict[str, float] = {}
    total = max(1, len(candidates))
    for term, count in tf.items():
        idf = idf_map.get(term, 1.4) if idf_map else 1.4
        score = (count / total) * idf
        words = term.split()
        if len(words) == 2:
            score *= 1.55  # Prefer specific multi-word concepts ("memory management", "event loops")
        if any(w in ANCHOR_WORDS for w in words):
            score *= 1.25
        if any(w in proper_terms for w in words):
            score *= 1.20
        if len(term) >= 7:
            score *= 1.08
        scored[term] = score

    ranked = sorted(scored.items(), key=lambda kv: (-kv[1], -len(kv[0]), kv[0]))
    chosen: List[str] = []
    covered_words: Set[str] = set()

    # Pass 1: Prefer strong bi-grams and distinct unigrams without redundant overlap
    for term, _ in ranked:
        words = set(term.split())
        if len(words) == 2:
            if not (words & covered_words):
                chosen.append(term)
                covered_words.update(words)
        else:
            if term not in covered_words:
                chosen.append(term)
                covered_words.add(term)
        if len(chosen) >= limit:
            break

    # Pass 2: Backfill up to limit if deduplication was too strict
    if len(chosen) < limit:
        for term, _ in ranked:
            if term not in chosen:
                chosen.append(term)
            if len(chosen) >= limit:
                break

    return [t.title() if " " in t or t in proper_terms else t for t in chosen[:limit]]


def _jaccard(a: List[str], b: List[str]) -> float:
    sa, sb = {x.lower() for x in a}, {x.lower() for x in b}
    return len(sa & sb) / len(sa | sb) if sa and sb else 0.0


def _format_kw_label(kw: str) -> str:
    return " ".join(w.upper() if len(w) <= 3 and w.isupper() else w.capitalize() for w in kw.strip().split())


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
        c_toks = _tokenize(f"{cand.get('topic', '')} {cand.get('subtopic', '')} {' '.join(cand.get('keywords') or [])}")
        matched = False
        for idx, ex in enumerate(merged):
            es, ee = float(ex["start"]), float(ex["end"])
            overlap = max(0.0, min(ce, ee) - max(cs, es))
            if (overlap / max(0.1, min(cd, ee - es))) > 0.45:
                if (float(cand.get("importance", 0.8)) * float(cand.get("confidence", 0.85))) > (float(ex.get("importance", 0.8)) * float(ex.get("confidence", 0.85))):
                    merged[idx] = cand
                matched = True
                break
            e_toks = _tokenize(f"{ex.get('topic', '')} {ex.get('subtopic', '')} {' '.join(ex.get('keywords') or [])}")
            if -5.0 <= (cs - ee) <= 3.0 and _jaccard(c_toks, e_toks) >= 0.45 and (max(ee, ce) - min(es, cs)) <= max_clip_seconds:
                ex["end"] = round(max(ee, ce), 2)
                ex["key_points"] = list(dict.fromkeys((ex.get("key_points") or []) + (cand.get("key_points") or [])))[:5]
                ex["keywords"] = list(dict.fromkeys((ex.get("keywords") or []) + (cand.get("keywords") or [])))[:8]
                ex["importance"] = max(float(ex.get("importance", 0.8)), float(cand.get("importance", 0.8)))
                matched = True
                break
        if not matched:
            merged.append(cand)
    return merged


def _derive_labels(
    block_text: str,
    tone: str,
    language: str,
    idf_map: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", block_text) if len(s.strip()) > 10] or [block_text.strip()]
    main_kws = extract_main_keywords(block_text, idf_map=idf_map, limit=5)

    p_kw = _format_kw_label(main_kws[0]) if main_kws else "Core Concept"
    s_kw = _format_kw_label(main_kws[1]) if len(main_kws) > 1 else ""
    topic_name = f"{p_kw}: {s_kw}" if (s_kw and len(f"{p_kw}: {s_kw}") <= 44) else p_kw

    # Pick the sentence with highest concentration of the top keywords for headline/caption anchoring
    kw_set = {w for k in main_kws[:3] for w in k.lower().split()}
    best_sent = max(
        sents,
        key=lambda s: sum(1 for w in _tokenize(s) if w in kw_set) + (0.2 if s == sents[0] else 0.0),
    )
    clean_best = best_sent.rstrip(".!?")
    title = clean_best[:62] if len(clean_best) <= 60 else f"{p_kw} — Key Breakdown"[:62]

    hook = (
        f"Samjho {p_kw} ka main concept: {best_sent[:85]}" if language == "hinglish"
        else f"Why {p_kw} changes everything here:" if tone == "genz"
        else f"Strategic takeaway on {p_kw}:" if tone == "professional"
        else f"Key Insight on {p_kw}: {best_sent[:95]}"
    )
    cap = " ".join(sents[:3])
    hashtags = [
        "#" + re.sub(r"[^A-Za-z0-9]", "", _format_kw_label(k))
        for k in main_kws[:5]
        if re.sub(r"[^A-Za-z0-9]", "", k)
    ]
    return {
        "topic": topic_name,
        "subtopic": f"{p_kw} ({s_kw})" if s_kw else p_kw,
        "title": title,
        "hook": hook,
        "caption": (cap[:317] + "...") if len(cap) > 320 else cap,
        "hashtags": hashtags or ["#KeyInsights"],
        "keywords": main_kws or ["concept"],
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
    """
    Keyword-first semantic segmentation:
    1. Build TF-IDF map across the full transcript.
    2. Extract main keywords per sentence unit.
    3. Detect topic-keyword shifts cleanly at sentence boundaries to form topic blocks.
    4. Cut and label each block strictly from its extracted topic keywords.
    """
    units = build_sentence_units(segments)
    if not units:
        return {"summary": "No complete sentences detected in transcript.", "keywords": [], "topics": []}

    idf_map = build_idf_map(units)
    full_text = " ".join(u["text"] for u in units)
    global_kws = extract_main_keywords(full_text, idf_map=idf_map, limit=8)

    # Pre-compute dominant keywords for every sentence unit before cutting clips
    unit_kws: List[List[str]] = [extract_main_keywords(u["text"], idf_map=idf_map, limit=4) for u in units]

    blocks: List[List[Dict[str, Any]]] = [[units[0]]]
    block_kw_sets: List[List[str]] = [list(unit_kws[0])]

    for idx in range(1, len(units)):
        prev, curr = units[idx - 1], units[idx]
        cur_blk = blocks[-1]
        cur_dur = prev["end"] - cur_blk[0]["start"]
        next_dur = curr["end"] - cur_blk[0]["start"]

        block_text_so_far = " ".join(u["text"] for u in cur_blk)
        cur_block_kws = extract_main_keywords(block_text_so_far, idf_map=idf_map, limit=5)
        next_kws = unit_kws[idx]

        # Topic shift = low concept overlap between the active block's main keywords and next sentence's keywords
        kw_overlap = _jaccard(cur_block_kws, next_kws)
        explicit_shift = any(curr["text"].lower().startswith(p) for p in TRANSITION_PHRASES)
        silence_gap = (curr["start"] - prev["end"]) >= 1.5

        if next_dur > max_clip_seconds:
            blocks.append([curr])
            block_kw_sets.append(list(next_kws))
        elif cur_dur >= min_clip_seconds and (kw_overlap < 0.14 or explicit_shift or silence_gap):
            blocks.append([curr])
            block_kw_sets.append(list(next_kws))
        else:
            cur_blk.append(curr)
            block_kw_sets[-1] = extract_main_keywords(f"{block_text_so_far} {curr['text']}", idf_map=idf_map, limit=5)

    topics: List[Dict[str, Any]] = []
    for blk in blocks:
        bs, be = blk[0]["start"], blk[-1]["end"]
        if (be - bs) < min(5.0, float(min_clip_seconds)) and len(blocks) > 1:
            continue
        blk_text = " ".join(u["text"] for u in blk)
        meta = _derive_labels(blk_text, tone, language, idf_map=idf_map)
        kw_density = min(0.95, 0.52 + len(meta["keywords"]) * 0.06 + min(0.15, len(set(_tokenize(blk_text))) * 0.015))
        topics.append({
            **meta,
            "start": round(bs, 2),
            "end": round(be, 2),
            "importance": round(kw_density, 2),
            "confidence": 0.72,
            "reason": f"Keyword-guided topic segmentation ({', '.join(meta['keywords'][:3])}).",
        })

    if len(topics) > max_clips:
        topics = sorted(sorted(topics, key=lambda t: t["importance"], reverse=True)[:max_clips], key=lambda t: t["start"])
    summary_terms = ", ".join(global_kws[:5]) if global_kws else "spoken content"
    return {
        "summary": f"Topic & keyword breakdown covering {summary_terms} across {len(topics)} focused clips.",
        "keywords": global_kws,
        "topics": topics,
    }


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
            "AI API key not configured. Running local TF-IDF keyword-guided topic segmentation.",
        )

    units = build_sentence_units(segments)
    idf_map = build_idf_map(units)
    chunks = chunk_transcript(units, max_chars=8500, overlap_units=3)
    mode_instruction = (
        "Focus on EDUCATIONAL VALUE: isolate distinct concepts, definitions, formulas, and explanations cleanly by topic keywords."
        if purpose == "educational"
        else "Focus on GENERAL AUDIENCE IMPACT: extract high-signal stories, core insights, and distinct topic hooks."
    )

    all_topics: List[Dict[str, Any]] = []
    summaries: List[str] = []
    all_kws: List[str] = []
    failed = 0
    last_err = ""
    per_chunk = max(2, min(max_clips, math.ceil((max_clips * 1.5) / max(1, len(chunks)))))

    for ch in chunks:
        lines = [f"[{u['start']:.2f}-{u['end']:.2f}] {u['text']}" for u in ch["units"]]
        chunk_text = " ".join(u["text"] for u in ch["units"])
        hint_kws = extract_main_keywords(chunk_text, idf_map=idf_map, limit=8)
        prev_ctx = f"Previous context:\n{ch['previous_context']}\n\n" if ch["previous_context"] else ""
        prompt = f"""Analyze transcript chunk {ch['chunk_index'] + 1}/{len(chunks)} using TOPIC -> MAIN KEYWORDS -> CLIP BOUNDARIES.
Candidate core keywords in this section: {', '.join(hint_kws)}.
Extract up to {per_chunk} meaningful clips.
Purpose: {purpose.upper()} ({mode_instruction})
Tone: {tone} | Language: {language} | Duration: {min_clip_seconds}s-{max_clip_seconds}s.
{prev_ctx}Lines:
{chr(10).join(lines)}
Return ONLY JSON matching:
{{"summary": "...", "keywords": ["..."], "confidence_warning": null, "topics": [{{"topic": "...", "subtopic": "...", "start": 0.0, "end": 15.0, "title": "...", "hook": "...", "caption": "...", "hashtags": ["#Tag"], "keywords": ["main concept 1", "main concept 2"], "key_points": ["pt"], "importance": 0.9, "confidence": 0.92, "reason": "..."}}]}}"""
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
            f"AI analysis ({provider.name}) failed ({last_err}). Showing local keyword-guided fallback results.",
        )
    merged = merge_chunk_topics(all_topics, max_clip_seconds=max_clip_seconds)
    warn = f"{failed}/{len(chunks)} chunks fell back ({last_err})." if failed else None
    comb_sum = " ".join(summaries[:3]).strip()
    verified_global = [k for k in dict.fromkeys(k.strip() for k in all_kws if k and k.strip()) if k.lower() not in STOPWORDS][:10]
    if not verified_global:
        verified_global = extract_main_keywords(" ".join(u["text"] for u in units), idf_map=idf_map, limit=8)
    return {
        "summary": (comb_sum[:447] + "...") if len(comb_sum) > 450 else (comb_sum or "Context-aware topic breakdown completed."),
        "keywords": verified_global,
        "topics": merged,
    }, warn
