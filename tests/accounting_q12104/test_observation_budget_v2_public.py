"""Budget extension through actual public routes, not a long economic campaign."""
from copy import deepcopy
from dataclasses import asdict, replace
import gc
import hashlib
import importlib
import os
from pathlib import Path
import pickle
from types import SimpleNamespace

import numpy as np
import pytest

from quantbt.core.financial_observations import FinancialObservationPlan, FinancialObservationPlanV2
from quantbt.core.financial_replay import FinancialCurrency, FinancialOperation, run_financial_replay
from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from test_public_observation_history import request, endpoint


def upgraded(value, **changes):
    return replace(value, observation_plan=FinancialObservationPlanV2(
        **{**{k: v for k, v in asdict(value.observation_plan).items() if k != "schema_version"},
           **changes}))


def same_history(a, b):
    assert a.complete is b.complete and a.schema_version == b.schema_version == 1
    assert a.issues == b.issues and a.buffers.keys() == b.buffers.keys()
    for name in a.buffers:
        np.testing.assert_array_equal(a.buffers[name], b.buffers[name], err_msg=name)


@pytest.mark.parametrize("level", ["score", "compact", "audit"])
@pytest.mark.parametrize("transport", ["legacy", "envelope", "mapping"])
def test_v2_public_retention_transport_accounting_and_clocks_match_v1(level, transport):
    value = request(level)
    baseline = endpoint(level).simulate(financial_request=value)
    candidate = upgraded(value)
    if transport != "legacy":
        candidate = FinancialExecutionRequestV1(financial=candidate)
        assert "financial_observation_budget_v2" in candidate.handshake.required_capabilities
        if transport == "mapping":
            candidate = dict(schema_version=1, financial=candidate.financial,
                             handshake=asdict(candidate.handshake))
    result = endpoint(level).simulate(financial_request=candidate)
    assert result.nav == baseline.nav == 1192
    assert result.native.posting_count == baseline.native.posting_count
    for name in ("balance_counts", "position_lots", "position_basis"):
        np.testing.assert_array_equal(getattr(result.native, name), getattr(baseline.native, name))
    same_history(result.observation_history, baseline.observation_history)


def test_native_budget_descriptor_and_direct_ffi_reject_invalid_plans_before_account():
    import _quantbt_native as native
    extension = importlib.import_module("_quantbt_native._quantbt_native")
    if root := os.environ.get("Q121_OBSERVATION_V2_NATIVE_ROOT"):
        assert Path(extension.__file__).resolve().is_relative_to(Path(root).resolve())
        assert hashlib.sha256(Path(extension.__file__).read_bytes()).hexdigest() == os.environ["QUANTBT_REPAIR_NATIVE_SHA256"]
    assert native.FINANCIAL_OBSERVATION_SCHEMA_VERSION == 1
    assert native.FINANCIAL_OBSERVATION_BUDGET_SCHEMA_VERSION == 2
    assert "financial_observation_budget_v2" in native.q121_boundary_descriptor()["required_capabilities"]
    for fields in (dict(schema_version=3), dict(maximum_snapshots=200001),
                   dict(maximum_cells=2000001), dict(maximum_cells=0),
                   dict(maximum_cells=True), dict(maximum_snapshots=True)):
        valid = upgraded(request()).observation_plan
        unsafe = SimpleNamespace(**{**asdict(valid), **fields})
        with pytest.raises((ValueError, TypeError)) as caught:
            native.run_financial_account_v1(replace(request(), observation_plan=unsafe))
        assert not hasattr(caught.value, "quantbt_financial_partial")


def test_public_exact_maximum_snapshots_and_large_output_lifetime():
    # Only the output collector is stressed; no search or financial operation.
    base = replace(request("score"), operations=(), carry_bundle=None,
                   opening_positions=(), as_of=200000)
    # 1 balance + 0 positions + 1 account + 7 FX slots + 1 mark = 10 cells/row.
    # Both approved maxima are reached exactly, including absent activity.
    fx = (replace(base.fx[0], maximum_age_ns=200000),) * 7
    base = replace(base, currencies=base.currencies * 7, fx=fx)
    plan = FinancialObservationPlanV2(opening_at=0, grid_times=tuple(range(1, 199999)),
                                    capture_events=False)
    result = endpoint("score").simulate(financial_request=replace(base, observation_plan=plan))
    history = result.observation_history
    assert len(history.buffers["nav"]) == 200000 and history.complete
    assert history.buffers["nav"].min() == history.buffers["nav"].max() == 1000
    assert history.buffers["clocks"][-1, 0] == 200000
    del result
    gc.collect()
    assert history.buffers["nav"][-1] == 1000
    with pytest.raises(ValueError):
        history.buffers["nav"].setflags(write=True)
    with pytest.raises(ValueError, match="maximum_snapshots"):
        FinancialObservationPlan(opening_at=0, maximum_snapshots=200000)


