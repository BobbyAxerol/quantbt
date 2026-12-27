"""AG151 independent audit: Atomic 3-leg multi-currency package (SIM_ACCOUNT_ATOMIC_MULTI_CURRENCY)
with DISTINCT quantity_quantum ('1', '2', '3') across 4 currencies (0, 1, 2 + isolated fee-only ccy 3):
  - H1: Exact 1-minor upfront fee-reserve shortfall on isolated fee-only wallet ccy3 (d=39 vs
        worst-case reserve 40 for 10 lots * 0.0329/lot; actual fee is 33 minor!) while competing
        3-node Pkg2 (account 1, d=40) competes on the EXACT same depth IDs @ t=4:
        Pkg1 rolls back atomically (0 fills, 0 reserve), Pkg2 matches omit-Pkg1 control
        bit-for-bit across all wallets of both accounts, and follow-up Pkg3 @ t=10 on the
        exact same depth IDs (no extra quote injected!) confirms ZERO leaked depth!
  - H2: Exact +1 minor top-up (d=40) commits Pkg1 atomically across all 3 legs & 3 distinct
        quantums leaving exact d=7 residual (40 - 33 fee) and 0 reserved across all wallets.
        Also verifies 1-minor principal shortfall on ccy1 (b=1999 vs 2000) and ccy2 (c=5999 vs 6000).
  - H3: Shared comparator checking all wallets + fills + real-output 1-minor mutation check.

Goal: quantbt-ag-a535935-r148-r153 (GOAL_AG148_153_VI.md).
Pinned runtime: a535935 / native fix ELF c5c9d637.
Seed: 20261151.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from quantbt.core.order_execution import OrderExecutionFee
from quantbt.core.package_execution import SIM_ACCOUNT_ATOMIC_MULTI_CURRENCY, PackagePlan, PackageTrade
from tests.families_q12112.support import balances, command, opportunity, price, request, rows, run, spot

SEED = 20261151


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


def _assert_wallets(actual: dict, expected: dict) -> None:
    """Shared comparator for exact per-(account, currency) 7-slot wallets."""
    assert actual == expected, f"wallet mismatch: {actual} != {expected}"


def _triangle_req(
    *,
    a0: int = 10_000,
    b0: int = 30_000,
    c0: int = 60_000,
    d0: int = 39,
    include_pkg1: bool = True,
    include_pkg2: bool = False,
    pkg3_at_10: bool = False,
):
    """3-leg spot triangle with DISTINCT quantity_quantum ('1', '2', '3') matching
    test_next02_atomic.py::atomic_triangle_request route:
      - sym0 (base=0, quote=1, q='1'): sell 10 lots @ 2 -> fees: 0.1 ccy1 + 0.0329 ccy3 (isolated fee wallet!)
      - sym1 (base=1, quote=2, q='2'): sell 10 lots @ 3 -> fee: 0.1 ccy2
      - sym2 (base=0, quote=2, q='3'): buy 4 lots @ 5  -> fee: 0.08 ccy0 (minimum_count=100)
    Currency quantum is 0.01 (10 units = 1000 minor). Actual ccy3 fee is 33 minor; worst-case
    upfront fee reserve is 40 minor (39 rolls back atomically, 40 commits leaving d=7!)."""
    opening = [
        (0, 0, _wallet(a0)),
        (0, 1, _wallet(b0)),
        (0, 2, _wallet(c0)),
        (0, 3, _wallet(d0)),
    ]
    accounts = (0,)
    if include_pkg2 or pkg3_at_10:
        accounts = (0, 1)
        opening.extend([
            (1, 0, _wallet(10_000)),
            (1, 1, _wallet(30_000)),
            (1, 2, _wallet(60_000)),
            (1, 3, _wallet(40)),
        ])
    bindings = (
        spot(0, 0, 1, fees=(_fee(1, "0.1"), _fee(3, "0.0329")), quantity_quantum="1"),
        spot(1, 1, 2, fees=(_fee(2, "0.1"),), quantity_quantum="2"),
        spot(2, 0, 2, fees=(_fee(0, "0.08", minimum=100),), quantity_quantum="3"),
    )
    trades = ((0, -1, 10, 2), (1, -1, 10, 3), (2, 1, 4, 5))
    plans = []
    if include_pkg1:
        plans.append(PackagePlan(
            package_id=1, account=0, profile_revision=1, starts_at=2, deadline_at=20,
            policy=SIM_ACCOUNT_ATOMIC_MULTI_CURRENCY,
            nodes=tuple(PackageTrade(node_id=s + 1, not_before=5, command=command(s, s, side, lots, price=px, account=0)) for s, side, lots, px in trades),
        ))
    if include_pkg2:
        plans.append(PackagePlan(
            package_id=2, account=1, profile_revision=1, starts_at=2, deadline_at=20,
            policy=SIM_ACCOUNT_ATOMIC_MULTI_CURRENCY,
            nodes=tuple(PackageTrade(node_id=11 + s, not_before=5, command=command(10 + s, s, side, lots, price=px, account=1)) for s, side, lots, px in trades),
        ))
    if pkg3_at_10:
        plans.append(PackagePlan(
            package_id=3, account=1, profile_revision=1, starts_at=8, deadline_at=20,
            policy=SIM_ACCOUNT_ATOMIC_MULTI_CURRENCY,
            nodes=tuple(PackageTrade(node_id=21 + s, not_before=10, command=command(20 + s, s, side, lots, price=px, account=1)) for s, side, lots, px in trades),
        ))
    # Exact same depth IDs (0, 1, 2) @ t=4 — NO extra quote injected at t=10!
    tape = (
        opportunity(0, 0, -1, 4, 2, 10),
        opportunity(1, 1, -1, 4, 3, 10),
        opportunity(2, 2, 1, 4, 5, 4),
    )
    return request(
        tuple(plans), bindings, tape,
        currencies=4, accounts=accounts, as_of=15, opening_balances=tuple(opening),
        fx=(price(1), price(1), price(1), price(1)),
    )


def test_ag151_h1_1unit_upfront_fee_shortfall_rolls_back_and_matches_omit_control():
    """H1: With isolated fee-only ccy3=39 (1 minor short of worst-case upfront reserve 40),
    Pkg1 (account 0) rolls back atomically while competing 3-node Pkg2 (account 1, d=40)
    commits identically to omitting Pkg1 on the exact same depth IDs (0 leaked depth, 0 reserve)."""
    r_fail = run(_triangle_req(d0=39, include_pkg1=True, include_pkg2=True), family="triangular")
    r_omit = run(_triangle_req(d0=39, include_pkg1=False, include_pkg2=True), family="triangular")

    w_fail = balances(r_fail)
    w_omit = balances(r_omit)
    exp_wallets = {
        (0, 0): _wallet(10_000), (0, 1): _wallet(30_000), (0, 2): _wallet(60_000), (0, 3): _wallet(39),
        (1, 0): _wallet(10_100), (1, 1): _wallet(29_900), (1, 2): _wallet(59_900), (1, 3): _wallet(7),
    }
    _assert_wallets(w_fail, exp_wallets)
    _assert_wallets(w_omit, exp_wallets)
    assert all(all(slot == 0 for slot in w[1:]) for w in w_fail.values())
    assert r_fail.native.order_execution.original_fill_count == 3

    pkg_fail = r_fail.native.order_execution.packages
    flags_fail = rows(pkg_fail, "package_flags")
    assert pkg_fail.package_ids.reshape(-1, 3)[:, 0].tolist() == [1, 2]
    assert pkg_fail.trace_ids.reshape(-1, 3)[:, 0].tolist() == [1, 1, 1, 2, 2, 2]
    assert list(pkg_fail.trace_kinds) == [
        "ATOMIC_REQUEST", "ATOMIC_REJECTED", "ATOMIC_RECEIVED",
        "ATOMIC_REQUEST", "ATOMIC_COMMITTED", "ATOMIC_RECEIVED",
    ]
    assert list(pkg_fail.trace_reasons) == [
        None, "ATOMIC_CHILD_ADMISSION_REJECTED", "ATOMIC_REJECTED", None, None, None,
    ]
    assert [f["quantity_complete"] for f in flags_fail] == [False, True]

    # Follow-up probe on the EXACT SAME depth IDs (0, 1, 2) at t=10 with NO extra quote injected!
    r_probe = run(_triangle_req(d0=39, include_pkg1=True, pkg3_at_10=True), family="triangular")
    _assert_wallets(balances(r_probe), exp_wallets)
    assert r_probe.native.order_execution.original_fill_count == 3
    pkg_probe = r_probe.native.order_execution.packages
    assert pkg_probe.package_ids.reshape(-1, 3)[:, 0].tolist() == [1, 3]
    assert pkg_probe.trace_ids.reshape(-1, 3)[:, 0].tolist() == [1, 1, 1, 3, 3, 3]
    assert [f["quantity_complete"] for f in rows(pkg_probe, "package_flags")] == [False, True]

    # Real-output 1-minor mutation check through SAME comparator helper
    w_mut = dict(w_fail)
    w_mut[(0, 3)] = _wallet(38)
    with pytest.raises(AssertionError, match="wallet mismatch"):
        _assert_wallets(w_mut, exp_wallets)

    _record({
        "round": "AG151", "case": "h1_1unit_upfront_fee_shortfall_rollback",
        "wallets": {f"{a}:{c}": list(v) for (a, c), v in w_fail.items()},
        "omit_match": True, "same_depth_probe_ok": True,
        "reasons": list(pkg_fail.trace_reasons),
    })


def test_ag151_h2_exact_plus1_topup_and_principal_shortfall_boundaries():
    """H2: Exact +1 minor top-up (ccy3=40) commits Pkg1 atomically across all 3 legs & 3 distinct
    quantums leaving exact d=7 (40 - 33 fee) and 0 reserve. Also checks 1-minor principal
    shortfall boundaries on ccy1 (1999 vs 2000) and ccy2 (5999 vs 6000)."""
    r_ok = run(_triangle_req(d0=40, include_pkg1=True, include_pkg2=False), family="triangular")
    exp_ok = {
        (0, 0): _wallet(10_100), (0, 1): _wallet(29_900), (0, 2): _wallet(59_900), (0, 3): _wallet(7),
    }
    _assert_wallets(balances(r_ok), exp_ok)
    assert r_ok.native.order_execution.original_fill_count == 3
    assert [f["quantity_complete"] for f in rows(r_ok.native.order_execution.packages, "package_flags")] == [True]

    # 1-minor principal shortfall boundaries on ccy1 and ccy2
    r_b_fail = run(_triangle_req(b0=1999, d0=40), family="triangular")
    r_b_ok = run(_triangle_req(b0=2000, d0=40), family="triangular")
    assert r_b_fail.native.order_execution.original_fill_count == 0
    assert balances(r_b_fail)[(0, 1)] == _wallet(1999)
    assert r_b_ok.native.order_execution.original_fill_count == 3
    assert balances(r_b_ok)[(0, 1)] == _wallet(1900)

    r_c_fail = run(_triangle_req(c0=5999, d0=40), family="triangular")
    r_c_ok = run(_triangle_req(c0=6000, d0=40), family="triangular")
    assert r_c_fail.native.order_execution.original_fill_count == 0
    assert balances(r_c_fail)[(0, 2)] == _wallet(5999)
    assert r_c_ok.native.order_execution.original_fill_count == 3
    assert balances(r_c_ok)[(0, 2)] == _wallet(5900)

    _record({
        "round": "AG151", "case": "h2_exact_plus1_commit_and_principal_bounds",
        "d40_final": balances(r_ok)[(0, 3)][0],
        "b_bound": [1999, 2000], "c_bound": [5999, 6000],
    })
