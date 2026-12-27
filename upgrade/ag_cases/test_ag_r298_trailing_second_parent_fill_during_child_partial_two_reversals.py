"""AG298 independent audit: Trailing stop whose limit parent order receives its
SECOND fill (`3` lots at varying price `px(-p2)` for `p2 in (0, 2, 4)`) while
stop-limit child #1 has JUST partially filled (`1` of `2` lots @ `px(4)`),
followed by two price reversals in either order before the remaining exit fills
at `px(15)`. Verify extreme, trigger, fees, child exit capacity (zero
over-close), NAV, and cold restore.

Hypotheses:
  - H1 [ENGINE] (new, 24 cases): side in (-1, 1), p2 in (0, 2, 4),
    charge in (0, 1), rev_order in (False, True).
    * Pure independent tape oracle for all 5 fills, fees, NAV, trailing trace
      (`extreme == px(10)`, `stop == px(5)`), and total exited lots == 5.
    * Non-crossing limit parent @ `100` + `stop_limit_offset_ticks=1` ensures
      child #1 fills partially @ `t=7` without triggering `STP_CANCEL_TAKER`.
    * Cold restart parity across cut=7 (after child #1 partial, before parent #2)
      and cut=8 (after parent #2) on representative cases.
    * Single-field mutations on copy of real `got` (`nav`, `total_exit_lots`)
      pinpoint cleanly.
  - H2 [ENGINE] (regression, 4 cases): `test_split_trailing_parent_keeps_one_exit_after_price_recovery`
    subset (side in (-1, 1), clip in (1, 4), cut=11).
  - H3 [GUARD] (new, 1 case): Nonpositive trailing stop (`distance=200` on
    price `100`) raises `ValueError("nonpositive stop")`.

Seed: 20261298.
Route: native `AlgorithmTrailing` via `trial()` (`WT=True` helpers only).
"""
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
from tests.q12116.test_literal_fok_chase import _records
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_order_depth_cash_path import fee
from tests.q12116.test_order_funding_collisions import _quote, restart, trial

