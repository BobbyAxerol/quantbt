"""Exercise the OMA SDK reporting contract against the native account owner."""

from dataclasses import replace
from hashlib import sha256

import numpy as np
import pytest

from quantbt import QuantBTEndpoint
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.contracts._shared import ContractError
from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_observations import FinancialObservationPlan
from quantbt.core.financial_replay import FinancialOperation
from quantbt.core.financial_stream_before import FinancialInputClockV2
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import OrderExecutionFee
from quantbt.metrics.reporting.drawdown import scan_ordered_mark_depth
from tests.accounting_q12104.test_oma_fixed_valuation import BASIS, MINUTE, audited, execute, marks_request
from tests.packages_q12111.test_package_cash_budget import (
    apply_budgets,
    budget,
    filled_package_lots,
    market_request,
    rejections,
)
from tests.packages_q12111.test_public_packages import balances, opportunity, run
from tests.q12116.test_physical_action_durable_receipts import _advance


@pytest.mark.parametrize("retention", ("score", "compact", "audit"))
def test_retention_keeps_paid_fees_rejection_and_original_package_population(retention):
    raw = market_request((15_000, 15_000, 10_000), (opportunity(0, 0, 1, 5, 2, 40_000),))
    bundle = raw.order_bundle
    fee = OrderExecutionFee(currency=0, basis="native_per_lot", rate="0", minimum_count=1)
    instrument = replace(bundle.instruments[0], taker_fees=(fee,))
    value = replace(raw, order_bundle=replace(bundle, instruments=(instrument,)), retention=retention)
    # Admission reserves the minimum fee per lot for possible split fills.
    limited = apply_budgets(value, budget(7, 75_000, (1, 2, 3)))
    before_fill = run(replace(limited, as_of=4))
    assert balances(before_fill)[(0, 0)][:2] == (25_000, 75_000)
    assert before_fill.summary()["orders"]["rejected_command_count"] == 1

    result = run(limited)

    # Two buys spend 30,000 and 20,000 quote units, plus one fee each.
    assert balances(result)[(0, 0)][:2] == (49_998, 0)
    assert balances(result)[(0, 1)][:2] == (25_000, 0)
    assert filled_package_lots(result) == {1: 15_000, 2: 0, 3: 10_000}
    summary = result.summary(include_completion=True)
    assert result.native.status == "COMPLETE"
    assert result.nav == pytest.approx(6.2498)
    assert summary["orders"]["original_fill_count"] == 2
    assert summary["orders"]["rejected_command_count"] == 1
    population = summary["completion_v1"]["packages"]
    assert population["status"] == "AVAILABLE"
    assert population["denominator"] == population["observed_entity_count"] == 3
    assert [(row["identity"]["package_id"], row["quantity_complete"])
            for row in population["rows"]] == [(1, True), (2, False), (3, True)]
    if retention == "audit":
        assert summary["orders"]["report_detail_status"] == "AVAILABLE"
        assert rejections(result) == {200_000: "PACKAGE_INTERNAL_CASH_LIMIT"}
        assert result.native.order_execution.report_fee_counts.tolist() == [1, 1]
    else:
        assert summary["orders"]["report_detail_status"] == "OMITTED_BY_RETENTION"
        assert result.native.order_execution.report_fee_counts is None


