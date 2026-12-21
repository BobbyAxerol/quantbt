"""AG490. Close-based trailing and reversal across three intrabar implementations."""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path

import numpy as np
import pytest

from quantbt import IntrabarIntentTape, QuantBTEndpoint
from quantbt.core.intrabar_reference import IntrabarLevelMode
from tests.q12116.test_resolution_chronology import COSTS, RUNTIMES, SYMBOL, reduced, tape

SEED = 20261490


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _first_diff(a, b, path="root"):
    if type(a) is not type(b):
        return f"{path}: type {type(a).__name__} != {type(b).__name__} ({a!r} vs {b!r})"
    if isinstance(a, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                return f"{path}.{k}: missing"
            d = _first_diff(a[k], b[k], f"{path}.{k}")
            if d:
                return d
        return None
    if isinstance(a, list):
        if len(a) != len(b):
            return f"{path}: len {len(a)} != {len(b)}"
        for i, (x, y) in enumerate(zip(a, b)):
            d = _first_diff(x, y, f"{path}[{i}]")
            if d:
                return d
        return None
    if a != b:
        return f"{path}: {a!r} != {b!r}"
    return None


def _run_reversal(runtime: str, path: str, side: int, old_ext: int, probe: int, *, gap_bar4: bool = False, bar5_px: int = 112):
    rev_open = 114
    anchor = 104
    m1 = (100, old_ext)
    m2 = (old_ext, old_ext - 1, old_ext)
    m3 = (rev_open, anchor)
    m4 = (probe, probe) if gap_bar4 else (anchor, probe)
    m5 = (bar5_px, bar5_px)
    frame = reduced(tape((m1, m2, m3, m4, m5), side), 60)
    mode = IntrabarLevelMode.PRICE_DISTANCE
    intent = IntrabarIntentTape.from_arrays(
        entry_side=[side, 0, -side, 0, 0, 0],
        entry_size=[4, 0, 2, 0, 0, 0],
        trailing_value=[np.nan, 5, np.nan, 4, np.nan, np.nan],
        level_mode=mode,
    )
    res = QuantBTEndpoint.intrabar_bracket_chronological(
        path=path,
        backend=runtime,
        level_mode=mode,
        tick_size=1.0,
        qty_step=1.0,
        maintenance_ratio=0.0,
        slippage_bps=0.0,
        **dict(COSTS, fee_rate=1 / 256),
    ).simulate(data=frame, symbols=[SYMBOL], intent=intent)
    return frame, res


def _oracle_reversal(side: int, probe: int, *, gap_bar4: bool = False, bar5_px: int = 112):
    rev_px = 100 + side * 14
    stop = 108
    if probe < stop:
        exit_px = 100 + side * (bar5_px - 100)
        exit_bar4_pos = -2.0 * side
    else:
        raw_exit = probe if gap_bar4 else stop
        exit_px = 100 + side * (raw_exit - 100)
        exit_bar4_pos = 0.0
    exp_fills = [
        [float(side * 4), 100.0],
        [float(-side * 4), float(rev_px)],
        [float(-side * 2), float(rev_px)],
        [float(side * 2), float(exit_px)],
    ]
    exp_pos = [0.0, 4.0 * side, 4.0 * side, -2.0 * side, exit_bar4_pos, 0.0]
    exp_fee = sum(abs(q) * p for q, p in exp_fills) / 256.0
    exp_eq = 1000.0 - sum(q * p for q, p in exp_fills) - exp_fee
    return exp_fills, exp_pos, exp_fee, exp_eq


@pytest.mark.parametrize(
    "runtime,path,old_ext,side,probe",
    [
        (rt, "OHLC", ext, s, p)
        for rt in RUNTIMES
        for ext in (110, 112)
        for s in (1, -1)
        for p in (107, 108, 109)
    ]
    + [("rust", "OLHC", 110, s, p) for s in (1, -1) for p in (107, 108)],
)
def test_ag490_h1a_gap_reversal_safe_old_ext_and_1tick_trail(
    request, runtime: str, path: str, old_ext: int, side: int, probe: int
):
    _, res = _run_reversal(runtime, path, side, old_ext, probe)
    got_fills = [[float(f.side * f.qty), float(f.price)] for f in res.fills]
    got_pos = [float(x) for x in res.positions.iloc[:, 0].tolist()]
    got_fee = float(res.fees.sum())
    got_eq = float(res.equity.iloc[-1])
    exp_fills, exp_pos, exp_fee, exp_eq = _oracle_reversal(side, probe)
    assert got_fills == exp_fills
    assert got_pos == exp_pos
    assert got_fee == exp_fee
    assert got_eq == exp_eq
    _record(
        {
            "round": "AG490",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"runtime": runtime, "path": path, "old_ext": old_ext, "side": side, "probe": probe, "stop": 108},
            "clock": {"bars": 6, "rev_bar": 3, "trail_bar": 4, "fallback_bar": 5},
            "currency": "quote_float_dyadic",
            "got": {"fills": got_fills, "positions": got_pos, "fees": got_fee, "equity": got_eq},
            "exp": {"fills": exp_fills, "positions": exp_pos, "fees": exp_fee, "equity": exp_eq},
        }
    )


