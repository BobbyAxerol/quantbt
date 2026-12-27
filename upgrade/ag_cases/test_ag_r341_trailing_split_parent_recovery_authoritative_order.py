"""AG341 independent audit: Trailing split parent recovery — swaps the
authoritative fill order of the two entry clips (`(1 @ 100, 4 @ 100+2*side)` vs
`(4 @ 100+2*side, 1 @ 100)`) while keeping identical total entry notional
(`500 + 8*side`), changing the first exit clip too, checking realized exit
fills, cold restore parity across `cut in (4, 5, 7, 9, 11, 13)`, `nav`, and
real-`got` mutation.

Hypotheses:
  - H1 [new, ENGINE] (24 cases): side in (-1, 1), order_mode in
    ("one_then_four", "four_then_one"), cut in (4, 5, 7, 9, 11, 13).
  - H2 [regression, ENGINE] (4 cases): `test_split_trailing_parent_keeps_one_exit_after_price_recovery`
    subset (side in (-1, 1), clip=1, cut in (7, 11)).
  - H3 [new, GUARD] (2 cases): no parent entry quotes -> zero trailing fills,
    `nav == 20000` (side in (-1, 1)).

Seed: 20261341.
Route: native Q121 trailing parent + cold restore (WT=True).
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

SEED = 20261341


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in ("fills", "entry_notional", "nav"):
        if got[k] != exp[k]:
            return k
    return None


def _fixture(side: int, order_mode: str, end: int, *, include_entries: bool = True):
    def px(offset: int) -> int:
        return 100 + side * offset

    f = trial().financial
    b = f.order_bundle
    bundle = b.algorithm_bundle
    (spec,) = bundle.tasks
    spec = replace(spec, template=replace(spec.template, side=side))
    points = ((6, 2), (7, 14), (8, 10), (10, 9), (12, 20))
    obs = tuple(observation(i, t, px(d)) for i, (t, d) in enumerate(points, 1) if t <= end)
    if order_mode == "one_then_four":
        q1, q2, rem = (1, 100), (4, px(2)), 4
        entries = (_quote(11, 4, side, 1, 100), _quote(12, 5, side, 4, px(2)))
    else:
        q1, q2, rem = (4, px(2)), (1, 100), 1
        entries = (_quote(11, 4, side, 4, px(2)), _quote(12, 5, side, 1, 100))
    exits = (
        _quote(13, 9, -side, 5, px(10)),
        _quote(14, 11, -side, rem, px(8)),
        _quote(15, 13, -side, 5, px(19)),
    )
    quotes = (*(entries if include_entries else ()), *exits)
    orders = replace(
        b,
        algorithm_bundle=replace(bundle, tasks=(spec,), observations=obs),
        opportunities=tuple(q for q in quotes if q.available_at <= end),
    )
    risk = replace(f.risk_request, frame=replace(f.risk_request.frame, as_of=end))
    return FinancialExecutionRequestV1(
        financial=replace(
            f, order_bundle=orders, as_of=end, risk_request=risk, carry_bundle=CarryBundle(())
        )
    )


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("order_mode", ["one_then_four", "four_then_one"])
@pytest.mark.parametrize("cut", [4, 5, 7, 9, 11, 13])
def test_ag341_h1_trailing_split_swapped_authoritative_order(
    request, side: int, order_mode: str, cut: int
):
    def px(offset: int) -> int:
        return 100 + side * offset

    full = _fixture(side, order_mode, 100)
    direct = _simulate(full)
    cold = restart(_fixture(side, order_mode, cut), full)
    assert reports(cold) == reports(direct)

    if order_mode == "one_then_four":
        exp_fills = [[4, 1, 100], [5, 4, px(2)], [11, 4, px(8)], [13, 1, px(19)]]
        exp_nav = 20043
    else:
        exp_fills = [[4, 4, px(2)], [5, 1, 100], [11, 1, px(8)], [13, 4, px(19)]]
        exp_nav = 20076

    got_fills = [
        [int(r["economic_at"]), int(r["fill_delta_lots"]), int(r["fill_price_ticks"])]
        for r in reports(cold)
        if r["fill_delta_lots"]
    ]
    got = {
        "fills": got_fills,
        "entry_notional": sum(q * p for _, q, p in got_fills[:2]),
        "nav": int(cold.nav),
    }
    exp = {
        "fills": exp_fills,
        "entry_notional": 500 + 8 * side,
        "nav": exp_nav,
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["nav"] += 1
    assert _first_diff(bad, exp) == "nav"

    _record(
        {
            "round": "AG341",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"side": side, "order_mode": order_mode, "cut": cut},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("cut", [7, 11])
def test_ag341_h2_reg_split_trailing_parent(request, side: int, cut: int):
    full = _fixture(side, "one_then_four", 100)
    direct = _simulate(full)
    cold = restart(_fixture(side, "one_then_four", cut), full)
    assert reports(cold) == reports(direct)
    assert int(cold.nav) == 20043
    _record(
        {
            "round": "AG341",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"side": side, "cut": cut},
        }
    )


@pytest.mark.parametrize("side", [-1, 1])
def test_ag341_h3_no_parent_fills_no_trailing_exit(request, side: int):
    res = _simulate(_fixture(side, "one_then_four", 100, include_entries=False))
    assert [r for r in reports(res) if r["fill_delta_lots"]] == []
    assert int(res.nav) == 20000
    _record(
        {
            "round": "AG341",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"side": side},
        }
    )