def test_cell_budget_exhaustion_retains_committed_facts_and_other_owner_is_clean():
    value = replace(request(), carry_bundle=None)
    # Five conceptual cells per row; opening and the capital pair exhaust 15.
    value = upgraded(value, grid_times=(), maximum_cells=15)
    with pytest.raises(ValueError, match="CommittedOutputIncomplete") as caught:
        run_financial_replay(value)
    partial = caught.value.quantbt_financial_partial
    assert not partial.observation_history.complete
    assert partial.last_committed_operation == 2
    np.testing.assert_array_equal(partial.balance_counts, [1200, 0, 0, 0, 3, 0, 0])
    fresh = endpoint("audit").simulate(financial_request=upgraded(request()))
    assert fresh.nav == 1192 and fresh.observation_history.complete
    for copied in (deepcopy(fresh.observation_history), pickle.loads(pickle.dumps(fresh.observation_history))):
        same_history(copied, fresh.observation_history)
        with pytest.raises(ValueError):
            copied.buffers["nav"].setflags(write=True)


def test_future_mutation_v2_keeps_prior_observations_and_is_not_v1_fallback():
    value = upgraded(request())
    last = value.carry_bundle.events[-1]
    changed = replace(value, carry_bundle=replace(value.carry_bundle,
        events=value.carry_bundle.events[:-1] + (replace(last, reference="130"),)))
    a = endpoint("audit").simulate(financial_request=value).observation_history
    b = endpoint("audit").simulate(financial_request=changed).observation_history
    prefix = a.buffers["clocks"][:, 0] < 20
    np.testing.assert_array_equal(a.buffers["nav"][prefix], b.buffers["nav"][prefix])
    assert a.buffers["nav"][-1] != b.buffers["nav"][-1]


@pytest.mark.parametrize("level", ["score", "compact", "audit"])
def test_v2_funding_fees_fill_and_opening_debt_have_literal_v1_accounting(level):
    # Supplied facts, not a dynamic credit/campaign-policy qualification.
    # NAV = 1100 cash - 100 principal + .3 funding - .001 fee - .01 interest.
    events = (
        CarryEvent(1000, "funding_entitlement", (0, 0, -10), 10, 10, 7, 1, reference="100"),
        CarryEvent(1001, "funding_payment", (1000,), 20, 20, 7, 2, rate="0.001"),
    )
    fill = FinancialOperation(1, 1, "position_fill", (0, 0, 2), 12, 12,
                              price="100", fees=((0, 1000, 1000),))
    interest = FinancialOperation(2, 2, "accrue_interest", (0, 0, 10000), 25, 25)
    value = replace(request(level), currencies=(FinancialCurrency("0.000001", principal_limit=1_000_000_000),),
        opening_balances=((0, 0, (1_100_000_000, 0, 0, 100_000_000, 0, 0, 0)),),
        opening_positions=((0, 0, -3, 100., 0),), operations=(fill, interest),
        carry_bundle=CarryBundle(events), observation_plan=FinancialObservationPlan(
            opening_at=0, grid_times=(0, 10, 12, 20, 25, 30)))
    baseline = endpoint(level).simulate(financial_request=value)
    result = endpoint(level).simulate(financial_request=upgraded(value))
    assert result.nav == baseline.nav == pytest.approx(1000.289, abs=1e-10)
    np.testing.assert_array_equal(result.native.balance_counts,
        [1_100_299_000, 0, 0, 100_000_000, 10000, 0, 0])
    np.testing.assert_array_equal(result.native.position_lots, [-1])
    for name in ("balance_counts", "position_lots", "position_basis", "carry_trace", "posting_metadata", "posting_counts"):
        np.testing.assert_array_equal(getattr(result.native, name), getattr(baseline.native, name))
    same_history(result.observation_history, baseline.observation_history)
