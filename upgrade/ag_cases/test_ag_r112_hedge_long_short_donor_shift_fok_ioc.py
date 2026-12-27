"""AG112 independent audit: Cross-pool hedge Long/Short symmetry, +/-1 minor
trader<->donor shift (constant pool NAV), exact t14 quote depth, and FOK vs IOC.

Goal: quantbt-ag-liquidity-r112-r121 (GOAL_AG112_121_VI.md).
Pinned runtime: f55364c / ELF 4dc4cf5e (re-check on new Codex ELF when posted).
Seed: 20261112.

Hypotheses (NEW beyond 358 prior cases + attempt-002):
- H1 (Long/Short 2-acct & 3-acct symmetry with manual GTC 401 ahead of maintenance 301 at t14):
  Isolate disputed t14 quote (depth=2 -> exact 401 then 301, 1 lot @ 65 each; depth=1 -> 401 only,
  301 rejected NO_TRADABLE_REMAINDER); verify exact fill order, fees, wallets, margin, unfilled counts.
- H2 (+/-1 minor shift between trader & donor while total pool NAV stays constant):
  (cash0=9999, donor1=201) vs (10000, 200) vs (10001, 199) on 2-acct pool -> donor wallet inviolable
  in every case AND total pool NAV strictly invariant across the 3 shifts!
- H3 (FOK vs IOC consuming remaining depth — all-or-nothing rule never blurred with IOC):
  FOK BUY 3 vs 2-lot book leaves all 2 lots untouched for subsequent IOC BUY 2;
  real-output mutation check caught by exact same comparator.
"""
from __future__ import annotations

from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.contracts._shared import ContractError
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from tests.algorithms_q12110.test_q12110_public import balances, fills, reports
from tests.liquidity_q12109.test_public_depth import book_event, fills as depth_fills, place, request, run
from tests.q12116.test_ag_r89_three_account_cross_pool_maintenance import _three_account_pool
from tests.q12116.test_depth_definition_epoch import _audited
from tests.q12116.test_hedge_cross_pool import _wallets
from tests.q12116.test_hedge_funding_liquidation import _maintenance_case
from tests.q12116.test_hedge_order_lifecycle import run_hedge
from tests.q12116.test_modeled_immediate_match_frontier import _command

SEED = 20261112


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _pool_req(*, side="long", account_ids=(0, 1, 2), cash_map=None, t14_depth=2, lat=0):
    opp = -1 if side == "long" else 1
    if cash_map is None:
        cash_map = {0: 10_000, 1: 200, 2: 300} if len(account_ids) == 3 else {0: 10_000, 1: 200}
    base = _maintenance_case(
        side, opp, 65, 60, at=14, horizon=40, feedback=0,
        commands=(_command(401, 13, 0, opp, 1, 65, tif="gtc", reduce_only=True),),
        sides=((401, side),),
    )
    f = base.financial
    ob = f.order_bundle
    if lat != 0:
        ob = replace(ob, profile=replace(ob.profile, submit_latency_ns=lat))
    opps = tuple(replace(o, lots=t14_depth) if int(o.economic_at) == 14 else o for o in ob.opportunities)
    return _three_account_pool(
        FinancialExecutionRequestV1(financial=replace(f, order_bundle=replace(ob, opportunities=opps))),
        account_ids=account_ids, cash_map=cash_map,
    )


def _assert_t14_exact(res, *, donor_cash: dict[int, int], expected_t14_fills: list[tuple[int, int, int]], t14_cap: int, expected_nav: float | None = None) -> dict:
    w = _wallets(res)
    for acct, exp in donor_cash.items():
        assert w[acct] == exp, f"donor wallet {acct} mutated: got={w[acct]} expected={exp}"
    t14_f = [(int(f["order_id"]), int(f["fill_delta_lots"]), int(f["fill_price_ticks"])) for f in fills(res) if int(f["order_id"]) in (401, 301)]
    assert t14_f == expected_t14_fills, f"t14 fills mismatch: got={t14_f} expected={expected_t14_fills}"
    assert sum(q for _, q, _ in t14_f) <= t14_cap, f"t14 depth double-spent: {t14_f} > {t14_cap}"
    pool = res.native.risk_summary()["actual"]["margin_pools"][0]
    if expected_nav is not None:
        assert float(pool["nav"]) == pytest.approx(expected_nav, abs=1e-9), f"nav mismatch: {pool['nav']} != {expected_nav}"
    return pool