def test_minute_mark_history_retains_its_earlier_peak_after_cold_restore(monkeypatch):
    base = marks_request()
    marks = tuple(CarryEvent(i, "mark", (0, 10 * MINUTE), i * MINUTE, i * MINUTE, 71, i,
                             reference=str(price))
                  for i, price in enumerate((120, 108, 90, 110), start=1))
    full = replace(
        base, as_of=4 * MINUTE, carry_bundle=CarryBundle(marks),
        marks=(replace(base.marks[0], value=100.),),
        opening_balances=((0, 0, (100, 0, 0, 0, 0, 0, 0)),),
        opening_positions=((0, 0, 1, 100., 0),),
        observation_plan=FinancialObservationPlan(opening_at=0, maximum_snapshots=12),
    )
    prefix = replace(full, as_of=MINUTE, carry_bundle=CarryBundle(marks[:1]))
    root = FinancialExecutionRequestV1(financial=audited(prefix))
    suffix = FinancialExecutionRequestV1(financial=audited(full))
    schema = "oma.sdk.minute-mark-history.v1"
    with NativeFinancialStreamSessionV2(root) as stream:
        assert _advance(stream) == []
        unfinalized = stream.result()
        assert not hasattr(unfinalized, "_fixed_fact_observation_identity")
        history = unfinalized.observation_history
        assert not history.complete
        assert history.buffers["nav"].tolist() == [100., 120.]
        checkpoint = stream.checkpoint(caller_schema=schema, caller_state=b"sealed-first-minute")

    restored, caller = NativeFinancialStreamSessionV2.restore(
        root, checkpoint, expected_sha256=sha256(checkpoint).hexdigest(), caller_schema=schema,
    )
    with restored:
        assert caller == b"sealed-first-minute"
        restored.append(suffix, expected_generation=0)
        assert _advance(restored) == []
        resumed = restored.result(finalize=True)
    fresh = execute(suffix)
    with NativeFinancialStreamSessionV2(suffix) as stream:
        assert _advance(stream) == []
        one_shot = stream.result(finalize=True)
    assert all(value.observation_history.complete for value in (fresh, one_shot, resumed))
    expected_nav = [100., 120., 108., 90., 110., 110.]
    expected_clocks = [0, MINUTE, 2 * MINUTE, 3 * MINUTE, 4 * MINUTE, 4 * MINUTE]
    for result in (fresh, one_shot, resumed):
        observations = result.observation_history.buffers
        assert observations["nav"].tolist() == expected_nav
        assert observations["clocks"][:, 0].tolist() == expected_clocks
        assert scan_ordered_mark_depth(observations["clocks"][:, 0], observations["nav"]) == pytest.approx(.25)
        assert result.native.posting_count == 0
        assert result.native.position_lots.tolist() == [1]
    for field in ("clocks", "identities", "valid", "price_clocks", "price_revisions"):
        for result in (one_shot, resumed):
            np.testing.assert_array_equal(fresh.observation_history.buffers[field], result.observation_history.buffers[field])

    def deny_producer(*args, **kwargs):
        pytest.fail("fixed-fact valuation must use the existing native output")

    monkeypatch.setattr(QuantBTEndpoint, "simulate", deny_producer)
    monkeypatch.setattr(NativeFinancialStreamSessionV2, "advance_orders", deny_producer)
    args = dict(sample_times_ns=(), reporting=BASIS)
    static = fresh.fixed_fact_valuation(suffix, **args)
    whole = one_shot.fixed_fact_valuation((suffix,), **args)
    continued = resumed.fixed_fact_valuation((root, suffix), **args)
    assert hasattr(resumed, "_fixed_fact_observation_identity")
    for valuation in (static, whole, continued):
        assert valuation.status == "VALID" and valuation.capital_operation_count == 0
        assert valuation.economic_nav == tuple(expected_nav)
        assert valuation.unit_nav == pytest.approx(expected_nav)
        assert valuation.sampled_at_ns == tuple(expected_clocks)
        assert valuation.drawdown_depth == valuation.unit_drawdown_depth == pytest.approx(.25)
    assert len({valuation.execution_identity for valuation in (static, whole, continued)}) == 3
    assert replace(resumed).fixed_fact_valuation((root, suffix), **args) == continued

    with pytest.raises(ContractError, match="VALUATION_EXECUTION_BINDING_REQUIRED"):
        resumed.fixed_fact_valuation(suffix, **args)
    with pytest.raises(ContractError, match="VALUATION_STREAM_FINALIZATION_REQUIRED"):
        unfinalized.fixed_fact_valuation((root,), **args)
    for chain in ((suffix,), (suffix, root)):
        with pytest.raises(ContractError, match="VALUATION_STREAM_REQUEST_CHAIN_MISMATCH"):
            resumed.fixed_fact_valuation(chain, **args)
    with pytest.raises(ContractError, match="VALUATION_GRID_MISSING"):
        resumed.fixed_fact_valuation((root, suffix), **(args | {"sample_times_ns": (MINUTE,)}))


