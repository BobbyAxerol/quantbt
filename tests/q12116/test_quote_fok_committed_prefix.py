"""A failed quote FOK must roll back just its own staged liquidity and money."""

from dataclasses import replace
from hashlib import sha256

import pytest

from quantbt import QuantBTEndpoint
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.order_execution import OrderExecutionFee
from tests.liquidity_q12109.test_public_depth import (
    book_event,
    fills,
    place,
    request,
)

from .test_depth_quote_fok_residual import _audited
from .test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA, _advance


def _tape(minimum, tif, delta, first):
    def owned(order, account, **changes):
        return replace(
            order, command=replace(order.command, account=account, **changes)
        )

    # The first IOC has already paid for one of the two best asks.
    commands = [
        owned(place(10, 2, lots=1, tif="ioc", price=100), 1 - first),
        owned(
            place(11, 3, tif=tif, price=103),
            first,
            demand_unit="quote_fee_inclusive",
            demand_count=405 + 3 * minimum + delta,
        ),
        owned(place(12, 4, lots=4, tif="fok", price=103), 1 - first),
        owned(place(13, 5, lots=8, tif="ioc", price=103), first),
    ]
    levels = ((-1, 100, 2), (-1, 101, 2), (-1, 103, 3))
    raw = request([book_event(1, 1, levels=levels)], commands)
    book = raw.order_bundle
    charges = (
        OrderExecutionFee(
            currency=0, basis="quote_notional", rate="0", minimum_count=minimum
        ),
    )
    asset = replace(book.instruments[0], maker_fees=charges, taker_fees=charges)
    return replace(
        raw,
        accounts=(0, 1),
        opening_balances=tuple(
            (account, currency, (amount, 0, 0, 0, 0, 0, 0))
            for account in (0, 1)
            for currency, amount in ((0, 20000), (1, 0))
        ),
        order_bundle=replace(book, instruments=(asset,)),
    )


def _check(result, minimum, tif, delta, first):
    # Residual 102 + fee can fund another lot at 100, so the short
    # budget is not dust under this profile's quote FOK rule.
    rollback = delta < 0 and tif == "fok"
    winner = 12 if rollback else 11
    expected = [(10, 100, 1), (winner, 100, 1), (winner, 101, 2)]
    if delta < 0 and tif == "ioc":
        expected += [(13, 103, 3)]
        spend = (611 + 3 * minimum, 100 + minimum)
        lots = (6, 1)
    else:
        expected += [(winner, 103, 1), (13, 103, 2)]
        if rollback:
            spend = (206 + minimum, 505 + 4 * minimum)
            lots = (2, 5)
        else:
            spend = (611 + 4 * minimum, 100 + minimum)
            lots = (6, 1)
    assert fills(result) == expected
    order = result.native.order_execution
    liquidity = order.liquidity
    assert (
        dict(zip(liquidity.counter_names, liquidity.counters, strict=True))[
            "lots_consumed"
        ]
        == 7
    )
    rejected = [
        ids[1]
        for ids, reason in zip(
            order.report_ids.reshape(-1, 6), order.report_reasons, strict=True
        )
        if reason == "FOK_INSUFFICIENT_ELIGIBLE_QUANTITY"
    ]
    assert rejected == [11 if rollback else 12]
    balances = result.financial_audit_page("account.terminal_balances", 0)["rows"]
    assert len(balances) == 4
    assert {
        (r["account"], r["currency"]): (r["available"], r["reserved"]) for r in balances
    } == {
        (first, 0): (20000 - spend[0], 0),
        (first, 1): (lots[0], 0),
        (1 - first, 0): (20000 - spend[1], 0),
        (1 - first, 1): (lots[1], 0),
    }
    fees = result.financial_audit_page("account.fees", 0)["rows"]
    assert [row["count"] for row in fees] == [minimum] * len(expected)
    assert result.nav == 40000 - 11 - len(expected) * minimum


@pytest.mark.parametrize("first", (0, 1))
@pytest.mark.parametrize("minimum", (1, 4))
@pytest.mark.parametrize(
    "tif,delta", (("fok", -1), ("fok", 0), ("fok", 1), ("ioc", -1))
)
@pytest.mark.parametrize("cut", (None, 2, 3, 4))
def test_two_foks_keep_prior_debit_and_leave_exact_depth_for_oversized_ioc(
    first, minimum, tif, delta, cut
):
    raw = _tape(minimum, tif, delta, first)
    if cut is None:
        endpoint = QuantBTEndpoint.event_driven(
            input_mode="orders",
            profile="audit",
            backend="rust",
            accounting_backend="native_currency_v1",
        )
        _check(
            endpoint.simulate(financial_request=_audited(raw, 5)),
            minimum,
            tif,
            delta,
            first,
        )
        return
    prefix = _audited(raw, cut)
    with NativeFinancialStreamSessionV2(prefix) as owner:
        _advance(owner)
        owner.append(_audited(raw, 5), expected_generation=0)
        packet = owner.checkpoint(
            caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES
        )
    owner, state = NativeFinancialStreamSessionV2.restore(
        prefix,
        packet,
        caller_schema=CALLER_SCHEMA,
        expected_sha256=sha256(packet).hexdigest(),
    )
    with owner:
        assert state == CALLER_BYTES
        _advance(owner)
        _check(owner.result(finalize=True), minimum, tif, delta, first)
