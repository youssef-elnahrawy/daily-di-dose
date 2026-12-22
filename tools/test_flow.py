"""End-to-end flow test with Streamlit's AppTest (no browser needed)."""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parent.parent
PROGRESS = ROOT / "data" / "progress.json"
BACKUP = ROOT / "data" / "progress.testbak"


def run():
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60)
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


def main():
    if PROGRESS.exists():
        shutil.copy2(PROGRESS, BACKUP)
        PROGRESS.unlink()

    try:
        at = run()
        print("HOME buttons:", labels(at))
        at = click(at, "Start today's")

        cases_done = 0
        for case_no in range(1, 6):
            # walk all slides of the current case
            steps = 0
            while True:
                steps += 1
                assert at.text_area, "no prediction box on case screen"
                at.text_area[0].set_value(f"test prediction {case_no}-{steps}: fracture, lateral, L5")
                submit = [b for b in at.button if "Next slide" in b.label or "Reveal answer" in b.label]
                assert submit, f"no submit button, buttons={labels(at)}"
                last = "Reveal answer" in submit[0].label
                submit[0].click()
                at.run()
                assert not at.exception, at.exception
                if last:
                    break
                assert steps < 10, "too many slides"

            # answer screen
            md = "\n".join(m.value for m in at.markdown)
            assert "key terms" in md, "comparison panel missing"
            assert "Model answer" in md or "MODEL ANSWER" in md.upper()
            cases_done += 1
            nxt = [b for b in at.button if "Next case" in b.label or "Finish today" in b.label]
            assert nxt, f"no next button on answer screen: {labels(at)}"
            at = click(at, "Finish today" if "Finish today" in nxt[0].label else "Next case")

        # after five cases → done screen
        md = "\n".join(m.value for m in at.markdown)
        assert "complete" in md.lower(), md[:500]
        print("DONE screen buttons:", labels(at))

        # unlimited
        at = click(at, "Keep practising")
        md = "\n".join(m.value for m in at.markdown)
        assert "Unlimited" in md or "unlimited" in md
        at.text_area[0].set_value("unlimited test answer")
        sub = [b for b in at.button if "Next slide" in b.label or "Reveal answer" in b.label]
        sub[0].click(); at.run()
        while True:
            sub = [b for b in at.button if "Reveal answer" in b.label or "Next slide" in b.label]
            if not sub:
                break
            at.text_area[0].set_value("more")
            sub[0].click(); at.run()
            if any("Next case" in b.label for b in at.button):
                break
        assert any("Next case" in b.label for b in at.button), labels(at)
        at = click(at, "Next case")
        assert at.text_area, "unlimited next case did not load"
        print("UNLIMITED OK, buttons:", labels(at))

        # progress should be 5 completed, 1 batch
        import json
        prog = json.loads(PROGRESS.read_text())
        assert len(prog["completed"]) == 5, prog["completed"]
        assert prog["batches_done"] == 1
        print("PROGRESS OK:", len(prog["completed"]), "completed, batch finished:",
              prog["batch"]["finished"])
        print("ALL FLOW TESTS PASSED")
    finally:
        if BACKUP.exists():
            shutil.move(BACKUP, PROGRESS)
        elif PROGRESS.exists():
            PROGRESS.unlink()


if __name__ == "__main__":
    main()
