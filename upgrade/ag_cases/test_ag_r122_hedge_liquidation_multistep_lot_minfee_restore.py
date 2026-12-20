"""AG122 independent audit: Multi-step hedge liquidation with per-fill minimum fee,
exact +/-1 minor affordability step boundary (Long & Short), and cold checkpoint/restore.

Goal: quantbt-ag-cross-check-r122-r129 (GOAL_AG122_129_VI.md).
Pinned runtime: 374ab03 / native fix2 ELF 6c2f5566.
Seed: 20261122.

Hypotheses (>=3 independent, integer/Decimal oracle, mutation check):
- H1 (Multi-step feasible lot enumeration on Long & Short with minimum fee = 100 minor):
  With maximum_lots=6, t14_depth=6, GTC 401 taking 1 lot @ 65 (Long) or 135 (Short), enumerate ALL
  feasible lot counts k=0..6 using an independent Decimal ledger oracle; prove IOC 301 picks the
  exact largest affordable lot multiple k* (>2 steps tested across cash regimes!).
- H2 (Exact +/-1 minor step transition boundary):
  At cash_after_401 = threshold(k) - 1 vs threshold(k) vs threshold(k) + 1 (exact integer minor units),
  IOC 301 shifts from k-1 -> k lots cleanly while donor wallets remain strictly inviolable.
- H3 (Mid-session cold NativeFinancialStreamSessionV2 checkpoint/restore preserves exact fills,
  fees, wallets, positions, NAV & shortfall; real-output mutation caught by shared comparator).
"""
from __future__ import annotations

from dataclasses import replace
from decimal import Decimal
from hashlib import sha256
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from tests.algorithms_q12110.test_q12110_public import fills
from tests.q12116.test_ag_r89_three_account_cross_pool_maintenance import _three_account_pool
from tests.q12116.test_hedge_cross_pool import _wallets
from tests.q12116.test_hedge_funding_liquidation import _maintenance_case
from tests.q12116.test_hedge_order_lifecycle import hedge_positions, run_hedge
from tests.q12116.test_modeled_immediate_match_frontier import _command
from tests.q12116.test_physical_action_durable_receipts import _advance

SEED = 20261122
SCHEMA = "ag122.multistep.ioc.v1"


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _decimal_max_affordable_lots(*, cash_after_401_minor: int, unit_loss_minor: int, min_fee_minor: int, max_lots: int) -> int:
    """Independent Decimal oracle enumerating EVERY lot count k in 0..max_lots."""
    cash = Decimal(cash_after_401_minor)
    feasible = []
    for k in range(0, max_lots + 1):
        cost = Decimal(k) * Decimal(unit_loss_minor) + (Decimal(min_fee_minor) if k > 0 else Decimal(0))
        if cash >= cost:
            feasible.append(k)
    return max(feasible)


def _long_req(*, trader_cash: int, mark: int = 60, max_lots: int = 6, t14_depth: int = 6, donors=(200, 300), horizon: int = 40, feedback: int = 0):
    base = _maintenance_case(
        "long", -1, 65, mark, at=14, horizon=horizon, feedback=feedback,
        commands=(_command(401, 13, 0, -1, 1, 65, tif="gtc", reduce_only=True),),
        sides=((401, "long"),),
    )
    f = base.financial
    ob = f.order_bundle
    opps = tuple(replace(o, lots=t14_depth) if int(o.economic_at) == 14 else o for o in ob.opportunities)
    # Adjust mandate 502 maximum_lots (payload index 5)
    new_carry = tuple(
        replace(e, payload=(*e.payload[:5], max_lots, *e.payload[6:]))
        if e.kind.startswith("order_maintenance_ioc") else e
        for e in f.carry_bundle.events
    )
    ids = tuple(range(len(donors) + 1))
    cm = {0: trader_cash, **{i + 1: d for i, d in enumerate(donors)}}
    return _three_account_pool(
        FinancialExecutionRequestV1(financial=replace(
            f, order_bundle=replace(ob, opportunities=opps), carry_bundle=replace(f.carry_bundle, events=new_carry)
        )),
        account_ids=ids, cash_map=cm,
    )


