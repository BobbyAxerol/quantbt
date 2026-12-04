"""Exact sampler replay over original native financial scores, not WFO restore."""
from dataclasses import replace
from hashlib import sha256

import numpy as np
import pandas as pd
import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.financial_replay import FinancialOperation
from quantbt.core.financial_wfo import FinancialWfoExecutionV1
from quantbt.financial_wfo import FinancialWfoWindowV1
from quantbt.optimization import SamplerConfig
from quantbt.optimization.continuation import ExactStudySession
from quantbt.wfo_execution import execute_window
from tests.meta_selection.test_c04_continuation import BINDING, RECIPES, config

from .test_public_runtime import DAY, HOUR, build, provider


@pytest.mark.parametrize("recipe", RECIPES)
def test_native_currency_sampler_continuation_preserves_scores_rng_and_winner(recipe, monkeypatch):
    index = pd.date_range("2021-01-01T01:00Z", periods=7*24, freq="h")
    ranges = {"weight": {"kind":"float", "low":.2, "high":.8},
              "offset": {"kind":"integer", "low":0, "high":4}}
    cfg = replace(config(recipe), ranges=ranges, sampler_config=SamplerConfig(name=recipe),
        duplicate_policy="allow")
    binding = {**BINDING, "market":"literal-native-operation-fixture-v1",
        "calendar":sha256(index.asi8.tobytes()).hexdigest(),
        "accounting":"native-currency-daily-exact-twr-v1"}
    financial_calls = 0

    def prepare(value):
        request = build(value).request
        operations = []
        for policy in value.policies:
            for at in policy.period.daily_grid:
                params = policy.params
                amount = (3, -2, 4, -1, 2)[(at//DAY+params["offset"]) % 5]
                count = int(round(abs(amount)*100*params["weight"]))
                operations.append(FinancialOperation(len(operations)+1, len(operations)+1,
                    "accrue_receivable" if amount > 0 else "accrue_interest",
                    (0, 0, count), at-HOUR, at-HOUR))
        return FinancialWfoExecutionV1(request=replace(request, operations=tuple(operations)))

    owner = replace(provider(), provider_id="financial-sampler-continuation-fixture-v1", build=prepare)
    execution = QuantBTEndpoint.event_driven(input_mode="orders", profile="optimize", backend="rust",
        accounting_backend="native_currency_v1")

    def evaluate(params):
        nonlocal financial_calls
        financial_calls += 1
        window = FinancialWfoWindowV1(route="event_driven", index=index, provider=owner,
            params=params, source_signature="f"*64, interval_ns=HOUR)
        result = execute_window(execution.config, None, window)
        assert result.score.status.value == "VALID"
        return result.score.raw_sharpe, result

    def advance(session, count):
        for _ in range(count):
            proposal = session.ask()
            value, _ = evaluate(proposal.effective)
            session.tell(proposal.number, value)

    full, partial = (ExactStudySession(cfg, binding=binding) for _ in range(2))
    advance(full, 24)
    advance(partial, 13)
    encoded, fingerprint = partial.dumps()
    before = financial_calls
    with monkeypatch.context() as patch:
        patch.setattr("quantbt.backends.financial_wfo_scorer.execute_window",
            lambda *a, **k: pytest.fail("sampler restore replayed native finance"))
        patch.setattr(QuantBTEndpoint, "simulate",
            lambda *a, **k: pytest.fail("sampler restore replayed endpoint finance"))
        resumed = ExactStudySession.loads(encoded, config=cfg, binding=binding,
            expected_digest=fingerprint)
    assert financial_calls == before
    advance(resumed, 11)
    assert financial_calls == 48
    assert resumed.witness() == full.witness()
    assert resumed.dumps() == full.dumps()
    _, actual = evaluate(resumed.best_trial.user_attrs["qms_effective"])
    _, expected = evaluate(full.best_trial.user_attrs["qms_effective"])
    for field in ("balance_keys", "balance_counts", "position_lots", "position_basis"):
        np.testing.assert_array_equal(getattr(actual.native, field), getattr(expected.native, field))
    for field in ("nav", "returns", "unit_nav", "end_times_ns", "valid"):
        np.testing.assert_array_equal(getattr(actual.score, field), getattr(expected.score, field))
    assert actual.full_report() == expected.full_report()
