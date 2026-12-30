"""the real test of the AI writer, on trials nobody had opened.

    python eval/run_writer.py practice    SPRINT and TOPCAT
    python eval/run_writer.py final       ten new trials, run once
"""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from agent.facts import load_trial  # noqa: E402
from agent.loop import run  # noqa: E402
from agent.report import as_html, as_text, read_back, sections  # noqa: E402
from agent.writer import LocalWriter  # noqa: E402

PRACTICE = ["NCT01206062", "NCT00094302"]
NEW = [p.stem for p in sorted((ROOT / "eval" / "new_trials").glob("*.json"))]


def main(which):
    writer, rows = LocalWriter(), []
    for trial_id in PRACTICE if which == "practice" else NEW:
        folder = ROOT / "data" if which == "practice" else ROOT / "eval" / "new_trials"
        trial = load_trial(folder / f"{trial_id}.json")
        record = json.loads((folder / f"{trial_id}.json").read_text())
        start, before = time.time(), writer.calls
        result = run(trial, writer)
        first = result["history"][0]
        done = {s.outcome for s in result["sentences"]} - set(result["gaps"])
        numbers = sum(read_back(parts, record) for _, texts in sections(result, trial) for parts in texts)
        rows.append({"trial": trial.id, "name": trial.name, "outcomes": len(trial.outcomes), "written": len(done),
                     "first_try": len(trial.outcomes) - len({r["outcome"] for r in first["refused"]} | {int(n) for n in first["missing"]}),
                     "tries": len(result["history"]), "numbers_checked": numbers, "calls": writer.calls - before,
                     "seconds": round(time.time() - start),
                     "refused": [r for h in result["history"] for r in h["refused"]], "report": as_text(result, trial)})
        if which == "practice":
            (ROOT / "examples").mkdir(exist_ok=True)
            (ROOT / "examples" / f"{trial.id}.html").write_text(as_html(result, trial))
        r = rows[-1]
        print(r["trial"], r["name"], f'{r["written"]} of {r["outcomes"]} written, {r["first_try"]} first try,',
              f'{r["seconds"]}s', flush=True)
        (ROOT / "eval" / f"writer_{which}.json").write_text(json.dumps(rows, indent=1, ensure_ascii=False) + "\n")
    total = {k: sum(r[k] for r in rows) for k in ("outcomes", "written", "first_try", "numbers_checked")}
    print(total)


if __name__ == "__main__":
    if sys.argv[1:] not in (["practice"], ["final"]):
        sys.exit(__doc__)
    main(sys.argv[1])
