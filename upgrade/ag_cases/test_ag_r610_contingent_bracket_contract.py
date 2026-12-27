"""AG610. contingent bracket contract."""
from __future__ import annotations

from copy import deepcopy
from decimal import Decimal, Inexact, Rounded, localcontext
from fractions import Fraction
import json
from math import ceil, floor
import os
from pathlib import Path

import pytest

from quantbt.contracts._shared import ContractError
from quantbt.contracts.contingent import (
    LevelSpecV1,
    QuantitySpecV1,
    allocate_targets_v1,
    resolve_level_v1,
)
from quantbt.contracts.numeric import RoundingMode

SEED = 20261610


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
            "round": "AG610",
            "test_id": rec["test_id"],
            "kind": "regression" if hyp == "H2" else "new",
            "layer": "GUARD" if hyp == "H3" else "ENGINE",
            "params": rec["params"],
            "clock": rec["clock"],
            "currency": "ticks",
            "got": rec["got"],
            "exp": rec["exp"],
            "fills": [],
            "exits": [],
            "raw_row_count": 0,
            "raw_total_lots": 0,
            "branch_evidence": rec["branch_evidence"],
        })
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _oracle_round(v: Fraction, mode: str):
    if mode == "exact":
        return v.numerator if v.denominator == 1 else None
    if mode == "floor":
        return floor(v)
    if mode == "ceiling":
        return ceil(v)
    return int(v) if mode == "toward_zero" else round(v)


@pytest.mark.parametrize("num", [211, 213])
@pytest.mark.parametrize("mode", ["floor", "ceiling", "toward_zero", "half_even", "exact"])
@pytest.mark.parametrize("profit", [False, True])
def test_ag610_h1a_fractional_anchor_rounding(request, num: int, mode: str, profit: bool):
    spec = LevelSpecV1("distance_ticks", 3)
    val = Fraction(num, 2) + (3 if profit else -3)
    exp_tick = _oracle_round(val, mode)
    if exp_tick is None:
        with pytest.raises(ContractError) as exc:
            resolve_level_v1(spec, anchor_numerator=num, anchor_denominator=2, entry_side=1, is_profit=profit, rounding=RoundingMode(mode))
        got = {"code": str(exc.value.code), "tick": None}
        exp = {"code": "OFF_GRID", "tick": None}
    else:
        res = resolve_level_v1(spec, anchor_numerator=num, anchor_denominator=2, entry_side=1, is_profit=profit, rounding=RoundingMode(mode))
        got = {"code": None, "tick": int(res)}
        exp = {"code": None, "tick": int(exp_tick)}
    assert _first_diff(got, exp) is None
    mut = deepcopy(got)
    mut["tick"] = 0 if mut["tick"] is None else mut["tick"] + 1
    assert _first_diff(mut, exp) == ("root.tick(type:int!=NoneType)" if exp["tick"] is None else "root.tick")
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"num": num, "mode": mode, "profit": profit},
        "clock": {"rounding": mode},
        "got": got,
        "exp": exp,
        "branch_evidence": {"mut_check": "root.tick"},
    })


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("profit", [False, True])
def test_ag610_h1b_decimal_context_invariance(request, side: int, profit: bool):
    spec = LevelSpecV1("fraction", 1, 5)
    with localcontext() as c2:
        c2.prec = 2
        c2.traps[Inexact] = c2.traps[Rounded] = True
        r2 = int(resolve_level_v1(spec, anchor_numerator=110, anchor_denominator=1, entry_side=side, is_profit=profit, rounding=RoundingMode.EXACT))
    with localcontext() as c28:
        c28.prec = 28
        r28 = int(resolve_level_v1(spec, anchor_numerator=110, anchor_denominator=1, entry_side=side, is_profit=profit, rounding=RoundingMode.EXACT))
    assert r2 == r28
    got, exp = {"prec2": r2}, {"prec2": r28}
    mut = deepcopy(got)
    mut["prec2"] += 1
    assert _first_diff(mut, exp) == "root.prec2"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"side": side, "profit": profit},
        "clock": {"precs": [2, 28]},
        "got": got,
        "exp": exp,
        "branch_evidence": {"mut_check": "root.prec2"},
    })


