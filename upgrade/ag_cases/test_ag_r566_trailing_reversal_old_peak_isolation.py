"""AG566. trailing reversal old peak isolation."""
from __future__ import annotations

from copy import deepcopy
from fractions import Fraction
import json
import os
from pathlib import Path

import numpy as np
import pytest

from quantbt import IntrabarIntentTape, QuantBTEndpoint
from quantbt.core.intrabar_reference import IntrabarLevelMode

from tests.q12116.test_resolution_chronology import COSTS, RUNTIMES, SYMBOL, reduced, tape

SEED = 20261566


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
            "round": "AG566",
            "test_id": rec["test_id"],
            "kind": "regression" if hyp == "H2" else "new",
            "layer": "GUARD" if hyp == "H3" else "ENGINE",
            "params": rec["params"],
            "clock": rec["clock"],
            "currency": "USD_1000",
            "got": rec["got"],
            "exp": rec["exp"],
            "fills": rec["fills"],
            "exits": [],
            "raw_row_count": rec["raw_row_count"],
            "raw_total_lots": rec["raw_total_lots"],
            "branch_evidence": rec["branch_evidence"],
        })
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _run_rev(runtime, path: str, side: int, old_peak: int, *, gap: bool = False, anchor: int = 103):
    stop = anchor + 4
    last = stop + 3 if gap else anchor
    frame = reduced(
        tape(((100, 110), (110, old_peak, 110), (110, anchor), (last, stop + 4)), side), 60
    )
    mode = IntrabarLevelMode.PRICE_DISTANCE
    intent = IntrabarIntentTape.from_arrays(
        entry_side=[side, 0, -side, 0, 0],
        entry_size=[4, 0, 2, 0, 0],
        trailing_value=[np.nan, 5, np.nan, 4, np.nan],
        level_mode=mode,
    )
    res = QuantBTEndpoint.intrabar_bracket_chronological(
        path=path, backend=runtime, level_mode=mode, tick_size=1.0, qty_step=1.0,
        maintenance_ratio=0.0, slippage_bps=0.0, **dict(COSTS, fee_rate=1 / 256),
    ).simulate(data=frame, symbols=[SYMBOL], intent=intent)
    return frame, res


@pytest.mark.parametrize("runtime", RUNTIMES)
@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("old_peak", [109, 111, 114])
def test_ag566_h1a_reversal_old_peak_isolation(
    request, runtime, path: str, side: int, old_peak: int
):
    # Note: keep old_peak <= 114 with trail distance 5 so stop is 104/106/109 (strictly < Open=110!)
    _, res = _run_rev(runtime, path, side, old_peak, gap=False, anchor=103)
    reverse = 100 + 10 * side
    exit_px = 100 + side * 7
    exp_fills = [
        [side * 4, 100],
        [-side * 4, reverse],
        [-side * 2, reverse],
        [side * 2, exit_px],
    ]
    fee_f = sum(Fraction(abs(q) * p, 256) for q, p in exp_fills)
    eq_f = Fraction(1000) - sum(Fraction(q * p) for q, p in exp_fills) - fee_f
    got = {
        "fills": [[int(f.side * f.qty), int(f.price)] for f in res.fills],
        "positions": [int(x) for x in res.positions.iloc[:, 0].tolist()],
        "fees": round(float(res.fees.sum()), 10),
        "equity": round(float(res.equity.iloc[-1]), 10),
    }
    exp = {
        "fills": exp_fills,
        "positions": [0, 4 * side, 4 * side, -2 * side, 0],
        "fees": round(float(fee_f), 10),
        "equity": round(float(eq_f), 10),
    }
    assert _first_diff(got, exp) is None, f"mismatch {_first_diff(got, exp)}: got={got} exp={exp}"
    mut = deepcopy(got)
    mut["positions"][3] += 1
    assert _first_diff(mut, exp) == "root.positions[3]"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"runtime": str(runtime), "path": path, "side": side, "old_peak": old_peak},
        "clock": {"reversal_bar": 2, "anchor": 103, "new_stop": 107},
        "got": got,
        "exp": exp,
        "fills": got["fills"],
        "raw_row_count": len(got["fills"]),
        "raw_total_lots": sum(abs(r[0]) for r in got["fills"]),
        "branch_evidence": {"old_trail_not_inherited": True, "mut_check": "root.positions[3]"},
    })


@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("gap", [False, True])
def test_ag566_h1b_old_peak_divergence_invariance(request, side: int, gap: bool):
    f_a, r_a = _run_rev(RUNTIMES[0], "OHLC", side, 109, gap=gap, anchor=103)
    f_b, r_b = _run_rev(RUNTIMES[0], "OHLC", side, 114, gap=gap, anchor=103)
    assert not f_a.equals(f_b)
    g_a = {"fills": [[int(f.side * f.qty), int(f.price)] for f in r_a.fills], "eq": round(float(r_a.equity.iloc[-1]), 10)}
    g_b = {"fills": [[int(f.side * f.qty), int(f.price)] for f in r_b.fills], "eq": round(float(r_b.equity.iloc[-1]), 10)}
    assert _first_diff(g_a, g_b) is None
    mut = deepcopy(g_a)
    mut["eq"] += 1.0
    assert _first_diff(mut, g_b) == "root.eq"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"side": side, "gap": gap},
        "clock": {"old_peaks": [109, 114]},
        "got": g_a,
        "exp": g_b,
        "fills": g_a["fills"],
        "raw_row_count": len(g_a["fills"]),
        "raw_total_lots": sum(abs(r[0]) for r in g_a["fills"]),
        "branch_evidence": {"input_diff": True, "mut_check": "root.eq"},
    })


@pytest.mark.parametrize("anchor", [101, 107])
def test_ag566_h2_regression_reversal_gap(request, anchor: int):
    _, res = _run_rev(RUNTIMES[0], "OHLC", 1, 109, gap=True, anchor=anchor)
    got_pos = [int(x) for x in res.positions.iloc[:, 0].tolist()]
    got_fills = [[int(f.side * f.qty), int(f.price)] for f in res.fills]
    assert got_pos == [0, 4, 4, -2, 0]
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"anchor": anchor},
        "clock": {"regression": "gap_true"},
        "got": {"final_pos": got_pos[-1]},
        "exp": {"final_pos": 0},
        "fills": got_fills,
        "raw_row_count": len(got_fills),
        "raw_total_lots": sum(abs(r[0]) for r in got_fills),
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize("bad_mode", ["trailing_len_mismatch", "bad_path"])
def test_ag566_h3_guards_with_nearest_valid(request, bad_mode: str):
    if bad_mode == "trailing_len_mismatch":
        with pytest.raises(ValueError, match="trailing_value must have the same length as entry_side") as exc:
            IntrabarIntentTape.from_arrays(entry_side=[1, 0], entry_size=[1, 0], trailing_value=[5.0], level_mode=IntrabarLevelMode.PRICE_DISTANCE)
    else:
        with pytest.raises((ValueError, TypeError)) as exc:
            QuantBTEndpoint.intrabar_bracket_chronological(path="INVALID", backend=RUNTIMES[0], level_mode=IntrabarLevelMode.PRICE_DISTANCE, tick_size=1.0, qty_step=1.0, maintenance_ratio=0.0, slippage_bps=0.0, **dict(COSTS, fee_rate=1 / 256))
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"bad_mode": bad_mode},
        "clock": {"guard": bad_mode},
        "got": {"error_type": type(exc.value).__name__},
        "exp": {"rejected": True},
        "fills": [],
        "raw_row_count": 0,
        "raw_total_lots": 0,
        "branch_evidence": {"guard": bad_mode},
    })
