"""Scripted assignment reviews; these fixtures do not measure model judgment."""
import json

import pytest

from tribunal.llm import MockClient
from tribunal.pipeline import PipelineError, run_advocate, run_case


PATH = "/argument/0/point"
CASES = [
    ("Jon decided death was the only remedy.", "F6", "Jon killed her without warning."),
    ("Jon gained power.", "F7", "Jon held a competing claim he said he did not want to use."),
    ("F6 proves deceit.", "F6", "Moral judgment: I regard striking without warning as betrayal."),
    ("Jon tested no alternative.", "F5", "Jon asked for mercy before he killed her."),
    ("Jon feared for his family.", "F5", "Inference from Tyrion's warning: Jon may have felt fear."),
]


class RepairClient(MockClient):
    def __init__(self, case, replies):
        self.bad, self.fact, self.good = case
        self.replies = iter(replies)
        self.reviewed = []
        self.requests = []

    def complete(self, system, user, temperature=None):
        if "Review a single draft" in system:
            assignment = json.loads(user)
            self.reviewed.append(assignment)
            claim = assignment["draft"]["argument"][0]["point"]
            findings = [] if claim == self.good else [
                f"{PATH} | {claim} | {self.fact} | unsupported attribution | narrow or label"
            ]
            return json.dumps({"evidence": findings, "role": [], "required_output": []})
        self.requests.append(user)
        if len(self.requests) > 1:
            return json.dumps(next(self.replies))
        draft = json.loads(super().complete(system, user, temperature))
        draft["argument"][0] = {"point": self.bad, "facts": [self.fact]}
        draft["admissions"] = [{"admission": "My loyalty biases me.", "basis":
                               "role_profile_instruction", "facts": []}]
        return json.dumps(draft)


@pytest.mark.parametrize("case", CASES)
def test_only_rejected_leaf_changes_and_full_draft_reviewed(case):
    client = RepairClient(case, [{PATH: case[2]}])
    result = run_advocate(client, "grey_worm", max_retries=1)
    assert result["ok"]
    first, second = client.reviewed
    assert first["input"] == second["input"]
    assert first["assignment"] == second["assignment"]
    assert first["draft"]["argument"][0]["point"] == case[0]
    first["draft"]["argument"][0]["point"] = case[2]
    assert first["draft"] == second["draft"] == result["output"]


def test_invalid_repair_retains_base_feedback_and_revalidates():
    case = CASES[0]
    client = RepairClient(case, [{PATH: ""}, {PATH: case[2]}])
    result = run_advocate(client, "daenerys")
    assert result["ok"]
    assert "unsupported attribution" in client.requests[2]
    assert result["attempts"][1]["errors"]
    assert "pack_review" not in result["attempts"][1]
    assert len(client.reviewed) == 2


def test_failing_repair_stops_before_judges(tmp_path):
    case = CASES[0]

    class OneRejected(MockClient):
        def complete(self, system, user, temperature=None):
            if "You are Daenerys Targaryen" in system or (
                "Review a single draft" in system and
                "You are Daenerys Targaryen" in json.loads(user)["assignment"]
            ):
                return client.complete(system, user, temperature)
            return super().complete(system, user, temperature)

    client = RepairClient(case, [{PATH: case[0]}])
    with pytest.raises(PipelineError, match="daenerys"):
        run_case(OneRejected(), MockClient(), tmp_path, max_retries=1)
    assert len(client.reviewed) == 2
    assert not any((tmp_path / name).exists() for name in ("judges", "results.json", "report.md"))


def test_repair_scope_cannot_expand_after_malformed_patch():
    case = CASES[2]
    client = RepairClient(case, [{PATH: case[2], "/closing": "Replace this too."},
                                 {PATH: case[2]}])
    result = run_advocate(client, "grey_worm")
    assert result["ok"]
    assert result["output"]["closing"] == client.reviewed[0]["draft"]["closing"]
    assert client.reviewed[-1]["draft"] == result["output"]
    assert len(client.reviewed) == 2


def test_unmapped_review_cannot_be_satisfied_by_dropping_admissions():
    class LegacyFinding(MockClient):
        def complete(self, system, user, temperature=None):
            if "Review a single draft" in system:
                draft = json.loads(user)["draft"]
                findings = ["Revisit evidence throughout."] if "admissions" in draft else []
                return json.dumps({"role": findings, "required_output": [], "evidence": []})
            draft = json.loads(super().complete(system, user, temperature))
            if "YOUR PREVIOUS DRAFT" not in user:
                draft["admissions"] = [{"admission": "I acted.", "facts": ["F3"]}]
            return json.dumps(draft)

    result = run_advocate(LegacyFinding(), "grey_worm", max_retries=1)
    assert not result["ok"]
    assert result["attempts"][-1]["retry_status"] == "exhausted"
    assert "pack_review" not in result["attempts"][-1]
