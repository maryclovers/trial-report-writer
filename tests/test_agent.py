import copy
import json
from types import SimpleNamespace

import pytest

from agent.checker import check_sentence
from agent.facts import load_trial, percent, split_p
from agent.loop import MAX_TRIES, run, sign, signature_fits
from agent.report import as_html, as_text, read_back, sections
from agent.writer import Draft, GeminiWriter, LocalWriter, Sentence, TemplateWriter
from eval.run_eval import score

SPRINT, TOPCAT = "data/NCT01206062.json", "data/NCT00094302.json"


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


# everything below broke in review before it was fixed. see REVIEW.md

def changed(tmp_path, change):
    """SPRINT with one thing altered, to see what the agent does with an awkward record."""
    record = json.load(open(SPRINT))
    change(record["resultsSection"]["outcomeMeasuresModule"]["outcomeMeasures"])
    file = tmp_path / "trial.json"
    file.write_text(json.dumps(record))
    return load_trial(file)


def rows(m):
    return m["classes"][0]["categories"][0]["measurements"]


@pytest.mark.parametrize("shuffle", [
    lambda ms: rows(ms[1]).reverse(),
    lambda ms: ms[1]["groups"].reverse(),
    lambda ms: ms[1]["denoms"][0]["counts"].reverse(),
])
def test_groups_are_never_swapped_when_the_record_changes_order(tmp_path, shuffle):
    facts = changed(tmp_path, shuffle).facts
    assert facts["o2_a_result"].text == "155 of 4,678 participants (3.3%)"
    assert facts["o2_b_result"].text == "210 of 4,683 participants (4.5%)"


def flip_ids(ms):
    """same trial, but outcome 2 calls the intensive group OG001."""
    for g in ms[1]["groups"]:
        g["id"] = "OG001" if g["id"] == "OG000" else "OG000"


def test_group_names_decide_when_the_ids_change(tmp_path):
    assert changed(tmp_path, flip_ids).facts["o2_a_result"].text.startswith("210 of 4,683")


@pytest.mark.parametrize("change", [
    lambda ms: ms[1]["analyses"][0].pop("ciLowerLimit"),
    lambda ms: ms[1]["analyses"][0].pop("pValue"),
    lambda ms: ms[1]["analyses"][0].update(pValue="see text"),
    lambda ms: ms[1]["analyses"][0].update(nonInferiorityType="NON_INFERIORITY"),
    lambda ms: ms[1]["analyses"].append(dict(ms[1]["analyses"][0])),
    lambda ms: rows(ms[1])[0].update(value="NA"),
    lambda ms: ms[1]["groups"][0].update(title="Somebody else"),
    lambda ms: ms[1].update(paramType="NUMBER"),
])
def test_what_it_cannot_read_is_skipped_and_listed(tmp_path, change):
    trial = changed(tmp_path, change)
    assert 2 not in [o.number for o in trial.outcomes]
    assert "All-cause Mortality" in as_html(run(trial, TemplateWriter()), trial)


def test_a_skipped_primary_outcome_is_raised(tmp_path):
    trial = changed(tmp_path, lambda ms: ms[0]["analyses"][0].update(nonInferiorityType="NON_INFERIORITY"))
    assert any("primary outcome" in q for q in trial.questions)


@pytest.mark.parametrize("written, read", [
    ("<0.001", ("<", "0.001")), (".10", ("=", "0.10")), (">0.05", (">", "0.05")), ("p", None), ("5", None)])
def test_p_values_as_people_write_them(written, read):
    assert split_p(written) == read


@pytest.mark.parametrize("p, significant", [("0.049", True), ("0.05", False), ("<0.05", True), (">0.04", False)])
def test_the_line_at_five_percent(tmp_path, p, significant):
    assert changed(tmp_path, lambda ms: ms[1]["analyses"][0].update(pValue=p)).outcomes[1].significant is significant


@pytest.mark.parametrize("outcome, text", [
    (1, "The groups differed ({o1_stats})."),
    (1, "The groups did not differ."),
    (1, "The primary result was lower with {arm_b}."),
    (1, "The rate was statistically lower with {arm_b} ({o1_stats})."),
    (1, "The result was not higher with {arm_b} and the difference was statistically significant."),
    (14, "The difference was not in this analysis of the participants in the trial statistically significant."),
    (14, "The groups were similar ({o14_stats})."),
    (13, "Neither group had any events ({o13_stats})."),
    (14, "No participants in the {arm_a} group had events ({o14_stats})."),
    (1, "{arm_b} \u2193 \u00bd of events."),
    (1, "{arm_b} \u0444\u0430\u0432\u043e\u0440\u0438\u0442."),
    (1, " "),
])
def test_sneaky_sentences_are_refused(outcome, text):
    assert check_sentence(outcome, text, load_trial(TOPCAT))


def test_an_untested_result_is_not_compared(trial):
    assert check_sentence(4, "The result was higher in the {arm_a} group ({o4_a_result}).", trial)


def test_the_name_of_the_outcome_can_be_used():
    text = "All-cause mortality was {o5_a_result} with {arm_a} and {o5_b_result} with {arm_b} ({o5_stats})."
    assert check_sentence(5, text, load_trial(TOPCAT)) == []


