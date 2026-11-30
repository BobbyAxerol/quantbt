"""Synthetic OMA ordinary-margin oracles on the public native order route."""
from dataclasses import replace

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_observations import FinancialObservationPlan
from quantbt.core.financial_replay import FinancialInstrument
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import OrderExecutionCommand, OrderExecutionFee
from quantbt.core.risk import MarginParameters, RiskCommitment
from tests.risk_q12107.support import balance, fill, public, request
from .test_modeled_immediate_match_frontier import _command, _fills, _quote, _request
from .test_native_maintenance_price_grid import _grid_request, _simulate
from .test_physical_action_durable_receipts import _advance
from .test_physical_action_partial_cancel import _order_state


MINUTE = 60_000_000_000


def gross(orders, quotes=(), *, opening_lots=0, horizon=60, mark=100., quantum="1", fees=()):
    original = _request(False, None).financial
    binding, = original.order_bundle.instruments
    binding = replace(binding, upper_price_ticks=10000, maximum_lots=1000, quantity_quantum=quantum,
                      maker_fees=fees, taker_fees=fees)
    baseline = original.order_bundle.initial_risk
    maximum_age = max(horizon, 1000)
    settlement_fx = tuple(replace(value, value=1., maximum_age_ns=maximum_age) for value in original.fx)
    marks = (replace(original.marks[0], value=mark, maximum_age_ns=maximum_age),)
    profile = replace(baseline.profiles[0], maximum_age_ns=maximum_age, margin=MarginParameters(.2, .05))
    risk = replace(baseline, frame=replace(baseline.frame, fx=settlement_fx, marks=marks), profiles=(profile,))
    book = replace(original.order_bundle, initial_risk=risk, instruments=(binding,),
                   scheduled_commands=orders, opportunities=quotes)
    return FinancialExecutionRequestV1(financial=replace(original, accounts=(0,), as_of=horizon, fx=settlement_fx, marks=marks,
        risk_request=replace(risk, frame=replace(risk.frame, as_of=horizon)),
        opening_balances=((0, 1, (20000, 0, 0, 0, 0, 0, 0)),),
        opening_positions=((0, 0, opening_lots, 100., 0),) if opening_lots else (),
        instruments=(replace(original.instruments[0], quantity_quantum=quantum),),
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


@pytest.mark.parametrize("first_lots,second_lots", [(5, 8), (8, 5)])
def test_native_rejects_concurrent_reduce_only_when_full_completion_would_reverse(first_lots, second_lots):
    commands = (_command(10, 2, 0, -1, first_lots, 110, reduce_only=True),
                _command(11, 3, 0, -1, second_lots, 120, reduce_only=True))
    quotes = (_quote(1, 7, -1, first_lots, 110), _quote(2, 10, -1, second_lots, 120))
    result = _simulate(gross(commands, quotes, opening_lots=10))
    assert _order_state(result, 11)[:3] == (0, 0, "Terminal")
    assert "pending reduce-only completion requires path-dependent sizing" in result.native.order_execution.report_reasons
    assert _fills(result) == [(10, 0, 7, -first_lots, "110")]
    terminal, = result.financial_audit_page("account.terminal_positions", 0)["rows"]
    assert terminal["lots"] == 10 - first_lots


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


def test_order_loss_uses_projected_mark_while_fee_posts_only_on_the_actual_fill():
    candidate = _command(10, 1, 0, 1, 125, 2000)
    fee = OrderExecutionFee(currency=1, basis="native_per_lot", rate="0", minimum_count=2)
    pending_request = gross((candidate,), mark=1980., quantum="0.1", fees=(fee,))
    pending = _simulate(pending_request)
    assert _order_state(pending, 10)[:3] == (0, 125, "Working")
    assert pending.nav == 20000.
    assert pending.financial_audit_page("account.fees", 0)["rows"] == []
    financial = pending_request.financial
    projection = request(fx=(1., 1.), marks=(1980.,), instruments=financial.instruments,
        opening_balances=(balance(currency=1, available=20000),),
        commitments=(RiskCommitment(10, 0, (fill(31, 0, 125, at_price=2000),)),))
    projected_actual, risk = public(projection)
    assert projected_actual.nav == 20000. and projected_actual.native.posting_count == 0
    assert risk["projected"]["snapshot"]["units"][0]["nav"] == 19750.
    done = _simulate(gross((candidate,), (_quote(1, 7, 1, 125, 2000),), mark=1980., quantum="0.1", fees=(fee,)))
    assert _fills(done) == [(10, 0, 7, 125, "2000")]
    assert done.nav == 19748.
    posted, = done.financial_audit_page("account.fees", 0)["rows"]
    assert (posted["currency"], posted["count"]) == (1, 2)


@pytest.mark.parametrize("available_offset,expected", [(1, "Rejected"), (3, "Accepted")])
def test_action_uses_mark_availability_between_coarse_valuation_samples(available_offset, expected):
    at = MINUTE
    submitted = _command(10, at, 0, 1, 250, 100)
    root = gross((submitted,), horizon=4 * at).financial
    mark = CarryEvent(500, "mark", (0, 4 * at), at - 1, at + available_offset, 500, 0,
                      reference="20", received_at=at + 8)
    result = _simulate(FinancialExecutionRequestV1(financial=replace(root, carry_bundle=CarryBundle((mark,)),
        observation_plan=FinancialObservationPlan(opening_at=0, grid_times=(3 * at,)))))
    order = result.native.order_execution
    kinds = dict(dict(order.enum_schema)["report_kind"])
    outcome = [(kinds[code], tuple(clocks)) for code, clocks in
               zip(order.report_codes.reshape(-1, 2)[:, 0], order.report_times.reshape(-1, 3), strict=True)
               if kinds[code] in {"Accepted", "Rejected"}]
    assert outcome == [(expected, (at + 2, at + 2, at + 5))]
    assert result.nav == 20000. and _fills(result) == []
    history = result.observation_history
    assert [int(clock[0]) for clock, kind in zip(history.buffers["clocks"], history.buffers["kinds"], strict=True)
            if kind == 4] == [3 * at]


def test_partial_native_recovery_can_improve_margin_and_leave_a_residual_deficit():
    def at_horizon(horizon):
        req = _grid_request(False, 103, horizon=horizon, committed_risk=True)
        with NativeFinancialStreamSessionV2(req) as owner:
            _advance(owner)
            return owner.result(finalize=True)

    def risk_numbers(result):
        unit = result.native.risk_summary()["actual"]["units"][0]
        return unit["eligible_collateral"], unit["maintenance_margin"], unit["maintenance_shortfall"]

    before, after = at_horizon(10), at_horizon(12)
    assert risk_numbers(before) == (240., 270., 30.)
    assert risk_numbers(after) == (120., 135., 15.)
    assert _fills(before) == []
    assert _fills(after) == [(103, 0, 11, -1, "100")]
    fee, = after.financial_audit_page("account.fees", 0)["rows"]
    assert (fee["currency"], fee["count"]) == (1, 50)


def test_opposing_orders_at_one_way_limit_do_not_hold_two_sides_as_actual_positions():
    commands = (_command(10, 1, 0, 1, 1000, 100), _command(20, 2, 0, -1, 1000, 100))
    result = _simulate(gross(commands))
    assert [_order_state(result, i)[:3] for i in (10, 20)] == [(0, 1000, "Working")] * 2
    assert _fills(result) == [] and result.native.posting_count == 0
    unit = result.native.risk_summary()["actual"]["units"][0]
    assert unit["nav"] == 20000. and unit["position_lots"] == [] and unit["initial_margin"] == 0.


def test_inverse_gross_initial_margin_and_unrealized_loss_use_coin_units():
    req = request(instruments=(FinancialInstrument(0, "1", multiplier="1000", product="inverse"),),
        marks=(8000.,), opening_positions=((0, 0, 1, 10000., 0),), opening_balances=(balance(available=.1),))
    result, report = public(req)
    actual, = report["actual"]["units"]
    assert actual["gross_exposure"] == pytest.approx(.125)
    assert actual["initial_margin"] == pytest.approx(.025)
    assert actual["nav"] == pytest.approx(.075)
    assert result.native.posting_count == 0
