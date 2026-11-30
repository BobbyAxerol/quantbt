"""Synthetic OMA ordinary-margin oracles on the public native order route."""
from dataclasses import replace

import pytest

from quantbt.core.carry import CarryBundle
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import OrderExecutionCommand
from quantbt.core.risk import MarginParameters
from .test_modeled_immediate_match_frontier import _command, _fills, _quote, _request
from .test_native_maintenance_price_grid import _simulate
from .test_physical_action_partial_cancel import _order_state


def gross(orders, quotes=(), *, opening_lots=0, horizon=60):
    original = _request(False, None).financial
    binding, = original.order_bundle.instruments
    binding = replace(binding, upper_price_ticks=10000, maximum_lots=1000, maker_fees=(), taker_fees=())
    baseline = original.order_bundle.initial_risk
    settlement_fx = tuple(replace(value, value=1.) for value in original.fx)
    profile = replace(baseline.profiles[0], margin=MarginParameters(.2, .05))
    risk = replace(baseline, frame=replace(baseline.frame, fx=settlement_fx), profiles=(profile,))
    book = replace(original.order_bundle, initial_risk=risk, instruments=(binding,),
                   scheduled_commands=orders, opportunities=quotes)
    return FinancialExecutionRequestV1(financial=replace(original, accounts=(0,), as_of=horizon, fx=settlement_fx,
        risk_request=replace(risk, frame=replace(risk.frame, as_of=horizon)),
        opening_balances=((0, 1, (20000, 0, 0, 0, 0, 0, 0)),),
        opening_positions=((0, 0, opening_lots, 100., 0),) if opening_lots else (),
        order_bundle=book, carry_bundle=CarryBundle(())))


def test_four_funded_25000_orders_consume_the_20000_margin_capacity_once():
    commands = tuple(_command(identity, identity, 0, 1, 250, 100) for identity in range(1, 16))
    result = _simulate(gross(commands))
    order = result.native.order_execution
    assert [_order_state(result, identity)[:3] for identity in range(1, 5)] == [(0, 250, "Working")] * 4
    kinds = dict(dict(order.enum_schema)["report_kind"])
    decisions = [(order_id, kinds[code]) for order_id, code in
                 zip(order.report_ids.reshape(-1, 6)[:, 1], order.report_codes.reshape(-1, 2)[:, 0], strict=True)
                 if kinds[code] in {"Accepted", "Rejected"}]
    assert decisions == [(i, "Accepted" if i <= 4 else "Rejected") for i in range(1, 16)]
    assert _fills(result) == []
    assert result.native.posting_count == 0
    assert result.native.risk_summary()["actual"]["units"][0]["position_lots"] == []
    assert result.nav == 20000.


@pytest.mark.parametrize("first_lots,second_lots,realized", [(5, 8, 150), (8, 5, 120)])
def test_two_sell_orders_allocate_against_pre_fill_position(first_lots, second_lots, realized):
    first_id, second_id = (11, 10) if first_lots == 5 else (10, 11)
    commands = tuple(sorted((_command(first_id, 2 if first_id == 10 else 3, 0, -1, first_lots, 110),
                             _command(second_id, 2 if second_id == 10 else 3, 0, -1, second_lots, 120)),
                            key=lambda item: item.economic_at))
    quotes = (_quote(1, 7, -1, first_lots, 110), _quote(2, 10, -1, second_lots, 120))
    result = _simulate(gross(commands, quotes, opening_lots=10))
    assert _fills(result) == [(first_id, 0, 7, -first_lots, "110"), (second_id, 0, 10, -second_lots, "120")]
    rows = result.financial_audit_page("account.position_postings", 0)["rows"]
    assert [(row["before_lots"], row["after_lots"], row["after_average_entry"], row["after_realized_native_count"])
            for row in rows] == [(10, 10 - first_lots, 100., first_lots * 10), (10 - first_lots, -3, 120., realized)]


@pytest.mark.parametrize("first_lots,second_lots", [(5, 8), (8, 5)])
def test_reduce_only_after_first_fill_cannot_sell_more_than_remaining_physical_lots(first_lots, second_lots):
    commands = (_command(10, 2, 0, -1, first_lots, 110), _command(11, 8, 0, -1, second_lots, 120, reduce_only=True))
    quotes = (_quote(1, 7, -1, first_lots, 110), _quote(2, 12, -1, second_lots, 120))
    result = _simulate(gross(commands, quotes, opening_lots=10))
    assert _fills(result) == [(10, 0, 7, -first_lots, "110"), (11, 0, 12, -(10 - first_lots), "120")]
    terminal, = result.financial_audit_page("account.terminal_positions", 0)["rows"]
    assert terminal["lots"] == 0
    assert terminal["realized_native_count"] == first_lots * 10 + (10 - first_lots) * 20


@pytest.mark.parametrize("stage,admission_time,allowed_lots", [
    ("working", 5, 500), ("partial", 9, 500), ("cancel-pending", 11, 500),
    ("cancel-effective", 14, 650), ("other-filled", 20, 650),
])
@pytest.mark.parametrize("extra_lot", [0, 1])
def test_margin_capacity_tracks_the_working_remainder_through_partial_and_cancel(stage, admission_time, allowed_lots, extra_lot):
    a = _command(10, 1, 0, 1, 250, 100)
    b = _command(20, 2, 0, 1, 250, 100)
    cancel = replace(a, command=OrderExecutionCommand(action="cancel", command_id=30, order_id=10),
        event_id=1030, source_id=2030, economic_at=10, available_at=10, received_at=10)
    probe = _command(40, admission_time - 2, 0, 1, allowed_lots + extra_lot, 100)
    commands = [a, b]
    if stage in {"cancel-pending", "cancel-effective", "other-filled"}:
        commands.append(cancel)
    commands.append(probe)
    quotes = ()
    if stage != "working":
        quotes += (_quote(1, 7, 1, 100, 100),)
    if stage == "other-filled":
        quotes += (_quote(2, 17, 1, 250, 100),)
    result = _simulate(gross(tuple(sorted(commands, key=lambda x: x.available_at)), quotes))
    order = result.native.order_execution
    kinds = dict(dict(order.enum_schema)["report_kind"])
    decision = [kinds[code] for ident, code in
                zip(order.report_ids.reshape(-1, 6)[:, 1], order.report_codes.reshape(-1, 2)[:, 0], strict=True)
                if ident == 40 and kinds[code] in {"Accepted", "Rejected"}]
    assert decision == (["Rejected"] if extra_lot else ["Accepted"])
    expected = [] if stage == "working" else [(10, 0, 7, 100, "100")]
    if stage == "other-filled":
        expected.append((20, 0, 17, 250, "100"))
    assert _fills(result) == expected
