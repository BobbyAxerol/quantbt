"""AG399. Split depth, priority and FOK price eligibility."""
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
from tests.q12116.test_fok_priority_at_touch import depth
from tests.q12116.test_manual_exit_before_maintenance import compare_restart, rows
from tests.q12116.test_modeled_immediate_match_frontier import _command, _fills
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_oma_ordinary_margin import gross
from tests.q12116.test_order_depth_cash_path import fee

SEED = 20261399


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


def _split_depth(sign: int, first_fok: bool, lim_shift: int, demand: int, cut: int = 30):
    fok, competitor = (10, 11) if first_fok else (11, 10)
    fok_lim = 100 + sign * lim_shift
    cmds = [
        _command(fok, 1, 0, -sign, demand, fok_lim, tif="fok", reduce_only=True),
        _command(competitor, 1, 0, -sign, 1, 100, tif="ioc", reduce_only=True),
        _command(12, 2, 0, -sign, 6, 100 - 2 * sign, tif="ioc", reduce_only=True),
    ]
    levels = ((sign, 100 + sign, 2), (sign, 100, 1), (sign, 100 - sign, 1), (sign, 100 - 2 * sign, 2))
    book = request([book_event(1, 1, levels=levels)], []).order_bundle.liquidity_bundle
    body = gross(tuple(cmds), opening_lots=6 * sign, fees=(fee(1, 1),), horizon=cut).financial
    return FinancialExecutionRequestV1(financial=replace(body, order_bundle=replace(body.order_bundle, liquidity_bundle=book)))


@pytest.mark.parametrize("sign", [-1, 1])
@pytest.mark.parametrize("first_fok", [False, True])
@pytest.mark.parametrize("lim_shift", [0, 1])
@pytest.mark.parametrize("demand", [3, 4])
def test_ag399_h1_split_levels_fok_limit_shift_no_averaging(
    request, sign: int, first_fok: bool, lim_shift: int, demand: int
):
    fok_lim = 100 + sign * lim_shift
    full = _split_depth(sign, first_fok, lim_shift, demand)
    out = _simulate(full)

    ladder = [100 + sign] * 2 + [100] * 1 + [100 - sign] * 1 + [100 - 2 * sign] * 2
    expected = []
    for order in (10, 11, 12):
        if order == 12:
            lots = len(ladder)
        elif (order == 10) == first_fok:
            inside = sum(sign * (px - fok_lim) >= 0 for px in ladder)
            lots = demand if demand <= inside else 0
        else:
            inside = sum(sign * (px - 100) >= 0 for px in ladder)
            lots = min(1, inside)
        for px, grp in groupby(ladder[:lots]):
            expected.append([order, 0, 4 if order == 12 else 3, -sign * len(list(grp)), str(px)])
        ladder = ladder[lots:]

    (w,) = rows(out, "account.terminal_balances")
    exp_real = sum(int(f[3]) * (100 - int(f[4])) for f in expected)
    exp_cash = 20000 + exp_real - len(expected)
    got = {
        "fills": [list(x) for x in _fills(out)],
        "consumed": int(out.native.order_execution.liquidity.counters[3]),
        "fees": [int(r["count"]) for r in rows(out, "account.fees")],
        "wallet": [int(w["available"]), int(w["reserved"])],
        "nav_exact": format(Decimal(str(out.nav)).normalize(), "f"),
    }
    exp = {
        "fills": expected,
        "consumed": 6,
        "fees": [1] * len(expected),
        "wallet": [exp_cash, 0],
        "nav_exact": format(Decimal(exp_cash).normalize(), "f"),
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["nav_exact"] = format((Decimal(bad["nav_exact"]) + Decimal("0.25")).normalize(), "f")
    assert _first_diff(bad, exp) == "nav_exact"

    compare_restart(_split_depth(sign, first_fok, lim_shift, demand, 3), full, out)
    _record(
        {
            "round": "AG399",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"sign": sign, "first_fok": first_fok, "lim_shift": lim_shift, "demand": demand},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("sign", [-1, 1])
@pytest.mark.parametrize("demand", [3, 5])
def test_ag399_h2_reg_same_arrival_fok_baseline(request, sign: int, demand: int):
    full = depth(sign, True, False, demand)
    out = _simulate(full)
    assert out.native.order_execution.liquidity.counters[3] == 6
    _record(
        {
            "round": "AG399",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"sign": sign, "demand": demand},
        }
    )


@pytest.mark.parametrize("sign", [-1, 1])
def test_ag399_h3_fok_short_by_one_lot_spends_zero_depth(request, sign: int):
    out = _simulate(_split_depth(sign, True, 0, 4))
    assert all(r[0] != 10 for r in _fills(out))
    first_ioc = next(r for r in _fills(out) if r[0] == 11)
    assert first_ioc[4] == str(100 + sign)
    _record(
        {
            "round": "AG399",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"sign": sign},
            "expected": "fok_zero_fill_ioc_gets_top_price",
        }
    )
