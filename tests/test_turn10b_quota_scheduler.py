from types import SimpleNamespace

import pytest

from tribunal.public_free import PublicQuota, PublicTrial, PublicError


def test_window_waits_with_injected_clock_and_sleeper():
    quota = PublicQuota()
    now = [100.0]
    trial = PublicTrial.__new__(PublicTrial)
    trial.deadline, trial.used = 200.0, 0
    trial.settings = SimpleNamespace(limits=SimpleNamespace(max_model_calls=24))
    quota.active = trial
    quota.requests.extend([100.0] * 15)
    waits = []

    def clock():
        return now[0]

    def sleep(seconds):
        waits.append(seconds)
        now[0] += seconds

    quota.reserve(SimpleNamespace(trial=trial), clock=clock, wait=sleep)
    assert waits == [60.0]
    assert len(quota.requests) == 1
    assert trial.used == 1


def test_budget_is_checked_before_waiting():
    quota = PublicQuota()
    trial = PublicTrial.__new__(PublicTrial)
    trial.deadline, trial.used = 200.0, 24
    trial.settings = SimpleNamespace(limits=SimpleNamespace(max_model_calls=24))
    quota.active = trial
    quota.requests.extend([100.0] * 15)
    with pytest.raises(PublicError) as exc:
        quota.reserve(SimpleNamespace(trial=trial), clock=lambda: 100.0,
                      wait=lambda _: pytest.fail("must not wait"))
    assert exc.value.category == "call_limit_exceeded"
