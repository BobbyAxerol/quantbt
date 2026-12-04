from dataclasses import replace
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from quantbt.core.financial_observations import FinancialObservationPlan
from quantbt.core.financial_replay import FinancialCurrency, FinancialPrice, FinancialReplayRequest
from quantbt.core.financial_wfo import (
    FinancialWfoBuildRequestV1, FinancialWfoExecutionV1, FinancialWfoPeriodV1,
    FinancialWfoPolicyV1, FinancialWfoProviderV1,
)
from quantbt.core.financial_wfo_economics import financial_wfo_economics_identity
from quantbt.financial_wfo import FinancialWfoWindowV1, stitch_financial_windows

HOUR, DAY = 3_600_000_000_000, 86_400_000_000_000


def period(opening=0, closing=2*DAY):
    return FinancialWfoPeriodV1(opening_at_ns=opening, closing_at_ns=closing,
        interval_ns=HOUR, first_action_at_ns=opening+HOUR)


def window(provider, start="2022-01-01T01:00Z", end="2022-01-03T00:00Z", signature="a"*64):
    return FinancialWfoWindowV1(route="event_driven", index=pd.date_range(start, end, freq="h"),
        provider=provider, params={"lookback": 24}, source_signature=signature, interval_ns=HOUR)


def builder(value):
    return FinancialWfoExecutionV1(request=FinancialReplayRequest(accounts=(0,),
        currencies=(FinancialCurrency("1"),), operations=(), as_of=value.period.closing_at_ns,
        reporting_currency=0, fx=(FinancialPrice(1., value.period.opening_at_ns, value.period.opening_at_ns),),
        opening_balances=((0, 0, (20000, 0, 0, 0, 0, 0, 0)),), retention=value.retention,
        observation_plan=FinancialObservationPlan(opening_at=value.period.opening_at_ns,
            grid_times=value.period.daily_grid)))


def provider_id():
    return financial_wfo_economics_identity(builder(SimpleNamespace(period=period(), retention="score")).request)


def test_period_grid_and_clock_rejection():
    p = period()
    assert p.daily_grid == (DAY, 2*DAY)
    for changes in ({"opening_at_ns":1}, {"closing_at_ns":DAY-1},
        {"first_action_at_ns":0}, {"first_action_at_ns":2*DAY}, {"interval_ns":True}):
        with pytest.raises(ValueError):
            replace(p, **changes)


def test_diagnostic_typed_request_no_execution_or_mutable_state():
    calls = []
    def prepare(value):
        calls.append(value)
        return builder(value)
    provider = FinancialWfoProviderV1(provider_id="public-ta-v1", economics_id=provider_id(), build=prepare)
    w = window(provider)
    run = w.prepare("score")
    assert calls[0].account_role == "independent_diagnostic"
    assert run.request.observation_plan.grid_times == w.period.daily_grid
    assert calls[0].policies[0].params == {"lookback":24}
    with pytest.raises(TypeError):
        calls[0].policies[0].params["lookback"] = 99
    with pytest.raises(ValueError):
        w.index.values.setflags(write=True)


def test_final_build_is_one_continuous_request_not_reset_equity_stitch():
    calls = []
    def prepare(value):
        calls.append(value)
        return builder(value)
    provider = FinancialWfoProviderV1(provider_id="public-carry-v1", economics_id=provider_id(), build=prepare)
    first = window(provider)
    second = window(provider, "2022-01-03T01:00Z", "2022-01-05T00:00Z", signature="b"*64)
    full = pd.date_range("2020-01-01T01:00Z", "2022-01-05T00:00Z", freq="h")
    out = stitch_financial_windows((first, second), full)
    run = out.prepare("audit")
    assert len(calls) == 1 and calls[0].account_role == "continuous_deployment"
    assert len(calls[0].policies) == 2
    assert run.request.observation_plan.opening_at == first.period.opening_at_ns
    assert run.request.as_of == second.period.closing_at_ns
    assert len(run.request.observation_plan.grid_times) == 4
    assert out.source_signature not in {first.source_signature, second.source_signature}


def test_nonconsecutive_or_different_owner_windows_cannot_be_stitched():
    provider = FinancialWfoProviderV1(provider_id="v1", economics_id=provider_id(), build=builder)
    first = window(provider)
    gap = window(provider, "2022-01-04T01:00Z", "2022-01-06T00:00Z")
    with pytest.raises(ValueError, match="continuous"):
        stitch_financial_windows((first, gap), pd.date_range(first.index[0], gap.index[-1], freq="h"))
    other = replace(provider, provider_id="different-v1")
    second = window(other, "2022-01-03T01:00Z", "2022-01-05T00:00Z")
    with pytest.raises(ValueError, match="shared"):
        stitch_financial_windows((first, second), pd.date_range(first.index[0], second.index[-1], freq="h"))


def test_provider_cannot_shift_score_horizon_or_return_account_results():
    w = window(FinancialWfoProviderV1(provider_id="v1", economics_id=provider_id(), build=builder))
    wrong = replace(w.provider, build=lambda value: FinancialWfoExecutionV1(
        request=replace(builder(value).request, as_of=value.period.closing_at_ns+HOUR)))
    with pytest.raises(ValueError, match="horizon"):
        replace(w, provider=wrong).prepare("score")
    with pytest.raises(TypeError, match="typed execution"):
        replace(w, provider=replace(w.provider, build=lambda value: np.zeros(10))).prepare("score")


def test_window_calendar_slice_cannot_import_outside_or_incomplete_days():
    provider = FinancialWfoProviderV1(provider_id="v1", economics_id=provider_id(), build=builder)
    w = window(provider)
    with pytest.raises(ValueError, match="authorized"):
        w.slice(pd.date_range("2021-01-01", periods=2, freq="h", tz="UTC"))
    with pytest.raises(ValueError, match="complete UTC"):
        w.slice(w.index[1:]).prepare("score")
    with pytest.raises(ValueError, match="missing"):
        replace(w, index=w.index.delete(10))


def test_account_role_never_claims_independent_diagnostics_are_final_carry():
    p = period()
    with pytest.raises(ValueError, match="exactly one"):
        FinancialWfoBuildRequestV1(period=period(closing=4*DAY),
            policies=(FinancialWfoPolicyV1(period=p, params={}),
                FinancialWfoPolicyV1(period=period(opening=2*DAY, closing=4*DAY), params={})),
            account_role="independent_diagnostic", source_signature="a"*64,
            economics_id="e"*64, retention="score")
