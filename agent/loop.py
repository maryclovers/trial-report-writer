"""the agent.

write -> check -> send the problems back -> write again, up to three times.
whatever still fails comes out of the draft and goes on a list for a person.
nothing is final until a person signs it.
"""
import hashlib
from datetime import datetime, timezone

from .checker import check_sentence, missing_results

MAX_TRIES = 3


def check_draft(draft, trial):
    """checks every sentence, then checks nothing was left out."""
    bad = {}
    for i, s in enumerate(draft.sentences):
        problems = check_sentence(s.outcome, s.text, trial)
        if problems:
            bad[i] = problems
    return bad, missing_results(draft.sentences, trial)


def run(trial, writer):
    feedback, history = [], []
    for attempt in range(1, MAX_TRIES + 1):
        draft = writer.write(trial, feedback)
        bad, missing = check_draft(draft, trial)
        history.append({
            "attempt": attempt,
            "sentences": len(draft.sentences),
            "refused": [{"outcome": draft.sentences[i].outcome, "text": draft.sentences[i].text, "why": why} for i, why in bad.items()],
            "missing": {str(n): why for n, why in missing.items()},
        })
        if not bad and not missing:
            break
        feedback = [f'- "{draft.sentences[i].text}": {"; ".join(why)}' for i, why in bad.items()]
        feedback += [f"- outcome {n}: {why}" for n, why in missing.items()]

    kept = [s for i, s in enumerate(draft.sentences) if i not in bad]
    # check again after taking sentences out, because that can leave a gap
    gaps = missing_results(kept, trial)
    return {
        "sentences": kept,
        "gaps": gaps,
        "history": history,
        "status": "needs_work" if gaps or bad else "ready_for_review",
    }


def fingerprint(text):
    return hashlib.sha256(text.encode()).hexdigest()


def signature_fits(signed):
    """has the text changed since it was signed? this shows edits. it does not prove who signed."""
    return fingerprint(signed["text"]) == signed["fingerprint"]


def sign(result, text, reviewer):
    """a person signs this exact text. change one letter and the fingerprint no longer fits."""
    if result["status"] != "ready_for_review":
        raise ValueError("this draft still has gaps, so it cannot be signed")
    if not reviewer.strip():
        raise ValueError("a signature needs a name")
    return {
        "reviewer": reviewer.strip(),
        "signed_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "fingerprint": fingerprint(text),
        "text": text,
    }
