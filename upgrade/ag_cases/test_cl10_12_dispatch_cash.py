"""Independent money and clock controls for the CL10 and CL12 handoffs."""
from dataclasses import replace
from fractions import Fraction

import pytest

from tests.algorithms_q12110.test_q12110_public import balances, reports
from tests.q12116.test_hedge_order_lifecycle import run_hedge
from tests.q12116.test_modeled_immediate_match_frontier import _command, _quote
from tests.q12116.test_oma_ordinary_margin import gross
from tests.q12116.test_oma_risk_recovery import cancel
from tests.q12116.test_order_depth_cash_path import fee
from tests.q12116.test_order_funding_collisions import restart
from tests.q12116.test_seeded_owner_priority import amend


@pytest.mark.parametrize("side", (-1, 1))
@pytest.mark.parametrize("cut", (14, 15, 16, 17))
@pytest.mark.parametrize("gap", (-1, 0))
def test_cancel_reassigns_print_with_an_additional_fee(side, cut, gap):
    # The cancel precedes the print at 14. Order 11 receives a lot, so
    # two paid minimum fees and two pending fees cover 14 lots at t15.
    cash = (4 + 2 + 8) * 20 + 2 + 2 + gap
    commands = (
        _command(10, 1, 0, side, 6, 100),
        _command(11, 2, 0, side, 3, 100),
        cancel(30, 10, 12),
        _command(20, 13, 0, side, 8, 100),
        amend(40, 11, 13, 1),
    )
    quotes = (_quote(1, 6, side, 3, 100), _quote(2, 14, side, 1, 100), _quote(3, 20, side, 9, 100))

    def request(end):
        plan = gross(commands, tuple(q for q in quotes if q.available_at <= end),
                     horizon=end, fees=(fee(1, 1),))
        book = plan.financial.order_bundle
        profile = replace(book.profile, cancel_latency_ns=2, amend_latency_ns=2)
        return replace(plan, financial=replace(
            plan.financial, order_bundle=replace(book, profile=profile),
            opening_balances=((0, 1, (cash, 0, 0, 0, 0, 0, 0)),),
        ))

    full = request(60)
    warm = run_hedge(full)
    cold = restart(request(cut), full)
    rows = reports(cold)
    assert rows == reports(warm)
    assert balances(cold) == balances(warm)
    first = next(r for r in rows if r["order_id"] == 20)
    assert (first["report_kind"], first["economic_at"], first["received_at"]) == (1 if gap == 0 else 2, 15, 18)
    fills = [(r["order_id"], r["fill_delta_lots"]) for r in rows if r["fill_delta_lots"]]
    assert fills == [(10, 3), (11, 1)] + ([(20, 8)] if gap == 0 else [])
    assert tuple(balances(cold)[0, 1][:2]) == (cash - len(fills), 0)


@pytest.mark.parametrize("side", (-1, 1))
@pytest.mark.parametrize("spare", (0, 1))
@pytest.mark.parametrize("parts", ((1, 3), (1, 1, 1, 1)))
def test_remainder_bounds_realized_cash_and_fees_separately(side, spare, parts):
    commands = (
        _command(10, 2, 0, -side, 4, 100 + 3 * side, reduce_only=True),
        _command(11, 8, 0, side, 1, 100 + 2 * side),
    )
    stop = 100 + 3 * side
    quotes = (_quote(1, 20, side, 1, 100 + 2 * side),) + tuple(
        _quote(i + 2, 40 + 2 * i, -side, n, stop) for i, n in enumerate(parts)
    )
    plan = gross(commands, quotes, opening_lots=6 * side, mark=200. if side == 1 else 10.,
                 fees=(fee(1, 3),))
    out = run_hedge(replace(plan, financial=replace(
        plan.financial, opening_balances=((0, 1, (3 + spare, 0, 0, 0, 0, 0, 0)),),
    )))
    gain = Fraction(19, 7)
    # Three lots left after the first close. The smallest aggregate
    # settlement and the largest aggregate fee use different partitions.
    splits = ((3,), (2, 1), (1, 2), (1, 1, 1))
    hold = max(len(p) * 3 for p in splits) - min(sum(round(n * gain) for n in p) for p in splits)
    assert hold == 1
    done = parts if spare >= hold else ()
    rows = reports(out)
    assert tuple(r["fill_delta_lots"] for r in rows if r["order_id"] == 10 and r["fill_delta_lots"]) == done
    assert [r["reason"] for r in rows if r["reason"]] == ([] if done else ["INSUFFICIENT_NATIVE_CURRENCY"])
    assert tuple(balances(out)[0, 1][:2]) == (spare + sum(round(n * gain) - 3 for n in done), 0)
