"""Native BAR1M maintenance on one explicitly shared collateral pool."""

from dataclasses import asdict, replace
import json
import sys
from types import SimpleNamespace

import pytest

from quantbt.backends.bar1m_stream_adapter import Bar1MCloseCheckpointV1, Bar1MCloseStreamV1
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.contracts._shared import ContractError
from quantbt.core.financial_replay import native_financial_module
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import FEEDBACK_POLICIES
from quantbt.core.risk import BAR1M_CROSS_MARGIN_CAPABILITY, CrossMarginRiskProfileV1
from quantbt.planning.bar1m import prepare_bar1m_close
from tests.algorithms_q12110.test_q12110_public import fills, reports
from tests.liquidity_q12109.test_public_depth import place

from .test_oma_bar1m_active_maintenance import (
    C3, END, ENTRY, PRE_RECEIPT, RECEIPT, REDUCTION, active_request, endpoint, maintenance_inputs,
)
from .test_oma_bar1m_close_stream import facts
from .test_oma_joint_funding_risk import _clock, _rows


POOL = 73
SCHEMA = "test.bar1m.cross_margin.v1"


def case(mark="80", *, pooled=True, collateral_eligible=True, depth=4):
    # The maintenance oracle keeps the protected position if the pool is healthy.
    # The second trade bar stays below the bracket's 125 take-profit limit.
    market = maintenance_inputs(depth=depth, first_mark=mark, future_mark=mark, future_high="120")
    active = market.active_maintenance
    quotes = tuple(replace(row, event=replace(row.event, price_ticks=82), source_record_id="cross-bid-82")
                   for row in active.executable_quotes)
    mandate = replace(active.maintenance, payload=(*active.maintenance.payload[:-1], 82))
    market = replace(market, cross_margin_pool_id=POOL if pooled else None,
                     active_maintenance=replace(active, maintenance=mandate, executable_quotes=quotes))
    component = active_request().financial
    orders = component.order_bundle
    instrument, = orders.instruments
    initial = orders.initial_risk
    trader, = initial.profiles
    member_assets = tuple(
        replace(schedule, tiers=tuple(replace(tier, factor=0.) for tier in schedule.tiers))
        if schedule.currency == 1 and not collateral_eligible else schedule
        for schedule in trader.collateral
    )
    profiles = (trader, replace(trader, account=1, collateral=member_assets)) if pooled else (trader,)
    initial = replace(initial, profiles=profiles)
    orders = replace(orders, initial_risk=initial, decision_times=(PRE_RECEIPT,),
                     instruments=(replace(instrument, maker_fees=(), taker_fees=()),))
    balances = ((0, 1, (200, 0, 0, 0, 0, 0, 0)),)
    if pooled:
        balances += ((1, 1, (10, 0, 0, 0, 0, 0, 0)),)
    return FinancialExecutionRequestV1(financial=replace(component,
        accounts=(0, 1) if pooled else (0,), opening_balances=balances, order_bundle=orders,
        risk_request=replace(component.risk_request, profiles=profiles))), market


class Actor:
    def __init__(self, views=None):
        self.views = [] if views is None else views

    def on_order_event(self, context):
        cash = sum(context.known_balance_count(0, 1, bucket) or 0 for bucket in range(3))
        self.views.append([context.received_at, context.known_position_count(0, 0) or 0, cash,
                           context.known_balance_count(1, 1, 0)])


def execute(request, market, feedback):
    actor = Actor()
    result = endpoint().simulate(financial_request=request, market_inputs=market,
                                 strategy=actor, feedback_policy=feedback)
    return result, actor.views


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("mark,depth,expected_lots,expected_cash,expected_headroom", (
    ("80", 4, 10, 200, 4.), ("79", 4, 6, 128, 14.52), ("79", 0, 10, 200, -15.8),
), ids=("pool-cures-member-deficit", "pooled-partial-recovery", "pooled-no-depth"))
def test_cross_pool_native_fills_and_cash(feedback, mark, depth, expected_lots, expected_cash, expected_headroom):
    request, market = case(mark, depth=depth)
    prepared = prepare_bar1m_close(request, market, feedback_policy=feedback)
    assert BAR1M_CROSS_MARGIN_CAPABILITY in prepared.request.handshake.required_capabilities
    assert all(type(profile) is CrossMarginRiskProfileV1 for profile in prepared.request.financial.risk_request.profiles)
    result, views = execute(request, market, feedback)
    assert result.metadata["bar1m_close_v1"]["native_margin_pool_id"] == POOL
    unit, member = result.native.risk_summary()["actual"]["units"]
    pool, = result.native.risk_summary()["actual"]["margin_pools"]
    assert unit["account"] == 0 and member["account"] == 1
    assert pool["pool_id"] == POOL and pool["physical_accounts"] == [0, 1]
    assert pool["eligible_collateral"] - pool["maintenance_margin"] == pytest.approx(expected_headroom)
    assert [(row["account"], row["available"], row["reserved"]) for row in _rows(result, "account.terminal_balances")
            if row["currency"] == 1] == [(0, expected_cash, 0), (1, 10, 0)]
    assert [(row["account"], row["lots"]) for row in _rows(result, "account.terminal_positions")] == [(0, expected_lots)]
    assert _rows(result, "account.fees") == []
    assert [(row["order_id"], row["fill_price_ticks"], row["fill_delta_lots"]) for row in fills(result)] == [
        (ENTRY, 100, 10), *([(REDUCTION, 82, 4)] if expected_lots == 6 else []),
    ]
    assert all(_clock(row) == (C3, C3, RECEIPT) for row in fills(result))
    assert [row for row in views if row[0] == PRE_RECEIPT] == [[PRE_RECEIPT, 0, 200, 10]]
    assert views[-1] == [RECEIPT, expected_lots, expected_cash, 10]
    retry = [row for row in reports(result) if row["order_id"] == REDUCTION]
    if mark == "80":
        assert retry == [] and unit["maintenance_shortfall"] == pytest.approx(16.)
        solo, _ = execute(*case("80", pooled=False), feedback)
        assert [row["order_id"] for row in fills(solo)] == [ENTRY, REDUCTION]
    elif not depth:
        assert any(row["reason"] == "NO_TRADABLE_REMAINDER" for row in retry)


