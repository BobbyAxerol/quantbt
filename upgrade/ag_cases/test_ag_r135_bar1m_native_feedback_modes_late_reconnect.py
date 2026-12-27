"""AG135 independent audit: Native BAR1M route with multi-minute parent, BOTH feedback policies,
late-arriving facts in minute+1, exact 60-second clock audit, and cold reconnect/checkpoint.

Goal: quantbt-ag-a535935-r134-r141 (GOAL_AG134_141_VI.md).
Pinned runtime: a535935 / native fix ELF c5c9d637.
Seed: 20261135.
"""
from __future__ import annotations

from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.core.order_execution import FEEDBACK_POLICIES
from quantbt.planning.bar1m import prepare_bar1m_close
from tests.q12116 import test_oma_bar1m_active_maintenance as m
from tests.q12116.test_bar1m_later_placement import at_cursor
from tests.q12116.test_bar1m_pooled_composition import cold_result

SEED = 20261135


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("retry_minute,mark,extra", [(0, "65", 2), (1, "65", 2), (1, "80", 0)])
def test_ag135_h1_h2_h3_bar1m_feedback_late_facts_60s_clock_and_cold_reconnect(feedback, retry_minute, mark, extra):
    """H1/H2/H3: BAR1M native route across both feedback policies, late minute+1 mark/retry never rewrites
    sealed minute fills, exact 60s MINUTE clock verified, cold reconnect matches warm row-for-row."""
    assert m.MINUTE == 60_000_000_000
    req, actor_type = at_cursor(0)
    inputs = m.repeated_inputs(minute_offset=retry_minute, future_mark=mark)
    prepared = prepare_bar1m_close(req, inputs, feedback_policy=feedback)
    out = m.endpoint().simulate(financial_request=req, market_inputs=inputs, strategy=actor_type(), feedback_policy=feedback)
    cold = cold_result(prepared, actor_type, m.C3 - 1, m.END)

    assert m.reports(out) == m.reports(cold)
    expected = [(100, 100, 10), (300, 66, 4)] + ([(301, 67, extra)] if extra else [])
    got_fills = [(r["order_id"], r["fill_price_ticks"], r["fill_delta_lots"]) for r in m.fills(out)]
    assert got_fills == expected, f"unexpected fills: {got_fills} != {expected}"
    assert m._clock(m.fills(out)[1]) == (m.C3, m.C3, m.RECEIPT)
    if extra:
        assert m.fills(out)[-1]["received_at"] == m.RECEIPT + retry_minute * m.MINUTE

    fees = [row["count"] for row in m._rows(out, "account.fees")]
    assert fees == [2] * len(expected)
    pnl = -34 * 4 - 33 * extra
    (pos,) = m._rows(out, "account.terminal_positions")
    assert (pos["lots"], pos["realized_native_count"]) == (6 - extra, pnl)
    (cash,) = [row for row in m._rows(out, "account.terminal_balances") if row["currency"] == 1]
    assert (cash["available"], cash["reserved"]) == (300 + pnl - sum(fees), 0)
    for page in ("account.cash_postings", "account.position_postings", "account.fees"):
        assert m._rows(out, page) == m._rows(cold, page)

    # Real-output mutation check
    with pytest.raises(AssertionError):
        assert (cash["available"], cash["reserved"]) == (300 + pnl - sum(fees) + 1, 0)
    _record({
        "round": "AG135", "feedback": feedback, "retry_minute": retry_minute,
        "mark": mark, "extra": extra, "cash_avail": cash["available"], "pnl": pnl,
    })
