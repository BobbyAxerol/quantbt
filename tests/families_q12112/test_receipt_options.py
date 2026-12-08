"""Literal hand oracles plus registered generic public pilots; not yet run."""
from dataclasses import replace

import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.order_execution import OrderExecutionBundle, OrderExecutionProfile

from .receipt_options import (
    PILOT_CONTRACT, PILOT_REGISTRY, inverse_request, joint_request,
    option_request, receipt_request, scheduled,
)
from .support import balances, command, opportunity, position, run


def positions(result):
    return {tuple(map(int, key)): int(count) for key, count in zip(
        result.native.position_keys.reshape(-1, 2), result.native.position_lots, strict=True)}


def fills(result):
    output = result.native.order_execution
    return [(int(at[0]), int(key[0]), int(side) * int(count))
        for at, key, side, count in zip(output.report_times.reshape(-1, 3),
            output.report_keys.reshape(-1, 2), output.report_sides,
            output.report_fill_delta_lots, strict=True) if count > 0]


def replay(value):
    return QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1",
        report_level=value.retention).simulate(financial_request=value)


@pytest.mark.parametrize("form", ["distribution", "rebase", "share"])
@pytest.mark.parametrize("at,cash,hedge,nav,delta", [
    (18, 8_999_000, -200, 999.9, 0.0),
    (21, 7_999_000, -200, 1049.9, 1.0),
    (36, 8_998_500, -300, 1045.85, -0.08),
    (60, 8_998_460, -292, 1045.846, 0.0),
])
def test_receipt_hand_trace_preserves_full_debt_adjusted_exposure(form, at, cash, hedge, nav, delta):
    result = run(receipt_request(form, as_of=at))
    actual = balances(result)
    # The live position proposal reserves100 quote; its fee posts on fill22.
    assert actual[(0, 0)] == (cash, 1_000_000 if at == 21 else 0, 0, 0, 0, 0, 0)
    assert positions(result)[(0, 0)] == hedge
    assert result.nav == pytest.approx(nav, abs=1e-9)
    assert result.summary()["product_risk_values"][0] == pytest.approx((delta, 0.0), abs=1e-10)
    if at == 21:
        assert actual[(0, 1)] == (0, 0, 0, 800, 0, 100 if form == "distribution" else 0, 0)
        assert actual[(0, 2)] == (1100 if form == "rebase" else 1000, 0, 0, 0, 0, 0, 0)
    if at == 36:
        assert actual[(0, 1)] == (100 if form == "distribution" else 0, 0, 0, 800, 8, 0, 0)
        assert result.native.carry_rejected == 1
    if at == 60:
        assert actual[(0, 1)] == (292, 0, 0, 0, 0, 0, 0)
        assert actual[(0, 2)] == (0, 0, 0, 0, 0, 0, 0)


@pytest.mark.parametrize("form", ["distribution", "rebase", "share"])
def test_receipt_locked_redemption_partial_payment_is_not_spendable_claim(form):
    locked = balances(run(receipt_request(form, as_of=43)))
    assert locked[(0, 2)] == (0, 0, 1100 if form == "rebase" else 1000, 0, 0, 0, 0)
    result = run(receipt_request(form, as_of=50))
    actual = balances(result)
    assert actual[(0, 0)] == (8_998_460, 0, 0, 0, 0, 0, 0)
    assert actual[(0, 1)] == (
        500 if form == "distribution" else 400, 0, 0, 800, 8,
        600 if form == "distribution" else 700, 0)
    assert actual[(0, 2)] == (0, 0, 0, 0, 0, 0, 0)
    assert result.nav == pytest.approx(1045.846, abs=1e-9)
    unit = result.summary()["risk"]["actual"]["units"][0]
    due = next(row for row in unit["liquidity"] if row["currency"] == 1)
    assert due["shortfall_count"] == (308 if form == "distribution" else 408)
    assert due["recalled"]
    assert unit["eligible_collateral"] == pytest.approx(
        745.846 if form == "distribution" else 695.846, abs=1e-9)
    assert unit["status"] == "SolventButCurrencyShortfall"


