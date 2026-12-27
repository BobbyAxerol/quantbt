"""Reconcile committed tier volume with the cash available to the next GTC."""

from dataclasses import replace
from hashlib import sha256

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.order_execution_rules import (
    OrderExecutionFeeProfile,
    OrderExecutionFeeSchedule,
    OrderExecutionFeeTier,
)
from tests.algorithms_q12110.test_q12110_public import balances, orders, reports
from tests.liquidity_q12109.test_public_depth import (
    book_event,
    fills,
    place,
    request,
    run,
)

from .test_modeled_opportunity_eligibility import _audited, _quote, _simulate
from .test_order_depth_cash_path import fee
from .test_physical_action_durable_receipts import CALLER_BYTES, CALLER_SCHEMA, _advance


def tier(volume, charge):
    fees = (fee(0, charge),)
    return OrderExecutionFeeTier(
        minimum_committed_count=volume, maker_fees=fees, taker_fees=fees
    )


def crossing(path, before, after, *, cash=1000, threshold=200, second=False, delay=0):
    profile = OrderExecutionFeeProfile(
        account=0,
        currency=0,
        opening_volume_count=0,
        schedules=(
            OrderExecutionFeeSchedule(
                revision=1,
                effective_at=0,
                available_at=0,
                tiers=(tier(0, before), tier(threshold, after)),
            ),
        ),
    )
    commands = [place(10, 2, price=100)]
    if second:
        commands.append(place(11, 5, price=100, lots=1))
    raw = request(
        [book_event(1, 1, levels=((-1, 100, 2),))],
        commands,
        balances=cash,
        feedback_latency=delay,
    )
    book = replace(raw.order_bundle, fee_profiles=(profile,))
    if path == "quote":
        book = replace(
            book, liquidity_bundle=None, opportunities=(_quote(51, 3, age=10),)
        )
    return replace(raw, order_bundle=book)


@pytest.mark.parametrize("path", ["depth", "quote"])
@pytest.mark.parametrize("before,after", [(3, 1), (1, 3)])
@pytest.mark.parametrize("threshold", [199, 200, 201])
@pytest.mark.parametrize("gap", [-1, 0, 1])
def test_crossing_fill_and_next_order_share_only_spendable_cash(
    path, before, after, threshold, gap
):
    # Two lots trade in one fill at the old minimum. Each remaining
    # lot could trade separately under the newly committed tier.
    unit = 100 + (after if 200 >= threshold else before)
    cash = 200 + before + 4 * unit + gap
    out = run(
        crossing(path, before, after, cash=cash, threshold=threshold, second=True)
    )
    assert fills(out) == [(10, 100, 2)]
    assert out.native.order_execution.report_fee_counts.tolist() == [before]
    assert out.native.order_execution.fee_volume_counts.tolist() == [200]
    assert out.nav == cash - before
    held = (3 + int(gap >= 0)) * unit
    assert balances(out)[0, 0][:2] == (cash - 200 - before - held, held)
    assert balances(out)[0, 1][:2] == (2, 0)
    assert sum(r["working"] for r in orders(out)) == 3 + int(gap >= 0)
    assert any(
        r["command_id"] == 11 and r["reason"] == "INSUFFICIENT_NATIVE_CURRENCY"
        for r in reports(out)
    ) == (gap < 0)


@pytest.mark.parametrize("path", ["depth", "quote"])
def test_unfunded_tier_rolls_back_fill_and_volume(path):
    out = run(crossing(path, 1, 3, cash=509))
    assert fills(out) == []
    assert out.native.order_execution.fee_volume_counts.tolist() == [0]
    assert balances(out)[0, 0][:2] == (509, 0)
    assert out.nav == 509
    assert any(r["reason"] == "INSUFFICIENT_NATIVE_CURRENCY" for r in reports(out))


def restore(prefix, full):
    with NativeFinancialStreamSessionV2(prefix) as owner:
        _advance(owner)
        packet = owner.checkpoint(
            caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES
        )
    restored, state = NativeFinancialStreamSessionV2.restore(
        prefix,
        packet,
        expected_sha256=sha256(packet).hexdigest(),
        caller_schema=CALLER_SCHEMA,
    )
    assert state == CALLER_BYTES
    with restored:
        restored.append(full, expected_generation=0)
        _advance(restored)
        return restored.result(finalize=True)


