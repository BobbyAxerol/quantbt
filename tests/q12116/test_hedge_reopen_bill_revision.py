"""A later correction still belongs to the first position, even after reopening."""

from dataclasses import replace

import pytest

from tests.q12116 import test_hedge_bar1m as h
from tests.q12116.test_oma_bar1m_funding_episode_custody import (
    assert_cash_custody,
    episodes,
    opening_operation,
)


def _case(side, rate):
    data, m = h.cover_case(second_cover=True)
    _, f = h.scenario(mark="100")
    active = f.active_maintenance
    short = active.funding
    (long,) = active.additional_funding
    pair = short if side == "short" else long
    bid = pair.payment.event_id
    when = h.C3 + 55 * h.SECOND
    change = h.CarryEvent(
        960,
        "funding_correction",
        (bid,),
        when,
        when,
        pair.payment.source_id,
        4,
        received_at=h.C4 + 40,
        rate=rate,
        revision=1,
        causes=(bid,),
    )
    pair = replace(pair, corrections=(change,))
    active = replace(
        active,
        funding=pair if side == "short" else short,
        additional_funding=(pair if side == "long" else long,),
    )
    schedule = (
        (
            h.C3 + h.SECOND,
            replace(h.cover_command(h.COVER), price_ticks=101, demand_count=6),
        ),
        (
            h.C3 + 5 * h.SECOND,
            h.place(h.SECOND_COVER, 0, lots=2, side=-1, price=103).command,
        ),
    )
    return data, replace(m, active_maintenance=active), schedule


@pytest.mark.parametrize("feedback", h.FEEDBACK_POLICIES)
@pytest.mark.parametrize("rate,bps", [("-0.02", -200), ("0", 0), ("0.03", 300)])
@pytest.mark.parametrize(
    "side,eligible,original,entry",
    [("long", 10, -10, h.ENTRY), ("short", -6, 6, h.SHORT)],
)
def test_revised_bill_uses_first_opening_after_short_reenters(
    feedback, rate, bps, side, eligible, original, entry
):
    data, market, schedule = _case(side, rate)
    prefix, result = h.cover_one_shot_and_restore(data, market, feedback, schedule)
    assert [
        (r["order_id"], r["fill_delta_lots"], r["fill_price_ticks"])
        for r in h.fills(result)
    ] == [
        (h.ENTRY, 10, 100),
        (h.SHORT, 6, 110),
        (h.COVER, 6, 101),
        (h.SECOND_COVER, 2, 103),
    ]
    rows = episodes(result)
    assert len(rows) == 3
    assert episodes(prefix) == rows[:2]
    assert {(r["position_side"], r["amount_count"]) for r in rows[:2]} == {
        ("long", -10),
        ("short", 6),
    }
    revised = rows[-1]
    (parent,) = [r for r in rows[:2] if r["position_side"] == side]
    delta = -eligible * 100 * bps // 10_000 - original
    assert revised["revision"] == 1
    assert revised["payment_event_id"] == parent["payment_event_id"]
    assert revised["fixing"] == parent["fixing"]
    assert revised["position_side"] == side
    assert revised["eligible_lots"] == eligible
    assert revised["amount_count"] == delta
    assert revised["opening_operation_id"] == opening_operation(result, entry)
    assert revised["opening_operation_id"] != opening_operation(result, h.SECOND_COVER)
    assert revised["settlement"]["received_at"] == h.C4 + 40
    assert_cash_custody(result, rows)
    assert {
        r["position_side"]: r["lots"]
        for r in h._rows(result, "account.terminal_positions")
    } == {"long": 10, "short": -2}
    # Four fills cost 2 each. The close realizes 6 * (110 - 101).
    (cash,) = h._rows(result, "account.terminal_balances")
    assert (cash["available"], cash["reserved"]) == (1000 - 8 + 54 - 10 + 6 + delta, 0)
