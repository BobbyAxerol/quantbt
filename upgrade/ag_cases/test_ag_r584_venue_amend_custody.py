"""AG584. venue amend custody."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.adapters.venue_order_effects import modeled_amend_quantity, observed_amend_effect
from quantbt.contracts._shared import ContractError

from tests.q12116.test_venue_amend_custody import increase
from tests.q12116.test_venue_order_effects import effect
from tests.q12116.test_venue_revision_grid import VENUES

SEED = 20261584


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
            "round": "AG584",
            "test_id": rec["test_id"],
            "kind": "regression" if hyp == "H2" else "new",
            "layer": "GUARD" if hyp == "H3" else "ENGINE",
            "params": rec["params"],
            "clock": rec["clock"],
            "currency": "lots",
            "got": rec["got"],
            "exp": rec["exp"],
            "fills": [],
            "exits": [],
            "raw_row_count": 0,
            "raw_total_lots": 0,
            "branch_evidence": rec["branch_evidence"],
        })
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


@pytest.mark.parametrize("venue,adapter", VENUES)
@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize(
    "state,filled,leaves,revision,valid",
    [
        ("REJECTED", 3, 1, 7, True),
        ("REJECTED", 3, 5, 8, False),
        ("FILLED", 8, 0, 8, True),
        ("WORKING", 3, 5, 8, True),
    ],
)
def test_ag584_h1a_rejected_or_unrevised_authority(
    request, venue: str, adapter, side: int, state: str, filled: int, leaves: int, revision: int, valid: bool
):
    edit = increase(venue, adapter, side)
    row = effect(edit.context, request_id="17", revision=revision, state=state, filled_lots=filled, working_lots=leaves)
    pre = observed_amend_effect(edit, row, cutoff_ns=19)
    assert pre is None
    if valid:
        post = observed_amend_effect(edit, row, cutoff_ns=20)
        assert post == row
        got = {"pre_none": True, "accepted": True, "revision": int(post.revision)}
        exp = {"pre_none": True, "accepted": True, "revision": revision}
    else:
        with pytest.raises(ContractError, match="AMEND_EFFECT_QUANTITY"):
            observed_amend_effect(edit, row, cutoff_ns=20)
        got = {"pre_none": True, "accepted": False, "revision": revision}
        exp = {"pre_none": True, "accepted": False, "revision": revision}
    assert _first_diff(got, exp) is None
    mut = deepcopy(got)
    mut["accepted"] = not mut["accepted"]
    assert _first_diff(mut, exp) == "root.accepted"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"venue": venue, "side": side, "state": state, "revision": revision},
        "clock": {"pre": 19, "post": 20},
        "got": got,
        "exp": exp,
        "branch_evidence": {"valid": valid, "mut_check": "root.accepted"},
    })


@pytest.mark.parametrize("venue,adapter", VENUES[:2])
def test_ag584_h1b_pre_effect_cutoff_invariance(request, venue: str, adapter):
    edit = increase(venue, adapter, 1)
    r_ok = effect(edit.context, request_id="17", revision=8, state="WORKING", filled_lots=3, working_lots=5)
    r_bad = effect(edit.context, request_id="17", revision=8, state="REJECTED", filled_lots=3, working_lots=5)
    assert r_ok != r_bad
    g1 = {"pre_18": observed_amend_effect(edit, r_ok, cutoff_ns=18) is None, "pre_19": observed_amend_effect(edit, r_ok, cutoff_ns=19) is None}
    g2 = {"pre_18": observed_amend_effect(edit, r_bad, cutoff_ns=18) is None, "pre_19": observed_amend_effect(edit, r_bad, cutoff_ns=19) is None}
    assert _first_diff(g1, g2) is None
    mut = deepcopy(g1)
    mut["pre_19"] = False
    assert _first_diff(mut, g2) == "root.pre_19"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"venue": venue},
        "clock": {"cutoffs": [18, 19]},
        "got": g1,
        "exp": g2,
        "branch_evidence": {"future_input_diff": True, "mut_check": "root.pre_19"},
    })


@pytest.mark.parametrize("venue,adapter", VENUES[:2])
def test_ag584_h2_regression_canceled_rev8(request, venue: str, adapter):
    edit = increase(venue, adapter, 1)
    row = effect(edit.context, request_id="17", revision=8, state="CANCELED", filled_lots=6, working_lots=0)
    got_row = observed_amend_effect(edit, row, cutoff_ns=20)
    assert got_row == row
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"venue": venue},
        "clock": {"regression": "canceled_rev8"},
        "got": {"matched": got_row == row, "state": got_row.state},
        "exp": {"matched": True, "state": "CANCELED"},
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize("field,value", [("requested_total", 15), ("route", "wrong"), ("request_id", "21")])
def test_ag584_h3_wire_identity_drift_guard(request, field: str, value):
    venue, adapter = VENUES[0]
    original = increase(venue, adapter, 1)
    assert modeled_amend_quantity(original, cumulative_at_effect=3) == ("WORKING", 3, 5)
    with pytest.raises(ValueError, match="differs from its typed request") as e1:
        replace(original, **{field: value})
    row = effect(original.context, request_id="21", working_lots=12)
    with pytest.raises(ValueError, match="differs|mismatch|request|venue|amend") as e2:
        observed_amend_effect(original, row, cutoff_ns=20)
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"field": field, "value": value},
        "clock": {"guard": "wire_drift"},
        "got": {"errors": [type(e1.value).__name__, type(e2.value).__name__]},
        "exp": {"errors": ["ValueError", "ValueError"]},
        "branch_evidence": {"guard": f"drift:{field}", "ctor_err": str(e1.value), "obs_err": str(e2.value)},
    })
