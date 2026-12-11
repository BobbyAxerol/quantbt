"""Modeled venue components produced by the native order and account owner."""

from dataclasses import fields, replace
from hashlib import sha256
import json

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.contracts._shared import content_digest
from quantbt.core.carry import CarryBundle
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.risk import (
    VENUE_LINEAR_CAPABILITY,
    BinanceLinearVenuePolicyV1,
    CollateralSchedule,
    CollateralTier,
    MaintenanceScheduleV1,
    MaintenanceTierV1,
    MarginParameters,
    OkxLinearVenuePolicyV1,
    RiskProfile,
    VenueLinearRiskProfileV1,
)
from tests.q12116.test_modeled_immediate_match_frontier import _command, _event, _fills, _quote
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_oma_ordinary_margin import gross
from tests.q12116.test_physical_action_durable_receipts import _advance
from tests.q12116.test_physical_action_partial_cancel import _order_state

from .test_venue_portfolio_margin_lifecycle import FEE, OKX_FORMULA, PUBLIC_POLICY, PUBLIC_POLICY_SHA256


def model(venue):
    if venue == "binance":
        public = PUBLIC_POLICY.read_bytes()
        assert sha256(public).hexdigest() == PUBLIC_POLICY_SHA256
        rows = json.loads(public)["profiles"]["binance"]["maintenance"]["tiers"][:2]
        schedule = MaintenanceScheduleV1(
            instrument=0, basis="settlement_notional",
            tiers=tuple(MaintenanceTierV1(float(cap), float(rate), float(deduction))
                        for _, _, cap, rate, deduction in rows),
            manifest_sha256=PUBLIC_POLICY_SHA256, resolved_sha256=content_digest(rows),
        )
        return BinanceLinearVenuePolicyV1(source_sha256=PUBLIC_POLICY_SHA256,
                                          policy_sha256=content_digest(schedule),
                                          maintenance_schedule=schedule)
    # One BTC linear risk unit. The basis and floor rates are explicit
    # fixture overrides. The published stress shock is 12%, extreme 24%.
    return OkxLinearVenuePolicyV1(
        source_sha256=content_digest((OKX_FORMULA, "BTC linear public shocks", ".12", ".24")),
        policy_sha256=content_digest(("HP8 linear stress", ".12", ".24", ".01", ".02")),
        spot_shock=.12, extreme_shock=.24, basis_rate=.01, minimum_charge_rate=.02,
        maximum_raw_charge_usd=250000, depeg_rate=0.,
    )


def root(venue, orders=(), quotes=(), *, cash=60, lots=2, horizon=30, fee=True, events=(), policy=None,
         profile_age=1000, mark=100., index=1.001):
    data = gross(orders, quotes, opening_lots=lots, horizon=horizon, mark=mark,
                 fees=(FEE,) if fee else ()).financial
    book = data.order_bundle
    initial = book.initial_risk
    original, = initial.profiles
    attributes = {row.name: getattr(original, row.name) for row in fields(RiskProfile)
                  if row.name not in ("method", "margin", "collateral", "maximum_age_ns")}
    collateral = CollateralSchedule(1, (CollateralTier(None, .99 if venue == "binance" else 1.),))
    profile = VenueLinearRiskProfileV1(
        **attributes, maximum_age_ns=profile_age,
        margin=MarginParameters(.1 if venue == "binance" else 0., 0.), collateral=(collateral,),
        venue_policy=model(venue) if policy is None else policy,
    )
    fx = (data.fx[0], replace(data.fx[1], value=index))
    initial = replace(initial, profiles=(profile,), frame=replace(initial.frame, fx=fx))
    return FinancialExecutionRequestV1(financial=replace(
        data, fx=fx, opening_balances=((0, 1, (cash, 0, 0, 0, 0, 0, 0)),),
        order_bundle=replace(book, initial_risk=initial),
        risk_request=replace(initial, frame=replace(initial.frame, as_of=horizon)),
        carry_bundle=CarryBundle(events),
    ))


