"""DI Daily Dose v1.1 — dark-mode self-testing quiz for diagnostic imaging cases.

Changes vs v1.0 (app.py):
  * whole UI forced to dark mode (easier to inspect radiographs)
  * Back / Next navigation between a case's slides before the answer is revealed
  * "Reset today's 5 cases" on the completion screen to replay the same five

Run with:  streamlit run app_v1.1.py
"""
from __future__ import annotations

import html
import random

import streamlit as st

from core import quiz, store
from core.zoom import zoom_image

st.set_page_config(
    page_title="DI Daily Dose v1.1",
    page_icon="🩻",
    layout="wide",
    initial_sidebar_state="collapsed",
)

CSS = """
<style>
  .block-container { padding-top: 4.2rem; padding-bottom: 3rem; max-width: 1180px; }
  .topbar { margin-bottom: 1.1rem; }
  .tb-row { display: flex; align-items: center; gap: 14px; }
  .tb-title { font-weight: 700; font-size: 1.05rem; letter-spacing: .01em; white-space: nowrap; }
  .tb-progress { flex: 1 1 auto; height: 12px; border-radius: 999px;
                 background: rgba(255,255,255,.12); overflow: hidden; }
  .tb-fill { height: 100%; border-radius: 999px;
             background: linear-gradient(90deg, #14b8a6, #6366f1);
             transition: width .5s ease; }
  .tb-count { font-variant-numeric: tabular-nums; font-size: .85rem; opacity: .8;
              white-space: nowrap; }
  .tb-sub { font-size: .78rem; opacity: .6; margin-top: 5px; }
  .tb-sub .dots { letter-spacing: 2px; opacity: .9; }
  .eyebrow { font-size: .74rem; text-transform: uppercase; letter-spacing: .12em;
             opacity: .55; font-weight: 600; }
  .deckline { font-size: 1.05rem; font-weight: 650; margin: .15rem 0 .9rem 0; }
  .slide-card { border: 1px solid rgba(255,255,255,.13); border-radius: 14px;
                padding: 1.05rem 1.2rem; background: rgba(255,255,255,.035);
                margin-bottom: .9rem; }
  .slide-label { font-size: .7rem; text-transform: uppercase; letter-spacing: .12em;
                 opacity: .5; margin-bottom: .45rem; }
  .slide-text { white-space: pre-wrap; line-height: 1.55; font-size: 1.02rem; }
  .answer-card { border-left: 4px solid #14b8a6; }
  .cmp-panel { border: 1px solid rgba(255,255,255,.13); border-radius: 14px;
               padding: 1rem 1.15rem; background: rgba(255,255,255,.035); }
  .score-row { display: flex; align-items: baseline; gap: 12px; }
  .score-big { font-size: 2.1rem; font-weight: 750; font-variant-numeric: tabular-nums; }
  .band { font-weight: 650; font-size: .95rem; }
  .score-sub { font-size: .82rem; opacity: .65; }
  .pred-block { border-top: 1px solid rgba(255,255,255,.10); margin-top: .8rem;
                padding-top: .7rem; }
  .pred-label { font-size: .72rem; text-transform: uppercase; letter-spacing: .1em;
                opacity: .55; font-weight: 600; }
  .pred-text { white-space: pre-wrap; margin-top: .25rem; }
  .pred-meta { font-size: .78rem; opacity: .6; margin-top: .2rem; }
  mark.hit { background: rgba(20,184,166,.32); color: inherit; padding: 0 2px;
             border-radius: 3px; }
  .chips { display: flex; flex-wrap: wrap; gap: 6px; margin-top: .5rem; }
  .chip { font-size: .78rem; padding: 2px 9px; border-radius: 999px;
          background: rgba(255,255,255,.08); border: 1px solid rgba(255,255,255,.15); }
  .chip.miss { background: rgba(239,68,68,.16); border-color: rgba(239,68,68,.38); }
  .big-hero { text-align: center; padding: 1.2rem 0 .4rem 0; }
  .big-hero h1 { font-size: 2.1rem; margin: 0 0 .3rem 0; }
  .big-hero p { opacity: .7; margin: 0 auto; max-width: 62ch; }
  .stat-row { display: flex; gap: 12px; margin: 1rem 0; }
  .stat { flex: 1; border: 1px solid rgba(255,255,255,.13); border-radius: 12px;
          padding: .7rem .9rem; background: rgba(255,255,255,.035); }
  .stat .n { font-size: 1.4rem; font-weight: 700; font-variant-numeric: tabular-nums; }
  .stat .l { font-size: .74rem; opacity: .6; text-transform: uppercase;
             letter-spacing: .08em; }
  .warn-box { border: 1px solid rgba(245,158,11,.45); background: rgba(245,158,11,.10);
              border-radius: 12px; padding: .8rem 1rem; margin: .6rem 0 .2rem 0; }
  .warn-box b { color: #fbbf24; }
  div.stButton > button { border-radius: 10px; }
</style>
"""

