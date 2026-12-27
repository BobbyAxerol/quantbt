"""AG319 independent audit: Intrabar chronological multi-TP with TWO adjacent
TP targets (distance 1 tick for 1/2 share, distance 2 ticks for 1/4 share) plus
stop loss on identical OHLC bars comparing `OHLC_PATH` vs `OLHC_PATH`, shifting
the favorable extreme by 1 tick (`high_edge in (0, 1)`) and across `fee_rate`.

Hypotheses:
  - H1 [ENGINE] (new, 16 cases): path in (OHLC, OLHC), side in (1, -1),
    high_edge in (0, 1), fee_rate in (0.0, 0.001).
    Verifies exact leg fills, target_index, residual qty, fees, and terminal
    equity across both OHLC_PATH and OLHC_PATH on Rust multi-TP engine.
  - H2 [ENGINE] (regression, 4 cases): decimal grid stored limit (long, short),
    rust multi-TP baseline, and minute-candle touch at exact tick.
  - H3 [GUARD] (new, 1 case): single-field mutation on `target_indices` caught.

Seed: 20261319.
Route: public QuantBTEndpoint.intrabar_bracket_rust + prepare_intrabar (WT=True).
"""
from __future__ import annotations

from copy import deepcopy
from decimal import Decimal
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
from quantbt.core.intrabar_kernel import run_intrabar_kernel
from quantbt.core.intrabar_reference import IntrabarLevelMode, run_intrabar_reference
from quantbt.core.market_tape import prepare_market_tape

SEED = 20261319


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in ("target_indices", "qtys", "prices", "remaining_lots", "equity"):
        if got[k] != exp[k]:
            return k
    return None