def actual(result):
    summary = result.native.risk_summary()
    row, = summary["actual"]["units"]
    assert summary["actual_price_basis"] == "committed_carry_prices_v2"
    return row


@pytest.mark.parametrize("venue,first_lots,expected_lots,projected_im,projected_mm", (
    ("binance", 3, 5, 50.05, 2.002),
    ("okx", 1, 3, 50.7507, 39.039),
))
@pytest.mark.parametrize("side", (1, -1), ids=("long", "short"))
def test_venue_admission_consumes_working_margin_then_posts_only_the_matched_fees(
    venue, first_lots, expected_lots, projected_im, projected_mm, side,
):
    commands = (_command(10, 1, 0, side, first_lots, 100), _command(20, 2, 0, side, 1, 100))
    # Binance holds five lots if the first order completes. A separate
    # two-lot candidate would then cross the available PM initial margin.
    if venue == "binance":
        commands = (commands[0], replace(commands[1], command=replace(commands[1].command, demand_count=2)))
    working = _simulate(root(venue, commands, lots=2 * side))
    assert _order_state(working, 10)[:3] == (0, first_lots, "Working")
    assert _order_state(working, 20)[:3] == (0, 0, "Terminal")
    assert "order risk initial deficit requires a nonreversing risk reduction" in working.native.order_execution.report_reasons
    assert _fills(working) == []
    assert actual(working)["position_lots"] == [[0, 2 * side]]
    balance, = working.financial_audit_page("account.terminal_balances", 0)["rows"]
    assert (balance["available"], balance["reserved"]) == (60 - 2 * first_lots, 2 * first_lots)

    result = _simulate(root(venue, commands, (_quote(1, 10, side, first_lots, 100),), lots=2 * side))
    assert _fills(result) == [(10, 0, 10, side * first_lots, "100")]
    row = actual(result)
    assert row["position_lots"] == [[0, side * expected_lots]]
    assert (row["initial_margin"], row["maintenance_margin"]) == pytest.approx((projected_im, projected_mm))
    assert row["venue_policy_sha256"] == model(venue).policy_sha256
    typed = result.portfolio_risk_snapshot(account=0, required_profile="venue_linear").actual
    assert typed.liquidation_headroom is None
    assert dict(typed.venue_components) == row["venue_components"]
    fee, = result.financial_audit_page("account.fees", 0)["rows"]
    assert fee["count"] == 2


@pytest.mark.parametrize("venue", ("binance", "okx"))
def test_venue_admission_and_restore_use_committed_mark_and_asset_index(venue):
    first = _command(10, 1, 0, 1, 1, 100)
    second = _command(20, 7, 0, 1, 1, 100)
    mark = _event(301, 6, "mark", (0, 1000), reference="120", received=12)
    fx = _event(302, 6, "fx", (1, 1000), reference="1.002", received=12)
    initial = root(venue, (first,), cash=25, horizon=5)
    terminal = root(venue, (first, second), (_quote(1, 10, 1, 1, 100),), cash=25, events=(mark, fx))
    assert VENUE_LINEAR_CAPABILITY in terminal.handshake.required_capabilities
    expected = _simulate(terminal)
    assert _order_state(expected, 10)[:3] == (0, 0, "Terminal")
    assert _fills(expected) == [(20, 0, 10, 1, "100")]
    components = actual(expected)["venue_components"]
    assert (components["mark"], components["asset_index"], components["notional_usd"]) == pytest.approx(
        (120, 1.002, 360.72))
    equity = actual(expected)["eligible_collateral"]
    assert equity == pytest.approx(83 * 1.002 * (.99 if venue == "binance" else 1))
    with NativeFinancialStreamSessionV2(initial) as owner:
        _advance(owner)
        checkpoint = owner.checkpoint(caller_schema="venue-late-inputs", caller_state=b"cutoff-5")
        owner.append(terminal, expected_generation=0)
        _advance(owner)
        assert actual(owner.result(finalize=True)) == actual(expected)
    cold, caller = NativeFinancialStreamSessionV2.restore(
        initial, checkpoint, expected_sha256=sha256(checkpoint).hexdigest(), caller_schema="venue-late-inputs",
    )
    with cold:
        assert caller == b"cutoff-5"
        assert actual(cold.result())["venue_components"]["mark"] == 100
        cold.append(terminal, expected_generation=0)
        _advance(cold)
        result = cold.result(finalize=True)
        assert actual(result) == actual(expected)
        assert _fills(result) == _fills(expected)


