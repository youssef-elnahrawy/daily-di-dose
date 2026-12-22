"""Answer comparison: keyword-based scoring + highlighting for the self-test."""
from __future__ import annotations

import html
import re
from collections import Counter

STOPWORDS = set("""
a an the and or but if then than so such as of to in on at for with without by from into onto
is are was were be been being am do does did done have has had having will would shall should can
could may might must this that these those there here it its it's they them their theirs he she his
her hers we our ours you your yours i me my mine who whom whose which what when where why how
not no nor yes also very more most much many some any each every both either neither other others
about above after again against all because before below between during few further how however
just once only own same too under until up while out off over own s t don
fairly well quite noted likely possible probably usually typically common commonly relatively
appears appear seen present presenting noted says said also however therefore thus hence
""".split())

# common spelling variants (kept tiny and conservative)
_SPELLING = {
    "tumour": "tumor", "tumours": "tumor", "tumoural": "tumor", "centre": "center",
    "centres": "center", "fibre": "fiber", "oedema": "edema", "haem": "hem",
    "paediatric": "pediatric", "paediatrics": "pediatric", "anaemia": "anemia",
    "leukaemia": "leukemia", "osteomyelitis": "osteomyelitis", "aetiology": "etiology",
}

# structural words that appear in slide titles / question prompts, never real answers
BOILERPLATE = set("""
answer answers question questions case slide image images picture finding findings diagnosis diagnoses
diagnose diagnosi management manage discuss describe identify name state explain justify view views
study studies patient radiograph radiographic xray film films example examples note notes
""".split())

_TOKEN_RE = re.compile(r"[a-z0-9]+")
_HYPHEN_RE = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)+")


def _norm_tok(tok: str) -> str:
    tok = _SPELLING.get(tok, tok)
    if len(tok) > 4 and tok.endswith("ies"):
        tok = tok[:-3] + "y"
    elif len(tok) > 3 and tok.endswith("s") and not tok.endswith(("ss", "us", "is")):
        tok = tok[:-1]
    return tok


def tokens(text: str) -> list[str]:
    """Normalised word tokens (with hyphenated compounds added in joined form)."""
    text = (text or "").lower()
    out = [_norm_tok(t) for t in _TOKEN_RE.findall(text)]
    for m in _HYPHEN_RE.findall(text):
        out.append(_norm_tok(m.replace("-", "")))
    return out


def keywords(text: str, drop_boilerplate: bool = True) -> set[str]:
    """Content words worth testing: length >= 3 (or 2 chars with a digit, e.g. L5)."""
    out = set()
    for t in tokens(text):
        if not t or t in STOPWORDS:
            continue
        if drop_boilerplate and t in BOILERPLATE:
            continue
        if len(t) >= 3 or (len(t) == 2 and any(c.isdigit() for c in t)):
            out.add(t)
    return out


def answer_keywords(case: dict) -> set[str]:
    """Keywords that belong to the answer itself (question stem excluded)."""
    stem = " ".join(s.get("text", "") for s in case.get("steps", []))
    ans = keywords(case.get("answer_text", ""))
    core = ans - keywords(stem)
    return core or ans


def compare(predictions: list[str], case: dict) -> dict:
    """Score the learner's predictions against the model answer."""
    ans_kw = answer_keywords(case)
    pred_text = " ".join(p for p in predictions if p)
    pred_kw = keywords(pred_text)
    matched = ans_kw & pred_kw
    missed = ans_kw - pred_kw

    n = max(1, len(ans_kw))
    coverage = len(matched) / n

    per_step = []
    for p in predictions:
        pk = keywords(p)
        step_matched = ans_kw & pk
        per_step.append({
            "text": p,
            "matched": len(step_matched),
            "terms": sorted(step_matched),
        })

    if coverage >= 0.40:
        band = "Excellent"
    elif coverage >= 0.20:
        band = "Good"
    elif coverage >= 0.08:
        band = "Partial"
    else:
        band = "Needs review"

    return {
        "score": coverage,
        "band": band,
        "matched": sorted(matched),
        "missed": sorted(missed),
        "n_answer_terms": len(ans_kw),
        "n_matched": len(matched),
        "per_step": per_step,
    }


_NUM_Q = re.compile(r"\s+(?=\d{1,2}\.\s+[A-Z])")
_LABEL_Q = re.compile(
    r"\s+(?=(?:Findings|Diagnosis|Diagnoses|DDX|Differential diagnosis|Management|"
    r"Impression|Conclusion|Plan|Answer|Comments?|Discussion)\s*:)", re.I)


def pretty_text(text: str) -> str:
    """Add paragraph breaks before numbered questions and section labels."""
    t = (text or "").replace("\r", "")
    t = _NUM_Q.sub("\n\n", t)
    t = _LABEL_Q.sub("\n\n", t)
    return t


def highlight_html(text: str, matched: set[str]) -> str:
    """Escape text and wrap answer keywords that the learner hit in <mark>."""
    text = pretty_text(text)
    out = []
    pos = 0
    for m in _TOKEN_RE.finditer(text or ""):
        raw = m.group(0)
        out.append(html.escape(text[pos:m.start()]))
        norm = _norm_tok(raw.lower())
        if norm in matched:
            out.append(f'<mark class="hit">{html.escape(raw)}</mark>')
        else:
            out.append(html.escape(raw))
        pos = m.end()
    out.append(html.escape((text or "")[pos:]))
    return "".join(out).replace("\n", "<br>")


def top_missed(res: dict, case: dict, k: int = 10) -> list[str]:
    """Most repeated missed terms first — a short 'review these' list."""
    text = (case.get("answer_text") or "").lower()
    counts = Counter(t for t in tokens(text) if t in set(res["missed"]))
    return [t for t, _ in counts.most_common(k)]
