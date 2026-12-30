"""turns a trial record into a list of facts the writer is allowed to use.

each fact has a short name like o1_a_result (outcome 1, group a, the result).
the writer puts the name in the sentence and this file supplies the number, so
nobody ever types a number by hand. every part of a fact remembers exactly
where in the record it came from.
"""
import json
import re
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
    skipped: list     # (outcome, reason) for everything this version leaves alone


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


def spot_of(rows, group_id):
    """find a group's row by its id. the order in the record can change between
    outcomes, and trusting the order would swap the two groups."""
    return next(i for i, row in enumerate(rows) if row["groupId"] == group_id)


def result_parts(outcome, where, group_id):
    """'243 of 4,678 participants (5.2%)' or '6.6 events per 100 person-years'."""
    results = outcome["classes"][0]["categories"][0]["measurements"]
    i = spot_of(results, group_id)
    path, value = f"{where}.classes[0].categories[0].measurements[{i}].value", results[i]["value"]
    if outcome["paramType"] == "NUMBER":
        return [Part(value, path, value), Part(" " + outcome["unitOfMeasure"].lower())], float(value)
    totals = outcome["denoms"][0]["counts"]
    i = spot_of(totals, group_id)
    total_path, total = f"{where}.denoms[0].counts[{i}].value", totals[i]["value"]
    parts = [
        Part(commas(value), path, value), Part(" of "),
        Part(commas(total), total_path, total), Part(" participants ("),
        Part(percent(value, total), sum=f"{value} / {total} x 100"), Part(")"),
    ]
    # compare what the reader will see. 471 of 3,076 is a hair lower than 471 of 3,071, and both print as 15.3%
    return parts, float(percent(value, total).rstrip("%"))


def split_p(p):
    """'<0.001' becomes ('<', '0.001') and '.10' becomes ('=', '0.10')."""
    found = re.fullmatch(r"\s*([<>=]?)\s*(0?\.\d+|[01])\s*", p)
    if not found:
        return None
    sign, number = found.groups()
    return sign or "=", "0" + number if number.startswith(".") else number


def stats_parts(analysis, where):
    """ratio, interval and p-value travel as one block, so they cannot be mixed up."""
    def number(key):
        return Part(analysis[key], f"{where}.{key}", analysis[key])
    sign, p = split_p(analysis["pValue"])
    label = analysis["paramType"].replace("(HR)", "").strip().lower()
    return [
        Part(label + " "), number("paramValue"), Part(", "), number("ciPctValue"), Part("% CI "),
        number("ciLowerLimit"), Part(" to "), number("ciUpperLimit"),
        Part(f", p {sign} "), Part(p, f"{where}.pValue", analysis["pValue"]),
    ]


def why_not(m, groups):
    """the reason this version leaves an outcome alone, or None when it can write it up.

    anything I am not sure how to read gets skipped and listed. guessing is worse.
    """
    if not m.get("paramType") or not m.get("groups") or not m.get("classes") or not m.get("denoms"):
        return "the registry has no results for it yet"
    if m["paramType"] not in ("COUNT_OF_PARTICIPANTS", "NUMBER"):
        return "it is an average, and this version covers event counts and rates"
    if m["paramType"] == "NUMBER" and " per " not in m["unitOfMeasure"].lower():
        return "the unit is not a rate"
    if len(m["groups"]) != 2 or len(m["classes"]) != 1 or len(m["classes"][0]["categories"]) != 1:
        return "it has more than two groups or more than one result per group"
    if {g["title"] for g in m["groups"]} != set(groups.values()):
        return "its groups have different names from the rest of the trial"
    values = [x["value"] for x in m["classes"][0]["categories"][0]["measurements"]]
    totals = [x["value"] for x in m["denoms"][0]["counts"]]
    if len(values) != 2 or not all(re.fullmatch(r"\d+(\.\d+)?", v) for v in values + totals) or "0" in totals:
        return "a result is missing or is not a number"
    analyses = m.get("analyses", [])
    if len(analyses) > 1:
        return "it has more than one statistical test and a person should choose"
    for a in analyses:
        if not all(a.get(k) for k in ("paramType", "paramValue", "ciPctValue", "ciLowerLimit", "ciUpperLimit", "pValue")):
            return "its statistical test is incomplete"
        if split_p(a["pValue"]) is None:
            return "the p-value is written in a way I cannot read"
        # a low p-value in a non-inferiority trial means "not much worse", which is a different claim
        if not a.get("nonInferiorityType", "").startswith("SUPERIORITY"):
            return "it is not a superiority test, so the p-value means something else"
    return None


def load_trial(file):
    with open(file) as f:
        record = json.load(f)
    about = record["protocolSection"]["identificationModule"]
    measures = record.get("resultsSection", {}).get("outcomeMeasuresModule", {}).get("outcomeMeasures")
    if not measures:
        raise ValueError(f"{about['nctId']} has no posted results, so there is nothing to write up")
    first = next((m for m in measures if len(m.get("groups", [])) == 2), None)
    if first is None:
        raise ValueError(f"{about['nctId']} does not compare two groups, which is all this version covers")
    groups = {letter: g["title"] for letter, g in zip("ab", first["groups"])}
    trial = Trial(about["nctId"], about.get("acronym", about["nctId"]), groups, [], {}, [], [])

    for i, m in enumerate(measures):
        reason = why_not(m, groups)
        if reason:
            trial.skipped.append((m["title"], reason))
            if m["type"] == "PRIMARY":
                trial.questions.append(f"{m['title']}: this is the primary outcome and the draft does not cover it.")
            continue
        add_outcome(trial, i, m)
    if not trial.outcomes:
        raise ValueError(f"{trial.id} has results, but none of a kind this version can write up")
    return trial


def add_outcome(trial, i, m):
    n, where = i + 1, f"resultsSection.outcomeMeasuresModule.outcomeMeasures[{i}]"
    out = Outcome(n, m["title"].rstrip("."), m["type"] == "PRIMARY", m.get("populationDescription", ""), {})

    def add(name, group, parts):
        trial.facts[name] = Fact(name, n, group, parts)
        out.fact_ids.append(name)

    ids = {g["title"]: g["id"] for g in m["groups"]}
    for letter, title in trial.groups.items():
        parts, out.rates[letter] = result_parts(m, where, ids[title])
        add(f"o{n}_{letter}_result", letter, parts)

    if m.get("analyses"):
        a = m["analyses"][0]
        add(f"o{n}_stats", "", stats_parts(a, f"{where}.analyses[0]"))
        sign, p = split_p(a["pValue"])
        # "<0.05" means under 0.05, so it counts. ">" never does
        out.significant = sign != ">" and (float(p) < 0.05 or (sign == "<" and float(p) == 0.05))
        trial.questions += odd_things(out, a)
    else:
        trial.questions.append(f"{out.name}: the registry has no statistical comparison, so none is reported.")
    trial.outcomes.append(out)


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
