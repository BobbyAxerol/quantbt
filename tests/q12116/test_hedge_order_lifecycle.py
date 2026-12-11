"""Literal same-book hedge fixtures through the public native order owner."""
from dataclasses import replace
from hashlib import sha256

import pytest

from quantbt import QuantBTEndpoint
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryBundle
from quantbt.core.financial_hedge import hedge_order_sides
from quantbt.core.financial_replay import (
    FinancialCurrency, FinancialInstrument, FinancialPrice, FinancialReplayRequest,
)
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import (
    OrderExecutionBundle, OrderExecutionCommand, OrderExecutionFee,
    OrderExecutionInstrument, OrderExecutionProfile, OrderExecutionScheduledCommand,
)
from quantbt.core.order_risk_observations import OrderRiskObservationPlanV2
from quantbt.core.risk import CollateralSchedule, CollateralTier, MarginParameters, RiskFrame, RiskProfile, RiskRequest
from tests.accounting_q12104.test_oma_fixed_valuation import audited
from tests.algorithms_q12110.test_q12110_public import fills, reports

from .test_modeled_immediate_match_frontier import _command, _quote
from .test_oma_joint_funding_risk import _rows
from .test_physical_action_durable_receipts import _advance
from .test_physical_action_partial_cancel import _order_state


LONG_ENTRY, SHORT_ENTRY = 101, 102
LONG_CLOSE, SHORT_CLOSE = 103, 104


def hedge_case(*, horizon=40, cash=100_000, mark=105., terminal_mark=None,
               carry_events=(), commands=(), quotes=(), sides=(), feedback=0):
    """One physical linear instrument, one quote stream, literal side balances."""
    fx = (FinancialPrice(1., 0, 0, maximum_age_ns=1_000),)
    marks = (FinancialPrice(mark, 0, 0, maximum_age_ns=1_000),)
    risk = RiskRequest(RiskFrame(0, 0, fx, marks), (RiskProfile(
        0, 1, 1, 0, 0, 1_000, "gross",
        (CollateralSchedule(0, (CollateralTier(None, 1.),)),),
        MarginParameters(.05, .01),
    ),))
    terminal_marks = marks if terminal_mark is None else (terminal_mark,)
    fee = OrderExecutionFee(currency=0, basis="quote_notional", rate="0", minimum_count=100)
    order_bundle = OrderExecutionBundle(
        profile=OrderExecutionProfile(
            revision=1, maximum_orders=16, maximum_reports_per_order=32,
            maximum_commands_per_callback=8, submit_latency_ns=0,
            cancel_latency_ns=2, amend_latency_ns=0, feedback_latency_ns=feedback,
        ),
        instruments=(OrderExecutionInstrument(
            symbol=0, definition_revision=1, kind="position", instrument=0,
            price_quantum="1", quantity_quantum="1", minimum_lots=1,
            maximum_lots=100, minimum_quote_notional_count=0,
            lower_price_ticks=1, upper_price_ticks=500, maker_fees=(fee,), taker_fees=(fee,),
        ),),
        scheduled_commands=tuple(row for row in (
            _command(LONG_ENTRY, 1, 0, 1, 10, 100),
            _command(SHORT_ENTRY, 7, 0, -1, 6, 110),
            *commands,
        ) if row.available_at <= horizon),
        opportunities=tuple(row for row in (
            _quote(1, 5, 1, 10, 100), _quote(2, 10, -1, 6, 110), *quotes,
        ) if row.available_at <= horizon),
        initial_risk=risk, risk_observation_plan=OrderRiskObservationPlanV2(),
    )
    setup = hedge_order_sides(account=0, symbol=0, started_at=0,
                             sides=((LONG_ENTRY, "long"), (SHORT_ENTRY, "short"), *sides))
    financial = FinancialReplayRequest(
        accounts=(0,), currencies=(FinancialCurrency(".01"),),
        instruments=(FinancialInstrument(settlement=0, quantity_quantum="1"),),
        operations=(), as_of=horizon, reporting_currency=0, fx=fx, marks=terminal_marks,
        opening_balances=((0, 0, (cash, 0, 0, 0, 0, 0, 0)),),
        order_bundle=order_bundle,
        carry_bundle=CarryBundle((setup, *(row for row in carry_events if row.available_at <= horizon))),
        risk_request=replace(risk, frame=replace(risk.frame, as_of=horizon, marks=terminal_marks)),
        retention="audit", admission="model_proposal",
    )
    return FinancialExecutionRequestV1(financial=audited(financial))


