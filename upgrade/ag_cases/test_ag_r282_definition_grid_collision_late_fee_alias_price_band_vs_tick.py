"""AG282 independent audit: Symbol grid/definition transition colliding with a
fee effective hour where the fee arrives late. Place an amend/cancel on the old
grid, control changing ONLY the alias (tick=1), and supply new price levels.
PURE independent per-clock/grid/fee oracle (opening cash=600) predicting alive
orders, exact fill clocks (economic_at & received_at), prices, fees, fee_volume,
reserves, NAV, and rejection reasons; negative mutations run directly against
this independent oracle.

Hypotheses:
  - H1 [ENGINE] (new, 16 cases): fee_at in (8, 12), tick in (1, 5),
    price in (100, 101), action in ('amend', 'cancel').
    Verifies exact fills, fees, fee_volume, cash (avail, reserved), base, nav,
    working_orders, r10 reasons/clocks, and r14 rejection ('PRICE_TICK_GRID' vs
    alive on alias-only control tick=1 holding 102/104). Three negative mutations
    against independent `exp`: fees -> 'fees', r14 -> 'r14', cash -> 'cash'.
  - H2 [ENGINE] (new, 12 cases): kind in ('tick', 'band', 'alias'),
    alias in (False, True), observed in (6, 7).
    Independent oracle for ready=(kind=='alias' or observed>=7).
  - H2b [GUARD+ENGINE] (new, 1 case): Explicit `PRICE_BAND` rejection on price=205
    (> upper_price_ticks=200, divisible by 5), separated from `PRICE_TICK_GRID`.
  - H3 [GUARD] (new, 1 case): `policy='amend_all'` raises ValueError.

Seed: 20261282.
Route: native Q121 spot definition/fee transition (`WT=True` helpers only).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import balances, orders, reports
from tests.liquidity_q12109.test_public_depth import fills
from tests.q12116.test_definition_fee_collision import timed_book, transition
from tests.q12116.test_native_maintenance_price_grid import _simulate

SEED = 20261282


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")


def _extract_h1(out) -> dict:
    bal = balances(out)
    return {
        "fills": [
            (int(r["order_id"]), int(r["economic_at"]), int(r["received_at"]), int(r["fill_price_ticks"]), int(r["fill_delta_lots"]))
            for r in reports(out)
            if r["fill_delta_lots"]
        ],
        "fees": out.native.order_execution.report_fee_counts.tolist(),
        "fee_volume": out.native.order_execution.fee_volume_counts.tolist(),
        "cash": tuple(int(x) for x in bal[0, 0][:2]),
        "base": tuple(int(x) for x in bal.get((0, 1), (0, 0))[:2]),
        "nav": int(out.nav),
        "working_orders": sorted(int(r["order_id"]) for r in orders(out) if r["working"] > 0),
        "r10": [(str(r["reason"]), int(r["economic_at"]), int(r["received_at"])) for r in reports(out) if r["order_id"] == 10 and r["reason"]],
        "r14": [str(r["reason"]) for r in reports(out) if r["order_id"] == 14 and r["reason"]],
    }


def _expected_h1(action: str, fee_at: int, tick: int, price: int) -> dict:
    exp_fills = [(10, 5, 9, 100, 1)]
    if price == 100:
        exp_fills.extend([(14, 11, 15, 100, 1), (15, 13, 17, 100, 1)])
        working_orders = []
        held = 0
        r14 = []
    elif tick == 5:
        exp_fills.append((15, 11, 15, 100, 1))
        working_orders = []
        held = 0
        r14 = ["PRICE_TICK_GRID"]
    else:
        exp_fills.append((15, 11, 15, 100, 1))
        working_orders = [14]
        held = 101 + (1 if 10 >= fee_at else 3)
        r14 = []

    fees = [3] + [1 if t >= fee_at else 3 for _, t, _, _, _ in exp_fills[1:]]
    vol = sum(px * lots for _, _, _, px, lots in exp_fills)
    n_lots = sum(lots for _, _, _, _, lots in exp_fills)
    r10 = [("DEFINITION_CHANGED_CANCEL_ALL", 8, 14)] + (
        [("ORDER_ALREADY_TERMINAL", 9, 13)] if action == "amend" else []
    )
    return {
        "fills": exp_fills,
        "fees": fees,
        "fee_volume": [vol],
        "cash": (600 - vol - sum(fees) - held, held),
        "base": (n_lots, 0),
        "nav": 600 - sum(fees),
        "working_orders": working_orders,
        "r10": r10,
        "r14": r14,
    }


def _first_diff_h1(got: dict, exp: dict):
    for k in ("fills", "fees", "fee_volume", "cash", "base", "nav", "working_orders", "r10", "r14"):
        if got[k] != exp[k]:
            return k
    return None


@pytest.mark.parametrize("fee_at", [8, 12])
@pytest.mark.parametrize("tick", [1, 5])
@pytest.mark.parametrize("price", [100, 101])
@pytest.mark.parametrize("action", ["amend", "cancel"])
def test_ag282_h1_definition_grid_collision_late_fee_vs_alias_control(
    request, fee_at: int, tick: int, price: int, action: str
):
    raw = transition(action=action, fee_at=fee_at, tick=tick, price=price)
    out = _simulate(raw)
    got = _extract_h1(out)
    exp = _expected_h1(action, fee_at, tick, price)
    diff = _first_diff_h1(got, exp)
    assert diff is None, (fee_at, tick, price, action, diff, got, exp)

    mut_pins = None
    if fee_at == 8 and tick == 5 and price == 101 and action == "amend":
        m_fee = deepcopy(got)
        m_fee["fees"] = [3, 99]
        assert _first_diff_h1(m_fee, exp) == "fees"

        m_r14 = deepcopy(got)
        m_r14["r14"] = []
        assert _first_diff_h1(m_r14, exp) == "r14"

        m_cash = deepcopy(got)
        m_cash["cash"] = (m_cash["cash"][0] - 1, 0)
        assert _first_diff_h1(m_cash, exp) == "cash"

        mut_pins = {"fees": "fees", "r14": "r14", "cash": "cash"}

    _record({
        "test_id": request.node.nodeid,
        "round": "AG282",
        "kind": "new",
        "tag": "ENGINE",
        "fee_at": fee_at,
        "tick": tick,
        "price": price,
        "action": action,
        "fills": [list(x) for x in got["fills"]],
        "fees": got["fees"],
        "cash": list(got["cash"]),
        "working_orders": got["working_orders"],
        "r14": got["r14"],
        "mut_pinpoints": mut_pins,
    })


@pytest.mark.parametrize("kind", ["tick", "band", "alias"])
@pytest.mark.parametrize("alias", [False, True])
@pytest.mark.parametrize("observed", [6, 7])
def test_ag282_h2_separate_price_band_vs_tick_multiple_clock_shift(
    request, kind: str, alias: bool, observed: int
):
    raw = timed_book(kind, observed, alias=alias)
    out = _simulate(raw)
    bal = balances(out)
    ready = kind == "alias" or observed >= 7
    if ready:
        exp_fills = [(10, 100, 1), (14, 100, 1), (15, 100, 1)]
        exp_fees = [3, 1, 1]
        exp_cash = (295, 0)
        exp_working = []
        exp_nav = 595
    else:
        exp_fills = [(10, 100, 1)]
        exp_fees = [3]
        exp_cash = (295, 202)
        exp_working = [14, 15]
        exp_nav = 597

    got_fills = fills(out)
    got_fees = out.native.order_execution.report_fee_counts.tolist()
    got_cash = tuple(int(x) for x in bal[0, 0][:2])
    got_working = sorted(int(r["order_id"]) for r in orders(out) if r["working"] > 0)
    assert got_fills == exp_fills
    assert got_fees == exp_fees
    assert got_cash == exp_cash
    assert got_working == exp_working
    assert int(out.nav) == exp_nav

    _record({
        "test_id": request.node.nodeid,
        "round": "AG282",
        "kind": "new",
        "tag": "ENGINE",
        "rule_kind": kind,
        "alias": alias,
        "observed": observed,
        "ready": ready,
        "fills": [list(x) for x in got_fills],
        "fees": got_fees,
        "cash": list(got_cash),
        "working_orders": got_working,
    })


def test_ag282_h2b_explicit_price_band_reject_distinct_from_tick(request):
    raw_band = timed_book("band", 8, tif="ioc")
    b = raw_band.order_bundle
    c_band = replace(b.scheduled_commands[-1], command=replace(b.scheduled_commands[-1].command, price_ticks=205))
    out = _simulate(replace(raw_band, order_bundle=replace(b, scheduled_commands=(*b.scheduled_commands[:-1], c_band))))
    reasons = [str(r["reason"]) for r in reports(out) if r["order_id"] == 17 and r["reason"]]
    assert reasons == ["PRICE_BAND"], reasons
    _record({
        "test_id": request.node.nodeid,
        "round": "AG282",
        "kind": "new",
        "tag": "GUARD",
        "guard": "PRICE_BAND",
        "price_ticks": 205,
        "reasons": reasons,
    })


def test_ag282_h3_unsupported_definition_policy_guard(request):
    raw = transition(tick=5)
    rule = raw.order_bundle.definition_events[0]
    with pytest.raises(ValueError, match="only explicit cancel_all definition policy is qualified"):
        replace(rule, policy="amend_all")
    _record({
        "test_id": request.node.nodeid,
        "round": "AG282",
        "kind": "new",
        "tag": "GUARD",
        "guard": "definition_policy_amend_all",
    })
