"""AG544b. Separate fee wallet available and reserved through late reports."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.core.carry import CarryBundle
from tests.liquidity_q12109.test_public_depth import fills
from tests.orders_q12108.test_public_recorded_reports import endpoint

from tests.q12116.test_ag_r544_shared_fee_downward_bill_rebate_receipt_order_ioc import (
    _build_raw,
    _economic_clocks,
    _first_diff,
)
from tests.q12116.test_spot_liability_frontier import view

SEED = 202615442


def _emit(rec: dict) -> None:
    p = os.environ.get("AG_TRACE_PATH")
    if p:
        path = Path(p)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, sort_keys=False) + "\n")
    wp = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if wp:
        wpath = Path(wp)
        wpath.parent.mkdir(parents=True, exist_ok=True)
        rows = json.loads(wpath.read_text(encoding="utf-8")) if wpath.exists() else []
        rows.append(rec)
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


@pytest.mark.parametrize("receipt_order", ["rebate_first", "bill_first"])
@pytest.mark.parametrize("tokens", [2, 3])
def test_ag544b_known_balance_count_across_receipts(request, receipt_order: str, tokens: int):
    raw = _build_raw(receipt_order, tokens)
    alt = _build_raw("bill_first" if receipt_order == "rebate_first" else "rebate_first", tokens)
    assert _economic_clocks(raw) == _economic_clocks(alt)

    full = view(raw, 20)
    f = full.financial
    # Decision times strictly bracketing every receipt event:
    # rebate_first: rebate_recv=9, bill_recv=12, ioc_recv=13 (if filled), rev_recv=14, maker2_recv=15+
    # bill_first:   bill_recv=8, rev_recv=9, rebate_recv=13, ioc_recv=17 (if filled), maker2_recv=19+
    dtimes = (6, 8, 9, 10, 12, 13, 14, 15, 17, 19, 20)
    b = replace(f.order_bundle, decision_times=dtimes)
    req = replace(full, financial=replace(f, order_bundle=b))

    seen = {}

    class Observer:
        def on_order_event(self, ctx):
            at = int(ctx.received_at)
            if at in dtimes:
                seen[at] = {
                    "avail": int(ctx.known_balance_count(0, 3, 0)),
                    "res": int(ctx.known_balance_count(0, 3, 1)),
                }

    out = endpoint(mode="strategy").simulate(financial_request=req, strategy=Observer())
    raw_fills = [[int(o), int(p), int(l)] for o, p, l in fills(out)]
    ioc_filled = any(o == 11 for o, _, _ in raw_fills)
    assert ioc_filled == (tokens >= 3)

    # Independent client-known total oracle (avail + res) at every decision time t:
    # Initial balance = tokens.
    # rebate_first (fill_lat=4): rebate +1 @ 9, bill -2 @ 12, ioc -3 @ 13 (if tokens>=3), rev +1 @ 14, maker2 +2 @ 15.
    # bill_first   (fill_lat=8): bill -2 @ 8, rev +1 @ 9, rebate +1 @ 13, ioc -3 @ 17 (if tokens>=3), maker2 +2 @ 19.
    fill_lat = 4 if receipt_order == "rebate_first" else 8
    rebate_recv = 5 + fill_lat
    bill_recv = 12 if receipt_order == "rebate_first" else 8
    rev_recv = 14 if receipt_order == "rebate_first" else 9
    ioc_recv = 9 + fill_lat
    maker2_recv = 11 + fill_lat

    exp_avail = {}
    exp_res = {}
    for t in dtimes:
        val = tokens
        if t >= rebate_recv:
            val += 1
        if t >= bill_recv:
            val -= 2
        if t >= rev_recv:
            val += 1
        if ioc_filled and t >= ioc_recv:
            val -= 3
        if t >= maker2_recv:
            val += 2
        exp_avail[str(t)] = val
        exp_res[str(t)] = 0

    got_avail = {str(t): seen[t]["avail"] for t in dtimes}
    got_res = {str(t): seen[t]["res"] for t in dtimes}
    got = {
        "ioc_filled": ioc_filled,
        "fills": raw_fills,
        "known_avail": got_avail,
        "known_res": got_res,
    }
    exp = {
        "ioc_filled": tokens >= 3,
        "fills": [[10, 3, 1], [11, 99, 1], [10, 3, 2]] if tokens >= 3 else [[10, 3, 1], [10, 3, 2]],
        "known_avail": exp_avail,
        "known_res": exp_res,
    }
    assert _first_diff(got, exp) is None, f"mismatch {_first_diff(got, exp)}: got={got} exp={exp}"
    mut = deepcopy(got)
    mut["known_avail"]["9"] += 1
    assert _first_diff(mut, exp) == "root.known_avail.9"
    mut2 = deepcopy(got)
    mut2["known_res"]["9"] += 1
    assert _first_diff(mut2, exp) == "root.known_res.9"

    _emit({
        "round": "AG544-B",
        "test_id": request.node.nodeid,
        "kind": "new",
        "layer": "ENGINE",
        "params": {"receipt_order": receipt_order, "tokens": tokens},
        "clock": {"rebate_recv": rebate_recv, "bill_recv": bill_recv, "rev_recv": rev_recv, "ioc_recv": ioc_recv, "maker2_recv": maker2_recv},
        "currency": "fee_token_c3",
        "got": got,
        "exp": exp,
        "fills": raw_fills,
        "exits": [],
        "raw_row_count": len(raw_fills),
        "raw_total_lots": sum(r[2] for r in raw_fills),
        "branch_evidence": {
            "known_by_t": {str(k): v for k, v in sorted(seen.items())},
            "same_ts_t9": {"rebate_first": t9_note if (t9_note := "rebate_recv==9") else "", "bill_first": "rev_recv==9"},
            "mut_checks": ["root.known_avail.9", "root.known_res.9"],
        },
    })
