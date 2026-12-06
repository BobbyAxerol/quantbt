"""Shared BAR1M quantity and delayed closeout using the existing hedge fixtures."""

from dataclasses import replace
import json

import pytest

from quantbt.backends.bar1m_stream_adapter import Bar1MCloseStreamV1
from quantbt.core.financial_hedge import (
    BAR1M_POOL_DELAY_CAPABILITY,
    BAR1M_POOL_ROSTER_CAPABILITY,
    hedge_order_sides,
)
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import FEEDBACK_POLICIES
from quantbt.planning.bar1m import prepare_bar1m_close

from .test_hedge_bar1m import HedgeActor, SHORT
from .test_hedge_bar1m_extension import CALLER, LATER, delayed_case
from .test_oma_bar1m_active_maintenance import (
    C3, END, ENTRY, MINUTE, ORDINARY_AT, _clock, _rows, derivative_bundle, endpoint, facts, fills, place, reports,
)
from .test_physical_action_partial_cancel import _order_state


SECOND_TRADER_ORDER = 29
SECOND_DETECTION_ORDER = 930
SECOND_ARRIVAL_ORDER = 931


class PoolActor(HedgeActor):
    def on_order_event(self, context):
        super().on_order_event(context)
        self.views[-1].extend((
            context.known_position_count_by_side(1, 0, "long"),
            context.known_balance_count(1, 1, 0),
        ))
        if context.received_at == ORDINARY_AT:
            order = place(SECOND_TRADER_ORDER, ORDINARY_AT, lots=1, side=1, price=100)
            context.submit(replace(order.command, account=1))


def pool_case(*, target=0, future_mark="65", volume=20, donor=False, cash=(85, 24), arrival_price=83, delay=1):
    base, market = delayed_case(future_mark=future_mark, minutes=delay)
    data = base.financial
    orders = data.order_bundle
    risk = orders.initial_risk
    trader, = risk.profiles
    profiles = (trader, replace(trader, account=1))
    markers = data.carry_bundle.events
    second_sides = [(SECOND_TRADER_ORDER, "long")]
    active = market.active_maintenance
    if target == 1:
        detection, arrival = active.checks
        second_sides += [(SECOND_DETECTION_ORDER, "long"), (SECOND_ARRIVAL_ORDER, "long")]
        detection = replace(detection, payload=(1, 0, SECOND_DETECTION_ORDER, SECOND_DETECTION_ORDER,
                                                SECOND_DETECTION_ORDER, *detection.payload[5:]))
        arrival = replace(arrival, payload=(1, 0, SECOND_ARRIVAL_ORDER, SECOND_ARRIVAL_ORDER,
                                            SECOND_ARRIVAL_ORDER, arrival.payload[5], arrival_price, arrival.payload[7]))
        active = replace(active, maintenance=detection, additional_checks=(arrival,))
    quote, = active.executable_quotes
    active = replace(active, executable_quotes=(replace(quote, event=replace(quote.event, price_ticks=arrival_price)),))
    if not donor:
        markers += (hedge_order_sides(account=1, symbol=0, started_at=orders.started_at,
                                      sides=tuple(second_sides), binding_index=1),)
    root = FinancialExecutionRequestV1(financial=replace(
        data, accounts=(0, 1),
        opening_balances=tuple((account, 1, (count, 0, 0, 0, 0, 0, 0)) for account, count in enumerate(cash)),
        order_bundle=replace(orders, initial_risk=replace(risk, profiles=profiles)),
        risk_request=replace(data.risk_request, profiles=profiles),
        carry_bundle=replace(data.carry_bundle, events=markers),
    ))
    minutes = market.execution_minutes
    if volume != 20:
        rows = [row.to_dict() for row in minutes.rows]
        rows[0]["payload"]["volume"] = str(volume)
        minutes = derivative_bundle("pooled-hedge-shared-depth", (rows,))
    return root, replace(market, cross_margin_pool_id=71, active_maintenance=active, execution_minutes=minutes)


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("target,future_mark,delay", ((0, "65", 1), (1, "65", 1), (1, "65", 2), (1, "100", 1)),
                         ids=("primary", "secondary", "intermediate-minute", "recovered"))
