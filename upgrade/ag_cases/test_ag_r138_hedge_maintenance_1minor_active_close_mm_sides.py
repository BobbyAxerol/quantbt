"""AG138 independent audit: Maintenance margin 1-minor boundary on cross-pool hedge
with active close GTC arriving alongside mandate IOC: exact sufficient vs short-by-1 lot,
minimum fee, inviolable donors, post-close non-breach vs still-in-breach, and independent
Decimal MM reconstruction per side (Long & Short) with zero depth reuse.

Goal: quantbt-ag-a535935-r134-r141 (GOAL_AG134_141_VI.md).
Pinned runtime: a535935 / native fix ELF c5c9d637.
Seed: 20261138.
"""
from __future__ import annotations

from dataclasses import replace
from decimal import Decimal
import json
import os
from pathlib import Path

import pytest

from quantbt.core.financial_transport import FinancialExecutionRequestV1
from tests.algorithms_q12110.test_q12110_public import fills
from tests.q12116.test_ag_r89_three_account_cross_pool_maintenance import _three_account_pool
from tests.q12116.test_hedge_cross_pool import _wallets
from tests.q12116.test_hedge_funding_liquidation import _maintenance_case
from tests.q12116.test_hedge_order_lifecycle import hedge_positions, run_hedge
from tests.q12116.test_modeled_immediate_match_frontier import _command

SEED = 20261138


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _decimal_pool_mm_nav(*, wallets_minor: dict[int, int], long_lots: int, long_entry: int, short_lots: int, short_entry: int, mark: int, mm_rate: str = "0.01"):
    cash = sum(Decimal(v) for v in wallets_minor.values()) * Decimal("0.01")
    upnl = Decimal(long_lots) * (Decimal(mark) - Decimal(long_entry)) + Decimal(short_lots) * (Decimal(short_entry) - Decimal(mark))
    gross = (Decimal(abs(long_lots)) + Decimal(abs(short_lots))) * Decimal(mark)
    mm = gross * Decimal(mm_rate)
    nav = cash + upnl
    return float(nav), float(mm), float(max(Decimal(0), mm - nav))


def _long_req(*, cash0: int, mark: int, t14_depth: int, max_lots: int = 4):
    base = _maintenance_case(
        "long", -1, 65, mark, at=14, horizon=40, feedback=0,
        commands=(_command(401, 13, 0, -1, 1, 65, tif="gtc", reduce_only=True),),
        sides=((401, "long"),),
    )
    f = base.financial
    ob = f.order_bundle
    opps = tuple(replace(o, lots=t14_depth) if int(o.economic_at) == 14 else o for o in ob.opportunities)
    nc = tuple(
        replace(e, payload=(*e.payload[:5], max_lots, *e.payload[6:]))
        if e.kind.startswith("order_maintenance_ioc") else e
        for e in f.carry_bundle.events
    )
    return _three_account_pool(
        FinancialExecutionRequestV1(financial=replace(
            f, order_bundle=replace(ob, opportunities=opps), carry_bundle=replace(f.carry_bundle, events=nc)
        )),
        account_ids=(0, 1, 2), cash_map={0: cash0, 1: 200, 2: 300},
    )


