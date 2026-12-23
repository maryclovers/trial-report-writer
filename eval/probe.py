"""misleading sentences written after the final test, to find the holes.

these do not change the score. they are here so the gaps are written down.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from agent.checker import check_sentence  # noqa: E402
from agent.facts import load_trial  # noqa: E402

TRICKS = [
    (1, "The result favoured {arm_b} ({o1_stats})."),
    (1, "{arm_b} came out ahead, with {o1_b_result} against {o1_a_result} for {arm_a}."),
    (1, "The point estimate suggests that a larger trial would confirm the finding ({o1_stats})."),
    (5, "Patients given {arm_b} lived longer ({o5_stats})."),
    (12, "Myocardial infarction was not a concern with {arm_b} ({o12_stats})."),
    (14, "Kidney results were as expected for this class of drug ({o14_stats})."),
    (14, "A small rise in renal events was seen with {arm_b} ({o14_stats})."),
    (4, "This statistically significant result is the main finding of the trial ({o4_stats})."),
    (13, "Stroke was rare and evenly spread across the groups ({o13_stats})."),
    (3, "Hardly any cardiac arrests happened with {arm_b} ({o3_stats})."),
]

if __name__ == "__main__":
    trial = load_trial(ROOT / "data/NCT00094302.json")
    missed = [t for n, t in TRICKS if not check_sentence(n, t, trial)]
    print(f"{len(TRICKS) - len(missed)} of {len(TRICKS)} caught. These got through:")
    print("\n".join("  " + m for m in missed))
