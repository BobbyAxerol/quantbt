"""AG228 independent audit: BAR1M hedge with long=10, short=-6; short closes
(6@101) and reopens (-3@104 — brand-new size & price!). Correction for OLD
short bill (rate in ('-0.02', '0.03')) arrives with received_at shifted across
(C4+30, C4+50)! Verify attribution strictly to original SHORT opening_operation_id
(never reopened SECOND_COVER!), exact cash delta, terminal positions {long:10, short:-3},
assert_cash_custody, and warm == cold restore across BOTH FEEDBACK_POLICIES!

Tags: H1 [ENGINE], H2 [ENGINE], H3 [ENGINE].
Seed: 20261228.
Route: test_hedge_bar1m.cover_one_shot_and_restore (BAR1M hedge, both FEEDBACK_POLICIES).
"""
from __future__ import annotations

from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from tests.q12116 import test_hedge_bar1m as h
from tests.q12116.test_oma_bar1m_funding_episode_custody import (
    assert_cash_custody,
    episodes,
    opening_operation,
)

SEED = 20261228


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _compare(got_delta: int, got_cash: int, exp_delta: int, exp_cash: int):
    assert got_delta == exp_delta, (got_delta, exp_delta)
    assert got_cash == exp_cash, (got_cash, exp_cash)


@pytest.mark.parametrize("feedback", h.FEEDBACK_POLICIES)
@pytest.mark.parametrize("rate,bps", [("-0.02", -200), ("0.03", 300)])
@pytest.mark.parametrize("rx_offset", [30, 50])
def test_ag228_h1_h2_h3_hedge_reopened_short_minus3_correction_receipt_shift(feedback, rate, bps, rx_offset):
    data, m = h.cover_case(second_cover=True)
    _, f = h.scenario(mark="100")
    active = f.active_maintenance
    short = active.funding
    bid = short.payment.event_id
    when = h.C3 + 55 * h.SECOND
    change = h.CarryEvent(
        961, "funding_correction", (bid,), when, when, short.payment.source_id, 4,
        received_at=h.C4 + rx_offset, rate=rate, revision=1, causes=(bid,),
    )
    active = replace(active, funding=replace(short, corrections=(change,)))
    schedule = (
        (h.C3 + h.SECOND, replace(h.cover_command(h.COVER), price_ticks=101, demand_count=6)),
        (h.C3 + 5 * h.SECOND, h.place(h.SECOND_COVER, 0, lots=3, side=-1, price=104).command),
    )
    prefix, result = h.cover_one_shot_and_restore(data, replace(m, active_maintenance=active), feedback, schedule)

    rows = episodes(result)
    assert len(rows) == 3 and episodes(prefix) == rows[:2]
    revised = rows[-1]
    (parent,) = [r for r in rows[:2] if r["position_side"] == "short"]
    # eligible=-6, original=+6; delta = -(-6)*100*bps//10000 - 6
    delta = 6 * 100 * bps // 10_000 - 6
    assert revised["revision"] == 1
    assert revised["payment_event_id"] == parent["payment_event_id"]
    assert revised["opening_operation_id"] == opening_operation(result, h.SHORT)
    assert revised["opening_operation_id"] != opening_operation(result, h.SECOND_COVER)
    assert revised["settlement"]["received_at"] == h.C4 + rx_offset
    assert_cash_custody(result, rows)
    assert {r["position_side"]: r["lots"] for r in h._rows(result, "account.terminal_positions")} == {"long": 10, "short": -3}

    (cash,) = h._rows(result, "account.terminal_balances")
    exp_cash = 1000 - 8 + 54 - 10 + 6 + delta
    _compare(revised["amount_count"], cash["available"], delta, exp_cash)
    assert cash["reserved"] == 0
    with pytest.raises(AssertionError):
        _compare(revised["amount_count"], cash["available"] + 1, delta, exp_cash)
    _record({"round": "AG228", "tag": "ENGINE", "feedback": feedback, "rate": rate, "rx_off": rx_offset, "delta": delta, "cash": cash["available"]})