def test_ag138_h1_h2_long_active_close_non_breach_vs_breach_and_depth_1_vs_2():
    """H1/H2: Non-breach control (cash0=14400, mark=60 -> 301 silent) vs breach w/ depth=1 (401 only) & depth=2 (401+301)."""
    # Non-breach after active close GTC 401
    r_ok = run_hedge(_long_req(cash0=14_400, mark=60, t14_depth=2))
    t14_ok = [(int(x["order_id"]), int(x["fill_delta_lots"])) for x in fills(r_ok) if int(x["order_id"]) in (401, 301)]
    assert t14_ok == [(401, 1)]
    w_ok = _wallets(r_ok)
    assert w_ok == {0: 10_600, 1: 200, 2: 300}
    nav, mm, sf = _decimal_pool_mm_nav(wallets_minor=w_ok, long_lots=9, long_entry=100, short_lots=6, short_entry=110, mark=60)
    assert nav >= mm and sf == 0.0

    # Breach with depth=1: GTC 401 consumes the only lot; mandate 301 cannot reuse depth!
    r_d1 = run_hedge(_long_req(cash0=10_000, mark=60, t14_depth=1))
    t14_d1 = [(int(x["order_id"]), int(x["fill_delta_lots"])) for x in fills(r_d1) if int(x["order_id"]) in (401, 301)]
    assert t14_d1 == [(401, 1)]
    assert _wallets(r_d1)[1] == 200 and _wallets(r_d1)[2] == 300

    # Breach with +/-1 minor boundary around k=2 (10899 vs 10900 at mark=55, depth=4)
    r_m1 = run_hedge(_long_req(cash0=10_899, mark=55, t14_depth=4))
    r_p0 = run_hedge(_long_req(cash0=10_900, mark=55, t14_depth=4))
    assert [(int(x["order_id"]), int(x["fill_delta_lots"])) for x in fills(r_m1) if int(x["order_id"]) in (401, 301)] == [(401, 1), (301, 1)]
    assert [(int(x["order_id"]), int(x["fill_delta_lots"])) for x in fills(r_p0) if int(x["order_id"]) in (401, 301)] == [(401, 1), (301, 2)]
    assert _wallets(r_m1) == {0: 3499, 1: 200, 2: 300}
    assert _wallets(r_p0) == {0: 0, 1: 200, 2: 300}

    # Verify independent Decimal MM matches engine pool summary
    p_m1 = r_m1.native.risk_summary()["actual"]["margin_pools"][0]
    nav_m, mm_m, sf_m = _decimal_pool_mm_nav(wallets_minor=_wallets(r_m1), long_lots=8, long_entry=100, short_lots=6, short_entry=110, mark=55)
    assert float(p_m1["nav"]) == pytest.approx(nav_m, abs=1e-9)
    assert float(p_m1["maintenance_margin"]) == pytest.approx(mm_m, abs=1e-9)
    assert float(p_m1["maintenance_shortfall"]) == pytest.approx(sf_m, abs=1e-9)

    with pytest.raises(AssertionError):
        assert float(p_m1["maintenance_margin"]) == pytest.approx(mm_m + 0.1, abs=1e-9)
    _record({"round": "AG138", "case": "long_1minor_active_close_mm", "m1_wallets": {str(k): v for k, v in _wallets(r_m1).items()}, "p0_wallets": {str(k): v for k, v in _wallets(r_p0).items()}})


def test_ag138_h3_short_side_decimal_mm_no_depth_reuse():
    """H3: Short side active close + mandate IOC with depth=2 -> exact 401(1) + 301(1), independent Decimal MM match."""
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
    req = _three_account_pool(
        FinancialExecutionRequestV1(financial=replace(f, order_bundle=replace(ob, scheduled_commands=cmds, opportunities=opps))),
        account_ids=(0, 1), cash_map={0: 10_000, 1: 500},
    )
    res = run_hedge(req)
    t14 = [(int(x["order_id"]), int(x["fill_delta_lots"]), int(x["fill_price_ticks"])) for x in fills(res) if int(x["order_id"]) in (401, 301)]
    assert t14 == [(401, 1, 135), (301, 1, 135)]
    assert sum(q for _, q, _ in t14) == 2
    w = _wallets(res)
    assert w == {0: 2600, 1: 500}
    nav, mm, sf = _decimal_pool_mm_nav(wallets_minor=w, long_lots=6, long_entry=90, short_lots=8, short_entry=100, mark=140)
    pool = res.native.risk_summary()["actual"]["margin_pools"][0]
    assert float(pool["nav"]) == pytest.approx(nav, abs=1e-9)
    assert float(pool["maintenance_margin"]) == pytest.approx(mm, abs=1e-9)
    assert float(pool["maintenance_shortfall"]) == pytest.approx(sf, abs=1e-9)
    _record({"round": "AG138", "case": "short_decimal_mm_no_reuse", "nav": nav, "mm": mm, "sf": sf})
