import re
from typing import Any, Dict, List
from app.services.nlp.analyzer import build_sentence_units


def _clamp(val: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, val))


def _split_long_topic(
    topic_dict: Dict[str, Any],
    units: List[Dict[str, Any]],
    start: float,
    end: float,
    min_clip_seconds: int,
    max_clip_seconds: int,
) -> List[Dict[str, Any]]:
    in_range = [u for u in units if u["end"] > start and u["start"] < end]
    if not in_range or (end - start) <= max_clip_seconds:
        return [{**topic_dict, "start": start, "end": end}]

    slices: List[List[Dict[str, Any]]] = []
    cur: List[Dict[str, Any]] = []
    for u in in_range:
        if not cur or (u["end"] - cur[0]["start"]) <= max_clip_seconds:
            cur.append(u)
        else:
            slices.append(cur)
            cur = [u]
    if cur and not (slices and (cur[-1]["end"] - cur[0]["start"]) < min(5.0, float(min_clip_seconds))):
        slices.append(cur)

    out: List[Dict[str, Any]] = []
    base_sub = topic_dict.get("subtopic") or topic_dict.get("topic") or "Part"
    for idx, grp in enumerate(slices, 1):
        ss, se = grp[0]["start"], grp[-1]["end"]
        if (se - ss) < 3.0:
            continue
        out.append({
            **topic_dict,
            "subtopic": f"{base_sub} (Part {idx})" if len(slices) > 1 else base_sub,
            "title": (f"{topic_dict.get('title', 'Highlight')} ({idx}/{len(slices)})" if len(slices) > 1 else topic_dict.get("title", "Highlight"))[:65],
            "start": round(ss, 2),
            "end": round(se, 2),
        })
    return out or [{**topic_dict, "start": start, "end": min(end, round(start + max_clip_seconds, 2))}]


