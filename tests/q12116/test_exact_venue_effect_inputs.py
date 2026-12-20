"""The same venue event must bind to the same instant and int64 quantity."""

from dataclasses import replace
import warnings

import numpy as np
import pandas as pd
import pytest

from quantbt.adapters.venue_order_effects import (
    observed_amend_effect,
    read_protection_pair_v1,
)
from quantbt.contracts._shared import ContractError
from .test_venue_order_effects import (
    BinanceUsdMExecutionAdapter,
    OKXSwapExecutionAdapter,
    effect,
    unit_context,
    working,
)


VENUES = {
    "okx_swap": OKXSwapExecutionAdapter,
    "binance_usdm": BinanceUsdMExecutionAdapter,
}
BASE = 1_766_000_000_000_000_000


def clock(kind, ns):
    if kind == "int":
        return ns
    instant = pd.Timestamp(ns, unit="ns", tz="UTC")
    if kind == "utc":
        return instant
    return instant.tz_convert("Asia/Ho_Chi_Minh").isoformat()


@pytest.mark.parametrize("venue", VENUES)
@pytest.mark.parametrize("kind", ["int", "utc", "offset"])
def test_working_and_effect_cutoffs(venue, kind):
    ctx = replace(unit_context(venue), known_at_ns=BASE + 10, decision_ns=BASE + 10)
    old = working(
        ctx,
        economic_at_ns=clock(kind, BASE + 7),
        available_at_ns=clock(kind, BASE + 8),
        received_at_ns=clock(kind, BASE + 10),
    )
    amend = VENUES[venue](ctx).amend
    change = dict(request_id="17", quantity_basis="leaves", quantity_lots=2)
    edit = amend(old, **change)
    assert edit.requested_total == 4
    with pytest.raises(ContractError, match="ORDER_REVISION_UNAVAILABLE"):
        amend(replace(old, received_at_ns=clock(kind, BASE + 11)), **change)
    row = effect(
        ctx,
        request_id="17",
        economic_at_ns=clock(kind, BASE + 12),
        available_at_ns=clock(kind, BASE + 15),
        received_at_ns=clock(kind, BASE + 20),
    )
    assert observed_amend_effect(edit, row, cutoff_ns=BASE + 19) is None
    assert observed_amend_effect(edit, row, cutoff_ns=BASE + 20) == row
    repeated = replace(
        row,
        economic_at_ns=BASE + 12,
        available_at_ns=BASE + 15,
        received_at_ns=BASE + 20,
    )
    peer = replace(
        repeated,
        event_id="sibling",
        venue_order_id="21",
        filled_lots=0,
        working_lots=4,
        received_at_ns=BASE + 18,
    )
    binding = dict(
        account_id=ctx.account_id,
        venue_symbol=ctx.venue_symbol,
        order_ids=(row.venue_order_id, "21"),
        authorized_lots=4,
    )
    for packet in ((row, peer, repeated), (repeated, row, peer)):
        early = read_protection_pair_v1(packet, **binding, cutoff_ns=BASE + 19)
        assert (early.effects, early.remaining_lots) == ((None, peer), 4)
        due = read_protection_pair_v1(packet, **binding, cutoff_ns=BASE + 20)
        assert (due.effects, due.filled_lots, due.remaining_lots) == (
            (repeated, peer),
            3,
            1,
        )
    with pytest.raises(ContractError, match="PROTECTION_EFFECT_CONFLICT"):
        read_protection_pair_v1(
            (row, replace(repeated, working_lots=2)), **binding, cutoff_ns=BASE + 20
        )


@pytest.mark.parametrize("venue", VENUES)
@pytest.mark.parametrize("integer", [int, np.int64, np.uint64])
def test_leaves_arithmetic_cannot_wrap(venue, integer):
    ctx = unit_context(venue)
    amend = VENUES[venue](ctx).amend
    top = 2**63 - 1
    old = working(ctx, filled_lots=integer(top - 1), total_lots=integer(top))
    with warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)
        with pytest.raises(ContractError, match="NUMERIC_OVERFLOW"):
            amend(
                old, request_id="17", quantity_basis="leaves", quantity_lots=integer(2)
            )
        edit = amend(
            old, request_id="17", quantity_basis="leaves", quantity_lots=integer(1)
        )
        assert edit.requested_total == top
        assert edit.requested_leaves_at_submit == 1
        assert type(edit.requested_leaves_at_submit) is int
        restored = replace(
            edit, requested_total=integer(top), limit_ticks=integer(edit.limit_ticks)
        )
        assert restored == edit and restored.payload == edit.payload
        assert type(restored.requested_total) is type(restored.limit_ticks) is int
        with pytest.raises(ValueError, match="differs from its typed request"):
            replace(edit, requested_total=integer(top - 1))
        filled = effect(
            ctx,
            request_id="17",
            state="FILLED",
            filled_lots=integer(top),
            working_lots=integer(0),
            revision=integer(9),
        )
        assert observed_amend_effect(edit, filled, cutoff_ns=20) == filled
        assert type(filled.filled_lots) is int


@pytest.mark.parametrize("kind", ["int", "utc", "offset"])
def test_reject_inverted_or_ambiguous_clocks(kind):
    ctx = unit_context()
    with pytest.raises(ValueError, match="economic <= available <= received"):
        effect(
            ctx,
            economic_at_ns=clock(kind, BASE + 10),
            available_at_ns=clock(kind, BASE + 9),
            received_at_ns=clock(kind, BASE + 11),
        )
    with pytest.raises(ContractError, match="INVALID_TIMESTAMP"):
        working(ctx, received_at_ns=pd.Timestamp("2026-01-01"))
