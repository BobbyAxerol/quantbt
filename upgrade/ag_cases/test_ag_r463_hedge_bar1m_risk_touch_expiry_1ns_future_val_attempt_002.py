"""AG463 second submission. Validate actual mark and FX times at touch, one nanosecond on either side."""
from __future__ import annotations

from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.contracts._shared import ContractError
from quantbt.core.order_execution import FEEDBACK_POLICIES
from tests.contracts.test_oma_minute_resolution import bundle
from tests.q12116 import test_hedge_bar1m as hedge
from tests.q12116.test_hedge_bar1m_risk_touch import (
    RECHECK,
    TOUCH,
    _assert_matched,
    _case,
    _run_with_checkpoint,
)

SEED = 20261463
_TIME_FIELDS = (
    "event_ns",
    "effective_from_ns",
    "effective_to_ns",
    "known_ns",
    "available_ns",
    "received_ns",
)


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _points_1ns(market, *, kind: str, edge: str, delta_ns: int, next_mark: str = "100"):
    active = market.active_maintenance
    points = active.point_risk
    origin = int(points.clock_origin_ns)
    touch_abs = origin + int(TOUCH)
    shift = (-4 * hedge.SECOND + delta_ns) if edge == "effective_to" else (-10 * hedge.SECOND)
    groups = {}
    mutated_rows = []
    for row in points.source.rows:
        group = groups.setdefault(row.kind, [])
        values = row.to_dict()
        idx = len(group)
        for field in _TIME_FIELDS:
            values[field] += shift
        if idx == 1:
            if row.kind == "mark":
                values["payload"]["value"] = next_mark
            if edge == "effective_to":
                if row.kind == kind:
                    values["available_ns"] = touch_abs + 5 * hedge.SECOND
                    values["received_ns"] = touch_abs + 5 * hedge.SECOND
                else:
                    values["known_ns"] = values["event_ns"]
                    values["available_ns"] = values["event_ns"]
                    values["received_ns"] = values["event_ns"]
            elif row.kind == kind:
                values["available_ns"] = touch_abs + delta_ns
                values["received_ns"] = touch_abs + delta_ns
        group.append(values)
        mutated_rows.append({
            "kind": row.kind,
            "idx": idx,
            "event_ns": values["event_ns"],
            "effective_from_ns": values["effective_from_ns"],
            "effective_to_ns": values["effective_to_ns"],
            "known_ns": values["known_ns"],
            "available_ns": values["available_ns"],
            "received_ns": values["received_ns"],
            "value": values["payload"]["value"],
        })
    source = bundle("bar1m-touch-risk-points", tuple(groups.values()))
    points = replace(points, source=source, risk_interval=source.request.interval)
    return replace(market, active_maintenance=replace(active, point_risk=points)), origin, touch_abs, mutated_rows


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("kind", ["mark", "fx"])
@pytest.mark.parametrize("edge", ["effective_to", "available"])
@pytest.mark.parametrize("delta_ns", [-1, 0, 1], ids=["m1ns", "eq0ns", "p1ns"])
def test_ag463_h1a_true_1ns_touch_effective_to_and_available(
    request, feedback: str, kind: str, edge: str, delta_ns: int
):
    req, market, schedule = _case(earlier=False, delay_kind=None)
    market, origin, touch_abs, mutated = _points_1ns(market, kind=kind, edge=edge, delta_ns=delta_ns)
    result = _run_with_checkpoint(req, market, schedule, feedback)

    exp_valid = (delta_ns == 1) if edge == "effective_to" else (delta_ns == -1)
    if exp_valid and edge == "effective_to":
        _assert_matched(result, cash=1028)
        outcome = "matched_1028_owned101"
    elif exp_valid:
        # At available_ns = touch_abs - 1 ns, order 101 was placed earlier while stale
        # and canceled; refreshed order 102 fills 1 lot @ 112 alongside COVER (32)!
        assert [(r["order_id"], r["fill_price_ticks"], r["fill_delta_lots"]) for r in hedge.fills(result)] == [
            (hedge.ENTRY, 100, 10), (hedge.SHORT, 110, 6), (hedge.COVER, 112, 2), (102, 112, 1)
        ]
        wallet, = hedge._rows(result, "account.terminal_balances")
        assert (wallet["available"], wallet["reserved"], wallet["principal"]) == (1028, 0, 0)
        outcome = "matched_1028_owned102"
    else:
        ordinary, = [r for r in hedge.reports(result) if r["order_id"] == hedge.COVER and r["report_kind"] != 1]
        exp_reason = (
            "pending SELL risk repricing requires deficit-free baselines"
            if edge == "effective_to"
            else "order risk valuation/profile unavailable"
        )
        assert (ordinary["report_kind"], ordinary["reason"], ordinary["terminal_unfilled_count"], hedge._clock(ordinary)) == (
            7, exp_reason, 2, (hedge.C4, hedge.C4, hedge.C4 + 20)
        )
        assert all(r["order_id"] != hedge.COVER for r in hedge.fills(result))
        outcome = f"canceled_stale_{kind}"

    _record({
        "round": "AG463",
        "test_id": request.node.nodeid,
        "kind": "new",
        "tag": "ENGINE",
        "seed": SEED,
        "params": {"feedback": feedback, "kind": kind, "edge": edge, "delta_ns": delta_ns},
        "origin_ns": origin,
        "touch_abs_ns": touch_abs,
        "mutated_rows": mutated,
        "outcome": outcome,
    })


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("next_mark", ["40", "160"])
def test_ag463_h1b_future_mark_cannot_leak_across_1ns_boundary(
    request, feedback: str, next_mark: str
):
    req, market, schedule = _case(earlier=False, delay_kind=None)
    market, origin, touch_abs, mutated = _points_1ns(
        market, kind="mark", edge="effective_to", delta_ns=1, next_mark=next_mark
    )
    result = _run_with_checkpoint(req, market, schedule, feedback)
    _assert_matched(result, cash=1028)
    _record({
        "round": "AG463",
        "test_id": request.node.nodeid,
        "kind": "new",
        "tag": "ENGINE",
        "seed": SEED,
        "params": {"feedback": feedback, "next_mark": next_mark},
        "origin_ns": origin,
        "touch_abs_ns": touch_abs,
        "mutated_rows": mutated,
        "outcome": "matched_1028",
    })


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_ag463_h2_reg_touch_precedes_maintenance_recheck(request, feedback: str):
    req, market, schedule = _case(earlier=True, recheck=True)
    result = _run_with_checkpoint(req, market, schedule, feedback)
    assert [(r["order_id"], r["fill_price_ticks"], r["fill_delta_lots"]) for r in hedge.fills(result)] == [
        (hedge.ENTRY, 100, 10), (hedge.SHORT, 110, 6), (hedge.COVER, 112, 2),
    ]
    assert all(r["order_id"] != RECHECK for r in hedge.reports(result))
    _record({
        "round": "AG463", "test_id": request.node.nodeid, "kind": "regression",
        "tag": "ENGINE", "seed": SEED, "params": {"feedback": feedback},
    })


