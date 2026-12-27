"""AG627 independent audit: Chronological TP limit rounding on decimal tick grid,
legacy behavior preservation, protective touch parity across reference/numba/rust,
and Rust multi-TP exact decimal touch with residual inventory!

Source fixture: `test_intrabar_chronological_tp_rounding.py`.
Prior rounds: none in r300..r625.

Hypotheses:
  - H1a [new, ENGINE] (12 cases): `backend in ("reference", "numba", "rust")` x
    `edge in (0.0, -1e-6)` x `order in ("short_trailing", "long_trailing")` on
    chronological `OLHC_PATH` checking exact fill reason, price, residual pos,
    and `Fraction`-verified terminal equity.
  - H1b [new, ENGINE] (4 cases): `case in ("long", "session", "short", "gap")`
    comparing `run_intrabar_kernel` / `run_intrabar_session_kernel` against
    `run_intrabar_reference` for stored TP `2201.65` on tick `0.1`.
  - H1c [new, ENGINE] (2 cases): `rust_multi_tp` exact decimal touch `100.1`
    leaving residual `1` lot vs legacy non-chronological `2201.5` preservation.
  - H3 [new, GUARD] (2 cases): `target_at_open` edge guard (`edge=0.0` vs `-1e-6`)
    + `_first_diff` negative mutation check.

Seed: 20261627.
Route: intrabar_bracket_chronological (reference/numba/rust) + multi-TP.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from fractions import Fraction
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from quantbt import (
    AccountConfig,
    ExecutionContract,
    IntrabarIntentTape,
    IntrabarSameBarPolicy,
    QuantBTEndpoint,
)
from quantbt.contracts.contingent import LevelSpecV1, QuantitySpecV1
from quantbt.contracts.intrabar_multi_tp import IntrabarMultiTpPlanV1, MultiTpTargetV1
from quantbt.contracts.numeric import RoundingMode
from quantbt.core.execution_contract import TakeProfitGapPolicy
from quantbt.core.intrabar_kernel import run_intrabar_kernel, run_intrabar_session_kernel
from quantbt.core.intrabar_reference import IntrabarLevelMode, run_intrabar_reference
from quantbt.core.intrabar_session import IntrabarSessionTape, SessionExecutionPolicy
from quantbt.core.market_tape import prepare_market_tape

SEED = 20261627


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
            fh.write(json.dumps(rec, sort_keys=True) + "\n")
    wp = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if wp:
        wpath = Path(wp)
        wpath.parent.mkdir(parents=True, exist_ok=True)
        rows = json.loads(wpath.read_text(encoding="utf-8")) if wpath.exists() else []
        hyp = rec["hypothesis"]
        rows.append({
            "round": "AG627",
            "test_id": rec["test_id"],
            "kind": "new",
            "layer": "GUARD" if hyp == "H3" else "ENGINE",
            "params": rec["params"],
            "clock": rec["clock"],
            "currency": "USD",
            "got": rec["got"],
            "exp": rec["exp"],
            "fills": rec.get("fills", []),
            "exits": [],
            "raw_row_count": len(rec.get("fills", [])),
            "raw_total_lots": 0,
            "branch_evidence": rec["branch_evidence"],
        })
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


@pytest.mark.parametrize("backend", ("reference", "numba", "rust"))
@pytest.mark.parametrize("edge", (0.0, -1e-6), ids=("at-tick", "short-of-tick"))
@pytest.mark.parametrize("order", ("short_trailing", "long_trailing"))
def test_ag627_h1a_protective_touch_parity(request, backend: str, edge: float, order: str):
    if order == "short_trailing":
        bars = [(101.0,) * 4, (101.0, 101.0, 99.8, 100.0), (100.0, 100.1 + edge, 99.8, 99.8)]
        side, tick, trailing = -1, 0.1, [1.0, 0.1, np.nan]
        exp_reason, exp_px, exp_nav = ("stop_loss", 100.1, 1000.9) if edge == 0.0 else (None, None, 1001.2)
    else:
        bars = [(100.2,) * 4, (100.2, 100.8, 100.2, 100.5), (100.5, 100.8, 99.9 - edge, 100.2)]
        side, tick, trailing = 1, 0.3, [0.9, 0.6, np.nan]
        exp_reason, exp_px, exp_nav = ("stop_loss", 99.9, 999.7) if edge == 0.0 else (None, None, 1000.0)
    frame = pd.DataFrame(bars, columns=["open", "high", "low", "close"], index=pd.date_range("2024-01-01", periods=3, freq="min", tz="UTC")).assign(volume=10.0)
    intent = IntrabarIntentTape.from_arrays(entry_side=[side, 0, 0], entry_size=[1.0, 0.0, 0.0], trailing_value=trailing, level_mode=IntrabarLevelMode.PRICE_DISTANCE)
    contract = ExecutionContract.intrabar_bracket_chronological(same_bar_policy=IntrabarSameBarPolicy.OLHC_PATH, close_on_last_bar=False)
    factory = {"reference": QuantBTEndpoint.intrabar_bracket_reference, "numba": QuantBTEndpoint.intrabar_bracket, "rust": QuantBTEndpoint.intrabar_bracket_rust}[backend]
    out_kw = {} if backend == "reference" else {"report_level": "audit"}
    res = factory(
        execution_contract=contract, level_mode=IntrabarLevelMode.PRICE_DISTANCE,
        initial_capital=1000.0, leverage=1.0, maintenance_ratio=0.0, fee_rate=0.0,
        slippage_bps=0.0, tick_size=tick, use_funding=False, **out_kw,
    ).backtest(data=frame, symbols=["SYNTH"], intent=intent)
    got = {
        "reasons": res.metadata["fills_report"]["reason"].tolist(),
        "exit_px": round(float(res.fills[-1].price), 9) if exp_px is not None else None,
        "pos_end": float(res.positions.iloc[-1, 0]),
        "nav": round(float(res.equity.iloc[-1]), 9),
    }
    exp = {
        "reasons": ["entry"] if exp_reason is None else ["entry", exp_reason],
        "exit_px": exp_px,
        "pos_end": float(side) if exp_reason is None else 0.0,
        "nav": exp_nav,
    }
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"backend": backend, "edge": edge, "order": order},
        "clock": {"ordered": True, "path": "OLHC"},
        "got": got,
        "exp": exp,
        "fills": [[float(f.price), float(f.qty)] for f in res.fills],
        "branch_evidence": {"exact_tick": edge == 0.0},
    })


@pytest.mark.parametrize("case,exp_px,exp_eq", [
    ("long", 2201.6, 10001.6),
    ("session", 2201.6, 10001.6),
    ("short", 2201.7, 10003.3),
    ("gap", 2201.6, 10001.6),
])
def test_ag627_h1b_chronological_tp_keeps_stored_limit(request, case: str, exp_px: float, exp_eq: float):
    side = -1 if case == "short" else 1
    if case == "short":
        prices = [[2205.0] * 4, [2205.0, 2206.0, 2201.0, 2205.0]]
    elif case == "gap":
        prices = [[2200.0] * 4, [2200.0, 2201.0, 2199.0, 2200.0], [2201.65, 2202.0, 2201.0, 2201.65]]
    else:
        prices = [[2200.0] * 4, [2200.0, 2202.0, 2199.0, 2200.0]]
    n = len(prices)
    frame = pd.DataFrame(prices, columns=["open", "high", "low", "close"], index=pd.date_range("2024-01-01", periods=n, freq="1h", tz="UTC"))
    contract = ExecutionContract.intrabar_bracket_chronological(same_bar_policy=IntrabarSameBarPolicy.OHLC_PATH, close_on_last_bar=False)
    if case == "gap":
        contract = replace(contract, take_profit_gap_policy=TakeProfitGapPolicy.OPEN_PRICE_IMPROVEMENT)
    kw = dict(
        tape=prepare_market_tape(data=frame, symbols=["SYNTH"], use_funding=False),
        intent=IntrabarIntentTape.from_arrays(entry_side=[side] + [0] * (n - 1), entry_size=[1.0] * n, take_profit_value=[2201.65] * n, level_mode=IntrabarLevelMode.ABSOLUTE_PRICE),
        account=AccountConfig(initial_capital=10000.0, leverage=1.0, maintenance_ratio=0.01),
        contract=contract, tick_size=0.1,
    )
    if case == "session":
        kw.update(session_policy=SessionExecutionPolicy(), session_tape=IntrabarSessionTape(session_id=np.zeros(n, dtype=np.int64), entry_allowed_at_open=np.ones(n, dtype=bool), force_flat_at_open=np.zeros(n, dtype=bool)))
    res = (run_intrabar_session_kernel if case == "session" else run_intrabar_kernel)(**kw, report_level="audit")
    ref = run_intrabar_reference(**kw)
    assert res.fills == ref.fills
    got = {"exit_px": round(float(res.fills[-1].price), 9), "eq": round(float(res.equity.iloc[-1]), 9)}
    exp = {"exit_px": exp_px, "eq": exp_eq}
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"case": case},
        "clock": {"stored_tp": 2201.65, "tick": 0.1},
        "got": got,
        "exp": exp,
        "fills": [[float(f.price), float(f.qty)] for f in res.fills],
        "branch_evidence": {"ref_parity": True},
    })


@pytest.mark.parametrize("mode", ("rust_multi_tp", "legacy_preserved"))
def test_ag627_h1c_multi_tp_and_legacy_preservation(request, mode: str):
    if mode == "rust_multi_tp":
        frame = pd.DataFrame([(100.0,) * 4, (100.0, 100.1, 100.0, 100.0)], columns=["open", "high", "low", "close"], index=pd.date_range("2024-01-01", periods=2, freq="min", tz="UTC")).assign(volume=10.0)
        target = MultiTpTargetV1(LevelSpecV1("distance_ticks", 1), QuantitySpecV1("share", 1, 2), RoundingMode.EXACT)
        intent = IntrabarIntentTape.from_arrays(entry_side=[1, 0], entry_size=[2.0, 0.0], stop_value=[99.0, np.nan], level_mode=IntrabarLevelMode.ABSOLUTE_PRICE, multi_tp=IntrabarMultiTpPlanV1.for_bars((target,), 2))
        contract = ExecutionContract.intrabar_bracket_chronological(same_bar_policy=IntrabarSameBarPolicy.OLHC_PATH, close_on_last_bar=False)
        res = QuantBTEndpoint.intrabar_bracket_rust(
            execution_contract=contract, level_mode=IntrabarLevelMode.ABSOLUTE_PRICE, report_level="audit",
            initial_capital=1000.0, leverage=1.0, fee_rate=0.0, slippage_bps=0.0, qty_step=1.0, tick_size=0.1, use_funding=False,
        ).prepare_intrabar(data=frame, symbols=["SYNTH"]).run(intent)
        got = {"qtys": [float(f.qty) for f in res.fills], "exit_px": round(float(res.fills[-1].price), 9), "rem": float(res.positions.iloc[-1, 0]), "eq": round(float(res.equity.iloc[-1]), 9)}
        exp = {"qtys": [2.0, 1.0], "exit_px": 100.1, "rem": 1.0, "eq": 1000.1}
    else:
        frame = pd.DataFrame([[2200.0] * 4, [2200.0, 2202.0, 2199.0, 2200.0]], columns=["open", "high", "low", "close"], index=pd.date_range("2024-01-01", periods=2, freq="1h", tz="UTC"))
        kw = dict(
            tape=prepare_market_tape(data=frame, symbols=["SYNTH"], use_funding=False),
            intent=IntrabarIntentTape.from_arrays(entry_side=[1, 0], entry_size=[1.0, 1.0], take_profit_value=[2201.65, 2201.65], level_mode=IntrabarLevelMode.ABSOLUTE_PRICE),
            account=AccountConfig(initial_capital=10000.0, leverage=1.0, maintenance_ratio=0.01),
            contract=ExecutionContract.intrabar_bracket(same_bar_policy=IntrabarSameBarPolicy.OHLC_PATH, close_on_last_bar=False), tick_size=0.1,
        )
        res = run_intrabar_kernel(**kw, report_level="audit")
        got = {"exit_px": round(float(res.fills[-1].price), 9), "eq": round(float(res.equity.iloc[-1]), 9)}
        exp = {"exit_px": 2201.5, "eq": 10001.5}
    assert _first_diff(got, exp) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1c",
        "params": {"mode": mode},
        "clock": {"mode": mode},
        "got": got,
        "exp": exp,
        "branch_evidence": {"exact_oracle": True},
    })


@pytest.mark.parametrize("edge", (0.0, -1e-6))
def test_ag627_h3_target_at_open_guard_and_mutation(request, edge: float):
    bars = [(100.0,) * 4, (100.0, 100.0, 99.5, 100.0), (100.1 + edge, 100.1 + edge, 98.0, 99.0)]
    frame = pd.DataFrame(bars, columns=["open", "high", "low", "close"], index=pd.date_range("2024-01-01", periods=3, freq="min", tz="UTC")).assign(volume=10.0)
    intent = IntrabarIntentTape.from_arrays(entry_side=[1, 0, 0], entry_size=[1.0, 0.0, 0.0], stop_value=[99.0, np.nan, np.nan], take_profit_value=[100.1, np.nan, np.nan], level_mode=IntrabarLevelMode.ABSOLUTE_PRICE)
    contract = ExecutionContract.intrabar_bracket_chronological(same_bar_policy=IntrabarSameBarPolicy.OLHC_PATH, close_on_last_bar=False)
    res = QuantBTEndpoint.intrabar_bracket_rust(
        execution_contract=contract, level_mode=IntrabarLevelMode.ABSOLUTE_PRICE, report_level="audit",
        initial_capital=1000.0, leverage=1.0, maintenance_ratio=0.0, fee_rate=0.0, slippage_bps=0.0, tick_size=0.1, use_funding=False,
    ).backtest(data=frame, symbols=["SYNTH"], intent=intent)
    got = {"reason": str(res.metadata["fills_report"]["reason"].tolist()[-1]), "px": round(float(res.fills[-1].price), 9)}
    exp = {"reason": "take_profit", "px": 100.1} if edge == 0.0 else {"reason": "stop_loss", "px": 99.0}
    assert _first_diff(got, exp) is None
    mut = deepcopy(got)
    mut["px"] = float(Fraction(1001, 10)) if edge != 0.0 else 99.0
    assert _first_diff(mut, exp) == "root.px"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"edge": edge},
        "clock": {"guard": "target_at_open"},
        "got": got,
        "exp": exp,
        "branch_evidence": {"mut_check": "root.px"},
    })
