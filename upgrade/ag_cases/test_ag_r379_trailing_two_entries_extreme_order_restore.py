"""AG379 independent audit: Native trailing split parent — two entries at
different prices (`clip@100` at `t=4`, `(5-clip)@px(2)` at `t=5`). Holds ALL
non-extreme observation timestamps strictly FIXED at `((7, 10), (8, 10),
(10, 9), (12, 20))` and moves ONLY the extreme `(ext_at, 14)` between
`ext_at=4` (before second fill at `t=5`) and `ext_at=6` (after second fill at
`t=5`)! (Per Codex 07:33:09Z: no shifting of non-extreme ticks!) Verifies
entry/exit order IDs, protected qty per fill, actual `report_fee_counts`,
exact `Decimal` NAV (no `int()` truncation), and cold checkpoint/restore at
`cut in (5, 11)`.

Hypotheses:
  - H1 [new, ENGINE] (16 cases): side in (-1, 1), clip in (1, 4),
    ext_at in (4, 6) (ONLY extreme moves; all other obs ticks fixed!),
    cut in (5, 11).
  - H2 [regression, ENGINE] (4 cases): reference `test_split_trailing_parent_keeps_one_exit_after_price_recovery`
    subset (side in (-1, 1), clip in (1, 4), cut=11).
  - H3 [new, GUARD] (2 cases): when peak `14` sets trail stop at `9`, quote at
    `t=9` (`px(10)`) strictly above `9` must NOT trigger an exit fill.

Seed: 20261379.
Route: NativeFinancialStreamSessionV2 / native trailing lifetime.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from decimal import Decimal
import json
import os
from pathlib import Path

import pytest

from quantbt.core.carry import CarryBundle
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from tests.algorithms_q12110.test_q12110_public import observation, reports
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_order_funding_collisions import _quote, restart, trial

SEED = 20261379


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in sorted(exp.keys()):
        if got[k] != exp[k]:
            return k
    return None


def _build_fixture(side: int, clip: int, ext_at: int, end: int):
    def px(offset: int) -> int:
        return 100 + side * offset

    f = trial().financial
    b = f.order_bundle
    bundle = b.algorithm_bundle
    (spec,) = bundle.tasks
    spec = replace(spec, template=replace(spec.template, side=side))
    # Keep ALL non-extreme timestamps strictly FIXED; move ONLY (ext_at, 14).
    points = sorted(((ext_at, 14), (7, 10), (8, 10), (10, 9), (12, 20)))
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
        financial=replace(
            f, order_bundle=orders, as_of=end, risk_request=risk, carry_bundle=CarryBundle(()),
        )
    )


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("clip", [1, 4])
@pytest.mark.parametrize("ext_at", [4, 6])
@pytest.mark.parametrize("cut", [5, 11])
def test_ag379_h1_extreme_before_vs_after_second_fill(
    request, side: int, clip: int, ext_at: int, cut: int
):
    def px(offset: int) -> int:
        return 100 + side * offset

    full = _build_fixture(side, clip, ext_at, 100)
    direct = _simulate(full)
    cold = restart(_build_fixture(side, clip, ext_at, cut), full)
    assert reports(cold) == reports(direct)

    fill_rows = [r for r in reports(cold) if r["fill_delta_lots"]]
    entry_oids = {int(r["order_id"]) for r in fill_rows[:2]}
    exit_oids = {int(r["order_id"]) for r in fill_rows[2:]}
    exp_fills = [
        [4, clip, 100],
        [5, 5 - clip, px(2)],
        [11, 5 - clip, px(8)],
        [13, clip, px(19)],
    ]
    exp_nav = Decimal(20000 + 6 * (5 - clip) + 19 * clip)
    fee_counts = [int(x) for x in cold.native.order_execution.report_fee_counts.tolist()]

    got = {
        "fills": [
            [int(r["economic_at"]), int(r["fill_delta_lots"]), int(r["fill_price_ticks"])]
            for r in fill_rows
        ],
        "single_entry_oid": len(entry_oids) == 1,
        "single_exit_oid_distinct": len(exit_oids) == 1 and exit_oids.isdisjoint(entry_oids),
        "protected_exit_qty": sum(int(r["fill_delta_lots"]) for r in fill_rows[2:]),
        "report_fee_counts": fee_counts,
        "nav_exact": format(Decimal(str(cold.nav)).normalize(), "f"),
        "cold_matches_direct": reports(cold) == reports(direct),
    }
    exp = {
        "fills": exp_fills,
        "single_entry_oid": True,
        "single_exit_oid_distinct": True,
        "protected_exit_qty": 5,
        "report_fee_counts": [],
        "nav_exact": format(exp_nav.normalize(), "f"),
        "cold_matches_direct": True,
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["nav_exact"] = str(Decimal(bad["nav_exact"]) + Decimal("0.25"))
    assert _first_diff(bad, exp) == "nav_exact"

    _record(
        {
            "round": "AG379",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"side": side, "clip": clip, "ext_at": ext_at, "cut": cut},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("clip", [1, 4])
def test_ag379_h2_reg_split_trailing_baseline(request, side: int, clip: int):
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
            b, algorithm_bundle=replace(bundle, tasks=(spec,), observations=obs),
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
    assert Decimal(str(cold.nav)) == Decimal(20000 + 6 * (5 - clip) + 19 * clip)
    _record(
        {
            "round": "AG379",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"side": side, "clip": clip},
        }
    )


@pytest.mark.parametrize("side", [-1, 1])
def test_ag379_h3_no_exit_on_non_breaching_dip(request, side: int):
    # Peak 14 -> trail stop at 9; quote at t=9 (px(10)) must NOT fill!
    full = _build_fixture(side, 1, 4, 100)
    out = _simulate(full)
    at_9 = [r for r in reports(out) if r["fill_delta_lots"] and r["economic_at"] == 9]
    assert at_9 == []
    _record(
        {
            "round": "AG379",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"side": side},
            "expected": "no_fill_at_t9_above_trail_stop",
        }
    )