# Forced dark mode: Streamlit's own colours come from emotion classes, so the
# stable hooks are data-testid attributes and the button `kind` attribute.
DARK_CSS = """
<style>
  :root { color-scheme: dark; }
  html, body { background: #0b0f14; }
  .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] {
      background-color: #0b0f14 !important; color: #e6edf3 !important; }
  [data-testid="stHeader"] { background: transparent !important; }
  [data-testid="stMarkdownContainer"],
  [data-testid="stMarkdownContainer"] p,
  [data-testid="stMarkdownContainer"] h1,
  [data-testid="stMarkdownContainer"] h2,
  [data-testid="stMarkdownContainer"] h3,
  [data-testid="stMarkdownContainer"] li { color: #e6edf3 !important; }
  [data-testid="stCaptionContainer"],
  [data-testid="stCaptionContainer"] p { color: #93a4b5 !important; opacity: 1 !important; }
  [data-testid="stWidgetLabel"] label, [data-testid="stWidgetLabel"] p {
      color: #cfd8e3 !important; }
  textarea {
      background-color: #111821 !important; color: #e6edf3 !important;
      border-color: #263241 !important; caret-color: #e6edf3; }
  textarea::placeholder { color: #6c7d90 !important; }
  button[kind^="secondary"] { background-color: #16202b !important; color: #e6edf3 !important;
      border-color: #2a3a4a !important; }
  button[kind^="secondary"]:hover { border-color: #14b8a6 !important; color: #ffffff !important; }
  button[kind^="primary"] { background-color: #0d9488 !important; color: #ffffff !important;
      border-color: #0d9488 !important; }
  button[kind^="primary"]:hover { background-color: #0f766e !important; }
  [data-testid="stForm"] { border-color: #223041 !important; background: transparent !important; }
  [data-testid="stAlert"] { background-color: #16202b !important; color: #e6edf3 !important;
      border-color: #2a3a4a !important; }
  [data-testid="stAlert"] p { color: #e6edf3 !important; }
  ::-webkit-scrollbar { width: 10px; height: 10px; }
  ::-webkit-scrollbar-thumb { background: #223041; border-radius: 8px; }
  ::-webkit-scrollbar-track { background: #0b0f14; }
</style>
"""
st.markdown(CSS + DARK_CSS, unsafe_allow_html=True)

ds = store.dataset()
ss = st.session_state

for k, v in {"view": "home", "mode": "daily", "case_id": None, "step": 0,
             "predictions": [], "result": None, "unlimited_seen": [],
             "confirm_reset": False}.items():
    ss.setdefault(k, v)

p = store.load_progress()
batch = store.ensure_batch(p)


# ----------------------------------------------------------------- UI helpers
def top_bar() -> None:
    total = ds.total()
    done = len(p["completed"])
    pct = 100.0 * done / max(1, total)
    if batch:
        today_done = len(batch["done"])
        today_total = len(batch["case_ids"])
        dots = "".join("●" if i < today_done else "○" for i in range(today_total))
        sub = (f"Today's batch <span class=\"dots\">{dots}</span> · {today_done} of "
               f"{today_total} cases done"
               + (" · progress updated ✓" if batch.get("finished") else
                  " · progress advances when all five are finished"))
    else:
        sub = ""
    if store.storage_mode() == "gist" and store.storage_error():
        sub += (f' · <span style="color:#f59e0b">⚠ gist sync failed: '
                f'{html.escape(str(store.storage_error())[:70])}</span>')
    st.markdown(
        f'<div class="topbar"><div class="tb-row">'
        f'<div class="tb-title">🩻 DI Daily Dose <span style="opacity:.45;font-weight:500">v1.1</span></div>'
        f'<div class="tb-progress"><div class="tb-fill" style="width:{pct:.2f}%"></div></div>'
        f'<div class="tb-count">{done} / {total} cases</div>'
        f'</div><div class="tb-sub">{sub}</div></div>',
        unsafe_allow_html=True,
    )


