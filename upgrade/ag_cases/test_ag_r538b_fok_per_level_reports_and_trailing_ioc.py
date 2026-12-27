"""AG538-B. Read each level and probe the remaining depth after FOK."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.order_execution import (
    OrderExecutionCommand,
    OrderExecutionScheduledCommand,
)
from tests.algorithms_q12110.test_q12110_public import balances, reports
from tests.liquidity_q12109.test_public_depth import book_event, request as depth_request

from tests.q12116.test_literal_fok_chase import _KWARGS

SEED = 202615382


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
            fh.write(json.dumps(rec, sort_keys=False) + "\n")
    wp = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if wp:
        wpath = Path(wp)
        wpath.parent.mkdir(parents=True, exist_ok=True)
        rows = json.loads(wpath.read_text(encoding="utf-8")) if wpath.exists() else []
        rows.append(rec)
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _extract_report_rows(res):
    recs = reports(res)
    fills_out = []
    cancels_out = []
    for r in recs:
        delta = int(r["fill_delta_lots"])
        row = {
            "order_id": int(r["order_id"]),
            "report_id": int(r["report_id"]),
            "report_kind": int(r["report_kind"]),
            "fill_delta_lots": delta,
            "price_ticks": int(r["fill_price_ticks"]) if r["fill_price_ticks"] is not None else None,
            "economic_at": int(r["economic_at"]),
            "received_at": int(r["received_at"]),
            "reason": str(r.get("reason") or ""),
        }
        if delta != 0:
            fills_out.append(row)
        if row["report_kind"] == 7:
            cancels_out.append(row)
    return fills_out, cancels_out, recs


def _balances(native):
    return {
        tuple(map(int, k)): tuple(map(int, v))
        for k, v in zip(native.balance_keys.reshape(-1, 2), native.balance_counts.reshape(-1, 7), strict=True)
    }


def _base_lots(native):
    if native.position_keys.size == 0:
        return 0
    for k, lot in zip(native.position_keys.reshape(-1, 2), native.position_lots.tolist(), strict=True):
        if tuple(map(int, k)) == (0, 0):
            return int(lot)
    return 0


def _reserve_history(native):
    meta = native.posting_metadata.reshape(-1, 7)
    cnts = native.posting_counts.reshape(-1, 2)
    hist = []
    for key, (before, after) in zip(meta, cnts, strict=True):
        _, _, econ, avail, acct, ccy, bucket = map(int, key)
        if acct == 0 and ccy == 0 and bucket == 1:
            hist.append({"econ": econ, "avail": avail, "before": int(before), "after": int(after)})
    peak = max((h["after"] for h in hist), default=0)
    term = hist[-1]["after"] if hist else 0
    return hist, peak, term


@pytest.mark.parametrize("lvl2_vol", [2, 3, 4])
@pytest.mark.parametrize("fok_demand", [5])
def test_ag538b_fok_then_ioc_per_level_reports_and_depth_conservation(
    request, lvl2_vol: int, fok_demand: int
):
    events = [book_event(1, 1, levels=((-1, 101, 2), (-1, 102, lvl2_vol)))]
    fok_cmd = OrderExecutionCommand(
        command_id=10, order_id=10, task_id=10, revision_id=1, action="place",
        account=0, symbol=0, side=1, style="limit", price_ticks=102, tif="fok",
        demand_unit="lots", demand_count=fok_demand, reduce_only=False, post_only=False,
    )
    ioc_cmd = OrderExecutionCommand(
        command_id=12, order_id=12, task_id=12, revision_id=1, action="place",
        account=0, symbol=0, side=1, style="limit", price_ticks=102, tif="ioc",
        demand_unit="lots", demand_count=5, reduce_only=False, post_only=False,
    )
    cmds = [
        OrderExecutionScheduledCommand(
            command=fok_cmd, event_id=1010, source_id=1010, source_sequence=0,
            economic_at=13, available_at=13, received_at=13,
        ),
        OrderExecutionScheduledCommand(
            command=ioc_cmd, event_id=1012, source_id=1012, source_sequence=0,
            economic_at=14, available_at=14, received_at=14,
        ),
    ]
    req = replace(depth_request(events, cmds, retention="audit"), as_of=20)
    res = QuantBTEndpoint.event_driven(**_KWARGS).simulate(financial_request=req)
    fills_out, cancels_out, all_recs = _extract_report_rows(res)
    bals = balances(res)
    cash_avail, cash_res = int(bals[(0, 0)][0]), int(bals[(0, 0)][1])
    base_lots = int(bals.get((0, 1), (0,) * 7)[0])
    res_hist, peak_res, term_res = _reserve_history(res.native)

    # Independent per-level oracle (NOT collapsed across same order_id!):
    avail_l1, avail_l2 = 2, lvl2_vol
    exp_fills = []
    if fok_demand <= avail_l1 + avail_l2:
        take1 = min(avail_l1, fok_demand)
        take2 = fok_demand - take1
        exp_fills.append([10, 101, take1, 13])
        if take2 > 0:
            exp_fills.append([10, 102, take2, 13])
        avail_l1 -= take1
        avail_l2 -= take2
    ioc_rem = 5
    take1 = min(avail_l1, ioc_rem)
    if take1 > 0:
        exp_fills.append([12, 101, take1, 14])
        avail_l1 -= take1
        ioc_rem -= take1
    take2 = min(avail_l2, ioc_rem)
    if take2 > 0:
        exp_fills.append([12, 102, take2, 14])
        avail_l2 -= take2

    total_cost = sum(px * q for _, px, q, _ in exp_fills)
    total_lots = sum(q for _, _, q, _ in exp_fills)
    # Report economic_at/received_at read DIRECTLY from report arrays (never inferred from scheduled!)
    assert all(r["economic_at"] is not None and r["received_at"] is not None for r in fills_out)
    got_summary = {
        "fills": [[r["order_id"], r["price_ticks"], r["fill_delta_lots"], r["economic_at"]] for r in fills_out],
        "cash_avail": int(cash_avail),
        "cash_res": int(cash_res),
        "base_lots": int(base_lots),
        "nav": int(res.nav),
        "term_reserve_posting": int(term_res),
    }
    exp_summary = {
        "fills": exp_fills,
        "cash_avail": 20000 - total_cost,
        "cash_res": 0,
        "base_lots": total_lots,
        "nav": 20000 - total_cost + total_lots * 100,
        "term_reserve_posting": 0,
    }
    assert _first_diff(got_summary, exp_summary) is None, (
        f"mismatch {_first_diff(got_summary, exp_summary)}: got={got_summary} exp={exp_summary} all_recs={all_recs}"
    )
    assert peak_res == 510, f"expected peak reserve 5*102=510, got {peak_res} hist={res_hist}"

    if lvl2_vol == 2:
        fok_cancels = [r for r in cancels_out if r["order_id"] == 10]
        assert fok_cancels and fok_cancels[0]["reason"] == "FOK_INSUFFICIENT_ELIGIBLE_QUANTITY"
    elif lvl2_vol == 3:
        assert not [r for r in cancels_out if r["order_id"] == 10]
        ioc_cancels = [r for r in cancels_out if r["order_id"] == 12]
        assert ioc_cancels and ioc_cancels[0]["reason"] == "NO_ELIGIBLE_IMMEDIATE_LIQUIDITY"

    mut = deepcopy(got_summary)
    mut["fills"][0][2] += 1
    assert _first_diff(mut, exp_summary) == "root.fills[0][2]"

    _emit({
        "round": "AG538-B",
        "test_id": request.node.nodeid,
        "kind": "new",
        "layer": "ENGINE",
        "params": {"lvl2_vol": lvl2_vol, "fok_demand": fok_demand},
        "clock": {"fok_at": 13, "ioc_at": 14, "report_received_ats": [r["received_at"] for r in fills_out]},
        "currency": "native_ticks",
        "got": got_summary,
        "exp": exp_summary,
        "fills": fills_out,
        "exits": [],
        "raw_row_count": len(fills_out),
        "raw_total_lots": total_lots,
        "branch_evidence": {
            "peak_reserve_posting": int(peak_res),
            "reserve_history": res_hist,
            "cancels": cancels_out,
            "mut_check": "root.fills[0][2]",
        },
    })
