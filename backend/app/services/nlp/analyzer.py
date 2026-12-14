import logging
import math
import re
from typing import Any, Dict, List, Optional, Set, Tuple
from app.services.ai_providers import AITopicAnalysisResponse, ProviderError, get_ai_provider

logger = logging.getLogger("repurposer.analysis")

SYSTEM_PROMPT = """You are an elite video editor, curriculum analyst, and social media strategist.
Analyze the source title and timestamped transcript to produce topic-grounded, high-signal clips:

Critical Rules:
1. DOMAIN & TOPIC GROUNDING:
   - If the content is EDUCATIONAL (e.g., Python, Math, Biology, Finance, AI), extract the ACTUAL subject concepts and technical topics taught (e.g., "Variables", "Data Types", "Lists", "Functions", "Loops")—NEVER conversational filler ("shift enter", "put", "going", "like", "one", "allowed", "click", "guys").
   - If the content is PROCEDURAL / STEP-BY-STEP (e.g., Makeup tutorial, Cooking recipe, Fitness, DIY), structure the clips cleanly as sequential STEPS performed in the video (e.g., topic/title starting with "Step 1: Primer Application", "Step 2: Foundation Blending", "Step 3: Eye Makeup & Liner") with the actual products, tools, or techniques as keywords.
2. COMPLETE THOUGHTS ONLY: Cut clip timestamps cleanly around complete explanations or complete steps at sentence boundaries. NEVER cut mid-sentence.
3. Ground titles, hooks, captions, and hashtags strictly in those verified topic/step keywords.
4. Timestamps MUST come directly from the transcript lines and fit the min/max duration bounds.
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
    # Spoken-transcript fillers, numbers, generic verbs, adjectives & UI noise
    "let", "lets", "using", "use", "used", "uses", "make", "makes", "making", "made",
    "get", "gets", "getting", "got", "give", "gives", "giving", "gave", "take", "takes",
    "taking", "took", "come", "comes", "coming", "came", "want", "wants", "wanted",
    "need", "needs", "needed", "know", "knows", "knowing", "knew", "think", "thinks",
    "look", "looks", "looking", "looked", "see", "sees", "seeing", "saw", "say", "says",
    "saying", "said", "tell", "tells", "telling", "told", "talk", "talks", "talking",
    "show", "shows", "showing", "shown", "keep", "keeps", "keeping", "kept", "start",
    "starts", "starting", "work", "works", "working", "put", "puts", "putting", "set",
    "allow", "allows", "allowed", "allowing", "press", "pressing", "click", "clicking",
    "hit", "hitting", "shift", "enter", "ctrl", "alt", "backspace", "spacebar", "mouse",
    "going", "gonna", "wanna", "gotta", "kinda", "sort", "like", "likes", "liked",
    "today", "hello", "welcome", "store", "stores", "stored", "storing", "cleanly",
    "guys", "folks", "everyone", "someone", "something", "anything", "everything", "nothing",
    "thing", "things", "way", "ways", "lot", "lots", "bit", "kind", "really", "actually",
    "basically", "literally", "simply", "probably", "maybe", "especially", "particularly",
    "usually", "often", "always", "never", "still", "even", "well", "okay", "right",
    "yeah", "yes", "sure", "fine", "please", "thank", "thanks", "one", "two", "three",
    "four", "five", "six", "seven", "eight", "nine", "ten", "hundred", "first", "second",
    "third", "next", "last", "finally", "already", "soon", "again", "back", "down",
    "inside", "outside", "without", "within", "around", "because", "since", "although",
    "though", "however", "therefore", "instead", "almost", "enough", "either", "neither",
    "able", "different", "same", "important", "understand", "covering", "covered", "cover",
    "explore", "exploring", "comprehensive", "deep", "dive", "video", "clip", "session",
    "lecture", "episode", "tutorial", "course", "class", "minute", "minutes", "part",
    "step", "chapter", "example", "called", "mean", "means", "meaning", "good", "great",
    "nice", "best", "better", "bad", "easy", "simple", "hard", "little", "big", "small",
    "new", "old", "true", "false", "number", "numbers", "notice", "remember", "check",
    "pretty", "quite", "rather", "easily", "quickly", "basically", "already", "run",
    "running", "open", "opened", "close", "closed", "write", "writing", "wrote",
    "subscribe", "channel", "comment", "below", "guys", "hey", "bye", "onto",
}

# Domain concept glossaries: boosted strongly when detected in that domain
DOMAIN_PROFILES: Dict[str, Dict[str, Any]] = {
    "programming_python": {
        "triggers": {"python", "jupyter", "colab", "pycharm", "vscode", "variable", "variables", "tuple", "tuples", "dictionary", "dictionaries", "list", "lists", "def", "function", "functions", "loop", "loops", "indentation", "pandas", "numpy"},
        "procedural": False,
        "concepts": {
            "python", "variable", "variables", "data type", "data types", "string", "strings",
            "integer", "integers", "float", "floats", "boolean", "booleans", "list", "lists",
            "tuple", "tuples", "dictionary", "dictionaries", "set", "sets", "loop", "loops",
            "for loop", "while loop", "function", "functions", "parameter", "parameters",
            "argument", "arguments", "return value", "class", "classes", "object", "objects",
            "inheritance", "module", "modules", "package", "packages", "pip", "syntax",
            "indentation", "slicing", "indexing", "f-string", "operator", "operators",
            "conditional", "if else", "elif", "recursion", "lambda", "list comprehension",
            "exception handling", "try except", "file handling", "debugging", "print statement",
            "input function", "type casting", "immutable", "mutable", "iteration", "oop",
            "pandas", "numpy", "api", "fastapi", "database", "algorithm", "algorithms",
        },
    },
    "makeup_beauty": {
        "triggers": {"makeup", "primer", "foundation", "concealer", "eyeshadow", "eyeliner", "mascara", "lipstick", "lip gloss", "blush", "contour", "bronzer", "highlighter", "beauty blender", "setting spray", "setting powder", "brow", "skincare"},
        "procedural": True,
        "step_verbs": ("apply", "blend", "prep", "prime", "dab", "buff", "contour", "highlight", "line", "curl", "set", "dust", "sweep", "smudge"),
        "concepts": {
            "skincare", "cleanser", "moisturizer", "sunscreen", "spf", "primer", "color corrector",
            "foundation", "concealer", "beauty blender", "Makeup sponge", "setting powder",
            "loose powder", "compact powder", "contour", "bronzer", "blush", "highlighter",
            "eyebrow", "eyebrows", "brow gel", "brow pencil", "eyeshadow", "crease", "cut crease",
            "smokey eye", "eyeliner", "winged liner", "kajal", "mascara", "lashes", "false lashes",
            "lip liner", "lipstick", "lip gloss", "lip balm", "setting spray", "hydrating mist",
            "matte finish", "dewy finish", "undereye", "cheekbones", "jawline", "t-zone",
        },
    },
    "cooking_culinary": {
        "triggers": {"recipe", "cook", "cooking", "kitchen", "ingredients", "marinate", "preheat", "skillet", "sauce", "simmer", "saute", "bake", "batter", "dough", "seasoning"},
        "procedural": True,
        "step_verbs": ("chop", "dice", "slice", "marinate", "preheat", "heat", "saute", "fry", "simmer", "boil", "whisk", "mix", "fold", "knead", "bake", "roast", "garnish", "serve"),
        "concepts": {
            "ingredients", "marinade", "seasoning", "spices", "aromatics", "sauce", "broth",
            "stock", "batter", "dough", "caramelize", "simmer", "saute", "tempering",
            "roasting", "baking", "garnish", "plating", "emulsion", "reduction", "olive oil",
            "garlic", "ginger", "butter", "flour", "yeast",
        },
    },
    "science_academic": {
        "triggers": {"photosynthesis", "chloroplast", "chlorophyll", "mitochondria", "equation", "theorem", "calculus", "derivative", "integral", "physics", "chemistry", "biology", "molecule", "atom", "neural network", "gradient descent", "machine learning"},
        "procedural": False,
        "concepts": {
            "photosynthesis", "chloroplast", "chloroplasts", "chlorophyll", "mitochondria",
            "cellular respiration", "enzyme", "enzymes", "dna", "rna", "protein synthesis",
            "molecule", "atom", "electron", "thermodynamics", "velocity", "acceleration",
            "gravity", "quantum", "calculus", "derivative", "integral", "probability",
            "statistics", "theorem", "neural network", "neural networks", "backpropagation",
            "gradient descent", "machine learning", "transformer", "attention mechanism",
        },
    },
    "business_finance": {
        "triggers": {"revenue", "profit", "valuation", "investing", "portfolio", "stock", "marketing", "funnel", "conversion", "roi", "startup", "branding", "finance", "compounding"},
        "procedural": False,
        "concepts": {
            "marketing", "conversion rate", "sales funnel", "roi", "revenue", "profit margin",
            "valuation", "compounding", "compound interest", "portfolio", "diversification",
            "index fund", "etf", "budgeting", "cash flow", "liquidity", "branding",
            "positioning", "customer acquisition", "retention", "unit economics",
        },
    },
}

TRANSITION_PHRASES = (
    "now let's", "now let us", "moving on", "let's understand", "let us understand",
    "next,", "after that", "once that", "step ", "part ", "chapter ", "finally,",
    "in summary", "to summarize", "now apply", "now blend", "first,", "second,", "third,",
)

CONCEPT_CUES = [
    re.compile(r"\bwhat (?:is|are) (?:a |an |the )?([a-z][a-z0-9\s-]{2,28}?)(?:[.,;?!]| in | is | are |$)", re.I),
    re.compile(r"\b(?:called|known as|defined as|refers to) (?:a |an |the )?([a-z][a-z0-9\s-]{2,28}?)(?:[.,;?!]| and | that |$)", re.I),
    re.compile(r"\b(?:learn about|talk about|understand|declare|create|using|apply|blend|apply some|grab your|take your|set with) (?:a |an |the |your |some )?([a-z][a-z0-9\s-]{2,28}?)(?:[.,;?!]| to | on | with | in |$)", re.I),
]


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


def detect_content_profile(text: str, source_filename: str = "") -> Tuple[str, bool, Set[str]]:
    """
    Identify domain & whether the video is procedural/step-based (e.g. makeup, cooking)
    using both cleaned filename context and spoken transcript cues.
    """
    title_clean = re.sub(r"[_\-\.\!]+", " ", (source_filename or "").lower())
    combined = f"{title_clean} {text.lower()}"
    best_domain = "general"
    best_hits = 0

    for dom, spec in DOMAIN_PROFILES.items():
        hits = sum(2 if re.search(rf"\b{re.escape(tr)}\b", title_clean) else 1 for tr in spec["triggers"] if re.search(rf"\b{re.escape(tr)}\b", combined))
        if hits > best_hits:
            best_hits = hits
            best_domain = dom

    spec = DOMAIN_PROFILES.get(best_domain, {})
    is_procedural = bool(spec.get("procedural", False))
    if not is_procedural:
        proc_hits = len(re.findall(r"\b(?:step\s+\d+|apply|blend|prep|dab|preheat|whisk|mix|stir|fold|contour|highlight)\b", combined))
        if proc_hits >= 3:
            is_procedural = True
    return best_domain, is_procedural, set(spec.get("concepts", set()))


def _extract_mid_sentence_proper_terms(text: str) -> Set[str]:
    """Only match capitalized nouns inside sentences or uppercase acronyms (never Whisper sentence openers)."""
    terms: Set[str] = set()
    for sent in re.split(r"[.!?]+", text or ""):
        words = sent.strip().split()
        for w in words[1:]:  # Skip index 0 (sentence starter!)
            clean = re.sub(r"[^A-Za-z0-9]", "", w)
            if len(clean) >= 3 and (clean[0].isupper() or clean.isupper()):
                low = clean.lower()
                if low not in STOPWORDS:
                    terms.add(low)
    return terms


def _extract_cue_concepts(text: str) -> Set[str]:
    """Mine noun concepts directly from teaching & procedural cue patterns."""
    found: Set[str] = set()
    for pat in CONCEPT_CUES:
        for m in pat.finditer(text or ""):
            phrase = " ".join(_tokenize(m.group(1)))
            if phrase and 1 <= len(phrase.split()) <= 3:
                found.add(phrase.lower())
    return found


def _extract_candidate_phrases(text: str, domain_concepts: Optional[Set[str]] = None) -> List[str]:
    raw_words = re.findall(r"\b[a-zA-Z][a-zA-Z0-9_-]{1,}\b", (text or ""))
    unigrams = _tokenize(text)
    dom_set = domain_concepts or set()
    raw_bigrams: Dict[str, int] = {}
    for i in range(len(raw_words) - 1):
        w1 = raw_words[i].lower().strip("-_")
        w2 = raw_words[i + 1].lower().strip("-_")
        if len(w1) >= 3 and len(w2) >= 3 and w1 not in STOPWORDS and w2 not in STOPWORDS and w1 != w2:
            bg = f"{w1} {w2}"
            raw_bigrams[bg] = raw_bigrams.get(bg, 0) + 1

    # Keep only meaningful bigrams: curated multi-word domain concepts OR repeated phrases (>=2 hits)
    bigrams: List[str] = []
    for bg, cnt in raw_bigrams.items():
        if bg in dom_set or cnt >= 2:
            bigrams.extend([bg] * cnt)

    low_txt = (text or "").lower()
    for concept in dom_set:
        if " " in concept and re.search(rf"\b{re.escape(concept)}\b", low_txt):
            bigrams.append(concept)
    return unigrams + bigrams


def build_idf_map(units: List[Dict[str, Any]], domain_concepts: Optional[Set[str]] = None) -> Dict[str, float]:
    n_docs = max(1, len(units))
    df: Dict[str, int] = {}
    for u in units:
        terms = set(_extract_candidate_phrases(u.get("text", ""), domain_concepts=domain_concepts))
        for term in terms:
            df[term] = df.get(term, 0) + 1
    return {term: math.log((n_docs + 1.0) / (cnt + 1.0)) + 1.0 for term, cnt in df.items()}


def extract_main_keywords(
    text: str,
    idf_map: Optional[Dict[str, float]] = None,
    limit: int = 5,
    domain_concepts: Optional[Set[str]] = None,
) -> List[str]:
    """
    Extract topic-accurate keywords & keyphrases:
    - Eliminates Whisper sentence-start capitalization noise
    - Strongly boosts verified domain concepts & teaching/procedural cue objects
    - Ranks multi-word concepts & clean unigrams via TF-IDF
    """
    if not text or not text.strip():
        return []
    dom_set = {c.lower() for c in (domain_concepts or set())}
    candidates = _extract_candidate_phrases(text, domain_concepts=dom_set)
    if not candidates:
        return []

    tf: Dict[str, int] = {}
    for c in candidates:
        tf[c] = tf.get(c, 0) + 1

    proper_terms = _extract_mid_sentence_proper_terms(text)
    cue_concepts = _extract_cue_concepts(text)
    total = max(1, len(candidates))

    scored: Dict[str, float] = {}
    for term, count in tf.items():
        idf = idf_map.get(term, 1.4) if idf_map else 1.4
        score = (count / total) * idf
        words = term.split()
        if term in dom_set:
            score *= 3.8  # Priority for exact domain/curriculum concepts ("data types", "foundation", "variables")
        elif term in cue_concepts:
            score *= 1.8
        elif len(words) == 2 and all(w in dom_set for w in words):
            score *= 2.0
        if len(words) == 2 and (term in dom_set or count >= 2):
            score *= 1.35
        if any(w in proper_terms for w in words):
            score *= 1.25
        scored[term] = score

    ranked = sorted(scored.items(), key=lambda kv: (-kv[1], -len(kv[0]), kv[0]))
    chosen: List[str] = []
    covered_words: Set[str] = set()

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

    if len(chosen) < limit:
        for term, _ in ranked:
            if term not in chosen:
                chosen.append(term)
            if len(chosen) >= limit:
                break

    return [_format_kw_label(t) for t in chosen[:limit]]


def _jaccard(a: List[str], b: List[str]) -> float:
    sa, sb = {x.lower() for x in a}, {x.lower() for x in b}
    return len(sa & sb) / len(sa | sb) if sa and sb else 0.0


def _format_kw_label(kw: str) -> str:
    acronyms = {"api", "sql", "html", "css", "json", "http", "spf", "oop", "dna", "rna", "roi", "etf", "seo"}
    parts = []
    for w in kw.strip().split():
        parts.append(w.upper() if w.lower() in acronyms else w.capitalize())
    return " ".join(parts)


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
    domain_concepts: Optional[Set[str]] = None,
    step_index: Optional[int] = None,
) -> Dict[str, Any]:
    sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", block_text) if len(s.strip()) > 10] or [block_text.strip()]
    main_kws = extract_main_keywords(block_text, idf_map=idf_map, limit=5, domain_concepts=domain_concepts)

    p_kw = _format_kw_label(main_kws[0]) if main_kws else "Core Concept"
    s_kw = _format_kw_label(main_kws[1]) if len(main_kws) > 1 else ""
    base_topic = f"{p_kw} & {s_kw}" if (s_kw and len(f"{p_kw} & {s_kw}") <= 40) else p_kw

    if step_index is not None:
        topic_name = f"Step {step_index}: {base_topic}"
        title = f"Step {step_index}: {base_topic}"[:62]
    else:
        topic_name = base_topic
        kw_set = {w for k in main_kws[:3] for w in k.lower().split()}
        best_sent = max(
            sents,
            key=lambda s: sum(2 if w in (domain_concepts or set()) else 1 for w in _tokenize(s) if w in kw_set),
        )
        clean_best = best_sent.rstrip(".!?")
        title = f"{p_kw}: {clean_best[:42]}"[:62] if p_kw.lower() not in clean_best.lower() else clean_best[:62]

    hook = (
        f"Samjho {topic_name}: {sents[0][:85]}" if language == "hinglish"
        else f"{topic_name} — watch how cleanly this works:" if step_index is not None
        else f"Key takeaway on {p_kw}: {sents[0][:95]}" if tone == "professional"
        else f"Mastering {p_kw}: {sents[0][:95]}"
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
    source_filename: str = "",
) -> Dict[str, Any]:
    """
    Domain-aware & Procedural-Step keyword-guided segmentation:
    1. Detect subject domain + procedural workflow from source filename & transcript.
    2. Build IDF + boost verified domain concepts / procedural targets.
    3. Segment strictly at sentence boundaries when topic/step keywords shift.
    """
    units = build_sentence_units(segments)
    if not units:
        return {"summary": "No complete sentences detected in transcript.", "keywords": [], "topics": []}

    full_text = " ".join(u["text"] for u in units)
    domain, is_procedural, dom_concepts = detect_content_profile(full_text, source_filename=source_filename)
    idf_map = build_idf_map(units, domain_concepts=dom_concepts)
    global_kws = extract_main_keywords(full_text, idf_map=idf_map, limit=8, domain_concepts=dom_concepts)

    unit_kws: List[List[str]] = [extract_main_keywords(u["text"], idf_map=idf_map, limit=4, domain_concepts=dom_concepts) for u in units]

    blocks: List[List[Dict[str, Any]]] = [[units[0]]]
    for idx in range(1, len(units)):
        prev, curr = units[idx - 1], units[idx]
        cur_blk = blocks[-1]
        cur_dur = prev["end"] - cur_blk[0]["start"]
        next_dur = curr["end"] - cur_blk[0]["start"]

        block_text_so_far = " ".join(u["text"] for u in cur_blk)
        cur_block_kws = extract_main_keywords(block_text_so_far, idf_map=idf_map, limit=5, domain_concepts=dom_concepts)
        next_kws = unit_kws[idx]

        # Detect shift in primary topic concept or explicit procedural transition
        primary_changed = bool(cur_block_kws and next_kws and cur_block_kws[0].lower() != next_kws[0].lower() and next_kws[0].lower() in dom_concepts)
        kw_overlap = _jaccard(cur_block_kws, next_kws)
        explicit_shift = any(curr["text"].lower().startswith(p) for p in TRANSITION_PHRASES) or bool(re.match(r"^(?:step\s+\d+|next\s+(?:we|apply|blend|use|let))", curr["text"].strip(), re.I))
        silence_gap = (curr["start"] - prev["end"]) >= 1.5

        if next_dur > max_clip_seconds:
            blocks.append([curr])
        elif cur_dur >= min_clip_seconds and (primary_changed or kw_overlap < 0.16 or explicit_shift or silence_gap):
            blocks.append([curr])
        else:
            cur_blk.append(curr)

    topics: List[Dict[str, Any]] = []
    for step_idx, blk in enumerate(blocks, 1):
        bs, be = blk[0]["start"], blk[-1]["end"]
        if (be - bs) < min(5.0, float(min_clip_seconds)) and len(blocks) > 1:
            continue
        blk_text = " ".join(u["text"] for u in blk)
        meta = _derive_labels(
            blk_text, tone, language, idf_map=idf_map,
            domain_concepts=dom_concepts, step_index=(step_idx if is_procedural else None),
        )
        dom_hits = sum(1 for k in meta["keywords"] if k.lower() in dom_concepts)
        richness = min(0.96, 0.55 + dom_hits * 0.10 + len(meta["keywords"]) * 0.04)
        topics.append({
            **meta,
            "start": round(bs, 2),
            "end": round(be, 2),
            "importance": round(richness, 2),
            "confidence": 0.78 if dom_hits > 0 else 0.68,
            "reason": f"{'Procedural step' if is_procedural else f'{domain} topic'} segmentation ({', '.join(meta['keywords'][:3])}).",
        })

    if len(topics) > max_clips:
        selected = sorted(sorted(topics, key=lambda t: t["importance"], reverse=True)[:max_clips], key=lambda t: t["start"])
        if is_procedural:
            for new_i, t in enumerate(selected, 1):
                core_label = re.sub(r"^Step\s+\d+:\s*", "", t["topic"])
                t["topic"] = f"Step {new_i}: {core_label}"
                t["title"] = f"Step {new_i}: {core_label}"[:62]
        topics = selected

    summary_terms = ", ".join(global_kws[:5]) if global_kws else "spoken content"
    mode_tag = "Step-by-step procedural" if is_procedural else "Topic & keyword"
    return {
        "summary": f"{mode_tag} breakdown covering {summary_terms} across {len(topics)} focused clips.",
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
    source_filename: str = "",
) -> Tuple[Dict[str, Any], Optional[str]]:
    if not segments:
        return {"summary": "No speech transcript found.", "keywords": [], "topics": []}, "No speech segments available."
    provider = get_ai_provider()
    if provider is None:
        return (
            analyze_transcript_heuristic(
                segments, tone, language, min_clip_seconds, max_clip_seconds, max_clips, source_filename=source_filename
            ),
            "AI API key not configured. Running domain-aware TF-IDF keyword segmentation.",
        )

    units = build_sentence_units(segments)
    full_text = " ".join(u["text"] for u in units)
    domain, is_procedural, dom_concepts = detect_content_profile(full_text, source_filename=source_filename)
    idf_map = build_idf_map(units, domain_concepts=dom_concepts)
    chunks = chunk_transcript(units, max_chars=8500, overlap_units=3)

    step_instruction = (
        "THIS IS A PROCEDURAL / STEP-BY-STEP VIDEO (e.g., makeup, cooking, how-to): Extract clips sequentially as clear numbered Steps ('Step 1: ...', 'Step 2: ...') matching each action/product stage done in the video."
        if is_procedural
        else (
            "Focus on EDUCATIONAL CONCEPTS: extract the exact subject topics taught (definitions, syntax, formulas, techniques) and cut complete explanations per topic."
            if purpose == "educational"
            else "Focus on MAIN TOPIC CONCEPTS & HIGH-SIGNAL INSIGHTS: extract core subject keywords per topic cleanly without conversational fillers."
        )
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
        hint_kws = extract_main_keywords(chunk_text, idf_map=idf_map, limit=8, domain_concepts=dom_concepts)
        prev_ctx = f"Previous context:\n{ch['previous_context']}\n\n" if ch["previous_context"] else ""
        prompt = f"""Source Video/Document: {source_filename or 'Uploaded Media'} | Detected Domain: {domain}
