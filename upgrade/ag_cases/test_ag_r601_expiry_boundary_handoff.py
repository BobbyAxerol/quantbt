"""AG601. expiry boundary handoff."""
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

SEED = 20261601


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
            fh.write(json.dumps(rec, sort_keys=False) + "\n")
    wp = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if wp:
        wpath = Path(wp)
        wpath.parent.mkdir(parents=True, exist_ok=True)
        rows = json.loads(wpath.read_text(encoding="utf-8")) if wpath.exists() else []
        hyp = rec["hypothesis"]
        rows.append({
            "round": "AG601",
            "test_id": rec["test_id"],
            "kind": "regression" if hyp == "H2" else "new",
            "layer": "GUARD" if hyp == "H3" else "ENGINE",
            "params": rec["params"],
            "clock": rec["clock"],
            "currency": "native_ticks",
            "got": rec["got"],
            "exp": rec["exp"],
            "fills": [],
            "exits": [],
            "raw_row_count": 0,
            "raw_total_lots": 0,
            "branch_evidence": rec["branch_evidence"],
        })
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _run_handoff(cross: bool, cut: int, registered: bool):
    source, whole, plan = product_tape(cut, cross, predeclared=registered)
    original = _first_owner(source, plan)
    prior = original.with_action_fx_basis((source,))
    options = config(prior, plan)
    root = live_product_suffix(prior, source, cut)
    tail = live_product_suffix(prior, whole, cut, new_products=not registered)
    with NativeFinancialStreamSessionV2(root, **options) as owner:
        assert _client_views(owner) == {}
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, packet, options) as owner:
        owner.append(tail, expected_generation=0)
        views = _client_views(owner)
        result = owner.result(finalize=True).with_action_fx_basis((root, tail))
        orig_fills = int(owner.continuation_work()["physical_suffix"].original_nonzero_fills)
    expected_views, expected = product_reference(whole, plan, cut)
    assert views == expected_views
    assert orig_fills == 0
    suffix_products = {row.event_id for row in whole.financial.product_bundle.events if row.available_at > cut}
    assert submitted_clocks(result, suffix_products) == submitted_clocks(expected, suffix_products)
    return original, result, expected


@pytest.mark.parametrize("cross", (False, True))
@pytest.mark.parametrize("cut", (16, 17))
@pytest.mark.parametrize("registered", (False, True))
def test_ag601_h1a_expiry_handoff_shadow_book(request, cross: bool, cut: int, registered: bool):
    original, result, expected = _run_handoff(cross, cut, registered)
    expiry_bookings = [r for r in _rows(result, "account.operations") if r["kind"] == "PositionSettlement"]
    bal_got = {f"{k[0]}_{k[1]}": [int(x) for x in v] for k, v in _balances(result).items()}
    bal_exp = {"0_0": [111, 0, 0, 0], "1_0": [95, 0, 0, 0]}
    clm_got = {str(k): [int(x) for x in v] for k, v in claims(result).items()}
    got = {
        "orig_status": str(original.native.status),
        "balances": bal_got,
        "claims": clm_got,
        "terms": [int(r["completion"]["terminal_at_ns"]) for r in _actions(result).values()],
        "bookings": len(expiry_bookings),
    }
    exp = {
        "orig_status": "UNPRICEABLE" if cut == 16 else "COMPLETE",
        "balances": bal_exp,
        "claims": {"2002": [5, 0, 0], "2003": [5, 0, 0]},
        "terms": [31, 32],
        "bookings": 2 if cut == 16 else 0,
    }
    assert _first_diff(got, exp) is None
    assert _metrics(result) == _metrics(expected)
    mut = deepcopy(got)
    mut["bookings"] += 1
    assert _first_diff(mut, exp) == "root.bookings"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"cross": cross, "cut": cut, "registered": registered},
        "clock": {"cut": cut},
        "got": got,
        "exp": exp,
        "branch_evidence": {"mut_check": "root.bookings"},
    })


@pytest.mark.parametrize("cross", (False, True))
def test_ag601_h1b_registered_flag_invariance(request, cross: bool):
    s0, _, _ = product_tape(16, cross, predeclared=False)
    s1, _, _ = product_tape(16, cross, predeclared=True)
    assert s0.financial.product_bundle != s1.financial.product_bundle
    _, r0, _ = _run_handoff(cross, 16, False)
    _, r1, _ = _run_handoff(cross, 16, True)
    g0 = {"bal": {f"{k[0]}_{k[1]}": [int(x) for x in v] for k, v in _balances(r0).items()}, "closed": int(_metrics(r0)["closed_count"])}
    g1 = {"bal": {f"{k[0]}_{k[1]}": [int(x) for x in v] for k, v in _balances(r1).items()}, "closed": int(_metrics(r1)["closed_count"])}
    assert _first_diff(g0, g1) is None
    mut = deepcopy(g0)
    mut["closed"] += 1
    assert _first_diff(mut, g1) == "root.closed"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"cross": cross},
        "clock": {"cut": 16},
        "got": g0,
        "exp": g1,
        "branch_evidence": {"future_input_diff": True, "mut_check": "root.closed"},
    })


@pytest.mark.parametrize("cross", (False, True))
def test_ag601_h2_regression_two_detached_boundaries(request, cross: bool):
    source, whole, plan = product_tape(16, cross, predeclared=True)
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
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"cross": cross},
        "clock": {"regression": "two_detached_boundaries"},
        "got": {"booked_claims": {str(k): [int(x) for x in v] for k, v in claims(booked).items()}},
        "exp": {"booked_claims": {"2002": [5, 5, 0], "2003": [5, 5, 0]}},
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize("cross", (False, True))
def test_ag601_h3_missing_official_fixing_guard(request, cross: bool):
    source, _, plan = product_tape(16, cross, predeclared=False)
    data = source.financial
    products = replace(data.product_bundle, events=tuple(r for r in data.product_bundle.events if r.kind != "fixing"))
    source = replace(source, financial=replace(data, product_bundle=products))
    original = _first_owner(source, plan)
    status = str(original.native.status)
    closed_st = str(original.closed_outcomes()["closed_action"]["status"])
    with pytest.raises(OutcomeUnavailable, match="complete original financial execution") as exc:
        original.with_action_fx_basis((source,))
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"cross": cross},
        "clock": {"guard": "missing_official_fixing"},
        "got": {"status": status, "closed_status": closed_st, "error_type": type(exc.value).__name__},
        "exp": {"status": "UNPRICEABLE", "closed_status": "unavailable", "error_type": "OutcomeUnavailable"},
        "branch_evidence": {"guard": "missing_official_fixing"},
    })
