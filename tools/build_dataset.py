#!/usr/bin/env python3
"""Build V1/data/cases.json from extracted decks.

Two deck styles:
  A) self-assessment decks: slides labelled "Case N" (questions) ... "Case N Answers"
  B) CMCC teaching-file decks: a question slide immediately repeated as the answer slide
     (same stem + findings appended)
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXTRACTED = ROOT / "extracted"
ASSETS = ROOT / "assets" / "images"
DATA = ROOT / "data"

CASE_RE = re.compile(r"^\s*(?:case|cas)\s*#?\s*(\d+)\b", re.I)
def is_answer_title(title: str) -> bool:
    """True when the slide title is an answer label (not a question that says 'justify your answer')."""
    t = title.lower()
    if len(t) > 80 or "your answer" in t:
        return False
    m = re.search(r"\banswer(s)?\b", t)
    return bool(m) and m.start() <= 45
GOOD_EXT = {"jpg", "jpeg", "png", "gif", "webp"}


def norm(t: str) -> str:
    return re.sub(r"\s+", " ", t or "").strip()


def lower(t: str) -> str:
    return norm(t).lower()


def deck_title(slides: list[dict], fallback: str) -> str:
    for s in slides[:2]:
        if s["texts"]:
            t = norm(s["texts"][0])
            if len(t) > 3 and not CASE_RE.match(t):
                # multi-line title slides: keep the first line only
                return t.split("\n")[0][:120]
    return fallback.replace("_", " ").title()


def usable_images(slide: dict) -> list[str]:
    out = []
    for im in slide.get("images", []):
        f = im.get("file")
        if f and Path(f).suffix.lower().lstrip(".") in GOOD_EXT:
            out.append(f)
    return out


def slide_text(slide: dict) -> str:
    parts = [norm(t) for t in slide.get("texts", []) if norm(t)]
    # join separate text frames with a blank line for readability
    return "\n\n".join(parts)


# ---------------------------------------------------------------- style A
def parse_style_a(slides: list[dict]) -> list[dict]:
    cases: list[dict] = []
    cur = None
    for s in slides:
        texts = [norm(t) for t in s.get("texts", []) if norm(t)]
        title = texts[0] if texts else ""
        m = CASE_RE.match(title)
        if m:
            num = int(m.group(1))
            if cur is None or num != cur["num"]:
                cur = {"num": num, "slides": []}
                cases.append(cur)
        elif cur is None:
            continue  # intro / title slides before the first case
        cur["slides"].append(s)

    out = []
    for c in cases:
        blk = c["slides"]
        # split question slides / answer slides at the first slide whose title says "answer"
        ans_idx = None
        for i, s in enumerate(blk):
            title = norm(s["texts"][0]) if s.get("texts") else ""
            if is_answer_title(title):
                ans_idx = i
                break
        if ans_idx is None:
            continue  # no answer slide → cannot be used as a quiz case
        steps = blk[:ans_idx]
        answers = blk[ans_idx:]
        if not steps:
            continue
        out.append({"num": c["num"], "steps": steps, "answers": answers})
    return out


# ---------------------------------------------------------------- style B
def parse_style_b(slides: list[dict]) -> list[dict]:
    out = []
    i = 1  # skip title slide
    while i < len(slides) - 1:
        a, b = slides[i], slides[i + 1]
        ta = lower(" ".join(a.get("texts", [])))
        tb = lower(" ".join(b.get("texts", [])))
        # question slide's stem is repeated at the start of the answer slide
        stem = ta[:110]
        if len(stem) >= 35 and tb.startswith(stem) and len(tb) > len(ta) + 40:
            out.append({"num": len(out) + 1, "steps": [a], "answers": [b]})
            i += 2
        else:
            i += 1
    return out


def clean_text(text: str, deck: str) -> str:
    return text.strip()


def main() -> None:
    decks = []
    total_cases = 0
    skipped = []
    seen_sigs: set[str] = set()
    dropped_report: list[tuple[str, int]] = []
    for d in sorted(EXTRACTED.iterdir()):
        sj = d / "slides.json"
        if not sj.exists():
            continue
        raw = json.loads(sj.read_text())
        slides = raw["slides"]
        sig = hashlib.md5("|".join(" ".join(x["texts"]) for x in slides).encode()).hexdigest()
        if sig in seen_sigs:
            skipped.append(d.name + " (duplicate)")
            continue
        seen_sigs.add(sig)
        title = deck_title(slides, d.name)

        cases = parse_style_a(slides)
        style = "A"
        if not cases:
            cases = parse_style_b(slides)
            style = "B"
        if not cases:
            skipped.append(d.name)
            continue

        kept = []
        dropped = 0
        for c in cases:
            steps = []
            for s in c["steps"]:
                txt = slide_text(s)
                imgs = usable_images(s)
                if not txt and not imgs:
                    continue
                steps.append({"text": txt, "images": imgs})
            ans_text = "\n\n".join(slide_text(s) for s in c["answers"] if slide_text(s)).strip()
            ans_imgs = []
            for s in c["answers"]:
                ans_imgs += usable_images(s)
            if not ans_text or len(ans_text) < 40 or not steps:
                dropped += 1
                continue
            if not any(st["images"] for st in steps) and not ans_imgs:
                dropped += 1
                continue
            kept.append({
                "num": c["num"],
                "steps": steps,
                "answer_text": ans_text,
                "answer_images": ans_imgs,
            })
        if not kept:
            skipped.append(d.name)
            continue

        deck_id = d.name
        # copy used images into assets
        used = set()
        for c in kept:
            for st in c["steps"]:
                used.update(st["images"])
            used.update(c["answer_images"])
        dest = ASSETS / deck_id
        dest.mkdir(parents=True, exist_ok=True)
        for f in used:
            src = d / "images" / f
            if src.exists() and not (dest / f).exists():
                shutil.copy2(src, dest / f)

        dropped_report.append((d.name, dropped))
        decks.append({
            "id": deck_id,
            "title": title,
            "style": style,
            "cases": [
                {
                    "id": f"{deck_id}::{c['num']}",
                    "deck": deck_id,
                    "num": c["num"],
                    "steps": [
                        {"text": st["text"],
                         "images": [f"{deck_id}/{f}" for f in st["images"]]}
                        for st in c["steps"]
                    ],
                    "answer_text": c["answer_text"],
                    "answer_images": [f"{deck_id}/{f}" for f in c["answer_images"]],
                }
                for c in kept
            ],
        })
        total_cases += len(kept)

    DATA.mkdir(exist_ok=True)
    (DATA / "cases.json").write_text(json.dumps({"decks": decks}, ensure_ascii=False, indent=1))
    print(f"decks used: {len(decks)}  cases: {total_cases}")
    for d in decks:
        print(f"  {d['style']} {d['id']:45s} cases={len(d['cases']):3d}  | {d['title'][:60]}")
    print("dropped-incomplete:", dropped_report)
    print(f"skipped decks ({len(skipped)}): {', '.join(skipped)}")


if __name__ == "__main__":
    main()