Analyze chunk {ch['chunk_index'] + 1}/{len(chunks)} and extract up to {per_chunk} clips.
Detected Domain Concepts: {', '.join(hint_kws)}.
Instruction: {step_instruction}
Tone: {tone} | Language: {language} | Duration: {min_clip_seconds}s-{max_clip_seconds}s.
{prev_ctx}Lines:
{chr(10).join(lines)}
Return ONLY JSON matching:
{{"summary": "...", "keywords": ["..."], "confidence_warning": null, "topics": [{{"topic": "...", "subtopic": "...", "start": 0.0, "end": 15.0, "title": "...", "hook": "...", "caption": "...", "hashtags": ["#Tag"], "keywords": ["main keyword 1", "main keyword 2"], "key_points": ["pt"], "importance": 0.9, "confidence": 0.92, "reason": "..."}}]}}"""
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
            analyze_transcript_heuristic(
                segments, tone, language, min_clip_seconds, max_clip_seconds, max_clips, source_filename=source_filename
            ),
            f"AI analysis ({provider.name}) failed ({last_err}). Showing domain-aware fallback results.",
        )
    merged = merge_chunk_topics(all_topics, max_clip_seconds=max_clip_seconds)
    warn = f"{failed}/{len(chunks)} chunks fell back ({last_err})." if failed else None
    comb_sum = " ".join(summaries[:3]).strip()
    verified_global = [k for k in dict.fromkeys(k.strip() for k in all_kws if k and k.strip()) if k.lower() not in STOPWORDS][:10]
    if not verified_global:
        verified_global = extract_main_keywords(full_text, idf_map=idf_map, limit=8, domain_concepts=dom_concepts)
    return {
        "summary": (comb_sum[:447] + "...") if len(comb_sum) > 450 else (comb_sum or "Context-aware topic breakdown completed."),
        "keywords": verified_global,
        "topics": merged,
    }, warn
