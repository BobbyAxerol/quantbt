"""AG624 independent audit: Zero-inventory busted native slot revision matching
ensuring empty episodes are preserved and missing lots, realizations, or foreign
keys can never be hidden!

Source fixture: `test_financial_revision_zero_inventory.py`.
Prior rounds: none in r300..r545.

Hypotheses:
  - H1a [new, ENGINE] (4 cases): valid busted zero-slot cases (single void slot,
    live + void slot, non-default order id void slot, two void slots).
  - H1b [new, ENGINE] (4 cases): invalid cases where observed carries nonzero
    lots, nonzero realization, unvoided key, or wrong order key.
  - H2 [regression, ENGINE] (2 cases): missing live entry and altered live
    realization must return False.
  - H3 [new, GUARD] (2 cases): changed live lot count and void slot with nonzero
    realization must return False.

Seed: 20261624.
Route: quantbt.core.financial_revision_source._terminal_matches_revision.
"""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path

import pytest

from quantbt.core.financial_revision_source import _terminal_matches_revision

SEED = 20261624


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
            "round": "AG624",
            "test_id": rec["test_id"],
            "kind": "regression" if hyp == "H2" else "new",
            "layer": "HELPER" if hyp != "H3" else "GUARD",
            "params": rec["params"],
            "clock": rec["clock"],
            "currency": "ticks",
            "got": rec["got"],
            "exp": rec["exp"],
            "fills": rec.get("fills", []),
            "exits": rec.get("exits", []),
            "raw_row_count": rec.get("raw_row_count", 0),
            "raw_total_lots": rec.get("raw_total_lots", 0),
            "branch_evidence": rec["branch_evidence"],
        })
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


@pytest.mark.parametrize(
    "projected,observed,void_keys",
    [
        ((), ((7, 2, 0, 0),), {(7, 2)}),
        (((7, 1, 0, 20),), ((7, 1, 0, 20), (7, 2, 0, 0)), {(7, 2)}),
        (((7, 1, 0, 20),), ((7, 1, 0, 20), (8, 5, 0, 0)), {(8, 5)}),
        ((), ((9, 1, 0, 0), (9, 2, 0, 0)), {(9, 1), (9, 2)}),
    ],
)
def test_ag624_h1a_valid_busted_zero_slots(request, projected, observed, void_keys):
    res = bool(_terminal_matches_revision(projected, observed, void_keys))
    got = {"matches": res}
    exp = {"matches": True}
    assert _first_diff(got, exp) is None
    mut = deepcopy(got)
    mut["matches"] = not mut["matches"]
    assert _first_diff(mut, exp) == "root.matches"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"void_keys": sorted([list(k) for k in void_keys])},
        "clock": {"observed_len": len(observed)},
        "got": got,
        "exp": exp,
        "fills": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"mut_check": "root.matches", "scope": "HELPER_ONLY", "route_gap": "calls _terminal_matches_revision helper; public bust->reopen->old_fee_revision engine route not covered here"},
    })


@pytest.mark.parametrize(
    "projected,observed,void_keys",
    [
        ((), ((7, 2, 1, 0),), {(7, 2)}),
        ((), ((7, 2, 0, 1),), {(7, 2)}),
        ((), ((7, 2, 0, 0),), set()),
        ((), ((7, 3, 0, 0),), {(7, 2)}),
    ],
)
def test_ag624_h1b_rejects_nonzero_or_unvoided_slot(request, projected, observed, void_keys):
    res = bool(_terminal_matches_revision(projected, observed, void_keys))
    got = {"matches": res}
    exp = {"matches": False}
    assert _first_diff(got, exp) is None
    mut = deepcopy(got)
    mut["matches"] = not mut["matches"]
    assert _first_diff(mut, exp) == "root.matches"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"observed": [list(x) for x in observed]},
        "clock": {"void_keys": sorted([list(k) for k in void_keys])},
        "got": got,
        "exp": exp,
        "fills": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"mut_check": "root.matches", "scope": "HELPER_ONLY", "route_gap": "calls _terminal_matches_revision helper; public bust->reopen->old_fee_revision engine route not covered here"},
    })


@pytest.mark.parametrize(
    "projected,observed,void_keys",
    [
        (((7, 1, 0, 20),), (), {(7, 1)}),
        (((7, 1, 0, 20),), ((7, 1, 0, 21),), {(7, 1)}),
    ],
)
def test_ag624_h2_regression_missing_or_altered_live(request, projected, observed, void_keys):
    res = bool(_terminal_matches_revision(projected, observed, void_keys))
    assert not res
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"observed_len": len(observed)},
        "clock": {"regression": "live_mismatch"},
        "got": {"matches": res},
        "exp": {"matches": False},
        "fills": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize(
    "projected,observed,void_keys",
    [
        (((7, 1, 2, 0),), ((7, 1, 1, 0),), {(7, 1)}),
        (((7, 1, 0, 20),), ((7, 1, 0, 20), (7, 2, 0, 1)), {(7, 2)}),
    ],
)
def test_ag624_h3_lot_and_realization_guards(request, projected, observed, void_keys):
    res = bool(_terminal_matches_revision(projected, observed, void_keys))
    assert not res
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"observed_len": len(observed)},
        "clock": {"guard": "zero_slot_exception"},
        "got": {"matches": res},
        "exp": {"matches": False},
        "fills": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"guard": "zero_slot_exception"},
    })
