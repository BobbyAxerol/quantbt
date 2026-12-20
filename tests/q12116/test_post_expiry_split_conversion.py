"""At expiry, a second conversion sees only the cash left after actual payment."""

from dataclasses import replace

import pytest

from quantbt.core.financial_replay import FinancialOperation
from tests.q12116.test_product_order_expiry import (
    _balances,
    _claim,
    _native_rows,
    _rows,
    _run,
    expiry_request,
)


def _convert(key, at, amount):
    return FinancialOperation(
        key,
        key,
        "spot_fill",
        (0, 1, 0, -amount),
        at,
        at,
        price="3",
        fees=((0, 1, 700 + key),),
        definition_revision=1,
    )


@pytest.mark.parametrize("cross", [False, True])
@pytest.mark.parametrize("late", [False, True])
@pytest.mark.parametrize("overpaid", [True, False])
@pytest.mark.parametrize("first", [1, 85])
@pytest.mark.parametrize("excess", [-1, 0, 1])
def test_split_conversion_after_revision(cross, late, overpaid, first, excess):
    # Correction costs 3. Original partial payment of 8 or 5 revises
    # to a net claim of 5 or 8. Final payment transfers the difference.
    interim = 85 + (8 if overpaid else 5) - 3
    delta = -3 if overpaid else 3
    limit = interim + delta
    first_sale = _convert(50, 24, first)
    second_sale = _convert(51, 25, limit - first + excess)

    def replay(end, *sales):
        req, plan = expiry_request(end, cross=cross, late=late, overpaid=overpaid)
        data = req.financial
        req = replace(
            req, financial=replace(data, operations=(*data.operations, *sales))
        )
        return _run(req, plan)

    before = replay(24, first_sale)
    assert _balances(before)[0, 1] == (
        interim - first,
        0,
        max(delta, 0),
        max(-delta, 0),
    )
    assert _claim(before) == (5 if overpaid else 8, delta, 1)
    if excess > 0:
        baseline = replay(25, first_sale)
        with pytest.raises(ValueError, match="InsufficientSpendable") as caught:
            replay(25, first_sale, second_sale)
        assert caught.value.failed_operation == 51
        partial = caught.value.quantbt_financial_partial
        for table in (
            "account.terminal_balances",
            "account.fees",
            "account.cash_postings",
            "account.operations",
        ):
            assert _native_rows(partial, table) == _native_rows(baseline.native, table)
        return
    final = replay(25, first_sale, second_sale)
    assert _balances(final)[0, 1] == (-excess, 0, 0, 0)
    assert _balances(final)[0, 0] == (998 + 3 * (limit + excess), 0, 0, 0)
    assert _claim(final) == (5 if overpaid else 8, 0, 1)
    payment = "SettlePayable" if overpaid else "SettleReceivable"
    assert [
        (r["kind"], r.get("count"))
        for r in _rows(final, "account.operations")
        if r["available_at"] == 25 and r["parent_row"] is None
    ] == [(payment, 3), ("SpotFill", None)]
