"""Opt-in committed prices: compatibility, causal ownership and exact economics."""
from dataclasses import replace
from types import SimpleNamespace

import numpy as np
import pytest

from examples._q121_carry_inputs import make_request, AGE
from quantbt.core.financial_replay import native_financial_module, run_financial_replay
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.financial_wfo_economics import financial_wfo_economics_identity
from quantbt.core.order_risk_observations import OrderRiskObservationPlan
from quantbt.core.order_execution import OrderExecutionCommand, OrderExecutionScheduledCommand, OrderExecutionOpportunity
from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.metrics._financial_wfo_identity import request_identity

from .test_carry_exit_admission import native_exit_result, facts as exit_facts, policies as exit_policies
from .test_public_carry import facts, value, run as run_public_carry
from tools.q121_runtime.wfo163_carry_fill_oracle import position_fill, audit_actual_carry
from tools.q121_runtime.wfo163_risk_probe import original_calendar
from decimal import Decimal


def request():
    return make_request(facts(), value())


def test_fixed_proof_calendar_does_not_require_or_execute_a_financial_scorer():
    import pandas as pd
    index = pd.date_range("2020-01-01T01:00Z", "2024-05-01T00:00Z", freq="h")
    folds = original_calendar(index)
    assert len(folds) == 28
    assert folds[0].test_index[0] == pd.Timestamp("2022-01-01T01:00Z")
    assert folds[-1].test_index[-1] == pd.Timestamp("2024-05-01T00:00Z")


def test_schema_and_native_capability_are_explicit_on_component_and_envelope(monkeypatch):
    import _quantbt_native as native
    item = request()
    envelope = FinancialExecutionRequestV1(financial=item)
    assert "order_risk_observations_v1" in envelope.handshake.required_capabilities
    assert native.ORDER_RISK_OBSERVATION_SCHEMA_VERSION == 1
    assert native_financial_module(item) is native
    assert native_financial_module(envelope) is native
    monkeypatch.delattr(native, "ORDER_RISK_OBSERVATION_SCHEMA_VERSION")
    for v in (item, envelope):
        with pytest.raises(RuntimeError, match="order-risk observations"):
            native_financial_module(v)


@pytest.mark.parametrize("source", ["", "latest", "terminal_nav", 1, True])
def test_unknown_source_does_not_fallback(source):
    with pytest.raises(ValueError):
        OrderRiskObservationPlan(source=source)


def test_independent_position_oracle_handles_weighted_add_partial_close_and_flip():
    lots, basis, pnl = position_fill(0, Decimal(0), -2, Decimal(100))
    assert (lots, basis, pnl) == (-2, Decimal(100), 0)
    lots, basis, pnl = position_fill(lots, basis, -2, Decimal(120))
    assert (lots, basis, pnl) == (-4, Decimal(110), 0)
    lots, basis, pnl = position_fill(lots, basis, 1, Decimal(100))
    assert (lots, basis, pnl) == (-3, Decimal(110), 1_000_000)
    assert position_fill(lots, basis, 5, Decimal(100)) == (2, Decimal(100), 3_000_000)


