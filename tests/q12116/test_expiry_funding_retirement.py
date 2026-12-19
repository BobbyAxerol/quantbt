"""Funding correction receipts can straddle the retirement of a working GTC order."""

from dataclasses import replace

import pytest

from tests.q12116.test_product_order_expiry import (
    _balances,
    _claim,
    _rows,
    _run,
    expiry_request,
)


@pytest.mark.parametrize("cross", [False, True])
@pytest.mark.parametrize("late", [False, True])
@pytest.mark.parametrize("received", [15, 18, 20])
@pytest.mark.parametrize("rate,bill", [("0.01", -3), ("0.03", -9)])
def test_corrected_bill_survives_retirement(cross, late, received, rate, bill):
    request, plan = expiry_request(21, cross=cross, late=late)
    financial = request.financial
    events = tuple(
        replace(e, rate=rate, received_at=received) if e.event_id == 1005 else e
        for e in financial.carry_bundle.events
    )
    out = _run(
        replace(
            request,
            financial=replace(
                financial, carry_bundle=replace(financial.carry_bundle, events=events)
            ),
        ),
        plan,
    )
    assert [
        (e["lots"], e["entitlement_id"]) for e in _rows(out, "carry.entitlements")
    ] == [(3, 1001)]
    assert [
        (e["amount"], e["revision"]) for e in _rows(out, "carry.funding_payments")
    ] == [(bill, 1)]
    assert _claim(out) == (16, 11, 0)
    assert _balances(out)[0, 1] == (96 + bill, 0, 11, 0)
    assert all(r["lots"] == 0 for r in _rows(out, "account.terminal_positions"))
    orders = out.native.order_execution
    (report_index,) = [
        report_index
        for report_index, x in enumerate(orders.report_reasons)
        if x == "PRODUCT_EXPIRY_RETIREMENT"
    ]
    assert orders.report_times.reshape(-1, 3)[report_index].tolist() == [
        16,
        16 + int(late),
        18,
    ]
    assert orders.order_quantities.reshape(-1, 8)[0].tolist()[:6] == [4, 4, 2, 2, 0, 0]
    operations = [
        r for r in _rows(out, "account.operations") if r["parent_row"] is None
    ]
    (settle,) = [r for r in operations if r["kind"] == "PositionSettlement"]
    (release,) = [
        r
        for r in operations
        if r["kind"] == "Release" and r["causation_id"] == settle["operation_id"]
    ]
    assert release["available_at"] == settle["available_at"] == 16 + int(late)