def goto(view: str) -> None:
    ss.view = view
    st.rerun()


def start_case(case_id: str) -> None:
    ss.case_id = case_id
    ss.step = 0
    ss.predictions = [""] * len(ds.cases[case_id]["steps"])
    ss.result = None
    goto("case")


def next_daily_case() -> str | None:
    for cid in batch["case_ids"]:
        if cid not in batch["done"]:
            return cid
    return None


def pick_unlimited_case() -> str:
    pool = [i for i in ds.ids if i != ss.case_id and i not in ss.unlimited_seen[-40:]]
    if not pool:
        ss.unlimited_seen = []
        pool = [i for i in ds.ids if i != ss.case_id] or list(ds.ids)
    cid = random.choice(pool)
    ss.unlimited_seen.append(cid)
    return cid


# -------------------------------------------------------------------- screens
def screen_home() -> None:
    if store.batch_finished(p):
        screen_done()
        return

    done_today = len(batch["done"])
    total_today = len(batch["case_ids"])

    st.markdown(
        '<div class="big-hero"><h1>Today\'s five cases</h1>'
        '<p>Five random diagnostic imaging cases. Read each slide, type what you think the '
        'answer is, then reveal the model answer and see how you did.</p></div>',
        unsafe_allow_html=True,
    )

    hist = [h for h in p["history"] if h.get("mode") == "daily"]
    avg = sum(h["score"] for h in hist) / len(hist) * 100 if hist else 0
    st.markdown(
        f'<div class="stat-row">'
        f'<div class="stat"><div class="n">{len(p["completed"])}</div><div class="l">cases completed</div></div>'
        f'<div class="stat"><div class="n">{p.get("batches_done", 0)}</div><div class="l">daily batches</div></div>'
        f'<div class="stat"><div class="n">{avg:.0f}%</div><div class="l">avg keyword match</div></div>'
        f'<div class="stat"><div class="n">{ds.total() - len(p["completed"])}</div><div class="l">left to complete</div></div>'
        f'</div>',
        unsafe_allow_html=True,
    )

    if len(p["completed"]) >= ds.total():
        st.success("You've completed every case in the deck. Unlimited practice is always open below.")
        if st.button("♾️ Keep practising — unlimited cases →", type="primary", use_container_width=True):
            ss.mode = "unlimited"
            start_case(pick_unlimited_case())
        return

    left = total_today - done_today
    label = ("▶ Continue today's batch — case %d of %d" % (done_today + 1, total_today)
             if done_today else f"▶ Start today's {total_today} cases")
    if st.button(label, type="primary", use_container_width=True):
        nxt = next_daily_case()
        if nxt:
            start_case(nxt)
        else:
            goto("done")
    st.caption(f"{left} case{'s' if left != 1 else ''} left in today's batch. Progress only "
               f"advances once all {total_today} are finished.")


