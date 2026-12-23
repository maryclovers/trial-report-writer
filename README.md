# Trial report agent

An agent that drafts the efficacy results section of a clinical study report from public trial data. Every number in the draft links back to the exact line of the record it came from, and nothing is final until a person signs it.

On 139 planted mistakes the checker caught 139. A simple check that only asks whether each number exists in the record caught 13. Then I wrote ten new misleading sentences and the first version caught none of them, which is why there is a second version.

## Where it is now

The writing step has two writers. The template writer runs with no key and has produced every draft so far. The Gemini writer is built and has not been run yet, so there is no result for a language model here.

## How it works

1. `agent/facts.py` reads the trial record and turns it into named facts, such as `o1_a_result`. Each fact remembers its path in the record.
2. `agent/writer.py` writes sentences with the fact names in place of numbers. The writer never types a number, so it cannot mistype one.
3. `agent/checker.py` reads every sentence and refuses anything the record does not support.
4. `agent/loop.py` sends the reasons back to the writer, up to three tries. What still fails is taken out and listed for a person, and the draft cannot be signed.
5. `agent/report.py` fills in the numbers, then opens the record again and compares every one.

A person reads the draft and signs that exact text. Change one letter and the signature no longer fits.

I wrote the loop in plain Python because there are only three moves in it, and I wanted each one visible.

## Results

The targets were written in `eval/TARGETS.md` before any agent code. I built on SPRINT and ran the final test on TOPCAT.

| On TOPCAT | Target | Version 1 | Version 2 |
|---|---|---|---|
| Planted mistakes caught | 95% | 139 of 139 | 139 of 139 |
| Correct sentences refused | 5% or fewer | 0 of 48 | 0 of 48 |
| Baseline on the same mistakes | | 13 of 139 | 13 of 139 |
| Hard set, misleading sentences caught | 70% | 15 of 15 | 15 of 15 |
| Hard set, fair sentences refused | 2 or fewer | 1 of 10 | **4 of 10** |
| Ten new tricks caught | none set | **0 of 10** | 10 of 10 |

Version 1 used a list of banned words. It stopped every mistake I had thought of and none that I had not, because there is no complete list of ways to spin a result. Version 2 turns the rule around. The writer may only use words from an approved list, plus the words in the outcome's own name.

The cost is that version 2 misses the target on fair sentences. A refused sentence can be reworded, and a misleading one that gets through may be read as fact, so I took that trade.

## What it cannot do

- I wrote the mistakes, the tricks and the checker, so these scores say how well it covers what I thought of. The next test needs sentences written by someone else.
- The version 2 scores came after I had seen TOPCAT and the ten tricks.
- A true sentence can still be one-sided. "The primary result was lower with spironolactone" passes, and the p-value of 0.14 only appears because the agent also refuses to leave it out.
- It writes up event counts and event rates in two groups. It lists every outcome it skipped.
- It copies the registry. If the registry is wrong, the draft is wrong. Two things that look odd in the records are raised as questions for the reviewer.

## Run it

```
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python run.py data/NCT01206062.json
python -m pytest
python eval/run_eval.py final
python eval/probe.py
```

To use Gemini, copy `.env.example` to `.env` and put a key in the copy. Use public trials only, because the text goes to an outside service.

`python fetch.py NCT00000000` downloads another trial. `python fetch.py --check NCT01206062` compares the saved copy with the live record.

## Data

Trial records come from [ClinicalTrials.gov](https://clinicaltrials.gov), SPRINT ([NCT01206062](https://clinicaltrials.gov/study/NCT01206062)) and TOPCAT ([NCT00094302](https://clinicaltrials.gov/study/NCT00094302)). The section follows the idea of efficacy results in [ICH E3](https://www.ema.europa.eu/en/ich-e3-structure-content-clinical-study-reports-scientific-guideline), the guideline for clinical study reports. This is a portfolio project and not a validated tool.