SEED = 20261298


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=int) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in ("fills", "fees", "nav", "total_exit_lots", "extreme", "trigger"):
        if got[k] != exp[k]:
            return k
    return None


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("p2", [0, 2, 4])
@pytest.mark.parametrize("charge", [0, 1])
@pytest.mark.parametrize("rev_order", [False, True])
def test_ag298_h1_trailing_second_parent_fill_during_child_partial_two_reversals(
    request, side: int, p2: int, charge: int, rev_order: bool
):
    def px(offset: int) -> int:
        return 100 + side * offset

    def fixture(end: int):
        f = trial().financial
        b = f.order_bundle
        bundle = b.algorithm_bundle
        (spec,) = bundle.tasks
        spec = replace(
            spec,
            locus="client",
            policy=replace(spec.policy, stop_limit_offset_ticks=1),
            template=replace(spec.template, side=side, style="limit", price_ticks=100),
        )
        rev_pts = (16, 8, 22, 14) if not rev_order else (22, 8, 16, 14)
        points = ((5, 10), (6, 5), (9, rev_pts[0]), (10, rev_pts[1]), (11, rev_pts[2]), (12, rev_pts[3]))
        obs = tuple(observation(i, t, px(d)) for i, (t, d) in enumerate(points, 1) if t <= end)
        quotes = (
            _quote(11, 4, side, 2, 100),
            _quote(12, 7, -side, 1, px(4)),
            _quote(13, 8, side, 3, px(-p2)),
            _quote(14, 13, -side, 5, px(15)),
        )
        (inst,) = b.instruments
        if charge:
            inst = replace(inst, maker_fees=(fee(1, charge),), taker_fees=(fee(1, charge),))
        prof = replace(b.profile, submit_latency_ns=0, cancel_latency_ns=4, feedback_latency_ns=0)
        orders = replace(
            b,
            profile=prof,
            instruments=(inst,),
            algorithm_bundle=replace(bundle, tasks=(spec,), observations=obs),
            opportunities=tuple(q for q in quotes if q.available_at <= end),
        )
        risk = replace(f.risk_request, frame=replace(f.risk_request.frame, as_of=end))
        return FinancialExecutionRequestV1(
            financial=replace(f, order_bundle=orders, as_of=end, risk_request=risk, carry_bundle=CarryBundle(()))
        )

    full = fixture(100)
    out = _simulate(full)

    # Check cold restore around child partial (cut=7) and parent fill #2 (cut=8) on representative slice
    restored_checked = False
    if p2 == 2 and charge == 1 and not rev_order:
        for cut in (7, 8):
            cold = restart(fixture(cut), full)
            assert reports(cold) == reports(out)
        restored_checked = True

    fill_rows = [
        (int(r["economic_at"]), int(r["fill_delta_lots"]), int(r["fill_price_ticks"]))
        for r in reports(out)
        if r["fill_delta_lots"]
    ]
    traces = _records(out.native.order_execution.algorithms, "trace_ids", "trace_values")
    extreme_ticks = [int(t["price_ticks"]) for t in traces if t.get("price_ticks") is not None and t.get("auxiliary_ticks") is not None]
    trigger_ticks = [int(t["auxiliary_ticks"]) for t in traces if t.get("auxiliary_ticks") is not None]
    fired_at_6 = [int(t["price_ticks"]) for t in traces if int(t["at"]) == 6 and t.get("price_ticks") is not None and t.get("auxiliary_ticks") is None and t.get("source_known_at") is None]
    assert fired_at_6 and fired_at_6[-1] == px(5)

    got = {
        "fills": fill_rows,
        "fees": [int(x) for x in out.native.order_execution.report_fee_counts],
        "nav": int(out.nav),
        "total_exit_lots": sum(q for t, q, _ in fill_rows if t in (7, 13)),
        "extreme": extreme_ticks[-1] if extreme_ticks else None,
        "trigger": trigger_ticks[-1] if trigger_ticks else None,
    }
    # Pure independent tape oracle:
    # Entry: 2 @ 100 (t=4) + 3 @ px(-p2) (t=8) = 5 lots
    # Exits: 1 @ px(4) (t=7) + 1 @ px(15) (t=13, child #1 rem) + 3 @ px(15) (t=13, child #2) = 5 lots
    # PnL = side*(1*(px(4)-100) + 1*(px(15)-100) + 3*(px(15)-px(-p2))) = 4 + 15 + 3*(15+p2) = 64 + 3*p2
    exp_nav = 20000 + 64 + 3 * p2 - 5 * charge
    exp = {
        "fills": [(4, 2, 100), (7, 1, px(4)), (8, 3, px(-p2)), (13, 1, px(15)), (13, 3, px(15))],
        "fees": [charge] * 5 if charge else [],
        "nav": exp_nav,
        "total_exit_lots": 5,
        "extreme": px(10),
        "trigger": px(5),
    }
    assert _first_diff(got, exp) is None, (side, p2, charge, rev_order, got, exp)

    mut_pins = None
    if side == 1 and p2 == 2 and charge == 1 and not rev_order:
        m1 = deepcopy(got)
        m1["nav"] -= 1
        assert _first_diff(m1, exp) == "nav"
        m2 = deepcopy(got)
        m2["total_exit_lots"] = 6
        assert _first_diff(m2, exp) == "total_exit_lots"
        mut_pins = {"nav_minus_1": "nav", "overclose_exit": "total_exit_lots"}

    _record({
        "test_id": request.node.nodeid,
        "round": "AG298",
        "kind": "new",
        "tag": "ENGINE",
        "side": side,
        "p2": p2,
        "charge": charge,
        "rev_order": rev_order,
        "nav": got["nav"],
        "restored_checked": restored_checked,
        "mut_pinpoints": mut_pins,
    })


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("clip", [1, 4])
def test_ag298_h2_split_trailing_parent_recovery_regression(request, side: int, clip: int):
    def px(offset: int) -> int:
        return 100 + side * offset

    def fixture(end: int):
        f = trial().financial
        b = f.order_bundle
        bundle = b.algorithm_bundle
        (spec,) = bundle.tasks
        spec = replace(spec, template=replace(spec.template, side=side))
        points = ((6, 2), (7, 14), (8, 10), (10, 9), (12, 20))
        obs = tuple(observation(i, t, px(d)) for i, (t, d) in enumerate(points, 1) if t <= end)
        quotes = (
            _quote(11, 4, side, clip, 100),
            _quote(12, 5, side, 5 - clip, px(2)),
            _quote(13, 9, -side, 5, px(10)),
            _quote(14, 11, -side, 5 - clip, px(8)),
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
    cold = restart(fixture(11), full)
    assert reports(cold) == reports(direct)
    assert direct.nav == 20000 + 6 * (5 - clip) + 19 * clip
    _record({"test_id": request.node.nodeid, "round": "AG298", "kind": "regression", "tag": "ENGINE", "side": side, "clip": clip})


def test_ag298_h3_nonpositive_trailing_stop_guard(request):
    f = trial().financial
    b = f.order_bundle
    bundle = b.algorithm_bundle
    (spec,) = bundle.tasks
    bad_spec = replace(spec, policy=replace(spec.policy, distance=TrailingDistance(kind="ticks", value=200)))
    req = FinancialExecutionRequestV1(
        financial=replace(
            f,
            order_bundle=replace(b, algorithm_bundle=replace(bundle, tasks=(bad_spec,))),
            carry_bundle=CarryBundle(()),
        )
    )
    with pytest.raises(ValueError, match="nonpositive stop"):
        _simulate(req)
    _record({"test_id": request.node.nodeid, "round": "AG298", "kind": "new", "tag": "GUARD", "guard": "nonpositive_trailing_stop"})