@pytest.mark.parametrize("available", [5, 6, 7])
@pytest.mark.parametrize("delay", [0, 4])
@pytest.mark.parametrize("cut", [4, 7])
def test_tier_then_signed_maker_schedule_with_cold_restore(available, delay, cut):
    raw = crossing("quote", 3, 1, delay=delay)
    b = raw.order_bundle
    (old,) = b.fee_profiles
    newer = OrderExecutionFeeSchedule(
        revision=2,
        effective_at=5,
        available_at=available,
        tiers=(
            OrderExecutionFeeTier(
                minimum_committed_count=0,
                maker_fees=(replace(fee(0, 0), rate="-0.01"),),
                taker_fees=(fee(0, 4),),
            ),
        ),
    )
    quotes = (
        *b.opportunities,
        _quote(52, 6, age=1, lots=1, role="maker"),
        _quote(53, 8, age=1, lots=2),
    )
    profile = replace(old, schedules=(*old.schedules, newer))
    raw = replace(
        raw, order_bundle=replace(b, fee_profiles=(profile,), opportunities=quotes)
    )
    bridge = -1 if available <= 6 else 1
    full = _audited(raw, 20)
    prefix = _audited(raw, cut)
    known = _simulate(prefix)
    want = (
        (797, 303) if cut == 4 else (697 - bridge, 2 * (104 if available <= 6 else 101))
    )
    assert balances(known)[0, 0][:2] == (want[0] - want[1], want[1])
    for result in (_simulate(full), restore(prefix, full)):
        assert fills(result) == [(10, 100, 2), (10, 100, 1), (10, 100, 2)]
        assert result.native.order_execution.report_fee_counts.tolist() == [
            3,
            bridge,
            4,
        ]
        assert result.native.order_execution.fee_volume_counts.tolist() == [500]
        assert balances(result)[0, 0][:2] == (493 - bridge, 0)
        assert result.nav == 993 - bridge


@pytest.mark.parametrize("threshold", [197, 198, 199, 297, 298, 299])
def test_tier_can_change_inside_a_single_depth_walk(threshold):
    raw = crossing("depth", 3, 1, threshold=threshold)
    b = raw.order_bundle
    event = book_event(1, 1, levels=((-1, 99, 2), (-1, 100, 1)))
    book = replace(b, liquidity_bundle=replace(b.liquidity_bundle, events=(event,)))
    out = run(replace(raw, order_bundle=book))
    assert fills(out) == [(10, 99, 2), (10, 100, 1)]
    second = 1 if threshold <= 198 else 3
    assert out.native.order_execution.report_fee_counts.tolist() == [3, second]
    assert out.native.order_execution.fee_volume_counts.tolist() == [298]
    held = 2 * (101 if threshold <= 298 else 103)
    assert balances(out)[0, 0][:2] == (1000 - 298 - 3 - second - held, held)


@pytest.mark.parametrize("path", ["depth", "quote"])
def test_unfunded_partial_leaves_all_depth_for_next_fok(path):
    raw = crossing(path, 1, 3, cash=509)
    b = raw.order_bundle
    second = place(11, 5, price=100, lots=2, tif="fok")
    out = run(
        replace(
            raw,
            order_bundle=replace(b, scheduled_commands=(*b.scheduled_commands, second)),
        )
    )
    assert fills(out) == [(11, 100, 2)]
    assert out.native.order_execution.report_fee_counts.tolist() == [1]
    assert out.native.order_execution.fee_volume_counts.tolist() == [200]
    assert balances(out)[0, 0][:2] == (308, 0)
    assert out.nav == 508


@pytest.mark.parametrize("path", ["depth", "quote"])
@pytest.mark.parametrize("before,after", [(3, 1), (1, 3)])
@pytest.mark.parametrize("gap", [-1, 0, 1, 4])
def test_fee_inclusive_remaining_lots_use_new_tier(path, before, after, gap):
    raw = crossing(path, before, after)
    b = raw.order_bundle
    (first,) = b.scheduled_commands
    remaining = 200 + after + gap
    cmd = replace(
        first.command,
        demand_unit="quote_fee_inclusive",
        demand_count=200 + before + remaining,
    )
    b = replace(b, scheduled_commands=(replace(first, command=cmd),))
    out = run(replace(raw, order_bundle=b))
    assert fills(out) == [(10, 100, 2)]
    affordable = 1 if gap < 0 else 2
    held = min(remaining, (100 + after) * affordable)
    assert balances(out)[0, 0][:2] == (800 - before - held, held)
    assert out.native.order_execution.fee_volume_counts.tolist() == [200]
