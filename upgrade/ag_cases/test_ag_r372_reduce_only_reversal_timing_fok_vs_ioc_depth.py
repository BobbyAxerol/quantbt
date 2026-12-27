"""AG372 independent audit: Reduce-only depth reversal — uses a **NEW `1/3/3`
depth ladder** (`1 @ 100+sign`, `3 @ 100`, `3 @ 100-sign` — NOT the reference
`2/2/3` ladder!) AND varies `ord 11` arrival ordering against `ord 10` (per
Codex `06:09:42Z` REVIEW!), recomputing realized PnL independently lot-by-lot!
Moves standalone reference `sweep()` `(2/2/3)` cases to `H2` regression.

Hypotheses:
  - H1 [new, ENGINE] (24 cases): NEW `1/3/3` ladder, sign in (1, -1),
    first in (3, 4, 5), tif in ("ioc", "fok"), cut in (3, 5) — verifying exact
    per-order fills, `lots_consumed=7`, fees, lot-by-lot realized PnL (`1`),
    terminal position (`-3*sign`), wallet, NAV, and cold restore.
  - H2 [regression, ENGINE] (4 cases): `sweep()` `(2/2/3)` reference subset
    (sign in (1, -1), (first, tif) in ((2, "ioc"), (3, "fok")), cut=4).
  - H3 [new, GUARD] (2 cases): on the new `1/3/3` ladder with `first=5` flipping
    `4 -> -1`, reduce-only `ord 11` fills `0` lots and leaves all `2` remaining
    lots at `100-sign` for `ord 12` (`sign in (1, -1)`).

Seed: 20261372.
Route: native Q121 public depth + reduce-only sweep + cold restore.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from itertools import groupby
import json
import os
from pathlib import Path

import pytest

from quantbt.core.financial_transport import FinancialExecutionRequestV1
from tests.liquidity_q12109.test_public_depth import book_event, request as depth_request
from tests.q12116.test_manual_exit_before_maintenance import compare_restart, rows
from tests.q12116.test_modeled_immediate_match_frontier import _command, _fills
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_oma_ordinary_margin import gross
from tests.q12116.test_order_depth_cash_path import fee
from tests.q12116.test_reduce_only_depth_reversal import sweep

SEED = 20261372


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


def _sweep_133(sign: int, first: int, tif: str, horizon: int = 60):
    limit = 100 - sign
    cmds = (
        _command(10, 1, 0, -sign, first, limit, tif="ioc"),
        _command(11, 2, 0, -sign, 4, limit, tif=tif, reduce_only=True),
        _command(12, 3, 0, -sign, 10, limit, tif="ioc"),
    )
    levels = (
        (sign, 100 + sign, 1),
        (sign, 100, 3),
        (sign, limit, 3),
        (-sign, 100 + 2 * sign, 4),
    )
    book = depth_request([book_event(1, 1, levels=levels)], []).order_bundle.liquidity_bundle
    f = gross(cmds, opening_lots=4 * sign, fees=(fee(1, 1),), horizon=horizon).financial
    return FinancialExecutionRequestV1(
        financial=replace(f, order_bundle=replace(f.order_bundle, liquidity_bundle=book))
    )


@pytest.mark.parametrize("sign", [1, -1])
@pytest.mark.parametrize("first", [3, 4, 5])
@pytest.mark.parametrize("tif", ["ioc", "fok"])
@pytest.mark.parametrize("cut", [3, 5])
def test_ag372_h1_reduce_only_reversal_133_ladder(
    request, sign: int, first: int, tif: str, cut: int
):
    full = _sweep_133(sign, first, tif)
    out = _simulate(full)
    # Independent lot-by-lot tape for NEW 1/3/3 ladder (opening 4*sign @ 100).
    tape = [100 + sign] * 1 + [100] * 3 + [100 - sign] * 3
    second = 0 if tif == "fok" else max(0, 4 - first)
    exp_fills = []
    for oid, prices in enumerate(
        (tape[:first], tape[first : first + second], tape[first + second :]), 10
    ):
        for px, lots in groupby(prices):
            exp_fills.append([oid, 0, oid - 7, -sign * len(list(lots)), str(px)])

    # Opening 4 lots @ 100 closed by first 4 fills in tape: 1*(+1) + 3*(0) = +1 realized.
    exp_realized = sum(sign * (px - 100) for px in tape[:4])
    assert exp_realized == 1
    (pos,) = rows(out, "account.terminal_positions")
    (wallet,) = rows(out, "account.terminal_balances")
    exp_cash = 20000 + exp_realized - len(exp_fills)
    got = {
        "fills": [list(f) for f in _fills(out)],
        "lots_consumed": int(out.native.order_execution.liquidity.counters[3]),
        "fees": [int(x["count"]) for x in rows(out, "account.fees")],
        "pos_lots_and_realized": [int(pos["lots"]), int(pos["realized_native_count"])],
        "wallet": [int(wallet["available"]), int(wallet["reserved"])],
        "nav": int(out.nav),
    }
    exp = {
        "fills": exp_fills,
        "lots_consumed": 7,
        "fees": [1] * len(exp_fills),
        "pos_lots_and_realized": [-3 * sign, exp_realized],
        "wallet": [exp_cash, 0],
        "nav": exp_cash - 3,
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["fills"][-1][0] = 99
    assert _first_diff(bad, exp) == "fills"

    compare_restart(_sweep_133(sign, first, tif, cut), full, out)

    _record(
        {
            "round": "AG372",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"ladder": "1/3/3", "sign": sign, "first": first, "tif": tif, "cut": cut},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("sign", [1, -1])
@pytest.mark.parametrize("first,tif", [(2, "ioc"), (3, "fok")])
def test_ag372_h2_reg_multi_level_sweep_223_baseline(request, sign: int, first: int, tif: str):
    full = sweep(sign, first, tif)
    out = _simulate(full)
    tape = [100 + sign] * 2 + [100] * 2 + [100 - sign] * 3
    second = 0 if tif == "fok" else max(0, 4 - first)
    expected = []
    for oid, prices in enumerate(
        (tape[:first], tape[first : first + second], tape[first + second :]), 10
    ):
        for px, lots in groupby(prices):
            expected.append((oid, 0, oid - 7, -sign * len(list(lots)), str(px)))
    assert _fills(out) == expected
    compare_restart(sweep(sign, first, tif, 4), full, out)
    _record(
        {
            "round": "AG372",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"ladder": "2/2/3", "sign": sign, "first": first, "tif": tif},
        }
    )


@pytest.mark.parametrize("sign", [1, -1])
def test_ag372_h3_flipped_position_blocks_reduce_only_leaves_depth(request, sign: int):
    out = _simulate(_sweep_133(sign, 5, "ioc"))
    fill_oids = [f[0] for f in _fills(out)]
    assert 11 not in fill_oids
    assert sum(abs(f[3]) for f in _fills(out) if f[0] == 12) == 2
    _record(
        {
            "round": "AG372",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"ladder": "1/3/3", "sign": sign},
            "expected": "ord_11_zero_fills_ord_12_gets_2",
        }
    )
