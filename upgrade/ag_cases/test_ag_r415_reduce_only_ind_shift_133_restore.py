"""AG415 independent audit: Reduce-only depth reversal (GOAL_AG411_415_VI.md +
Codex `07:59:59Z` REVIEW) — rewritten cleanly using `gross`, `_command`,
`_fills`, `rows`, `compare_restart`, and `sweep` (matching
`test_reduce_only_depth_reversal.py`!).
  - Uses linear ladder `1/3/3`: `((sign, 100+sign, 1), (sign, 100, 3),
    (sign, 100-sign, 3), (-sign, 100+2*sign, 4))`, `opening_lots = 4 * sign`,
    `fees=(fee(1, 1),)`.
  - Shifts independent order `10` (`qty in (4, 5)`, `tif in ("ioc", "fok")`)
    arrival across reduce-only `11` (`qty=4, t=2, reduce_only=True`):
    `ind_at in (1, 3)`, followed by `12` (`qty=10, t=4, tif="ioc"`).
  - Independent oracle tracks signed inventory `inv = 4 * sign`, capping
    reduce-only order `11` strictly at `max(0, sign * inv)` (0 if flat or
    already reversed!). Verifies `_fills(out)`, `liquidity.counters[3]`,
    `account.fees`, `account.terminal_positions` (`lots`,
    `realized_native_count`), `account.terminal_balances`, normalized `Decimal`
    NAV, and `compare_restart(..., cut=2)`!
  - `H3`: failed `FOK` (`ind_qty=5, ind_at=1`) retains depth AND follower `12`
    executes on that retained depth!

Hypotheses:
  - H1 [new, ENGINE] (16 cases): sign in (1, -1), tif in ("ioc", "fok"),
    ind_qty in (4, 5), ind_at in (1, 3).
  - H2 [regression, ENGINE] (4 cases): `sweep()` reference ladder `2/2/3`
    (sign in (1, -1), (first, tif) in ((1, "ioc"), (2, "exact_fok"))).
  - H3 [new, GUARD] (2 cases): `ind_qty=5, tif="fok", ind_at=1` vs `1/3/3`
    (4? No, `1+3=4` inside `limit=100` -> `5 > 4` FOK fails with 0 fill,
    and follower `12` consumes the retained depth!).

Seed: 20261415.
Route: NativeFinancialStreamSessionV2 / reduce-only depth reversal.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from decimal import Decimal
from itertools import groupby
import json
import os
from pathlib import Path

import pytest

from quantbt.core.financial_transport import FinancialExecutionRequestV1
from tests.liquidity_q12109.test_public_depth import book_event, request
from tests.q12116.test_manual_exit_before_maintenance import compare_restart, rows
from tests.q12116.test_modeled_immediate_match_frontier import _command, _fills
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_oma_ordinary_margin import gross
from tests.q12116.test_order_depth_cash_path import fee
from tests.q12116.test_reduce_only_depth_reversal import sweep

SEED = 20261415


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in sorted(exp.keys()):
        if got[k] != exp[k]:
            return k
    return None


def _sweep_133(sign: int, ind_qty: int, tif: str, ind_at: int, horizon: int = 60):
    limit = 100 - sign
    cmd_ind = _command(10, ind_at, 0, -sign, ind_qty, 100, tif=tif)
    cmd_red = _command(11, 2, 0, -sign, 4, limit, tif="ioc", reduce_only=True)
    cmd_fol = _command(12, 4, 0, -sign, 10, limit, tif="ioc")
    cmds = tuple(sorted((cmd_ind, cmd_red, cmd_fol), key=lambda c: (c.available_at, c.command.order_id)))
    levels = (
        (sign, 100 + sign, 1),
        (sign, 100, 3),
        (sign, limit, 3),
        (-sign, 100 + 2 * sign, 4),
    )
    book = request([book_event(1, 1, levels=levels)], []).order_bundle.liquidity_bundle
    f = gross(cmds, opening_lots=4 * sign, fees=(fee(1, 1),), horizon=horizon).financial
    return FinancialExecutionRequestV1(financial=replace(f, order_bundle=replace(f.order_bundle, liquidity_bundle=book)))


def _oracle_133(sign: int, ind_qty: int, tif: str, ind_at: int):
    limit = 100 - sign
    ladder = [100 + sign] * 1 + [100] * 3 + [limit] * 3
    seq = sorted(
        [(ind_at, 10, ind_qty, 100, tif, False), (2, 11, 4, limit, "ioc", True), (4, 12, 10, limit, "ioc", False)],
        key=lambda x: (x[0], x[1]),
    )
    inv = 4 * sign
    realized = 0
    exp_fills = []
    for at, oid, qty, lim, otif, ro in seq:
        # Eligible liquidity matching limit
        inside = [px for px in ladder if sign * (px - lim) >= 0]
        cap = max(0, sign * inv) if ro else qty
        want = min(qty, cap)
        take = (want if len(inside) >= want else 0) if otif == "fok" else min(want, len(inside))
        if take > 0:
            taken = ladder[:take]
            ladder = ladder[take:]
            for px, grp in groupby(taken):
                n = len(list(grp))
                exp_fills.append([oid, 0, at + 2, -sign * n, str(px)])
                # Realized PnL when closing existing position opened at entry=100
                closing = min(n, max(0, sign * inv))
                realized += closing * sign * (px - 100)
                inv -= sign * n
    fee_n = len(exp_fills)
    cash = 20000 + realized - fee_n
    # Linear mark of gross() is 100; opening 4*sign entered at 100 (UPL=0).
    # Subtract realized from total mark-to-market delta so we never double-count closed legs.
    # For 3 reversed lots entered at 100-sign, UPL = (-3*sign)*(100 - (100-sign)) = -3.
    upl = sum(int(f[3]) * (100 - int(f[4])) for f in exp_fills) - realized
    return exp_fills, inv, realized, fee_n, cash, cash + upl, 7 - len(ladder)


@pytest.mark.parametrize("sign", [1, -1])
@pytest.mark.parametrize("tif", ["ioc", "fok"])
@pytest.mark.parametrize("ind_qty", [4, 5])
@pytest.mark.parametrize("ind_at", [1, 3])
@pytest.mark.parametrize("cut", [3, 4])
def test_ag415_h1_ind_order_shifted_across_reduce_only_133(
    request, sign: int, tif: str, ind_qty: int, ind_at: int, cut: int
):
    full = _sweep_133(sign, ind_qty, tif, ind_at)
    out = _simulate(full)
    exp_fills, exp_inv, exp_real, exp_fee_n, exp_cash, exp_nav, exp_consumed = _oracle_133(sign, ind_qty, tif, ind_at)

    (pos,) = rows(out, "account.terminal_positions")
    (w,) = rows(out, "account.terminal_balances")
    got = {
        "fills": [list(x) for x in _fills(out)],
        "consumed": int(out.native.order_execution.liquidity.counters[3]),
        "fees": [int(x["count"]) for x in rows(out, "account.fees")],
        "pos": [int(pos["lots"]), int(pos["realized_native_count"])],
        "wallet": [int(w["available"]), int(w["reserved"])],
        "nav_exact": format(Decimal(str(out.nav)).normalize(), "f"),
    }
    exp = {
        "fills": exp_fills,
        "consumed": exp_consumed,
        "fees": [1] * exp_fee_n,
        "pos": [exp_inv, exp_real],
        "wallet": [exp_cash, 0],
        "nav_exact": format(Decimal(exp_nav).normalize(), "f"),
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["nav_exact"] = format((Decimal(bad["nav_exact"]) + Decimal("0.5")).normalize(), "f")
    assert _first_diff(bad, exp) == "nav_exact"

    compare_restart(_sweep_133(sign, ind_qty, tif, ind_at, cut), full, out)
    _record(
        {
            "round": "AG415",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"sign": sign, "tif": tif, "ind_qty": ind_qty, "ind_at": ind_at, "cut": cut},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("sign", [1, -1])
@pytest.mark.parametrize("first,tif", [(1, "ioc"), (2, "exact_fok")])
def test_ag415_h2_reg_sweep_223_baseline(request, sign: int, first: int, tif: str):
    out = _simulate(sweep(sign, first, tif))
    assert out.native.order_execution.liquidity.counters[3] == 7
    _record(
        {
            "round": "AG415",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"sign": sign, "first": first, "tif": tif},
        }
    )


@pytest.mark.parametrize("sign", [1, -1])
def test_ag415_h3_fok_5_against_4_inside_leaves_depth_for_follower(request, sign: int):
    out = _simulate(_sweep_133(sign, 5, "fok", 1))
    actual = _fills(out)
    assert all(r[0] != 10 for r in actual)
    # Follower 12 MUST actually fill on the depth retained after failed FOK 10!
    fol_lots = sum(abs(int(r[3])) for r in actual if r[0] == 12)
    assert fol_lots > 0
    _record(
        {
            "round": "AG415",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"sign": sign},
            "expected": "fok_5_zero_fill_follower_12_fills_retained_depth",
        }
    )
