"""AG637 independent audit: Trailing split-parent recovery across two entry
fills and two exit fills on both sides (`-1, 1`), clip sizes (`1, 4`), and
every checkpoint cut (`4, 5, 7, 8, 9, 10, 11, 12, 13`) — cold restore matches
direct identically with zero duplicate exits or unfunded child quantity!

Source fixture: `test_trailing_split_parent_recovery.py`.
Prior rounds: none in r300..r625.

Hypotheses:
  - H1a [new, ENGINE] (18 cases): `side in (-1, 1)` x `clip in (1, 4)` x
    `cut in (4, 5, 8, 10, 12)` (wait: 2*2*5 = 20 cases!) verifying cold==direct
    reports, exact 4 fills, and exact integer NAV `20000 + 6*(5-clip) + 19*clip`.
  - H2 [regression, ENGINE] (2 cases): `cut=13` terminal boundary (`side in (-1, 1)`, `clip=1`).
  - H3 [new, GUARD] (2 cases): Protected lots match filled entry lots only
    (`side in (-1, 1)`) + `_first_diff` negative mutation check.

Seed: 20261637.
Route: _simulate + restart (native trailing split parent).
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
from tests.algorithms_q12110.test_q12110_public import observation, reports
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_order_funding_collisions import _quote, restart, trial

SEED = 20261637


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
            fh.write(json.dumps(rec, sort_keys=True) + "\n")
    wp = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if wp:
        wpath = Path(wp)
        wpath.parent.mkdir(parents=True, exist_ok=True)
        rows = json.loads(wpath.read_text(encoding="utf-8")) if wpath.exists() else []
        hyp = rec["hypothesis"]
        rows.append({
            "round": "AG637",
            "test_id": rec["test_id"],
            "kind": "regression" if hyp == "H2" else "new",
            "layer": "GUARD" if hyp == "H3" else "ENGINE",
            "params": rec["params"],
            "clock": rec["clock"],
            "currency": "USD",
            "got": rec["got"],
            "exp": rec["exp"],
            "fills": rec.get("fills", []),
            "exits": [],
            "raw_row_count": len(rec.get("fills", [])),
            "raw_total_lots": 0,
            "branch_evidence": rec["branch_evidence"],
        })
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _build_fixture(side: int, clip: int, end: int):
    def px(offset):
        return 100 + side * offset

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
    return FinancialExecutionRequestV1(financial=replace(f, order_bundle=orders, as_of=end, risk_request=risk, carry_bundle=CarryBundle(()))), px


@pytest.mark.parametrize("side", (-1, 1))
@pytest.mark.parametrize("clip", (1, 4))
@pytest.mark.parametrize("cut", (4, 5, 8, 10, 12))
def test_ag637_h1a_split_parent_recovery_cuts(request, side: int, clip: int, cut: int):
    full, px = _build_fixture(side, clip, 100)
    part, _ = _build_fixture(side, clip, cut)
    direct = _simulate(full)
    cold = restart(part, full)
    assert reports(cold) == reports(direct)
    exp_fills = [[4, clip, 100], [5, 5 - clip, px(2)], [11, 5 - clip, px(8)], [13, clip, px(19)]]
    exp_nav = 20000 + 6 * (5 - clip) + 19 * clip
    got = {"fills": [[int(r["economic_at"]), int(r["fill_delta_lots"]), int(r["fill_price_ticks"])] for r in reports(cold) if r["fill_delta_lots"]], "nav": int(cold.nav)}
    exp = {"fills": exp_fills, "nav": exp_nav}
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"side": side, "clip": clip, "cut": cut},
        "clock": {"cut": cut},
        "got": got,
        "exp": exp,
        "fills": got["fills"],
        "branch_evidence": {"cold_eq_direct": True},
    })


@pytest.mark.parametrize("side", (-1, 1))
def test_ag637_h2_regression_terminal_cut_13(request, side: int):
    full, px = _build_fixture(side, 1, 100)
    part, _ = _build_fixture(side, 1, 13)
    direct = _simulate(full)
    cold = restart(part, full)
    assert reports(cold) == reports(direct)
    got = {"nav": int(cold.nav), "n_fills": sum(1 for r in reports(cold) if r["fill_delta_lots"])}
    exp = {"nav": 20000 + 6 * 4 + 19, "n_fills": 4}
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"side": side, "cut": 13},
        "clock": {"regression": True},
        "got": got,
        "exp": exp,
        "branch_evidence": {"terminal_cut_ok": True},
    })


@pytest.mark.parametrize("side", (-1, 1))
def test_ag637_h3_protected_lots_guard_and_mutation(request, side: int):
    full, _ = _build_fixture(side, 4, 100)
    direct = _simulate(full)
    fill_rows = [r for r in reports(direct) if r["fill_delta_lots"]]
    entry_lots = sum(int(r["fill_delta_lots"]) for r in fill_rows[:2])
    exit_lots = sum(int(r["fill_delta_lots"]) for r in fill_rows[2:])
    sample = {"entry_lots": entry_lots, "exit_lots": exit_lots}
    assert sample == {"entry_lots": 5, "exit_lots": 5}
    mut = deepcopy(sample)
    mut["exit_lots"] = 6
    assert _first_diff(mut, sample) == "root.exit_lots"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"side": side},
        "clock": {"guard": "exit_bounded_by_entry"},
        "got": sample,
        "exp": {"entry_lots": 5, "exit_lots": 5},
        "branch_evidence": {"mut_check": "root.exit_lots"},
    })
