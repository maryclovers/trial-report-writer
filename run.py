"""python run.py data/NCT01206062.json              draft a section
python run.py --verify out/NCT01206062.signed.json   check nobody edited a signed one"""
import json
import sys
from pathlib import Path

from agent.facts import load_trial
from agent.loop import run, sign, signature_fits
from agent.report import as_html, as_text, read_back, sections
from agent.writer import get_writer


def main(file):
    trial, writer = load_trial(file), get_writer()
    print(f"{trial.name}: {len(trial.outcomes)} outcomes, {len(trial.facts)} facts, writer is {writer.name}")
    result = run(trial, writer)
    for h in result["history"]:
        print(f"try {h['attempt']}: {len(h['refused'])} sentences refused, {len(h['missing'])} results missing")

    record = json.loads(Path(file).read_text())
    checked = sum(read_back(s, record) for _, ss in sections(result, trial) for s in ss)
    text = as_text(result, trial)
    print(f"{checked} numbers read back from the record\n\n{text}")

    out = Path("out")
    out.mkdir(exist_ok=True)
    (out / f"{trial.id}.html").write_text(as_html(result, trial))
    if result["status"] != "ready_for_review":
        print("\nThis draft has gaps, so it goes to a person to finish:", result["gaps"])
        return
    try:
        name = input("\nRead it, then type your name to sign it off (or press Enter to leave it as a draft): ")
    except EOFError:   # nobody at the keyboard means nobody signed
        name = ""
    if name.strip():
        (out / f"{trial.id}.signed.json").write_text(json.dumps(sign(result, text, name), indent=1))
        print("Signed and saved.")
    else:
        print("Left as a draft.")


def verify(file):
    signed = json.loads(Path(file).read_text())
    if signature_fits(signed):
        print(f"Unchanged since {signed['reviewer']} signed it on {signed['signed_at'][:10]}.")
    else:
        sys.exit("CHANGED. The text is not the one that was signed.")


if __name__ == "__main__":
    if sys.argv[1:2] == ["--verify"]:
        verify(sys.argv[2])
        sys.exit()
    main(sys.argv[1] if len(sys.argv) > 1 else "data/NCT01206062.json")
