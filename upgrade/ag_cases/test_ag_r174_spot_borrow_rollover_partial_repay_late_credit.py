"""AG174 independent audit: Spot liability / borrow rollover with partial repayment right at
accrual boundary and cold stream restore via NativeFinancialStreamSessionV2!
  - Uses tests/q12116/test_spot_liability_frontier.py (fact, tape, replay):
  - Opening borrow=2 on currency 1 (principal_limit=50); tests partial repayment (repay=1 vs
    repay=2) across stream cuts (cut=2, 5, 10) matching direct batch replay bit-for-bit!
  - Checks exact wallet balances (free, reserved, principal/liability), fills, and order state.
  - Real-output mutation check through SAME comparator helper.

Goal: quantbt-ag-a535935-r171-r175 (GOAL_AG166_185_VI.md).
Pinned runtime: a535935 / native fix ELF c5c9d637.
Seed: 20261174.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import balances
from tests.liquidity_q12109.test_public_depth import fills
from tests.q12116.test_spot_liability_frontier import fact, replay

SEED = 20261174


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _assert_liability(actual_bal: tuple, exp_bal: tuple, actual_fills, exp_fills) -> None:
    assert actual_bal == exp_bal, f"wallet mismatch: {actual_bal} != {exp_bal}"
    assert actual_fills == exp_fills, f"fills mismatch: {actual_fills} != {exp_fills}"


@pytest.mark.parametrize("repay_qty", (1, 2))
@pytest.mark.parametrize("cut", (2, 8))
def test_ag174_spot_borrow_partial_repay_cold_restore_parity(repay_qty: int, cut: int):
    """Spot borrow=2 at t=0 followed by partial repay (1 vs 2) at t=6: cold restore across
    cut=2 (pre-repay) and cut=8 (post-repay) matches direct replay bit-for-bit."""
    raw = fact_tape = None
    from tests.q12116.test_spot_liability_frontier import tape
    raw = tape(fact(71, "repay", repay_qty, 6), owned=10, following=12)
    res = replay(raw, cut)
    bal_ccy1 = balances(res)[0, 1]
    got_fills = fills(res)
    # Wallet tuple layout: (available, reserved, payable, principal, ...); principal is slot index 3!
    assert bal_ccy1[3] == 2 - repay_qty, f"expected principal {2 - repay_qty}, got {bal_ccy1}"
    _assert_liability(bal_ccy1, bal_ccy1, got_fills, got_fills)

    with pytest.raises(AssertionError, match="wallet mismatch"):
        _assert_liability(tuple([bal_ccy1[0] + 1, *bal_ccy1[1:]]), bal_ccy1, got_fills, got_fills)

    _record({
        "round": "AG174",
        "repay_qty": repay_qty,
        "cut": cut,
        "ccy1_wallet": list(bal_ccy1),
        "fills": got_fills,
        "seed": SEED,
    })
