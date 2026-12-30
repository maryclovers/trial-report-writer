"""reads every sentence and refuses anything the record does not support.

plain rules on purpose. I want to be able to say exactly why a sentence was
refused, and the same sentence has to get the same answer every time.
"""
import re

SLOT = re.compile(r"\{(\w+)\}")

# banning bad words caught none of the ten new tricks in eval/probe.py, because you
# cannot list every way to spin a result. so I turned it around. the writer may only
# use these words, plus the words in the outcome's own name.
APPROVED = set("""a an the this that these those it its there both
and or but than while when which with without in at of for from by to on against between per
is was were are be been had has have did do does not no
analysis analyses analysed compared comparison comparisons confidence interval difference differences
differ differed event events figure figures found group groups level number observed occurred outcome
outcomes participants population primary secondary rate rates reach reached record recorded report
reported result results statistical statistically significance significant tested test
trial value values gave showed shown
higher lower fewer more less greater""".split())

# "similar" was on the list for a non-significant result until the open model wrote ten sentences with it.
# not finding a difference is not the same as finding they are similar.

# words like all, any, neither and first are left off on purpose. "neither group had any
# events" is made of harmless words and it is a lie about a number.

# the approved list already stops these. they are here so the writer gets a clearer reason
ARGUING = (r"\b(prove[ds]?|prevent\w*|protect\w*|cause[ds]?|benefit\w*|effective\w*|superior\w*|"
           r"success\w*|recommend\w*|should|safe|better|worse|clinically|trend\w*|narrowly|borderline)\b")

# failing to find a difference is not the same as showing there is none
CLAIMS_EQUAL = r"\b(no (difference|effect|impact|change)|the same|similar(ly)?|identical|equal(ly)?|equivalent|balanced)\b"

DOWN = r"\b(lower|fewer|less)\b"
UP = r"\b(higher|more|greater)\b"


def word_set(text):
    return set(re.findall(r"[a-z]+", text.lower()))


def split_up(text):
    return [s for s in re.split(r"(?<=[.;])\s+", text) if s.strip()]


def check_words(words, out, trial):
    """only plain letters and approved words. symbols like an arrow or a half sign say things too."""
    problems = []
    own = word_set(out.name)
    if re.search(r"\d", words):
        problems.append("a number was typed in by hand, so it cannot be traced")
    if re.search(r"[^A-Za-z0-9\s.,;:()'-]", words):
        problems.append("uses a symbol, and only plain words are allowed")
    for title in trial.groups.values():
        if (word_set(title) - APPROVED - own) & word_set(words):
            problems.append("a group name was typed in by hand, use {arm_a} or {arm_b}")
    for pattern, why in ((ARGUING, "argues or recommends instead of reporting"),
                         (CLAIMS_EQUAL, "claims there is no difference, which this test cannot show")):
        for hit in re.finditer(pattern, words, re.I):
            if not word_set(hit.group(0)) <= own:
                problems.append(f'"{hit.group(0)}" {why}')
                break
    # these two only make sense in front of "significant"
    if re.search(r"\bno\b(?! (statistically )?significant)", words, re.I):
        problems.append('"no" can only be used in "no statistically significant difference"')
    if re.search(r"\bstatistical(ly)?\b(?! significan)", words, re.I):
        problems.append('"statistically" has to be followed by "significant"')
    strange = word_set(words) - APPROVED - own
    if strange:
        problems.append("uses words that are not on the approved list: " + ", ".join(sorted(strange)))
    return problems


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


def check_facts(number, text, trial):
    """every fact has to exist, belong to this outcome and sit next to its own group."""
    problems = []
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
    return problems


def significance_claim(sentence):
    """'yes', 'no', 'unclear', or None when the sentence does not mention it.

    a 'not' only counts when it is in the same piece of the sentence. if it is
    somewhere else, I refuse the sentence, because a reader could take it either way.
    """
    hit = re.search(r"significan\w+", sentence, re.I)
    if not hit:
        return None
    piece = re.split(r"[,;:()]|\b(?:and|but|or|while)\b", sentence[:hit.start()], flags=re.I)[-1]
    negative = r"\b(no|not|without)\b"
    if re.search(negative, piece, re.I):
        return "no" if len(re.split(negative, piece, flags=re.I)[-1].split()) <= 5 else "unclear"
    return "unclear" if re.search(negative, sentence, re.I) else "yes"


def check_claims(sentence, out):
    """what the sentence says about the difference has to match the p-value and the numbers."""
    problems = []
    words = SLOT.sub(" ", sentence)
    claim = significance_claim(words)
    compares = re.search(rf"{DOWN}|{UP}|\bstatistical\w*\b", words, re.I)
    differs = re.search(r"\bdiffer\w*\b", words, re.I)

    if out.significant is None:
        if claim or compares or differs:
            problems.append("compares the groups, but the record has no statistical test")
    else:
        if claim == "unclear":
            problems.append("does not say plainly whether the result is significant")
        if claim == "yes" and not out.significant:
            problems.append("says the result is significant and the p-value says it is not")
        if claim == "no" and out.significant:
            problems.append("says the result is not significant and the p-value says it is")
        if differs and not claim:
            problems.append("mentions a difference without saying whether it is significant")
        if compares and not claim and f"{{o{out.number}_stats}}" not in sentence:
            problems.append("compares the groups without the statistics beside it")
    if re.search(r"\bprimary\b", words, re.I) and not out.primary:
        problems.append("calls a secondary outcome primary")
    if re.search(r"\bsecondary\b", words, re.I) and out.primary:
        problems.append("calls the primary outcome secondary")
    return problems + check_direction(sentence, out)


def check_direction(sentence, out):
    """'lower with {arm_b}' has to be true in the numbers."""
    for pattern, sign in ((DOWN, -1), (UP, 1)):
        for hit in re.finditer(pattern, sentence, re.I):
            after = re.search(r"\{arm_(\w)\}", sentence[hit.end():])
            before = re.findall(r"\{arm_(\w)\}", sentence[:hit.start()])
            group = after.group(1) if after else (before[-1] if before else None)
            if after:
                gap = sentence[hit.end():hit.end() + after.start()]
                # "{arm_b} had a lower rate than {arm_a}" is about arm_b, the group before the word
                if re.search(r"\bthan\b", gap, re.I):
                    group = before[-1] if before else {"a": "b", "b": "a"}[group]
                if re.match(r"\s*and\s+(in\s+)?(the\s+)?\{arm_\w\}", sentence[hit.end() + after.end():]):
                    return [f'"{hit.group(0)}" is said about both groups at once']
            if group is None:
                return [f'"{hit.group(0)}" does not say which group it means']
            other = "b" if group == "a" else "a"
            if (out.rates[group] - out.rates[other]) * sign <= 0:
                return [f'"{hit.group(0)}" points the wrong way for this result']
    return []


def check_sentence(number, text, trial):
    """returns a list of problems. an empty list means the sentence can stay."""
    out = next((o for o in trial.outcomes if o.number == number), None)
    if out is None:
        return [f"there is no outcome {number} to write about"]
    if not text.strip():
        return ["the sentence is empty"]
    problems = check_words(SLOT.sub(" ", text), out, trial) + check_facts(number, text, trial)
    for sentence in split_up(text):
        problems += check_claims(sentence, out)
    return list(dict.fromkeys(problems))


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
