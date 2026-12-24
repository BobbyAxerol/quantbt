"""A maker rebate funds a later order only after its fill posts.

One netting wallet, 5% initial margin, 100.00 per lot, taker fee 1.00 per fill.
A bids for four lots post-only and earns 2.00 per lot when filled. B is an IOC
for eight or ten lots at t20. With A pending or filled, B needs
5.00 x (5 lots + 9 lots) + 1.00 = 71.00 of posted money.
"""

from dataclasses import replace

import pytest

from quantbt.core.carry import CarryBundle
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import OrderExecutionFee
from tests.algorithms_q12110.test_q12110_public import reports
from tests.q12116.test_hedge_order_lifecycle import _cash, hedge_case, run_hedge
from tests.q12116.test_modeled_immediate_match_frontier import _command, _quote
from tests.q12116.test_oma_joint_funding_risk import _rows
from tests.q12116.test_order_funding_collisions import restart

A, B = 201, 302


def request(posted, rebate_at, held, *, horizon=40, reverse=False):
    """posted: cents in the wallet when B arrives; held: the open lot of B's symbol.

    reverse: B crosses the held lot instead of adding to it.
    """
    # Adding needs eight lots. Crossing the held lot needs ten for the same size.
    side, lots = (-held, 10) if reverse else (held, 8)
    opening = posted + 200 - (800 if rebate_at < 20 else 0)

    def on(symbol, row):
        if hasattr(row, "command"):
            return replace(row, command=replace(row.command, symbol=symbol))
        return replace(row, symbol=symbol)

    maker = on(0, _command(A, 11, 0, 1, 4, 100, tif="gtc"))
    commands = [
        on(0, _command(101, 1, 0, 1, 1, 100, tif="gtc")),
        on(1, _command(102, 3, 0, held, 1, 100, tif="gtc")),
        replace(maker, command=replace(maker.command, post_only=True)),
        on(1, _command(B, 20, 0, side, lots, 100, tif="ioc")),
    ]
    prints = [
        _quote(1, 2, 1, 1, 100),
        on(1, _quote(2, 4, held, 1, 100)),
        replace(_quote(21, rebate_at, 1, 4, 100), role="maker"),
        on(1, _quote(31, 20, side, lots, 100)),
    ]
    financial = hedge_case(horizon=horizon, cash=opening).financial
    book = financial.order_bundle
    (first,) = book.instruments
    (mark,) = book.initial_risk.frame.marks
    marks = (replace(mark, value=100.0),) * 2
    rebate = OrderExecutionFee(currency=0, basis="native_per_lot", rate="-2", minimum_count=0)
    book = replace(
        book,
        instruments=(
            replace(first, symbol=0, instrument=0, maker_fees=(rebate,)),
            replace(first, symbol=1, instrument=1),
        ),
        initial_risk=replace(book.initial_risk, frame=replace(book.initial_risk.frame, marks=marks)),
        scheduled_commands=tuple(row for row in commands if row.available_at <= horizon),
        opportunities=tuple(sorted((row for row in prints if row.available_at <= horizon), key=lambda row: row.available_at)),
    )
    risk = financial.risk_request
    financial = replace(
        financial,
        order_bundle=book,
        marks=marks,
        instruments=(financial.instruments[0],) * 2,
        carry_bundle=CarryBundle(()),
        risk_request=replace(risk, frame=replace(risk.frame, marks=marks)),
    )
    return FinancialExecutionRequestV1(financial=financial), side * lots


def outcome(result):
    lots = {row["instrument"]: row["lots"] for row in _rows(result, "account.terminal_positions")}
    filled = sum(row["fill_delta_lots"] for row in reports(result) if row["order_id"] == B)
    return sum(_cash(result)), lots.get(0, 0), lots.get(1, 0), abs(filled)


@pytest.mark.parametrize("posted", (7099, 7100, 7101))
@pytest.mark.parametrize("rebate_at", (18, 22))
@pytest.mark.parametrize("held,reverse", ((1, False), (-1, False), (1, True), (-1, True)))
def test_only_a_posted_rebate_funds_the_next_order(posted, rebate_at, held, reverse):
    raw, signed = request(posted, rebate_at, held, reverse=reverse)
    accepted = posted >= 7100
    # Rebate 800 reaches the wallet either way. Only its clock differs.
    cash = posted + (800 if rebate_at > 20 else 0) - 100 * accepted
    expected = cash, 5, held + signed * accepted, abs(signed) * accepted
    assert outcome(run_hedge(raw)) == expected


@pytest.mark.parametrize("posted", (7099, 7100))
@pytest.mark.parametrize("cut", (19, 21))
def test_restore_keeps_the_unposted_rebate_out(posted, cut):
    full, signed = request(posted, 22, 1)
    prefix, _ = request(posted, 22, 1, horizon=cut)
    accepted = posted == 7100
    expected = posted + 800 - 100 * accepted, 5, 1 + signed * accepted, 8 * accepted
    assert outcome(restart(prefix, full)) == expected
