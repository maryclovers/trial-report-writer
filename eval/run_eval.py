"""python eval/run_eval.py dev     while building, on SPRINT
python eval/run_eval.py final   on TOPCAT

results_v1.json is the first run, scored once. results_v2.json came after the
approved word list was added and results_v3.json after the review in REVIEW.md,
so TOPCAT was no longer unseen for either."""
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "eval"))

from agent.checker import check_sentence, missing_results  # noqa: E402
from agent.facts import load_trial  # noqa: E402
from agent.report import fill  # noqa: E402
from agent.writer import Sentence  # noqa: E402
from plant_errors import correct, planted  # noqa: E402

NUMBER = re.compile(r"\d[\d,]*\.?\d*")


def printed(n, text, trial):
    return "".join(p.text for p in fill(Sentence(outcome=n, text=text), trial))


def baseline(n, text, trial, known):
    """the simple check: does every number exist somewhere in the record?"""
    return all(x.rstrip(".,") in known for x in NUMBER.findall(printed(n, text, trial)))


def score(trial):
    known = {x.rstrip(".,") for f in trial.facts.values() for x in NUMBER.findall(f.text)}
    tally = defaultdict(lambda: [0, 0, 0])   # planted, caught by the checker, caught by the baseline
    slipped = []
    for kind, n, text, reason in planted(trial):
        problems = check_sentence(n, text, trial)
        if kind == "p-value left out":
            problems = [missing_results([Sentence(outcome=n, text=text)], trial).get(n, "")]
        hit = any(reason in p for p in problems)
        tally[kind][0] += 1
        tally[kind][1] += hit
        tally[kind][2] += not baseline(n, text, trial, known)
        if not hit:
            slipped.append((kind, n, text, problems))
    clean = [(o.number, t) for o in trial.outcomes for t in correct(o)]
    refused = [(n, t, p) for n, t in clean if (p := check_sentence(n, t, trial))]
    refused_base = sum(not baseline(n, t, trial, known) for n, t in clean)
    return {"kinds": dict(tally), "slipped": slipped, "clean": len(clean),
            "refused": refused, "refused_baseline": refused_base}


def show(trial, s):
    total, hits, base = (sum(v[i] for v in s["kinds"].values()) for i in range(3))
    print(f"\n{trial.name}, planted mistakes")
    print(f"{'':32}{'planted':>8}{'checker':>9}{'baseline':>10}")
    for kind, (n, c, b) in s["kinds"].items():
        print(f"{kind:32}{n:>8}{c:>9}{b:>10}")
    print(f"{'all':32}{total:>8}{hits:>9}{base:>10}")
    print(f"caught {hits / total:.1%}, baseline {base / total:.1%}")
    print(f"correct sentences refused: {len(s['refused'])} of {s['clean']}")
    for x in s["slipped"] + s["refused"]:
        print("  LOOK:", x)
    return {"planted": total, "caught": hits, "caught_baseline": base, "correct": s["clean"],
            "correct_refused": len(s["refused"]), "kinds": s["kinds"]}


def hard_set(trial):
    cases = json.loads((ROOT / "eval/hard.json").read_text())
    rows = []
    for side in ("misleading", "fair"):
        for c in cases[side]:
            rows.append((side, check_sentence(c["outcome"], c["text"], trial), c["text"]))
    caught = sum(side == "misleading" and bool(p) for side, p, _ in rows)
    wrong = sum(side == "fair" and bool(p) for side, p, _ in rows)
    print(f"\nHard set: {caught} of {len(cases['misleading'])} misleading sentences caught, "
          f"{wrong} of {len(cases['fair'])} fair ones refused")
    for side, p, text in rows:
        if bool(p) != (side == "misleading"):
            print("  LOOK:", side, text, p)
    return {"misleading": len(cases["misleading"]), "caught": caught, "fair": len(cases["fair"]), "fair_refused": wrong}


if __name__ == "__main__":
    final = sys.argv[1:] == ["final"]
    trial = load_trial(ROOT / "data" / ("NCT00094302.json" if final else "NCT01206062.json"))
    result = show(trial, score(trial))
    if final:
        result["hard"] = hard_set(trial)
        (ROOT / "eval/results_v3.json").write_text(json.dumps(result, indent=1))