def screen_case() -> None:
    case = ds.cases[ss.case_id]
    steps = case["steps"]
    step = ss.step
    n = len(steps)
    s = steps[step]

    head_l, head_r = st.columns([5, 1])
    with head_l:
        if ss.mode == "daily" and ss.case_id in batch["case_ids"]:
            idx = batch["case_ids"].index(ss.case_id) + 1
            eyebrow = f"Case {idx} of {len(batch['case_ids'])}"
        elif ss.mode == "daily":
            eyebrow = "Practice case · not counted"
        else:
            eyebrow = "Unlimited practice · not counted"
        st.markdown(f'<div class="eyebrow">{eyebrow}</div>', unsafe_allow_html=True)
        st.markdown(f'<div class="deckline">{html.escape(case["deck_title"])} · '
                    f'Case {case["num"]}</div>', unsafe_allow_html=True)
    with head_r:
        if ss.mode == "unlimited":
            if st.button("Exit unlimited", use_container_width=True):
                ss.mode = "daily"
                goto("home")

    st.markdown(
        f'<div class="slide-card"><div class="slide-label">Slide {step + 1} of {n}</div>'
        f'<div class="slide-text">{html.escape(s.get("text") or "")}</div></div>',
        unsafe_allow_html=True,
    )

    imgs = s.get("images") or []
    if len(imgs) == 1:
        zoom_image(ds.image_path(imgs[0]), max_height=560, width_hint=1020, dark=True)
    elif len(imgs) > 1:
        cols = st.columns(2)
        for i, rel in enumerate(imgs):
            with cols[i % 2]:
                zoom_image(ds.image_path(rel), height=380, dark=True)

    if ss.mode == "unlimited":
        if st.button("↻ Different case", use_container_width=False):
            start_case(pick_unlimited_case())

    last = step == n - 1
    with st.form(key=f"form_{ss.case_id}_{step}", clear_on_submit=False):
        pred = st.text_area(
            "Your prediction",
            value=ss.predictions[step] if step < len(ss.predictions) else "",
            height=110,
            placeholder="What do you see? What is the diagnosis / answer?",
            label_visibility="collapsed",
        )
        st.caption("Write what you think the answer is before moving on — it will be compared "
                   "with the model answer. Use Back to revisit a slide first.")
        if step > 0:
            col_back, col_next = st.columns([1, 3])
            with col_back:
                back = st.form_submit_button("← Back", use_container_width=True)
            with col_next:
                nxt = st.form_submit_button(
                    "Reveal answer →" if last else "Next slide →",
                    type="primary", use_container_width=True,
                )
        else:
            back = False
            nxt = st.form_submit_button(
                "Reveal answer →" if last else "Next slide →",
                type="primary", use_container_width=True,
            )

    if back:
        preds = list(ss.predictions) + [""] * (n - len(ss.predictions))
        preds[step] = pred or ""
        ss.predictions = preds[:n]
        ss.step = step - 1
        st.rerun()

    if nxt:
        preds = list(ss.predictions) + [""] * (n - len(ss.predictions))
        preds[step] = pred or ""
        ss.predictions = preds[:n]
        if last:
            res = quiz.compare(ss.predictions, case)
            ss.result = res
            if ss.mode == "daily":
                store.complete_case_in_batch(p, ss.case_id, res["score"])
            else:
                store.record_extra(p, ss.case_id, res["score"])
            goto("answer")
        else:
            ss.step = step + 1
            st.rerun()


def screen_answer() -> None:
    case = ds.cases[ss.case_id]
    res = ss.result or quiz.compare(ss.predictions, case)

    st.markdown('<div class="eyebrow">Model answer</div>', unsafe_allow_html=True)
    st.markdown(f'<div class="deckline">{html.escape(case["deck_title"])} · Case {case["num"]}</div>',
                unsafe_allow_html=True)

    matched_set = set(res["matched"])
    st.markdown(
        f'<div class="slide-card answer-card"><div class="slide-label">Answer</div>'
        f'<div class="slide-text">{quiz.highlight_html(case["answer_text"], matched_set)}</div></div>',
        unsafe_allow_html=True,
    )

    pct = res["score"] * 100
    st.markdown(
        f'<div class="cmp-panel">'
        f'<div class="score-row"><div class="score-big">{pct:.0f}%</div>'
        f'<div><div class="band">{res["band"]}</div>'
        f'<div class="score-sub">you matched {res["n_matched"]} of {res["n_answer_terms"]} '
        f'key terms in the model answer</div></div></div>'
        + _prediction_blocks(res)
        + _missed_block(res, case)
        + '</div>',
        unsafe_allow_html=True,
    )

    aimgs = case.get("answer_images") or []
    if aimgs:
        st.markdown('<div class="eyebrow" style="margin-top:1rem">Answer images</div>',
                    unsafe_allow_html=True)
        if len(aimgs) == 1:
            zoom_image(ds.image_path(aimgs[0]), max_height=520, width_hint=1020, dark=True)
        else:
            cols = st.columns(2)
            for i, rel in enumerate(aimgs):
                with cols[i % 2]:
                    zoom_image(ds.image_path(rel), height=380, dark=True)

    st.write("")
    col_a, col_b = st.columns([2, 1])
    with col_a:
        if ss.mode == "daily":
            nxt = next_daily_case()
            label = "Next case →" if nxt else "Finish today's batch →"
            if st.button(label, type="primary", use_container_width=True):
                if nxt:
                    start_case(nxt)
                else:
                    goto("done")
        else:
            if st.button("Next case →", type="primary", use_container_width=True):
                start_case(pick_unlimited_case())
    with col_b:
        if ss.mode == "unlimited":
            if st.button("Exit unlimited", use_container_width=True):
                ss.mode = "daily"
                goto("home")
        else:
            if st.button("Back to today", use_container_width=True):
                goto("home")