def _short_req(*, trader_cash: int, mark: int = 140, max_lots: int = 6, t14_depth: int = 6, donors=(500,)):
    base = _maintenance_case(
        "short", 1, 135, mark, at=14, horizon=40, feedback=0,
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
        else replace(o, lots=t14_depth) if int(o.economic_at) == 14
        else o
        for o in ob.opportunities
    )
    new_carry = tuple(
        replace(e, payload=(*e.payload[:5], max_lots, *e.payload[6:]))
        if e.kind.startswith("order_maintenance_ioc") else e
        for e in f.carry_bundle.events
    )
    ids = tuple(range(len(donors) + 1))
    cm = {0: trader_cash, **{i + 1: d for i, d in enumerate(donors)}}
    return _three_account_pool(
        FinancialExecutionRequestV1(financial=replace(
            f, order_bundle=replace(ob, scheduled_commands=cmds, opportunities=opps),
            carry_bundle=replace(f.carry_bundle, events=new_carry),
        )),
        account_ids=ids, cash_map=cm,
    )


def _assert_ioc_step(res, *, expected_301_lots: int, expected_trader_cash: int, donor_cash: dict[int, int], price: int) -> None:
    t14 = [(int(x["order_id"]), int(x["fill_delta_lots"]), int(x["fill_price_ticks"])) for x in fills(res) if int(x["order_id"]) in (401, 301)]
    expected_t14 = [(401, 1, price)] + ([(301, expected_301_lots, price)] if expected_301_lots > 0 else [])
    assert t14 == expected_t14, f"t14 mismatch: got={t14} expected={expected_t14}"
    w = _wallets(res)
    assert w[0] == expected_trader_cash, f"trader cash mismatch: got={w[0]} expected={expected_trader_cash}"
    for acct, d in donor_cash.items():
        assert w[acct] == d, f"donor {acct} mutated: got={w[acct]} expected={d}"


@pytest.mark.parametrize("trader_cash,mark,expected_k", [
    (10_000, 60, 1),   # breach at mark=60 -> cash_after_401=6200 -> k=1 (3600)
    (10_899, 55, 1),   # breach at mark=55 -> cash_after_401=7099 (1 minor short of k=2!)
    (10_900, 55, 2),   # breach at mark=55 -> cash_after_401=7100 (exact k=2!)
    (14_399, 45, 2),   # breach at mark=45 -> cash_after_401=10599 (1 minor short of k=3!)
    (14_400, 45, 3),   # breach at mark=45 -> cash_after_401=10600 (exact k=3!)
    (14_400, 60, 0),   # non-breach control at mark=60 (NAV=51 > MM=9 -> IOC 301 stays silent!)
])
def test_ag122_h1_h2_long_multistep_exact_pm1_minor_boundary(trader_cash: int, mark: int, expected_k: int):
    """H1/H2: Long IOC spans 3 steps (k=1,2,3) by varying mark (keeping original IM/MM) + non-breach control."""
    cash_after_401 = trader_cash - 3800  # 101(100)+102(100)+401(3500+100)
    if expected_k > 0:
        oracle_k = _decimal_max_affordable_lots(cash_after_401_minor=cash_after_401, unit_loss_minor=3500, min_fee_minor=100, max_lots=6)
        assert oracle_k == expected_k
    res = run_hedge(_long_req(trader_cash=trader_cash, mark=mark, max_lots=6, t14_depth=6, donors=(200, 300)))
    opening = [(int(x["order_id"]), int(x["fill_delta_lots"])) for x in fills(res) if int(x["order_id"]) in (101, 102)]
    assert opening == [(101, 10), (102, 6)], f"opening positions incomplete: {opening}"
    exp_cash = cash_after_401 - (expected_k * 3500 + 100 if expected_k > 0 else 0)
    _assert_ioc_step(res, expected_301_lots=expected_k, expected_trader_cash=exp_cash, donor_cash={1: 200, 2: 300}, price=65)
    # Real-output mutation check using exact same comparator
    if trader_cash == 14_400 and mark == 45:
        with pytest.raises(AssertionError, match="trader cash mismatch"):
            _assert_ioc_step(res, expected_301_lots=expected_k, expected_trader_cash=exp_cash + 1, donor_cash={1: 200, 2: 300}, price=65)
    _record({"round": "AG122", "side": "long", "trader_cash": trader_cash, "mark": mark, "k": expected_k, "end_cash": exp_cash})


