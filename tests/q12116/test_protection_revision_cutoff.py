"""A modification can fail while its partially filled order stays at risk."""
from dataclasses import replace
from itertools import permutations

import pytest

from quantbt.adapters.venue_order_effects import (
    observed_amend_effect, protection_pair_state, read_protection_pair_v1,
)
from quantbt.contracts._shared import ContractError
from .test_venue_order_effects import (
    BinanceUsdMExecutionAdapter, OKXSwapExecutionAdapter, effect, unit_context, working,
)


def pair(ctx, first):
    return dict(account_id=ctx.account_id, venue_symbol=ctx.venue_symbol,
                order_ids=(first.venue_order_id, "21"), authorized_lots=4)


@pytest.mark.parametrize("venue,adapter", [
    ("okx_swap", OKXSwapExecutionAdapter), ("binance_usdm", BinanceUsdMExecutionAdapter),
])
@pytest.mark.parametrize("sibling", ["WORKING", "CANCELED"])
@pytest.mark.parametrize("outcome", ["FILLED", "CANCELED", "WORKING"])
@pytest.mark.parametrize("late", [False, True])
def test_rejected_increase_keeps_old_leaves(venue, adapter, sibling, outcome, late):
    ctx = unit_context(venue)
    edit = adapter(ctx).amend(working(ctx), request_id="17", quantity_basis="total", quantity_lots=8)
    rejected = effect(ctx, request_id="17", state="REJECTED", received_at_ns=26 if late else 20)
    kwargs = pair(ctx, rejected)
    other = effect(ctx, event_id="peer", venue_order_id="21", state=sibling,
                   working_lots=4 if sibling == "WORKING" else 0, filled_lots=0, received_at_ns=16)
    final = effect(ctx, event_id="last", request_id="18", revision=9, state=outcome,
                   economic_at_ns=15, available_at_ns=16, received_at_ns=23,
                   working_lots=int(outcome == "WORKING"), filled_lots=3 + int(outcome == "FILLED"))
    assert observed_amend_effect(edit, rejected, cutoff_ns=19) is None
    assert observed_amend_effect(edit, rejected, cutoff_ns=26) == rejected
    one_working = "WORKING" if sibling == "WORKING" else "AWAITING_SIBLING_EFFECT"
    after_terminal = "AWAITING_SIBLING_EFFECT" if sibling == "WORKING" else "TERMINAL"
    for rows in permutations((rejected, other, final)):
        assert protection_pair_state(rows, **kwargs, cutoff_ns=19) == ("AWAITING_EFFECT", 0)
        read = read_protection_pair_v1(rows, **kwargs, cutoff_ns=20)
        if late:
            assert read.effects == (None, other)
        else:
            assert read.effects == (rejected, other)
            assert (read.state, read.filled_lots, read.remaining_lots) == (one_working, 3, 1)
        for at in (23, 26):
            seen = read_protection_pair_v1(rows + (rejected,), **kwargs, cutoff_ns=at)
            assert seen.effects == (final, other)
            assert seen.state == (one_working if outcome == "WORKING" else after_terminal)
            assert seen.filled_lots == final.filled_lots
            assert seen.remaining_lots == 4 - final.filled_lots


@pytest.mark.parametrize("state,leaves", [
    ("FILLED", 0), ("CANCELED", 0), ("REJECTED", 0), ("REJECTED", 1),
])
def test_terminal_restatement_cannot_add_fills_or_reopen(state, leaves):
    ctx = unit_context()
    first = effect(ctx, state=state, working_lots=0, filled_lots=2)
    kwargs = pair(ctx, first)
    repeat = replace(first, revision=9, event_id="repeat", received_at_ns=21)
    rows = (repeat, first)
    assert protection_pair_state(rows, **kwargs, cutoff_ns=21) == ("AWAITING_EFFECT", 2)
    bad = replace(repeat, event_id="bad", revision=10, received_at_ns=22,
                  filled_lots=2 if leaves else 3, working_lots=leaves)
    assert protection_pair_state((bad,) + rows, **kwargs, cutoff_ns=21) == ("AWAITING_EFFECT", 2)
    with pytest.raises(ContractError, match="PROTECTION_TERMINAL_REGRESSION"):
        protection_pair_state((bad,) + rows, **kwargs, cutoff_ns=22)
