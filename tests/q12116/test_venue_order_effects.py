"""Literal quantity, order loss and delayed venue acknowledgements."""
from dataclasses import replace
from fractions import Fraction
from itertools import permutations

import numpy as np
import pytest

from quantbt.adapters.binance_usdm_execution import BinanceUsdMExecutionAdapter
from quantbt.adapters.okx_pending_margin import OKXNetMarginInputV1, quote_okx_net_pending_margin
from quantbt.adapters.okx_swap_execution import OKXSwapExecutionAdapter
from quantbt.adapters.venue_execution import VenueOrderSpecV1
from quantbt.adapters.venue_order_effects import (
    VenueOrderEffectV1, VenueWorkingLimitV1, modeled_amend_quantity, observed_amend_effect,
    protection_pair_state, read_protection_pair_v1,
)
from quantbt.contracts._shared import ContractError
from quantbt.contracts.numeric import DecimalQuantumV1
from tests.q12116.test_okx_conditional_placement import reference
from tests.q12116.venue_profile_fixtures import context


def unit_context(venue="okx_swap"):
    ctx = context(venue, decision_ns=10, known_at_ns=10)
    definition = replace(ctx.definition, units=replace(ctx.definition.units, multiplier="1"),
                         quantity_step=DecimalQuantumV1("1"), price_tick=DecimalQuantumV1("1"))
    return replace(ctx, definition=definition)


def working(ctx, **kwargs):
    return VenueWorkingLimitV1(**(dict(venue_order_id="9007199254740993", venue_symbol=ctx.venue_symbol,
        definition_sha256=ctx.definition.fingerprint, account_id=ctx.account_id, revision=7,
        filled_lots=2, total_lots=4, price_ticks=80, side=1,
        economic_at_ns=7, available_at_ns=8, received_at_ns=9) | kwargs))


@pytest.mark.parametrize("venue,adapter,quantity_field,terminal", (
    ("okx_swap", OKXSwapExecutionAdapter, "newSz", "FILLED"),
    ("binance_usdm", BinanceUsdMExecutionAdapter, "quantity", "CANCELED"),
))
def test_partial_amend_total_and_leaves_are_distinct(venue, adapter, quantity_field, terminal):
    ctx = unit_context(venue)
    mapper = adapter(ctx)
    old = working(ctx)
    total = mapper.amend(old, request_id="1", quantity_basis="total", quantity_lots=2)
    leaves = mapper.amend(old, request_id="2", quantity_basis="leaves", quantity_lots=2)
    assert (total.payload[quantity_field], leaves.payload[quantity_field]) == ("2", "4")
    assert (total.requested_leaves_at_submit, leaves.requested_leaves_at_submit) == (0, 2)
    assert modeled_amend_quantity(total, cumulative_at_effect=2) == (terminal, 2, 0)
    assert modeled_amend_quantity(total, cumulative_at_effect=3) == (terminal, 3, 0)
    assert modeled_amend_quantity(leaves, cumulative_at_effect=3) == ("WORKING", 3, 1)
    if venue == "binance_usdm":
        assert leaves.method == "PUT" and leaves.payload["orderId"] == 9_007_199_254_740_993
        assert leaves.payload["modifyId"] == 2
    else:
        assert leaves.payload["ordId"] == "9007199254740993"
    with pytest.raises(ContractError, match="ORDER_REVISION_UNAVAILABLE"):
        mapper.amend(replace(old, received_at_ns=11), request_id="late", quantity_basis="total", quantity_lots=3)


def effect(ctx, **kwargs):
    return VenueOrderEffectV1(**(dict(event_id="event-amend", request_id="edit1", venue_symbol=ctx.venue_symbol,
        account_id=ctx.account_id, venue_order_id="9007199254740993", revision=8, state="WORKING",
        economic_at_ns=12, available_at_ns=12, received_at_ns=20, filled_lots=3, working_lots=1) | kwargs))


def test_amend_acceptance_is_observed_only_after_effect_receipt():
    ctx = unit_context()
    request = OKXSwapExecutionAdapter(ctx).amend(working(ctx), request_id="edit1", quantity_basis="leaves", quantity_lots=2)
    expected = effect(ctx)
    delivered = replace(expected, state="REQUEST_ACCEPTED", revision=7, received_at_ns=13)
    assert observed_amend_effect(request, delivered, cutoff_ns=21) is None
    assert observed_amend_effect(request, expected, cutoff_ns=19) is None
    assert observed_amend_effect(request, expected, cutoff_ns=20) == expected
    with pytest.raises(ContractError, match="AMEND_EFFECT_QUANTITY"):
        observed_amend_effect(request, replace(expected, working_lots=2), cutoff_ns=20)
    with pytest.raises(ContractError, match="AMEND_EFFECT_MISMATCH"):
        observed_amend_effect(request, replace(expected, request_id="different"), cutoff_ns=20)


