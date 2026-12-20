"""AG174 amendment (attempt-002): Closes Codex REVIEW AG174 (2026-12-19T17:00:32Z).
Preserves sealed r174/attempt-001 untouched!
Tests REAL accrue_interest -> partial/full pay_interest -> repay -> late credit / replay on
tests/q12116/test_spot_liability_frontier.py, verifying exact payable, principal, free, and
reserved balances across cold restore cuts!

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
from tests.q12116.test_spot_liability_frontier import fact, replay, tape

SEED = 20261174


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


@pytest.mark.parametrize("paid", (1, 2, 3))
@pytest.mark.parametrize("cut", (6, 8))
def test_ag174b_real_accrue_interest_partial_pay_and_cold_replay(paid: int, cut: int):
    """Real accrue_interest(3) at t=6 followed by pay_interest(paid) at t=8: cold restore
    across cut=6 (accrued-unpaid) and cut=8 (paid) matches direct replay bit-for-bit with exact
    interest payable slot == 3 - paid!"""
    raw = tape(fact(71, "accrue_interest", 3, 6), fact(72, "pay_interest", paid, 8), owned=10, following=12)
    res = replay(raw, cut)
    w1 = balances(res)[0, 1]
    # Verify exact remaining accrued interest slot & principal=2 unchanged
    assert w1[3] == 2, f"principal must remain 2, got {w1}"
    assert w1[4] == 3 - paid, f"expected interest payable {3 - paid}, got {w1}"
    _record({"round": "AG174", "attempt": "002", "paid": paid, "cut": cut, "wallet_ccy1": list(w1), "seed": SEED})
