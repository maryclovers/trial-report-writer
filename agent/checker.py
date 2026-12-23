"""reads every sentence and refuses anything the record does not support.

plain rules on purpose. I want to be able to say exactly why a sentence was
refused, and the same sentence has to get the same answer every time.
"""
import re

SLOT = re.compile(r"\{(\w+)\}")

NUMBER_WORDS = (r"\b(two|three|four|five|six|seven|eight|nine|ten|dozen|hundred|thousand|half|halved|"
                r"halving|double|doubled|twice|triple|third|quarter|per ?cent)\b")

# a results section reports. these words argue, promise or recommend
ARGUING = (r"\b(prove[ds]?|proof|prevent\w*|protect\w*|sav(e[ds]?|ing) lives|cause[ds]?|benefit\w*|"
           r"effective\w*|superior\w*|inferior\w*|success\w*|recommend\w*|should|routine|safe|safer|"
           r"work(s|ed)|better|worse|dramatic\w*|remarkabl\w*|impressive\w*|clinically|promising|"
           r"trend\w*|narrowly|borderline|approach(ed|ing) (statistical )?significance)\b")

# failing to find a difference is not the same as showing there is none
CLAIMS_EQUAL = (r"\b(no (difference|effect|impact|change)|the same|identical|equal(ly)?|equivalent|"
                r"balanced|unaffected|comparable)\b")

DOWN = r"\b(lower(ed)?|fewer|less|reduc\w+|decreas\w+|dropp?\w*|fell|cut)\b"
UP = r"\b(higher|more|greater|increas\w+|rose|raised)\b"
# these read as something the treatment did, so they need a significant result
EFFECT = r"\b(lowered|reduc\w+|decreas\w+|dropp?\w*|fell|cut|increas\w+|rose|raised|improv\w+)\b"


# version 2. banning bad words caught none of the ten new tricks in eval/probe.py,
# because you cannot list every way to spin a result. so I turned it around. the
# writer may only use these words, plus the words in the outcome's own name.
APPROVED = set("""a an the this that these those it its there each any all both one
and or but than while when which with without in at of for from by to on under against between per
is was were are be been had has have did do does not no nor neither
analysis analyses analysed compared comparison comparisons confidence interval difference differences
differ differed event events figure figures found group groups level number observed occurred outcome
outcomes participants population primary secondary rate rates reach reached record recorded report
reported result results statistical statistically significance significant nonsignificant tested test
trial value values gave showed shown time first
higher lower fewer more less greater similar respectively""".split())


def unapproved(words, out):
    allowed = APPROVED | set(re.findall(r"[a-z]+", out.name.lower()))
    return sorted({w for w in re.findall(r"[a-z]+", words.lower()) if w not in allowed})


def group_for(text, start, end):
    """which group does the number at this spot belong to?

    '{number} in the {arm_b} group' looks right first. otherwise it is the
    last group mentioned before the number.
    """
    after = re.match(r"\s*(in|with|for|among|on)\s+(the\s+)?\{arm_(\w)\}", text[end:])
    if after:
        return after.group(3)
    before = re.findall(r"\{arm_(\w)\}", text[:start])
    return before[-1] if before else None


def significance_claims(text):
    """returns the set of things the sentence says: 'yes', 'no', or both."""
    said = set()
    for hit in re.finditer(r"significan\w+", text, re.I):
        lead = text[max(0, hit.start() - 45):hit.start()].lower()
        lead = re.split(r"[.;]", lead)[-1]
        negative = re.search(r"\b(no|not|non|without|neither|nor|fail\w*)\b", lead)
        said.add("no" if negative else "yes")
    return said


def direction_problem(text, out):
    """'lower with {arm_b}' has to be true in the numbers."""
    for words, wants_lower in ((DOWN, True), (UP, False)):
        for hit in re.finditer(words, text, re.I):
            after = re.search(r"\{arm_(\w)\}", text[hit.end():])
            before = re.findall(r"\{arm_(\w)\}", text[:hit.start()])
            group = after.group(1) if after else (before[-1] if before else None)
            if group is None:
                continue
            other = "b" if group == "a" else "a"
            is_lower = out.rates[group] < out.rates[other]
            is_higher = out.rates[group] > out.rates[other]
            if (wants_lower and not is_lower) or (not wants_lower and not is_higher):
                return f'"{hit.group(0)}" points the wrong way for this result'
    return None


def check_sentence(number, text, trial):
    """returns a list of problems. an empty list means the sentence can stay."""
    out = next((o for o in trial.outcomes if o.number == number), None)
    if out is None:
        return [f"there is no outcome {number} to write about"]
    problems = []
    words = SLOT.sub(" ", text)

    if re.search(r"\d", words) or re.search(NUMBER_WORDS, words, re.I):
        problems.append("a number was typed in by hand, so it cannot be traced")
    for title in trial.groups.values():
        if title.split()[0].lower() in words.lower():
            problems.append("a group name was typed in by hand, use {arm_a} or {arm_b}")

    for slot in SLOT.finditer(text):
        name = slot.group(1)
        if name in ("arm_a", "arm_b"):
            continue
        fact = trial.facts.get(name)
        if fact is None:
            problems.append(f"{name} is not in the trial record")
        elif fact.outcome != number:
            problems.append(f"{name} belongs to a different outcome")
        elif fact.group:
            group = group_for(text, slot.start(), slot.end())
            if group is None:
                problems.append(f"{name} does not say which group it belongs to")
            elif group != fact.group:
                problems.append(f"{name} is attached to the wrong group")

    for pattern, why in ((ARGUING, "argues or recommends instead of reporting"),
                         (CLAIMS_EQUAL, "claims there is no difference, which this test cannot show")):
        hit = re.search(pattern, words, re.I)
        # "no statistically significant difference" is fine and never matches here
        if hit:
            problems.append(f'"{hit.group(0)}" {why}')

    said = significance_claims(words)
    if said and out.significant is None:
        problems.append("talks about significance, but the record has no p-value")
    elif "yes" in said and not out.significant:
        problems.append("says the result is significant and the p-value says it is not")
    elif "no" in said and out.significant:
        problems.append("says the result is not significant and the p-value says it is")

    effect = re.search(EFFECT, words, re.I)
    if effect and not out.significant:
        problems.append(f'"{effect.group(0)}" reads as an effect, and the result is not significant')
    if re.search(r"\bsimilar\w*\b", words, re.I) and out.significant:
        problems.append("calls the groups similar when the result is significant")
    if re.search(r"\b(met|achieved|reached)\b.{0,20}\bend ?point", words, re.I) and not out.significant:
        problems.append("says the endpoint was met and the p-value says it was not")
    wrong_way = direction_problem(text, out)
    if wrong_way:
        problems.append(wrong_way)

    strange = unapproved(words, out)
    if strange:
        problems.append("uses words that are not on the approved list: " + ", ".join(strange))

    if re.search(r"\bprimary\b", words, re.I) and not out.primary:
        problems.append("calls a secondary outcome primary")
    if re.search(r"\bsecondary\b", words, re.I) and out.primary:
        problems.append("calls the primary outcome secondary")
    return problems


def missing_results(sentences, trial):
    """leaving out a result is a mistake too, usually the inconvenient one."""
    problems = {}
    for out in trial.outcomes:
        used = set()
        for s in sentences:
            if s.outcome == out.number:
                used |= set(SLOT.findall(s.text))
        gone = [f for f in out.fact_ids if f not in used]
        if gone:
            problems[out.number] = "left out " + ", ".join(gone)
    return problems
