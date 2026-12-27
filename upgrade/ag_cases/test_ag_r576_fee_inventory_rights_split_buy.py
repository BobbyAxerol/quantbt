"""AG576. fee inventory rights split buy."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import balances, reports
from tests.liquidity_q12109.test_public_depth import book_event, fills, place, request as make_request, run

from tests.q12116.test_depth_definition_epoch import _audited
from tests.q12116.test_fee_inventory_rights import charged, makers, sale
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_order_funding_collisions import restart

SEED = 20261576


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
        hyp = rec["hypothesis"]
        rows.append({
            "round": "AG576",
            "test_id": rec["test_id"],
            "kind": "regression" if hyp == "H2" else "new",
            "layer": "GUARD" if hyp == "H3" else "ENGINE",
            "params": rec["params"],
            "clock": rec["clock"],
            "currency": "native_ticks",
            "got": rec["got"],
            "exp": rec["exp"],
            "fills": rec["fills"],
            "exits": [],
            "raw_row_count": rec["raw_row_count"],
            "raw_total_lots": rec["raw_total_lots"],
            "branch_evidence": rec["branch_evidence"],
        })
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


@pytest.mark.parametrize("currency", [0, 1, 2])
@pytest.mark.parametrize("charge", [-1, 0, 1])
@pytest.mark.parametrize("split", [False, True])
def test_ag576_h1a_net_buy_updates_standing_sale(request, currency: int, charge: int, split: bool):
    raw = makers(currency, charge, pulse=False, split=split, latency=5)
    buys = [2, 2] if split else [4]
    costs = [charge if charge >= 0 else -n for n in buys]
    net = 5 + sum(buys) - (sum(costs) + max(charge, 0) if currency == 1 else 0)
    sale_cost = charge if charge >= 0 else -net
    exp_fills = [[11, 99, n] for n in buys] + [[10, 101, net]]
    exp_fees = [*costs, sale_cost]
    ledger = [20000, 5, 100 if currency == 2 else 0]
    for (oid, px, lots), cost in zip(exp_fills, exp_fees, strict=True):
        signed = lots if oid == 11 else -lots
        ledger[0] -= px * signed
        ledger[1] += signed
        ledger[currency] -= cost
    exp_nav = ledger[0] + 100 * ledger[1] + ledger[2]

    full = _audited(raw, 20)
    warm = _simulate(full)
    cold = restart(_audited(raw, 4), full)
    assert reports(warm) == reports(cold)
    assert balances(warm) == balances(cold)

    got_fills = [list(x) for x in fills(cold)]
    got_fees = [int(x) for x in cold.native.order_execution.report_fee_counts.tolist()]
    bk = balances(cold)
    got_led = [int(sum(bk.get((0, i), (0,) * 7)[:2])) for i in range(3)]
    got = {"fills": got_fills, "fees": got_fees, "ledger": got_led, "nav": int(cold.nav)}
    exp = {"fills": exp_fills, "fees": exp_fees, "ledger": ledger, "nav": exp_nav}
    assert _first_diff(got, exp) is None, f"mismatch {_first_diff(got, exp)}: got={got} exp={exp}"
    mut = deepcopy(got)
    mut["fees"][0] += 1
    assert _first_diff(mut, exp) == "root.fees[0]"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"currency": currency, "charge": charge, "split": split},
        "clock": {"cut": 4, "latency": 5},
        "got": got,
        "exp": exp,
        "fills": got_fills,
        "raw_row_count": len(got_fills),
        "raw_total_lots": sum(x[2] for x in got_fills),
        "branch_evidence": {"warm_eq_cold": True, "mut_check": "root.fees[0]"},
    })


@pytest.mark.parametrize("currency", [0, 1])
@pytest.mark.parametrize("charge", [-1, 1])
def test_ag576_h1b_future_snapshot_invariance(request, currency: int, charge: int):
    def build(px: int):
        raw = makers(currency, charge, split=True, latency=5)
        b = raw.order_bundle
        ev = b.liquidity_bundle.events
        last = ev[-1]
        snap = book_event(len(ev) + 1, 12, levels=((1, px, 2), (-1, 102, 2)), previous=last.event_id)
        return replace(raw, order_bundle=replace(b, liquidity_bundle=replace(b.liquidity_bundle, events=(*ev, snap))))

    r_lo, r_hi = build(98), build(99)
    assert r_lo.order_bundle.liquidity_bundle.events[-1].levels != r_hi.order_bundle.liquidity_bundle.events[-1].levels
    o_lo, o_hi = run(r_lo), run(r_hi)
    got_lo = {"fills": [list(x) for x in fills(o_lo)], "fees": [int(x) for x in o_lo.native.order_execution.report_fee_counts.tolist()], "nav": int(o_lo.nav)}
    got_hi = {"fills": [list(x) for x in fills(o_hi)], "fees": [int(x) for x in o_hi.native.order_execution.report_fee_counts.tolist()], "nav": int(o_hi.nav)}
    assert _first_diff(got_lo, got_hi) is None
    mut = deepcopy(got_lo)
    mut["nav"] += 1
    assert _first_diff(mut, got_hi) == "root.nav"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"currency": currency, "charge": charge},
        "clock": {"future_snap_at": 12},
        "got": got_lo,
        "exp": got_hi,
        "fills": got_lo["fills"],
        "raw_row_count": len(got_lo["fills"]),
        "raw_total_lots": sum(x[2] for x in got_lo["fills"]),
        "branch_evidence": {"future_input_diff": True, "mut_check": "root.nav"},
    })


@pytest.mark.parametrize("minimum", [1, 3])
def test_ag576_h2_regression_no_base_for_one_lot_plus_min(request, minimum: int):
    raw = make_request([book_event(1, 1, levels=((1, 99, 10),))], [sale(10, 2, 5, tif="ioc", price=99)])
    out = run(charged(raw, 1, minimum, opening=minimum))
    got_fills = [list(x) for x in fills(out)]
    got_base = int(balances(out)[0, 1][0])
    reasons = [r["reason"] for r in reports(out) if r["reason"]]
    assert got_fills == []
    assert got_base == minimum
    assert "INSUFFICIENT_NATIVE_CURRENCY" in reasons
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"minimum": minimum},
        "clock": {"regression": "no_base_for_one_lot_plus_min"},
        "got": {"fills": len(got_fills), "base_avail": got_base},
        "exp": {"fills": 0, "base_avail": minimum},
        "fills": got_fills,
        "raw_row_count": len(got_fills),
        "raw_total_lots": sum(r[2] for r in got_fills),
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize("case", ["dynamic_tier_reprice", "fok_min_short"])
def test_ag576_h3_guards(request, case: str):
    if case == "dynamic_tier_reprice":
        out = run(makers(1, 0, tier=1))
        exp_reason = "SELL risk repricing with dynamic fee tiers unsupported"
    else:
        raw = make_request([book_event(1, 1, levels=((1, 99, 10),))], [sale(10, 2, 5, tif="fok", price=99)])
        out = run(charged(raw, 1, 3, opening=3))
        exp_reason = "INSUFFICIENT_NATIVE_CURRENCY"
    reasons = [r["reason"] for r in reports(out) if r["reason"]]
    assert exp_reason in reasons
    got_fills = [list(x) for x in fills(out)]
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"case": case},
        "clock": {"guard": exp_reason},
        "got": {"reason_found": exp_reason in reasons, "reasons": reasons},
        "exp": {"reason_found": True, "reason": exp_reason},
        "fills": got_fills,
        "raw_row_count": len(got_fills),
        "raw_total_lots": sum(r[2] for r in got_fills),
        "branch_evidence": {"guard": exp_reason},
    })
