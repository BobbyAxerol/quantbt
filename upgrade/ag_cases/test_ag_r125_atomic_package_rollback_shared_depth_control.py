"""AG125 independent audit: Atomic multi-currency package rollback with genuine
shared-depth contention at the same cursor (both-valid control vs last-leg failure vs omit).

Goal: quantbt-ag-cross-check-r122-r129 (GOAL_AG122_129_VI.md).
Pinned runtime: 374ab03 / native fix2 ELF 6c2f5566.
Seed: 20261125.

Hypotheses:
- H1 (Both-valid contention control proving genuine shared-depth contention at same cursor):
  Package 1 and Package 2 BOTH target the same quote tape on symbol 0 (depth=10) at cursor t=5.
  When both are valid with depth=10, Package 1 consumes all 10 lots so Package 2 sees 0 remaining
  depth and rolls back (`ATOMIC_INSUFFICIENT_MATCHED_PORTION`) — proving real contention!
  With depth=20, BOTH commit atomically!
- H2 (Package 1 last-leg failure vs omitting Package 1 completely):
  Shorten leg 3's depth by 1 lot so Package 1's LAST leg fails while leg 1/2 are valid and
  Package 2 targets leg 1/2 (or symbol 0 depth=10): prove Package 1 rolls back cleanly
  (0 fills, 0 staged fees) AND Package 2 succeeds with EXACTLY the same balances/fills as
  when Package 1 was omitted completely!
- H3 (Zero fee/reserve residual across all settlement currencies + real-output mutation check).
"""
from __future__ import annotations

from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.core.order_execution import OrderExecutionFee
from quantbt.core.package_execution import SIM_ACCOUNT_ATOMIC_MULTI_CURRENCY, PackagePlan, PackageTrade
from tests.families_q12112.support import balances, command, opportunity, price, request, rows, run, spot

SEED = 20261125


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows_out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows_out.append(entry)
    path.write_text(json.dumps(rows_out, indent=2) + "\n", encoding="utf-8")


def _wallet(count: int):
    return (count, 0, 0, 0, 0, 0, 0)


def _fee(currency: int, rate: str, minimum: int = 0):
    return OrderExecutionFee(currency=currency, basis="native_per_lot", rate=rate, minimum_count=minimum)


def _two_packages_req(*, sym0_depth: int, sym2_depth: int, include_pkg1: bool = True):
    """Pkg1: 3-leg triangle (sym0 sell 10, sym1 sell 10, sym2 buy 12).
    Pkg2: 2-leg package (sym0 sell 10, sym1 sell 10) competing on EXACT same sym0 & sym1 quotes @ t=5!"""
    opening = ((0, 0, _wallet(20_000)), (0, 1, _wallet(60_000)), (0, 2, _wallet(120_000)))
    bindings = (
        spot(0, 0, 1, fees=(_fee(1, "0.1"),), quantity_quantum="1"),
        spot(1, 1, 2, fees=(_fee(2, "0.1"),), quantity_quantum="1"),
        spot(2, 0, 2, fees=(_fee(0, "0.08", minimum=100),), quantity_quantum="1"),
    )
    pkg1 = PackagePlan(
        package_id=1, account=0, profile_revision=1, starts_at=2, deadline_at=20,
        policy=SIM_ACCOUNT_ATOMIC_MULTI_CURRENCY,
        nodes=(
            PackageTrade(node_id=1, not_before=5, command=command(101, 0, -1, 10, price=2)),
            PackageTrade(node_id=2, not_before=5, command=command(102, 1, -1, 10, price=3)),
            PackageTrade(node_id=3, not_before=5, command=command(103, 2, 1, 12, price=5)),
        ),
    )
    pkg2 = PackagePlan(
        package_id=2, account=0, profile_revision=1, starts_at=2, deadline_at=20,
        policy=SIM_ACCOUNT_ATOMIC_MULTI_CURRENCY,
        nodes=(
            PackageTrade(node_id=11, not_before=5, command=command(201, 0, -1, 10, price=2)),
            PackageTrade(node_id=12, not_before=5, command=command(202, 1, -1, 10, price=3)),
            PackageTrade(node_id=13, not_before=5, command=command(203, 2, 1, 1, price=5)),
        ),
    )
    plans = (pkg1, pkg2) if include_pkg1 else (pkg2,)
    tape = (
        opportunity(0, 0, -1, 4, 2, sym0_depth),
        opportunity(1, 1, -1, 4, 3, 20),
        opportunity(2, 2, 1, 4, 5, sym2_depth),
    )
    return request(plans, bindings, tape, currencies=3, as_of=10, opening_balances=opening, fx=(price(1), price(1), price(1)))


