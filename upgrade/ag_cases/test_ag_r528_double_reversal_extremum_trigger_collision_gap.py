"""AG528. Reconcile two reversals and the inherited extremum at the next trailing trigger."""
from __future__ import annotations

from copy import deepcopy
from fractions import Fraction as F
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from quantbt import IntrabarIntentTape, QuantBTEndpoint
from quantbt.core.intrabar_reference import IntrabarLevelMode
from tests.q12116.test_resolution_chronology import COSTS, RUNTIMES, SYMBOL, reduced, tape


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
            "round": "AG528",
            "test_id": rec["test_id"],
            "kind": "regression" if hyp == "H2" else "new",
            "layer": "GUARD" if hyp == "H3" else "ENGINE",
            "params": rec["params"],
            "clock": rec["clock"],
            "currency": rec["currency_unit"],
            "got": rec["got"],
            "exp": rec["exp"],
            "fills": rec["fills"],
            "exits": rec["exits"],
            "raw_row_count": rec["raw_row_count"],
            "raw_total_lots": rec["raw_total_lots"],
            "branch_evidence": rec["branch_evidence"],
        })
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _role() -> str:
    return os.environ.get("AG_ROLE", "unknown")


_GAP_BAR = {
    "touch_intrabar": ((105, 102), 102),
    "open_exact": ((102, 100), 102),
    "gap_through": ((99, 98), 99),
    "miss_by_1_tick": ((105, 103), None),
}


def _build_data_and_intent(side: int, gap_mode: str, bar7_last: int | None = None):
    bar6_verts, _ = _GAP_BAR[gap_mode]
    minutes = [
        (100, 110),       # bar 1: entry +4s @ 100, trail=5 -> old stop 105
        (110, 108, 110),  # bar 2: stays above 105; rev1 signal (-s, 3)
        (110, 102),       # bar 3: close +4s @ p110, open -3s @ p110, extremum 102; trail=4 -> stop 106
        (102, 104, 102),  # bar 4: stays below 106; rev2 signal (+s, 2)
        (102, 106),       # bar 5: close -3s @ p102, open +2s @ p102, anchor 106; trail=4 -> NEW trigger 102 == OLD extremum 102!
        bar6_verts,       # bar 6: gap/touch test after 2nd reversal
    ]
    if bar7_last is not None:
        minutes.append((bar6_verts[-1], bar7_last))
    frame = reduced(tape(minutes, side), 60)
    n = len(frame)
    entry_side = [side, 0, -side, 0, side, 0, 0] + ([0] if n == 8 else [])
    entry_size = [4, 0, 3, 0, 2, 0, 0] + ([0] if n == 8 else [])
    trailing = [np.nan, 5, np.nan, 4, np.nan, 4, np.nan] + ([np.nan] if n == 8 else [])
    intent = IntrabarIntentTape.from_arrays(
        entry_side=entry_side,
        entry_size=entry_size,
        trailing_value=trailing,
        level_mode=IntrabarLevelMode.PRICE_DISTANCE,
    )
    return frame, intent


def _run_one(frame, intent, path: str, runtime: str):
    return QuantBTEndpoint.intrabar_bracket_chronological(
        path=path,
        backend=runtime,
        level_mode=IntrabarLevelMode.PRICE_DISTANCE,
        tick_size=1.0,
        qty_step=1.0,
        maintenance_ratio=0.0,
        slippage_bps=0.0,
        **dict(COSTS, fee_rate=1 / 256),
    ).simulate(data=frame, symbols=[SYMBOL], intent=intent)


def _measure(res):
    fills = [
        {"idx": int(i), "signed_qty": int(f.side * f.qty), "qty": int(f.qty), "price": int(f.price)}
        for i, f in enumerate(res.fills)
    ]
    exits = [fills[1], fills[3]] + ([fills[5]] if len(fills) >= 6 else [])
    # Reversal fees are the close+open legs at bar 3 (idx 1,2) and bar 5 (idx 3,4)
    rev_fee_num = int(sum(F(res.fills[i].fee) for i in (1, 2, 3, 4)) * 256)
    return {
        "raw_fill_count": int(len(fills)),
        "raw_total_abs_lots": int(sum(r["qty"] for r in fills)),
        "positions": [int(x) for x in res.positions.iloc[:, 0].tolist()],
        "fills": fills,
        "exits": exits,
        "reversal_fees_num": rev_fee_num,
        "total_fee": float(res.fees.sum()),
        "terminal_equity": float(res.equity.iloc[-1]),
    }