@pytest.mark.parametrize("venue,adapter", (
    ("okx_swap", OKXSwapExecutionAdapter), ("binance_usdm", BinanceUsdMExecutionAdapter),
))
@pytest.mark.parametrize("quantity,state,filled,leaves,valid", (
    (3, "FILLED", 3, 0, True),
    (3, "FILLED", 4, 0, True),
    (3, "FILLED", 2, 0, False),
    (3, "FILLED", 5, 0, False),
    (3, "CANCELED", 5, 0, False),
    (3, "REJECTED", 2, 2, True),
    (3, "REJECTED", 2, 3, False),
    (6, "WORKING", 5, 1, True),
    (6, "FILLED", 4, 0, True),
    (6, "FILLED", 5, 0, False),
    (6, "FILLED", 6, 0, True),
))
def test_amend_effect_conserves_old_and_new_authorized_lots(venue, adapter, quantity, state, filled, leaves, valid):
    ctx = unit_context(venue)
    request = adapter(ctx).amend(working(ctx), request_id="11", quantity_basis="total", quantity_lots=quantity)
    row = effect(ctx, request_id="11", state=state, filled_lots=filled, working_lots=leaves)
    assert observed_amend_effect(request, row, cutoff_ns=19) is None
    if valid:
        assert observed_amend_effect(request, row, cutoff_ns=20) == row
    else:
        with pytest.raises(ContractError, match="AMEND_EFFECT_QUANTITY"):
            observed_amend_effect(request, row, cutoff_ns=20)


@pytest.mark.parametrize("venue,adapter,terminal", (
    ("okx_swap", OKXSwapExecutionAdapter, "FILLED"),
    ("binance_usdm", BinanceUsdMExecutionAdapter, "CANCELED"),
))
@pytest.mark.parametrize("filled", (2, 3))
def test_shrinking_to_cumulative_quantity_preserves_venue_terminal_state(venue, adapter, terminal, filled):
    ctx = unit_context(venue)
    request = adapter(ctx).amend(working(ctx), request_id="11", quantity_basis="total", quantity_lots=2)
    row = effect(ctx, request_id="11", state=terminal, filled_lots=filled, working_lots=0)
    assert observed_amend_effect(request, row, cutoff_ns=19) is None
    assert observed_amend_effect(request, row, cutoff_ns=20) == row
    if venue == "binance_usdm":
        with pytest.raises(ContractError, match="AMEND_EFFECT_QUANTITY"):
            observed_amend_effect(request, replace(row, state="FILLED"), cutoff_ns=20)


def test_protection_refusal_does_not_retire_its_sibling_before_ack():
    ctx = unit_context()
    stop = effect(ctx, event_id="refused", venue_order_id="stop", state="REJECTED",
                  filled_lots=0, working_lots=0, received_at_ns=15)
    tp = effect(ctx, event_id="accepted", venue_order_id="take", filled_lots=0, working_lots=758,
                economic_at_ns=11, available_at_ns=11, received_at_ns=13)
    request_ack = replace(tp, event_id="cancel-request", state="REQUEST_ACCEPTED", economic_at_ns=16,
                          available_at_ns=16, received_at_ns=17)
    cancel = replace(tp, event_id="cancel-effect", state="CANCELED", revision=9, working_lots=0,
                     economic_at_ns=18, available_at_ns=18, received_at_ns=23)
    binding = dict(account_id=ctx.account_id, venue_symbol=ctx.venue_symbol, order_ids=("take", "stop"), authorized_lots=758)
    for ordered in permutations((stop, tp, request_ack, cancel)):
        assert protection_pair_state(ordered, cutoff_ns=22, **binding) == ("AWAITING_SIBLING_EFFECT", 0)
        assert protection_pair_state((*ordered, cancel), cutoff_ns=23, **binding) == ("TERMINAL", 0)
    late_fill = replace(cancel, state="FILLED", filled_lots=300)
    assert protection_pair_state((tp, stop, late_fill), cutoff_ns=23, **binding) == ("TERMINAL", 300)
    with pytest.raises(ContractError, match="PROTECTION_OVERFILL"):
        protection_pair_state((tp, stop, replace(late_fill, filled_lots=759)), cutoff_ns=23, **binding)
    with pytest.raises(ContractError, match="PROTECTION_EFFECT_CONFLICT"):
        protection_pair_state((tp, stop, late_fill, cancel), cutoff_ns=23, **binding)


