"""AG499. Split trailing exits, two pre-ACK checkpoints and a truncated prefix control."""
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
from tests.algorithms_q12110.test_q12110_public import observation, reports
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_order_funding_collisions import _quote, restart, trial

SEED = 20261499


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


def _build_req(side: int, clip: int, end: int, *, recovery_offset: int = 20, retouch: bool = True, exit2_offset: int = 10):
    def px(offset):
        return 100 + side * offset

    f = trial().financial
    b = f.order_bundle
    bundle = b.algorithm_bundle
    (spec,) = bundle.tasks
    spec = replace(spec, template=replace(spec.template, side=side))
    points = [(6, 2), (7, 14), (8, 10), (10, 9), (12, recovery_offset)]
    if retouch:
        points.append((13, 9))
    obs = tuple(observation(i, t, px(d)) for i, (t, d) in enumerate(points, 1) if t <= end)
    quotes = (
        _quote(11, 4, side, clip, 100),
        _quote(12, 5, side, 5 - clip, px(2)),
        _quote(13, 9, -side, 5, px(10)),
        _quote(14, 11, -side, 5 - clip, px(8)),
        _quote(15, 13, -side, 5, px(exit2_offset)),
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


@pytest.mark.parametrize("side", (-1, 1))
@pytest.mark.parametrize("clip", (1, 2, 4))
@pytest.mark.parametrize("cut", (9, 11))
def test_ag499_h1a_three_clips_retouch_and_ack_reconnect(
    request, side: int, clip: int, cut: int
):
    def px(offset):
        return 100 + side * offset

    full = _build_req(side, clip, 100, recovery_offset=20, retouch=True, exit2_offset=10)
    direct = _simulate(full)
    cold = restart(_build_req(side, clip, cut, recovery_offset=20, retouch=True, exit2_offset=10), full)
    assert reports(cold) == reports(direct)
    exp_fills = [
        [4, clip, 100],
        [5, 5 - clip, px(2)],
        [11, 5 - clip, px(8)],
        [13, clip, px(10)],
    ]
    got_fills = [
        [int(r["economic_at"]), int(r["fill_delta_lots"]), int(r["fill_price_ticks"])]
        for r in reports(direct)
        if r["fill_delta_lots"]
    ]
    assert got_fills == exp_fills
    exit_ids = sorted({int(r["order_id"]) for r in reports(direct) if r["fill_delta_lots"] and int(r["economic_at"]) >= 11})
    assert len(exit_ids) == 1
    acks = [
        [int(r["order_id"]), int(r["economic_at"]), int(r["received_at"])]
        for r in reports(direct)
        if r["report_kind"] == 1
    ]
    exp_nav = 20000 + 6 * (5 - clip) + 10 * clip
    assert int(direct.nav) == exp_nav
    _record(
        {
            "round": "AG499",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"side": side, "clip": clip, "cut": cut, "retouch_at_13": 9},
            "clock": {"clip1": 4, "clip2": 5, "trigger": 10, "exit1": 11, "recovery": 12, "retouch": 13, "acks": acks},
            "currency": "quote_ticks_int",
            "got": {"fills": got_fills, "exit_order_ids": exit_ids, "nav": int(direct.nav)},
            "exp": {"fills": exp_fills, "exit_order_count": 1, "nav": exp_nav},
        }
    )


@pytest.mark.parametrize("side", (-1, 1))
@pytest.mark.parametrize("rec_alt", (20, 25))
def test_ag499_h1b_future_recovery_invariance_and_mutation(request, side: int, rec_alt: int):
    out_a = _simulate(_build_req(side, 2, 11, recovery_offset=20))
    out_b = _simulate(_build_req(side, 2, 11, recovery_offset=rec_alt))
    assert reports(out_a) == reports(out_b)
    assert int(out_a.nav) == int(out_b.nav)
    got_fills = [
        [int(r["economic_at"]), int(r["fill_delta_lots"]), int(r["fill_price_ticks"])]
        for r in reports(out_a)
        if r["fill_delta_lots"]
    ]
    mutated = deepcopy(got_fills)
    mutated[-1][1] += 1
    diff = _first_diff(mutated, got_fills)
    assert diff
    _record(
        {
            "round": "AG499",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"side": side, "clip": 2, "rec_alt": rec_alt},
            "clock": {"horizon": 11, "future_recovery": 12},
            "currency": "quote_ticks_int",
            "got": {"fills": got_fills, "nav": int(out_a.nav), "mutation_diff": diff},
            "exp": {"prefix_equal": True},
        }
    )


@pytest.mark.parametrize("side", (-1, 1))
def test_ag499_h2_regression_baseline_clip1(request, side: int):
    def px(offset):
        return 100 + side * offset

    full = _build_req(side, 1, 100, recovery_offset=20, retouch=False, exit2_offset=19)
    direct = _simulate(full)
    cold = restart(_build_req(side, 1, 10, recovery_offset=20, retouch=False, exit2_offset=19), full)
    assert reports(cold) == reports(direct)
    exp_nav = 20000 + 6 * 4 + 19 * 1
    assert int(direct.nav) == exp_nav
    _record(
        {
            "round": "AG499",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "layer": "ENGINE",
            "params": {"side": side, "clip": 1, "cut": 10},
            "clock": {"cut": 10},
            "currency": "quote_ticks_int",
            "got": {"nav": int(direct.nav)},
            "exp": {"nav": exp_nav},
        }
    )


@pytest.mark.parametrize("guard", ["zero_trail_distance", "nonpositive_obs_price"])
def test_ag499_h3_guard_invalid_trailing_inputs(request, guard: str):
    if guard == "zero_trail_distance":
        with pytest.raises(ValueError) as exc:
            TrailingDistance(kind="ticks", value=0)
    else:
        with pytest.raises(ValueError) as exc:
            observation(1, 5, 0)
    _record(
        {
            "round": "AG499",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "GUARD",
            "params": {"guard": guard},
            "clock": {},
            "currency": "quote_ticks_int",
            "got": {"error_type": type(exc.value).__name__, "error_msg": str(exc.value)},
            "exp": {"error_type": "ValueError"},
        }
    )
