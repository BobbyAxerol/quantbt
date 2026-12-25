"""One unit still decides when the account is larger than a double can count.

At 1e8 with units of 1e-8, and at 1e10 with units of 1e-6, two neighbouring
floats are further apart than one unit. The order still depends on the exact
money: Fractions below give the need, and one unit less is a refusal.
"""

from dataclasses import replace
from fractions import Fraction
from hashlib import sha256

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_replay import FinancialCurrency
from quantbt.core.order_execution import OrderExecutionFee
from tests.algorithms_q12110.test_q12110_public import reports
from tests.q12116.test_hedge_order_lifecycle import run_hedge
from tests.q12116.test_modeled_immediate_match_frontier import _command
from tests.q12116.test_oma_ordinary_margin import gross

SHORT = "order risk initial deficit requires a nonreversing risk reduction"
UNRESOLVED = "order risk margin gap is below the resolution of the account values"
LARGE = [(10**5, ".00000001"), (10**6, ".00000001"), (10**7, ".000001"), (10**8, ".000001")]


def book(kind, mark, size, unit, gap, *, fee=0, horizon=20, upper=200):
    """Ten contracts of `size` at 100, 20% margin: cash of size x (1000 - 8 x mark), and the fee."""
    count = (size * (1000 - 8 * Fraction(mark)) + fee) / Fraction(unit)
    assert count.denominator == 1
    if kind == "open":
        orders, lots = (_command(11, 5, 0, 1, 10, 100),), 0
    else:
        orders, lots = tuple(_command(i, t, 0, -1, 1, 120, reduce_only=True) for i, t in ((10, 1), (11, 5))), 10
    fees = (OrderExecutionFee(currency=1, basis="quote_notional", rate="0",
                              minimum_count=int(fee / Fraction(unit))),) if fee else ()
    raw = gross(orders, opening_lots=lots, mark=float(mark), quantum=str(size), horizon=horizon, fees=fees)
    f = raw.financial
    binding = replace(f.order_bundle.instruments[0], upper_price_ticks=upper)
    return replace(raw, financial=replace(
        f, currencies=(f.currencies[0], FinancialCurrency(unit)),
        order_bundle=replace(f.order_bundle, instruments=(binding,)),
        opening_balances=((0, 1, (int(count) + gap, 0, 0, 0, 0, 0, 0)),)))


def answer(result, order=11):
    return next((row["report_kind"], row["reason"]) for row in reports(result) if row["order_id"] == order)


@pytest.mark.parametrize("gap", [-2, -1, 0, 1, 2])
@pytest.mark.parametrize("size,unit", LARGE)
@pytest.mark.parametrize("mark", ["99.1", "99.125", "100.3", "101"])
@pytest.mark.parametrize("kind", ["open", "close"])
def test_one_unit_decides(kind, mark, size, unit, gap):
    kind_, reason = answer(run_hedge(book(kind, mark, size, unit, gap)))
    assert kind_ == (1 if gap >= 0 else 2), reason
    assert reason != UNRESOLVED


@pytest.mark.parametrize("gap", [-1, 0, 1])
@pytest.mark.parametrize("size,unit", LARGE)
def test_a_fee_moves_the_limit_by_its_own_units(size, unit, gap):
    result = run_hedge(book("open", "99.1", size, unit, gap, fee=Fraction(size, 2)))
    assert answer(result) == ((1, None) if gap >= 0 else (2, SHORT))


@pytest.mark.parametrize("gap", [-1, 0])
@pytest.mark.parametrize("size,unit", LARGE)
def test_a_restored_session_decides_the_same(size, unit, gap):
    schema = "quantbt.test.margin.large.v1"
    prefix, full = (book("open", "99.1", size, unit, gap, horizon=h) for h in (3, 20))
    # The order arrives after the cut, so only the restored owner judges it.
    f = prefix.financial
    prefix = replace(prefix, financial=replace(f, order_bundle=replace(f.order_bundle, scheduled_commands=())))
    with NativeFinancialStreamSessionV2(prefix) as session:
        while session.advance_orders() is not None:
            session.submit_orders(())
        packet = session.checkpoint(caller_schema=schema, caller_state=b"")
    cold, _ = NativeFinancialStreamSessionV2.restore(
        prefix, packet, expected_sha256=sha256(packet).hexdigest(), caller_schema=schema)
    with cold:
        cold.append(full, expected_generation=0)
        while cold.advance_orders() is not None:
            cold.submit_orders(())
        restored = cold.result(finalize=True)
    assert answer(restored) == answer(run_hedge(full)) == ((1, None) if gap >= 0 else (2, SHORT))


def averaged(size, unit, gap):
    """Three lots at an average of 302/3, marked at 100; four more at 100 need 7 x 20 x size + the loss of 2 x size."""
    raw = book("open", "100", size, unit, 0)
    f = raw.financial
    count = Fraction(142 * size) / Fraction(unit)
    order = _command(11, 5, 0, 1, 4, 100)
    return replace(raw, financial=replace(
        f, opening_positions=((0, 0, 3, 302 / 3, 0),),
        order_bundle=replace(f.order_bundle, scheduled_commands=(order,)),
        opening_balances=((0, 1, (int(count) + gap, 0, 0, 0, 0, 0, 0)),)))


def test_an_average_price_that_lost_the_unit_is_named_not_guessed():
    """702/7 has no finite decimal. At 7e9 its float is wrong by more than one unit of the money."""
    def seen(gap):
        return answer(run_hedge(averaged(10**7, ".00000001", gap)))

    assert [seen(gap) for gap in (-1, 0, 1)] == [(2, UNRESOLVED)] * 3
    # Money beyond that error decides as usual, on both sides.
    assert seen(10**4) == (1, None)
    assert seen(-10**4) == (2, SHORT)


@pytest.mark.parametrize("gap", [-1, 0, 1])
def test_the_same_average_decides_in_an_ordinary_account(gap):
    result = run_hedge(averaged(10**3, ".000001", gap))
    assert answer(result) == ((1, None) if gap >= 0 else (2, SHORT))
