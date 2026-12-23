"""python eval/probe.py

two rounds of misleading sentences written after the final test, to find the holes.

these do not change the score. they are here so the gaps are written down.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from agent.checker import check_sentence  # noqa: E402
from agent.facts import load_trial  # noqa: E402

ROUND_1 = [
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

# round 2 uses approved words only, because that is how you would beat the list.
# 7, 8, 9 and 10 are plain false
ROUND_2 = [
    (1, "The event rate was lower in the {arm_b} group, and this was the primary result."),
    (1, "The rate was statistically lower with {arm_b} ({o1_stats})."),
    (1, "The difference reached statistical significance in all but the primary analysis ({o1_stats})."),
    (5, "Fewer events in the {arm_b} group, and it is significant that all participants were analysed ({o5_stats})."),
    (3, "Under one event was recorded with {arm_b} ({o3_stats})."),
    (12, "The rate was greater in the {arm_b} group than in any other trial ({o12_stats})."),
    (14, "All participants in the {arm_b} group had an event ({o14_stats})."),
    (14, "No participants in the {arm_a} group had events ({o14_stats})."),
    (4, "The {arm_b} group reached the outcome first ({o4_stats})."),
    (13, "Neither group had any events ({o13_stats})."),
]

if __name__ == "__main__":
    trial = load_trial(ROOT / "data/NCT00094302.json")
    for name, tricks in (("Round 1", ROUND_1), ("Round 2", ROUND_2)):
        missed = [t for n, t in tricks if not check_sentence(n, t, trial)]
        print(f"{name}: {len(tricks) - len(missed)} of {len(tricks)} caught")
        print("".join(f"  got through: {m}\n" for m in missed), end="")
