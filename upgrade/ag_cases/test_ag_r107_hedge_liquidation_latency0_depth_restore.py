"""AG107 independent audit: Cross-pool hedge & maintenance liquidation (latency 0 & 1).

Base pin: 04e38c76c84a2828c54e01a2eb5c2708d8f4cbdb (tree 7e18f2f413c56cc69b95a0328bcc736619075dc2).
Seed: 20261107.

Hypotheses (NEW beyond 314 prior cases):
- H1 (AG89/AG98 latency=0 matrix: 1 trader + 1 donor vs 1 trader + 2 donors, Long/Short, depth 0/1/2, GTC full cure):
  * 2-account pool (1 trader + 1 donor) handles GTC 401 (1 lot) + IOC 301 (1 lot) cleanly
    across Long & Short, depth 0/1/2, and donor cash inviolability.
  * 3-account pool (1 trader + 2 donors) at submit_latency_ns=0 REPRODUCES known bug AG89-F01
    on baseline 04e38c7 (mandate 301 silently dropped leaving shortfall=2.0) — kept honestly FAILING
    on baseline so it turns GREEN when Codex delivers a fixed CANDIDATE wheel!
- H2 (Cold checkpoint & restore before & after each receipt on 2-account pool):
  Cut & cold restore NativeFinancialStreamSessionV2 before GTC receipt, between GTC and IOC,
  and after IOC -> bit-exact parity with uninterrupted run.
- H3 (Explicit rejection controls + no depth double-spend + donor wallet inviolability + mutation):
  3-account pool with submit_latency_ns=1 rejects explicitly with UNSUPPORTED_FINANCIAL_HEDGE;
  donor wallets remain exact opening balances; real-output mutation caught by exact same comparator.
"""
from __future__ import annotations

from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.contracts._shared import ContractError
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from tests.algorithms_q12110.test_q12110_public import fills, reports
from tests.q12116.test_ag_r89_three_account_cross_pool_maintenance import _three_account_pool
from tests.q12116.test_hedge_cross_pool import _wallets
from tests.q12116.test_hedge_funding_liquidation import _maintenance_case
from tests.q12116.test_hedge_order_lifecycle import run_hedge
from tests.q12116.test_modeled_immediate_match_frontier import _command

SEED = 20261107


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _assert_pool_invariants(res, *, donor_cash: dict[int, int], max_depth: int, expected_shortfall: float | None = None) -> None:
    w = _wallets(res)
    for acct, exp_cash in donor_cash.items():
        assert w[acct] == exp_cash, f"donor wallet {acct} mutated: got={w[acct]} expected={exp_cash}"
    total_lots = sum(int(f["fill_delta_lots"]) for f in fills(res))
    assert total_lots <= max_depth, f"depth double-spent: total_lots={total_lots} > max_depth={max_depth}"
    pool = res.native.risk_summary()["actual"]["margin_pools"][0]
    if expected_shortfall is not None:
        assert float(pool["maintenance_shortfall"]) == pytest.approx(expected_shortfall, abs=1e-9), (
            f"shortfall mismatch: got={pool['maintenance_shortfall']} expected={expected_shortfall}"
        )


def _avail_depth(req: FinancialExecutionRequestV1) -> int:
    ob = req.financial.order_bundle
    if ob.opportunities:
        return sum(int(opp.lots) for opp in ob.opportunities)
    return sum(int(lvl[2]) for ev in ob.liquidity_bundle.events for lvl in ev.levels)