@pytest.mark.parametrize("form", ["distribution", "rebase", "share"])
def test_receipt_registered_native_policy_pilot_matches_literal_actual_fills(form):
    result = run(receipt_request(form, pilot=True))
    assert fills(result) == [(5, 0, 200), (8, 1, 1000), (10, 2, -200),
        (22, 2, -100), (38, 2, 8)]
    assert result.native.order_execution.original_fill_count == 5
    assert result.native.order_execution.rejected_count == 0
    assert result.native.carry_rejected == 1
    assert balances(result)[(0, 0)] == (8_998_460, 0, 0, 0, 0, 0, 0)
    assert balances(result)[(0, 1)] == (292, 0, 0, 0, 0, 0, 0)
    assert positions(result)[(0, 0)] == -292
    assert result.nav == pytest.approx(1045.846, abs=1e-9)
    package = result.summary()["packages"]["packages"][0]
    assert package["risk"]["actual_residual"] == pytest.approx(0.0, abs=1e-9)
    assert package["lifecycle_complete"]  # Package work complete, not an account-flat claim.
    assert result.metadata["package_authority"] == "RUST_COORDINATOR_EXISTING_FINANCIAL_OWNER"


@pytest.mark.parametrize("form", ["distribution", "rebase", "share"])
@pytest.mark.parametrize("retention", ["score", "compact", "audit"])
def test_receipt_pilot_retention_and_symbol_keys_do_not_change_native_economics(form, retention):
    result = run(receipt_request(form, pilot=True, retention=retention, symbol_offset=17))
    assert result.native.order_execution.original_fill_count == 5
    assert balances(result)[(0, 0)] == (8_998_460, 0, 0, 0, 0, 0, 0)
    assert balances(result)[(0, 1)] == (292, 0, 0, 0, 0, 0, 0)
    assert positions(result)[(0, 0)] == -292
    assert result.nav == pytest.approx(1045.846, abs=1e-9)


@pytest.mark.parametrize("at,cash,claim,option_lots,nav", [
    (18, 9_898_000, 0, 1, 999.8),
    (21, 9_898_000, 250_000, 0, 1002.3),
    (25, 9_998_000, 150_000, 0, 1002.3),
    (27, 10_148_000, 0, 0, 1002.3),
    (30, 10_148_000, 0, 0, 999.8),
])
def test_european_actual_premium_fixing_expiry_and_pay_never_flatten_perp(at, cash, claim, option_lots, nav):
    result = run(option_request(as_of=at))
    assert balances(result)[(0, 0)] == (cash, 0, 0, 0, 0, claim, 0)
    assert positions(result) == {(0, 0): option_lots, (0, 1): -50}
    assert result.native.order_execution.original_fill_count == 2
    assert result.nav == pytest.approx(nav, abs=1e-9)


def test_option_expiry_without_known_official_fixing_is_null_not_last_market_mark():
    result = run(option_request(as_of=20))
    assert result.nav is None
    assert balances(result)[(0, 0)] == (9_898_000, 0, 0, 0, 0, 0, 0)
    assert positions(result) == {(0, 0): 1, (0, 1): -50}


def test_future_official_fixing_cannot_change_earlier_actual_fills_or_cash():
    original = option_request(as_of=18, pilot=True)
    changed = replace(original, product_bundle=replace(original.product_bundle,
        events=tuple(replace(event, value="150") if event.event_id == 31_020 else event
            for event in original.product_bundle.events)))
    a, b = run(original), run(changed)
    assert fills(a) == fills(b) == [(3, 0, 1), (8, 1, -50)]
    assert balances(a) == balances(b)
    assert positions(a) == positions(b)
    assert a.nav == b.nav == pytest.approx(999.8, abs=1e-9)
    recognized = run(replace(changed, as_of=21))
    assert balances(recognized)[(0, 0)] == (9_898_000, 0, 0, 0, 0, 500_000, 0)
    assert recognized.nav == pytest.approx(1027.3, abs=1e-9)


@pytest.mark.parametrize("field,value", [
    ("exercise_style", "american"), ("delivery_style", "physical"), ("kind", "quanto_call"),
])
def test_unsupported_option_profile_rejects_before_any_actual_fill(field, value):
    original = option_request()
    events = original.product_bundle.events
    definition = replace(events[0], profile=replace(events[0].profile, **{field: value}))
    request = replace(original, product_bundle=replace(original.product_bundle,
        events=(definition,) + events[1:]))
    with pytest.raises(ValueError, match="FAMILY_UNSUPPORTED_DOMAIN") as failure:
        run(request)
    assert not hasattr(failure.value, "quantbt_financial_partial")


def test_option_local_zero_delta_retains_nonzero_finite_shock_and_expiry_residual():
    before = run(option_request(as_of=18))
    summary = before.summary()
    assert summary["product_risk_values"][0] == pytest.approx((0.0, 0.0), abs=1e-12)
    scenarios = dict(zip(summary["product_scenario_ids"], summary["product_scenario_nav"], strict=True))
    assert scenarios[125] == pytest.approx(1002.3, abs=1e-9)
    assert scenarios[80] == pytest.approx(999.8, abs=1e-9)
    assert scenarios[125] - before.nav == pytest.approx(2.5, abs=1e-9)
    after = run(option_request(as_of=29))
    assert after.summary()["product_risk_values"][0] == pytest.approx((-0.5, 0.0), abs=1e-12)


