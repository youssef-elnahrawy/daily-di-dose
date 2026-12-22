"""Dataset + progress storage for the DI Daily Dose quiz app.

Progress is kept in ``data/progress.json`` locally.  When a GitHub token and
gist id are configured (env vars ``GIST_TOKEN``/``GIST_ID`` or Streamlit
secrets), the same JSON is read from and written to a private gist instead —
Streamlit Community Cloud wipes its local disk on every restart, a gist does
not.
"""
from __future__ import annotations

import json
import os
import random
import time
import urllib.request
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
CASES_FILE = DATA / "cases.json"
PROGRESS_FILE = DATA / "progress.json"
IMAGE_MAP_FILE = DATA / "image_map.json"
WEB_DIR = ROOT / "assets" / "web"

DAILY_BATCH_SIZE = 5


# --------------------------------------------------------------------- dataset
class Dataset:
    def __init__(self) -> None:
        raw = json.loads(CASES_FILE.read_text())
        self.decks = raw["decks"]
        self.cases: dict[str, dict] = {}
        self.deck_of: dict[str, dict] = {}
        for d in self.decks:
            for c in d["cases"]:
                c["deck_title"] = d["title"]
                c["deck_id"] = d["id"]
                self.cases[c["id"]] = c
                self.deck_of[c["id"]] = d
        self.ids: list[str] = list(self.cases)
        self._image_map = json.loads(IMAGE_MAP_FILE.read_text())

    # -- images
    def image_path(self, rel: str) -> Path:
        web = self._image_map.get(rel, rel)
        return WEB_DIR / web

    def total(self) -> int:
        return len(self.cases)


_dataset: Dataset | None = None


def dataset() -> Dataset:
    global _dataset
    if _dataset is None:
        _dataset = Dataset()
    return _dataset


# -------------------------------------------------------------------- progress
DEFAULT_PROGRESS = {
    "completed": [],        # case ids counted toward the progress bar
    "batch": None,          # {"date", "case_ids", "done", "finished", "scores"}
    "history": [],          # [{date, case_id, score, mode}]
    "batches_done": 0,
}


def today_str() -> str:
    return date.today().isoformat()


# --------------------------------------------------------------- gist backend
GIST_FILE = "progress.json"
GIST_API = "https://api.github.com/gists"
_GIST_TTL = 15.0  # seconds a loaded copy is reused before re-reading the gist

_gist_state: dict = {"data": None, "ts": 0.0, "ok": False, "error": None}


def _secret(key: str, section: str | None = None):
    """Read a Streamlit secret (or env var) without exploding when absent."""
    if section:
        try:
            import streamlit as st
            return st.secrets[section][key]
        except Exception:
            return None
    try:
        import streamlit as st
        return st.secrets[key]
    except Exception:
        return None


def _gist_config() -> tuple[str | None, str | None]:
    token = os.environ.get("GIST_TOKEN") or _secret("GIST_TOKEN") or _secret("token", "gist")
    gist_id = os.environ.get("GIST_ID") or _secret("GIST_ID") or _secret("id", "gist")
    return (str(token) if token else None, str(gist_id) if gist_id else None)


def storage_mode() -> str:
    """'gist' when GitHub Gist storage is configured, otherwise 'local'."""
    token, gist_id = _gist_config()
    return "gist" if (token and gist_id) else "local"


def storage_error() -> str | None:
    """Last gist sync error (None when everything is fine)."""
    return _gist_state.get("error")


def _gist_call(method: str, url: str, token: str, payload: dict | None = None) -> dict:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "Content-Type": "application/json",
        "User-Agent": "di-daily-dose",
    })
    with urllib.request.urlopen(req, timeout=15) as resp:
        body = resp.read().decode("utf-8")
    return json.loads(body) if body.strip() else {}


def _gist_load(token: str, gist_id: str) -> dict | None:
    info = _gist_call("GET", f"{GIST_API}/{gist_id}", token)
    f = (info.get("files") or {}).get(GIST_FILE)
    if not f:
        return None
    content = f.get("content")
    if f.get("truncated") and f.get("raw_url"):
        with urllib.request.urlopen(f["raw_url"], timeout=15) as r:
            content = r.read().decode("utf-8")
    if not content or not content.strip():
        return None
    return json.loads(content)


def _gist_save(token: str, gist_id: str, p: dict) -> None:
    _gist_call("PATCH", f"{GIST_API}/{gist_id}", token, {
        "files": {GIST_FILE: {"content": json.dumps(p, ensure_ascii=False, indent=1)}}
    })


# --------------------------------------------------------------- local backend
def _load_local() -> dict:
    if PROGRESS_FILE.exists():
        try:
            p = json.loads(PROGRESS_FILE.read_text())
            for k, v in DEFAULT_PROGRESS.items():
                p.setdefault(k, v)
            return p
        except Exception:
            pass
    return json.loads(json.dumps(DEFAULT_PROGRESS))