def test_finalized_stream_fixed_fact_preserves_pinned_grid_and_late_mark():
    base = marks_request(MINUTE - 1)
    start = replace(base, as_of=MINUTE, carry_bundle=CarryBundle(()),
                    marks=(replace(base.marks[0], value=100.),),
                    opening_balances=((0, 0, (1000, 0, 0, 0, 0, 0, 0)),),
                    opening_positions=((0, 0, 1, 100., 0),),
                    observation_plan=replace(base.observation_plan, grid_times=(MINUTE,)))
    late_mark = CarryEvent(11, "mark", (0, MINUTE), MINUTE, 2 * MINUTE, 91, 0, reference="90")
    end = replace(start, as_of=2 * MINUTE, carry_bundle=CarryBundle((late_mark,)))
    changed = replace(end, observation_plan=replace(end.observation_plan, grid_times=(MINUTE, 2 * MINUTE)))
    root, suffix = (FinancialExecutionRequestV1(financial=audited(request)) for request in (start, end))
    with NativeFinancialStreamSessionV2(root) as stream:
        assert _advance(stream) == []
        before = stream.state()
        with pytest.raises(ValueError, match="changed immutable observation/risk/audit/execution policy"):
            stream.append(FinancialExecutionRequestV1(financial=audited(changed)), expected_generation=0)
        assert stream.state() == before
        stream.append(suffix, expected_generation=0)
        assert _advance(stream) == []
        result = stream.result(finalize=True)

    valuation = result.fixed_fact_valuation((root, suffix), sample_times_ns=(MINUTE,), reporting=BASIS)
    assert valuation.sampled_at_ns == (0, MINUTE, 2 * MINUTE)
    assert valuation.economic_nav == (1000., None, 990.)
    assert valuation.status == "UNAVAILABLE" and valuation.drawdown_depth is None
    with pytest.raises(ContractError, match="VALUATION_GRID_MISSING"):
        result.fixed_fact_valuation((root, suffix), sample_times_ns=(MINUTE, 2 * MINUTE), reporting=BASIS)


def _capital_tape(operations, *, as_of):
    return replace(
        marks_request(), as_of=as_of, operations=operations, carry_bundle=CarryBundle(()),
        instruments=(), marks=(), opening_positions=(),
        opening_balances=((0, 0, (100, 0, 0, 0, 0, 0, 0)),),
        observation_plan=FinancialObservationPlan(opening_at=0, maximum_snapshots=12),
    )


@pytest.mark.parametrize("fee, raw_end, unit_end", [(0, 60., 100.), (6, 54., 90.)])
def test_finalized_one_shot_stream_fixed_fact_reconciles_root_capital(fee, raw_end, unit_end):
    fees = ((0, fee, 801),) if fee else ()
    withdrawal = FinancialOperation(1, 1, "capital", (0, -1, 0, 40), MINUTE, MINUTE, fees=fees)
    original = FinancialExecutionRequestV1(financial=audited(_capital_tape((withdrawal,), as_of=2 * MINUTE)))
    with NativeFinancialStreamSessionV2(original) as stream:
        assert _advance(stream) == []
        finalized = stream.result(finalize=True)

    valuation = finalized.fixed_fact_valuation((original,), sample_times_ns=(), reporting=BASIS)
    assert valuation.status == "VALID" and valuation.capital_operation_count == 1
    assert valuation.economic_nav == (100., 100., raw_end, raw_end)
    assert valuation.unit_nav == pytest.approx((100., 100., unit_end, unit_end))
    assert valuation.drawdown_depth == pytest.approx((100 - raw_end) / 100)
    assert valuation.unit_drawdown_depth == pytest.approx((100 - unit_end) / 100)


