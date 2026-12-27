"""AG241 independent audit: BAR1M existing position + late partial entry
(activation in ('first_fill', 'full_fill')), same TP/SL, gap minute & scarce
capacity (depth in (9, 10)). Compares OHLC vs OLHC and high in (101, 102, 103)
to prove pre-entry wick NEVER triggers new entry's protection across BOTH
FEEDBACK_POLICIES and warm==cold restore (cut in (C3+19, C4+19))! Verifies exact
fills, clocks, turnover, cash, base, reserved, and NAV.

Tags: H1 [ENGINE], H2 [ENGINE], H3 [ENGINE].
Seed: 20261241.
Route: prepare_bar1m_close + Bar1MCloseStreamV1 (both FEEDBACK_POLICIES).
"""
from __future__ import annotations

from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.contracts.contingent import QuantitySpecV1
from tests.q12116 import test_minute_protection_gap_competition as m
from tests.q12116.test_oma_bar1m_suffix_protection import protection_request

SEED = 20261241


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _market(path: str, high: int, low: int, depth: int):
    data = m.cor12_market(path)
    bars = [r.to_dict() for r in data.execution_minutes.rows]
    bars[0]["payload"].update(open="92", high="93", low="91", close="92", volume="2")
    bars[1]["payload"].update(open="100", high=str(high), low=str(low), close="96", volume=str(depth))
    return replace(data, execution_minutes=m.bundle("ag241-two-slice", (bars,), assets=m.ASSETS))


def _oracle(activation: str, path: str, high: int, low: int, divisor: int):
    first = activation == "first_fill"
    anchor = 92 if first else (2 * 92 + 4 * 95) // 6
    tp, stop = anchor + 10, anchor - 3
    early = first and path == "OHLC" and high >= tp
    profit = 2 // divisor if early and high > tp else 0
    rows = [(m.C3, 92, 2)]
    if profit:
        rows.append((m.C4, tp + 1, -profit))
    rows.append((m.C4, 95, 4))
    held = 6 // divisor - profit if early else 0
    free = 6 - profit - held
    if low <= stop and free:
        price = stop - 1 if low < stop else stop + 1
        rows.append((m.C4, price, -free))
        if held:
            rows.append((m.C4, price + 1, -held))
        held = 0
    elif low > stop and path == "OLHC" and high >= tp:
        if high > tp:
            rows.append((m.C4, tp + 1, -(6 // divisor)))
        else:
            held = 6 // divisor
    return rows, held


def _compare(got_rows, got_held, got_quote, got_base, got_to, got_nav, exp_rows, exp_held, exp_quote, exp_base, exp_to, exp_nav):
    assert got_rows == exp_rows, (got_rows, exp_rows)
    assert got_held == exp_held, (got_held, exp_held)
    assert got_quote == exp_quote, (got_quote, exp_quote)
    assert got_base == exp_base, (got_base, exp_base)
    assert got_to == exp_to, (got_to, exp_to)
    assert got_nav == pytest.approx(exp_nav, abs=1e-9), (got_nav, exp_nav)


@pytest.mark.parametrize("feedback", m.FEEDBACK_POLICIES)
@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
@pytest.mark.parametrize("activation", ["first_fill", "full_fill"])
@pytest.mark.parametrize("high", [101, 102, 103])
def test_ag241_h1_h2_bar1m_late_entry_no_pre_entry_wick_both_feedbacks(
    feedback: str, path: str, activation: str, high: int
):
    req = protection_request(activation=activation, lots=6, stop_limit_distance=4, profit_share=QuantitySpecV1("share", 1, 2))
    data = _market(path, high, 88, 10)
    out = m.endpoint().simulate(financial_request=req, market_inputs=data, strategy=m.TimedActor(), feedback_policy=feedback)

    exp_rows, exp_held = _oracle(activation, path, high, 88, 2)
    exp_quote = 20_000 - sum(px * n for _, px, n in exp_rows)
    exp_base = sum(n for _, _, n in exp_rows)
    exp_to = sum(px * abs(n) for _, px, n in exp_rows)
    exp_nav = float(exp_quote + 100 * exp_base)

    reps = m.fills(out)
    got_rows = [(int(r["economic_at"]), int(r["fill_price_ticks"]), int(r["side"]) * int(r["fill_delta_lots"])) for r in reps]
    assert all(int(r["economic_at"]) == int(r["available_at"]) == int(r["received_at"]) - 20 for r in reps)
    w = m.balances(out)
    got_quote = int(w[(0, 0)][0])
    got_base = int(w[(0, 1)][0]) + int(w[(0, 1)][1])
    got_held = int(w[(0, 1)][1])
    got_to = sum(px * abs(n) for _, px, n in got_rows)
    _compare(got_rows, got_held, got_quote, got_base, got_to, float(out.nav), exp_rows, exp_held, exp_quote, exp_base, exp_to, exp_nav)

    with pytest.raises(AssertionError):
        _compare(got_rows, got_held, got_quote, got_base, got_to + 1, float(out.nav), exp_rows, exp_held, exp_quote, exp_base, exp_to, exp_nav)

    _record({"round": "AG241", "tag": "ENGINE", "fb": feedback, "path": path, "act": activation, "high": high, "rows": got_rows, "turnover": got_to})


@pytest.mark.parametrize("feedback", m.FEEDBACK_POLICIES)
@pytest.mark.parametrize("cut", [m.C3 + 19, m.C4 + 19])
def test_ag241_h3_warm_cold_restore_scarce_capacity_prefix(feedback: str, cut: int):
    req = protection_request(activation="first_fill", lots=6, profit_share=QuantitySpecV1("share", 1, 2))
    data = _market("OHLC", 103, 88, 9)
    plan = m.prepare_bar1m_close(req, data, feedback_policy=feedback)
    with m.Bar1MCloseStreamV1(plan, horizon=cut) as warm:
        warm.drain(m.TimedActor())
        pkt = warm.checkpoint(caller_schema=m.CALLER, caller_state=b"ag241")
        warm.append(m.END, expected_generation=0)
        warm.drain(m.TimedActor())
        live = warm.result(finalize=True)

    cp = m.Bar1MCloseCheckpointV1.from_manifest(pkt.manifest(), pkt.packet)
    restored, state = m.Bar1MCloseStreamV1.restore(plan, cp, expected_sha256=pkt.fingerprint, caller_schema=m.CALLER)
    with restored:
        assert state == b"ag241"
        restored.append(m.END, expected_generation=0)
        restored.drain(m.TimedActor())
        cold = restored.result(finalize=True)

    assert m.facts(live) == m.facts(cold)
    assert float(live.nav) == pytest.approx(float(cold.nav), abs=1e-9)
    _record({"round": "AG241", "tag": "ENGINE", "case": "warm_cold", "fb": feedback, "cut": cut, "nav": float(cold.nav)})
