"""AG498. Pre-entry wick isolation and actual gap OCO exits across candle clocks."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pandas as pd
import pytest

from quantbt import ChronologicalOHLCV1, CloseIngressOHLCV1, OrderSide, QuantBTEndpoint
from tests.q12116.test_intrabar_literal_dual_touch import COSTS, INDEX, OPENINGS, bracket
from tests.q12116.test_seeded_bracket_walks import expected as walk_expected

SEED = 20261498
IDX6 = pd.date_range(INDEX[0], periods=6, freq="min", tz="UTC").as_unit("ns")
OPEN6 = tuple(map(int, (IDX6 - pd.Timedelta(minutes=1)).asi8))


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


def _candle(side: OrderSide, o, h, l, c):
    if side is OrderSide.BUY:
        return (o, h, l, c)
    return (200 - o, 200 - l, 200 - h, 200 - c)


def _frame6(side: OrderSide, pre_wick: str, gap_leg: str, future_px: int = 100):
    bar0 = _candle(side, 102, 102, 102, 102)
    bar1 = _candle(side, 102, 110, 95, 102) if pre_wick == "hits_both" else bar0
    bar2 = _candle(side, 102, 103, 100, 101)
    bar3 = _candle(side, 101, 101, 101, 101)
    bar4 = _candle(side, 97, 108, 96, 101) if gap_leg == "gap_sl" else _candle(side, 106, 108, 96, 101)
    bar5 = _candle(side, future_px, future_px, future_px, future_px)
    return pd.DataFrame([bar0, bar1, bar2, bar3, bar4, bar5], index=IDX6, columns=["open", "high", "low", "close"], dtype=float).assign(volume=15.0)


def _run_bracket(clock_cls, side: OrderSide, path: str, backend: str, frame: pd.DataFrame, openings=OPEN6):
    spec = replace(
        bracket(bar=1 if clock_cls is CloseIngressOHLCV1 else 2, waiting_limit=True),
        side=side,
        stop_loss_price=100 - 2 * side.sign,
        take_profit_price=100 + 5 * side.sign,
    )
    api = QuantBTEndpoint.native_event_bracket_orders(
        spec=spec,
        execution_contract=clock_cls(openings, path),
        native_backend=backend,
        report_level="audit",
        **COSTS,
    )
    return api.simulate(data=frame)


@pytest.mark.parametrize("clock_cls", [ChronologicalOHLCV1, CloseIngressOHLCV1])
@pytest.mark.parametrize("side", [OrderSide.BUY, OrderSide.SELL])
@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("gap_leg", ["gap_sl", "gap_tp"])
def test_ag498_h1a_flat_middle_bar_and_gap_oco(
    request, clock_cls, side: OrderSide, path: str, backend: str, gap_leg: str
):
    pre_wick = "hits_both" if ((backend == "rust") ^ (path == "OLHC")) else "flat"
    frame = _frame6(side, pre_wick, gap_leg)
    out = _run_bracket(clock_cls, side, path, backend, frame)
    got_fills = [[int(IDX6.get_loc(f.timestamp)), f.metadata["leg_role"], float(f.price)] for f in out.fills]
    gap_px = (97 if gap_leg == "gap_sl" else 106) if side is OrderSide.BUY else (103 if gap_leg == "gap_sl" else 94)
    role = "stop_loss" if gap_leg == "gap_sl" else "take_profit"
    exp_fills = [[2, "entry", 100.0], [4, role, float(gap_px)]]
    assert got_fills == exp_fills
    exp_fees = (100.0 + gap_px) * 0.001
    exp_eq = 1000.0 + side.sign * (gap_px - 100.0) - exp_fees
    assert float(out.fees.sum()) == pytest.approx(exp_fees)
    assert float(out.equity.iloc[-1]) == pytest.approx(exp_eq)
    assert float(out.positions.iloc[-1, 0]) == 0.0
    actions = out.metadata["chronology_lifecycle_v1"]
    cancel_count = int((actions.event_name == "cancel").sum())
    assert cancel_count == 1
    _record(
        {
            "round": "AG498",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"clock": clock_cls.__name__, "side": side.name, "path": path, "backend": backend, "gap_leg": gap_leg, "pre_wick": pre_wick},
            "clock": {"clock": clock_cls.__name__, "entry_bar": 2, "flat_bar": 3, "gap_bar": 4},
            "currency": "quote_float",
            "got": {"fills": got_fills, "fees": float(out.fees.sum()), "equity": float(out.equity.iloc[-1]), "cancel_count": cancel_count},
            "exp": {"fills": exp_fills, "fees": exp_fees, "equity": exp_eq, "cancel_count": 1},
        }
    )


@pytest.mark.parametrize("clock_cls", [ChronologicalOHLCV1, CloseIngressOHLCV1])
@pytest.mark.parametrize("side", [OrderSide.BUY, OrderSide.SELL])
def test_ag498_h1b_pre_entry_wick_and_future_invariance(request, clock_cls, side: OrderSide):
    out_flat = _run_bracket(clock_cls, side, "OHLC", "rust", _frame6(side, "flat", "gap_sl", 100))
    out_wick = _run_bracket(clock_cls, side, "OHLC", "rust", _frame6(side, "hits_both", "gap_sl", 100))
    out_fut = _run_bracket(clock_cls, side, "OHLC", "rust", _frame6(side, "hits_both", "gap_sl", 120))
    f_flat = [[int(IDX6.get_loc(f.timestamp)), f.metadata["leg_role"], float(f.price)] for f in out_flat.fills]
    f_wick = [[int(IDX6.get_loc(f.timestamp)), f.metadata["leg_role"], float(f.price)] for f in out_wick.fills]
    f_fut = [[int(IDX6.get_loc(f.timestamp)), f.metadata["leg_role"], float(f.price)] for f in out_fut.fills]
    assert f_flat == f_wick == f_fut
    assert float(out_flat.equity.iloc[-1]) == pytest.approx(float(out_wick.equity.iloc[-1]))
    assert float(out_flat.equity.iloc[-1]) == pytest.approx(float(out_fut.equity.iloc[-1]))
    mutated = deepcopy(f_flat)
    mutated[1][0] = 3
    diff = _first_diff(mutated, f_flat)
    assert diff and "[1][0]" in diff
    _record(
        {
            "round": "AG498",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"clock": clock_cls.__name__, "side": side.name, "pre_wick": ["flat", "hits_both"], "future_px": [100, 120]},
            "clock": {"clock": clock_cls.__name__},
            "currency": "quote_float",
            "got": {"fills": f_flat, "mutation_diff": diff},
            "exp": {"equal_across_mutations": True},
        }
    )


@pytest.mark.parametrize("side", [OrderSide.BUY, OrderSide.SELL])
def test_ag498_h2_regression_baseline_4bar_walk(request, side: OrderSide):
    rows = [_candle(side, 102, 105, 100, 101), _candle(side, 97, 108, 96, 101)]
    frame = pd.DataFrame([_candle(side, 102, 102, 102, 102)] * 2 + rows, index=INDEX, columns=["open", "high", "low", "close"], dtype=float).assign(volume=15.0)
    out = _run_bracket(ChronologicalOHLCV1, side, "OHLC", "rust", frame, openings=OPENINGS)
    got_fills = [(int(INDEX.get_loc(f.timestamp)), f.metadata["leg_role"], float(f.price)) for f in out.fills]
    exp_fills = walk_expected(rows, "OHLC", side.sign)
    assert got_fills == exp_fills
    _record(
        {
            "round": "AG498",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "layer": "ENGINE",
            "params": {"side": side.name, "clock": "ChronologicalOHLCV1", "backend": "rust"},
            "clock": {"bars": 4},
            "currency": "quote_float",
            "got": {"fills": [list(x) for x in got_fills]},
            "exp": {"fills": [list(x) for x in exp_fills]},
        }
    )


@pytest.mark.parametrize("guard", ["zero_qty", "missing_exits"])
def test_ag498_h3_guard_invalid_bracket_levels(request, guard: str):
    base = bracket(bar=2, waiting_limit=True)
    with pytest.raises(ValueError) as exc:
        if guard == "zero_qty":
            replace(base, qty=0.0)
        else:
            replace(base, take_profit_price=None, stop_loss_price=None)
    _record(
        {
            "round": "AG498",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "GUARD",
            "params": {"guard": guard},
            "clock": {},
            "currency": "quote_float",
            "got": {"error_type": type(exc.value).__name__, "error_msg": str(exc.value)},
            "exp": {"error_type": "ValueError"},
        }
    )
