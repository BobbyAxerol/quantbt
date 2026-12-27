"""AG458. A triggered trailing exit must retain its reduced quantity after the recovery."""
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

SEED = 20261458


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


def _fixture(side: int, clip: int, rec_offset: int, end: int):
    def px(offset):
        return 100 + side * offset

    f = trial().financial
    b = f.order_bundle
    bundle = b.algorithm_bundle
    (spec,) = bundle.tasks
    spec = replace(spec, template=replace(spec.template, side=side))
    points = ((6, 2), (7, 14), (8, 10), (10, 9), (12, rec_offset))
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


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("clip", [1, 4])
@pytest.mark.parametrize("rec_offset", [13, 14, 15], ids=["below_peak14", "at_peak14", "above_peak14"])
def test_ag458_h1_recovery_around_prior_peak_never_rearms(
    request, side: int, clip: int, rec_offset: int
):
    px = lambda offset: 100 + side * offset
    full = _fixture(side, clip, rec_offset, 100)
    direct = _simulate(full)
    cold = restart(_fixture(side, clip, rec_offset, 11), full)
    assert reports(cold) == reports(direct)

    exp_fills = [
        [4, clip, 100],
        [5, 5 - clip, px(2)],
        [11, 5 - clip, px(8)],
        [13, clip, px(19)],
    ]
    exp_nav = 20000 + 6 * (5 - clip) + 19 * clip
    got = {
        "fills": [
            [int(r["economic_at"]), int(r["fill_delta_lots"]), int(r["fill_price_ticks"])]
            for r in reports(cold) if r["fill_delta_lots"]
        ],
        "nav": int(cold.nav),
        "fees": [int(r["count"]) for r in cold.financial_audit_page("account.fees", 0)["rows"]],
    }
    exp = {
        "fills": exp_fills,
        "nav": exp_nav,
        "fees": [],
    }
    assert _first_diff(got, exp) is None

    _record({
        "round": "AG458", "test_id": request.node.nodeid, "kind": "new", "tag": "ENGINE",
        "seed": SEED, "params": {"side": side, "clip": clip, "rec_offset": rec_offset, "cut": 11},
        "got": got, "exp": exp,
    })


@pytest.mark.parametrize("side", [-1, 1])
def test_ag458_h2_reg_rec20_cut10_baseline(request, side: int):
    full = _fixture(side, 1, 20, 100)
    direct = _simulate(full)
    cold = restart(_fixture(side, 1, 20, 10), full)
    assert reports(cold) == reports(direct)
    assert cold.nav == 20000 + 6 * 4 + 19 * 1
    _record({
        "round": "AG458", "test_id": request.node.nodeid, "kind": "regression",
        "tag": "ENGINE", "seed": SEED, "params": {"side": side},
    })


@pytest.mark.parametrize("mutation", ["rearmed_filled_qty", "wrong_nav"])
def test_ag458_h3_negative_oracle_mutations(request, mutation: str):
    exp = {"fills": [[4, 1, 100], [5, 4, 102], [11, 4, 108], [13, 1, 119]], "nav": 20043}
    bad = deepcopy(exp)
    if mutation == "rearmed_filled_qty":
        bad["fills"][3][1] = 5
        assert _first_diff(bad, exp) == "fills"
    else:
        bad["nav"] = 20044
        assert _first_diff(bad, exp) == "nav"
    _record({
        "round": "AG458", "test_id": request.node.nodeid, "kind": "new",
        "tag": "GUARD", "seed": SEED, "params": {"mutation": mutation},
        "expected": "mutation_detected",
    })