def test_wallet_excluded_from_collateral_does_not_subsidize_the_pool():
    result, _ = execute(*case("80", collateral_eligible=False), "SEQUENTIAL_FEEDBACK")
    assert [row["order_id"] for row in fills(result)] == [ENTRY, REDUCTION]
    member = result.native.risk_summary()["actual"]["units"][1]
    assert member["nav"] == 20. and member["eligible_collateral"] == 0.


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("cutoff", (C3 - 1, PRE_RECEIPT), ids=("before-close", "before-publication"))
def test_cross_pool_native_stream_restore_preserves_member_ownership(feedback, cutoff):
    request, market = case("79")
    prepared = prepare_bar1m_close(request, market, feedback_policy=feedback)
    expected, expected_views = execute(request, market, feedback)
    actor = Actor()
    with Bar1MCloseStreamV1(prepared, horizon=cutoff) as warm:
        warm.drain(actor)
        checkpoint = warm.checkpoint(caller_schema=SCHEMA, caller_state=json.dumps(actor.views).encode())
        warm.append(END, expected_generation=0)
        warm.drain(actor)
        assert facts(warm.result(finalize=True)) == facts(expected)
        assert actor.views == expected_views
    packet = Bar1MCloseCheckpointV1.from_manifest(checkpoint.manifest(), checkpoint.packet)
    cold, caller = Bar1MCloseStreamV1.restore(prepared, packet, expected_sha256=packet.fingerprint, caller_schema=SCHEMA)
    with cold:
        actor = Actor(json.loads(caller))
        cold.append(END, expected_generation=0)
        cold.drain(actor)
        assert facts(cold.result(finalize=True)) == facts(expected)
        assert actor.views == expected_views


def test_collateral_only_member_cannot_submit_to_the_native_ledger():
    request, market = case()
    prepared = prepare_bar1m_close(request, market, feedback_policy="SEQUENTIAL_FEEDBACK")
    command = replace(place(41, 0, price=90, lots=1).command, account=1)
    with pytest.raises(ValueError, match="BAR1M_CROSS_MARGIN_SCOPE"):
        prepared.maintenance_command_validator()((command,))
    with NativeFinancialStreamSessionV2(prepared.request, feedback_policy="SEQUENTIAL_FEEDBACK") as owner:
        assert owner.advance_orders() is not None
        with pytest.raises(ValueError, match="COLLATERAL_ONLY"):
            owner.submit_orders((command,))


def test_cross_profile_requires_explicit_opt_in_and_native_capability(monkeypatch):
    request, market = case()
    with pytest.raises(ContractError, match="UNSUPPORTED_BAR1M_SCOPE"):
        prepare_bar1m_close(request, replace(market, cross_margin_pool_id=None), feedback_policy="SEQUENTIAL_FEEDBACK")
    prepared = prepare_bar1m_close(request, market, feedback_policy="SEQUENTIAL_FEEDBACK")
    handshake = prepared.request.handshake
    old = replace(handshake, required_capabilities=tuple(
        cap for cap in handshake.required_capabilities if cap != BAR1M_CROSS_MARGIN_CAPABILITY))
    monkeypatch.setitem(sys.modules, "_quantbt_native", SimpleNamespace(q121_boundary_descriptor=lambda: asdict(old)))
    with pytest.raises(ContractError, match="MISSING_NATIVE_CAPABILITY.*bar1m_cross_margin_gross_v1"):
        native_financial_module(prepared.request)
