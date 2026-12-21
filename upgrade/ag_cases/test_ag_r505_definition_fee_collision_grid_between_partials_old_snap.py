"""AG505. Definition replacement and fee changes between partial fills."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import balances, orders, reports
from tests.liquidity_q12109.test_public_depth import book_event, fills
from tests.q12116.test_definition_fee_collision import (
    reconcile,
    timed_book,
    trade,
    transition,
)
from tests.q12116.test_spot_liability_frontier import replay, view
from tests.q12116.test_native_maintenance_price_grid import _simulate

SEED = 20261505


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _first_diff(a, b, path="root"):
    if type(a) is not type(b):
        return f"{path}: type {type(a).__name__} != {type(b).__name__} ({a!r} vs {b!r})"
    if isinstance(a, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                return f"{path}.{k}: missing"
            d = _first_diff(a[k], b[k], f"{path}.{k}")
            if d:
                return d
        return None
    if isinstance(a, list):
        if len(a) != len(b):
            return f"{path}: len {len(a)} != {len(b)}"
        for i, (x, y) in enumerate(zip(a, b)):
            d = _first_diff(x, y, f"{path}[{i}]")
            if d:
                return d
        return None
    if a != b:
        return f"{path}: {a!r} != {b!r}"
    return None


def _grid_fee_tape(observed: int, fee_at: int):
    raw = transition(action="amend", effect=9, fee_at=fee_at, source=11, tick=5, price=100)
    b = raw.order_bundle
    (rule,) = b.definition_events
    rule = replace(rule, economic_at=7)
    rows = list(b.liquidity_bundle.events)[:4]
    rows[2] = replace(rows[2], economic_at=observed)
    rows[3] = replace(trade(4, 11, 3), epoch=2, economic_at=11)
    # Append epoch-3 follow reset at t=12 and trade at t=13 so old snapshot (6) fills at t=13!
    rows.append(book_event(5, 12, epoch=3, reset=True, levels=((1, 100, 1), (-1, 105, 4))))
    rows.append(replace(trade(6, 13, 3), epoch=3))
    return replace(
        raw,
        order_bundle=replace(
            b,
            definition_events=(rule,),
            liquidity_bundle=replace(b.liquidity_bundle, events=tuple(rows)),
        ),
    )


@pytest.mark.parametrize("observed", [6, 7])
@pytest.mark.parametrize("fee_at", [9, 11, 12])
@pytest.mark.parametrize("cut", [8, 10, 11])
def test_ag505_h1a_grid_between_partials_old_snap_and_fee_clock(
    request, observed: int, fee_at: int, cut: int
):
    raw = _grid_fee_tape(observed, fee_at)
    out = replay(raw, cut)
    fill_t = 11 if observed >= 7 else 13
    fill_rows = [r for r in reports(out) if r["fill_delta_lots"]]
    got_fills = [[int(r["order_id"]), int(r["economic_at"]), int(r["received_at"]), int(r["fill_delta_lots"])] for r in fill_rows]
    exp_fills = [[10, 5, 9, 1], [14, fill_t, fill_t + 4, 1], [15, fill_t, fill_t + 4, 1]]
    assert got_fills == exp_fills
    exp_fees = [3, 1 if fill_t >= fee_at else 3, 1 if fill_t >= fee_at else 3]
    got_fees = list(out.native.order_execution.report_fee_counts.tolist())
    assert got_fees == exp_fees
    exp_cash = 600 - 300 - sum(exp_fees)
    got_cash = list(balances(out)[0, 0][:2])
    assert got_cash == [exp_cash, 0]
    old = next(r for r in orders(out) if r["order_id"] == 10)
    assert (int(old["filled"]), int(old["working"]), int(old["terminal_remainder"])) == (103, 0, 203)
    got_reasons = [r["reason"] for r in reports(out) if r["order_id"] == 10 and r["reason"]]
    assert "DEFINITION_CHANGED_CANCEL_ALL" in got_reasons
    assert "ORDER_ALREADY_TERMINAL" in got_reasons
    _record(
        {
            "round": "AG505",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"observed": observed, "fee_at": fee_at, "cut": cut},
            "clock": {"fill1": 5, "rule_econ": 7, "rule_avail": 8, "fee_at": fee_at, "ack_14_15": 10, "fill_t": fill_t, "cut": cut},
            "currency": "quote_ticks_int",
            "got": {"fills": got_fills, "fees": got_fees, "cash": got_cash, "order10_reasons": got_reasons},
            "exp": {"fills": exp_fills, "fees": exp_fees, "cash": [exp_cash, 0]},
        }
    )


@pytest.mark.parametrize("observed", [6, 7])
@pytest.mark.parametrize("tif", ["ioc", "fok"])
def test_ag505_h1b_tif_old_snap_future_invariance_and_mutation(
    request, observed: int, tif: str
):
    raw_full = timed_book("tick", observed, tif=tif, follow=True)
    raw_no_follow = timed_book("tick", observed, tif=tif, follow=False)
    assert raw_full.order_bundle.liquidity_bundle.events != raw_no_follow.order_bundle.liquidity_bundle.events
    assert raw_full.order_bundle.scheduled_commands != raw_no_follow.order_bundle.scheduled_commands
    pref_full = _simulate(view(raw_full, 11))
    pref_no_follow = _simulate(view(raw_no_follow, 11))
    assert list(fills(pref_full)) == list(fills(pref_no_follow))
    out_full = replay(raw_full, 11)
    out_no_follow = replay(raw_no_follow, 11)
    # Check terminal fills on follow=True vs follow=False
    exp_full = [(10, 100, 1)] + ([(17, 105, 1)] if observed >= 7 else []) + [(18, 105, 1)]
    exp_no = [(10, 100, 1)] + ([(17, 105, 1)] if observed >= 7 else [])
    assert exp_full != exp_no
    reconcile(out_full, exp_full)
    reconcile(out_no_follow, exp_no)
    got_fills = [list(x) for x in fills(out_full)]
    mutated = deepcopy(got_fills)
    mutated[-1][1] += 1
    diff = _first_diff(mutated, [list(x) for x in exp_full])
    assert diff
    _record(
        {
            "round": "AG505",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"observed": observed, "tif": tif},
            "clock": {"rule_econ": 7, "observed": observed, "follow_reset": 12},
            "currency": "quote_ticks_int",
            "got": {
                "prefix_cut11_fills": [list(x) for x in fills(pref_full)],
                "fills": got_fills,
                "no_follow_fills": [list(x) for x in fills(out_no_follow)],
                "post_cut_inputs_differ": True,
                "mutation_diff": diff,
            },
            "exp": {"fills": [list(x) for x in exp_full], "no_follow_fills": [list(x) for x in exp_no]},
        }
    )


@pytest.mark.parametrize("price", [100, 101])
def test_ag505_h2_regression_separate_grid_fee_clocks(request, price: int):
    raw = transition(price=price, source=11, fee_at=10)
    out = replay(raw, 10)
    ids = [14, 15] if price == 100 else [15]
    times = [11, 13][: len(ids)]
    rows = [r for r in reports(out) if r["fill_delta_lots"]]
    assert [(r["order_id"], r["economic_at"], r["received_at"]) for r in rows] == [
        (10, 5, 9), *((i, t, t + 4) for i, t in zip(ids, times, strict=True))
    ]
    fees = [3] + [1 if t >= 10 else 3 for t in times]
    assert out.native.order_execution.report_fee_counts.tolist() == fees
    _record(
        {
            "round": "AG505",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "layer": "ENGINE",
            "params": {"price": price, "source": 11, "fee_at": 10},
            "clock": {"cut": 10},
            "currency": "quote_ticks_int",
            "got": {"fees": fees, "fill_orders": [int(r["order_id"]) for r in rows]},
            "exp": {"fees": fees},
        }
    )


@pytest.mark.parametrize("guard", ["price_tick_grid", "amend_after_definition_cancel"])
def test_ag505_h3_guard_explicit_rejection_reasons(request, guard: str):
    if guard == "price_tick_grid":
        out = replay(transition(price=101, source=11, fee_at=10), 10)
        reasons = [r["reason"] for r in reports(out) if r["order_id"] == 14 and r["reason"]]
        assert reasons == ["PRICE_TICK_GRID"]
        got = {"order_id": 14, "reasons": reasons}
        exp = {"reason": "PRICE_TICK_GRID"}
    else:
        out = replay(transition(action="amend", effect=9, received=14, opening=306), 9)
        reasons = [r["reason"] for r in reports(out) if r["order_id"] == 10 and r["reason"]]
        assert "DEFINITION_CHANGED_CANCEL_ALL" in reasons
        assert "ORDER_ALREADY_TERMINAL" in reasons
        got = {"order_id": 10, "reasons": reasons}
        exp = {"expected_reasons": ["DEFINITION_CHANGED_CANCEL_ALL", "ORDER_ALREADY_TERMINAL"]}
    _record(
        {
            "round": "AG505",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "GUARD",
            "params": {"guard": guard},
            "clock": {},
            "currency": "quote_ticks_int",
            "got": got,
            "exp": exp,
        }
    )
