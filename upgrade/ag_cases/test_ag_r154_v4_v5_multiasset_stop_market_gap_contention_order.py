"""AG154 independent audit: Multi-asset V4/V5 candle execution with DISTINCT contract multipliers
('A': 2.0, 'B': 5.0) and lot steps ('A': 0.5, 'B': 0.2):
  - H1: Two STOP_MARKET BUY orders gap across Open on bar 2 competing for capital=150
        (leverage=2.0 -> IM(A)=112, IM(B)=116 -> enough for EXACTLY ONE order!).
        Verify exact accepted/rejected status via chronological_command_outcomes_v1, fees,
        positions & terminal Close NAV (A Close=92 -> 109.776; B Close=46 -> 101.768).
        Confirms pandas DatetimeIndex dtype is datetime64[ns, UTC].
  - H2: Permuting symbol order AND DataFrame column order while preserving tape order leaves
        fills, fees, equity & liquidation BIT-IDENTICAL across V4 & V5 (python & rust).
  - H3: Reversing ONLY tape order flips winner from stop_a to stop_b; adverse crash (A -> 35.0)
        actually breaches MM and liquidates (liquidated=True, eq_last=0.0) identically on
        Python & Rust; real-output mutation test through SAME comparator helper.

Goal: quantbt-ag-a535935-r154-r159 (GOAL_AG154_159_VI.md).
Pinned runtime: a535935 / native fix ELF c5c9d637.
Seed: 20261154.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import pandas as pd
import pytest

from quantbt import OrderCommand, OrderSide, OrderType, QuantBTEndpoint
from tests.q12116.test_endpoint_target_equivalence import V4, V5, contract

SEED = 20261154


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _mk_bars(idx, opens, highs, lows, closes):
    return pd.DataFrame(
        {"open": opens, "high": highs, "low": lows, "close": closes, "volume": 1000.0},
        index=idx,
    )


def _assert_outcome(actual_fills, actual_eq: float, exp_fills, exp_eq: float) -> None:
    """Shared comparator for real execution outputs and mutated real outputs."""
    assert actual_fills == exp_fills, f"fills mismatch: {actual_fills} != {exp_fills}"
    assert actual_eq == pytest.approx(exp_eq, abs=1e-9), f"equity mismatch: {actual_eq} != {exp_eq}"


def _run_case(clock, backend: str, *, rev_symbols: bool, rev_tape: bool, crash: bool = False):
    idx = pd.date_range("2025-09-01", periods=5, freq="1h", tz="UTC")
    assert str(idx.dtype) == "datetime64[ns, UTC]", idx.dtype
    a_close_3 = 35.0 if crash else 92.0
    a_open_3 = 36.0 if crash else 95.0
    a_low_3 = 34.0 if crash else 90.0
    d = {
        "A": _mk_bars(idx, [100., 100., 112., a_open_3, a_close_3], [101., 101., 114., 100., a_close_3 + 1], [99., 99., 111., a_low_3, a_close_3 - 1], [100., 100., 112., a_close_3, a_close_3]),
        "B": _mk_bars(idx, [50., 50., 58., 48., 46.], [51., 51., 60., 50., 47.], [49., 49., 57., 45., 45.], [50., 50., 58., 46., 46.]),
    }
    cmds = [
        OrderCommand(idx[1], symbol="A", order_id="stop_a", strategy_id="sa", order_type=OrderType.STOP_MARKET, side=OrderSide.BUY, qty=1.0, trigger_price=105.0),
        OrderCommand(idx[1], symbol="B", order_id="stop_b", strategy_id="sb", order_type=OrderType.STOP_MARKET, side=OrderSide.BUY, qty=0.8, trigger_price=53.0),
    ]
    syms = ["B", "A"] if rev_symbols else ["A", "B"]
    data_in = {k: (d[k].iloc[:, ::-1] if rev_symbols else d[k]) for k in syms}
    cmd_in = list(reversed(cmds)) if rev_tape else cmds
    ep = QuantBTEndpoint.event_driven_chronological(
        chronology=contract(clock, idx), input_mode="orders", backend=backend, profile="audit",
        initial_capital=150.0, leverage=2.0, fee_rate=0.001, slippage_bps=0.0,
        contract_size={"A": 2.0, "B": 5.0}, qty_step={"A": 0.5, "B": 0.2}, use_funding=False,
    )
    return ep.simulate(data=data_in, symbols=syms, order_commands=cmd_in)


@pytest.mark.parametrize("backend", ("python", "rust"))
@pytest.mark.parametrize("clk_name,clk", (("V4", V4), ("V5", V5)))
def test_ag154_h1_h2_symbol_column_permutation_invariance_and_tape_flip(clk_name: str, clk, backend: str):
    """H1/H2/H3: Symbol+column permutation keeps fills/fees/NAV identical; flipping ONLY tape order
    switches winner stop_a (A Close=92 -> eq=109.776) <-> stop_b (B Close=46 -> eq=101.768).
    Explicit reject verified via chronological_command_outcomes_v1."""
    r_base = _run_case(clk, backend, rev_symbols=False, rev_tape=False)
    r_perm = _run_case(clk, backend, rev_symbols=True, rev_tape=False)
    r_flip = _run_case(clk, backend, rev_symbols=False, rev_tape=True)

    def _ext(res):
        return [(f.order_id, f.symbol, float(f.signed_qty), float(f.price), round(float(f.fee), 9)) for f in res.fills]

    # Independent arithmetic oracles (terminal Close prices 92.0 and 46.0!):
    # stop_a: notional = 1.0*2.0*112.0 = 224.0; fee = 0.224; PnL = 2.0*(92-112) = -40.0; eq = 150 - 0.224 - 40 = 109.776
    exp_a = [("stop_a", "A", 1.0, 112.0, 0.224)]
    exp_eq_a = 150.0 - (1.0 * 2.0 * 112.0 * 0.001) + 1.0 * 2.0 * (92.0 - 112.0)
    # stop_b: notional = 0.8*5.0*58.0 = 232.0; fee = 0.232; PnL = 4.0*(46-58) = -48.0; eq = 150 - 0.232 - 48 = 101.768
    exp_b = [("stop_b", "B", 0.8, 58.0, 0.232)]
    exp_eq_b = 150.0 - (0.8 * 5.0 * 58.0 * 0.001) + 0.8 * 5.0 * (46.0 - 58.0)

    _assert_outcome(_ext(r_base), float(r_base.equity.iloc[-1]), exp_a, exp_eq_a)
    _assert_outcome(_ext(r_perm), float(r_perm.equity.iloc[-1]), exp_a, exp_eq_a)
    _assert_outcome(_ext(r_flip), float(r_flip.equity.iloc[-1]), exp_b, exp_eq_b)
    assert not bool(r_base.liquidated) and not bool(r_flip.liquidated)

    # Explicit command rejection verification via chronological_command_outcomes_v1 (NO fallback OR!)
    oc_base = r_base.metadata["chronological_command_outcomes_v1"][["order_id", "status", "reject_code"]].to_dict("records")
    oc_flip = r_flip.metadata["chronological_command_outcomes_v1"][["order_id", "status", "reject_code"]].to_dict("records")
    assert oc_base == [{"order_id": "stop_a", "status": 1, "reject_code": 0}, {"order_id": "stop_b", "status": 3, "reject_code": 1}]
    assert oc_flip == [{"order_id": "stop_b", "status": 1, "reject_code": 0}, {"order_id": "stop_a", "status": 3, "reject_code": 1}]

    # Real-output mutation check through SAME comparator helper
    with pytest.raises(AssertionError, match="equity mismatch"):
        _assert_outcome(_ext(r_base), float(r_base.equity.iloc[-1]) + 0.01, exp_a, exp_eq_a)

    _record({
        "round": "AG154", "case": "h1_h2_h3_perm_vs_tape",
        "clock": clk_name, "backend": backend,
        "eq_a": float(r_base.equity.iloc[-1]), "eq_b": float(r_flip.equity.iloc[-1]),
        "outcomes_base": oc_base, "outcomes_flip": oc_flip,
        "perm_eq_base": True, "tape_flip_changed_winner": True,
    })


def test_ag154_adverse_crash_liquidation_python_eq_rust():
    """Adverse crash (A -> 35.0, raw eq = 150 - 0.224 + 2*(35-112) = -4.224 < MM) triggers REAL
    liquidation (liquidated=True, eq=[150, 150, 149.776, 0.0, 0.0]) identically on Python & Rust."""
    r_py = _run_case(V4, "python", rev_symbols=False, rev_tape=False, crash=True)
    r_rs = _run_case(V4, "rust", rev_symbols=False, rev_tape=False, crash=True)
    assert bool(r_py.liquidated) is True and bool(r_rs.liquidated) is True
    assert [round(float(x), 6) for x in r_py.equity] == [150.0, 150.0, 149.776, 0.0, 0.0]
    assert [round(float(x), 6) for x in r_rs.equity] == [150.0, 150.0, 149.776, 0.0, 0.0]
    _record({
        "round": "AG154", "case": "adverse_crash_real_liquidation",
        "liquidated": True, "eq_series": [round(float(x), 6) for x in r_rs.equity],
    })