@pytest.mark.parametrize("retention", ["score", "compact", "audit"])
def test_european_registered_package_pilot_has_real_premium_and_perp_fills(retention):
    result = run(option_request(pilot=True, retention=retention))
    assert result.native.order_execution.original_fill_count == 2
    assert result.native.order_execution.rejected_count == 0
    assert balances(result)[(0, 0)] == (10_148_000, 0, 0, 0, 0, 0, 0)
    assert positions(result) == {(0, 0): 0, (0, 1): -50}
    assert result.nav == pytest.approx(999.8, abs=1e-9)
    if retention == "audit":
        assert fills(result) == [(3, 0, 1), (8, 1, -50)]
    assert result.native.lifecycle_status == "OUTSTANDING_OR_CENSORED"


@pytest.mark.parametrize("pilot", [False, True])
def test_joint_option_perp_risk_increases_when_actual_hedge_is_closed(pilot):
    hedged = run(joint_request(pilot=pilot))
    closed = run(joint_request(close_hedge=True, pilot=pilot))
    assert hedged.summary()["risk"]["actual"]["units"][0]["initial_margin"] == pytest.approx(0.0, abs=1e-9)
    assert closed.summary()["risk"]["actual"]["units"][0]["initial_margin"] == pytest.approx(5.0, abs=1e-9)
    assert hedged.native.order_execution.original_fill_count == 2
    assert closed.native.order_execution.original_fill_count == 3
    assert positions(hedged) == {(0, 0): 1, (0, 1): -50}
    assert positions(closed) == {(0, 0): 1, (0, 1): 0}
    assert balances(closed)[(0, 0)] == (9_897_000, 0, 0, 0, 0, 0, 0)
    assert closed.nav == pytest.approx(999.7, abs=1e-9)


@pytest.mark.parametrize("spot_value", [80, 100, 125])
@pytest.mark.parametrize("settle", [False, True])
@pytest.mark.parametrize("retention", ["score", "compact", "audit"])
def test_inverse_wallet_and_upl_whole_value_before_and_after_settlement(spot_value, settle, retention):
    result = replay(inverse_request(spot_value=spot_value, settle=settle, retention=retention))
    expected_wallet = 909_090_909_091 if settle else 1_000_000_000_000
    assert balances(result)[(0, 1)] == (expected_wallet, 0, 0, 0, 0, 0, 0)
    assert positions(result) == {(0, 0): -1}
    assert result.native.position_basis.tolist() == [110.0 if settle else 100.0]
    assert result.nav == pytest.approx(100.0, abs=2e-10)
    assert result.summary()["product_risk_values"][0] == pytest.approx((0.0, 0.0), abs=2e-12)
    assert not result.metadata["matching_certified"]


@pytest.mark.parametrize("submit", (False, True))
def test_inverse_modeled_order_reject_cannot_post_spot_economics(submit):
    value = inverse_request()
    prior = replay(value)
    bundle = OrderExecutionBundle(profile=OrderExecutionProfile(
        revision=12112, maximum_orders=8, maximum_reports_per_order=8,
        maximum_commands_per_callback=8, submit_latency_ns=0, cancel_latency_ns=0,
        amend_latency_ns=0, feedback_latency_ns=0), instruments=(position(0, 0),))
    if submit:
        close = command(0, 0, 1, 1, price=100, tif="ioc", reduce_only=True)
        bundle = replace(bundle, scheduled_commands=(scheduled(close, 4, 99001),),
                         opportunities=(opportunity(0, 0, 1, 5, 100, 1),))
    result = run(replace(value, order_bundle=bundle))
    assert result.native.order_execution.original_fill_count == 0
    assert result.native.order_execution.rejected_count == int(submit)
    assert positions(result) == positions(prior) == {(0, 0): -1}
    assert balances(result) == balances(prior)
    assert result.nav == prior.nav == pytest.approx(100.)


def test_registry_keeps_generic_scope_and_inverse_execution_gap_visible():
    assert len(PILOT_REGISTRY) == 6
    assert all(row["policy_type"] == "GENERIC_POLICY_PILOT" for row in PILOT_REGISTRY)
    assert PILOT_CONTRACT["status"] == "AUTHORED_NOT_RUN"
    assert PILOT_CONTRACT["family_facade_status"] == "MAIN_INTEGRATION_PENDING"
    assert PILOT_REGISTRY[-1]["uncovered_behaviors"] == ("inverse_actual_order_execution",)
