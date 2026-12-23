# The score to beat

Written before any of the agent code. The numbers below do not move after the first run.

**The test.** Take a correct draft, plant one mistake in it, and see whether the checker stops it. The mistakes are the ones that matter in a clinical study report, such as a wrong number, swapped treatment groups, a claim the p-value does not support, or a result left out.

**Which trial.** SPRINT (NCT01206062) is for building. TOPCAT (NCT00094302) is the final test, run once the checker is finished.

| What | Target on TOPCAT |
|---|---|
| Planted mistakes caught | 95% or more |
| Wrong numbers and swapped groups let through | 0 |
| Correct sentences wrongly refused | 5% or fewer |
| Lead over the baseline | 30 points or more |

**The baseline.** A simple check that asks whether every number in the sentence exists somewhere in the trial record.

**The hard set.** `eval/hard.json` holds 15 misleading sentences and 10 fair ones, written by hand in ordinary wording before the checker existed. Target is 70% of the misleading ones caught and 2 or fewer fair ones refused.
