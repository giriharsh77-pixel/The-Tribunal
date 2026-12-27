from tribunal.pipeline import run_case
from tribunal.pipeline import call_with_validation
from tribunal.llm import MockClient


def test_standard_policy_is_explicitly_supported():
    import inspect
    assert "review_policy" in inspect.signature(run_case).parameters


def test_standard_retry_includes_previous_draft_and_errors():
    class Client(MockClient):
        def __init__(self):
            super().__init__()
            self.users = []
        def complete(self, system, user, temperature=None):
            self.users.append(user)
            return '{"value":"UNIQUE_DRAFT_829"}' if len(self.users) == 1 else '{"value":"fixed"}'

    client = Client()
    result = call_with_validation(client, "s", "u", lambda obj: (
        ([] if obj.get("value") == "fixed" else ["invalid value"]), []
    ), max_retries=1, review_pack=False, stage="advocate")
    assert result["ok"]
    assert "UNIQUE_DRAFT_829" in client.users[1]
    assert "invalid value" in client.users[1]
