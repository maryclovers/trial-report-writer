# What the review found

After the first two versions worked, I went back through every file and tried to break it. Each row broke before it was fixed, and each one is now a test.

| What broke | Why it matters | Fix |
|---|---|---|
| The agent swapped the two groups when a record listed them in a different order, and marked the draft ready to sign | This is the exact mistake it exists to stop. SPRINT and TOPCAT list their groups in order, so no score showed it | Groups are matched by name and id |
| A low p-value in a non-inferiority trial was written up as a significant difference | In that kind of trial it means "not much worse" | Skipped, with the reason listed |
| "The groups differed" passed when the p-value was 0.14 | A claim with no support | Any mention of a difference needs the verdict in the same sentence |
| "Lower with spironolactone" passed with no statistics beside it | True and one-sided | Comparing words need the statistics in the same sentence |
| Symbols such as an arrow or a half sign passed | They make claims too | Only plain letters are allowed |
| Missing p-values, missing intervals and "NA" crashed it | One odd outcome stopped the whole report | Skipped, with the reason listed |
| The reviewer never saw which outcomes were skipped | The README said they did | Listed in the text that gets signed |
| Nothing could check a signature | The README said an edit would show | `python run.py --verify` |

**Did the tests have teeth?** I broke 23 rules in the code, one at a time. The first set of tests noticed 11. It now notices all 23.

**New tricks.** I wrote ten more misleading sentences using approved words only. 4 of 10 were caught at first look. "Neither group had any events" got through, because every word in it is harmless. Words like all, any and neither came off the list, and all 10 are caught now.

**What it cost.** Fair sentences wrongly refused went from 4 of 10 to 5 of 10.
