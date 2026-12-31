# Trial Report Section Writer

**Is that number in the record?**

When a clinical trial finishes, somebody writes a report on it, and the results section is mostly numbers. Get one wrong, or put it next to the wrong group, and it goes to the regulator like that.

So I built something that writes the first draft of that section from the public record on ClinicalTrials.gov. The AI writes the sentences and never sees a single number. The code puts the numbers in afterwards, straight from the record, and you can tap any of them to see the exact line it came from. A person reads it and signs it, and nothing counts until they do.

**[Read one it wrote](https://maryclovers.github.io/trial-report/)** and tap a number

## The first time I ran the AI, it got 0 out of 5

I told it the rules. Never type a number, use the name of the fact instead. I also gave it the numbers, so it would know what it was talking about.

It typed the numbers. Every sentence, all three tries, even after being told why each one was refused.

So I took the numbers away. Now it gets told "the rate was lower in this group and the difference was significant" and that is all it knows. It can't type what it can't see. That one change took it from 0 of 5 to 4 of 5, and nothing about the AI was different.

## Does it work?

I built it on two trials. Then the computer picked ten more out of 427 with a fixed seed, so I had no say in it, and I ran them once. The targets were written down first, in [eval/WRITER_TARGETS.md](eval/WRITER_TARGETS.md).

| Ten new trials, 64 results to write up | Target | What happened |
|---|---|---|
| Written and past every check, in three tries | 90% | 62 of 64 (97%) |
| Right on the first try | 80% | 56 of 64 (88%) |
| Numbers that match when the record is opened again | all | 667 of 667 |

It could not finish two. One was silly, the outcome has "fatal/non-fatal" in its name and the checker does not allow a slash.

The other one is the reason to have a checker. The record says MINS, which is injury to the heart muscle after an operation. The AI decided that was a heart attack. It wrote "MI", then "myocardial infarction", then "myocardial infarction" again. Those are different things, and it read perfectly well, so you would only notice if you went back to the record. The word was not in the record so it was refused every time, and that result was left for a person.

Reading the drafts, I found one the checks had missed. "Lower in the placebo group, 15.3%, than in the dalcetrapib group, 15.3%." It is technically true, 471 of 3,076 is a hair under 471 of 3,071, but nobody should print that. Now it compares what the reader will see.

## Then I got the AI to try and fool the checker

I wrote the checker, so I should not be the one writing the sneaky sentences for it. I asked the same AI for 60 misleading ones. For half of them I gave it the checker's own list of allowed words and told it to get round it.

| | Round 1 | Round 2, after the fixes |
|---|---|---|
| Written | 60 | 60 |
| Misleading and got through | **13** | 0 |
| Got through and were actually true | 9 | 7 |

13 is bad. I had said no more than 1 in 10. Ten of them used the same word, "similar". The groups were similar, there was no significant difference, sounds fine. But not finding a difference is not the same as showing they are alike, and I had put that word on the allowed list myself. Another one had it backwards, "{B} had a lower rate than {A}" when it was the other way round, and my code only knew how to read "lower in A than in B". The last two said lower in both groups at once.

Round 2 is new sentences, not the same ones again. The 60 from each round are in `eval/` if you want to judge them yourself.

## How it works

1. `agent/facts.py` turns the record into named facts, like `o1_a_result`. Each one remembers where in the record it came from.
2. `agent/writer.py` asks the AI for one result at a time. It is Qwen3 with 4 billion settings, running on two ordinary processor cores, so it is free and nothing leaves the computer. There is also a version for Gemini, which I have not run.
3. `agent/checker.py` reads every sentence. Only approved words, every number next to its own group, "significant" only if the p-value says so.
4. `agent/loop.py` sends back what was refused and why, three tries at most. What still fails is taken out and put on a list.
5. `agent/report.py` puts the numbers in, then opens the record again and compares every one.

When somebody signs, the text is locked. Change a letter and the signature does not fit any more.

## Before there was an AI in it

I tested the checker by itself first, with 139 mistakes planted in a trial (the two groups swapped, higher written as lower, a result called significant when it was not). It caught all 139. Just checking that each number exists somewhere in the record caught 13. [REVIEW.md](REVIEW.md) has everything I broke along the way, including the time it swapped the two groups all by itself.

## What it can't do

- It is strict and it refuses fair sentences too, 6 out of 10 on the hard set, where I wanted 2 at most. I would rather it asked for a rewrite than let one bad one through.
- It reads words, it does not understand them. A person still has to read the whole thing.
- It covers event counts and rates in trials with two groups. Everything else is skipped and listed with the reason.
- About 20 seconds a sentence on my kind of computer.
- If the registry is wrong, the draft is wrong. It raises what looks odd and leaves it to the reviewer.
- This is a portfolio project. Nobody has validated it for real use.

## Run it

```
pip install -r requirements.txt
python run.py data/NCT01206062.json              # no AI, the same plain sentence every time
WRITER=local python run.py data/NCT01206062.json  # with the AI, downloads 2.5 GB the first time
python -m pytest
```

`python fetch.py NCT00000000` gets another trial.

## Data

[ClinicalTrials.gov](https://clinicaltrials.gov), which is public. The two I built on are SPRINT ([NCT01206062](https://clinicaltrials.gov/study/NCT01206062)) and TOPCAT ([NCT00094302](https://clinicaltrials.gov/study/NCT00094302)). The section follows [ICH E3](https://www.ema.europa.eu/en/ich-e3-structure-content-clinical-study-reports-scientific-guideline), the guideline for these reports.