@pytest.mark.parametrize("bad_kind", ["available_before_known", "empty_effective_interval", "non_minute_risk_grid"])
def test_ag463_h3_malformed_point_clock_guard(request, bad_kind: str):
    req, market, schedule = _case(earlier=False, delay_kind=None)
    points = market.active_maintenance.point_risk
    groups = {}
    for row in points.source.rows:
        group = groups.setdefault(row.kind, [])
        values = row.to_dict()
        if row.kind == "mark":
            if bad_kind == "available_before_known" and len(group) == 0:
                values["available_ns"] = values["known_ns"] - 1
            elif bad_kind == "empty_effective_interval" and len(group) == 0:
                values["effective_to_ns"] = values["effective_from_ns"]
            elif bad_kind == "non_minute_risk_grid" and len(group) == 1:
                values["effective_to_ns"] += 1
        group.append(values)
    with pytest.raises((ContractError, ValueError)) as exc:
        source = bundle("bar1m-touch-risk-points", tuple(groups.values()))
        new_points = replace(points, source=source, risk_interval=source.request.interval)
        new_market = replace(market, active_maintenance=replace(market.active_maintenance, point_risk=new_points))
        _run_with_checkpoint(req, new_market, schedule, FEEDBACK_POLICIES[0])
    _record({
        "round": "AG463", "test_id": request.node.nodeid, "kind": "new", "tag": "GUARD",
        "seed": SEED, "params": {"bad_kind": bad_kind},
        "got_error": f"{type(exc.value).__name__}: {exc.value}",
    })
