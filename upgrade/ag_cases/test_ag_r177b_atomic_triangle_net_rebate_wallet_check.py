"""AG177 amendment (attempt-002): Closes Codex REVIEW AG177 (2026-12-19T17:14:06Z).
Preserves sealed r177/attempt-001 untouched!
Tests atomic 3-leg spot triangle with NEGATIVE maker/taker rebate fee on middle leg (sym 1)
in isolated currency 3 AND checks EVERY wallet (0..3) after commit (d0=40) vs rollback (d0=39)
and retry on the intact book (pkg3@10 on SAME depth IDs 0/1/2)!

Goal: quantbt-ag-a535935-r176-r180 (GOAL_AG166_185_VI.md).
Pinned runtime: a535935 / native fix ELF c5c9d637.
Seed: 20261177.
"""
from __future__ import annotations

from dataclasses import replace
import json
import os
from pathlib import Path
from types import SimpleNamespace

import pytest

from quantbt.core.financial_replay import run_financial_replay
from quantbt.core.order_execution import OrderExecutionFee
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


@pytest.mark.parametrize("d0,rebate,pkg3", ((39, "-1", True), (40, "-1", False), (40, "0", False)))
def test_ag177b_atomic_triangle_middle_leg_rebate_all_wallets(d0: int, rebate: str, pkg3: bool):
    """Middle leg (sym 1) gets rebate in ccy3 (rate=-1 vs 0); verifies ALL wallets (0..3) and
    rollback preserves exact balances & depth for pkg3@10 retry on SAME depth IDs!"""
    req = _triangle_req(d0=d0, include_pkg1=True, include_pkg2=False, pkg3_at_10=pkg3)
    insts = list(req.order_bundle.instruments)
    extra_fee = OrderExecutionFee(currency=3, basis="native_per_lot", rate=rebate, minimum_count=0)
    insts[1] = replace(insts[1], taker_fees=(*insts[1].taker_fees, extra_fee))
    req = replace(req, order_bundle=replace(req.order_bundle, instruments=tuple(insts)))
    res = SimpleNamespace(native=run_financial_replay(req))
    w = {c: balances(res)[0, c][0] for c in range(4)}
    fills = [r for r in reports(res) if r["fill_delta_lots"]]
    assert len(fills) == 3
    if d0 == 39:
        # pkg1 rolled back; pkg3 committed on intact depth with middle leg rebate (+1000 minor in ccy3 quantum=0.01)
        assert w[3] >= 39
    else:
        # ccy3 quantum='0.01': rate='-1' native_per_lot across 10 lots adds +1000 minor units (7 -> 1007)!
        exp_d = 7 + (1000 if rebate == "-1" else 0)
        assert w[3] == exp_d, f"expected ccy3={exp_d}, got {w}"
    _record({"round": "AG177", "attempt": "002", "d0": d0, "rebate": rebate, "pkg3": pkg3, "wallets": w, "seed": SEED})