def _save_local(p: dict) -> None:
    DATA.mkdir(parents=True, exist_ok=True)
    tmp = PROGRESS_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(p, ensure_ascii=False, indent=1))
    tmp.replace(PROGRESS_FILE)


# ------------------------------------------------------------------- public API
def load_progress() -> dict:
    token, gist_id = _gist_config()
    if token and gist_id:
        now = time.time()
        if _gist_state["data"] is not None and now - _gist_state["ts"] < _GIST_TTL:
            return json.loads(json.dumps(_gist_state["data"]))
        try:
            p = _gist_load(token, gist_id) or json.loads(json.dumps(DEFAULT_PROGRESS))
            for k, v in DEFAULT_PROGRESS.items():
                p.setdefault(k, v)
            _gist_state.update(data=p, ts=now, ok=True, error=None)
            return json.loads(json.dumps(p))
        except Exception as e:  # network/API problem: keep serving what we have
            _gist_state["error"] = f"{type(e).__name__}: {e}"
            if _gist_state["data"] is not None:
                return json.loads(json.dumps(_gist_state["data"]))
    return _load_local()


def save_progress(p: dict) -> None:
    token, gist_id = _gist_config()
    if token and gist_id:
        _gist_state.update(data=json.loads(json.dumps(p)), ts=time.time())
        try:
            _gist_save(token, gist_id, p)
            _gist_state.update(ok=True, error=None)
        except Exception as e:
            _gist_state["error"] = f"{type(e).__name__}: {e}"
        _save_local(p)  # always keep a local copy as a safety net
        return
    _save_local(p)


def pick_cases(ids: list[str], k: int, seed: str) -> list[str]:
    """Deterministic random sample for a given day so a refresh keeps the same batch."""
    rng = random.Random(seed)
    if len(ids) <= k:
        picks = list(ids)
        rng.shuffle(picks)
        return picks
    return rng.sample(ids, k)


def new_batch(p: dict, day: str | None = None) -> dict:
    """Create today's 5-case batch from cases not yet completed."""
    day = day or today_str()
    ds = dataset()
    remaining = [i for i in ds.ids if i not in set(p["completed"])]
    pool = remaining if remaining else ds.ids
    k = min(DAILY_BATCH_SIZE, len(pool))
    case_ids = pick_cases(pool, k, f"daily-{day}")
    return {
        "date": day,
        "case_ids": case_ids,
        "done": [],
        "finished": False,
        "scores": {},
    }


def ensure_batch(p: dict) -> dict:
    """Return the batch to work on today, creating a new one when needed."""
    b = p.get("batch")
    today = today_str()
    if b is None:
        b = new_batch(p, today)
        p["batch"] = b
        save_progress(p)
        return b
    if b.get("date") == today:
        return b
    # A new day: yesterday's batch is closed out. Finished batches were already
    # credited when they completed; an unfinished one is simply replaced.
    b = new_batch(p, today)
    p["batch"] = b
    save_progress(p)
    return b


def batch_finished(p: dict) -> bool:
    b = p.get("batch")
    return bool(b and b.get("finished"))


def complete_case_in_batch(p: dict, case_id: str, score: float) -> None:
    """Record a finished case. Credits progress only when the 5-case batch is complete."""
    b = p["batch"]
    if case_id not in b["case_ids"]:
        return  # a stray case (e.g. batch was reset in another tab) — don't credit it
    if case_id not in b["done"]:
        b["done"].append(case_id)
    b["scores"][case_id] = round(float(score), 3)
    p["history"].append({
        "date": b["date"],
        "case_id": case_id,
        "score": round(float(score), 3),
        "mode": "daily",
    })
    if len(b["done"]) >= len(b["case_ids"]) and not b["finished"]:
        b["finished"] = True
        b["finished_at"] = datetime.now().isoformat(timespec="seconds")
        # A batch that was already credited once (it was replayed) must not
        # advance the progress bar a second time.
        if not b.get("credited"):
            for cid in b["case_ids"]:
                if cid not in p["completed"]:
                    p["completed"].append(cid)
            p["batches_done"] = p.get("batches_done", 0) + 1
            b["credited"] = True
    save_progress(p)


def reset_batch(p: dict) -> bool:
    """Clear today's five answers so the same cases can be done again.

    Progress already earned stays earned: the batch keeps ``credited`` so
    finishing it a second time does not advance the bar again.
    """
    b = p.get("batch")
    if not b or not b.get("case_ids"):
        return False
    if b.get("finished") and not b.get("credited"):
        b["credited"] = True
    b["done"] = []
    b["scores"] = {}
    b["finished"] = False
    b.pop("finished_at", None)
    save_progress(p)
    return True


def record_extra(p: dict, case_id: str, score: float) -> None:
    """Unlimited-practice answer: logged in history, never counted in progress."""
    p["history"].append({
        "date": today_str(),
        "case_id": case_id,
        "score": round(float(score), 3),
        "mode": "unlimited",
    })
    save_progress(p)
