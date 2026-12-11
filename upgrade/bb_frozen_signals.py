"""Bind the frozen BB signal graph to finalized, explicitly received bars."""
from __future__ import annotations

import ast
from dataclasses import dataclass
from fractions import Fraction
from functools import lru_cache
from hashlib import sha256
import math
from pathlib import Path
import sys
from types import ModuleType
from typing import Any, Mapping

import numpy as np
import pandas as pd

from quantbt.core.ohlcv_observations import require_executable_candles
from .causal_bb_session import BBSignal


SOURCE_SHA256 = "3e42616d9458ebd72f91b7d447b5fb4e0baf241cfb08d1167a8fa77e9050a81d"
CONFIG_SHA256 = "b4db01b2fbbf1a7c8fc20e6c5a83b1d3e094c50a84040ed2293eba647927615c"
_SIGNAL_FUNCTIONS = {
    "validate_ohlcv", "n_sma", "n_ema", "n_atr", "Indicators", "_causal_kama",
    "BBV4Config", "cfg_from_dict", "generate_v4_signals",
}
_COLUMNS = ("entry_signal", "stop_value", "take_profit_value", "trailing_value", "exit_long", "exit_short")


def _checked_bytes(path, expected):
    data = path.read_bytes()
    if sha256(data).hexdigest() != expected:
        raise ValueError(f"frozen BB input hash changed for {path.name}")
    return data


@lru_cache(maxsize=1)
def _load_graph(data):
    from numba import njit

    original = ast.parse(data)
    nodes = [node for node in original.body if isinstance(node, (ast.ClassDef, ast.FunctionDef))
             and node.name in _SIGNAL_FUNCTIONS]
    if {node.name for node in nodes} != _SIGNAL_FUNCTIONS:
        raise ValueError("the pinned signal graph is incomplete")
    module = ModuleType("_quantbt_bb_v21_signal_graph")
    namespace = module.__dict__
    namespace.update(dataclass=dataclass, pd=pd, np=np, math=math, njit=njit,
        Any=Any, Mapping=Mapping, INTENT_COLUMNS=_COLUMNS)
    sys.modules[module.__name__] = module  # dataclass type annotation resolution
    exec(compile(ast.Module(nodes, type_ignores=[]), "<frozen BB signal graph>", "exec"), namespace)
    return module


def bind_frozen_bb_signals(frozen_root, bars, *, received_at_ns, label, price_quantum):
    """Keep the exact Mode 5 indicator math and expose absolute-price distances."""
    import json

    root = Path(frozen_root).resolve(strict=True)
    graph = _load_graph(_checked_bytes(root / "strategy_unified.py", SOURCE_SHA256))
    config = json.loads(_checked_bytes(root / "params_frozen.json", CONFIG_SHA256))
    bar_hour = 3_600_000_000_000
    if (config["timeframe"] != "1h" or label not in ("open", "close") or not isinstance(bars.index, pd.DatetimeIndex)
            or bars.index.tz is None or bars.index.hasnans or not bars.index.is_unique or not bars.index.is_monotonic_increasing):
        raise ValueError("frozen BB requires one explicit UTC 1h clock")
    require_executable_candles(bars, source="BB finalized signal")
    axis = tuple(map(int, bars.index.as_unit("ns").asi8))
    if not axis or any(b - a != bar_hour for a, b in zip(axis, axis[1:])):
        raise ValueError("BB indicator lookbacks require complete hourly observations")
    closes = tuple(at + bar_hour for at in axis) if label == "open" else axis
    receipts = tuple(received_at_ns)
    if len(receipts) != len(closes) or any(type(at) is not int or at < close for at, close in zip(receipts, closes)):
        raise ValueError("each BB FINAL bar needs an integer receipt at or after its close")
    step = Fraction(price_quantum)
    if step <= 0:
        raise ValueError("price quantum must be positive")
    preset = config["default_preset"]
    model = graph.cfg_from_dict(preset, config["presets"][preset]["params"])
    signals = graph.generate_v4_signals(bars, model, bar_hours=1., tick_size=float(step))
    ready, rows = closes[0], []
    for close, receipt, values in zip(closes, receipts, signals.loc[:, _COLUMNS].itertuples(index=False, name=None),
                                      strict=True):
        ready = max(ready, receipt)
        side, stop, target, trail, exit_long, exit_short = values
        if side or exit_long or exit_short:
            distances = tuple(math.ceil(Fraction(str(value)) / step) for value in (stop, target, trail))
            rows.append(BBSignal(close, ready, int(side), *distances, bool(exit_long), bool(exit_short)))
    return tuple(rows)