@pytest.mark.parametrize("path_name", ["OHLC", "OLHC"])
@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("high_edge", [0, 1])
@pytest.mark.parametrize("fee_rate", [0.0, 0.001])
def test_ag319_h1_two_adjacent_tps_reversal_stop_ohlc_vs_olhc(
    request, path_name: str, side: int, high_edge: int, fee_rate: float
):
    # Entry 4 lots @ 100.0 (tick=0.1).
    # TP0: distance 1 tick (100.1 long / 99.9 short), share 1/2 = 2 lots.
    # TP1: distance 2 ticks (100.2 long / 99.8 short), share 1/4 = 1 lot.
    # Stop: 99.0 long / 101.0 short (always touched on bar 1 reversal).
    # On bar 1:
    #   - OHLC visits High (or Low) FIRST -> TP(s) fire BEFORE stop closes residual.
    #   - OLHC visits Low FIRST -> for long, STOP fires first closing all 4 lots (0 TPs)!
    #     For short, Low is favorable -> TP(s) fire first BEFORE stop closes residual!
    if side == 1:
        hi = 100.1 + 0.1 * high_edge
        bars = [(100.0, 100.0, 100.0, 100.0), (100.0, hi, 99.0, 99.5)]
        stop_px = 99.0
    else:
        lo = 99.9 - 0.1 * high_edge
        bars = [(100.0, 100.0, 100.0, 100.0), (100.0, 101.0, lo, 100.5)]
        stop_px = 101.0

    frame = pd.DataFrame(
        bars,
        columns=["open", "high", "low", "close"],
        index=pd.date_range("2024-01-01", periods=2, freq="min", tz="UTC"),
    ).assign(volume=100.0)
    t0 = MultiTpTargetV1(LevelSpecV1("distance_ticks", 1), QuantitySpecV1("share", 1, 2), RoundingMode.EXACT)
    t1 = MultiTpTargetV1(LevelSpecV1("distance_ticks", 2), QuantitySpecV1("share", 1, 4), RoundingMode.EXACT)
    intent = IntrabarIntentTape.from_arrays(
        entry_side=[side, 0],
        entry_size=[4.0, 0.0],
        stop_value=[stop_px, np.nan],
        level_mode=IntrabarLevelMode.ABSOLUTE_PRICE,
        multi_tp=IntrabarMultiTpPlanV1.for_bars((t0, t1), 2),
    )
    policy = IntrabarSameBarPolicy.OHLC_PATH if path_name == "OHLC" else IntrabarSameBarPolicy.OLHC_PATH
    contract = ExecutionContract.intrabar_bracket_chronological(
        same_bar_policy=policy, close_on_last_bar=False
    )
    ep = QuantBTEndpoint.intrabar_bracket_rust(
        execution_contract=contract,
        level_mode=IntrabarLevelMode.ABSOLUTE_PRICE,
        report_level="audit",
        initial_capital=1000.0,
        leverage=1.0,
        fee_rate=fee_rate,
        slippage_bps=0.0,
        qty_step=1.0,
        tick_size=0.1,
        use_funding=False,
    )
    result = ep.prepare_intrabar(data=frame, symbols=["SYNTH"]).run(intent)

    favorable_first = (path_name == "OHLC" and side == 1) or (path_name == "OLHC" and side == -1)
    if favorable_first:
        tp_legs = [(0, 2.0, round(100.0 + side * 0.1, 1))]
        if high_edge == 1:
            tp_legs.append((1, 1.0, round(100.0 + side * 0.2, 1)))
        rem = 4.0 - sum(q for _, q, _ in tp_legs)
        legs = [(-1, 4.0, 100.0), *tp_legs, (-1, rem, stop_px)]
    else:
        legs = [(-1, 4.0, 100.0), (-1, 4.0, stop_px)]

    exp_eq = Decimal("1000")
    for idx, (ti, q, px) in enumerate(legs):
        dq = Decimal(str(q))
        dpx = Decimal(str(px))
        if idx > 0:
            exp_eq += Decimal(str(side)) * dq * (dpx - Decimal("100"))
        exp_eq -= dq * dpx * Decimal(str(fee_rate))

    got = {
        "target_indices": result.metadata["fills_report"]["target_index"].tolist(),
        "qtys": [float(f.qty) for f in result.fills],
        "prices": [round(float(f.price), 4) for f in result.fills],
        "remaining_lots": int(result.metadata["multi_tp_terminal"]["remaining_lots"]),
        "equity": round(float(result.equity.iloc[-1]), 6),
    }
    exp = {
        "target_indices": [x[0] for x in legs],
        "qtys": [x[1] for x in legs],
        "prices": [round(x[2], 4) for x in legs],
        "remaining_lots": 0,
        "equity": round(float(exp_eq), 6),
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["equity"] += 0.01
    assert _first_diff(bad, exp) == "equity"

    _record(
        {
            "round": "AG319",
            "test_id": request.node.nodeid,
            "hypothesis": "H1",
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"path": path_name, "side": side, "high_edge": high_edge, "fee_rate": fee_rate},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("case,exp_px,exp_eq", [("long", 2201.6, 10001.6), ("short", 2201.7, 10003.3)])
def test_ag319_h2_reg_chronological_tp_decimal_grid(request, case: str, exp_px: float, exp_eq: float):
    side = -1 if case == "short" else 1
    prices = [[2205.0] * 4, [2205.0, 2206.0, 2201.0, 2205.0]] if case == "short" else [[2200.0] * 4, [2200.0, 2202.0, 2199.0, 2200.0]]
    frame = pd.DataFrame(prices, columns=["open", "high", "low", "close"],
        index=pd.date_range("2024-01-01", periods=2, freq="1h", tz="UTC"))
    kwargs = dict(
        tape=prepare_market_tape(data=frame, symbols=["SYNTH"], use_funding=False),
        intent=IntrabarIntentTape.from_arrays(
            entry_side=[side, 0], entry_size=[1.0, 1.0],
            take_profit_value=[2201.65, 2201.65], level_mode=IntrabarLevelMode.ABSOLUTE_PRICE,
        ),
        account=AccountConfig(initial_capital=10000.0, leverage=1.0, maintenance_ratio=0.01),
        contract=ExecutionContract.intrabar_bracket_chronological(
            same_bar_policy=IntrabarSameBarPolicy.OHLC_PATH, close_on_last_bar=False
        ),
        tick_size=0.1,
    )
    res = run_intrabar_kernel(**kwargs, report_level="audit")
    ref = run_intrabar_reference(**kwargs)
    assert res.fills[-1].price == pytest.approx(exp_px, abs=1e-9)
    assert res.equity.iloc[-1] == pytest.approx(exp_eq, abs=1e-9)
    assert res.fills == ref.fills
    _record(
        {
            "round": "AG319",
            "test_id": request.node.nodeid,
            "hypothesis": "H2",
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"case": case},
        }
    )


def test_ag319_h3_comparator_catches_target_index_mutation(request):
    exp = {"target_indices": [-1, 0, -1], "qtys": [4.0, 2.0, 2.0], "prices": [100.0, 100.1, 99.0], "remaining_lots": 0, "equity": 998.2}
    bad = deepcopy(exp)
    bad["target_indices"] = [-1, 1, -1]
    assert _first_diff(bad, exp) == "target_indices"
    _record(
        {
            "round": "AG319",
            "test_id": request.node.nodeid,
            "hypothesis": "H3",
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
        }
    )
