"""A bill follows the fixing episode even when the opposing or funded leg is closed."""

from dataclasses import replace

import pytest

from quantbt.core.carry import CarryEvent
from quantbt.core.order_execution import FEEDBACK_POLICIES
from . import test_hedge_bar1m as h
from .test_oma_bar1m_funding_episode_custody import (
    assert_cash_custody,
    episodes,
    opening_operation,
)


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("side", ["long", "short"])
@pytest.mark.parametrize("revised_bps", [0, 200])
@pytest.mark.parametrize("covered", [2, 6])
def test_revision_after_short_cover(feedback, side, revised_bps, covered):
    account, inputs = h.cover_case()
    active = inputs.active_maintenance
    long = h.funding_pair("long", 921, 914, 1)
    short = h.funding_pair("short", 920, 915, 0)
    bill = 914 if side == "long" else 915
    at = h.C3 + 55 * h.SECOND
    correction = CarryEvent(
        event_id=950,
        kind="funding_correction",
        payload=(bill,),
        economic_at=at - 1,
        available_at=at,
        received_at=h.C4 + 40,
        source_id=18002,
        source_sequence=99,
        rate="0" if revised_bps == 0 else "0.02",
        revision=1,
        causes=(bill,),
    )
    if side == "long":
        long = replace(long, corrections=(correction,))
    else:
        short = replace(short, corrections=(correction,))
    mandate = active.maintenance
    active = replace(
        active,
        funding=short,
        additional_funding=(long,),
        maintenance=replace(mandate, causes=(*mandate.causes, 915, 914)),
    )
    cover = replace(h.cover_command(h.COVER), demand_count=covered)
    prefix, result = h.cover_one_shot_and_restore(
        account,
        replace(inputs, active_maintenance=active),
        feedback,
        ((h.COVER_FIRST, cover),),
    )
    assert [
        (f["order_id"], f["fill_delta_lots"], f["fill_price_ticks"])
        for f in h.fills(result)
    ] == [(h.ENTRY, 10, 100), (h.SHORT, 6, 110), (h.COVER, covered, 75)]
    assert len(episodes(prefix)) == 2
    rows = episodes(result)
    assert len(rows) == 3
    delta = (100 - revised_bps) * (10 if side == "long" else -6) // 100
    assert {
        (
            r["payment_event_id"],
            r["revision"],
            r["position_side"],
            r["eligible_lots"],
            r["amount_count"],
        )
        for r in rows
    } == {
        (914, 0, "long", 10, -10),
        (915, 0, "short", -6, 6),
        (bill, 1, side, 10 if side == "long" else -6, delta),
    }
    for r in rows:
        owner = h.ENTRY if r["position_side"] == "long" else h.SHORT
        assert r["opening_operation_id"] == opening_operation(result, owner)
    (revised,) = [r for r in rows if r["revision"]]
    assert revised["settlement"]["received_at"] == h.C4 + 40
    assert_cash_custody(result, rows)
    assert {
        (p["position_side"], p["lots"], p["realized_native_count"])
        for p in h._rows(result, "account.terminal_positions")
    } == {("long", 10, 0), ("short", covered - 6, 35 * covered)}
    assert [r["count"] for r in h._rows(result, "account.fees")] == [2] * 3
    (wallet,) = h._rows(result, "account.terminal_balances")
    assert (wallet["available"], wallet["reserved"]) == (
        1000 - 6 - 10 + 6 + 35 * covered + delta,
        0,
    )