def test_two_bar1m_hedge_traders_share_pool_and_restore_one_delayed_closeout(feedback, target, future_mark, delay):
    root, market = pool_case(target=target, future_mark=future_mark, delay=delay)
    prepared = prepare_bar1m_close(root, market, feedback_policy=feedback)
    assert {BAR1M_POOL_ROSTER_CAPABILITY, BAR1M_POOL_DELAY_CAPABILITY} <= set(prepared.request.handshake.required_capabilities)
    assert dict(prepared.provenance)["native_hedge_trading_accounts"] == (0, 1)
    actor = PoolActor()
    result = endpoint().simulate(financial_request=root, market_inputs=market, strategy=actor,
                                 feedback_policy=feedback)
    held = future_mark == "100"
    positions = {(row["account"], row["position_side"]): row["lots"]
                 for row in _rows(result, "account.terminal_positions")}
    assert positions == {(0, "long"): 8 if target == 0 and not held else 10,
                         (0, "short"): -6, (1, "long"): 0 if target == 1 and not held else 1}
    output = fills(result)
    assert {row["order_id"]: row["fill_delta_lots"] for row in output if _clock(row)[0] == C3} == {
        ENTRY: 10, SHORT: 6, SECOND_TRADER_ORDER: 1,
    }
    delayed = [row for row in output if _clock(row)[0] > C3]
    if held:
        assert not delayed
    else:
        exit_fill, = delayed
        assert (exit_fill["order_id"], exit_fill["fill_price_ticks"], exit_fill["fill_delta_lots"]) == (
            (LATER, 83, 2) if target == 0 else (SECOND_ARRIVAL_ORDER, 83, 1))
        seal = C3 + delay * MINUTE
        assert _clock(exit_fill) == (seal, seal, seal + 20)
    assert [row["count"] for row in _rows(result, "account.fees")] == [2] * len(output)
    assert [row["available"] for row in _rows(result, "account.terminal_balances")] == (
        [81, 22] if held else [45, 22] if target == 0 else [81, 3]
    )
    if target == 1:
        # Account 1's IOC must leave account 0's working Long protection in place.
        assert _order_state(result, ENTRY + 1)[:3] == (0, 4, "Working")
    pool, = result.native.risk_summary()["actual"]["margin_pools"]
    assert pool["physical_accounts"] == [0, 1]
    assert (pool["eligible_collateral"], pool["maintenance_margin"], pool["maintenance_shortfall"]) == pytest.approx(
        (326, 34, 0) if held else (44, 19.5, 0) if target == 0 else (8, 20.8, 12.8)
    )

    prefix = PoolActor()
    with Bar1MCloseStreamV1(prepared, horizon=C3 + 10) as warm:
        warm.drain(prefix)
        checkpoint = warm.checkpoint(caller_schema=CALLER, caller_state=json.dumps(prefix.views).encode())
        assert all(view[1:3] == [0, 0] and view[4] == 0 for view in prefix.views)
        warm.append(END + (delay - 1) * MINUTE, expected_generation=0)
        warm.drain(prefix)
        assert facts(warm.result(finalize=True)) == facts(result)
        assert prefix.views == actor.views

    cold, state = Bar1MCloseStreamV1.restore(
        prepared, checkpoint, expected_sha256=checkpoint.fingerprint, caller_schema=CALLER,
    )
    with cold:
        restored = PoolActor(json.loads(state))
        cold.append(END + (delay - 1) * MINUTE, expected_generation=0)
        cold.drain(restored)
        assert facts(cold.result(finalize=True)) == facts(result)
        assert restored.views == actor.views


def test_two_bar1m_hedge_traders_do_not_double_count_minute_liquidity():
    root, market = pool_case(volume=16, future_mark="100")
    result = endpoint().simulate(financial_request=root, market_inputs=market, strategy=PoolActor(),
                                 feedback_policy=FEEDBACK_POLICIES[0])
    first = {row["order_id"]: row["fill_delta_lots"] for row in fills(result) if _clock(row)[0] == C3}
    assert first == {ENTRY: 10, SHORT: 5, SECOND_TRADER_ORDER: 1}
    assert sum(first.values()) == 16


def test_shared_pool_requires_a_declared_hedge_trader_for_secondary_orders():
    root, market = pool_case(donor=True)
    with pytest.raises(ValueError, match="collateral-only member cannot trade"):
        endpoint().simulate(financial_request=root, market_inputs=market, strategy=PoolActor(),
                            feedback_policy=FEEDBACK_POLICIES[0])


def test_delayed_pool_ioc_refuses_actual_price_that_worsens_the_breach():
    root, market = pool_case(target=1, cash=(60, 60), arrival_price=64)
    result = endpoint().simulate(financial_request=root, market_inputs=market, strategy=PoolActor(),
                                 feedback_policy=FEEDBACK_POLICIES[0])
    assert [row["available"] for row in _rows(result, "account.terminal_balances")] == [56, 58]
    assert [row["count"] for row in _rows(result, "account.fees")] == [2, 2, 2]
    rejection, = [row for row in reports(result) if row["order_id"] == SECOND_ARRIVAL_ORDER]
    assert rejection["reason"] == "order risk worsens pooled maintenance deficit"