def _expected(side: int, gap_mode: str, close_px_raw: int | None = None):
    def p(x: int) -> int:
        return 100 + side * (x - 100)

    bar6_verts, raw_exit = _GAP_BAR[gap_mode]
    fills = [
        {"idx": 0, "signed_qty": 4 * side, "qty": 4, "price": p(100)},
        {"idx": 1, "signed_qty": -4 * side, "qty": 4, "price": p(110)},
        {"idx": 2, "signed_qty": -3 * side, "qty": 3, "price": p(110)},
        {"idx": 3, "signed_qty": 3 * side, "qty": 3, "price": p(102)},
        {"idx": 4, "signed_qty": 2 * side, "qty": 2, "price": p(102)},
    ]
    if raw_exit is not None:
        fills.append({"idx": 5, "signed_qty": -2 * side, "qty": 2, "price": p(raw_exit)})
    exits = [fills[1], fills[3]] + ([fills[5]] if raw_exit is not None else [])
    positions = [0, 4 * side, 4 * side, -3 * side, -3 * side, 2 * side, 0 if raw_exit is not None else 2 * side]
    if close_px_raw is not None:
        positions.append(0 if raw_exit is not None else 2 * side)
    rev_fee_num = sum(r["qty"] * r["price"] for r in fills[1:5])
    total_fee_f = F(sum(r["qty"] * r["price"] for r in fills), 256)
    cash_pnl = -sum(r["signed_qty"] * r["price"] for r in fills)
    unreal = 0
    if raw_exit is None:
        mark_raw = bar6_verts[-1] if close_px_raw is None else close_px_raw
        unreal = 2 * side * p(mark_raw)
    term_eq = float(F(1000 + cash_pnl + unreal) - total_fee_f)
    return {
        "raw_fill_count": len(fills),
        "raw_total_abs_lots": sum(r["qty"] for r in fills),
        "positions": positions,
        "fills": fills,
        "exits": exits,
        "reversal_fees_num": rev_fee_num,
        "total_fee": float(total_fee_f),
        "terminal_equity": term_eq,
    }


@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("gap_mode", ["touch_intrabar", "open_exact", "gap_through", "miss_by_1_tick"])
def test_ag528_h1a_double_reversal_extremum_trigger_collision(request, path: str, side: int, gap_mode: str):
    frame, intent = _build_data_and_intent(side, gap_mode)
    exp = _expected(side, gap_mode)
    results = {}
    for rt in RUNTIMES:
        res = _run_one(frame, intent, path, rt)
        got = _measure(res)
        diff = _first_diff(got, exp)
        assert diff is None, f"{rt} mismatch at {diff}\ngot={got}\nexp={exp}"
        results[rt] = got
    assert _first_diff(results["reference"], results["rust"]) is None
    assert _first_diff(results["reference"], results["numba"]) is None

    got_r = results["rust"]
    mut1 = deepcopy(got_r)
    ex_idx = len(mut1["exits"]) - 1
    mut1["exits"][ex_idx] = {**mut1["exits"][ex_idx], "price": mut1["exits"][ex_idx]["price"] + 1}
    assert _first_diff(mut1, exp) == f"root.exits[{ex_idx}].price"
    mut2 = deepcopy(got_r)
    mut2["reversal_fees_num"] += 1
    assert _first_diff(mut2, exp) == "root.reversal_fees_num"

    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H1a",
        "params": {"path": path, "side": side, "gap_mode": gap_mode, "old_extremum": 102, "new_trigger": 102},
        "got": got_r,
        "exp": exp,
        "clock": {"rev1_bar": 3, "rev2_bar": 5, "gap_bar": 6},
        "currency_unit": "quote_float_f256",
        "fills": got_r["fills"],
        "exits": got_r["exits"],
        "raw_row_count": got_r["raw_fill_count"],
        "raw_total_lots": got_r["raw_total_abs_lots"],
        "branch_evidence": {
            "two_reversals_executed": len(got_r["fills"]) >= 5,
            "exited_on_bar6": gap_mode != "miss_by_1_tick",
            "three_way_parity": True,
        },
    })


@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("gap_mode", ["open_exact", "miss_by_1_tick"])
def test_ag528_h1b_future_bar7_invariance_and_mutation(request, side: int, gap_mode: str):
    base_df, intent_b = _build_data_and_intent(side, gap_mode, bar7_last=103)
    mut_df, intent_m = _build_data_and_intent(side, gap_mode, bar7_last=112)
    assert not base_df.equals(mut_df)
    assert base_df.iloc[:7].equals(mut_df.iloc[:7])
    assert float(base_df.iloc[7, 3]) != float(mut_df.iloc[7, 3])

    res_b = _run_one(base_df, intent_b, "OHLC", "rust")
    res_m = _run_one(mut_df, intent_m, "OHLC", "rust")
    got_b = _measure(res_b)
    got_m = _measure(res_m)
    exp_b = _expected(side, gap_mode, close_px_raw=103)
    assert _first_diff(got_b, exp_b) is None
    assert _first_diff(got_b["fills"], got_m["fills"]) is None
    assert res_b.equity.iloc[:7].equals(res_m.equity.iloc[:7])
    if gap_mode == "miss_by_1_tick":
        assert float(res_b.equity.iloc[7]) != float(res_m.equity.iloc[7])

    mut_copy = deepcopy(got_b)
    mut_copy["reversal_fees_num"] += 5
    assert _first_diff(mut_copy, exp_b) == "root.reversal_fees_num"

    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H1b",
        "params": {"side": side, "gap_mode": gap_mode, "cutoff_bar": 6, "bar7_mut": 112},
        "got": got_b,
        "exp": exp_b,
        "clock": {"cutoff_bar": 6, "mutated_bar": 7},
        "currency_unit": "quote_float_f256",
        "fills": got_b["fills"],
        "exits": got_b["exits"],
        "raw_row_count": got_b["raw_fill_count"],
        "raw_total_lots": got_b["raw_total_abs_lots"],
        "branch_evidence": {"future_inputs_differ": True, "prefix_fills_identical": True},
    })


