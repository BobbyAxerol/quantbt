"""An old bill changes at the next fixing, after a reversal through zero."""

from dataclasses import replace
from hashlib import sha256

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_outcome_source import build_financial_outcome_source
from quantbt.core.financial_outcomes import produce_financial_outcomes
from quantbt.core.financial_replay import FinancialOperation
from quantbt.core.financial_stream_binding import FinancialInputClockV2
from tests.q12116.test_ag_funding_cutoff import _rows
from tests.q12116.test_funding_clock_and_identity import _tape, _replay


def _request(cut, direction, rate, swap, receipt):
    def trade(key, when, quantity, price):
        return FinancialOperation(
            key,
            key,
            "position_fill",
            (0, 0, quantity * direction),
            when,
            when,
            price=price,
        )

    trades = (trade(1, 2, 4, "100"), trade(2, 8, -7, "102"), trade(3, 14, 3, "99"))
    first = CarryEvent(
        101,
        "funding_entitlement",
        (0, 0, 4 * direction),
        5,
        5,
        501,
        0,
        reference="100",
        causes=(1,),
    )
    bill = CarryEvent(
        102, "funding_payment", (101,), 6, 6, 501, 1, rate="0.01", causes=(101,)
    )
    change = CarryEvent(
        105,
        "funding_correction",
        (102,),
        12,
        12,
        501,
        2,
        rate=rate,
        revision=1,
        received_at=receipt,
        causes=(102,),
    )
    second = CarryEvent(
        201,
        "funding_entitlement",
        (0, 0, -3 * direction),
        12,
        12,
        502,
        0,
        reference="200",
        causes=(2,),
    )
    # The second payment arrives after both positions are flat.
    payment = CarryEvent(
        202,
        "funding_payment",
        (201,),
        15,
        15,
        502,
        1,
        rate="0.02",
        received_at=16,
        causes=(201,),
    )
    same = (second, change) if swap else (change, second)
    events = (first, bill, *same, payment)
    return replace(
        _tape(cut),
        operations=tuple(t for t in trades if t.available_at <= cut),
        carry_bundle=CarryBundle(tuple(e for e in events if e.available_at <= cut)),
    )


@pytest.mark.parametrize("direction", [-1, 1])
@pytest.mark.parametrize("rate,cost", [("-0.01", -4), ("0", 0), ("0.03", 12)])
@pytest.mark.parametrize("swap", [False, True])
@pytest.mark.parametrize("receipt", [13, 18])
@pytest.mark.parametrize("cut", [11, 12, 14])
def test_correct_old_bill_during_new_fixing(direction, rate, cost, swap, receipt, cut):
    def request(at):
        return _request(at, direction, rate, swap, receipt)

    prefix = request(cut)
    full = request(20)
    with NativeFinancialStreamSessionV2(prefix) as original:
        assert original.advance_orders() is None
        checkpoint = original.checkpoint(
            caller_schema="two-fixes", caller_state=b"next"
        )
    restored, state = NativeFinancialStreamSessionV2.restore(
        prefix,
        checkpoint,
        expected_sha256=sha256(checkpoint).hexdigest(),
        caller_schema="two-fixes",
    )
    with restored:
        assert state == b"next"
        clocks = (
            (FinancialInputClockV2(operation_id=3, source_id=3, source_sequence=0),)
            if cut < 14
            else ()
        )
        restored.append(full, expected_generation=0, financial_clocks=clocks)
        assert restored.advance_orders() is None
        cold = restored.result(finalize=True)
    for result in (_replay(full), cold):
        assert not any(result.native.position_lots)
        # This page holds the latest bill revision per payment, including
        # the original entitlement, while cash posts only the difference.
        assert sorted(
            (r["entitlement"], r["revision"], r["amount"])
            for r in _rows(result, "carry.funding_payments")
        ) == [
            (101, 1, -cost * direction),
            (201, 0, 12 * direction),
        ]
        assert result.nav == 1000 + (8 + 9 - cost + 12) * direction
        assert result.closed_outcomes()["status"] == "available"
        rows = produce_financial_outcomes(
            result, build_financial_outcome_source(result)
        ).ledger.records
        assert [
            (row.gross_pnl, row.allocated_funding_cost, row.net_pnl) for row in rows
        ] == [
            (8 * direction, cost * direction, (8 - cost) * direction),
            (9 * direction, -12 * direction, 21 * direction),
        ]
