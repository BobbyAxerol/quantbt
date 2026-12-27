"""AG397. Trailing threshold after reversal and open shifts."""
from __future__ import annotations

from copy import deepcopy
from decimal import Decimal
import json
import os
from pathlib import Path

import numpy as np
import pytest

from quantbt import IntrabarIntentTape, QuantBTEndpoint
from quantbt.core.intrabar_reference import IntrabarLevelMode
from tests.q12116.test_resolution_chronology import COSTS, RUNTIMES, SYMBOL, reduced, tape

SEED = 20261397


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


def _run_rev(runtime: str, path: str, side: int, anchor: int, last: int):
    stop = anchor + 4
    frame = reduced(
        tape(((100, 110), (110, 109, 110), (110, anchor), (last, stop + 4)), side), 60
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

    reverse = 100 + 10 * side
    exit_px = 100 + side * (max(last, stop) - 100)
    exp_fills = [
        [side * 4, 100.0],
        [-side * 4, float(reverse)],
        [-side * 2, float(reverse)],
        [side * 2, float(exit_px)],
    ]
    exp_fee = sum(Decimal(str(abs(q))) * Decimal(str(p)) for q, p in exp_fills) / Decimal(256)
    exp_eq = Decimal(1000) - sum(Decimal(str(q)) * Decimal(str(p)) for q, p in exp_fills) - exp_fee

    got = {
        "fills": [[int(f.side * f.qty), float(f.price)] for f in res.fills],
        "positions": [int(x) for x in res.positions.iloc[:, 0].tolist()],
        "fees_exact": format(Decimal(str(res.fees.sum())).normalize(), "f"),
        "equity_exact": format(Decimal(str(res.equity.iloc[-1])).normalize(), "f"),
    }
    exp = {
        "fills": exp_fills,
        "positions": [0, 4 * side, 4 * side, -2 * side, 0],
        "fees_exact": format(exp_fee.normalize(), "f"),
        "equity_exact": format(exp_eq.normalize(), "f"),
    }
    return got, exp


@pytest.mark.parametrize("runtime", RUNTIMES)
@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("last_shift", [-1, 0, 1])
def test_ag397_h1_open_around_incoming_trail_threshold(
    request, runtime: str, path: str, side: int, last_shift: int
):
    anchor = 102
    stop = anchor + 4
    got, exp = _run_rev(runtime, path, side, anchor, stop + last_shift)
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["equity_exact"] = format((Decimal(bad["equity_exact"]) + Decimal("0.5")).normalize(), "f")
    assert _first_diff(bad, exp) == "equity_exact"

    _record(
        {
            "round": "AG397",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"runtime": runtime, "path": path, "side": side, "anchor": anchor, "last_shift": last_shift},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("runtime", RUNTIMES)
@pytest.mark.parametrize("anchor", [101, 107])
def test_ag397_h2_reg_reversal_gap_baseline(request, runtime: str, anchor: int):
    got, exp = _run_rev(runtime, "OHLC", 1, anchor, anchor + 7)
    assert _first_diff(got, exp) is None
    _record(
        {
            "round": "AG397",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"runtime": runtime, "anchor": anchor},
        }
    )


@pytest.mark.parametrize("side", [1, -1])
def test_ag397_h3_single_exit_fee_after_reversal(request, side: int):
    got, exp = _run_rev("rust", "OHLC", side, 102, 107)
    assert _first_diff(got, exp) is None
    assert len(got["fills"]) == 4
    _record(
        {
            "round": "AG397",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"side": side},
            "expected": "exactly_4_fills_no_inherited_exit",
        }
    )