def test_the_reviewer_sees_who_was_analysed_and_what_was_skipped():
    trial = load_trial(TOPCAT)
    result = run(trial, TemplateWriter())
    for page in (as_html(result, trial), as_text(result, trial)):
        assert "Intention to Treat" in page and "Potassium" in page and "log hazard ratio" in page


def test_an_edit_after_signing_shows(trial):
    result = run(trial, TemplateWriter())
    signed = sign(result, as_text(result, trial), "Clovers")
    assert signature_fits(signed)
    signed["text"] = signed["text"].replace("243", "242")
    assert not signature_fits(signed)


# these came from breaking the code on purpose and seeing which breaks no test noticed

@pytest.mark.parametrize("file", [SPRINT, TOPCAT])
def test_every_planted_mistake_is_caught_and_no_correct_sentence_is_refused(file):
    result = score(load_trial(file))
    assert result["slipped"] == [] and result["refused"] == []


def test_lower_is_refused_when_the_rates_are_equal():
    text = "The rate was lower in the {arm_b} group ({o10_b_result}) than in the {arm_a} group ({o10_a_result}) ({o10_stats})."
    assert any("wrong way" in p for p in check_sentence(10, text, load_trial(TOPCAT)))


def test_an_interval_and_p_value_that_disagree_are_raised(tmp_path):
    trial = changed(tmp_path, lambda ms: ms[1]["analyses"][0].update(pValue="0.30"))
    assert any("disagree" in q for q in trial.questions)


def test_an_extra_bad_sentence_blocks_the_signature(trial):
    class Chatty:
        def write(self, trial, feedback):
            draft = TemplateWriter().write(trial, feedback)
            draft.sentences.append(Sentence(outcome=1, text="This is a great result."))
            return draft
    result = run(trial, Chatty())
    assert result["gaps"] == {} and result["status"] == "needs_work"


def test_read_back_checks_signs_and_percentages(trial):
    record = json.load(open(SPRINT))
    parts = trial.facts["o1_stats"].parts
    record["resultsSection"]["outcomeMeasuresModule"]["outcomeMeasures"][0]["analyses"][0]["pValue"] = ">0.001"
    with pytest.raises(ValueError):
        read_back(parts, record)
    share = next(p for p in trial.facts["o1_a_result"].parts if p.sum)
    share.text = "5.3%"
    with pytest.raises(ValueError):
        read_back([share], record)


def test_no_answer_from_the_model_counts_as_an_empty_draft(trial):
    writer = GeminiWriter.__new__(GeminiWriter)   # skips the real client, so no key is needed
    writer.model = "test"
    reply = SimpleNamespace(parsed=None)
    writer.client = SimpleNamespace(models=SimpleNamespace(generate_content=lambda **k: reply))
    assert run(trial, writer)["status"] == "needs_work"


def test_two_results_that_print_the_same_are_never_called_lower():
    """the AI wrote "lower, 15.3%, than 15.3%" on a real trial, and every rule let it through."""
    trial = load_trial("eval/new_trials/NCT02525939.json")
    out = next(o for o in trial.outcomes if o.rates["a"] == o.rates["b"])
    n = out.number
    text = (f"The rate was lower in the {{arm_a}} group, {{o{n}_a_result}}, than in the {{arm_b}} group, "
            f"{{o{n}_b_result}} ({{o{n}_stats}}). The difference was not statistically significant.")
    assert any("points the wrong way" in p for p in check_sentence(n, text, trial))


class PretendLlama:
    """writes what it is told to, one answer after another."""

    def __init__(self, answers):
        self.answers, self.prompts = list(answers), []

    def create_chat_completion(self, messages, **settings):
        self.prompts.append(messages[-1]["content"])
        return {"choices": [{"message": {"content": self.answers.pop(0)}}]}


def test_the_model_never_sees_a_number_and_only_rewrites_what_was_refused(trial):
    good = [s.text for s in TemplateWriter().write(trial, []).sentences]
    llm = PretendLlama(["The drug saved lives."] + good[1:] + good[:1])
    result = run(trial, LocalWriter(llm))
    assert result["status"] == "ready_for_review"
    assert len(llm.prompts) == len(good) + 1   # everything once, then only the bad one again
    assert "argues or recommends" in llm.prompts[-1] or "not on the approved list" in llm.prompts[-1]
    figures = [p.value for f in trial.facts.values() for p in f.parts if getattr(p, "value", "")]
    assert not any(v in prompt.split("Notes")[0].split("Facts")[1] for v in figures if len(v) > 2 for prompt in llm.prompts)


@pytest.mark.parametrize("text, why", [
    ("The rate was similar in both groups ({o3_stats}).", "claims there is no difference"),
    ("{arm_b} had a lower rate than {arm_a} ({o1_stats}), and the difference was statistically significant.",
     "points the wrong way"),
    ("The rate was lower in {arm_a} and {arm_b} ({o1_stats}).", "about both groups at once"),
])
def test_what_the_open_model_got_past_me(trial, text, why):
    number = 3 if "o3" in text else 1
    assert any(why in p for p in check_sentence(number, text, trial))


def test_the_same_sentence_the_right_way_round_is_fine(trial):
    assert not check_sentence(1, "{arm_a} had a lower rate than {arm_b} ({o1_stats}).", trial)
