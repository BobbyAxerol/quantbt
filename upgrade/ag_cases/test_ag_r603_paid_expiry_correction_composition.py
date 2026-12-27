"""AG603. paid expiry correction composition."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from tests.q12116.test_expiry_correction_composition import (
    CALLER_BYTES,
    CALLER_SCHEMA,
    FX_CLOCKS,
    NativeFinancialStreamSessionV2,
    _balances,
    _first_owner,
    _metrics,
    _restore,
    _rows,
    assert_foreign_outcomes,
    claims,
    config,
    correction_reference,
    correction_suffix,
    known_book,
)
from tests.q12116.test_paid_expiry_correction_composition import paid_expiry_tape

SEED = 20261603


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
            "round": "AG603",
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


def _run_comp(cross: bool, hedged: bool, explicit: bool):
    source, whole, plan, cut = paid_expiry_tape(cross, hedged, explicit)
    prior = _first_owner(source, plan).with_action_fx_basis((source,))
    options = config(prior, plan)
    root, middle, tail = (correction_suffix(prior, whole, cut, at, False) for at in (cut, 20, 37))
    with NativeFinancialStreamSessionV2(root, **options) as owner:
        assert known_book(owner, cut) == {}
        owner.append(middle, expected_generation=0)
        first = known_book(owner, cut)
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    with _restore(root, packet, options) as owner:
        owner.append(tail, expected_generation=1, financial_clocks=FX_CLOCKS)
        rem = known_book(owner, 20)
        final = owner.result(finalize=True).with_action_fx_basis((root, middle, tail))
    views, expected = correction_reference(whole, plan, cut)
    assert first | rem == views
    assert _balances(final) == _balances(expected) and _metrics(final) == _metrics(expected)
    assert claims(final) == claims(expected)
    assert_foreign_outcomes(final, horizon=37, hedged=hedged)
    return final


@pytest.mark.parametrize("cross", (False, True))
@pytest.mark.parametrize("hedged", (False, True))
@pytest.mark.parametrize("explicit", (False, True))
def test_ag603_h1a_paid_expiry_reopens_original_claims(request, cross: bool, hedged: bool, explicit: bool):
    final = _run_comp(cross, hedged, explicit)
    rows = [r for r in _rows(final, "account.operations") if r["parent_row"] is None]
    revisions = [[int(r["settlement_id"]), int(r["previous_remaining"]), int(r["revised_remaining"])] for r in rows if r["kind"] == "ModeledSettlementRevisionV3"]
    got = {"revisions": revisions, "pos_settlement_cnt": sum(1 for r in rows if r["kind"] == "PositionSettlement")}
    exp = {"revisions": [[2002, 0, -5], [2003, 0, -5 if hedged else 5]], "pos_settlement_cnt": 0}
    assert _first_diff(got, exp) is None
    mut = deepcopy(got)
    mut["pos_settlement_cnt"] += 1
    assert _first_diff(mut, exp) == "root.pos_settlement_cnt"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"cross": cross, "hedged": hedged, "explicit": explicit},
        "clock": {"horizon": 37},
        "got": got,
        "exp": exp,
        "branch_evidence": {"mut_check": "root.pos_settlement_cnt"},
    })


@pytest.mark.parametrize("cross", (False, True))
def test_ag603_h1b_explicit_flag_invariance(request, cross: bool):
    s0, _, _, _ = paid_expiry_tape(cross, True, False)
    s1, _, _, _ = paid_expiry_tape(cross, True, True)
    assert s0 != s1
    f0 = _run_comp(cross, True, False)
    f1 = _run_comp(cross, True, True)
    g0 = {"bal": {f"{k[0]}_{k[1]}": [int(x) for x in v] for k, v in _balances(f0).items()}, "net": int(_metrics(f0)["net_pnl"])}
    g1 = {"bal": {f"{k[0]}_{k[1]}": [int(x) for x in v] for k, v in _balances(f1).items()}, "net": int(_metrics(f1)["net_pnl"])}
    assert _first_diff(g0, g1) is None
    mut = deepcopy(g0)
    mut["net"] += 1
    assert _first_diff(mut, g1) == "root.net"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"cross": cross},
        "clock": {"explicit": [False, True]},
        "got": g0,
        "exp": g1,
        "branch_evidence": {"future_input_diff": True, "mut_check": "root.net"},
    })


@pytest.mark.parametrize("cross", (False, True))
def test_ag603_h2_regression_mixed_paid_unpaid(request, cross: bool):
    source, whole, plan, cut = paid_expiry_tape(cross, True, False, mixed=True)
    prior = _first_owner(source, plan).with_action_fx_basis((source,))
    root, mid, tail = (correction_suffix(prior, whole, cut, at, False) for at in (cut, 20, 37))
    with NativeFinancialStreamSessionV2(root, **config(prior, plan)) as owner:
        known_book(owner, cut)
        mid_claims_pre = {str(k): [int(x) for x in v] for k, v in claims(owner.result()).items()}
        owner.append(mid, expected_generation=0)
        known_book(owner, cut)
        mid_claims_post = {str(k): [int(x) for x in v] for k, v in claims(owner.result()).items()}
        owner.append(tail, expected_generation=1, financial_clocks=FX_CLOCKS)
        known_book(owner, 20)
        final = owner.result(finalize=True).with_action_fx_basis((root, mid, tail))
    assert_foreign_outcomes(final, horizon=37, hedged=True)
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"cross": cross},
        "clock": {"regression": "mixed_paid_unpaid"},
        "got": {"pre": mid_claims_pre, "post": mid_claims_post},
        "exp": {"pre": {"2002": [5, 3, 0]}, "post": {"2002": [0, -2, 1], "2003": [-10, -5, 1]}},
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize("invalid", ("missing-authority", "early-payment"))
def test_ag603_h3_dormant_claim_guard(request, invalid: str):
    source, whole, plan, cut = paid_expiry_tape(True, True, False)
    prior = _first_owner(source, plan).with_action_fx_basis((source,))
    root, mid = (correction_suffix(prior, whole, cut, at, False) for at in (cut, 20))
    fin = mid.financial
    if invalid == "missing-authority":
        events = tuple(r for r in fin.product_bundle.events if r.event_id != 2051)
        bad = replace(fin, product_bundle=replace(fin.product_bundle, events=events))
        reason = "execution after the imported native product trading boundary|UnsupportedCorrection"
    else:
        payment = next(r for r in whole.financial.product_bundle.events if r.event_id == 2052)
        payment = replace(payment, economic_at=20, available_at=20, payload=(2002, 1))
        bad = replace(fin, product_bundle=replace(fin.product_bundle, events=(payment,)), order_bundle=replace(fin.order_bundle, recorded_reports=()))
        reason = "imported product settlement overpayment"
    with NativeFinancialStreamSessionV2(root, **config(prior, plan)) as owner:
        state = owner.state()
        with pytest.raises(ValueError, match=reason) as exc:
            owner.append(replace(mid, financial=bad), expected_generation=0)
        unchanged = owner.state() == state
    assert unchanged
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"invalid": invalid},
        "clock": {"guard": invalid},
        "got": {"error_type": type(exc.value).__name__, "state_unchanged": unchanged},
        "exp": {"error_type": "ValueError", "state_unchanged": True},
        "branch_evidence": {"guard": invalid},
    })
