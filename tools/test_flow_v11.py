"""End-to-end AppTest for app_v1.1.py: back/next slides + reset-and-replay."""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parent.parent
PROGRESS = ROOT / "data" / "progress.json"
BACKUP = ROOT / "data" / "progress.v11bak"
APP = str(ROOT / "app_v1.1.py")


def run():
    at = AppTest.from_file(APP, default_timeout=60)
    at.run()
    assert not at.exception, at.exception
    return at


def labels(at):
    return [b.label for b in at.button]


def click(at, needle):
    for b in at.button:
        if needle.lower() in (b.label or "").lower():
            b.click()
            at.run()
            assert not at.exception, at.exception
            return at
    raise AssertionError(f"button containing {needle!r} not found in {labels(at)}")


def md(at) -> str:
    return "\n".join(m.value for m in at.markdown)


def walk_case(at):
    """Answer every slide of the current case until the answer screen."""
    for _ in range(10):
        assert at.text_area, f"no prediction box; buttons={labels(at)}"
        at.text_area[0].set_value("fracture distal radius, Colles, lateral view")
        submit = [b for b in at.button if "Next slide" in b.label or "Reveal answer" in b.label]
        assert submit, labels(at)
        last = "Reveal answer" in submit[0].label
        submit[0].click()
        at.run()
        assert not at.exception, at.exception
        if last:
            return at
    raise AssertionError("too many slides")


def main():
    if PROGRESS.exists():
        shutil.copy2(PROGRESS, BACKUP)
        PROGRESS.unlink()

    try:
        # ---------------------------------------------------------- back / next
        at = run()
        cases = json.loads((ROOT / "data" / "cases.json").read_text())["decks"]
        multi = next(c for d in cases for c in d["cases"] if len(c["steps"]) >= 2)
        n_steps = len(multi["steps"])

        at.session_state["view"] = "case"
        at.session_state["case_id"] = multi["id"]
        at.session_state["step"] = 0
        at.session_state["predictions"] = [""] * n_steps
        at.session_state["mode"] = "daily"
        at.run()
        assert not at.exception, at.exception
        assert f"Slide 1 of {n_steps}" in md(at), md(at)[:300]
        assert not any("← Back" in b.label for b in at.button), "Back should be hidden on slide 1"

        at.text_area[0].set_value("my slide-one prediction")
        nxt = [b for b in at.button if "Next slide" in b.label][0]
        nxt.click(); at.run()
        assert f"Slide 2 of {n_steps}" in md(at), md(at)[:300]
        assert any("← Back" in b.label for b in at.button), "Back button missing on slide 2"

        click(at, "← Back")
        assert f"Slide 1 of {n_steps}" in md(at), "did not go back to slide 1"
        assert at.text_area[0].value == "my slide-one prediction", "prediction lost after Back"
        print("1. Back / Next between slides keeps the prediction ✓")

        # forward again and reveal
        at.text_area[0].set_value("my slide-one prediction")
        [b for b in at.button if "Next slide" in b.label][0].click(); at.run()
        walk_case(at)
        assert "key terms" in md(at), "answer screen missing"
        print("2. answer still reveals after navigating back and forth ✓")

        # ------------------------------------------------------- daily batch
        at = run()
        at.session_state["view"] = "home"; at.run()
        at = click(at, "Start today's")
        for _ in range(5):
            walk_case(at)
            nxt = [b for b in at.button if "Next case" in b.label or "Finish today" in b.label]
            at = click(at, "Finish today" if "Finish today" in nxt[0].label else "Next case")

        assert "complete" in md(at).lower()
        prog = json.loads(PROGRESS.read_text())
        assert len(prog["completed"]) == 5 and prog["batches_done"] == 1
        print("3. five daily cases complete, progress credited ✓")

        # ------------------------------------------------------ reset + replay
        at = click(at, "Reset today's 5 cases")
        assert "Reset today" in md(at) and any("Yes, reset" in b.label for b in at.button), labels(at)
        at = click(at, "Yes, reset today's five")

        assert "Start today's 5 cases" in " ".join(labels(at)), labels(at)
        assert "0 of 5 cases done" in md(at), md(at)[:200]
        prog = json.loads(PROGRESS.read_text())
        assert prog["batch"]["done"] == [] and not prog["batch"]["finished"]
        assert len(prog["completed"]) == 5, "reset must not remove earned progress"
        print("4. reset clears today's five, progress kept ✓")

        # replay the same five
        at = click(at, "Start today's")
        for _ in range(5):
            walk_case(at)
            nxt = [b for b in at.button if "Next case" in b.label or "Finish today" in b.label]
            at = click(at, "Finish today" if "Finish today" in nxt[0].label else "Next case")

        prog = json.loads(PROGRESS.read_text())
        assert len(prog["completed"]) == 5, "replay must not double count cases"
        assert prog["batches_done"] == 1, f"batches_done double counted: {prog['batches_done']}"
        assert prog["batch"]["finished"] and prog["batch"].get("credited") is True
        print("5. replay completes without double-crediting progress ✓")

        # ---------------------------------------------------------- unlimited
        at = click(at, "Keep practising")
        assert "Unlimited" in md(at) or "UNLIMITED" in md(at).upper()
        print("6. unlimited practice still reachable ✓")
        print("\nALL V1.1 FLOW TESTS PASSED")
    finally:
        if BACKUP.exists():
            shutil.move(BACKUP, PROGRESS)
        elif PROGRESS.exists():
            PROGRESS.unlink()


if __name__ == "__main__":
    main()
