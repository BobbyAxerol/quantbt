"""AG278 independent audit: After initial IOC, reduce-only FOK has enough
inventory but is 1 lot short inside the limit (with 1 lot sitting 1 tick outside
the limit). Contrast against keeping depth and being 1 lot short of inventory,
exact-fit on both, and omitting FOK. Final IOC widens limit by 1 tick to probe
remaining depth at every level, with fees, cash, and cold restore verified.

Hypotheses:
  - H1 [ENGINE] (sign in (1, -1), case_kind in ('short1_limit', 'short1_inv',
    'exact_both', 'omit_fok'), cut in (3, 4, 5)):
    * Opening inventory 4*sign (or 3*sign for 'short1_inv').
    * Book: (sign, 100+sign, 2), (sign, 100, 1 [2 for exact_both]), (sign, 100-sign, 1).
    * Cmd 10 (t=1): IOC 1 lot (limit 100-sign) takes 1 @ 100+sign.
    * Cmd 11 (t=2): reduce-only FOK 3 lots (limit 100) -> fills 3 ONLY for 'exact_both';
      0 for 'short1_limit' (depth 2 < 3 in limit despite 1 extra lot at 100-sign!),
      0 for 'short1_inv' (inv 2 < 3 despite depth 3 in limit!), omitted for 'omit_fok'.
    * Cmd 12 (t=3): IOC 10 lots widened 1 tick to 100-sign consumes exact remaining depth.
    * Verify fills, lots_consumed, fees, cash, terminal position, NAV, and cold restore.
  - H2 [ENGINE]: Negative single-field mutation pinpoints (fill_idx, 'px') / 'cash'.
  - H3 [GUARD]: Zero-lot FOK raises ValueError.

Seed: 20261278.
Route: native Q121 L2 depth (`WT=True` helpers only).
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

SEED = 20261278


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")


def _case(sign: int, case_kind: str, horizon: int = 60):
    inv = 3 if case_kind == "short1_inv" else 4
    mid_qty = 2 if case_kind in ("exact_both", "short1_inv") else 1
    levels = (
        (sign, 100 + sign, 2),
        (sign, 100, mid_qty),
        (sign, 100 - sign, 1),
        (-sign, 100 + 2 * sign, 4),
    )
    cmds = [_command(10, 1, 0, -sign, 1, 100 - sign, tif="ioc")]
    if case_kind != "omit_fok":
        cmds.append(_command(11, 2, 0, -sign, 3, 100, tif="fok", reduce_only=True))
    cmds.append(_command(12, 3, 0, -sign, 10, 100 - sign, tif="ioc"))
    book = depth_request([book_event(1, 1, levels=levels)], []).order_bundle.liquidity_bundle
    f = gross(tuple(cmds), opening_lots=inv * sign, fees=(fee(1, 1),), horizon=horizon).financial
    return FinancialExecutionRequestV1(
        financial=replace(f, order_bundle=replace(f.order_bundle, liquidity_bundle=book))
    )


def _extract(out) -> dict:
    (pos,) = rows(out, "account.terminal_positions")
    (wallet,) = rows(out, "account.terminal_balances")
    return {
        "fills": list(_fills(out)),
        "lots_consumed": int(out.native.order_execution.liquidity.counters[3]),
        "fees": [int(x["count"]) for x in rows(out, "account.fees")],
        "pos": (int(pos["lots"]), int(pos["realized_native_count"])),
        "wallet": (int(wallet["available"]), int(wallet["reserved"])),
        "nav": int(out.nav),
    }


def _first_diff(got: dict, exp: dict):
    for k in ("fills", "lots_consumed", "fees", "pos", "wallet", "nav"):
        if got[k] != exp[k]:
            return k
    return None


@pytest.mark.parametrize("sign", [1, -1])
@pytest.mark.parametrize("case_kind", ["short1_limit", "short1_inv", "exact_both", "omit_fok"])
@pytest.mark.parametrize("cut", [3, 4, 5])
def test_ag278_h1_h2_reduce_only_fok_limit_vs_inventory_and_ioc_probe(
    request, sign: int, case_kind: str, cut: int
):
    full = _case(sign, case_kind)
    out = _simulate(full)
    inv = 3 if case_kind == "short1_inv" else 4
    mid_qty = 2 if case_kind in ("exact_both", "short1_inv") else 1
    tape = [100 + sign] * 2 + [100] * mid_qty + [100 - sign] * 1
    fok_fills = 3 if case_kind == "exact_both" else 0
    order_seq = (
        [(10, tape[:1]), (11, tape[1:1 + fok_fills]), (12, tape[1 + fok_fills:])]
        if case_kind != "omit_fok"
        else [(10, tape[:1]), (12, tape[1:])]
    )
    expected_fills = []
    for oid, prices in order_seq:
        for px, grp in groupby(prices):
            expected_fills.append((oid, 0, oid - 7, -sign * len(list(grp)), str(px)))

    total_consumed = len(tape)
    # Realized PnL closes up to `inv` lots from basis 100.
    # Any reversed lots (beyond `inv`) are marked at 100 + sign in gross()!
    closed = min(inv, total_consumed)
    realized = sum(sign * (p - 100) for p in tape[:closed])
    cash = 20000 + realized - len(expected_fills)
    end_lots = inv - total_consumed
    mark = 100
    unrealized = sum(-sign * (mark - p) for p in tape[closed:])
    exp = {
        "fills": expected_fills,
        "lots_consumed": total_consumed,
        "fees": [1] * len(expected_fills),
        "pos": (end_lots * sign, realized),
        "wallet": (cash, 0),
        "nav": cash + unrealized,
    }
    got = _extract(out)
    assert _first_diff(got, exp) is None, (sign, case_kind, cut, got, exp)
    compare_restart(_case(sign, case_kind, cut), full, out)

    mut_pin = None
    if sign == 1 and case_kind == "exact_both" and cut == 4:
        mut = deepcopy(got)
        mut["wallet"] = (mut["wallet"][0] - 1, 0)
        mut_pin = _first_diff(mut, exp)
        assert mut_pin == "wallet"

    _record({
        "test_id": request.node.nodeid,
        "round": "AG278",
        "tag": "ENGINE",
        "sign": sign,
        "case_kind": case_kind,
        "cut": cut,
        "fok_filled": fok_fills,
        "lots_consumed": total_consumed,
        "nav": got["nav"],
        "mut_pinpoint": mut_pin,
    })


def test_ag278_h3_zero_lot_fok_guard(request):
    with pytest.raises(ValueError, match="demand_count must be in"):
        _command(11, 2, 0, -1, 0, 100, tif="fok", reduce_only=True)
    _record({"test_id": request.node.nodeid, "round": "AG278", "tag": "GUARD", "guard": "zero_lot_fok"})