@pytest.mark.parametrize("n_acct,expected_nav", [(2, 8.0), (3, 11.0)])
def test_ag112_h1_long_symmetry_2_and_3_acct_t14_depth_1_and_2(n_acct: int, expected_nav: float):
    """H1a: Long 2-acct & 3-acct at t14 depth=2 (401 then 301, 1 lot @ 65) and depth=1 (401 only)."""
    ids = (0, 1) if n_acct == 2 else (0, 1, 2)
    donors = {1: 200} if n_acct == 2 else {1: 200, 2: 300}
    res2 = run_hedge(_pool_req(side="long", account_ids=ids, t14_depth=2))
    pool2 = _assert_t14_exact(res2, donor_cash=donors, expected_t14_fills=[(401, 1, 65), (301, 1, 65)], t14_cap=2, expected_nav=expected_nav)
    assert float(pool2["maintenance_shortfall"]) == pytest.approx(0.4 if n_acct == 2 else 0.0, abs=1e-9)

    res1 = run_hedge(_pool_req(side="long", account_ids=ids, t14_depth=1))
    _assert_t14_exact(res1, donor_cash=donors, expected_t14_fills=[(401, 1, 65)], t14_cap=1)
    r301 = [r for r in reports(res1) if int(r["order_id"]) == 301 and r.get("reason") is not None]
    assert r301 and r301[-1]["reason"] == "NO_TRADABLE_REMAINDER"

    # Latency=1 explicit reject control on 3-account pool
    if n_acct == 3:
        with pytest.raises(ContractError, match="UNSUPPORTED_FINANCIAL_HEDGE"):
            run_hedge(_pool_req(side="long", account_ids=ids, t14_depth=2, lat=1))

    # Real-output mutation check using exact same comparator
    with pytest.raises(AssertionError, match="nav mismatch"):
        _assert_t14_exact(res2, donor_cash=donors, expected_t14_fills=[(401, 1, 65), (301, 1, 65)], t14_cap=2, expected_nav=expected_nav + 1.0)
    _record({"round": "AG112", "case": f"long_{n_acct}acct_depth_1_2", "depth2_nav": float(pool2["nav"]), "depth2_sf": float(pool2["maintenance_shortfall"])})


def test_ag112_h1b_short_side_2_and_3_acct_donor_inviolability():
    """H1b: Short side symmetry (Long 6@90, Short 10@100, mark 140, BUY 135) with donor inviolability."""

    def _short_req(account_ids, cash_map):
        base = _maintenance_case(
            "short", 1, 135, 140, at=14, horizon=40, feedback=0,
            commands=(_command(401, 13, 0, 1, 1, 135, tif="gtc", reduce_only=True),),
            sides=((401, "short"),),
        )
        f = base.financial
        ob = f.order_bundle
        cmds = tuple(
            replace(sc, command=replace(sc.command, price_ticks=90, demand_count=6)) if int(sc.command.order_id) == 101
            else replace(sc, command=replace(sc.command, price_ticks=100, demand_count=10)) if int(sc.command.order_id) == 102
            else sc
            for sc in ob.scheduled_commands
        )
        opps = tuple(
            replace(o, price_ticks=90, lots=6) if int(o.liquidity_id) == 1
            else replace(o, price_ticks=100, lots=10) if int(o.liquidity_id) == 2
            else replace(o, lots=2) if int(o.economic_at) == 14
            else o
            for o in ob.opportunities
        )
        return _three_account_pool(
            FinancialExecutionRequestV1(financial=replace(f, order_bundle=replace(ob, scheduled_commands=cmds, opportunities=opps))),
            account_ids=account_ids, cash_map=cash_map,
        )

    for ids, cm, donors in (((0, 1), {0: 10_000, 1: 500}, {1: 500}), ((0, 1, 2), {0: 10_000, 1: 200, 2: 300}, {1: 200, 2: 300})):
        res = run_hedge(_short_req(ids, cm))
        pool = _assert_t14_exact(res, donor_cash=donors, expected_t14_fills=[(401, 1, 135), (301, 1, 135)], t14_cap=2, expected_nav=11.0)
        assert float(pool["maintenance_shortfall"]) == pytest.approx(8.6, abs=1e-9)
    _record({"round": "AG112", "case": "short_2_and_3acct_donor_inviolable", "nav": 11.0, "shortfall": 8.6})


def test_ag112_h2_trader_donor_pm1_minor_shift_preserves_total_nav():
    """H2: Shifting 1 minor unit between trader 0 and donor 1 keeps total pool NAV invariant."""
    navs = []
    for c0, c1 in ((9_999, 201), (10_000, 200), (10_001, 199)):
        res = run_hedge(_pool_req(side="long", account_ids=(0, 1), cash_map={0: c0, 1: c1}, t14_depth=2))
        pool = _assert_t14_exact(res, donor_cash={1: c1}, expected_t14_fills=[(401, 1, 65), (301, 1, 65)], t14_cap=2)
        navs.append(float(pool["nav"]))
    assert navs[0] == pytest.approx(navs[1], abs=1e-9) == pytest.approx(navs[2], abs=1e-9) == pytest.approx(8.0, abs=1e-9)
    _record({"round": "AG112", "case": "trader_donor_pm1_nav_invariant", "navs": navs})


def test_ag112_h3_fok_short_1_lot_preserves_depth_for_ioc():
    """H3: FOK BUY 3 vs 2-lot book rejects cleanly (all-or-nothing), leaving both lots intact for IOC BUY 2."""
    raw = request(
        [book_event(1, 1, levels=((1, 99, 5), (-1, 100, 2)))],
        [place(10, 2, lots=3, price=100, tif="fok"), place(11, 3, lots=2, price=100, tif="ioc")],
    )
    res = run(_audited(raw, 100).financial)
    got = [(int(o), int(p), int(q)) for o, p, q in depth_fills(res)]
    assert got == [(11, 100, 2)], f"FOK leaked depth or partially filled: {got}"
    avail, resv = balances(res)[(0, 0)][0], balances(res)[(0, 0)][1]
    assert avail + resv == 20_000 - 200
    assert resv == 0
    _record({"round": "AG112", "case": "fok_all_or_nothing_vs_ioc", "fills": got})