@pytest.mark.parametrize("side", [1, -1])
def test_ag528_h2_regression_single_reversal_anchor103(request, side: int):
    anchor, stop = 103, 107
    last = stop + 3
    frame = reduced(tape(((100, 110), (110, 109, 110), (110, anchor), (last, stop + 4)), side), 60)
    intent = IntrabarIntentTape.from_arrays(
        entry_side=[side, 0, -side, 0, 0],
        entry_size=[4, 0, 2, 0, 0],
        trailing_value=[np.nan, 5, np.nan, 4, np.nan],
        level_mode=IntrabarLevelMode.PRICE_DISTANCE,
    )
    res = _run_one(frame, intent, "OHLC", "rust")
    reverse = 100 + 10 * side
    exit_px = 100 + side * (last - 100)
    got = [(int(f.side * f.qty), int(f.price)) for f in res.fills]
    exp = [(side * 4, 100), (-side * 4, reverse), (-side * 2, reverse), (side * 2, exit_px)]
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H2",
        "params": {"side": side, "anchor": 103, "gap": True},
        "got": {"fills": got},
        "exp": {"fills": exp},
        "clock": {"mode": "regression"},
        "currency_unit": "quote_float_f256",
        "fills": got,
        "exits": [got[1], got[3]],
        "raw_row_count": len(got),
        "raw_total_lots": sum(abs(q) for q, _ in got),
        "branch_evidence": {"regression_baseline": True},
    })


@pytest.mark.parametrize("bad_trail", [0.0, -1.0])
def test_ag528_h3_guard_non_positive_trailing_distance(request, bad_trail: float):
    # Contract guard: invalid tick_size <= 0 must reject explicitly;
    # non-positive trailing_value is explicitly inactive (`isfinite and > 0.0`) across all 3 runtimes.
    frame, _ = _build_data_and_intent(1, "open_exact")
    intent = IntrabarIntentTape.from_arrays(
        entry_side=[1, 0, 0, 0, 0, 0, 0],
        entry_size=[2, 0, 0, 0, 0, 0, 0],
        trailing_value=[np.nan, bad_trail, np.nan, np.nan, np.nan, np.nan, np.nan],
        level_mode=IntrabarLevelMode.PRICE_DISTANCE,
    )
    fills_by_rt = {}
    for rt in RUNTIMES:
        res = _run_one(frame, intent, "OHLC", rt)
        fills_by_rt[rt] = [(int(f.side * f.qty), int(f.price)) for f in res.fills]
    assert fills_by_rt["reference"] == fills_by_rt["rust"] == fills_by_rt["numba"] == [(2, 100)]

    bad_tick = -0.5 if bad_trail == 0.0 else bad_trail
    with pytest.raises((ValueError,)) as exc:
        QuantBTEndpoint.intrabar_bracket_chronological(
            path="OHLC",
            backend="rust",
            level_mode=IntrabarLevelMode.PRICE_DISTANCE,
            tick_size=bad_tick,
            qty_step=1.0,
            maintenance_ratio=0.0,
            slippage_bps=0.0,
            **dict(COSTS, fee_rate=1 / 256),
        ).simulate(data=frame, symbols=[SYMBOL], intent=intent)
    err_cls = type(exc.value).__name__
    err_msg = str(exc.value)
    _emit({
        "test_id": request.node.nodeid,
        "role": _role(),
        "hypothesis": "H3",
        "params": {"bad_value": bad_trail},
        "got": {"inactive_trail_fills": fills_by_rt["rust"], "tick_error_class": err_cls, "tick_error_msg": err_msg},
        "exp": {"inactive_trail_fills": [(2, 100)], "tick_rejected": True},
        "clock": {"guard": "pre_execution"},
        "currency_unit": "n/a",
        "fills": fills_by_rt["rust"],
        "exits": [],
        "raw_row_count": len(fills_by_rt["rust"]),
        "raw_total_lots": sum(abs(q) for q, _ in fills_by_rt["rust"]),
        "branch_evidence": {"error_class": err_cls, "inactive_trail_three_way_parity": True},
    })