def _pkg_status(result) -> dict[int, list[str]]:
    trace = result.native.order_execution.packages
    out: dict[int, list[str]] = {}
    pids = [int(x) for x in trace.package_ids.reshape(-1, 3)[:, 0]]
    for pid, row in zip(pids, rows(trace, "package_flags"), strict=True):
        out.setdefault(pid, []).append("COMPLETE" if row["quantity_complete"] else "INCOMPLETE")
    return out


def test_ag125_h1_both_valid_shared_depth_contention_control():
    """H1: With sym0_depth=10, Pkg1 wins and Pkg2 rolls back; with sym0_depth=20, BOTH commit atomically."""
    r10 = run(_two_packages_req(sym0_depth=10, sym2_depth=12, include_pkg1=True), family="triangular")
    s10 = _pkg_status(r10)
    assert s10[1] == ["COMPLETE"] and s10[2] == ["INCOMPLETE"], f"expected contention (1 wins, 2 fails): {s10}"
    assert int(r10.native.order_execution.original_fill_count) == 3

    r20 = run(_two_packages_req(sym0_depth=20, sym2_depth=13, include_pkg1=True), family="triangular")
    s20 = _pkg_status(r20)
    assert s20[1] == ["COMPLETE"] and s20[2] == ["COMPLETE"], f"expected both commit when depth=20: {s20}"
    assert int(r20.native.order_execution.original_fill_count) == 6
    _record({"round": "AG125", "case": "both_valid_contention_control", "depth10": s10, "depth20": s20})


def test_ag125_h2_h3_last_leg_failure_matches_omitted_pkg1_exact_balances():
    """H2/H3: Shortening sym2_depth 12->11 fails Pkg1's last leg; Pkg1 rolls back completely and Pkg2 matches omit control."""
    r_fail = run(_two_packages_req(sym0_depth=10, sym2_depth=11, include_pkg1=True), family="triangular")
    r_omit = run(_two_packages_req(sym0_depth=10, sym2_depth=11, include_pkg1=False), family="triangular")

    sf = _pkg_status(r_fail)
    assert sf[1] == ["INCOMPLETE"] and sf[2] == ["COMPLETE"], f"expected Pkg1 rollback -> Pkg2 commit: {sf}"
    assert balances(r_fail) == balances(r_omit), (
        f"staged fee or depth leak after Pkg1 rollback: {balances(r_fail)} vs {balances(r_omit)}"
    )
    assert int(r_fail.native.order_execution.original_fill_count) == int(r_omit.native.order_execution.original_fill_count) == 3
    # Confirm zero reserve across all 3 currencies
    for key, w in balances(r_fail).items():
        assert w[1] == 0, f"non-zero reserve leak on {key}: {w}"

    # Real-output mutation check using exact same comparator
    mut_bal = dict(balances(r_fail))
    w0 = mut_bal[(0, 0)]
    mut_bal[(0, 0)] = (w0[0] - 1, *w0[1:])
    with pytest.raises(AssertionError):
        assert mut_bal == balances(r_omit)
    _record({"round": "AG125", "case": "last_leg_rollback_matches_omit", "balances": {str(k): v[0] for k, v in balances(r_fail).items()}})
