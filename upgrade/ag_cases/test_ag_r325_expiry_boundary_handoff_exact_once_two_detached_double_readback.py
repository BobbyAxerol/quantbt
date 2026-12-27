"""AG325 independent audit: Expiry boundary handoff — straddling fixing,
booked-unreceived settlement, and client receipt across detached checkpoints
and repeated readback, verifying exactly-once settlement,
balances, claims, and client visibility clocks.

Hypotheses:
  - H1 [ENGINE] (10 cases): eight combinations of cross, cut and registered
    with double readback, plus two runs with two detached boundaries.
    Reuses the product reference. No duplicate append is submitted here.
  - H2 [ENGINE] (regression, 1 case): two detached boundaries.
  - H3 [GUARD] (new, 1 case): missing official fixing raises OutcomeUnavailable.

Seed: 20261325.
Route: native Q121 product expiry handoff + NativeFinancialStreamSessionV2 (WT=True).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.core.outcome_source import OutcomeUnavailable
from tests.q12116.test_live_product_handoff import (
    CALLER_BYTES,
    CALLER_SCHEMA,
    NativeFinancialStreamSessionV2,
    _actions,
    _balances,
    _client_views,
    _first_owner,
    _metrics,
    _restore,
    _rows,
    at_horizon,
    claims,
    config,
    live_product_suffix,
    product_reference,
    product_tape,
    submitted_clocks,
)

SEED = 20261325


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in ("balances", "claims", "settlements", "terminal_clocks", "metrics_equal"):
        if got[k] != exp[k]:
            return k
    return None


@pytest.mark.parametrize("cross", [False, True])
@pytest.mark.parametrize("cut", [16, 17])
@pytest.mark.parametrize("registered", [False, True])
def test_ag325_h1_expiry_handoff_exact_once_settlement_and_double_readback(
    request, cross: bool, cut: int, registered: bool
):
    source, whole, plan = product_tape(cut, cross, predeclared=registered)
    original = _first_owner(source, plan)
    assert original.native.status == ("UNPRICEABLE" if cut == 16 else "COMPLETE")
    prior = original.with_action_fx_basis((source,))
    options = config(prior, plan)
    root = live_product_suffix(prior, source, cut)
    tail = live_product_suffix(prior, whole, cut, new_products=not registered)
    with NativeFinancialStreamSessionV2(root, **options) as owner:
        assert _client_views(owner) == {}
        opening = owner.result()
        assert _balances(opening) == _balances(prior)
        assert [row["lots"] for row in _rows(opening, "account.terminal_positions")] == (
            [1, 1] if cut == 16 else [0, 0]
        )
        pkt = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, pkt, options) as owner:
        owner.append(tail, expected_generation=0)
        views = _client_views(owner)
        result = owner.result(finalize=True).with_action_fx_basis((root, tail))
        assert owner.continuation_work()["physical_suffix"].original_nonzero_fills == 0

    exp_views, expected = product_reference(whole, plan, cut)
    assert views == exp_views
    assert [views[at][0] for at in (20, 21, 31)] == [(0, 2), (0, 1), (0, 0)]
    m1 = _metrics(result)
    m2 = _metrics(result)
    em = _metrics(expected)
    settlements = [row for row in _rows(result, "account.operations") if row["kind"] == "PositionSettlement"]
    suffix_products = {row.event_id for row in whole.financial.product_bundle.events if row.available_at > cut}
    assert submitted_clocks(result, suffix_products) == submitted_clocks(expected, suffix_products)

    got = {
        "balances": {str(k): list(v) for k, v in sorted(_balances(result).items())},
        "claims": {str(k): list(v) for k, v in sorted(claims(result).items())},
        "settlements": len(settlements),
        "terminal_clocks": [row["completion"]["terminal_at_ns"] for row in _actions(result).values()],
        "metrics_equal": m1 == m2 == em,
    }
    exp = {
        "balances": {"(0, 0)": [111, 0, 0, 0], "(1, 0)": [95, 0, 0, 0]},
        "claims": {"2002": [5, 0, 0], "2003": [5, 0, 0]},
        "settlements": 2 if cut == 16 else 0,
        "terminal_clocks": [31, 32],
        "metrics_equal": True,
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["settlements"] += 1
    assert _first_diff(bad, exp) == "settlements"

    _record(
        {
            "round": "AG325",
            "test_id": request.node.nodeid,
            "hypothesis": "H1",
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"cross": cross, "cut": cut, "registered": registered},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("cross", [False, True])
def test_ag325_h1b_two_detached_boundaries_no_duplicate_settlement(request, cross: bool):
    source, whole, plan = product_tape(16, cross, predeclared=True)
    prior = _first_owner(source, plan).with_action_fx_basis((source,))
    middle = live_product_suffix(prior, at_horizon(whole, 17), 16)
    with NativeFinancialStreamSessionV2(middle, **config(prior, plan)) as owner:
        assert _client_views(owner) == {}
        booked = owner.result(finalize=True).with_action_fx_basis((middle,))
    assert claims(booked) == {2002: (5, 5, 0), 2003: (5, 5, 0)}
    assert _metrics(booked)["closed_count"] == 0
    tail = live_product_suffix(booked, whole, 17)
    with NativeFinancialStreamSessionV2(tail, **config(booked, plan)) as owner:
        actual_views = _client_views(owner)
        result = owner.result(finalize=True).with_action_fx_basis((tail,))
    exp_views, expected = product_reference(whole, plan, 17)
    assert actual_views == exp_views
    assert _balances(result) == _balances(expected) and _metrics(result) == _metrics(expected)
    assert not any(row["kind"] in ("PositionSettlement", "Release") for row in _rows(result, "account.operations"))
    _record(
        {
            "round": "AG325",
            "test_id": request.node.nodeid,
            "hypothesis": "H1b",
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"cross": cross},
        }
    )


def test_ag325_h2_reg_two_detached_boundaries(request):
    source, whole, plan = product_tape(16, True, predeclared=True)
    prior = _first_owner(source, plan).with_action_fx_basis((source,))
    middle = live_product_suffix(prior, at_horizon(whole, 17), 16)
    with NativeFinancialStreamSessionV2(middle, **config(prior, plan)) as owner:
        _client_views(owner)
        booked = owner.result(finalize=True).with_action_fx_basis((middle,))
    tail = live_product_suffix(booked, whole, 17)
    with NativeFinancialStreamSessionV2(tail, **config(booked, plan)) as owner:
        _client_views(owner)
        result = owner.result(finalize=True).with_action_fx_basis((tail,))
    _, expected = product_reference(whole, plan, 17)
    assert _balances(result) == _balances(expected)
    assert len(result.closed_outcomes()["closed_action"]["source"]["history"]["segments"]) == 3
    _record({"round": "AG325", "test_id": request.node.nodeid, "hypothesis": "H2", "kind": "regression", "tag": "ENGINE", "seed": SEED})


def test_ag325_h3_unpriced_without_official_fixing_guard(request):
    source, _, plan = product_tape(16, True, predeclared=False)
    data = source.financial
    products = replace(data.product_bundle, events=tuple(row for row in data.product_bundle.events if row.kind != "fixing"))
    source = replace(source, financial=replace(data, product_bundle=products))
    original = _first_owner(source, plan)
    assert original.native.status == "UNPRICEABLE"
    with pytest.raises(OutcomeUnavailable, match="complete original financial execution"):
        original.with_action_fx_basis((source,))
    _record({"round": "AG325", "test_id": request.node.nodeid, "hypothesis": "H3", "kind": "new", "tag": "GUARD", "seed": SEED, "expected": "OutcomeUnavailable"})
