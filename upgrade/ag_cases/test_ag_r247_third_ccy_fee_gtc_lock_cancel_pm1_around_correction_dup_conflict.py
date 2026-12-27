"""AG247 independent audit: Third-currency fee (ccy=3) wallet locked by a resting
GTC order while a funding correction updates the fee currency & affected wallets.
Test edit in ('keep', 'cancel', 'shrink'), arrival in (7, 8, 9) (±1 around t=8
correction), cut in (5, 7, 9) across restore, plus exact duplicate replay &
conflicting/invalidated FX guard on recorded three-session foreign fee tape.

Tags: H1 [ENGINE], H2 [ENGINE], H3 [GUARD].
Seed: 20261247.
Route: tests.q12116.test_shared_fee_currency (native_currency_v1) +
       tests.q12116.test_recorded_three_session_fx (NativeFinancialStreamSessionV2).
"""
from __future__ import annotations

from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import balances, reports
from tests.liquidity_q12109.test_public_depth import fills
from tests.q12116.test_recorded_three_session_fx import (
    _check as _fx_check,
    _foreign_tape,
    _run as _fx_run,
)
from tests.q12116.test_shared_fee_currency import books, check
from tests.q12116.test_spot_liability_frontier import replay

SEED = 20261247


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


@pytest.mark.parametrize("edit,remaining", [("keep", 2), ("cancel", 0), ("shrink", 1)])
@pytest.mark.parametrize("arrival", [7, 8, 9])
@pytest.mark.parametrize("cut", [5, 7, 9])
def test_ag247_h1_third_ccy_fee_gtc_lock_edit_arrival_pm1_around_t8(
    edit: str, remaining: int, arrival: int, cut: int
):
    # GTC ETH sell (order 10, ccy=2, fee=2/fill in ccy=3) locks ccy=3 across t=5..t=9.
    # Peer BTC sell (order 11, ccy=1, fee=1 in ccy=3, needs 4 collateral) arrives at t=7,8,9.
    #   - arrival=9: arrives after t=9 print, so order 11 stays reserved (held=4)
    #   - arrival=7 & edit="shrink": arrives before shrink releases collateral, so order 11 is skipped
    #   - otherwise: order 11 executes between order 10's two fills
    tokens = 2 * (1 + remaining) + 4
    raw = books("depth", tokens=tokens, eth=(2,), arrival=arrival, edit=edit)
    out = replay(raw, cut)
    peer_fills = not (arrival == 9 or (arrival == 7 and edit == "shrink"))
    executions = [(10, 3, 1, (2,))]
    if peer_fills:
        executions.append((11, 101, 4, (1,)))
    if remaining:
        executions.append((10, 3, remaining, (2,)))
    check(out, tokens, executions)

    # Extra assertions: exact turnover & report receipt clocks & fee currencies
    got_turnover = sum(px * lots for _, px, lots in fills(out))
    exp_turnover = 3 * 1 + (101 * 4 if peer_fills else 0) + 3 * remaining
    assert got_turnover == exp_turnover, (got_turnover, exp_turnover)
    assert all(r["received_at"] == r["available_at"] + 4 for r in reports(out))
    exp_fee_counts = [2] + ([1] if peer_fills else []) + ([2] if remaining else [])
    assert out.native.order_execution.report_fee_counts.tolist() == exp_fee_counts
    bal3 = balances(out)[0, 3]
    assert bal3[0] + bal3[1] == tokens - sum(exp_fee_counts)
    if arrival == 9:
        assert bal3[1] == 4  # Order 11 still holds collateral
    else:
        assert bal3[1] == 0

    _record({
        "round": "AG247",
        "tag": "ENGINE",
        "edit": edit,
        "arrival": arrival,
        "cut": cut,
        "turnover": got_turnover,
        "nav": float(out.nav),
    })


def test_ag247_h2_recorded_foreign_fee_exact_dup_replay_restore():
    # Exact duplicate import across two restore cuts (6, 18, 42) stays idempotent
    whole, plan = _foreign_tape(cross=True, charges=(1, 1), retry=True)
    seen, results = _fx_run(whole, plan, [6, 18, 42])
    fixings = _fx_check(results[-1], (1, 1))
    assert len(fixings) >= 1
    assert any(t == 27 for t, _ in seen)
    # Check exact native fee counts from closed_action
    group = results[-1].closed_outcomes()["closed_action"]
    rows = {a["action_id"]: a for a in group["source"]["actions"]}
    assert rows["alpha"]["native_fee_counts"] == {0: 1, 1: 2}
    assert rows["beta"]["native_fee_counts"] == {0: 3, 1: 0}
    _record({"round": "AG247", "tag": "ENGINE", "check": "exact_dup_replay", "fixings": len(fixings)})


def test_ag247_h3_guard_invalidated_and_stale_fx_conflict():
    for gap in ("invalidated", "stale"):
        with pytest.raises(ValueError, match="recorded execution refers to a rejected order"):
            _fx_run(*_foreign_tape(gap=gap), [42])
    # Negative comparator check on books output
    raw = books("depth", tokens=10, eth=(2,), arrival=8, edit="keep")
    out = replay(raw, 7)
    with pytest.raises(AssertionError):
        check(out, 10, [(10, 3, 1, (2,)), (11, 101, 4, (2,)), (10, 3, 2, (2,))])
    _record({"round": "AG247", "tag": "GUARD", "checks": ["invalidated_fx", "stale_fx", "neg_comparator"]})