@pytest.mark.parametrize("actual,exp_lots,exp_run", [(7, [1, 1, 1, 1], 3), (10, [2, 2, 2, 2], 2)])
def test_ag610_h2_regression_actual_allocation(request, actual: int, exp_lots: list[int], exp_run: int):
    res = allocate_targets_v1(actual, (QuantitySpecV1("share", 1, 5),) * 4)
    got = {"lots": list(res.target_lots), "runner": int(res.runner_lots)}
    exp = {"lots": exp_lots, "runner": exp_run}
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"actual": actual},
        "clock": {"regression": "allocate_targets_v1"},
        "got": got,
        "exp": exp,
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize("case", ["oversub", "off_grid"])
def test_ag610_h3_contract_guards(request, case: str):
    if case == "oversub":
        with pytest.raises(ContractError, match="TARGET_OVERSUBSCRIPTION") as exc:
            allocate_targets_v1(1, (QuantitySpecV1("share", 3, 5), QuantitySpecV1("share", 3, 5)))
        exp_code = "TARGET_OVERSUBSCRIPTION"
    else:
        with pytest.raises(ContractError, match="OFF_GRID") as exc:
            resolve_level_v1(LevelSpecV1("distance_ticks", 3), anchor_numerator=213, anchor_denominator=2, entry_side=1, is_profit=True, rounding=RoundingMode.EXACT)
        exp_code = "OFF_GRID"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"case": case},
        "clock": {"guard": exp_code},
        "got": {"code": str(exc.value.code)},
        "exp": {"code": exp_code},
        "branch_evidence": {"guard": exp_code},
    })


@pytest.mark.parametrize("dist", [3, 4])
def test_ag610_h1c_same_vwap_diff_first_fill_and_mid_touch_gap(request, dist: int):
    # Sequence A: (100, 4), (110, 6) -> first fill VWAP=100, final VWAP=1060/10=106.
    # Sequence B: (103, 5), (109, 5) -> first fill VWAP=103, final VWAP=1060/10=106.
    # Mid-touch at 103 hits A's TP (for dist=3) after fill 1 while B stays open,
    # even though both sequences converge to identical final VWAP=106!
    spec = LevelSpecV1("distance_ticks", dist)
    a1_tp = int(resolve_level_v1(spec, anchor_numerator=100, anchor_denominator=1, entry_side=1, is_profit=True, rounding=RoundingMode.EXACT))
    b1_tp = int(resolve_level_v1(spec, anchor_numerator=103, anchor_denominator=1, entry_side=1, is_profit=True, rounding=RoundingMode.EXACT))
    a_vwap_num, a_den = 4 * 100 + 6 * 110, 10
    b_vwap_num, b_den = 5 * 103 + 5 * 109, 10
    a2_tp = int(resolve_level_v1(spec, anchor_numerator=a_vwap_num, anchor_denominator=a_den, entry_side=1, is_profit=True, rounding=RoundingMode.EXACT))
    b2_tp = int(resolve_level_v1(spec, anchor_numerator=b_vwap_num, anchor_denominator=b_den, entry_side=1, is_profit=True, rounding=RoundingMode.EXACT))
    got = {"a1_tp": a1_tp, "b1_tp": b1_tp, "a2_tp": a2_tp, "b2_tp": b2_tp}
    exp = {"a1_tp": 100 + dist, "b1_tp": 103 + dist, "a2_tp": 106 + dist, "b2_tp": 106 + dist}
    assert _first_diff(got, exp) is None
    assert a1_tp != b1_tp and a2_tp == b2_tp
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1c",
        "params": {"dist": dist, "seq_a": [[100, 4], [110, 6]], "seq_b": [[103, 5], [109, 5]]},
        "clock": {"mid_touch_px": 103},
        "got": got,
        "exp": exp,
        "branch_evidence": {
            "route_gap": "quantbt.contracts.contingent is pure rational contract; intrabar touch execution between fills is not simulated by this module",
            "a1_hit_at_103": a1_tp <= 103,
            "b1_hit_at_103": b1_tp <= 103,
        },
    })
