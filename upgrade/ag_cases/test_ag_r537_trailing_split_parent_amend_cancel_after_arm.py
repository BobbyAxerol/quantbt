"""AG537. Verify partial parent cancellation and trailing exit quantity through recovery."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.core.carry import CarryBundle
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_algorithms import TrailingDistance
from quantbt.core.order_execution import (
    OrderExecutionCommand,
    OrderExecutionScheduledCommand,
)
from tests.algorithms_q12110.test_q12110_public import observation, reports

from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_order_funding_collisions import _quote, restart, trial

SEED = 20261537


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
            "round": "AG537",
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


def _build_fixture(
    side: int,
    clip: int,
    parent_action: str,
    end: int,
    *,
    cancel_at: int = 4,
    future_obs_offset: int | None = None,
):
    def px(offset: int) -> int:
        return 100 + side * offset

    f = trial().financial
    b = f.order_bundle
    bundle = b.algorithm_bundle
    (spec,) = bundle.tasks
    spec = replace(spec, template=replace(spec.template, side=side))

    points = ((5, 14), (8, 9), (10, 20), (12, 8))
    if future_obs_offset is not None:
        points = (*points, (15, future_obs_offset))
    obs = tuple(
        observation(i, t, px(d)) for i, (t, d) in enumerate(points, 1) if t <= end
    )
    quotes = (
        _quote(11, 4, side, clip, 100),
        _quote(12, 7, side, 5 - clip, px(2)),
        _quote(13, 9, -side, 1, px(8)),
        _quote(14, 13, -side, 5, px(19)),
    )
    cmds = ()
    if cancel_at <= end:
        if parent_action == "cancel_remainder":
            cmd = OrderExecutionCommand(command_id=9001, action="cancel", order_id=100)
        else:
            cmd = OrderExecutionCommand(
                command_id=9001, action="amend", order_id=100, revision_id=2,
                demand_unit="lots", demand_count=clip + 1,
            )
        cmds = (OrderExecutionScheduledCommand(
            command=cmd, event_id=9001, source_id=9001, source_sequence=0,
            economic_at=cancel_at, available_at=cancel_at, received_at=cancel_at,
        ),)

    orders = replace(
        b,
        algorithm_bundle=replace(bundle, tasks=(spec,), observations=obs),
        opportunities=tuple(q for q in quotes if q.available_at <= end),
        scheduled_commands=cmds,
    )
    risk = replace(f.risk_request, frame=replace(f.risk_request.frame, as_of=end))
    return FinancialExecutionRequestV1(
        financial=replace(
            f,
            order_bundle=orders,
            as_of=end,
            risk_request=risk,
            carry_bundle=CarryBundle(()),
        )
    )


def _measure(res):
    reps = reports(res)
    enums = {name: dict(vals) for name, vals in res.native.order_execution.enum_schema}
    rk_map = enums["report_kind"]
    fills = [
        {
            "order_id": int(r["order_id"]),
            "economic_at": int(r["economic_at"]),
            "received_at": int(r["received_at"]),
            "lots": int(r["fill_delta_lots"]),
            "price_ticks": int(r["fill_price_ticks"]),
        }
        for r in reps
        if r["fill_delta_lots"]
    ]
    exit_ids = sorted({r["order_id"] for r in fills if r["order_id"] != 100})
    exits = [dict(r) for r in fills if r["order_id"] != 100]
    ack_clocks = [
        {
            "order_id": int(r["order_id"]),
            "report_kind": str(rk_map[int(r["report_kind"])]),
            "economic_at": int(r["economic_at"]),
            "received_at": int(r["received_at"]),
        }
        for r in reps
        if r["order_id"] == 100 and str(rk_map[int(r["report_kind"])]) in ("Canceled", "Replaced", "Amended", "Rejected")
    ]
    return {
        "raw_row_count": len(fills),
        "raw_total_lots": sum(r["lots"] for r in fills),
        "exit_order_ids": exit_ids,
        "exit_total_lots": sum(r["lots"] for r in exits),
        "nav": int(res.nav),
        "fills": fills,
        "exits": exits,
        "ack_clocks": ack_clocks,
    }


def _oracle(side: int, clip: int, parent_action: str, profile, cancel_at: int = 4):
    def px(offset: int) -> int:
        return 100 + side * offset

    can_lat = int(profile.cancel_latency_ns)
    fb_lat = int(profile.feedback_latency_ns)
    ack_econ = cancel_at + can_lat
    ack_recv = ack_econ + fb_lat
    # quote_2 arrives at t=7: cancel wins iff ack_econ < 7!
    cancel_won = ack_econ < 7
    second_entry = (0 if cancel_won else 5 - clip) if parent_action == "cancel_remainder" else 1
    total_entry = clip + second_entry
    ack_clocks = [{"order_id": 100, "report_kind": "Canceled", "economic_at": ack_econ, "received_at": ack_recv}]
    fills = [{"order_id": 100, "economic_at": 4, "received_at": 4 + fb_lat, "lots": clip, "price_ticks": 100}]
    if second_entry:
        fills.append({"order_id": 100, "economic_at": 7, "received_at": 7 + fb_lat, "lots": second_entry, "price_ticks": px(2)})
    exit_first = min(1, total_entry)
    exit_second = total_entry - exit_first
    fills.append({"order_id": 101, "economic_at": 9, "received_at": 9 + fb_lat, "lots": exit_first, "price_ticks": px(8)})
    if exit_second:
        fills.append({"order_id": 101, "economic_at": 13, "received_at": 13 + fb_lat, "lots": exit_second, "price_ticks": px(19)})
    exits = [dict(r) for r in fills if r["order_id"] == 101]
    entry_cost = clip * 100 + second_entry * px(2)
    exit_val = exit_first * px(8) + exit_second * px(19)
    pnl = side * (exit_val - entry_cost)
    nav = 20000 + pnl
    return {
        "raw_row_count": len(fills),
        "raw_total_lots": sum(r["lots"] for r in fills),
        "exit_order_ids": [101],
        "exit_total_lots": total_entry,
        "nav": int(nav),
        "fills": fills,
        "exits": exits,
        "ack_clocks": ack_clocks,
    }


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("clip", [1, 2, 3, 4])
@pytest.mark.parametrize("cancel_at", [4, 6])
def test_ag537_h1a_parent_cancel_after_arm_keeps_one_exit(
    request, side: int, clip: int, cancel_at: int
):
    parent_action = "cancel_remainder"
    cut = 9
    full = _build_fixture(side, clip, parent_action, 100, cancel_at=cancel_at)
    direct = _simulate(full)
    cold = restart(_build_fixture(side, clip, parent_action, cut, cancel_at=cancel_at), full)
    assert reports(cold) == reports(direct)

    got = _measure(direct)
    exp = _oracle(side, clip, parent_action, full.financial.order_bundle.profile, cancel_at=cancel_at)
    assert _first_diff(got, exp) is None, f"mismatch {_first_diff(got, exp)}: got={got} exp={exp}"
    assert got["exit_order_ids"] == [101]
    assert got["exit_total_lots"] == (clip if cancel_at == 4 else 5)
    assert got["ack_clocks"] == exp["ack_clocks"]

    mut1 = deepcopy(got)
    mut1["fills"][0]["lots"] += 1
    assert _first_diff(mut1, exp) == "root.fills[0].lots"
    mut2 = deepcopy(got)
    mut2["exits"][0]["price_ticks"] += 1
    assert _first_diff(mut2, exp) == "root.exits[0].price_ticks"

    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H1a",
        "params": {"side": side, "clip": clip, "cancel_at": cancel_at, "parent_action": parent_action, "cut": cut},
        "clock": {"clip1": 4, "arm": 5, "cmd": cancel_at, "ack_econ": cancel_at + 2, "clip2": 7, "exit1": 9, "recover": 10, "recross": 12, "exit2": 13, "cut": cut},
        "currency_unit": "native_ticks",
        "got": got,
        "exp": exp,
        "fills": got["fills"],
        "exits": got["exits"],
        "raw_row_count": got["raw_row_count"],
        "raw_total_lots": got["raw_total_lots"],
        "branch_evidence": {
            "cold_matches_direct": True,
            "cancel_won": cancel_at == 4,
            "ack_clocks": got["ack_clocks"],
            "mut_checks": ["root.fills[0].lots", "root.exits[0].price_ticks"],
        },
    })


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("clip", [1, 3])
def test_ag537_h1b_future_observation_divergence_invariance(request, side: int, clip: int):
    parent_action = "cancel_remainder"
    f_base = _build_fixture(side, clip, parent_action, 100, future_obs_offset=5)
    f_mut = _build_fixture(side, clip, parent_action, 100, future_obs_offset=30)
    obs_base = f_base.financial.order_bundle.algorithm_bundle.observations
    obs_mut = f_mut.financial.order_bundle.algorithm_bundle.observations
    assert obs_base[-1].price_ticks != obs_mut[-1].price_ticks

    r_base = _simulate(f_base)
    r_mut = _simulate(f_mut)
    got_base = _measure(r_base)
    got_mut = _measure(r_mut)
    assert _first_diff(got_base, got_mut) is None

    exp = _oracle(side, clip, parent_action, f_base.financial.order_bundle.profile)
    mut = deepcopy(got_base)
    mut["nav"] += 1
    assert _first_diff(mut, exp) == "root.nav"

    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H1b",
        "params": {"side": side, "clip": clip, "parent_action": parent_action},
        "clock": {"future_obs_at": 15, "terminal_exit": 13},
        "currency_unit": "native_ticks",
        "got": got_base,
        "exp": exp,
        "fills": got_base["fills"],
        "exits": got_base["exits"],
        "raw_row_count": got_base["raw_row_count"],
        "raw_total_lots": got_base["raw_total_lots"],
        "branch_evidence": {
            "future_obs_base": int(obs_base[-1].price_ticks),
            "future_obs_mut": int(obs_mut[-1].price_ticks),
            "mut_check": "root.nav",
        },
    })


@pytest.mark.parametrize("side", [-1, 1])
def test_ag537_h2_regression_unamended_split_parent(request, side: int):
    def px(offset):
        return 100 + side * offset

    def fixture(end):
        f = trial().financial
        b = f.order_bundle
        bundle = b.algorithm_bundle
        (spec,) = bundle.tasks
        spec = replace(spec, template=replace(spec.template, side=side))
        points = ((6, 2), (7, 14), (8, 10), (10, 9), (12, 20))
        obs = tuple(observation(i, t, px(d)) for i, (t, d) in enumerate(points, 1) if t <= end)
        quotes = (
            _quote(11, 4, side, 1, 100),
            _quote(12, 5, side, 4, px(2)),
            _quote(13, 9, -side, 5, px(10)),
            _quote(14, 11, -side, 4, px(8)),
            _quote(15, 13, -side, 5, px(19)),
        )
        orders = replace(
            b,
            algorithm_bundle=replace(bundle, tasks=(spec,), observations=obs),
            opportunities=tuple(q for q in quotes if q.available_at <= end),
        )
        risk = replace(f.risk_request, frame=replace(f.risk_request.frame, as_of=end))
        return FinancialExecutionRequestV1(
            financial=replace(f, order_bundle=orders, as_of=end, risk_request=risk, carry_bundle=CarryBundle(()))
        )

    full = fixture(100)
    direct = _simulate(full)
    cold = restart(fixture(9), full)
    assert reports(cold) == reports(direct)
    got_fills = [
        (r["economic_at"], r["fill_delta_lots"], r["fill_price_ticks"])
        for r in reports(direct) if r["fill_delta_lots"]
    ]
    exp_fills = [(4, 1, 100), (5, 4, px(2)), (11, 4, px(8)), (13, 1, px(19))]
    assert _first_diff(got_fills, exp_fills) is None
    assert int(direct.nav) == 20043

    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H2",
        "params": {"side": side, "clip": 1, "cut": 9},
        "clock": {"cut": 9, "exit2": 13},
        "currency_unit": "native_ticks",
        "got": {"fills": [list(x) for x in got_fills], "nav": int(direct.nav)},
        "exp": {"fills": [list(x) for x in exp_fills], "nav": 20043},
        "fills": [{"at": a, "lots": b, "px": c} for a, b, c in got_fills],
        "exits": [{"at": a, "lots": b, "px": c} for a, b, c in got_fills[2:]],
        "raw_row_count": len(got_fills),
        "raw_total_lots": sum(b for _, b, _ in got_fills),
        "branch_evidence": {"regression": "test_split_trailing_parent_keeps_one_exit_after_price_recovery"},
    })


@pytest.mark.parametrize("bad_kind", ["external_parent_amend", "zero_distance", "zero_obs_price"])
def test_ag537_h3_guards_with_nearest_valid(request, bad_kind: str):
    if bad_kind == "external_parent_amend":
        with pytest.raises(ValueError, match="external algorithm child amendment unsupported") as exc:
            _build_fixture(1, 1, "amend_shrink_to_clip_plus_1", 100)
    elif bad_kind == "zero_distance":
        with pytest.raises((ValueError,)) as exc:
            TrailingDistance(kind="ticks", value=0)
    else:
        with pytest.raises((ValueError,)) as exc:
            observation(1, 5, 0)
    valid = _simulate(_build_fixture(1, 1, "cancel_remainder", 100))
    valid_nav = int(valid.nav)
    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H3",
        "params": {"bad_kind": bad_kind},
        "clock": {"guard": "pre_execution"},
        "currency_unit": "n/a",
        "got": {"error": f"{type(exc.value).__name__}:{exc.value}", "nearest_valid_nav": valid_nav},
        "exp": {"rejected": True},
        "fills": [],
        "exits": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"guard": bad_kind},
    })
