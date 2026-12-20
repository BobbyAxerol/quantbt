"""A fee wallet is revalued twice without replacing the initial FX snapshot."""

from dataclasses import replace
from hashlib import sha256

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_replay import (
    FinancialCurrency,
    FinancialOperation,
    FinancialPrice,
)
from tests.q12116.test_ag_funding_cutoff import _rows
from tests.q12116.test_funding_clock_and_identity import _replay, _tape


def _snapshot(cut, events):
    data = _tape(cut)
    trade = FinancialOperation(
        1,
        1,
        "position_fill",
        (0, 0, 4),
        5,
        5,
        price="110",
        fees=((1, 5, 901), (1, -2, 902)),
    )
    return replace(
        data,
        opening_balances=(*data.opening_balances, (0, 1, (30, 0, 0, 0, 0, 0, 0))),
        currencies=(*data.currencies, FinancialCurrency("1")),
        fx=(*data.fx, FinancialPrice(3.0, 0, 0, revision=1, maximum_age_ns=100)),
        operations=(trade,),
        carry_bundle=CarryBundle(
            tuple(row for row in events if row.available_at <= cut)
        ),
    )


def _check(out, rate):
    assert [(r["currency"], r["count"]) for r in _rows(out, "account.fees")] == [
        (1, 5),
        (1, -2),
    ]
    assert {
        r["currency"]: (r["available"], r["reserved"])
        for r in _rows(out, "account.terminal_balances")
    } == {0: (1000, 0), 1: (27, 0)}
    assert out.nav == 1000 + 27 * rate


@pytest.mark.parametrize("late_rate", [9, 99])
@pytest.mark.parametrize("delay", [0, 4])
def test_revalue_fees_across_successive_restores(late_rate, delay):
    events = (
        CarryEvent(
            711,
            "fx",
            (1, 100),
            10,
            15,
            710,
            2,
            reference="5",
            revision=2,
            received_at=15 + delay,
        ),
        CarryEvent(
            712,
            "fx",
            (1, 100),
            22,
            25,
            710,
            3,
            reference=str(late_rate),
            revision=3,
            received_at=25 + delay,
        ),
    )
    root = _snapshot(14, events)
    owner = NativeFinancialStreamSessionV2(root)
    for i, (cut, rate) in enumerate(
        [(14, 3), (15, 5), (24, 5), (25, late_rate), (30, late_rate)]
    ):
        req = _snapshot(cut, events)
        if i:
            owner.append(req, expected_generation=i - 1)
        with owner:
            assert owner.advance_orders() is None
            _check(owner.result(finalize=cut == 30), rate)
            _check(_replay(req), rate)
            if cut == 30:
                return
            packet = owner.checkpoint(caller_schema="fx-path", caller_state=bytes([i]))
        owner, state = NativeFinancialStreamSessionV2.restore(
            root,
            packet,
            expected_sha256=sha256(packet).hexdigest(),
            caller_schema="fx-path",
        )
        assert state == bytes([i])
