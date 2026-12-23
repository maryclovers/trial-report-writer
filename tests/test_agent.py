import copy
import json

import pytest

from agent.checker import check_sentence
from agent.facts import load_trial, percent
from agent.loop import MAX_TRIES, run, sign
from agent.report import as_text, read_back, sections
from agent.writer import Draft, TemplateWriter

SPRINT = "data/NCT01206062.json"


@pytest.fixture
def trial():
    return load_trial(SPRINT)


class ScriptedWriter:
    """plays back a bad first draft, then does as it is told (or refuses to learn)."""

    def __init__(self, learns):
        self.learns, self.feedback = learns, []

    def write(self, trial, feedback):
        self.feedback.append(feedback)
        draft = TemplateWriter().write(trial, feedback)
        if not (self.learns and feedback):
            draft.sentences[0].text = "{arm_a} prevented events in 243 participants."
        return draft


def test_numbers_come_out_right(trial):
    assert trial.facts["o1_a_result"].text == "243 of 4,678 participants (5.2%)"
    assert trial.facts["o1_stats"].text == "hazard ratio 0.75, 95% CI 0.64 to 0.89, p < 0.001"


def test_percent_rounds_like_a_stats_table():
    assert percent(21, 400) == "5.3%"   # exactly 5.25


def test_a_typed_number_is_refused_even_when_it_is_correct(trial):
    problems = check_sentence(1, "The result was 243 in the {arm_a} group.", trial)
    assert any("typed in by hand" in p for p in problems)


def test_the_writer_gets_the_reasons_and_fixes_the_draft(trial):
    writer = ScriptedWriter(learns=True)
    result = run(trial, writer)
    assert result["status"] == "ready_for_review"
    assert len(result["history"]) == 2
    assert any("typed in by hand" in line for line in writer.feedback[1])


def test_a_writer_that_never_learns_is_stopped_and_cannot_be_signed(trial):
    result = run(trial, ScriptedWriter(learns=False))
    assert len(result["history"]) == MAX_TRIES
    assert result["status"] == "needs_work"
    assert 1 in result["gaps"]
    with pytest.raises(ValueError):
        sign(result, "text", "Clovers")


def test_an_empty_draft_is_not_a_clean_draft(trial):
    class Silent:
        def write(self, trial, feedback):
            return Draft(sentences=[])
    assert run(trial, Silent())["status"] == "needs_work"


def test_read_back_stops_if_the_record_and_the_text_disagree(trial):
    record = json.load(open(SPRINT))
    result = run(trial, TemplateWriter())
    parts = [s for _, ss in sections(result, trial) for s in ss]
    assert sum(read_back(p, record) for p in parts) == 50
    changed = copy.deepcopy(record)
    m = changed["resultsSection"]["outcomeMeasuresModule"]["outcomeMeasures"][0]
    m["classes"][0]["categories"][0]["measurements"][0]["value"] = "244"
    with pytest.raises(ValueError):
        for p in parts:
            read_back(p, changed)


def test_a_signature_needs_a_name_and_fits_one_text_only(trial):
    result = run(trial, TemplateWriter())
    text = as_text(result, trial)
    with pytest.raises(ValueError):
        sign(result, text, "  ")
    assert sign(result, text, "Clovers")["fingerprint"] != sign(result, text + ".", "Clovers")["fingerprint"]
