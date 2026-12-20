"""Independently timestamp a partial fill, cancel ACK and cancel effect."""

from dataclasses import replace
from itertools import permutations

import pytest

from quantbt.adapters.venue_order_effects import read_protection_pair_v1
from quantbt.contracts._shared import ContractError

from .test_venue_order_effects import effect, unit_context


@pytest.mark.parametrize("venue", ["okx_swap", "binance_usdm"])
@pytest.mark.parametrize("partial", [1, 3])
@pytest.mark.parametrize("extra", [0, 1])
@pytest.mark.parametrize("receipts", list(permutations((30, 31, 32))))
def test_cumulative_cancel_and_delayed_fill(venue, partial, extra, receipts):
    ctx = unit_context(venue)
    fill_at, ack_at, cancel_at = receipts
    tp = effect(
        ctx,
        event_id="tp",
        venue_order_id="take",
        revision=1,
        filled_lots=0,
        working_lots=6,
        received_at_ns=14,
    )
    stop = replace(tp, event_id="sl", venue_order_id="stop")
    fill = replace(
        tp,
        event_id="fill",
        revision=2,
        economic_at_ns=21,
        available_at_ns=22,
        received_at_ns=fill_at,
        filled_lots=partial,
        working_lots=6 - partial,
    )
    ack = replace(
        tp,
        event_id="ack",
        request_id="cancel",
        state="REQUEST_ACCEPTED",
        economic_at_ns=23,
        available_at_ns=23,
        received_at_ns=ack_at,
    )
    final = replace(
        ack,
        event_id="effect",
        state="CANCELED",
        revision=3,
        economic_at_ns=24,
        available_at_ns=25,
        received_at_ns=cancel_at,
        filled_lots=partial + extra,
        working_lots=0,
    )
    peer = replace(
        stop,
        event_id="peer",
        state="CANCELED",
        revision=2,
        economic_at_ns=27,
        available_at_ns=28,
        received_at_ns=34,
        working_lots=0,
    )
    binding = dict(
        account_id=ctx.account_id,
        venue_symbol=ctx.venue_symbol,
        order_ids=("take", "stop"),
        authorized_lots=6,
    )
    tape = (tp, stop, fill, ack, final, peer)
    for at in range(29, 35):
        # A cumulative terminal row already accounts for any late fill.
        observed = final if at >= cancel_at else fill if at >= fill_at else tp
        cumulative = (
            partial + extra if at >= cancel_at else partial if at >= fill_at else 0
        )
        state = "WORKING" if at < cancel_at else "AWAITING_SIBLING_EFFECT"
        if at == 34:
            state = "TERMINAL"
        for packet in (tape, reversed(tape + (ack, final, fill))):
            view = read_protection_pair_v1(packet, cutoff_ns=at, **binding)
            assert view.effects == (observed, peer if at == 34 else stop)
            assert (view.state, view.filled_lots, view.remaining_lots) == (
                state,
                cumulative,
                6 - cumulative,
            )

    # A terminal count below the partial fill is only knowable as a
    # contradiction once BOTH receipts have arrived, in either order.
    bad = replace(final, filled_lots=partial - 1)
    conflict = (bad, ack, fill, stop, tp, peer)
    known_at = max(fill_at, cancel_at)
    before = read_protection_pair_v1(conflict, cutoff_ns=known_at - 1, **binding)
    assert before.filled_lots == (partial if fill_at < cancel_at else partial - 1)
    with pytest.raises(ContractError, match="PROTECTION_EFFECT_REGRESSION"):
        read_protection_pair_v1(conflict, cutoff_ns=known_at, **binding)
