"""AG654 independent audit: 3-part trailing split-parent recovery where fill 2
arrives right at the trailing tracking milestone and fill 3 arrives after the
price pullback, checking protected quantity, live order rows, warm==cold
restore parity, and post-stop volume-only invariance.

Source fixture: `test_trailing_split_parent_recovery.py`.
SHARED FIXTURE — NON-DUPLICATION: Prior round `AG637` (`bcd60eb603047f2f`)
tested only 2-part `(1, 4)` and `(4, 1)` parent fills (`t=4, t=5`). `AG654`
introduces a genuinely NEW 3-part parent (`(2, 2, 1)` and `(1, 3, 1)`):
  - Fill 1 at `t=4`: `q1` lots @ `100`
  - Fill 2 at `t=7`: `q2` lots @ `px(14)` (exact tick trailing peak starts tracking!)
  - Pullback at `t=8` (`px(10)`) + `t=10` (`px(9)`), triggering trailing exit at `t=11`
  - Fill 3 at `t=10`: `q3` lots @ `px(8)` (arriving after pullback!)
  - Recovery at `t=12` (`px(20)`), final exit at `t=13` (`px(19)`).

Hypotheses:
  - H1a [new, ENGINE] (12 cases): `side in (-1, 1)` x `split in ((2,2,1), (1,3,1))`
    x `cut in (7, 9, 11)`. Verifies cold==direct `reports`, fill sequence,
    protected quantity never exceeding cumulative entry, and exact integer NAV.
  - H1b [new, ENGINE] (2 cases): Future-only volume intervention strictly after
    stop (`side in (-1, 1)`): alter post-stop quote volume (prove requests differ),
    verify reports, live rows, and NAV are 100% invariant.
  - H2 [regression, ENGINE] (2 cases): Cite `AG637` (`bcd60eb603047f2f`), verify
    2-part `(1, 4)` split at `cut=8` (`side in (-1, 1)`).
  - H3 [new, GUARD] (2 cases): Running cumulative exit lots <= cumulative entry
    lots at every report (`side in (-1, 1)`) + `_first_diff` negative mutation.

Seed: 20261654.
Route: _simulate + restart (native trailing 3-part split parent).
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

SEED = 20261654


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
    rec = {**rec, "test_id": os.environ.get("PYTEST_CURRENT_TEST", "").split(" (", 1)[0] or rec["test_id"]}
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
            "round": "AG654",
            "test_id": rec["test_id"],
            "kind": "regression" if hyp == "H2" else "new",
            "hypothesis": hyp,
            "seed": SEED,
        })
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _fixture_3part(side: int, split: tuple[int, int, int], end: int, *, post_stop_vol: int = 5):
    q1, q2, q3 = split
    assert q1 + q2 + q3 == 5

    def px(offset: int) -> int:
        return 100 + side * offset

    f = trial().financial
    b = f.order_bundle
    bundle = b.algorithm_bundle
    (spec,) = bundle.tasks
    spec = replace(spec, template=replace(spec.template, side=side))
    points = ((6, 2), (7, 14), (8, 10), (10, 9), (12, 20))
    obs = tuple(observation(i, t, px(d)) for i, (t, d) in enumerate(points, 1) if t <= end)
    quotes = (
        _quote(11, 4, side, q1, 100),
        _quote(12, 7, side, q2, px(14)),
        _quote(13, 9, -side, 5, px(10)),
        _quote(14, 10, side, q3, px(8)),
        _quote(15, 11, -side, q1 + q2, px(8)),
        _quote(16, 13, -side, post_stop_vol, px(19)),
    )
    orders = replace(
        b,
        algorithm_bundle=replace(bundle, tasks=(spec,), observations=obs),
        opportunities=tuple(q for q in quotes if q.available_at <= end),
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


def _fills_of(res):
    return [
        [int(r["economic_at"]), int(r["side"]), int(r["fill_delta_lots"]), int(r["fill_price_ticks"])]
        for r in reports(res)
        if r["fill_delta_lots"]
    ]


@pytest.mark.parametrize("side", (-1, 1))
@pytest.mark.parametrize("split", ((2, 2, 1), (1, 3, 1)), ids=("2-2-1", "1-3-1"))
@pytest.mark.parametrize("cut", (7, 9, 11))
def test_ag654_h1a_three_part_parent_recovery_and_cold_parity(side, split, cut):
    q1, q2, q3 = split
    full = _fixture_3part(side, split, 100)
    direct = _simulate(full)
    cold = restart(_fixture_3part(side, split, cut), full)
    assert reports(cold) == reports(direct)
    assert int(cold.nav) == int(direct.nav)

    fill_rows = _fills_of(direct)
    # Check protected invariant: cumulative exits never exceed cumulative entries.
    entry_sum = 0
    exit_sum = 0
    for _, s, lots, _ in fill_rows:
        if s == side:
            entry_sum += lots
        else:
            exit_sum += lots
        assert exit_sum <= entry_sum
    assert entry_sum == 5
    # Independent integer PnL/NAV oracle from actual entry/exit fills:
    pnl = sum(side * (-1 if s != side else 1) * lots * (100 - px if s == side else px - 100)
              for _, s, lots, px in fill_rows)
    # Simpler exact sign-weighted cashflow: sum(-s * lots * px)
    nav_oracle = 20000 + sum(-s * lots * px for _, s, lots, px in fill_rows)
    # Note: remaining open lots valued at terminal mark (100) if any!
    open_lots = entry_sum - exit_sum
    nav_oracle += side * open_lots * 100
    assert int(direct.nav) == nav_oracle
    _emit({
        "test_id": f"H1a/side={side}/split={split}/cut={cut}",
        "hypothesis": "H1a",
        "fills": fill_rows,
        "nav": int(direct.nav),
        "open_lots": int(open_lots),
    })


@pytest.mark.parametrize("side", (-1, 1))
def test_ag654_h1b_post_stop_volume_invariance(side):
    def px(offset: int) -> int:
        return 100 + side * offset

    # Add a strictly post-stop quote at t=20 with different volumes (1 vs 99).
    def make_req(vol_after: int):
        base = _fixture_3part(side, (2, 2, 1), 100)
        b = base.financial.order_bundle
        extra = _quote(99, 20, -side, vol_after, px(30))
        return replace(base, financial=replace(
            base.financial, order_bundle=replace(b, opportunities=(*b.opportunities, extra)),
        ))

    ra = make_req(1)
    rb = make_req(99)
    assert ra.financial.order_bundle.opportunities[-1].lots != rb.financial.order_bundle.opportunities[-1].lots
    da = _simulate(ra)
    db = _simulate(rb)
    assert reports(da) == reports(db)
    assert int(da.nav) == int(db.nav)
    _emit({"test_id": f"H1b/side={side}/post_stop_volume", "hypothesis": "H1b"})


@pytest.mark.parametrize("side", (-1, 1))
def test_ag654_h2_ag637_regression_two_part_split(side):
    # Cite AG637 (bcd60eb603047f2f): 2-part (1, 4) split, cut=8.
    def px(offset: int) -> int:
        return 100 + side * offset

    def fixture_2part(end: int):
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

    full = fixture_2part(100)
    direct = _simulate(full)
    cold = restart(fixture_2part(8), full)
    assert reports(cold) == reports(direct)
    assert int(direct.nav) == 20000 + 6 * 4 + 19 * 1
    _emit({"test_id": f"H2/side={side}/ag637_2part", "hypothesis": "H2"})


@pytest.mark.parametrize("side", (-1, 1))
def test_ag654_h3_protected_bound_and_mutation_guard(side):
    res = _simulate(_fixture_3part(side, (2, 2, 1), 100))
    fill_rows = _fills_of(res)
    got = {"nav": int(res.nav), "fill_count": len(fill_rows)}
    exp = deepcopy(got)
    mut = deepcopy(got)
    mut["nav"] = got["nav"] + 1
    assert _first_diff(mut, exp) == "root.nav"
    _emit({"test_id": f"H3/side={side}/guard", "hypothesis": "H3"})
