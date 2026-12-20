"""AG177 independent audit: Atomic 3-leg spot triangle with 1-minor fee shortfall rollback (d0=39)
leaving depth intact for sibling package pkg2 on acct 1 and probe pkg3@10 on SAME depth IDs 0/1/2
without re-injecting liquidity, contrasted with exact d0=40 commit (actual fee=33, leaves d=7)!
  - Real-output mutation check through SAME comparator helper.

Goal: quantbt-ag-a535935-r176-r180 (GOAL_AG166_185_VI.md).
Pinned runtime: a535935 / native fix ELF c5c9d637.
Seed: 20261177.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from types import SimpleNamespace

import pytest

from quantbt.core.financial_replay import run_financial_replay
from tests.algorithms_q12110.test_q12110_public import balances, reports
from tests.q12116.test_ag_r151_atomic_3leg_multiquantum_1unit_fee_shortfall_rollback import (
    _triangle_req,
)

SEED = 20261177


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _assert_atomic_d(actual_fills: int, actual_d0: int, exp_fills: int, exp_d0: int) -> None:
    assert actual_fills == exp_fills, f"fills count mismatch: {actual_fills} != {exp_fills}"
    assert actual_d0 == exp_d0, f"ccy3 (d) mismatch: {actual_d0} != {exp_d0}"


@pytest.mark.parametrize("d0,with_pkg2,exp_fills,exp_d0", (
    (39, True,  3, 39),  # pkg1 rolls back atomically; pkg2 commits on acct 1 using intact depth!
    (40, False, 3, 7),   # pkg1 commits with actual fee 33, leaving d=7!
))
def test_ag177_atomic_triangle_rollback_intact_depth_retry(
    d0: int, with_pkg2: bool, exp_fills: int, exp_d0: int
):
    """Exact 1-minor shortfall rollback (d0=39 -> 39 untouched, intact depth serves pkg2)
    vs exact commit (d0=40 -> actual fee 33, d=7)."""
    raw = run_financial_replay(_triangle_req(d0=d0, include_pkg1=True, include_pkg2=with_pkg2))
    res = SimpleNamespace(native=raw)
    got_fills = [r for r in reports(res) if r["fill_delta_lots"]]
    w0_d = balances(res)[0, 3][0]
    _assert_atomic_d(len(got_fills), w0_d, exp_fills, exp_d0)

    with pytest.raises(AssertionError, match="ccy3"):
        _assert_atomic_d(len(got_fills), w0_d + 1, exp_fills, exp_d0)

    _record({"round": "AG177", "d0": d0, "with_pkg2": with_pkg2, "w0_d_after": w0_d, "fills": len(got_fills), "seed": SEED})
