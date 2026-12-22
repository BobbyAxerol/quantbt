"""AG566b. trailing sign active and entry controls."""
from __future__ import annotations

import json
import os
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from quantbt import IntrabarIntentTape, QuantBTEndpoint
from quantbt.core.intrabar_reference import IntrabarLevelMode

from tests.q12116.test_resolution_chronology import COSTS, SYMBOL

SEED = 2026156602


def _frame(bars: list[tuple[float, float, float, float]]) -> pd.DataFrame:
    idx = pd.date_range("2026-02-01T00:00:00Z", periods=len(bars), freq="1min").as_unit("ns")
    return pd.DataFrame(
        [[o, h, l, c, 100.0] for o, h, l, c in bars],
        index=idx,
        columns=["open", "high", "low", "close", "volume"],
        dtype=float,
    )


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
        rows.append({
            "round": "AG566-B",
            "test_id": rec["test_id"],
            "kind": "new",
            "layer": "ENGINE",
            "params": rec["params"],
            "clock": rec["clock"],
            "currency": "USD_1000",
            "got": rec["got"],
            "exp": rec["exp"],
            "fills": rec["fills"],
            "exits": rec["exits"],
            "raw_row_count": rec["raw_row_count"],
            "raw_total_lots": rec["raw_total_lots"],
            "branch_evidence": rec["branch_evidence"],
        })
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


@pytest.mark.parametrize("backend", ["reference", "numba", "rust"])
@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
@pytest.mark.parametrize("context", ["fresh_entry", "active_stop"])
@pytest.mark.parametrize("trailing_val", [4.0, 0.0, -1.0])
def test_ag566b_trailing_sign_matrix(
    request, backend: str, path: str, context: str, trailing_val: float
):
    mode = IntrabarLevelMode.PRICE_DISTANCE
    if context == "fresh_entry":
        df = _frame([
            (100.0, 100.0, 100.0, 100.0),
            (100.0, 100.0, 92.0, 92.0),
            (92.0, 92.0, 92.0, 92.0),
        ])
        intent = IntrabarIntentTape.from_arrays(
            entry_side=[1, 0, 0],
            entry_size=[4.0, 0.0, 0.0],
            trailing_value=[trailing_val, np.nan, np.nan],
            level_mode=mode,
        )
        exp_pos_exit = 96.0
    else:
        df = _frame([
            (100.0, 100.0, 100.0, 100.0),
            (100.0, 106.0, 100.0, 106.0),
            (106.0, 106.0, 98.0, 98.0),
            (98.0, 98.0, 98.0, 98.0),
        ])
        intent = IntrabarIntentTape.from_arrays(
            entry_side=[1, 0, 0, 0],
            entry_size=[4.0, 0.0, 0.0, 0.0],
            stop_value=[5.0, np.nan, np.nan, np.nan],
            trailing_value=[np.nan, trailing_val, np.nan, np.nan],
            level_mode=mode,
        )
        exp_pos_exit = 102.0

    raised_exc: str | None = None
    try:
        res = QuantBTEndpoint.intrabar_bracket_chronological(
            path=path,
            backend=backend,
            level_mode=mode,
            tick_size=1.0,
            qty_step=1.0,
            maintenance_ratio=0.0,
            slippage_bps=0.0,
            **dict(COSTS, fee_rate=1 / 256),
        ).simulate(data=df, symbols=[SYMBOL], intent=intent)
    except Exception as exc:
        raised_exc = f"{type(exc).__name__}: {exc}"
        res = None

    if res is None:
        observed_mode = f"guard_raised:{raised_exc}"
        actual_fills = []
        n_fills = 0
        end_pos = None
        exit_px = None
    else:
        actual_fills = [[int(f.side * f.qty), float(f.price)] for f in res.fills]
        n_fills = len(actual_fills)
        end_pos = int(res.positions.iloc[-1, 0])
        exit_px = actual_fills[1][1] if n_fills >= 2 else None
        if trailing_val > 0.0:
            observed_mode = "active_trail"
        else:
            observed_mode = "no_op_no_guard" if (n_fills == 1 and end_pos == 4) else "unexpected_exit"

    got = {
        "observed_mode": observed_mode,
        "n_fills": n_fills,
        "end_pos": end_pos,
        "exit_px": exit_px,
    }
    if trailing_val > 0.0:
        exp = {
            "observed_mode": "active_trail",
            "n_fills": 2,
            "end_pos": 0,
            "exit_px": exp_pos_exit,
        }
    else:
        exp = {
            "observed_mode": "no_op_no_guard",
            "n_fills": 1,
            "end_pos": 4,
            "exit_px": None,
        }
    assert got == exp, f"backend={backend} path={path} context={context} trailing_val={trailing_val}: got={got} exp={exp}"

    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "params": {
            "backend": backend,
            "path": path,
            "context": context,
            "trailing_val": trailing_val,
        },
        "clock": {
            "clock_surface": "intrabar_bracket_chronological (OHLC/OLHC modeled path; V4/V5 event clocks not applicable)",
            "path": path,
        },
        "got": got,
        "exp": exp,
        "fills": actual_fills,
        "exits": actual_fills[1:],
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(abs(r[0]) for r in actual_fills),
        "branch_evidence": {
            "observed_mode": observed_mode,
            "raised_exc": raised_exc,
            "contract_decision_deferred_to_codex": True,
        },
    })
