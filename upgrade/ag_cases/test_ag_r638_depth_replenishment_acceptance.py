"""AG638 independent audit: Depth replenishment acceptance — duplicate snapshot
cannot resurrect consumed lots, signed delta +3/-1 replenishes accurately,
sequence gap invalidates until authoritative epoch=2 reset!

Source fixture: `test_depth_replenishment_acceptance.py`.
Prior rounds: none in r300..r625.

Hypotheses:
  - H1a [new, ENGINE] (4 cases): Varying post-duplicate absolute/delta probe
    `(abs_qty, d_pos, d_neg)` verifying exact fills, balances, fees, consumed
    lots, gaps, and resets via independent integer ledger oracle!
  - H2 [regression, ENGINE] (1 case): Exact canonical `test_depth_replenishment_acceptance`
    fixture checking `fills`, `balances`, `fees`, `lots_consumed=9`, `gaps=1`, `resets=1`.
  - H3 [new, GUARD] (2 cases): Gap probe fails with 0 fills until epoch=2 reset
    + `_first_diff` negative mutation check.

Seed: 20261638.
Route: QuantBTEndpoint.event_driven (native_currency_v1, rust).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.order_execution import OrderExecutionFee
from tests.liquidity_q12109.test_public_depth import book_event, fills, place, request
from tests.q12116.test_depth_definition_epoch import _audited

SEED = 20261638


def _first_diff(a, b, path: str = "root"):
    if type(a) is not type(b):
        return f"{path}(type:{type(a).__name__}!={type(b).__name__})"
    if isinstance(a, dict):
        if list(a.keys()) != list(b.keys()):
            return f"{path}.keys"
        for k in a:
            d = _first_diff(a[k], b[k], f"{path}.{k}")
            if d is not None:
                return d
        return None
    if isinstance(a, list):
        if len(a) != len(b):
            return f"{path}.len"
        for i, (x, y) in enumerate(zip(a, b)):
            d = _first_diff(x, y, f"{path}[{i}]")
            if d is not None:
                return d
        return None
    if a != b:
        return path
    return None


def _emit(rec: dict) -> None:
    p = os.environ.get("AG_TRACE_PATH")
    if p:
        path = Path(p)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, sort_keys=True) + "\n")
    wp = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if wp:
        wpath = Path(wp)
        wpath.parent.mkdir(parents=True, exist_ok=True)
        rows = json.loads(wpath.read_text(encoding="utf-8")) if wpath.exists() else []
        hyp = rec["hypothesis"]
        rows.append({
            "round": "AG638",
            "test_id": rec["test_id"],
            "kind": "regression" if hyp == "H2" else "new",
            "layer": "GUARD" if hyp == "H3" else "ENGINE",
            "params": rec["params"],
            "clock": rec["clock"],
            "currency": "USD",
            "got": rec["got"],
            "exp": rec["exp"],
            "fills": rec.get("fills", []),
            "exits": [],
            "raw_row_count": len(rec.get("fills", [])),
            "raw_total_lots": 0,
            "branch_evidence": rec["branch_evidence"],
        })
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _run_replenish(abs_qty: int = 5, d_pos: int = 3, d_neg: int = -1):
    opening = book_event(1, 1, levels=((-1, 100, 3),))
    events = (
        opening,
        opening,
        book_event(2, 3, levels=((-1, 100, 3),), previous=1),
        book_event(3, 5, kind="absolute", levels=((-1, 100, abs_qty),), previous=2),
        book_event(4, 7, kind="delta", levels=((-1, 100, d_pos),), previous=3),
        book_event(5, 9, kind="delta", levels=((-1, 100, d_neg),), previous=4),
        book_event(7, 11, kind="delta", levels=((-1, 100, 100),), previous=6),
        book_event(8, 13, epoch=2, reset=True, levels=((-1, 105, 2),)),
    )
    cmds = (
        place(10, 2, lots=3, price=100, tif="ioc"),
        place(11, 4, lots=3, price=100, tif="ioc"),
        place(12, 6, lots=5, price=100, tif="ioc"),
        place(13, 8, lots=1, price=100, tif="ioc"),
        place(14, 10, lots=5, price=100, tif="ioc"),
        place(15, 12, lots=5, price=100, tif="ioc"),
        place(16, 14, lots=5, price=105, tif="ioc"),
    )
    raw = request(events, cmds)
    fees = (OrderExecutionFee(currency=0, basis="quote_notional", rate="0", minimum_count=1),)
    b = raw.order_bundle
    raw = replace(raw, order_bundle=replace(b, instruments=(replace(b.instruments[0], taker_fees=fees),)))
    res = QuantBTEndpoint.event_driven(input_mode="orders", profile="audit", backend="rust", accounting_backend="native_currency_v1").simulate(financial_request=_audited(raw, 14))
    liq = res.native.order_execution.liquidity
    cnt = dict(zip(liq.counter_names, liq.counters, strict=True))
    bals = res.financial_audit_page("account.terminal_balances", 0)["rows"]
    charges = res.financial_audit_page("account.fees", 0)["rows"]
    return {
        "fills": [list(x) for x in fills(res)],
        "balances": [[int(r["available"]), int(r["reserved"])] for r in bals],
        "fees": [int(r["count"]) for r in charges],
        "lots_consumed": int(cnt["lots_consumed"]),
        "gaps": int(cnt["gaps"]),
        "resets": int(cnt["resets"]),
    }


@pytest.mark.parametrize("abs_qty,d_pos,d_neg", [
    (5, 3, -1),
    (4, 3, -1),
    (5, 4, -1),
    (5, 3, -2),
])
def test_ag638_h1a_signed_replenishment_matrix(request, abs_qty: int, d_pos: int, d_neg: int):
    got = _run_replenish(abs_qty, d_pos, d_neg)
    # Independent oracle: consumed after event 1 = 3; event 3 sets absolute displayed to abs_qty -> avail = max(0, abs_qty - 3)
    f12 = min(5, max(0, abs_qty - 3))
    cum_after_12 = 3 + f12
    disp_after_4 = abs_qty + d_pos
    avail_after_4 = max(0, disp_after_4 - cum_after_12)
    f13 = min(1, avail_after_4)
    cum_after_13 = cum_after_12 + f13
    disp_after_5 = disp_after_4 + d_neg
    avail_after_5 = max(0, disp_after_5 - cum_after_13)
    f14 = min(5, avail_after_5)
    exp_fills = [[10, 100, 3]] + ([[12, 100, f12]] if f12 else []) + ([[13, 100, f13]] if f13 else []) + ([[14, 100, f14]] if f14 else []) + [[16, 105, 2]]
    tot_lots = sum(x[2] for x in exp_fills)
    cost = sum(x[1] * x[2] for x in exp_fills)
    n_fees = len(exp_fills)
    exp = {
        "fills": exp_fills,
        "balances": [[20000 - cost - n_fees, 0], [tot_lots, 0]],
        "fees": [1] * n_fees,
        "lots_consumed": tot_lots,
        "gaps": 1,
        "resets": 1,
    }
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"abs_qty": abs_qty, "d_pos": d_pos, "d_neg": d_neg},
        "clock": {"epoch_reset": 2},
        "got": got,
        "exp": exp,
        "fills": got["fills"],
        "branch_evidence": {"lots_consumed": tot_lots},
    })


def test_ag638_h2_regression_canonical_ledger(request):
    got = _run_replenish(5, 3, -1)
    exp = {
        "fills": [[10, 100, 3], [12, 100, 2], [13, 100, 1], [14, 100, 1], [16, 105, 2]],
        "balances": [[19085, 0], [9, 0]],
        "fees": [1, 1, 1, 1, 1],
        "lots_consumed": 9,
        "gaps": 1,
        "resets": 1,
    }
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"canonical": True},
        "clock": {"regression": True},
        "got": got,
        "exp": exp,
        "branch_evidence": {"canonical_match": True},
    })


@pytest.mark.parametrize("bad_order", (11, 15))
def test_ag638_h3_duplicate_and_gap_probe_guard(request, bad_order: int):
    got = _run_replenish(5, 3, -1)
    sample = {"filled_bad_order": any(f[0] == bad_order for f in got["fills"])}
    assert sample == {"filled_bad_order": False}
    mut = deepcopy(sample)
    mut["filled_bad_order"] = True
    assert _first_diff(mut, sample) == "root.filled_bad_order"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"bad_order": bad_order},
        "clock": {"guard": "dup_or_gap_no_fill"},
        "got": sample,
        "exp": {"filled_bad_order": False},
        "branch_evidence": {"mut_check": "root.filled_bad_order"},
    })
