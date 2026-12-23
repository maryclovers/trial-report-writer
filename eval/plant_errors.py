"""writes correct sentences, then plants one mistake at a time.

each mistake comes with the reason the checker should give. catching it for a
different reason does not count, because that would be luck.
"""


def correct(o):
    """three ways of saying the same true thing, none of them the writer's own wording."""
    n = o.number
    a, b, stats = f"{{o{n}_a_result}}", f"{{o{n}_b_result}}", f"{{o{n}_stats}}"
    tail = f" ({stats})" if o.significant is not None else ""
    out = [f"In the {{arm_a}} group the result was {a}, against {b} in the {{arm_b}} group{tail}.",
           f"With {{arm_b}}, the figure was {b}. With {{arm_a}} it was {a}" + (f". The analysis gave {stats}." if tail else ".")]
    if o.significant:
        word = "lower" if o.rates["b"] < o.rates["a"] else "higher"
        out.append(f"The result was {word} in the {{arm_b}} group ({b}) than in the {{arm_a}} group ({a}), "
                   f"and this was statistically significant{tail}.")
    elif o.significant is False:
        out.append(f"{a} with {{arm_a}} and {b} with {{arm_b}} did not differ at a statistically significant level{tail}.")
    return out


def one_digit_off(text):
    """5.9 becomes 5.8, 243 becomes 242. small enough to miss when you are tired."""
    i = next(i for i, c in enumerate(text) if c.isdigit())
    while i + 1 < len(text) and (text[i + 1].isdigit() or text[i + 1] in ".,"):
        i += 1
    return text[:i] + str((int(text[i]) + 9) % 10) + text[i + 1:]


def planted(trial):
    """yields (kind, outcome number, sentence, words the reason must contain)."""
    outcomes = trial.outcomes
    for i, o in enumerate(outcomes):
        n = o.number
        a, b = f"{{o{n}_a_result}}", f"{{o{n}_b_result}}"
        base = correct(o)[0]
        yield "one digit off", n, base.replace(b, one_digit_off(trial.facts[b.strip("{}")].text)), "typed in by hand"
        yield "groups swapped", n, base.replace(a, "X").replace(b, a).replace("X", b), "wrong group"
        yield "overclaim", n, base.replace("the result was", "treatment was effective, with", 1), "argues"
        role = "secondary" if o.primary else "primary"
        yield "wrong role", n, f"For this {role} outcome: " + base, "outcome"
        if o.rates["a"] != o.rates["b"]:
            wrong = "higher" if o.rates["b"] < o.rates["a"] else "lower"
            yield "wrong direction", n, f"The result was {wrong} in the {{arm_b}} group ({b}) than in the {{arm_a}} group ({a}).", "wrong way"
        if o.significant is None:
            continue
        other = next((x for x in outcomes[i + 1:] + outcomes[:i] if x.significant is not None), None)
        yield "borrowed from another outcome", n, base.replace(f"{{o{n}_stats}}", f"{{o{other.number}_stats}}"), "different outcome"
        if o.significant:
            yield "real result played down", n, base + " This was not statistically significant.", "says it is"
        else:
            yield "false significance", n, base + " This was statistically significant.", "says it is not"
            yield "claims no difference", n, base + " There was no difference between the groups.", "no difference"
        yield "p-value left out", n, base.replace(f" ({{o{n}_stats}})", ""), "left out"