def validate_and_rank(
    raw_topics: List[Dict[str, Any]],
    segments: List[Dict[str, Any]],
    total_duration: float,
    scenes: List[float],
    min_clip_seconds: int = 15,
    max_clip_seconds: int = 60,
    max_clips: int = 5,
) -> List[Dict[str, Any]]:
    """Snap AI/heuristic timestamps to sentence boundaries, score clips, deduplicate, and rank."""
    if not segments or not raw_topics:
        return []
    if total_duration <= 0:
        total_duration = float(segments[-1]["end"])

    units = build_sentence_units(segments)
    unit_starts = [u["start"] for u in units]
    unit_ends = [u["end"] for u in units]
    all_starts = sorted(set(unit_starts + [float(s["start"]) for s in segments]))
    all_ends = sorted(set(unit_ends + [float(s["end"]) for s in segments]))

    expanded: List[Dict[str, Any]] = []
    for t in raw_topics:
        rs = _clamp(float(t.get("start", 0.0)), 0.0, total_duration)
        re_ = _clamp(float(t.get("end", rs + 30.0)), 0.0, total_duration)
        if re_ <= rs:
            continue
        sc = [b for b in unit_starts if abs(b - rs) <= 8.0] or [b for b in all_starts if abs(b - rs) <= 8.0]
        snapped_s = min(sc, key=lambda b: abs(b - rs)) if sc else rs
        ec = [b for b in unit_ends if abs(b - re_) <= 8.0 and b > snapped_s] or [b for b in all_ends if abs(b - re_) <= 8.0 and b > snapped_s]
        snapped_e = min(ec, key=lambda b: abs(b - re_)) if ec else re_
        if snapped_e <= snapped_s:
            continue
        for part in _split_long_topic(t, units, snapped_s, snapped_e, min_clip_seconds, max_clip_seconds):
            part["_sa"] = part["start"] in unit_starts
            part["_ea"] = part["end"] in unit_ends
            expanded.append(part)

    candidates: List[Dict[str, Any]] = []
    for t in expanded:
        start, end = float(t["start"]), float(t["end"])
        if (end - start) < min_clip_seconds and (start + min_clip_seconds) <= total_duration:
            ve = [b for b in unit_ends if min_clip_seconds <= (b - start) <= max_clip_seconds] or [b for b in all_ends if min_clip_seconds <= (b - start) <= max_clip_seconds]
            if ve:
                end = min(ve)
        if (end - start) > max_clip_seconds:
            ve = [b for b in unit_ends if start < b <= start + max_clip_seconds] or [b for b in all_ends if start < b <= start + max_clip_seconds]
            end = max(ve) if ve else min(total_duration, round(start + max_clip_seconds, 2))
        dur = round(end - start, 2)
        if dur < 3.0:
            continue

        segs = [s for s in segments if float(s["end"]) > start and float(s["start"]) < end]
        if not segs:
            continue
        clip_text = " ".join(s["text"] for s in segs)
        words = clip_text.split()
        speech_cov = sum(max(0.0, min(end, float(s["end"])) - max(start, float(s["start"]))) for s in segs)

        imp = _clamp(float(t.get("importance", 0.8)))
        conf = _clamp(float(t.get("confidence", 0.85)))
        topic_rel = 0.7 * imp + 0.3 * conf
        ctx_comp = 1.0 if (t.get("_sa") and t.get("_ea")) else 0.75
        tq = _clamp(speech_cov / max(1.0, dur))
        kws = [k.lower() for k in (t.get("keywords") or []) if isinstance(k, str) and k.strip()]
        kw_rel = _clamp(sum(1 for k in kws if k in clip_text.lower()) / len(kws), 0.3, 1.0) if kws else 0.65
        kps = t.get("key_points") or []
        sent_cnt = len([s for s in re.split(r"[.!?]+", clip_text) if len(s.strip()) > 6])
        exp_comp = _clamp((0.5 if len(words) >= 18 else 0.25) + (0.25 if sent_cnt >= 2 else 0.1) + (0.25 if len(kps) >= 2 else 0.1))
        speech_act = _clamp(((len(words) / max(1.0, dur)) - 0.8) / 2.2)
        scene_ch = 1.0 if any(abs(sc - start) <= 3.0 for sc in scenes) else 0.5
        dur_suit = 1.0 if min_clip_seconds <= dur <= max_clip_seconds else 0.7

        score = round(0.28 * topic_rel + 0.16 * ctx_comp + 0.12 * tq + 0.10 * kw_rel + 0.12 * exp_comp + 0.08 * speech_act + 0.06 * scene_ch + 0.08 * dur_suit, 3)
        ai_reason = (t.get("reason") or "").strip()
        rationale = f"Quality {int(round(score * 100))}% (sentence-aligned, {len(words)} words, {dur:.1f}s)."
        candidates.append({
            "topic": t.get("topic", "Key Insight"), "subtopic": t.get("subtopic", ""),
            "start": round(start, 2), "end": round(end, 2), "duration": dur,
            "original_duration": dur, "adjusted_duration": dur, "speed": 1.0,
            "preserve_pitch": True, "speed_processed": False,
            "importance": round(imp, 2), "confidence": round(conf, 2), "score": score,
            "reason": f"{ai_reason} — {rationale}" if ai_reason else rationale,
            "quality_breakdown": {"topic_relevance": round(topic_rel, 2), "context_completeness": round(ctx_comp, 2), "keyword_relevance": round(kw_rel, 2)},
            "title": t.get("title", "Key Highlight"), "hook": t.get("hook", ""),
            "caption": t.get("caption", ""), "hashtags": t.get("hashtags", []),
            "keywords": t.get("keywords", []), "key_points": kps,
        })

    candidates.sort(key=lambda c: c["score"], reverse=True)
    selected: List[Dict[str, Any]] = []
    for cand in candidates:
        overlaps = any(
            max(0.0, min(cand["end"], s["end"]) - max(cand["start"], s["start"])) > 0.30 * max(0.1, min(cand["duration"], s["duration"]))
            for s in selected
        )
        if not overlaps:
            selected.append(cand)
        if len(selected) >= max_clips:
            break
    selected.sort(key=lambda c: c["start"])
    for idx, c in enumerate(selected, 1):
        c["id"] = f"clip_{idx}"
    return selected
