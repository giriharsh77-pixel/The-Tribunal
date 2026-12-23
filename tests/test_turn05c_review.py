"""Review coverage contracts and scripted repairs, not measurements of model quality."""
import json
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from tribunal import llm, prompts
from tribunal.demo import CURATED_ADVOCATES, CuratedDemoClient
from tribunal.validate import validate_advocate


def test_reviewer_checks_each_field_before_returning_all_findings():
    policy = prompts.PACK_REVIEW_SYSTEM
    for field in ("position", "argument", "strongest_against.statement", "strongest_against.answer",
                  "doubt", "closing", "admissions", "open_questions", "verdict", "main_principle",
                  "reasons", "strongest_objection.objection", "strongest_objection.answer",
                  "questions", "limits_application"):
        assert field in policy
    assert "all findings together" in policy


def test_military_danger_admission_is_inferred():
    admissions = CURATED_ADVOCATES["daenerys"]["admissions"]
    danger, = [entry for entry in admissions if "dangerous to oppose" in entry["admission"]]
    assert danger["basis"] == danger["evidence_class"] == "inference"
    assert danger["facts"] == ["F1"]
    assert not danger["independent_evidence"]


def test_profile_only_basis_cannot_borrow_fact_ids():
    draft = dict(CURATED_ADVOCATES["jon"], admissions=[
        {"admission": "She was unarmed.", "basis": "role_profile_instruction", "facts": ["F6"]},
    ])
    assert validate_advocate(draft)[0]
    draft["admissions"][0]["facts"] = []
    assert not validate_advocate(draft)[0]


class DelayedFindings(CuratedDemoClient):
    """Stage findings about the SAME original draft over four reviews."""
    rounds = [
        {"/position": ("Fear drove Jon.", "F5", "Tyrion warned Jon."),
         "/closing": ("Jon tested no alternatives.", "F6", "There was no trial.")},
        {"/argument/2/point": ("His oath proves deceit.", "F7", "I judge the act a betrayal.")},
        {"/admissions/4/basis": ("agreed_fact", "F1", "inference")},
        {"/doubt": ("Jon knew every alternative would fail.", "F5", "What if further talks failed?")},
    ]

    def __init__(self):
        self.drafts = []

    def complete(self, system, user, temperature=None):
        if system == prompts.PACK_REVIEW_SYSTEM:
            payload = json.loads(user)
            if "You are Daenerys Targaryen" in payload["assignment"]:
                index = len(self.drafts)
                self.drafts.append(payload["draft"])
                findings = self.rounds[index] if index < len(self.rounds) else {}
                return json.dumps({"role": [], "required_output": [], "evidence": [
                    f"{path} | {claim} | {fact} | unsupported attribution | qualify or reclassify"
                    for path, (claim, fact, _) in findings.items()
                ]})
        if "You are Daenerys Targaryen" in system:
            if self.drafts:
                return json.dumps({path: replacement for path, (_, _, replacement)
                                   in self.rounds[len(self.drafts) - 1].items()})
            draft = json.loads(super().complete(system, user, temperature))
            draft.update(position="Fear drove Jon.", closing="Jon tested no alternatives.",
                         doubt="Jon knew every alternative would fail.")
            draft["argument"][2]["point"] = "His oath proves deceit."
            draft["admissions"][4]["basis"] = "agreed_fact"
            return json.dumps(draft)
        return super().complete(system, user, temperature)


@pytest.mark.parametrize("limit", [2, 4])
def test_courtroom_respects_retry_setting_and_reviews_full_repairs(monkeypatch, limit):
    client = DelayedFindings()
    monkeypatch.setattr(llm, "make_client", lambda *args, **kwargs: client)
    monkeypatch.setenv("TRIBUNAL_MAX_RETRIES", str(limit))
    app = Path(__file__).resolve().parents[1] / "streamlit_app.py"
    at = AppTest.from_file(str(app), default_timeout=30).run()
    at.radio(key="nav").set_value("Live Courtroom").run()
    at.button(key="run_mock").click().run()
    assert not at.exception
    assert len(client.drafts) == limit + 1
    original, revised = client.drafts[:2]
    assert revised == dict(original, position="Tyrion warned Jon.", closing="There was no trial.")
    assert revised["argument"][2]["point"] == "His oath proves deceit."
    if limit == 2:
        assert at.session_state["trial_status"] == "failed"
        assert at.session_state["result"] is None
    else:
        result = at.session_state["result"]
        assert set(result["judges"]) == {"kant", "mill", "arendt"}
        record = result["advocates"]["daenerys"]
        assert record["output"] == client.drafts[-1]
        expected = [dict(entry) for entry in original["admissions"]]
        expected[4]["basis"] = "inference"
        assert len(expected) == 5
        assert record["output"]["admissions"] == expected
