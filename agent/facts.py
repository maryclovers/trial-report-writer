"""turns a trial record into a list of facts the writer is allowed to use.

each fact has a short name like o1_a_result (outcome 1, group a, the result).
the writer puts the name in the sentence and this file supplies the number, so
nobody ever types a number by hand. every part of a fact remembers exactly
where in the record it came from.
"""
import json
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal


@dataclass
class Part:
    """one piece of printed text. if it is a number, path says where it lives."""
    text: str
    path: str = ""
    value: str = ""
    sum: str = ""     # only for the numbers I work out, like a percentage


@dataclass
class Fact:
    id: str
    outcome: int
    group: str        # a, b, or "" when it belongs to both groups
    parts: list

    @property
    def text(self):
        return "".join(p.text for p in self.parts)


@dataclass
class Outcome:
    number: int
    name: str
    primary: bool
    population: str
    rates: dict       # one comparable number per group, to check "higher" and "lower"
    p: float = None
    significant: bool = None
    fact_ids: list = field(default_factory=list)


@dataclass
class Trial:
    id: str
    name: str
    groups: dict
    outcomes: list
    facts: dict
    questions: list   # things a person should look at before signing
    skipped: list     # outcomes this version does not write up


def read_path(record, path):
    """follow a path like resultsSection.a[0].b back to the value it points at."""
    here = record
    for step in path.replace("[", ".[").split("."):
        here = here[int(step[1:-1])] if step.startswith("[") else here[step]
    return here


def commas(number):
    return f"{int(number):,}"


def percent(count, total):
    """5.25 rounds to 5.3, the way a stats table does it. python's round() gives 5.2."""
    raw = Decimal(count) * 100 / Decimal(total)
    return f"{raw.quantize(Decimal('0.1'), rounding=ROUND_HALF_UP)}%"


def result_parts(outcome, where, slot):
    """'243 of 4,678 participants (5.2%)' or '6.6 events per 100 person-years'."""
    path = f"{where}.classes[0].categories[0].measurements[{slot}].value"
    value = outcome["classes"][0]["categories"][0]["measurements"][slot]["value"]
    if outcome["paramType"] == "NUMBER":
        return [Part(value, path, value), Part(" " + outcome["unitOfMeasure"].lower())], float(value)
    total_path = f"{where}.denoms[0].counts[{slot}].value"
    total = outcome["denoms"][0]["counts"][slot]["value"]
    share = percent(value, total)
    parts = [
        Part(commas(value), path, value), Part(" of "),
        Part(commas(total), total_path, total), Part(" participants ("),
        Part(share, sum=f"{value} / {total} x 100"), Part(")"),
    ]
    return parts, float(value) / float(total)


def stats_parts(analysis, where):
    """ratio, interval and p-value travel as one block, so they cannot be mixed up."""
    p = analysis["pValue"]
    tidy_p = p.replace("<", "").strip()
    tidy_p = "0" + tidy_p if tidy_p.startswith(".") else tidy_p
    sign = "p < " if p.startswith("<") else "p = "
    label = analysis["paramType"].replace("(HR)", "").strip().lower()
    return [
        Part(label + " "), Part(analysis["paramValue"], f"{where}.paramValue", analysis["paramValue"]),
        Part(", "), Part(analysis["ciPctValue"], f"{where}.ciPctValue", analysis["ciPctValue"]),
        Part("% CI "), Part(analysis["ciLowerLimit"], f"{where}.ciLowerLimit", analysis["ciLowerLimit"]),
        Part(" to "), Part(analysis["ciUpperLimit"], f"{where}.ciUpperLimit", analysis["ciUpperLimit"]),
        Part(", " + sign), Part(tidy_p, f"{where}.pValue", p),
    ]


def can_write(outcome):
    """this version covers event counts and event rates in two groups."""
    analyses = outcome.get("analyses", [])
    return (outcome["paramType"] in ("COUNT_OF_PARTICIPANTS", "NUMBER")
            and len(outcome["groups"]) == 2 and len(outcome["classes"]) == 1
            and len(analyses) <= 1 and all("paramValue" in a for a in analyses))


def load_trial(file):
    with open(file) as f:
        record = json.load(f)
    about = record["protocolSection"]["identificationModule"]
    measures = record["resultsSection"]["outcomeMeasuresModule"]["outcomeMeasures"]
    groups = {letter: g["title"] for letter, g in zip("ab", measures[0]["groups"])}
    trial = Trial(about["nctId"], about.get("acronym", about["nctId"]), groups, [], {}, [], [])

    for i, m in enumerate(measures):
        number = i + 1
        if not can_write(m):
            trial.skipped.append(m["title"])
            continue
        where = f"resultsSection.outcomeMeasuresModule.outcomeMeasures[{i}]"
        out = Outcome(number, m["title"].rstrip("."), m["type"] == "PRIMARY",
                      m.get("populationDescription", ""), {})

        for slot, letter in enumerate("ab"):
            parts, out.rates[letter] = result_parts(m, where, slot)
            fact = Fact(f"o{number}_{letter}_result", number, letter, parts)
            trial.facts[fact.id] = fact
            out.fact_ids.append(fact.id)

        if m.get("analyses"):
            a = m["analyses"][0]
            fact = Fact(f"o{number}_stats", number, "", stats_parts(a, f"{where}.analyses[0]"))
            trial.facts[fact.id] = fact
            out.fact_ids.append(fact.id)
            limit = float(a["pValue"].strip("< "))
            out.p = limit
            # "<0.05" means under 0.05, so it counts
            out.significant = limit < 0.05 or (a["pValue"].startswith("<") and limit <= 0.05)
            trial.questions += odd_things(out, a)
        else:
            trial.questions.append(
                f"{out.name}: the registry has no statistical comparison, so none is reported.")
        trial.outcomes.append(out)
    return trial


def odd_things(out, analysis):
    """numbers I will not fix by myself. a person decides."""
    found = []
    low, high = float(analysis["ciLowerLimit"]), float(analysis["ciUpperLimit"])
    if (low > 1 or high < 1) != out.significant:
        found.append(f"{out.name}: the confidence interval and the p-value disagree.")
    if "log" in analysis["paramType"].lower() and low > 0:
        found.append(f"{out.name}: the registry calls this a log hazard ratio, but the "
                     "numbers look like a plain hazard ratio. Check before use.")
    return found