def run_hedge(request):
    return QuantBTEndpoint.event_driven(
        input_mode="orders", backend="rust", accounting_backend="native_currency_v1",
        profile="audit",
    ).simulate(financial_request=request)


def hedge_positions(result):
    rows = _rows(result, "account.terminal_positions")
    assert all((row["account"], row["instrument"]) == (0, 0) for row in rows)
    return {row["position_side"]: (row["lots"], row["average_entry"], row["realized_native_count"])
            for row in rows}


def _cash(result):
    cash, = _rows(result, "account.terminal_balances")
    return cash["available"], cash["reserved"]


def _risk(result):
    unit, = result.native.risk_summary()["actual"]["units"]
    return tuple(unit[key] for key in ("nav", "gross_exposure", "initial_margin", "maintenance_margin"))


def test_hedge_orders_post_both_legs_to_one_cash_and_gross_risk():
    result = run_hedge(hedge_case())
    assert [(fill["order_id"], fill["economic_at"], fill["fill_price_ticks"],
             fill["fill_delta_lots"]) for fill in fills(result)] == [
        (LONG_ENTRY, 5, 100, 10), (SHORT_ENTRY, 10, 110, 6),
    ]
    assert hedge_positions(result) == {"long": (10, 100., 0), "short": (-6, 110., 0)}
    assert _cash(result) == (99_800, 0)
    assert _risk(result) == pytest.approx((1_078., 1_680., 84., 16.8))


def test_hedge_orders_consume_one_opportunity_across_position_sides():
    new_short = 105
    result = run_hedge(hedge_case(
        commands=(_command(LONG_CLOSE, 12, 0, -1, 4, 104, reduce_only=True),
                  _command(new_short, 13, 0, -1, 4, 104)),
        quotes=(_quote(3, 15, -1, 5, 104),),
        sides=((LONG_CLOSE, "long"), (new_short, "short")),
    ))
    assert [(row["order_id"], row["fill_delta_lots"]) for row in fills(result)
            if row["economic_at"] == 15] == [(LONG_CLOSE, 4), (new_short, 1)]
    assert {side: values[0] for side, values in hedge_positions(result).items()} == {
        "long": 6, "short": -7,
    }
    assert sum(_cash(result)) == 101_200


def test_hedge_reduce_only_uses_selected_side_and_preserves_amend_cancel():
    commands = (
        _command(LONG_CLOSE, 13, 0, -1, 6, 104, reduce_only=True),
        _command(SHORT_CLOSE, 19, 0, 1, 2, 106, reduce_only=True),
    )
    amendment = OrderExecutionCommand(action="amend", command_id=203, order_id=LONG_CLOSE,
                                      revision_id=2, demand_unit="lots", demand_count=5)
    cancel = OrderExecutionCommand(action="cancel", command_id=204, order_id=LONG_CLOSE)
    commands += tuple(
        OrderExecutionScheduledCommand(
            command=command, event_id=10_000 + command.command_id,
            source_id=20_000 + command.command_id, source_sequence=0,
            economic_at=at, available_at=at, received_at=at,
        )
        for command, at in ((amendment, 16), (cancel, 20))
    )
    result = run_hedge(hedge_case(
        commands=commands, sides=((LONG_CLOSE, "long"), (SHORT_CLOSE, "short")),
        quotes=(_quote(3, 15, -1, 2, 104), _quote(4, 18, -1, 2, 104),
                _quote(5, 23, -1, 1, 104), _quote(6, 24, 1, 2, 106)),
    ))
    reduction_fills = [
        (fill["order_id"], fill["economic_at"], fill["fill_price_ticks"],
         fill["fill_delta_lots"]) for fill in fills(result)
        if fill["order_id"] in (LONG_CLOSE, SHORT_CLOSE)
    ]
    assert reduction_fills == [
        (LONG_CLOSE, 15, 104, 2), (LONG_CLOSE, 18, 104, 2), (SHORT_CLOSE, 24, 106, 2),
    ]
    assert _order_state(result, LONG_CLOSE)[:3] == (4, 0, "Terminal")
    assert hedge_positions(result) == {"long": (6, 100., 1_600), "short": (-4, 110., 800)}
    assert _cash(result) == (101_900, 0)
    assert _risk(result) == pytest.approx((1_069., 1_050., 52.5, 10.5))


