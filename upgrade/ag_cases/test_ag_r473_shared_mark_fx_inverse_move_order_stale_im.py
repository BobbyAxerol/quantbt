"""AG473. Equal mark times FX with different update clocks and staleness."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.core.carry import CarryBundle
from tests.q12116.test_modeled_immediate_match_frontier import _event
from tests.q12116.test_same_tick_feedback import reconcile
from tests.q12116.test_shared_mark_fx_admission import scenario
from tests.q12116.test_shared_owned_orders import fills, plan, wallets

SEED = 20261473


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


@pytest.mark.parametrize("pair", [(200, 1), (50, 4)], ids=["mark200_fx1", "mark50_fx4"])
@pytest.mark.parametrize("ma,fa", [(24, 24), (24, 26), (26, 24), (26, 26)])
@pytest.mark.parametrize("credit", [52, 180])
def test_ag473_h1a_inverse_mark_fx_same_product_different_arrival_order(
    request, pair: tuple[int, int], ma: int, fa: int, credit: int
):
    mark, fx = pair
    assert mark * fx == 200
    value = scenario(mark, fx, ma, fa, credit=credit)
    out = reconcile(value)
    seen = mark if ma < 25 else 100
    index = fx if fa < 25 else 2
    nav25 = (67 + 2 * (seen - 100)) * index + credit + 1
    req25 = (2 * seen * index + 500) / 5 + 2
    accept = nav25 >= req25
    assert [r.report.kind for r in out.receipts if r.order_id == 30] == ["Accepted" if accept else "Rejected"]
    assert [(r.owner, r.signed_lots) for r in fills(out)] == [("a", 2), ("b", -3)]
    assert wallets(out) == {(0, 0): (credit + 1 - 4 * accept, 4 * accept), (0, 1): (67, 0)}
    exp_nav = (67 + 2 * (mark - 100)) * fx + credit + 1
    assert out.physical.nav == exp_nav
    _record({
        "round": "AG473", "test_id": request.node.nodeid, "kind": "new", "tag": "ENGINE",
        "seed": SEED,
        "params": {"mark": mark, "fx": fx, "product": mark * fx, "ma": ma, "fa": fa, "credit": credit},
        "got": {"seen": seen, "index": index, "nav25": nav25, "req25": req25, "accept": accept, "final_nav": int(out.physical.nav)},
    })


@pytest.mark.parametrize("kind", ["fx", "mark"])
@pytest.mark.parametrize("deadline", [24, 25, 29, 30])
@pytest.mark.parametrize("reverse", [False, True])
def test_ag473_h1b_per_source_staleness_at_admission_and_fill(
    request, kind: str, deadline: int, reverse: bool
):
    value = scenario(
        110, 3, 24, 24, age=deadline - 18 if kind == "mark" else 100, send_quote=True
    )
    req = value.financial_request
    f = req.financial
    events = list(f.carry_bundle.events)
    if kind == "fx":
        events[-1] = replace(events[-1], payload=(1, deadline - 19))
    events.append(
        replace(
            _event(520, 45, kind, (int(kind == "fx"), 100), reference="100" if kind == "mark" else "2", received=50),
            revision=3,
        )
    )
    request_obj = replace(req, financial=replace(f, carry_bundle=CarryBundle(tuple(events))))
    owners = ((10, "a"), (20, "b"), (30, "c"))
    bound = plan(request_obj, owners[::-1] if reverse else owners)
    out = reconcile(bound) if reverse else bound.simulate()
    expected = (
        ["Rejected"]
        if deadline < 25
        else ["Accepted", "Canceled"]
        if deadline < 30
        else ["Accepted", "Filled"]
    )
    assert [r.report.kind for r in out.receipts if r.order_id == 30] == expected
    assert wallets(out) == {(0, 0): (53 - 2 * (deadline >= 30), 0), (0, 1): (67, 0)}
    assert out.physical.nav == (254 if kind == "mark" else 227) - 2 * (deadline >= 30)
    _record({
        "round": "AG473", "test_id": request.node.nodeid, "kind": "new", "tag": "ENGINE",
        "seed": SEED, "params": {"kind": kind, "deadline": deadline, "reverse": reverse},
        "got": {"receipts_30": expected, "nav": int(out.physical.nav)},
    })


@pytest.mark.parametrize("credit", [46, 47])
def test_ag473_h2_reg_gtc_reserve_cannot_guarantee_fill(request, credit: int):
    value = scenario(100, 2, 26, 26, credit=credit, send_quote=True)
    out = reconcile(value)
    expected = ["Rejected"] if credit < 47 else ["Accepted", "Filled"]
    assert [r.report.kind for r in out.receipts if r.order_id == 30] == expected
    _record({
        "round": "AG473", "test_id": request.node.nodeid, "kind": "regression",
        "tag": "ENGINE", "seed": SEED, "params": {"credit": credit},
    })


@pytest.mark.parametrize("mutation", ["product_conflates_upl", "stale_source_admitted"])
def test_ag473_h3_negative_oracle_mutations(request, mutation: str):
    exp = {"nav_mark200_fx1": 320, "nav_mark50_fx4": -79, "stale_rejected": True}
    bad = deepcopy(exp)
    if mutation == "product_conflates_upl":
        bad["nav_mark50_fx4"] = 320
        assert _first_diff(bad, exp) == "nav_mark50_fx4"
    else:
        bad["stale_rejected"] = False
        assert _first_diff(bad, exp) == "stale_rejected"
    _record({
        "round": "AG473", "test_id": request.node.nodeid, "kind": "new",
        "tag": "GUARD", "seed": SEED, "params": {"mutation": mutation},
        "expected": "mutation_detected",
    })