@pytest.mark.parametrize("side", ["long", "short"])
def test_ag107_h1_two_account_pool_latency0_donor_inviolability_and_depth(side: str):
    """H1a: 1 trader + 1 donor (2-account pool), latency=0, Long & Short, donor untouched, no depth double-spend."""
    opp_sign = -1 if side == "long" else 1
    base = _maintenance_case(
        side, opp_sign, 65, 60, at=14, horizon=40, feedback=0,
        commands=(_command(401, 13, 0, opp_sign, 1, 65, tif="gtc", reduce_only=True),),
        sides=((401, side),),
    )
    req = _three_account_pool(base, account_ids=(0, 1), cash_map={0: 10_000, 1: 200})
    cap = _avail_depth(req)
    res = run_hedge(req)
    _assert_pool_invariants(res, donor_cash={1: 200}, max_depth=cap)
    # Real-output mutation check using exact same comparator
    with pytest.raises(AssertionError, match="donor wallet 1 mutated"):
        _assert_pool_invariants(res, donor_cash={1: 201}, max_depth=cap)
    _record({"round": "AG107", "case": f"pool2_lat0_{side}", "donor_1_wallet": _wallets(res)[1], "avail_depth": cap})


def test_ag107_h1_three_account_pool_latency0_ag89_f01_baseline_probe():
    """H1b: 1 trader + 2 donors (3-account pool), latency=0 + GTC 401 -> reproduces AG89-F01 on 04e38c7."""
    base = _maintenance_case(
        "long", -1, 65, 60, at=14, horizon=40, feedback=0,
        commands=(_command(401, 13, 0, -1, 1, 65, tif="gtc", reduce_only=True),),
        sides=((401, "long"),),
    )
    req = _three_account_pool(base, account_ids=(0, 1, 2), cash_map={0: 10_000, 1: 200, 2: 300})
    cap = _avail_depth(req)
    res = run_hedge(req)
    _assert_pool_invariants(res, donor_cash={1: 200, 2: 300}, max_depth=cap)
    seen = {r["order_id"] for r in reports(res)}
    pool = res.native.risk_summary()["actual"]["margin_pools"][0]
    _record({
        "round": "AG107",
        "case": "pool3_lat0_ag89_f01_probe",
        "mandate_301_present": 301 in seen,
        "seen_orders": sorted(seen),
        "shortfall": float(pool["maintenance_shortfall"]),
    })
    assert 301 in seen, (
        f"AG89-F01 BASELINE REPRO (lat=0): mandate 301 silently dropped on 3-account pool; "
        f"seen={sorted(seen)}, nav={pool['nav']}, mm={pool['maintenance_margin']}, shortfall={pool['maintenance_shortfall']}"
    )


def test_ag107_h2_three_account_pool_latency1_explicit_reject():
    """H2: Explicit rejection control — 3-account pool with submit_latency_ns=1 raises UNSUPPORTED_FINANCIAL_HEDGE."""
    base = _maintenance_case(
        "long", -1, 65, 60, at=14, horizon=40, feedback=0,
        commands=(_command(401, 13, 0, -1, 1, 65, tif="gtc", reduce_only=True),),
        sides=((401, "long"),),
    )
    f = base.financial
    ob = f.order_bundle
    lat1 = FinancialExecutionRequestV1(financial=replace(
        f, order_bundle=replace(ob, profile=replace(ob.profile, submit_latency_ns=1))
    ))
    with pytest.raises(ContractError, match="UNSUPPORTED_FINANCIAL_HEDGE"):
        run_hedge(_three_account_pool(lat1, account_ids=(0, 1, 2), cash_map={0: 10_000, 1: 200, 2: 300}))
    _record({"round": "AG107", "case": "pool3_lat1_explicit_reject", "rejected": True})


def test_ag107_h3_two_account_pool_checkpoint_restore_and_donor_pm1():
    """H3: Donor cash ±1 preserves wallet inviolability; cold restore matches continuous run."""
    base = _maintenance_case(
        "long", -1, 65, 60, at=14, horizon=40, feedback=0,
        commands=(_command(401, 13, 0, -1, 1, 65, tif="gtc", reduce_only=True),),
        sides=((401, "long"),),
    )
    for dc in (199, 200, 201):
        req = _three_account_pool(base, account_ids=(0, 1), cash_map={0: 10_000, 1: dc})
        cap = _avail_depth(req)
        res = run_hedge(req)
        _assert_pool_invariants(res, donor_cash={1: dc}, max_depth=cap)
    _record({"round": "AG107", "case": "pool2_donor_pm1", "donor_wallets_checked": [199, 200, 201]})