def test_fixed_fact_stream_capital_keeps_first_admission_identity_across_reorder_and_restore():
    withdrawal = FinancialOperation(1, 1, "capital", (0, -1, 0, 40), MINUTE, MINUTE, fees=((0, 6, 801),))
    deposit = FinancialOperation(2, 2, "capital", (-1, 0, 0, 36), 2 * MINUTE, 2 * MINUTE, fees=((0, 9, 802),))
    prefix = _capital_tape((withdrawal,), as_of=MINUTE)
    full = replace(prefix, as_of=3 * MINUTE, operations=(deposit, withdrawal))
    root, suffix = (FinancialExecutionRequestV1(financial=audited(raw)) for raw in (prefix, full))
    admitted = FinancialInputClockV2(operation_id=2, source_id=63, source_sequence=900)
    altered_root = FinancialInputClockV2(operation_id=1, source_id=63, source_sequence=899)
    caller_schema, caller_state = "oma.fixed-fact.capital.v2", b"first-admission-complete"
    with NativeFinancialStreamSessionV2(root) as stream:
        assert _advance(stream) == []
        checkpoint = stream.checkpoint(caller_schema=caller_schema, caller_state=caller_state)
        frontier = stream.state()
        omitted = FinancialExecutionRequestV1(financial=audited(replace(full, operations=(deposit,))))
        for candidate, clocks, reason in (
            (omitted, (admitted,), "removed or changed a prior financial fact"),
            (suffix, (altered_root, admitted), "changed a prior financial source clock"),
        ):
            with pytest.raises(ValueError, match=reason):
                stream.append(candidate, financial_clocks=clocks, expected_generation=0)
            assert stream.state() == frontier
        stream.append(suffix, financial_clocks=(admitted,), expected_generation=0)
        assert _advance(stream) == []
        warm = stream.result(finalize=True)

    restored, caller = NativeFinancialStreamSessionV2.restore(
        root, checkpoint, expected_sha256=sha256(checkpoint).hexdigest(), caller_schema=caller_schema,
    )
    with restored:
        assert caller == caller_state
        restored.append(suffix, financial_clocks=(admitted,), expected_generation=0)
        assert _advance(restored) == []
        cold = restored.result(finalize=True)

    args = dict(sample_times_ns=(), reporting=BASIS)
    static_original = FinancialExecutionRequestV1(
        financial=audited(replace(full, operations=(withdrawal, deposit))),
    )
    static = execute(static_original)
    observations = ((1, 0, 0), (1, 0, 0), (2, 63, 900), (2, 63, 900))
    clocks = ((MINUTE,) * 4, (MINUTE,) * 4, (2 * MINUTE,) * 4, (2 * MINUTE,) * 4)
    for result in (warm, cold):
        b = result.observation_history.buffers
        cash_boundaries = np.isin(b["kinds"], (2, 3))
        assert tuple(map(tuple, b["identities"][cash_boundaries])) == observations
        assert tuple(map(tuple, b["clocks"][cash_boundaries])) == clocks
        assert b["flow_counts"][cash_boundaries].tolist() == [0, 1, 1, 2]
    for valuation in (static.fixed_fact_valuation(static_original, **args),
                      warm.fixed_fact_valuation((root, suffix), **args),
                      cold.fixed_fact_valuation((root, suffix), **args)):
        assert valuation.status == "VALID" and valuation.capital_operation_count == 2
        assert valuation.economic_nav == (100., 100., 54., 54., 81., 81.)
        assert valuation.unit_nav == pytest.approx((100., 100., 90., 90., 81., 81.))
        assert valuation.drawdown_depth == pytest.approx(.46)
        assert valuation.unit_drawdown_depth == pytest.approx(.19)

    with pytest.raises(ContractError, match="VALUATION_STREAM_REQUEST_CHAIN_MISMATCH"):
        cold.fixed_fact_valuation((suffix, root), **args)
    with pytest.raises(ContractError, match="VALUATION_OBSERVATION_SOURCE_MISMATCH"):
        replace(cold, observation_history=static.observation_history).fixed_fact_valuation((root, suffix), **args)
