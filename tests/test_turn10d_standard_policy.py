from tribunal.pipeline import run_case


def test_standard_policy_is_explicitly_supported():
    import inspect
    assert "review_policy" in inspect.signature(run_case).parameters