@pytest.mark.parametrize("lots,mm,rate,deduction", ((3000, 1201.2, .004, 0), (3001, 1201.7005, .005, 300)))
def test_binance_usdm_tier_is_selected_on_settlement_notional_before_usd_conversion(lots, mm, rate, deduction):
    row = actual(_simulate(root("binance", cash=50000, lots=lots)))
    assert row["maintenance_margin"] == pytest.approx(mm)
    assert row["venue_components"]["notional_usd"] == pytest.approx(lots * 100 * 1.001)
    assert row["venue_components"]["maintenance_rate"] == rate
    assert row["venue_components"]["maintenance_deduction_settlement"] == deduction


def test_binance_trading_threshold_retains_explicit_reduce_only_exit():
    normal = _command(10, 1, 0, -1, 1, 100)
    reducing = _command(20, 5, 0, -1, 1, 100, reduce_only=True)
    result = _simulate(root("binance", (normal, reducing), (_quote(1, 10, -1, 1, 100),),
                            cash=4, lots=10, fee=False))
    assert "venue Binance uniMMR requires reduce-only" in result.native.order_execution.report_reasons
    assert _fills(result) == [(20, 0, 10, -1, "100")]
    assert actual(result)["position_lots"] == [[0, 9]]


def test_okx_raw_minimum_charge_floor_and_declared_band_limit():
    policy = replace(model("okx"), minimum_charge_rate=.2, maximum_raw_charge_usd=50)
    order = _command(10, 1, 0, 1, 1, 100)
    result = _simulate(root("okx", (order,), cash=200, policy=policy))
    row = actual(result)
    assert row["maintenance_margin"] == pytest.approx(40.04)
    assert row["initial_margin"] == pytest.approx(52.052)
    assert row["venue_components"] == pytest.approx({
        "mark": 100, "asset_index": 1.001, "notional_usd": 200.2,
        "mr1_usd": 24.024, "mr4_usd": 2.002, "mr6_usd": 24.024, "mr7_usd": 40.04, "mr9_usd": 0,
    })
    assert _order_state(result, 10)[:3] == (0, 0, "Terminal")


@pytest.mark.parametrize("venue", ("binance", "okx"))
def test_stale_venue_policy_rejects_order_and_marks_terminal_margin_unavailable(venue):
    command = _command(10, 7, 0, 1, 1, 100)
    result = _simulate(root(venue, (command,), profile_age=5))
    assert _order_state(result, 10)[:3] == (0, 0, "Terminal")
    row = actual(result)
    assert row["flags"]["unavailable"] and row["initial_margin"] is None
    assert any(issue.startswith("StaleProfile") for issue in row["issues"])


def test_missing_settlement_index_does_not_fallback_to_ordinary_gross():
    request = root("binance", (_command(10, 1, 0, 1, 1, 100),))
    data = request.financial
    initial = data.order_bundle.initial_risk
    fx = (data.fx[0], None)
    request = FinancialExecutionRequestV1(financial=replace(
        data, fx=fx, order_bundle=replace(data.order_bundle,
            initial_risk=replace(initial, frame=replace(initial.frame, fx=fx))),
        risk_request=replace(data.risk_request, frame=replace(data.risk_request.frame, fx=fx)),
    ))
    result = _simulate(request)
    assert _order_state(result, 10)[:3] == (0, 0, "Terminal")
    row = actual(result)
    assert row["flags"]["unavailable"] and row["maintenance_margin"] is None
    assert "venue_components" not in row