def test_hedge_competing_closes_cannot_share_more_than_one_sides_position():
    other = 105
    result = run_hedge(hedge_case(
        commands=(_command(LONG_CLOSE, 13, 0, -1, 7, 104, reduce_only=True),
                  _command(other, 14, 0, -1, 7, 104, reduce_only=True)),
        quotes=(_quote(3, 15, -1, 20, 104),),
        sides=((LONG_CLOSE, "long"), (other, "long")),
    ))
    assert [row["order_id"] for row in fills(result)] == [LONG_ENTRY, SHORT_ENTRY, LONG_CLOSE]
    assert _order_state(result, other)[:3] == (0, 0, "Terminal")
    rejection, = [row for row in reports(result)
                  if row["order_id"] == other and row["report_kind"] == 2]
    assert rejection["reason"] == "pending reduce-only completion requires path-dependent sizing"
    assert hedge_positions(result) == {"long": (3, 100., 2_800), "short": (-6, 110., 0)}
    assert _cash(result) == (102_500, 0)


def test_hedge_pending_reduce_only_restores_exact_side_before_second_fill():
    arguments = dict(commands=(_command(LONG_CLOSE, 13, 0, -1, 4, 104, reduce_only=True),),
                     sides=((LONG_CLOSE, "long"),), feedback=3)
    first = _quote(3, 15, -1, 2, 104)
    prefix = hedge_case(horizon=16, quotes=(first,), **arguments)
    full = hedge_case(quotes=(first, _quote(4, 20, -1, 2, 104)), **arguments)
    schema = "quantbt.test.hedge.pending-reduce.v1"

    def resume(owner):
        owner.append(full, expected_generation=0)
        _advance(owner)
        return owner.result(finalize=True)

    with NativeFinancialStreamSessionV2(prefix) as session:
        _advance(session)
        interim = session.result()
        assert hedge_positions(interim) == {"long": (8, 100., 800), "short": (-6, 110., 0)}
        assert _order_state(interim, LONG_CLOSE)[:3] == (2, 2, "PartiallyFilled")
        packet = session.checkpoint(caller_schema=schema, caller_state=b"pending long")
        warm = resume(session)
    detached, caller = NativeFinancialStreamSessionV2.restore(
        prefix, packet, expected_sha256=sha256(packet).hexdigest(), caller_schema=schema,
    )
    with detached:
        assert caller == b"pending long"
        cold = resume(detached)
    for result in (warm, cold, run_hedge(full)):
        assert hedge_positions(result) == {"long": (6, 100., 1_600), "short": (-6, 110., 0)}
        assert _cash(result) == (101_200, 0)
        assert [(row["economic_at"], row["received_at"]) for row in fills(result)
                if row["order_id"] == LONG_CLOSE] == [(15, 18), (20, 23)]


def test_hedge_wrong_direction_rejected_before_a_result():
    with pytest.raises(ValueError, match=r"(?i)hedge.*(direction|side)|side.*(direction|reduce)"):
        run_hedge(hedge_case(
            commands=(_command(LONG_CLOSE, 13, 0, 1, 2, 104, reduce_only=True),),
            sides=((LONG_CLOSE, "long"),),
        ))
