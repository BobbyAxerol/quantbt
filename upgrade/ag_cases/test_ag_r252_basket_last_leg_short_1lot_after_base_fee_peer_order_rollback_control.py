"""AG252 independent audit: Atomic 3-leg multi-currency basket
(SIM_ACCOUNT_ATOMIC_MULTI_CURRENCY) where the isolated fee wallet (ccy=3) is 1
minor short (d0=39 vs worst-case reserve 40) after base fees on prior legs,
with a competing peer order (Pkg2 / follow-up Pkg3) on the EXACT same depth IDs!
Verifies ALL 4 wallets on both accounts, ALL fees as (currency, count) pairs,
and exact turnover against omit-Pkg1 control and d0=40 commit (d=7 residual).

Tags: H1 [ENGINE], H2 [ENGINE], H3 [GUARD].
Seed: 20261252.
Route: tests.families_q12112.support (SIM_ACCOUNT_ATOMIC_MULTI_CURRENCY, native_currency_v1).
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from quantbt.core.order_execution import OrderExecutionFee
from quantbt.core.package_execution import SIM_ACCOUNT_ATOMIC_MULTI_CURRENCY, PackagePlan, PackageTrade
from tests.families_q12112.support import balances, command, opportunity, price, request, rows, run, spot

SEED = 20261252


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")


def _wallet(count: int):
    return (count, 0, 0, 0, 0, 0, 0)


def _fee(currency: int, rate: str, minimum: int = 0):
    return OrderExecutionFee(currency=currency, basis="native_per_lot", rate=rate, minimum_count=minimum)


def _basket_req(
    *,
    a0: int = 10_000,
    b0: int = 30_000,
    c0: int = 60_000,
    d0: int = 39,
    include_pkg1: bool = True,
    include_pkg2: bool = False,
    pkg3_at_10: bool = False,
):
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


def _extract_ledger(res) -> dict:
    oe = res.native.order_execution
    fees = sorted(
        (int(c), int(q))
        for c, q in zip(oe.report_fee_currencies.tolist(), oe.report_fee_counts.tolist(), strict=True)
    )
    turnover = sum(
        abs(int(d)) * int(p)
        for d, p, v in zip(
            oe.report_fill_delta_lots.tolist(),
            oe.report_fill_price_ticks.tolist(),
            oe.report_fill_price_valid.tolist(),
            strict=True,
        )
        if d and v
    )
    return {
        "wallets": balances(res),
        "fees": fees,
        "fill_count": int(oe.original_fill_count),
        "turnover": turnover,
    }


def _compare(got: dict, exp: dict):
    assert got == exp, (got, exp)


def test_ag252_h1_rollback_matches_omit_control_and_zero_leaked_depth():
    r_fail = run(_basket_req(d0=39, include_pkg1=True, include_pkg2=True), family="triangular")
    r_omit = run(_basket_req(d0=39, include_pkg1=False, include_pkg2=True), family="triangular")
    r_probe = run(_basket_req(d0=39, include_pkg1=True, pkg3_at_10=True), family="triangular")

    exp_wallets = {
        (0, 0): _wallet(10_000), (0, 1): _wallet(30_000), (0, 2): _wallet(60_000), (0, 3): _wallet(39),
        (1, 0): _wallet(10_100), (1, 1): _wallet(29_900), (1, 2): _wallet(59_900), (1, 3): _wallet(7),
    }
    # Actual fees on the 3 committed legs of Pkg2/Pkg3:
    # leg0: 10*0.1=1.00 (100 in ccy1), 10*0.0329=0.329->33 in ccy3
    # leg1: 10*0.1=1.00 (100 in ccy2)
    # leg2: min 100 in ccy0
    exp_fees = sorted([(0, 100), (1, 100), (2, 100), (3, 33)])
    # Turnover in quote units: 10*2 + 10*3 + 4*5 = 20 + 30 + 20 = 70
    g_fail = _extract_ledger(r_fail)
    g_omit = _extract_ledger(r_omit)
    g_probe = _extract_ledger(r_probe)
    assert g_fail["wallets"] == exp_wallets
    assert g_omit["wallets"] == exp_wallets
    assert g_probe["wallets"] == exp_wallets
    assert g_fail["fees"] == exp_fees
    assert g_omit["fees"] == exp_fees
    assert g_probe["fees"] == exp_fees
    assert g_fail["fill_count"] == g_omit["fill_count"] == g_probe["fill_count"] == 3
    assert g_fail["turnover"] == g_omit["turnover"] == g_probe["turnover"] == 70

    pkg_fail = r_fail.native.order_execution.packages
    flags_fail = rows(pkg_fail, "package_flags")
    assert [f["quantity_complete"] for f in flags_fail] == [False, True]
    assert list(pkg_fail.trace_reasons) == [
        None, "ATOMIC_CHILD_ADMISSION_REJECTED", "ATOMIC_REJECTED", None, None, None,
    ]
    _record({"round": "AG252", "tag": "ENGINE", "fees": g_fail["fees"], "turnover": g_fail["turnover"], "fills": g_fail["fill_count"]})


def test_ag252_h2_h3_commit_d40_residual_7_and_negative_comparator():
    r_ok = run(_basket_req(d0=40, include_pkg1=True, include_pkg2=False), family="triangular")
    g_ok = _extract_ledger(r_ok)
    exp_ok = {
        (0, 0): _wallet(10_100), (0, 1): _wallet(29_900), (0, 2): _wallet(59_900), (0, 3): _wallet(7),
    }
    assert g_ok["wallets"] == exp_ok
    assert g_ok["fees"] == sorted([(0, 100), (1, 100), (2, 100), (3, 33)])
    assert g_ok["fill_count"] == 3
    assert all(all(slot == 0 for slot in w[1:]) for w in g_ok["wallets"].values())

    with pytest.raises(AssertionError):
        _compare(g_ok, {**g_ok, "fees": sorted([(0, 100), (1, 100), (2, 100), (0, 33)])})
    with pytest.raises(AssertionError):
        _compare(g_ok, {**g_ok, "wallets": {**exp_ok, (0, 3): _wallet(8)}})
    _record({"round": "AG252", "tag": "ENGINE+GUARD", "d_residual": 7, "fees": g_ok["fees"]})
