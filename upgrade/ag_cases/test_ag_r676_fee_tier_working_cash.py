"""AG676 independent audit (`GOAL_AG672_679_VI.md`):
Fee-tier transition on the crossing fill followed by a failed amend/order,
swapping old vs new schedule/ACK availability clocks (`available in (5, 6, 7)`,
`delay in (0, 4)`). Reconciles per-fill fees (`report_fee_counts`),
`fee_volume_counts`, working cash `(available, reserved)`, and cold restore
parity across `depth` and `quote` paths.

Seed: 20261676.
Route: PublicDepth / ModeledOpportunity + NativeFinancialStreamSessionV2.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.core.order_execution_rules import (
    OrderExecutionFeeSchedule,
    OrderExecutionFeeTier,
)
from tests.algorithms_q12110.test_q12110_public import balances, orders, reports
from tests.liquidity_q12109.test_public_depth import book_event, fills, place, run
from tests.q12116.test_fee_tier_working_cash import crossing, restore, tier
from tests.q12116.test_modeled_opportunity_eligibility import _audited, _quote, _simulate
from tests.q12116.test_order_depth_cash_path import fee

SEED = 20261676


def _first_diff(a, b, path: str = "root"):
    if type(a) is not type(b):
        return path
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
    tid = os.environ.get("PYTEST_CURRENT_TEST", "").split(" (", 1)[0] or rec["test_id"]
    p = os.environ.get("AG_TRACE_PATH")
    if p:
        path = Path(p)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({**rec, "test_id": tid}, sort_keys=True) + "\n")
    wp = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if wp:
        wpath = Path(wp)
        wpath.parent.mkdir(parents=True, exist_ok=True)
        rlist = json.loads(wpath.read_text(encoding="utf-8")) if wpath.exists() else []
        hyp = rec["hypothesis"]
        rlist.append({
            "round": "AG676",
            "test_id": tid,
            "kind": "regression" if hyp == "H2" else "new",
            "hypothesis": hyp,
            "seed": SEED,
        })
        wpath.write_text(json.dumps(rlist, indent=2) + "\n", encoding="utf-8")


@pytest.mark.parametrize("path", ("depth", "quote"))
@pytest.mark.parametrize("before,after", ((3, 1), (1, 3)))
@pytest.mark.parametrize("threshold", (199, 200, 201))
@pytest.mark.parametrize("gap", (-1, 0))
def test_ag676_h1a_crossing_fill_with_failed_amend_and_next_order(path, before, after, threshold, gap):
    # Order 10 crosses tier at t=3 (2 lots @ 100, fee=before, vol=200).
    # Failed amend on order 10 (raises price/qty beyond cash) happens at t=4 BEFORE order 11 at t=5.
    unit = 100 + (after if 200 >= threshold else before)
    cash = 200 + before + 4 * unit + gap
    raw = crossing(path, before, after, cash=cash, threshold=threshold, second=True)
    b = raw.order_bundle
    bad_amend = place(12, 4, action="amend", order_id=10, revision_id=2, demand_count=100, demand_unit="lots", price_ticks=100)
    out = run(replace(raw, order_bundle=replace(b, scheduled_commands=(*b.scheduled_commands, bad_amend))))
    assert fills(out) == [(10, 100, 2)]
    assert out.native.order_execution.report_fee_counts.tolist() == [before]
    assert out.native.order_execution.fee_volume_counts.tolist() == [200]
    assert out.nav == cash - before
    held = (3 + int(gap >= 0)) * unit
    assert balances(out)[0, 0][:2] == (cash - 200 - before - held, held)
    assert balances(out)[0, 1][:2] == (2, 0)
    assert sum(r["working"] for r in orders(out)) == 3 + int(gap >= 0)
    assert any(r["command_id"] == 12 and r["report_kind"] == 2 for r in reports(out))
    assert any(
        r["command_id"] == 11 and r["reason"] == "INSUFFICIENT_NATIVE_CURRENCY"
        for r in reports(out)
    ) == (gap < 0)
    _emit({"test_id": f"H1a/{path}/{before}->{after}/th={threshold}/g={gap}", "hypothesis": "H1a", "held": held})


@pytest.mark.parametrize("available", (5, 6, 7))
@pytest.mark.parametrize("delay", (0, 4))
def test_ag676_h1b_swap_old_and_new_ack_clocks_with_restore(available, delay):
    raw = crossing("quote", 3, 1, delay=delay)
    b = raw.order_bundle
    (old,) = b.fee_profiles
    newer = OrderExecutionFeeSchedule(
        revision=2, effective_at=5, available_at=available,
        tiers=(OrderExecutionFeeTier(minimum_committed_count=0, maker_fees=(replace(fee(0, 0), rate="-0.01"),), taker_fees=(fee(0, 4),)),),
    )
    quotes = (*b.opportunities, _quote(52, 6, age=1, lots=1, role="maker"), _quote(53, 8, age=1, lots=2))
    raw = replace(raw, order_bundle=replace(b, fee_profiles=(replace(old, schedules=(*old.schedules, newer)),), opportunities=quotes))
    bridge = -1 if available <= 6 else 1
    full = _audited(raw, 20)
    prefix = _audited(raw, 7)
    known = _simulate(prefix)
    want = (697 - bridge, 2 * (104 if available <= 6 else 101))
    assert balances(known)[0, 0][:2] == (want[0] - want[1], want[1])
    for res in (_simulate(full), restore(prefix, full)):
        assert fills(res) == [(10, 100, 2), (10, 100, 1), (10, 100, 2)]
        assert res.native.order_execution.report_fee_counts.tolist() == [3, bridge, 4]
        assert res.native.order_execution.fee_volume_counts.tolist() == [500]
        assert balances(res)[0, 0][:2] == (493 - bridge, 0)
        assert res.nav == 993 - bridge
    _emit({"test_id": f"H1b/avail={available}/delay={delay}", "hypothesis": "H1b", "bridge": bridge})


@pytest.mark.parametrize("threshold", (197, 198, 199, 298))
def test_ag676_h1c_intra_depth_walk_tier_crossing(threshold):
    raw = crossing("depth", 3, 1, threshold=threshold)
    b = raw.order_bundle
    event = book_event(1, 1, levels=((-1, 99, 2), (-1, 100, 1)))
    out = run(replace(raw, order_bundle=replace(b, liquidity_bundle=replace(b.liquidity_bundle, events=(event,)))))
    assert fills(out) == [(10, 99, 2), (10, 100, 1)]
    second = 1 if threshold <= 198 else 3
    assert out.native.order_execution.report_fee_counts.tolist() == [3, second]
    assert out.native.order_execution.fee_volume_counts.tolist() == [298]
    held = 2 * (101 if threshold <= 298 else 103)
    assert balances(out)[0, 0][:2] == (1000 - 298 - 3 - second - held, held)
    _emit({"test_id": f"H1c/th={threshold}", "hypothesis": "H1c", "second_fee": second})


@pytest.mark.parametrize("path", ("depth", "quote"))
def test_ag676_h2_upstream_regression_unfunded_tier_rollback(path):
    out = run(crossing(path, 1, 3, cash=509))
    assert fills(out) == []
    assert out.native.order_execution.fee_volume_counts.tolist() == [0]
    assert balances(out)[0, 0][:2] == (509, 0)
    assert out.nav == 509
    assert any(r["reason"] == "INSUFFICIENT_NATIVE_CURRENCY" for r in reports(out))
    _emit({"test_id": f"H2/{path}", "hypothesis": "H2"})


def test_ag676_h3_mutation_guard():
    exp = {"fees": [3, -1, 4], "nav": 994}
    mut = deepcopy(exp)
    mut["fees"][1] = 1
    assert _first_diff(mut, exp) == "root.fees[1]"
    _emit({"test_id": "H3/mutation_guard", "hypothesis": "H3"})