def test_nominal_identity_binds_option_and_age_but_not_future_price_values():
    first = request()
    old = replace(first, order_bundle=replace(first.order_bundle, risk_observation_plan=None))
    assert financial_wfo_economics_identity(first) != financial_wfo_economics_identity(old)
    risk = first.order_bundle.initial_risk
    changed_risk = replace(risk, frame=replace(risk.frame,
        marks=tuple(replace(p, maximum_age_ns=AGE//2) for p in risk.frame.marks)))
    changed = replace(first, order_bundle=replace(first.order_bundle, initial_risk=changed_risk))
    assert financial_wfo_economics_identity(first) != financial_wfo_economics_identity(changed)
    different_price = replace(risk, frame=replace(risk.frame,
        marks=tuple(replace(p, value=p.value*2) for p in risk.frame.marks)))
    changed = replace(first, order_bundle=replace(first.order_bundle, initial_risk=different_price))
    assert financial_wfo_economics_identity(first) == financial_wfo_economics_identity(changed)
    assert request_identity(first) != request_identity(changed)


def test_missing_rules_scenarios_numeraire_and_tampered_schema_reject():
    item = request()
    orders = item.order_bundle
    with pytest.raises(ValueError, match="require initial_risk"):
        replace(orders, initial_risk=None)
    with pytest.raises(ValueError, match="bounded gross"):
        replace(orders, initial_risk=replace(orders.initial_risk, horizons=(item.as_of,)))
    risk = replace(orders.initial_risk, frame=replace(orders.initial_risk.frame, risk_currency=1))
    wrong = replace(item, order_bundle=replace(orders, initial_risk=risk))
    with pytest.raises(ValueError, match="numeraire"):
        native_financial_module(wrong)
    with pytest.raises(ValueError, match="numeraire"):
        run_financial_replay(wrong)
    bad = OrderRiskObservationPlan()
    object.__setattr__(bad, "schema_version", 2)
    item = replace(item, order_bundle=replace(orders, risk_observation_plan=bad))
    import _quantbt_native as native
    with pytest.raises(ValueError, match="schema/source"):
        native.run_financial_account_v1(item)


@pytest.mark.parametrize("missing,partial,fills,nav", [
    (None, False, 4, 19997.0012),
    ("spot", False, 4, 19996.40144),
    ("perpetual", False, 4, 19996.40144),
    (None, True, 6, 19996.52144),
])
@pytest.mark.parametrize("retention", ["score", "compact", "audit"])
def test_original_eight_hour_policy_now_exits_actual_residuals_with_exact_accounting(
        missing, partial, fills, nav, retention):
    result = native_exit_result(missing, partial, constant_risk=False,
                                observed_risk=True, retention=retention)
    assert result.native.order_execution.original_fill_count == fills
    assert result.nav == pytest.approx(nav, abs=1e-8, rel=0)
    assert result.native.position_lots.tolist() == [0]
    assert result.metadata["risk_observation_source"] == "committed_carry_prices_v1"
    if retention == "audit":
        source = exit_facts()
        if missing:
            source = replace(source, **{missing: tuple(row for row in getattr(source, missing)
                if row[0] != 5*86_400_000_000_000+3_600_000_000_000)})
        original = make_request(source, SimpleNamespace(period=exit_policies()[0].period,
            policies=exit_policies(), retention="audit"))
        oracle = audit_actual_carry(result, original, source)
        assert oracle["maximum_daily_nav_abs_error"] <= 1e-8
        assert oracle["terminal_nav"] == pytest.approx(nav, abs=1e-8, rel=0)


def test_future_mark_suffix_does_not_change_earlier_policy_accounting():
    source = facts()
    cutoff = 3*86_400_000_000_000
    changed = replace(source, perpetual=tuple((at, "150.00", "150.00") if at > cutoff else row
        for row in source.perpetual for at in (row[0],)))
    first, other = run_public_carry(source=source), run_public_carry(source=changed)
    mask = first.score.end_times_ns <= cutoff
    np.testing.assert_array_equal(first.score.nav[mask], other.score.nav[mask])
    assert np.any(first.score.nav[~mask] != other.score.nav[~mask])


@pytest.mark.parametrize("enabled,refresh,expected_fills", [
    (False, False, 0), (False, True, 0), (True, False, 0), (True, True, 1),
])
def test_fresh_admission_does_not_bypass_staleness_revalidation_at_later_fill(
        enabled, refresh, expected_fills):
    item = request()
    start = item.order_bundle.started_at
    hour = 3_600_000_000_000
    submitted, filled = start+hour, start+11*hour
    command = OrderExecutionCommand(command_id=200, action="place", order_id=200,
        task_id=200, revision_id=1, account=0, symbol=1, side=-1, style="limit",
        price_ticks=10000, tif="gtc", demand_unit="lots", demand_count=1,
        reduce_only=False, post_only=False)
    scheduled = OrderExecutionScheduledCommand(event_id=5000, source_id=50, source_sequence=1,
        economic_at=submitted, available_at=submitted, received_at=submitted, command=command)
    opportunity = OrderExecutionOpportunity(event_id=6000, source_id=60, source_sequence=1,
        economic_at=filled, available_at=filled, received_at=filled, liquidity_id=6000,
        symbol=1, side=-1, price_ticks=10000, lots=1, role="taker", maximum_age_ns=0)
    events = () if not refresh else (CarryEvent(7000, "mark", (0, AGE), filled-1,
        filled-1, 70, 1, received_at=filled-1, reference="100.00"),)
    item = replace(item, carry_bundle=CarryBundle(events), order_bundle=replace(item.order_bundle,
        opportunities=(opportunity,), scheduled_commands=(scheduled,), decision_times=(),
        risk_observation_plan=OrderRiskObservationPlan() if enabled else None))
    result = run_financial_replay(item)
    assert result.order_execution.original_fill_count == expected_fills
    assert result.position_lots.tolist() == ([-1] if expected_fills else [])


@pytest.mark.parametrize("mode,expected_fills", [
    ("fresh", 1), ("stale_economic", 0), ("future", 0),
    ("missing_policy", 0), ("longer_source_age", 0),
])
def test_new_currency_exposure_needs_available_fx_and_cannot_expand_age_policy(mode, expected_fills):
    item = request()
    start, hour = item.order_bundle.started_at, 3_600_000_000_000
    at = start+11*hour
    economic, available = start+10*hour, start+10*hour
    if mode == "stale_economic":
        economic = start
    if mode == "future":
        economic = available = at+hour
    if mode == "longer_source_age":
        economic = start+9*hour
    event = CarryEvent(7000, "fx", (1, AGE), economic, available, 70, 1,
        received_at=available, reference="100.00")
    risk = item.order_bundle.initial_risk
    fx = list(risk.frame.fx)
    if mode == "missing_policy":
        fx[1] = None
    elif mode == "longer_source_age":
        fx[1] = replace(fx[1], maximum_age_ns=hour)
    risk = replace(risk, frame=replace(risk.frame, fx=tuple(fx)))
    command = OrderExecutionCommand(command_id=200, action="place", order_id=200,
        task_id=200, revision_id=1, account=0, symbol=0, side=1, style="limit",
        price_ticks=10000, tif="ioc", demand_unit="lots", demand_count=1,
        reduce_only=False, post_only=False)
    scheduled = OrderExecutionScheduledCommand(event_id=5000, source_id=50, source_sequence=1,
        economic_at=at, available_at=at, received_at=at, command=command)
    opportunity = OrderExecutionOpportunity(event_id=6000, source_id=60, source_sequence=1,
        economic_at=at, available_at=at, received_at=at, liquidity_id=6000,
        symbol=0, side=1, price_ticks=10000, lots=1, role="taker", maximum_age_ns=0)
    item = replace(item, carry_bundle=CarryBundle((event,)), order_bundle=replace(item.order_bundle,
        opportunities=(opportunity,), scheduled_commands=(scheduled,), decision_times=(), initial_risk=risk))
    result = run_financial_replay(item)
    assert result.order_execution.original_fill_count == expected_fills