@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("probe", [107, 108, 109])
def test_ag490_h1b_gap_bar4_future_invariance_and_mutation(
    request, side: int, probe: int
):
    _, res_a = _run_reversal("rust", "OHLC", side, 110, probe, gap_bar4=True, bar5_px=112)
    _, res_f = _run_reversal("rust", "OHLC", side, 110, probe, gap_bar4=True, bar5_px=120)
    got_fills = [[float(f.side * f.qty), float(f.price)] for f in res_a.fills]
    got_pos = [float(x) for x in res_a.positions.iloc[:, 0].tolist()]
    exp_fills, exp_pos, exp_fee, exp_eq = _oracle_reversal(side, probe, gap_bar4=True, bar5_px=112)
    assert got_fills == exp_fills
    assert got_pos == exp_pos
    assert float(res_a.fees.sum()) == exp_fee
    assert float(res_a.equity.iloc[-1]) == exp_eq
    if probe >= 108:
        assert [[float(f.side * f.qty), float(f.price)] for f in res_f.fills] == got_fills
        assert float(res_f.equity.iloc[-1]) == exp_eq
    mutated = deepcopy(got_fills)
    mutated[-1][1] += side
    diff = _first_diff(mutated, exp_fills)
    assert diff and "[3][1]" in diff
    _record(
        {
            "round": "AG490",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"runtime": "rust", "side": side, "probe": probe, "gap_bar4": True},
            "clock": {"bars": 6, "rev_bar": 3, "trail_bar": 4},
            "currency": "quote_float_dyadic",
            "got": {"fills": got_fills, "positions": got_pos, "mutation_diff": diff},
            "exp": {"fills": exp_fills, "positions": exp_pos},
        }
    )


@pytest.mark.parametrize("side", [1, -1])
def test_ag490_h2_regression_reversal_next_bar_trail(request, side: int):
    anchor = 103
    stop = anchor + 4
    last = stop + 3
    frame = reduced(tape(((100, 110), (110, 109, 110), (110, anchor), (last, stop + 4)), side), 60)
    mode = IntrabarLevelMode.PRICE_DISTANCE
    intent = IntrabarIntentTape.from_arrays(
        entry_side=[side, 0, -side, 0, 0],
        entry_size=[4, 0, 2, 0, 0],
        trailing_value=[np.nan, 5, np.nan, 4, np.nan],
        level_mode=mode,
    )
    res = QuantBTEndpoint.intrabar_bracket_chronological(
        path="OHLC", backend="rust", level_mode=mode, tick_size=1.0, qty_step=1.0,
        maintenance_ratio=0.0, slippage_bps=0.0, **dict(COSTS, fee_rate=1 / 256),
    ).simulate(data=frame, symbols=[SYMBOL], intent=intent)
    rev = 100 + 10 * side
    exit_px = 100 + side * (max(last, stop) - 100)
    exp_fills = [[4.0 * side, 100.0], [-4.0 * side, float(rev)], [-2.0 * side, float(rev)], [2.0 * side, float(exit_px)]]
    got_fills = [[float(f.side * f.qty), float(f.price)] for f in res.fills]
    assert got_fills == exp_fills
    _record(
        {
            "round": "AG490",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "layer": "ENGINE",
            "params": {"runtime": "rust", "path": "OHLC", "side": side, "gap": True, "anchor": anchor},
            "clock": {"bars": 5},
            "currency": "quote_float_dyadic",
            "got": {"fills": got_fills},
            "exp": {"fills": exp_fills},
        }
    )


@pytest.mark.parametrize("guard", ["negative_entry_size", "negative_maintenance_ratio"])
def test_ag490_h3_guard_invalid_parameters(request, guard: str):
    frame = reduced(tape(((100, 105), (105, 102)), 1), 60)
    mode = IntrabarLevelMode.PRICE_DISTANCE
    if guard == "negative_entry_size":
        with pytest.raises(ValueError) as exc:
            intent = IntrabarIntentTape.from_arrays(
                entry_side=[1, 0, 0],
                entry_size=[-1.0, 0.0, 0.0],
                trailing_value=[np.nan, 4.0, np.nan],
                level_mode=mode,
            )
            QuantBTEndpoint.intrabar_bracket_chronological(
                path="OHLC", backend="rust", level_mode=mode, tick_size=1.0, qty_step=1.0,
                maintenance_ratio=0.0, slippage_bps=0.0, **dict(COSTS, fee_rate=1 / 256),
            ).simulate(data=frame, symbols=[SYMBOL], intent=intent)
    else:
        with pytest.raises(ValueError) as exc:
            intent = IntrabarIntentTape.from_arrays(
                entry_side=[1, 0, 0],
                entry_size=[1.0, 0.0, 0.0],
                trailing_value=[np.nan, 4.0, np.nan],
                level_mode=mode,
            )
            QuantBTEndpoint.intrabar_bracket_chronological(
                path="OHLC", backend="rust", level_mode=mode, tick_size=1.0, qty_step=1.0,
                maintenance_ratio=-0.1, slippage_bps=0.0, **dict(COSTS, fee_rate=1 / 256),
            ).simulate(data=frame, symbols=[SYMBOL], intent=intent)
    _record(
        {
            "round": "AG490",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "GUARD",
            "params": {"guard": guard},
            "clock": {"bars": 3},
            "currency": "quote_float_dyadic",
            "got": {"error_type": type(exc.value).__name__, "error_msg": str(exc.value)},
            "exp": {"error_type": "ValueError"},
        }
    )
