"""AG575. definition fee collision epoch3."""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import balances
from tests.liquidity_q12109.test_public_depth import fills

from tests.q12116.test_definition_fee_collision import timed_book
from tests.q12116.test_spot_liability_frontier import replay

SEED = 20261575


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
            "round": "AG575",
            "test_id": rec["test_id"],
            "kind": "regression" if hyp == "H2" else "new",
            "layer": "GUARD" if hyp == "H3" else "ENGINE",
            "params": rec["params"],
            "clock": rec["clock"],
            "currency": "native_ticks",
            "got": rec["got"],
            "exp": rec["exp"],
            "fills": rec["fills"],
            "exits": [],
            "raw_row_count": rec["raw_row_count"],
            "raw_total_lots": rec["raw_total_lots"],
            "branch_evidence": rec["branch_evidence"],
        })
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


@pytest.mark.parametrize("kind", ["tick", "band", "alias"])
@pytest.mark.parametrize("observed", [6, 7, 8])
@pytest.mark.parametrize("tif", ["ioc", "fok"])
def test_ag575_h1a_definition_fee_collision_authority(
    request, kind: str, observed: int, tif: str
):
    raw = timed_book(kind, observed, tif=tif, follow=False)
    out = replay(raw, 9)
    fls = [[int(o), int(p), int(l)] for o, p, l in fills(out)]
    # New definition activates at econ=7; alias keeps authority unconditionally.
    # For tick/band, epoch-2 reset snapshot qualifies iff observed >= 7!
    qualified = (kind == "alias") or (observed >= 7)
    exp_fills = [[10, 100, 1]] + ([[17, 105, 1]] if qualified else [])
    got = {"fills": fls, "qualified": any(o == 17 for o, _, _ in fls), "nav": int(out.nav)}
    exp_fee = 3 + (1 if qualified else 0)
    exp = {"fills": exp_fills, "qualified": qualified, "nav": 600 - exp_fee - (5 if qualified else 0)}
    assert _first_diff(got, exp) is None, f"mismatch {_first_diff(got, exp)}: got={got} exp={exp}"
    mut = deepcopy(got)
    mut["nav"] += 1
    assert _first_diff(mut, exp) == "root.nav"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"kind": kind, "observed": observed, "tif": tif},
        "clock": {"def_econ": 7, "fee_avail": 8, "snap_obs": observed, "ord17": 11},
        "got": got,
        "exp": exp,
        "fills": fls,
        "raw_row_count": len(fls),
        "raw_total_lots": sum(r[2] for r in fls),
        "branch_evidence": {"mut_check": "root.nav"},
    })


@pytest.mark.parametrize("kind", ["tick", "band"])
@pytest.mark.parametrize("observed", [6, 8])
def test_ag575_h1b_epoch3_reset_prefix_invariance(request, kind: str, observed: int):
    r_no = timed_book(kind, observed, tif="ioc", follow=False)
    r_yes = timed_book(kind, observed, tif="ioc", follow=True)
    assert len(r_no.order_bundle.liquidity_bundle.events) < len(r_yes.order_bundle.liquidity_bundle.events)
    o_no, o_yes = replay(r_no, 9), replay(r_yes, 9)
    f_no = [[int(o), int(p), int(l)] for o, p, l in fills(o_no) if o != 18]
    f_yes = [[int(o), int(p), int(l)] for o, p, l in fills(o_yes) if o != 18]
    assert _first_diff(f_no, f_yes) is None
    mut = deepcopy(f_no)
    mut[0][2] += 1
    assert _first_diff(mut, f_yes) == "root[0][2]"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"kind": kind, "observed": observed},
        "clock": {"ep3_reset": 12},
        "got": {"prefix_fills": f_no},
        "exp": {"prefix_fills": f_yes},
        "fills": f_no,
        "raw_row_count": len(f_no),
        "raw_total_lots": sum(r[2] for r in f_no),
        "branch_evidence": {"future_input_diff": True, "mut_check": "root[0][2]"},
    })


@pytest.mark.parametrize("observed", [6, 7])
def test_ag575_h2_regression_ep3_restores_authority(request, observed: int):
    out = replay(timed_book("tick", observed, tif="ioc", follow=True), 9)
    actual_fills = [[int(o), int(p), int(l)] for o, p, l in fills(out)]
    has18 = any(o == 18 for o, _, _ in actual_fills)
    has17 = any(o == 17 for o, _, _ in actual_fills)
    assert has18
    assert has17 == (observed >= 7)
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"observed": observed},
        "clock": {"regression": "ep3_restores_authority"},
        "got": {"ord18_filled": has18, "ord17_filled": has17},
        "exp": {"ord18_filled": True, "ord17_filled": observed >= 7},
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(r[2] for r in actual_fills),
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize("kind,exp_q", [("tick", False), ("alias", True)])
def test_ag575_h3_pre_activation_observed6_guard(request, kind: str, exp_q: bool):
    out = replay(timed_book(kind, 6, tif="fok", follow=False), 9)
    actual_fills = [[int(o), int(p), int(l)] for o, p, l in fills(out)]
    has17 = any(o == 17 for o, _, _ in actual_fills)
    assert has17 == exp_q
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"kind": kind},
        "clock": {"guard": "pre_activation_obs6"},
        "got": {"ord17_filled": has17},
        "exp": {"ord17_filled": exp_q},
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(r[2] for r in actual_fills),
        "branch_evidence": {"guard": True},
    })
