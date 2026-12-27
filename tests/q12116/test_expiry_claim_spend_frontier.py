"""Separate GTC reserve release from settlement of an outstanding expiry claim."""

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


@pytest.mark.parametrize("cross", [False, True])
@pytest.mark.parametrize("late", [False, True])
@pytest.mark.parametrize("at", [15, 16, 17, 18, 19, 20])
@pytest.mark.parametrize("units", [85, 86, 90, 91])
def test_only_released_or_paid_cash_can_fund_an_fx_sale(cross, late, at, units):
    req, plan = expiry_request(21, cross=cross, late=late)
    data = req.financial
    sale = FinancialOperation(
        50,
        50,
        "spot_fill",
        (0, 1, 0, -units),
        at,
        at,
        price="3",
        fees=((0, 1, 702),),
        definition_revision=1,
    )
    req = replace(req, financial=replace(data, operations=(*data.operations, sale)))
    # Starting with 100, the two fills cost 2 in fees and the revised
    # funding bill costs 6. Exits at 95 and 98 lose 7. GTC holds
    # keep some of the remaining 85 locked until actual retirement.
    release = 16 + int(late)
    if at < release or units > 85 + 5 * (at >= 19):
        with pytest.raises(
            ValueError, match=r"InsufficientSpendable; failed_operation=Some\(50\)"
        ) as error:
            _run(req, plan)
        for table in ("account.operations", "account.cash_postings"):
            assert all(
                row["operation_id"] != 50
                for row in _native_rows(error.value.quantbt_financial_partial, table)
            )
        return
    out = _run(req, plan)
    assert sorted((r["currency"], r["count"]) for r in _rows(out, "account.fees")) == [
        (0, 1),
        (1, 1),
        (1, 1),
        (1, 3),
    ]
    assert [
        (r["amount"], r["revision"]) for r in _rows(out, "carry.funding_payments")
    ] == [(-6, 1)]
    assert _claim(out) == (16, 11, 0)
    assert _balances(out) == {
        (0, 0): (999 + 3 * units, 0, 0, 0),
        (0, 1): (90 - units, 0, 11, 0),
        (1, 0): (1000, 0, 0, 0),
        (1, 1): (105, 0, 0, 0),
    }
    assert (
        out.native.order_execution.report_reasons.count("PRODUCT_EXPIRY_RETIREMENT")
        == 1
    )
    operations = [
        r for r in _rows(out, "account.operations") if r["parent_row"] is None
    ]
    (expiry,) = [row for row in operations if row["kind"] == "PositionSettlement"]
    (released,) = [
        row
        for row in operations
        if row["kind"] == "Release" and row["causation_id"] == expiry["operation_id"]
    ]
    assert released["available_at"] == release
    (sale_row,) = [r for r in operations if r["operation_id"] == 50]
    assert operations.index(released) < operations.index(sale_row)
    if units > 85:
        (paid,) = [r for r in operations if r["kind"] == "SettleReceivable"]
        assert (paid["available_at"], paid["count"]) == (19, 5)
        assert operations.index(paid) < operations.index(sale_row)