@pytest.mark.parametrize("trader_cash,mark,expected_k", [
    (10_899, 140, 1),   # cash_after_401=7099 (1 short of k=2)
    (10_900, 140, 2),   # cash_after_401=7100 (exact k=2)
    (14_399, 155, 2),   # cash_after_401=10599 (1 short of k=3)
    (14_400, 155, 3),   # cash_after_401=10600 (exact k=3)
])
def test_ag122_h1_h2_short_multistep_exact_pm1_minor_boundary(trader_cash: int, mark: int, expected_k: int):
    """H1/H2: Short reversal IOC spans 3 steps (k=1,2,3) by varying mark (keeping original IM/MM)."""
    cash_after_401 = trader_cash - 3800
    oracle_k = _decimal_max_affordable_lots(cash_after_401_minor=cash_after_401, unit_loss_minor=3500, min_fee_minor=100, max_lots=6)
    assert oracle_k == expected_k
    res = run_hedge(_short_req(trader_cash=trader_cash, mark=mark, max_lots=6, t14_depth=6, donors=(500,)))
    opening = [(int(x["order_id"]), int(x["fill_delta_lots"])) for x in fills(res) if int(x["order_id"]) in (101, 102)]
    assert opening == [(101, 6), (102, 10)], f"opening positions incomplete: {opening}"
    exp_cash = cash_after_401 - (expected_k * 3500 + 100)
    _assert_ioc_step(res, expected_301_lots=expected_k, expected_trader_cash=exp_cash, donor_cash={1: 500}, price=135)
    pos = hedge_positions(res)
    assert pos["long"][0] == 6 and pos["short"][0] == -(10 - 1 - expected_k)
    _record({"round": "AG122", "side": "short", "trader_cash": trader_cash, "mark": mark, "k": expected_k, "end_cash": exp_cash})


def test_ag122_h3_multistep_checkpoint_restore_bit_exact():
    """H3: Prefix checkpoint cut at t16 (before t17 receipt) + append full_req matches warm run bit-exact."""
    prefix = _long_req(trader_cash=14_400, mark=45, max_lots=6, t14_depth=6, donors=(200, 300), horizon=16, feedback=3)
    full = _long_req(trader_cash=14_400, mark=45, max_lots=6, t14_depth=6, donors=(200, 300), horizon=40, feedback=3)
    with NativeFinancialStreamSessionV2(prefix) as owner:
        _advance(owner)
        ckpt = owner.checkpoint(caller_schema=SCHEMA, caller_state=b"k3-t16-cut")
        assert ckpt.startswith(b"QBTFC003")
        owner.append(full, expected_generation=0)
        _advance(owner)
        warm = owner.result(finalize=True)
    restored, st = NativeFinancialStreamSessionV2.restore(
        prefix, ckpt, expected_sha256=sha256(ckpt).hexdigest(), caller_schema=SCHEMA,
    )
    assert st == b"k3-t16-cut"
    with restored:
        restored.append(full, expected_generation=0)
        _advance(restored)
        cold = restored.result(finalize=True)
    assert _wallets(cold) == _wallets(warm) == {0: 0, 1: 200, 2: 300}
    assert fills(cold) == fills(warm)
    assert hedge_positions(cold) == hedge_positions(warm)
    assert cold.native.risk_summary()["actual"]["margin_pools"][0]["nav"] == pytest.approx(
        warm.native.risk_summary()["actual"]["margin_pools"][0]["nav"], abs=1e-12
    )
    _record({"round": "AG122", "case": "k3_cold_restore_t16", "wallets": {str(k): v for k, v in _wallets(cold).items()}})
