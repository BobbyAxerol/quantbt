"""The native physical account owns all matching, fees and NET position."""
from dataclasses import replace
from fractions import Fraction
from hashlib import sha256
from itertools import permutations

import pytest

from quantbt import QuantBTEndpoint
from quantbt.alpha_portfolio.netted_intents import NettedAlphaIntentsV1, NettedTargetBatchV1
from quantbt.backends.financial_order_adapter import FinancialOrderContext
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.order_execution import OrderExecutionFee
from tests.q12116.test_bb_native_causal_session import PX, book_rows, fill_rows, native_request
from tests.test_mac_p11_joint import _opportunity, _qualified_request


CALLER = "quantbt.netted_alpha_intents.v1"
INTENTS = (("1h", 120), ("4h", -80), ("6h", 40))


def cohort(request, *, targets=INTENTS, transition=True):
    first = NettedTargetBatchV1(decision_at=3, expires_at=16, reference_ticks=PX,
        reference_received_at=2, limit_ticks=PX, targets=targets)
    second = NettedTargetBatchV1(decision_at=17, expires_at=30, reference_ticks=PX,
        reference_received_at=16, limit_ticks=PX, targets=(("1h", 0), ("4h", -80), ("6h", 40)))
    return NettedAlphaIntentsV1(financial_request=request, account=0, symbol=0,
        opening=dict.fromkeys(("1h", "4h", "6h"), 0), opening_mark_ticks=PX, gross_lot_cap=240,
        batches=(first, second) if transition else (first,))


def market(*, reduction=80, seed=80, rate="0"):
    slots = ((1, 4, 1, PX, seed), (2, 18, -1, 1_010_000, reduction), (3, 23, -1, 1_020_000, 40))
    opportunities = tuple(replace(_opportunity(identifier, at=at, symbol=0, side=side, price=price, lots=lots),
                                  maximum_age_ns=2) for identifier, at, side, price, lots in slots)
    base = native_request(times=(3, 17, 28, 35), opportunities=opportunities).financial
    fees = OrderExecutionFee(currency=0, basis="native_per_lot", rate=rate,
                             minimum_count=2 if rate == "0" else 0)
    orders = replace(base.order_bundle, instruments=(replace(base.order_bundle.instruments[0], taker_fees=(fees,)),))
    return _qualified_request(replace(base, order_bundle=orders))


def assert_ledger(result, actor):
    # Mark = 100. 1 BTC unit per lot, tick=.0001 USDT, cash quantum=1.
    gross = Fraction(sum(row.gross_mark_pnl_tick_lots(PX) for row in actor.accounts.values()), 10_000)
    fees = sum(row.quote_fee_counts for row in actor.accounts.values())
    assert sum(row.lots for row in actor.accounts.values()) == sum(
        row["lots"] for row in book_rows(result, "account.terminal_positions"))
    assert sum(row["count"] for row in book_rows(result, "account.fees")) == fees
    assert result.nav == pytest.approx(20_000 + float(gross) - fees, abs=1e-9)


@pytest.mark.parametrize("cut", (None, 17, 22), ids=("continuous", "pending-reduction", "pending-reversal"))
@pytest.mark.parametrize("reduction", (80, 40))
def test_n01_reduce_then_open_only_after_full_acknowledged_reduction(cut, reduction):
    request = market(reduction=reduction)
    actor = cohort(request)
    owner = NativeFinancialStreamSessionV2(request, feedback_policy="SEQUENTIAL_FEEDBACK")
    commands = []
    try:
        while (view := owner.advance_orders()) is not None:
            context = FinancialOrderContext(view, 8)
            actor.on_order_event(context)
            batch = context._finished_commands(None)
            commands.extend((view.received_at, row.demand_count, row.reduce_only) for row in batch)
            owner.submit_orders(batch)
            if view.received_at == cut and batch:
                packet = owner.checkpoint(caller_schema=CALLER, caller_state=actor.snapshot_state())
                owner.close()
                owner, state = NativeFinancialStreamSessionV2.restore(
                    request, packet, expected_sha256=sha256(packet).hexdigest(), caller_schema=CALLER,
                    feedback_policy="SEQUENTIAL_FEEDBACK")
                actor = cohort(request)
                actor.restore_state(state)
        result = owner.result(finalize=True)
    finally:
        owner.close()
    expected = [(3, 80, False), (17, 80, True)]
    fills = [(200_000, 5, 80, Fraction(100)), (200_001, 19, -reduction, Fraction(101))]
    if reduction == 80:
        expected.append((22, 40, False))
        fills.append((200_002, 24, -40, Fraction(102)))
    assert commands == expected
    assert fill_rows(result) == fills
    assert {name: row.lots for name, row in actor.accounts.items()} == {
        "1h": 0 if reduction == 80 else 80, "4h": -80, "6h": 40,
    }
    transfer, = actor.internal_transfers
    assert (transfer.seller, transfer.buyer, transfer.lots) == ("4h", "1h", 80)
    assert_ledger(result, actor)


@pytest.mark.parametrize("signed_fee", ("0", "-1"))
def test_n02_partial_external_liquidity_and_internal_cross_in_public_route(signed_fee):
    endpoint = QuantBTEndpoint.event_driven(input_mode="strategy", profile="audit", backend="rust",
                                            accounting_backend="native_currency_v1")
    request = market(seed=45, rate=signed_fee)
    previous = None
    for shuffled in permutations(INTENTS):
        actor = cohort(request, targets=shuffled, transition=False)
        result = endpoint.simulate(financial_request=request, strategy=actor, feedback_policy="SEQUENTIAL_FEEDBACK")
        assert fill_rows(result) == [(200_000, 5, 45, Fraction(100))]
        assert {name: row.lots for name, row in actor.accounts.items()} == {"1h": 120, "4h": -80, "6h": 5}
        assert_ledger(result, actor)
        if previous is not None:
            assert previous == actor.snapshot_state()
        previous = actor.snapshot_state()
