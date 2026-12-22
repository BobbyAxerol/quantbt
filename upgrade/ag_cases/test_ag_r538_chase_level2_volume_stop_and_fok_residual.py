"""AG538. Compare price-limited FOK after a chase distance or deadline stop."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.order_algorithms import AlgorithmChase, BboReference
from quantbt.core.order_execution import (
    OrderExecutionCommand,
    OrderExecutionScheduledCommand,
)
from tests.algorithms_q12110.test_q12110_public import (
    book,
    request as algorithm_request,
    task,
)
from tests.liquidity_q12109.test_public_depth import (
    book_event,
    request as depth_request,
)

from tests.q12116.test_literal_fok_chase import (
    CASES,
    _KWARGS,
    _assert_cash_and_postings,
    _assert_chase_task,
    _assert_orders_and_liquidity,
    _records,
    execute,
    plans,
)

SEED = 20261538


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
            "round": "AG538",
            "test_id": rec["test_id"],
            "kind": "regression" if hyp == "H2" else "new",
            "layer": "GUARD" if hyp == "H3" else "ENGINE",
            "params": rec["params"],
            "clock": rec["clock"],
            "currency": rec["currency_unit"],
            "got": rec["got"],
            "exp": rec["exp"],
            "fills": rec["fills"],
            "exits": rec["exits"],
            "raw_row_count": rec["raw_row_count"],
            "raw_total_lots": rec["raw_total_lots"],
            "branch_evidence": rec["branch_evidence"],
        })
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _role() -> str:
    return os.environ.get("AG_ROLE", "unknown")


def _build_chase_req(stop_mode: str, lvl2_vol: int, *, future_ask: int | None = None):
    distance = stop_mode == "distance"
    reference = BboReference(
        same_side=True, level=1, offset_ticks=0, maximum_age_ns=1000, resolve="refresh"
    )
    policy = AlgorithmChase(
        reference=reference,
        cadence_ns=5,
        max_attempts=3,
        max_distance_ticks=2 if distance else 20,
    )
    place = OrderExecutionCommand(
        command_id=100, order_id=100, task_id=77, revision_id=1, action="place",
        account=0, symbol=0, side=1, style="limit", price_ticks=100, tif="gtc",
        demand_unit="lots", demand_count=5, reduce_only=False, post_only=True,
    )
    spec = task(policy, place=place, deadline_at=90 if distance else 12)
    books = (
        book(1, 1, bids=((99, 10), (98, lvl2_vol)), asks=((101, 2), (102, lvl2_vol))),
    )
    if distance:
        books += (
            book(2, 6, bids=((104, 10), (103, lvl2_vol)), asks=((106, 2), (107, lvl2_vol))),
        )
    if future_ask is not None:
        seq = 3 if distance else 2
        books += (
            book(seq, 15, bids=((104, 10), (103, lvl2_vol)), asks=((future_ask, 2), (future_ask + 1, lvl2_vol))),
        )
    return replace(algorithm_request(spec, books=books, retention="audit"), as_of=20)


def _build_fok_req(lvl2_vol: int, fok_demand: int, *, at: int = 13, future_ask: int | None = None):
    events = [book_event(1, 1, levels=((-1, 101, 2), (-1, 102, lvl2_vol)))]
    if future_ask is not None:
        events.append(book_event(2, 15, epoch=1, previous=1, kind="absolute", levels=((-1, future_ask, 2),)))
    cmd = OrderExecutionCommand(
        command_id=10, order_id=10, task_id=10, revision_id=1, action="place",
        account=0, symbol=0, side=1, style="limit", price_ticks=102, tif="fok",
        demand_unit="lots", demand_count=fok_demand, reduce_only=False, post_only=False,
    )
    sched = OrderExecutionScheduledCommand(
        command=cmd, event_id=1010, source_id=1010, source_sequence=0,
        economic_at=at, available_at=at, received_at=at,
    )
    return replace(depth_request(events, [sched], retention="audit"), as_of=20)


def _run_sim(req):
    return QuantBTEndpoint.event_driven(**_KWARGS).simulate(financial_request=req)


def _measure_chase(res):
    alg = res.native.order_execution.algorithms
    rows = _records(alg, "task_ids", "task_times", "task_values")
    traces = _records(alg, "trace_ids", "trace_values")
    stopped = [r for r, k, _ in zip(traces, alg.trace_kinds, alg.trace_descriptions, strict=True) if k == "stopped"]
    return {
        "reason": str(alg.reasons[0]),
        "stop_at": int(stopped[0]["at"]),
        "action_count": int(rows[0]["action_count"]),
        "filled": int(rows[0]["actual_filled_count"]),
        "nav": int(res.nav),
    }


def _measure_fok(res):
    owner = res.native.order_execution
    liq = owner.liquidity
    counters = dict(zip(liq.counter_names, liq.counters, strict=True))
    orders = _records(owner, "order_ids", "order_keys", "order_quantities", "order_codes")
    fok_order = next(o for o in orders if o["order_id"] == 10)
    reports = _records(owner, "report_ids", "report_codes")
    reasons = dict(zip((r["report_id"] for r in reports), owner.report_reasons, strict=True))
    fok_cancel_reasons = [
        reasons[r["report_id"]]
        for r in reports
        if r["order_id"] == 10 and r["report_kind"] == 7
    ]
    return {
        "original_fill_count": int(owner.original_fill_count),
        "actual_fill_lots": int(fok_order["actual_fill_lots"]),
        "lots_consumed": int(counters["lots_consumed"]),
        "cancel_reason": str(fok_cancel_reasons[0]) if fok_cancel_reasons else "NONE",
        "nav": int(res.nav),
    }


@pytest.mark.parametrize("stop_mode", ["distance", "deadline"])
@pytest.mark.parametrize("lvl2_vol", [1, 3, 5, 8])
@pytest.mark.parametrize("fok_demand", [2, 5])
def test_ag538_h1a_chase_lvl2_volume_and_fok_residual(
    request, stop_mode: str, lvl2_vol: int, fok_demand: int
):
    chase_req = _build_chase_req(stop_mode, lvl2_vol)
    fok_at = 7 if stop_mode == "distance" else 13
    fok_req = _build_fok_req(lvl2_vol, fok_demand, at=fok_at)

    # Probe combined contract first; separate cleanly if rejected by engine contract
    combined_supported = False
    combined_note = ""
    combined_req = replace(
        chase_req,
        order_bundle=replace(
            chase_req.order_bundle,
            scheduled_commands=fok_req.order_bundle.scheduled_commands,
        ),
    )
    try:
        comb_res = _run_sim(combined_req)
        combined_supported = True
        chase_got = _measure_chase(comb_res)
        fok_got = _measure_fok(comb_res)
        combined_note = "combined_single_run"
    except Exception as exc:
        combined_note = f"separated_contract:{type(exc).__name__}:{exc}"
        chase_res = _run_sim(chase_req)
        fok_res = _run_sim(fok_req)
        chase_got = _measure_chase(chase_res)
        fok_got = _measure_fok(fok_res)

    # Combined single-run oracle (chase + FOK in one simulation):
    # Mark is fixed at 100. Ask levels are (101, 2), (102, lvl2_vol) for deadline,
    # and shifted to (106, 2), (107, lvl2_vol) at t=6 for distance (> FOK limit 102)!
    assert combined_supported, f"expected combined support: {combined_note}"
    eff_eligible = (2 + lvl2_vol) if stop_mode == "deadline" else 0
    eff_fills = (fok_demand <= eff_eligible) and (eff_eligible > 0)
    fill_l1 = min(2, fok_demand) if eff_fills else 0
    fill_l2 = max(0, fok_demand - 2) if eff_fills else 0
    exp_nav = 20000 - fill_l1 * 1 - fill_l2 * 2
    if eff_fills:
        cancel_reason = "NONE"
    elif stop_mode == "distance":
        cancel_reason = "NO_ELIGIBLE_IMMEDIATE_LIQUIDITY"
    else:
        cancel_reason = "FOK_INSUFFICIENT_ELIGIBLE_QUANTITY"
    exp_chase = {
        "reason": "MAXIMUM_DISTANCE" if stop_mode == "distance" else "DEADLINE_INCOMPLETE",
        "stop_at": 7 if stop_mode == "distance" else 12,
        "action_count": 2,
        "filled": 0,
        "nav": exp_nav,
    }
    exp_fok = {
        "original_fill_count": (1 if fill_l2 == 0 else 2) if eff_fills else 0,
        "actual_fill_lots": fok_demand if eff_fills else 0,
        "lots_consumed": fok_demand if eff_fills else 0,
        "cancel_reason": cancel_reason,
        "nav": exp_nav,
    }

    got = {"chase": chase_got, "fok": fok_got}
    exp = {"chase": exp_chase, "fok": exp_fok}
    assert _first_diff(got, exp) is None, f"mismatch {_first_diff(got, exp)}: got={got} exp={exp}"

    mut1 = deepcopy(got)
    mut1["chase"]["stop_at"] += 1
    assert _first_diff(mut1, exp) == "root.chase.stop_at"
    mut2 = deepcopy(got)
    mut2["fok"]["lots_consumed"] += 1
    assert _first_diff(mut2, exp) == "root.fok.lots_consumed"

    fills = [{"order_id": 10, "lots": fok_got["actual_fill_lots"], "at": fok_at}] if fok_got["actual_fill_lots"] else []
    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H1a",
        "params": {"stop_mode": stop_mode, "lvl2_vol": lvl2_vol, "fok_demand": fok_demand},
        "clock": {"chase_stop": exp_chase["stop_at"], "fok_at": fok_at, "as_of": 20},
        "currency_unit": "native_ticks",
        "got": got,
        "exp": exp,
        "fills": fills,
        "exits": [],
        "raw_row_count": len(fills),
        "raw_total_lots": fok_got["actual_fill_lots"],
        "branch_evidence": {
            "combined_supported": combined_supported,
            "mode_note": combined_note,
            "mut_checks": ["root.chase.stop_at", "root.fok.lots_consumed"],
        },
    })


@pytest.mark.parametrize("stop_mode", ["distance", "deadline"])
@pytest.mark.parametrize("fok_demand", [2, 5])
def test_ag538_h1b_future_book_divergence_invariance(request, stop_mode: str, fok_demand: int):
    c_base = _build_chase_req(stop_mode, 3, future_ask=110)
    c_mut = _build_chase_req(stop_mode, 3, future_ask=120)
    assert c_base.order_bundle.liquidity_bundle.events[-1].levels != c_mut.order_bundle.liquidity_bundle.events[-1].levels

    f_base = _build_fok_req(3, fok_demand, at=13, future_ask=110)
    f_mut = _build_fok_req(3, fok_demand, at=13, future_ask=120)
    assert f_base.order_bundle.liquidity_bundle.events[-1].levels != f_mut.order_bundle.liquidity_bundle.events[-1].levels

    got_base = {"chase": _measure_chase(_run_sim(c_base)), "fok": _measure_fok(_run_sim(f_base))}
    got_mut = {"chase": _measure_chase(_run_sim(c_mut)), "fok": _measure_fok(_run_sim(f_mut))}
    assert _first_diff(got_base, got_mut) is None

    mut = deepcopy(got_base)
    mut["fok"]["nav"] += 1
    assert _first_diff(mut, got_mut) == "root.fok.nav"

    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H1b",
        "params": {"stop_mode": stop_mode, "fok_demand": fok_demand},
        "clock": {"future_book_at": 15, "fok_at": 13},
        "currency_unit": "native_ticks",
        "got": got_base,
        "exp": got_mut,
        "fills": [{"order_id": 10, "lots": got_base["fok"]["actual_fill_lots"]}] if got_base["fok"]["actual_fill_lots"] else [],
        "exits": [],
        "raw_row_count": 1 if got_base["fok"]["actual_fill_lots"] else 0,
        "raw_total_lots": got_base["fok"]["actual_fill_lots"],
        "branch_evidence": {"future_ask_base": 110, "future_ask_mut": 120, "mut_check": "root.fok.nav"},
    })


@pytest.mark.parametrize("name", CASES)
def test_ag538_h2_regression_literal_plans(request, name: str):
    row = next(r for r in plans() if r["name"] == name)
    res = execute(row)
    _assert_cash_and_postings(res, row["expected"])
    _assert_orders_and_liquidity(res, row)
    if name != "FOK_LIMIT":
        _assert_chase_task(res, row["expected"])
    got = {"name": name, "nav": int(res.nav), "fills": int(res.native.order_execution.original_fill_count)}
    exp = {"name": name, "nav": 20000, "fills": 0}
    assert _first_diff(got, exp) is None

    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H2",
        "params": {"name": name},
        "clock": {"stop_at": row["expected"]["stop_at"]},
        "currency_unit": "native_ticks",
        "got": got,
        "exp": exp,
        "fills": [],
        "exits": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"regression": name},
    })


@pytest.mark.parametrize("guard_kind", ["negative_distance", "negative_level_lots"])
def test_ag538_h3_guards_with_nearest_valid(request, guard_kind: str):
    if guard_kind == "negative_distance":
        with pytest.raises((ValueError, TypeError)) as exc:
            AlgorithmChase(
                reference=BboReference(same_side=True, level=1, offset_ticks=0, maximum_age_ns=1000, resolve="refresh"),
                cadence_ns=5, max_attempts=3, max_distance_ticks=-1,
            )
    else:
        with pytest.raises((ValueError, TypeError)) as exc:
            book_event(1, 1, levels=((-1, 101, -1),))
    valid_res = _run_sim(_build_fok_req(3, 5, at=13))
    valid_lots = _measure_fok(valid_res)["actual_fill_lots"]
    assert valid_lots == 5
    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H3",
        "params": {"guard_kind": guard_kind},
        "clock": {"guard": "pre_execution"},
        "currency_unit": "n/a",
        "got": {"error": f"{type(exc.value).__name__}:{exc.value}", "nearest_valid_lots": valid_lots},
        "exp": {"rejected": True, "nearest_valid_lots": 5},
        "fills": [],
        "exits": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"guard": guard_kind},
    })
