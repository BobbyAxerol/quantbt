"""AG437. A closed package allocates two fees, both closed packages allocate five."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from tests.q12116.test_financial_owned_spot_packages_native import (
    _change_opportunity,
    actions_and_metrics,
    filled,
    request as build_request,
    simulate,
)

SEED = 20261437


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


@pytest.mark.parametrize("shared", [True, False])
@pytest.mark.parametrize("p2", [103, 104, 105])
@pytest.mark.parametrize("horizon", [27, 28, 29])
def test_ag437_h1_package92_slice2_price_103_104_105_and_clock(
    request, shared: bool, p2: int, horizon: int
):
    orig = build_request(shared, horizon)
    b = orig.order_bundle
    last = b.opportunities[-1]
    first = replace(last, lots=1)
    second = _change_opportunity(last, at=25, price_ticks=p2, lots=1, event_id=50201, source_id=50201, liquidity_id=50201)
    opps = (*b.opportunities[:-1], first, second)
    res = simulate(replace(orig, order_bundle=replace(b, opportunities=opps)))
    assert filled(res.native) == 5

    actions, metrics = actions_and_metrics(res)
    closed92 = horizon >= 28
    exp_net92 = (p2 - 113) if closed92 else None
    pending92 = actions[92]["completion"]["pending_obligation_ids"]

    got = {
        "net_91": actions[91]["reporting_net_count"],
        "net_92": actions[92]["reporting_net_count"],
        "term_91": actions[91]["completion"]["terminal_at_ns"],
        "term_92": actions[92]["completion"]["terminal_at_ns"],
        "has_receipt_pending_92": any(str(x).startswith("fill-receipt:") for x in pending92),
        "closed_count": metrics["closed_count"],
        "allocated_fee": metrics["allocated_fee"],
    }
    exp = {
        "net_91": 18,
        "net_92": exp_net92,
        "term_91": 18,
        "term_92": 28 if closed92 else None,
        "has_receipt_pending_92": not closed92,
        "closed_count": 2 if closed92 else 1,
        "allocated_fee": 5 if closed92 else 2,
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["net_91"] += 1
    assert _first_diff(bad, exp) == "net_91"

    _record(
        {
            "round": "AG437",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"shared": shared, "p2": p2, "horizon": horizon},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("shared", [True, False])
def test_ag437_h2_reg_package_close_horizon24(request, shared: bool):
    res = simulate(build_request(shared, 24))
    actions, metrics = actions_and_metrics(res)
    assert (actions[91]["reporting_net_count"], actions[92]["reporting_net_count"]) == (18, -22)
    assert metrics["closed_count"] == 2
    _record({"round": "AG437", "test_id": request.node.nodeid, "kind": "regression", "tag": "ENGINE", "seed": SEED, "params": {"shared": shared}})


@pytest.mark.parametrize("shared", [True, False])
def test_ag437_h3_inventory_obligation_pending_at_h22(request, shared: bool):
    # Partial slice (only 1 of 2 lots executable at t=21) keeps 1 lot unsold at horizon=22!
    orig = build_request(shared, 22)
    b = orig.order_bundle
    partial = replace(orig, order_bundle=replace(b, opportunities=(*b.opportunities[:-1], replace(b.opportunities[-1], lots=1))))
    res = simulate(partial)
    actions, _ = actions_and_metrics(res)
    assert actions[92]["reporting_net_count"] is None
    assert "package-inventory:1" in actions[92]["completion"]["pending_obligation_ids"]
    _record({"round": "AG437", "test_id": request.node.nodeid, "kind": "new", "tag": "GUARD", "seed": SEED, "params": {"shared": shared}, "expected": "package_inventory_pending"})
