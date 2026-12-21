"""AG443. Check the trailing anchor after reversal and distinguish gaps from touches."""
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

SEED = 20261443


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in sorted(exp.keys()):
        if got[k] != exp[k]:
            return k
    return None


@pytest.mark.parametrize("runtime", RUNTIMES)
@pytest.mark.parametrize("side", (1, -1))
@pytest.mark.parametrize(
    "regime,last_seq,exits,exit_raw",
    [
        ("no_touch_105", (105, 103, 105), False, None),
        ("touch_intrabar_105", (105, 103, 110), True, 106),
        ("exact_open_106", (106, 110), True, 106),
        ("gap_open_107", (107, 110), True, 107),
    ],
)
@pytest.mark.parametrize("old_dist", (5, 8))
def test_ag443_h1_reversal_anchor102_dist4_touch_gap_matrix(
    request, runtime: str, side: int, regime: str, last_seq: tuple[int, ...], exits: bool, exit_raw, old_dist: int
):
    anchor = 102
    mode = IntrabarLevelMode.PRICE_DISTANCE
    intent = IntrabarIntentTape.from_arrays(
        entry_side=[side, 0, -side, 0, 0],
        entry_size=[4, 0, 2, 0, 0],
        trailing_value=[np.nan, old_dist, np.nan, 4, np.nan],
        level_mode=mode,
    )
    results = {}
    for path in ("OHLC", "OLHC"):
        frame = reduced(tape(((100, 110), (110, 109, 110), (110, anchor), last_seq), side), 60)
        res = QuantBTEndpoint.intrabar_bracket_chronological(
            path=path, backend=runtime, level_mode=mode, tick_size=1.0, qty_step=1.0,
            maintenance_ratio=0.0, slippage_bps=0.0, **dict(COSTS, fee_rate=1 / 256),
        ).simulate(data=frame, symbols=[SYMBOL], intent=intent)
        results[path] = {
            "fills": [[int(f.side * f.qty), float(f.price)] for f in res.fills],
            "positions": [int(x) for x in res.positions.iloc[:, 0].tolist()],
            "fees": float(res.fees.sum()),
            "equity": float(res.equity.iloc[-1]),
        }
    # OHLC and OLHC must match when favorable extreme (103 > anchor=102) does not move anchor!
    assert results["OHLC"] == results["OLHC"]
    got = results["OHLC"]

    reverse_px = 100 + 10 * side
    exp_fills = [
        [side * 4, 100.0],
        [-side * 4, float(reverse_px)],
        [-side * 2, float(reverse_px)],
    ]
    if exits:
        exit_px = 100 + side * (exit_raw - 100)
        exp_fills.append([side * 2, float(exit_px)])
        exp_pos_last = 0
        mtm = 0.0
    else:
        exp_pos_last = -2 * side
        close_last = 100 + side * (last_seq[-1] - 100)
        mtm = float(exp_pos_last) * float(close_last)
    exp_fee = sum(abs(q) * p for q, p in exp_fills) / 256
    exp_eq = 1000.0 - sum(q * p for q, p in exp_fills) + mtm - exp_fee
    exp = {
        "fills": exp_fills,
        "positions": [0, 4 * side, 4 * side, -2 * side, exp_pos_last],
        "fees": exp_fee,
        "equity": exp_eq,
    }
    assert _first_diff(got, exp) is None

    _record({
        "round": "AG443", "test_id": request.node.nodeid, "kind": "new", "tag": "ENGINE",
        "seed": SEED,
        "params": {"runtime": runtime, "side": side, "regime": regime, "old_dist": old_dist, "paths": ["OHLC", "OLHC"]},
        "got": got, "exp": exp,
    })


@pytest.mark.parametrize("path", ("OHLC", "OLHC"))
def test_ag443_h2_reg_anchor103_baseline(request, path: str):
    frame = reduced(tape(((100, 110), (110, 109, 110), (110, 103), (103, 111)), 1), 60)
    mode = IntrabarLevelMode.PRICE_DISTANCE
    intent = IntrabarIntentTape.from_arrays(
        entry_side=[1, 0, -1, 0, 0], entry_size=[4, 0, 2, 0, 0],
        trailing_value=[np.nan, 5, np.nan, 4, np.nan], level_mode=mode,
    )
    res = QuantBTEndpoint.intrabar_bracket_chronological(
        path=path, backend=RUNTIMES[0], level_mode=mode, tick_size=1.0, qty_step=1.0,
        maintenance_ratio=0.0, slippage_bps=0.0, **dict(COSTS, fee_rate=1 / 256),
    ).simulate(data=frame, symbols=[SYMBOL], intent=intent)
    assert [(f.side * f.qty, f.price) for f in res.fills] == [
        (4, 100), (-4, 110), (-2, 110), (2, 107),
    ]
    _record({
        "round": "AG443", "test_id": request.node.nodeid, "kind": "regression",
        "tag": "ENGINE", "seed": SEED, "params": {"path": path},
    })


def test_ag443_h3_negative_oracle_touch_vs_gap(request):
    exp = {"fills": [[4, 100.0], [-4, 110.0], [-2, 110.0], [2, 106.0]]}
    bad = deepcopy(exp)
    bad["fills"][-1][1] = 107.0
    assert _first_diff(bad, exp) == "fills"
    _record({
        "round": "AG443", "test_id": request.node.nodeid, "kind": "new",
        "tag": "GUARD", "seed": SEED, "expected": "mutation_detected_at_fills",
    })