def test_partial_protection_preserves_the_doge_leg_and_its_working_order():
    ctx = unit_context()
    tp = effect(ctx, event_id="tp", venue_order_id="leg89TP", revision=1,
                filled_lots=0, working_lots=758, received_at_ns=13)
    stop = replace(tp, event_id="sl", venue_order_id="leg89SL")
    partial = replace(tp, event_id="partial", revision=2, filled_lots=200, working_lots=558,
                      economic_at_ns=15, available_at_ns=15, received_at_ns=20)
    completed = replace(partial, event_id="full", revision=3, state="FILLED", filled_lots=758,
                        working_lots=0, economic_at_ns=22, available_at_ns=22, received_at_ns=26)
    cancel_request = replace(stop, event_id="cancel", state="REQUEST_ACCEPTED",
                             economic_at_ns=26, available_at_ns=26, received_at_ns=27)
    canceled = replace(stop, event_id="canceled", state="CANCELED", revision=2,
                       working_lots=0, economic_at_ns=28, available_at_ns=28, received_at_ns=30)
    binding = dict(account_id=ctx.account_id, venue_symbol=ctx.venue_symbol,
                   order_ids=(tp.venue_order_id, stop.venue_order_id), authorized_lots=758)
    tape = (tp, stop, partial, completed, cancel_request, canceled)
    for at, state, filled, remaining, tp_effect, sl_effect in (
        (19, "WORKING", 0, 758, tp, stop),
        (20, "WORKING", 200, 558, partial, stop),
        (29, "AWAITING_SIBLING_EFFECT", 758, 0, completed, stop),
        (30, "TERMINAL", 758, 0, completed, canceled),
    ):
        # The original frozen leg 90 still owns 10.30 contracts.
        view = read_protection_pair_v1(tape, cutoff_ns=at, **binding)
        assert (view.state, view.filled_lots, view.remaining_lots) == (state, filled, remaining)
        assert (view.remaining_lots + 1030) == (1788 - filled)
        assert view.effects == (tp_effect, sl_effect)
        assert read_protection_pair_v1(reversed((*tape, partial)), cutoff_ns=at, **binding) == view
        assert protection_pair_state(tape, cutoff_ns=at, **binding) == (state, filled)


def test_protection_overfill_checks_the_exact_sum_at_int64_limits():
    ctx = unit_context()
    tp = effect(ctx, event_id="tp", venue_order_id="tp", state="FILLED",
                filled_lots=np.int64(2**62), working_lots=0)
    stop = replace(tp, event_id="sl", venue_order_id="sl")
    with pytest.raises(ContractError, match="PROTECTION_OVERFILL"):
        read_protection_pair_v1((tp, stop), account_id=ctx.account_id, venue_symbol=ctx.venue_symbol,
                                order_ids=("tp", "sl"), authorized_lots=2**63 - 1, cutoff_ns=20)


def snapshot(ctx, **kwargs):
    return OKXNetMarginInputV1(**(dict(snapshot_id="risk-12", mark=reference(ctx, source="mark", ticks=100),
        position_lots=0, equity_before_order_holds="100", leverage="5", positive_fee_rate="0",
        cash_quantum=".01", working=()) | kwargs))


def test_a09_second_buy_cannot_reuse_the_same_100_dollar_equity():
    ctx = unit_context()
    adapter = OKXSwapExecutionAdapter(ctx)
    candidate = VenueOrderSpecV1(1, "limit", 4, limit_ticks=85)
    mapping, result = adapter.limit_with_pending_margin(candidate, snapshot(ctx))
    assert result.initial_margin == 68 and mapping.payload["sz"] == "4"
    prior = working(ctx, filled_lots=0)
    new = snapshot(ctx, working=(prior,))
    projection = quote_okx_net_pending_margin(ctx, new, candidate)
    assert projection.initial_margin == 132
    assert projection.required_cash_counts == 13_200
    assert not projection.passes
    with pytest.raises(ContractError, match="INSUFFICIENT_PENDING_MARGIN"):
        adapter.limit_with_pending_margin(candidate, new)
    a, b = replace(candidate, client_id="a", limit_ticks=80), replace(candidate, client_id="b")
    for first, second in ((a, b), (b, a)):
        result, rejected = adapter.limit_batch_with_pending_margin((first, second), snapshot(ctx))
        assert result[0].order == first
        assert rejected[0] is None and rejected[1].required_cash_counts == 13_200


@pytest.mark.parametrize("side", (1, -1))
def test_pending_loss_fee_rounding_and_reduce_only_are_accounted_once(side):
    ctx = unit_context()
    candidate = VenueOrderSpecV1(side, "limit", 2, limit_ticks=100 + side*5)
    current = working(ctx, side=-side, total_lots=3, filled_lots=2, price_ticks=100, reduce_only=True)
    inputs = snapshot(ctx, position_lots=side * 3, positive_fee_rate=".001", working=(current,))
    result = quote_okx_net_pending_margin(ctx, inputs, candidate)
    assert result.initial_margin == Fraction(300 + 2*candidate.limit_ticks, 5)
    assert result.order_loss == 10
    assert result.order_fees == Fraction(100 + 2*candidate.limit_ticks, 1000)
    assert result.required_cash_counts == (11231 if side > 0 else 10829)
    with pytest.raises(ContractError, match="MARGIN_MARK_UNAVAILABLE"):
        quote_okx_net_pending_margin(ctx, replace(inputs, mark=replace(inputs.mark, maximum_age_ns=0)), candidate)
    with pytest.raises(ContractError, match="REDUCE_ONLY_SCOPE"):
        quote_okx_net_pending_margin(ctx, replace(inputs, position_lots=0), candidate)