def _prediction_blocks(res: dict) -> str:
    out = []
    for i, step in enumerate(res["per_step"]):
        text = step["text"].strip()
        if not text:
            body = '<div class="pred-text" style="opacity:.5">(no prediction)</div>'
            meta = ""
        else:
            body = f'<div class="pred-text">{html.escape(text)}</div>'
            meta = (f'<div class="pred-meta">matched {step["matched"]} key term'
                    f'{"s" if step["matched"] != 1 else ""}</div>')
        out.append(
            f'<div class="pred-block"><div class="pred-label">Your prediction · slide {i + 1}</div>'
            f'{body}{meta}</div>'
        )
    return "".join(out)


def _missed_block(res: dict, case: dict) -> str:
    missed = quiz.top_missed(res, case, 12)
    if not missed:
        return ('<div class="pred-block"><div class="pred-label">Key terms</div>'
                '<div class="pred-meta">You covered every key term — outstanding.</div></div>')
    chips = "".join(f'<span class="chip miss">{html.escape(t)}</span>' for t in missed)
    return ('<div class="pred-block"><div class="pred-label">Key terms you missed</div>'
            f'<div class="chips">{chips}</div></div>')


def screen_done() -> None:
    scores = batch.get("scores", {})
    avg = sum(scores.values()) / len(scores) * 100 if scores else 0
    st.markdown(
        '<div class="big-hero"><h1>🎉 Today\'s five cases complete</h1>'
        f'<p>Average keyword match {avg:.0f}%. '
        f'{len(p["completed"])} of {ds.total()} cases completed.</p></div>',
        unsafe_allow_html=True,
    )

    rows = []
    for i, cid in enumerate(batch["case_ids"]):
        c = ds.cases[cid]
        sc = scores.get(cid, 0) * 100
        rows.append(
            f'<div class="pred-block"><div class="pred-label">Case {i + 1}</div>'
            f'<div class="pred-text">{html.escape(c["deck_title"])} · Case {c["num"]}</div>'
            f'<div class="pred-meta">{sc:.0f}% keyword match</div></div>'
        )
    st.markdown('<div class="cmp-panel">' + "".join(rows) + '</div>', unsafe_allow_html=True)

    st.write("")
    if st.button("♾️ Keep practising — unlimited cases →", type="primary",
                 use_container_width=True):
        ss.mode = "unlimited"
        start_case(pick_unlimited_case())
    st.caption("Unlimited cases never touch your progress bar. Come back tomorrow for five new ones.")

    st.write("")
    # ---- replay today's five
    if not ss.confirm_reset:
        if st.button("↻ Reset today's 5 cases", use_container_width=True):
            ss.confirm_reset = True
            st.rerun()
    else:
        st.markdown(
            '<div class="warn-box"><b>Reset today\'s five cases?</b><br>'
            'You will go through the same five cases again. Your overall progress '
            '(cases completed) is kept — the bar will not move a second time.</div>',
            unsafe_allow_html=True,
        )
        col_yes, col_no = st.columns(2)
        with col_yes:
            if st.button("Yes, reset today's five", type="primary", use_container_width=True):
                store.reset_batch(p)
                ss.confirm_reset = False
                ss.view = "home"
                st.rerun()
        with col_no:
            if st.button("Cancel", use_container_width=True):
                ss.confirm_reset = False
                st.rerun()


# ---------------------------------------------------------------------- router
top_bar()

if ss.view == "case" and ss.case_id is None:
    ss.view = "home"

if ss.view == "home":
    screen_home()
elif ss.view == "case":
    screen_case()
elif ss.view == "answer":
    screen_answer()
elif ss.view == "done":
    if store.batch_finished(p):
        screen_done()
    else:
        screen_home()
else:
    screen_home()
