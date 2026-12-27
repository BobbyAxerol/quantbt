"""RETEST-01: Shared portfolio depth retest.

Separately verifies:
  - shared_portfolio_target_units_v1 (target_kind="units")
  - shared_portfolio_target_matrix_v1 (target_kind="notional", "weight", "equity_fraction")
Cross-checks against portfolio_target_market_v1 / direct_target_request.

Key coverage per RETEST_AG94_103_VI.md #1:
  - Two alphas/symbols competing for scarce capital under all 4 admission policies
    (sequential_legacy, reduce_first_then_increase, pro_rata_to_available_margin,
     all_or_none_rebalance).
  - Close/reverse & fees right at the Maintenance Margin (MM) boundary (liq vs no-liq).
  - Asymmetric contract multiplier 10 / 1, lot splitting (qty_step/min_qty/min_notional).
  - Missing candles (tradable=False, stale=True, NaN reject_run vs hold_prior).
  - Matrix vs independent single-symbol requests (ample vs scarce capital).
  - Named column reorder invariance via run_shared_portfolio_target_market_v2.
  - Account independence (A -> B -> A) and future-bar prefix invariance.
  - Real-output mutation self-check using the exact same comparator.
"""
from __future__ import annotations

import json
import os
from copy import deepcopy
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from quantbt import QuantBTEndpoint
from quantbt.backends.native_portfolio_package import (
    run_portfolio_target_market,
    run_shared_portfolio_target_market,
    run_shared_portfolio_target_market_v2,
)
from quantbt.preparation.native_execution import NativeExecutionPreparationCache


def _record_receipt(entry: dict) -> None:
    out_dir = os.environ.get("AG_RETEST_OUT_DIR")
    if not out_dir:
        return
    path = Path(out_dir) / "workload_receipts.json"
    existing = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    existing.append(entry)
    path.write_text(json.dumps(existing, indent=2) + "\n", encoding="utf-8")


def _fixture(
    *,
    symbols: int = 2,
    bars: int = 10,
    initial_capital: float = 10_000.0,
    contract_sizes: tuple[float, ...] | None = None,
    leverages: tuple[float, ...] | None = None,
    fee_rates: tuple[float, ...] | None = None,
    slippage_rate: float = 0.0,
    maintenance_ratio: float = 0.005,
    use_funding: bool = False,
):
    index = pd.date_range("2025-01-01", periods=bars, freq="1h", tz="UTC")
    base = np.array([100.0, 100.0, 104.0, 98.0, 102.0, 105.0, 101.0, 103.0, 106.0, 104.0])[:bars]
    closes = np.column_stack([base + col * 20.0 for col in range(symbols)]).astype(np.float64)
    opens = closes.copy()
    highs = closes + 2.0
    lows = closes - 2.0
    funding = np.zeros_like(closes)
    funding_mask = np.zeros(bars, dtype=np.bool_)
    if use_funding and bars > 4:
        funding[4, :] = 0.0002
        funding_mask[4] = True
    names = tuple(f"S{col:02d}" for col in range(symbols))
    common = dict(
        timestamps_ns=np.ascontiguousarray(index.as_unit("ns").asi8, dtype=np.int64),
        opens=opens,
        highs=highs,
        lows=lows,
        closes=closes,
        volumes=np.full_like(closes, 1_000.0),
        funding=funding,
        funding_mask=funding_mask,
        symbols=names,
        contract_sizes=np.asarray(contract_sizes if contract_sizes is not None else [1.0] * symbols, dtype=np.float64),
        leverages=np.asarray(leverages if leverages is not None else [3.0] * symbols, dtype=np.float64),
        fee_rates=np.asarray(fee_rates if fee_rates is not None else [0.001] * symbols, dtype=np.float64),
        initial_capital=float(initial_capital),
        maintenance_ratio=float(maintenance_ratio),
        slippage_rate=float(slippage_rate),
        use_funding=bool(use_funding),
    )
    return index, closes, common


def _assert_shared_reconciliation(payload: dict, *, initial_capital: float, n_symbols: int, atol: float = 1e-10) -> None:
    """Shared comparator for attribution, fee, funding, turnover, and equity identity."""
    assert payload["native_portfolio_shared_account"] is True, "missing native_portfolio_shared_account=True"
    realized = np.asarray(payload["portfolio_symbol_realized_pnl"], dtype=np.float64)
    unrealized = np.asarray(payload["portfolio_symbol_unrealized_pnl"], dtype=np.float64)
    mark = np.asarray(payload["portfolio_symbol_mark_to_market_pnl"], dtype=np.float64)
    fees = np.asarray(payload["portfolio_symbol_fee"], dtype=np.float64)
    slippage = np.asarray(payload["portfolio_symbol_slippage"], dtype=np.float64)
    funding = np.asarray(payload["portfolio_symbol_funding"], dtype=np.float64)
    liq_loss = np.asarray(payload["portfolio_symbol_liquidation_loss"], dtype=np.float64)
    turnover = np.asarray(payload["portfolio_symbol_turnover"], dtype=np.float64)

    assert realized.shape == (n_symbols,), f"realized shape mismatch: {realized.shape}"
    assert fees.shape == (n_symbols,), f"portfolio_symbol_fee shape mismatch: {fees.shape}"
    np.testing.assert_allclose(
        realized + unrealized,
        mark,
        rtol=0.0,
        atol=atol,
        err_msg="realized+unrealized != portfolio_symbol_mark_to_market_pnl",
    )
    np.testing.assert_allclose(
        float(fees.sum()),
        float(payload["total_fee"]),
        rtol=0.0,
        atol=atol,
        err_msg="sum(portfolio_symbol_fee) != total_fee",
    )
    np.testing.assert_allclose(
        float(funding.sum()),
        float(payload["total_funding"]),
        rtol=0.0,
        atol=atol,
        err_msg="sum(portfolio_symbol_funding) != total_funding",
    )
    np.testing.assert_allclose(
        float(turnover.sum()),
        float(payload["total_turnover"]),
        rtol=0.0,
        atol=atol,
        err_msg="sum(portfolio_symbol_turnover) != total_turnover",
    )
    reconstructed_equity = (
        float(initial_capital)
        + float(mark.sum())
        - float(fees.sum())
        - float(slippage.sum())
        - float(funding.sum())
        - float(liq_loss.sum())
    )
    np.testing.assert_allclose(
        reconstructed_equity,
        float(payload["final_equity"]),
        rtol=0.0,
        atol=atol,
        err_msg="reconstructed final_equity mismatch vs payload['final_equity']",
    )


def _manual_units_oracle(common: dict, targets: np.ndarray) -> tuple[float, float, float]:
    """Independent bar-by-bar linear quote-settled oracle (no slippage, no liq)."""
    closes = common["closes"]
    cs = common["contract_sizes"]
    fee_rates = common["fee_rates"]
    funding = common["funding"]
    funding_mask = common["funding_mask"]
    use_funding = common["use_funding"]
    bars, nsym = closes.shape
    pos = np.zeros(nsym, dtype=np.float64)
    cash = float(common["initial_capital"])
    total_fee = 0.0
    total_funding = 0.0
    for b in range(bars):
        if use_funding and funding_mask[b]:
            for s in range(nsym):
                f = pos[s] * cs[s] * closes[b, s] * funding[b, s]
                cash -= f
                total_funding += f
        for s in range(nsym):
            delta = targets[b, s] - pos[s]
            if delta != 0.0:
                notional = abs(delta) * cs[s] * closes[b, s]
                fee = notional * fee_rates[s]
                cash -= delta * cs[s] * closes[b, s] + fee
                total_fee += fee
                pos[s] = targets[b, s]
    final_equity = cash + float(np.sum(pos * cs * closes[-1]))
    return final_equity, total_fee, total_funding


def test_retest01_units_capital_competition_all_policies_and_direct_parity():
    """shared_portfolio_target_units_v1: 2 alphas competing for scarce capital across 4 policies."""
    _, closes, common = _fixture(
        symbols=2,
        initial_capital=100.0,
        contract_sizes=(1.0, 1.0),
        leverages=(1.0, 1.0),
        fee_rates=(0.0, 0.0),
        slippage_rate=0.0,
        use_funding=False,
    )
    targets = np.zeros((len(closes), 2), dtype=np.float64)
    # Bar 1 opens S01=0.80 (notional=96.0, uses 96/100 equity).
    # Bar 2 flattens S01 and requests S00=0.98 (notional=101.92 > 100? keep S00 price=104 -> 0.90*104=93.6).
    targets[1, 1] = 0.80
    targets[2, 0] = 0.90

    seq = run_shared_portfolio_target_market(**common, targets=targets, target_kind="units", admission_policy="sequential_legacy", report_level="audit")
    rf = run_shared_portfolio_target_market(**common, targets=targets, target_kind="units", admission_policy="reduce_first_then_increase", report_level="audit")
    seq_p, rf_p = seq.payload, rf.payload
    assert seq.workload == "shared_portfolio_target_v1"
    assert seq_p["portfolio_admission_policy"] == "sequential_legacy"
    assert rf_p["portfolio_admission_policy"] == "reduce_first_then_increase"

    seq_pos = np.asarray(seq_p["positions"]).reshape(len(closes), 2)
    rf_pos = np.asarray(rf_p["positions"]).reshape(len(closes), 2)
    # Sequential visits S00 before releasing S01 -> rejects S00 at bar 2!
    assert seq_pos[2, 0] == 0.0
    assert int(np.asarray(seq_p["portfolio_target_rejected_by_bar"])[2]) >= 1
    # Reduce-first releases S01 first -> admits S00 at bar 2!
    assert rf_pos[2, 0] == pytest.approx(0.90)
    assert rf_pos[2, 1] == 0.0
    assert int(np.asarray(rf_p["portfolio_target_rejected_by_bar"])[2]) == 0
    _assert_shared_reconciliation(seq_p, initial_capital=100.0, n_symbols=2)
    _assert_shared_reconciliation(rf_p, initial_capital=100.0, n_symbols=2)

    # All-or-none rebalance: cannot admit joint increase -> leaves bar 1 state untouched (code 5).
    aon_targets = np.zeros((len(closes), 2), dtype=np.float64)
    aon_targets[1, 0] = 0.5
    aon_targets[2, :] = [0.9, 0.9]
    aon_p = run_shared_portfolio_target_market(**common, targets=aon_targets, target_kind="units", admission_policy="all_or_none_rebalance", report_level="audit").payload
    hold_targets = aon_targets.copy()
    hold_targets[2] = hold_targets[1]
    hold_p = run_shared_portfolio_target_market(**common, targets=hold_targets, target_kind="units", admission_policy="all_or_none_rebalance", report_level="audit").payload
    np.testing.assert_allclose(np.asarray(aon_p["positions"]).reshape(len(closes), 2)[2], np.asarray(hold_p["positions"]).reshape(len(closes), 2)[2], atol=1e-12)
    np.testing.assert_allclose(np.asarray(aon_p["equity"])[2], np.asarray(hold_p["equity"])[2], atol=1e-12)
    assert np.count_nonzero(np.asarray(aon_p["portfolio_target_rejection_code"]) == 5) >= 2

    # Pro-rata: scales deterministically under qty_step with code 6 and never exceeds requested target.
    pr_targets = np.zeros((len(closes), 2), dtype=np.float64)
    pr_targets[1:4] = [0.9, 0.9]
    pr_p = run_shared_portfolio_target_market(
        **common, targets=pr_targets, target_kind="units",
        admission_policy="pro_rata_to_available_margin", qty_step=np.array([0.1, 0.1]), report_level="audit",
    ).payload
    pr_pos = np.asarray(pr_p["positions"]).reshape(len(closes), 2)
    assert np.all(np.abs(pr_pos[1:4]) <= pr_targets[1:4] + 1e-12)
    assert np.any(np.asarray(pr_p["portfolio_target_rejection_code"]) == 6)

    # Cross-check sequential_legacy against direct_target_request & portfolio_target_market_v1 with ample capital.
    _, _, ample = _fixture(symbols=2, initial_capital=50_000.0, fee_rates=(0.0005, 0.0005), use_funding=True)
    t_ample = np.zeros((len(closes), 2), dtype=np.float64)
    t_ample[1:4] = [1.0, -0.5]
    t_ample[4:7] = [-0.5, 1.0]
    cache = NativeExecutionPreparationCache()
    mkt = cache.prepare_market(
        timestamps_ns=ample["timestamps_ns"], opens=ample["opens"], highs=ample["highs"],
        lows=ample["lows"], closes=ample["closes"], volumes=ample["volumes"],
        funding=ample["funding"], funding_mask=ample["funding_mask"], symbols=ample["symbols"],
    )
    tpl = cache.prepare_template(
        mkt, contract_sizes=ample["contract_sizes"], leverages=ample["leverages"],
        fee_rates=ample["fee_rates"], initial_capital=ample["initial_capital"],
        maintenance_ratio=ample["maintenance_ratio"], slippage_rate=ample["slippage_rate"],
        use_funding=ample["use_funding"],
    )
    direct = dict(cache.direct_target_request(tpl, targets=t_ample, target_kind="units", output_profile=1).core.execute())
    shared_u = run_shared_portfolio_target_market(**ample, targets=t_ample, target_kind="units", admission_policy="sequential_legacy", report_level="audit").payload
    ptm_v1 = run_portfolio_target_market(**ample, target_units=t_ample, report_level="audit")
    for field in ("equity", "positions", "fees", "turnover", "funding", "initial_margin", "maintenance_margin"):
        np.testing.assert_allclose(np.asarray(shared_u[field]), np.asarray(direct[field]), rtol=0.0, atol=1e-11)
        np.testing.assert_allclose(np.asarray(shared_u[field]), np.asarray(ptm_v1.payload[field]), rtol=0.0, atol=1e-11)

    oracle_eq, oracle_fee, oracle_fund = _manual_units_oracle(ample, t_ample)
    assert float(shared_u["final_equity"]) == pytest.approx(oracle_eq, abs=1e-10)
    assert float(shared_u["total_fee"]) == pytest.approx(oracle_fee, abs=1e-10)
    assert float(shared_u["total_funding"]) == pytest.approx(oracle_fund, abs=1e-10)
    _record_receipt({
        "registry_id": "shared_portfolio_target_units_v1",
        "internal_workload": seq.workload,
        "target_kind": "units",
        "contract": "event_lifecycle_v2_next_bar_close",
        "backend": "rust",
        "native_portfolio_shared_account": bool(rf_p["native_portfolio_shared_account"]),
        "policies_tested": ["sequential_legacy", "reduce_first_then_increase", "pro_rata_to_available_margin", "all_or_none_rebalance"],
        "terminal_fingerprint": str(rf_p["native_execution_terminal_fingerprint"]),
    })
    _record_receipt({
        "registry_id": "portfolio_target_market_v1",
        "internal_workload": ptm_v1.workload,
        "contract": "event_lifecycle_v2_next_bar_close",
        "backend": "rust",
        "terminal_fingerprint": str(ptm_v1.payload["native_execution_terminal_fingerprint"]),
    })


@pytest.mark.parametrize("target_kind", ["notional", "weight", "equity_fraction"])
def test_retest01_matrix_kinds_multiplier_10_1_and_lot_splitting(target_kind: str):
    """shared_portfolio_target_matrix_v1: notional, weight, equity_fraction with 10/1 multiplier & qty_step."""
    _, closes, common = _fixture(
        symbols=2,
        initial_capital=50_000.0,
        contract_sizes=(10.0, 1.0),
        leverages=(5.0, 5.0),
        fee_rates=(0.001, 0.0005),
        slippage_rate=0.0,
        use_funding=True,
    )
    targets = np.zeros((len(closes), 2), dtype=np.float64)
    kwargs: dict = {
        "qty_step": np.array([0.25, 0.1], dtype=np.float64),
        "min_qty": np.array([0.25, 0.1], dtype=np.float64),
        "min_notional": np.array([50.0, 20.0], dtype=np.float64),
    }
    if target_kind == "notional":
        # S00 notional=1500 at close=100, cs=10 -> raw units=1.5 (exact multiple of 0.25)
        # S01 notional=-240 at close=120, cs=1 -> raw units=-2.0 (exact multiple of 0.1)
        targets[1:5] = [1_500.0, -240.0]
        targets[5:8] = [-1_000.0, 180.0]  # reverse both!
    elif target_kind == "weight":
        targets[1:5] = [0.05, -0.02]
        targets[5:8] = [-0.03, 0.02]
    else:
        targets[1:5] = [1.0, -1.0]
        targets[5:8] = [-1.0, 1.0]
        kwargs["equity_fraction"] = np.array([0.04, 0.02], dtype=np.float64)

    res = run_shared_portfolio_target_market(
        **common,
        targets=targets,
        target_kind=target_kind,
        admission_policy="reduce_first_then_increase",
        report_level="audit",
        **kwargs,
    )
    p = res.payload
    _assert_shared_reconciliation(p, initial_capital=50_000.0, n_symbols=2)
    pos = np.asarray(p["positions"]).reshape(len(closes), 2)
    # Check lot quantization lattice strictly on every bar for both symbols!
    np.testing.assert_allclose(np.round(pos[:, 0] / 0.25) * 0.25, pos[:, 0], atol=1e-12)
    np.testing.assert_allclose(np.round(pos[:, 1] / 0.1) * 0.1, pos[:, 1], atol=1e-12)
    # Verify multiplier 10x applied to S00 vs 1x on S01!
    if target_kind == "notional":
        assert pos[1, 0] == pytest.approx(1.5, abs=1e-12), f"expected 1.5 lots (cs=10), got {pos[1, 0]}"
        assert pos[1, 1] == pytest.approx(-2.0, abs=1e-12), f"expected -2.0 lots (cs=1), got {pos[1, 1]}"
        # Independent oracle on realized units:
        oracle_eq, oracle_fee, oracle_fund = _manual_units_oracle(common, pos)
        assert float(p["final_equity"]) == pytest.approx(oracle_eq, abs=1e-9)
        assert float(p["total_fee"]) == pytest.approx(oracle_fee, abs=1e-9)
        assert float(p["total_funding"]) == pytest.approx(oracle_fund, abs=1e-9)
    assert p["liquidated"] is False
    _record_receipt({
        "registry_id": "shared_portfolio_target_matrix_v1",
        "internal_workload": res.workload,
        "target_kind": target_kind,
        "contract": "event_lifecycle_v2_next_bar_close",
        "backend": "rust",
        "contract_sizes": [10.0, 1.0],
        "qty_step": [0.25, 0.1],
        "native_portfolio_shared_account": bool(p["native_portfolio_shared_account"]),
        "total_fee": float(p["total_fee"]),
        "terminal_fingerprint": str(p["native_execution_terminal_fingerprint"]),
    })


def test_retest01_close_reverse_and_fees_at_maintenance_margin_boundary():
    """Freeze S01 flat at 120.0; isolate MMR=0.05 vs MMR=0.0 and fee vs 0-fee liquidation boundary."""
    _, closes, base_common = _fixture(
        symbols=2,
        initial_capital=100.0,
        contract_sizes=(1.0, 1.0),
        leverages=(10.0, 10.0),
        fee_rates=(0.002, 0.002),
        slippage_rate=0.0,
        maintenance_ratio=0.05,
        use_funding=False,
    )
    # Freeze S01 OHLC completely flat at 120.0 across all bars so S01 MTM == 0.0 everywhere.
    for k in ("opens", "highs", "lows", "closes"):
        base_common[k][:, 1] = 120.0
    # Bar 1 opens S00=4.0 @ 100, S01=2.0 @ 120 (notional=640).
    # fee=0.002 => open fee=1.28 => eq1=98.72. fee=0.0 => eq1=100.0.
    # At bar 2 S00 low=low0 (S01 flat @ 120):
    #   eq_low = eq1 - 4*(100 - low0) = 4*low0 + eq1 - 400
    #   MMR=0.05: MM = 0.05*(4*low0 + 240) = 0.2*low0 + 12.0
    #     break-even 3.8*low0 = 412 - eq1 => fee=0.002: 82.442 | fee=0.0: 82.105
    #     => at low0=82.25: fee=0.002 LIQUIDATES (eq=27.72 < MM=28.45), fee=0.0 SURVIVES (eq=29.00 > MM=28.45)!
    #   MMR=0.0: MM = 0.0
    #     break-even 4*low0 = 400 - eq1 => fee=0.002: 75.32 | fee=0.0: 75.00
    #     => at low0=82.25 with MMR=0.0 & fee=0.002: SURVIVES (proving MMR=0.05 actually enforced MM!)
    #     => at low0=75.10 with MMR=0.0: fee=0.002 LIQUIDATES (eq=-0.88 <= 0), fee=0.0 SURVIVES (eq=+0.40 > 0)!
    targets = np.zeros((len(closes), 2), dtype=np.float64)
    targets[1] = [4.0, 2.0]
    targets[2] = [-1.0, -1.0]

    # Case 1: MMR=0.05, low0=82.25, fee=0.002 -> LIQUIDATES
    c_mm_liq = deepcopy(base_common)
    c_mm_liq["lows"][2, 0] = 82.25
    p_mm_liq = run_shared_portfolio_target_market(**c_mm_liq, targets=targets, target_kind="units", admission_policy="reduce_first_then_increase", report_level="audit").payload
    assert p_mm_liq["liquidated"] is True and int(p_mm_liq["liquidation_bar"]) == 2
    np.testing.assert_array_equal(np.asarray(p_mm_liq["positions"]).reshape(len(closes), 2)[2:], 0.0)
    _assert_shared_reconciliation(p_mm_liq, initial_capital=100.0, n_symbols=2)

    # Case 2: MMR=0.05, low0=82.25, fee=0.0 -> SURVIVES & reverses
    c_mm_ok = deepcopy(base_common)
    c_mm_ok["lows"][2, 0] = 82.25
    c_mm_ok["fee_rates"] = np.array([0.0, 0.0], dtype=np.float64)
    p_mm_ok = run_shared_portfolio_target_market(**c_mm_ok, targets=targets, target_kind="units", admission_policy="reduce_first_then_increase", report_level="audit").payload
    assert p_mm_ok["liquidated"] is False and float(p_mm_ok["total_fee"]) == 0.0
    _assert_shared_reconciliation(p_mm_ok, initial_capital=100.0, n_symbols=2)

    # Case 3: MMR=0.0, low0=82.25, fee=0.002 -> SURVIVES (proves MMR=0.05 enforces MM, not just zero-equity!)
    c_z_hi = deepcopy(base_common)
    c_z_hi["maintenance_ratio"] = 0.0
    c_z_hi["lows"][2, 0] = 82.25
    p_z_hi = run_shared_portfolio_target_market(**c_z_hi, targets=targets, target_kind="units", admission_policy="reduce_first_then_increase", report_level="audit").payload
    assert p_z_hi["liquidated"] is False
    _assert_shared_reconciliation(p_z_hi, initial_capital=100.0, n_symbols=2)

    # Case 4: Observe actual linear_v1.rs:712 / session.rs:1815 guard:
    # `maintenance_margin > 0.0 && equity <= maintenance_margin` disables liquidation when MMR=0.0,
    # even at negative equity (low0=50.0 => eq_low=-101.28). Documented explicitly vs registry label!
    c_z_neg = deepcopy(base_common)
    c_z_neg["maintenance_ratio"] = 0.0
    c_z_neg["lows"][2, 0] = 50.0
    p_z_neg = run_shared_portfolio_target_market(**c_z_neg, targets=targets, target_kind="units", admission_policy="reduce_first_then_increase", report_level="audit").payload
    assert p_z_neg["liquidated"] is False
    assert float(p_z_neg["maintenance_margin"][1]) == 0.0
    _assert_shared_reconciliation(p_z_neg, initial_capital=100.0, n_symbols=2)

    # Record exact MM boundary receipt
    _record_receipt({
        "registry_id": "shared_portfolio_target_units_v1",
        "mm_boundary_check": {
            "s01_frozen_at": 120.0,
            "mmr_005_low_8225_fee_0002_liquidated": bool(p_mm_liq["liquidated"]),
            "mmr_005_low_8225_fee_0000_liquidated": bool(p_mm_ok["liquidated"]),
            "mmr_000_low_8225_fee_0002_liquidated": bool(p_z_hi["liquidated"]),
            "mmr_000_low_5000_fee_0002_liquidated": bool(p_z_neg["liquidated"]),
            "observed_guard": "maintenance_margin > 0.0 && equity <= maintenance_margin (linear_v1.rs:712, session.rs:1815)",
            "registry_label_note": "registry lists zero_equity_legacy, but MMR=0.0 disables liquidation even at negative equity",
        },
    })


def test_retest01_missing_candles_single_vs_matrix_column_reorder_and_prefix():
    """Missing candles, matrix vs single requests, named column reorder, independence, prefix invariance."""
    index, closes, common = _fixture(symbols=2, initial_capital=50_000.0, contract_sizes=(10.0, 1.0), fee_rates=(0.001, 0.0005))
    targets = np.zeros((len(closes), 2), dtype=np.float64)
    targets[1:5] = [1000.0, -240.0]
    targets[5:8] = [500.0, 120.0]

    # Missing candles: tradable=False (code 3) & stale=True (code 4)
    tradable = np.ones_like(targets, dtype=bool)
    stale = np.zeros_like(targets, dtype=bool)
    tradable[1, 0] = False
    stale[5, 1] = True
    p_miss = run_shared_portfolio_target_market(
        **common, targets=targets, target_kind="notional",
        admission_policy="reduce_first_then_increase", tradable=tradable, stale=stale, report_level="audit",
    ).payload
    codes = np.asarray(p_miss["portfolio_target_rejection_code"])
    assert 3 in codes and 4 in codes
    assert p_miss["liquidated"] is False
    _assert_shared_reconciliation(p_miss, initial_capital=50_000.0, n_symbols=2)

    # NaN target via cache.shared_portfolio_target_request: reject_run fails closed vs hold_prior keeps prior units cleanly
    nan_targets = targets.copy()
    nan_targets[3, 0] = np.nan
    nan_cache = NativeExecutionPreparationCache()
    nan_mkt = nan_cache.prepare_market(
        timestamps_ns=common["timestamps_ns"], opens=common["opens"], highs=common["highs"],
        lows=common["lows"], closes=common["closes"], volumes=common["volumes"],
        funding=common["funding"], funding_mask=common["funding_mask"], symbols=common["symbols"],
    )
    nan_tpl = nan_cache.prepare_template(
        nan_mkt, contract_sizes=common["contract_sizes"], leverages=common["leverages"],
        fee_rates=common["fee_rates"], initial_capital=common["initial_capital"],
        maintenance_ratio=common["maintenance_ratio"], slippage_rate=common["slippage_rate"],
        use_funding=common["use_funding"], event_contract_code=2,
    )
    with pytest.raises(Exception):
        nan_cache.shared_portfolio_target_request(nan_tpl, targets=nan_targets, target_kind="notional", invalid_target_policy="reject_run").core.execute()
    p_hold = dict(nan_cache.shared_portfolio_target_request(nan_tpl, targets=nan_targets, target_kind="notional", invalid_target_policy="hold_prior", output_profile=2).core.execute())
    pos_hold = np.asarray(p_hold["positions"]).reshape(len(closes), 2)
    assert pos_hold[3, 0] == pytest.approx(pos_hold[2, 0], abs=1e-12)
    assert np.isfinite(float(p_hold["final_equity"]))

    # Matrix vs independent single-symbol requests (ample capital => exact sum)
    shared = run_shared_portfolio_target_market(**common, targets=targets, target_kind="notional", admission_policy="sequential_legacy", report_level="audit").payload
    single_pnl = 0.0
    single_fee = 0.0
    for s in range(2):
        c1 = deepcopy(common)
        c1["opens"] = common["opens"][:, s : s + 1]
        c1["highs"] = common["highs"][:, s : s + 1]
        c1["lows"] = common["lows"][:, s : s + 1]
        c1["closes"] = common["closes"][:, s : s + 1]
        c1["volumes"] = common["volumes"][:, s : s + 1]
        c1["funding"] = common["funding"][:, s : s + 1]
        c1["symbols"] = (common["symbols"][s],)
        c1["contract_sizes"] = common["contract_sizes"][s : s + 1]
        c1["leverages"] = common["leverages"][s : s + 1]
        c1["fee_rates"] = common["fee_rates"][s : s + 1]
        p1 = run_shared_portfolio_target_market(**c1, targets=targets[:, s : s + 1], target_kind="notional", admission_policy="sequential_legacy", report_level="audit").payload
        np.testing.assert_allclose(np.asarray(shared["positions"]).reshape(len(closes), 2)[:, s], np.asarray(p1["positions"]).reshape(len(closes)), atol=1e-12)
        single_pnl += float(p1["final_equity"]) - 50_000.0
        single_fee += float(p1["total_fee"])
    assert float(shared["final_equity"]) - 50_000.0 == pytest.approx(single_pnl, abs=1e-9)
    assert float(shared["total_fee"]) == pytest.approx(single_fee, abs=1e-9)

    # Named column reorder invariance via v2 API with asymmetric multiplier 10/1
    def _df(col: int) -> pd.DataFrame:
        c = closes[:, col]
        return pd.DataFrame({"open": c, "high": c + 2.0, "low": c - 2.0, "close": c, "volume": np.full(len(c), 1000.0)}, index=index)

    btc_df, eth_df = _df(0), _df(1)
    m_ab = QuantBTEndpoint.prepare_market({"BTC": btc_df, "ETH": eth_df}, calendar_policy="exact")
    m_ba = QuantBTEndpoint.prepare_market({"ETH": eth_df, "BTC": btc_df}, calendar_policy="exact")
    r_ab = QuantBTEndpoint.prepare_instruments(symbols=["BTC", "ETH"], contract_size={"BTC": 10.0, "ETH": 1.0}, leverage={"BTC": 2.0, "ETH": 2.0}, fee_rate=0.001, qty_step={"BTC": 0.25, "ETH": 0.1})
    r_ba = QuantBTEndpoint.prepare_instruments(symbols=["ETH", "BTC"], contract_size={"BTC": 10.0, "ETH": 1.0}, leverage={"BTC": 2.0, "ETH": 2.0}, fee_rate=0.001, qty_step={"BTC": 0.25, "ETH": 0.1})
    assert m_ab.symbols == m_ba.symbols == ("BTC", "ETH")
    assert r_ab.symbols == r_ba.symbols == ("BTC", "ETH")
    v2_t = np.zeros((len(index), 2), dtype=np.float64)
    v2_t[1:5] = [1000.0, -300.0]
    p_ab = run_shared_portfolio_target_market_v2(market=m_ab, instruments=r_ab, initial_capital=5_000.0, maintenance_ratio=0.005, slippage_rate=0.0, use_funding=False, targets=v2_t, target_kind="notional", admission_policy="pro_rata_to_available_margin", report_level="compact").payload
    p_ba = run_shared_portfolio_target_market_v2(market=m_ba, instruments=r_ba, initial_capital=5_000.0, maintenance_ratio=0.005, slippage_rate=0.0, use_funding=False, targets=v2_t, target_kind="notional", admission_policy="pro_rata_to_available_margin", report_level="compact").payload
    np.testing.assert_allclose(p_ab["equity"], p_ba["equity"], rtol=0.0, atol=1e-12)
    np.testing.assert_allclose(p_ab["positions"], p_ba["positions"], rtol=0.0, atol=1e-12)
    assert p_ab["native_execution_terminal_fingerprint"] == p_ba["native_execution_terminal_fingerprint"]

    # Account independence (A -> B -> A on shared cache) + future suffix prefix invariance
    cache = NativeExecutionPreparationCache()
    run_a1 = run_shared_portfolio_target_market(**common, targets=targets, target_kind="notional", report_level="audit", cache=cache).payload
    _ = run_shared_portfolio_target_market(**common, targets=-targets * 0.5, target_kind="notional", report_level="audit", cache=cache).payload
    run_a2 = run_shared_portfolio_target_market(**common, targets=targets, target_kind="notional", report_level="audit", cache=cache).payload
    assert run_a1["native_execution_terminal_fingerprint"] == run_a2["native_execution_terminal_fingerprint"]

    mut_common = deepcopy(common)
    mut_common["closes"][6:] *= 1.5
    mut_common["opens"][6:] *= 1.5
    mut_common["highs"][6:] *= 1.5
    mut_common["lows"][6:] *= 1.5
    mut_targets = targets.copy()
    mut_targets[6:] = -2000.0
    run_mut = run_shared_portfolio_target_market(**mut_common, targets=mut_targets, target_kind="notional", report_level="audit").payload
    np.testing.assert_allclose(np.asarray(run_a1["equity"])[:6], np.asarray(run_mut["equity"])[:6], rtol=0.0, atol=0.0)
    np.testing.assert_allclose(np.asarray(run_a1["positions"]).reshape(len(closes), 2)[:6], np.asarray(run_mut["positions"]).reshape(len(closes), 2)[:6], rtol=0.0, atol=0.0)
    np.testing.assert_allclose(np.asarray(run_a1["fees"])[:6], np.asarray(run_mut["fees"])[:6], rtol=0.0, atol=0.0)


def test_retest01_real_output_mutation_caught_by_same_comparator():
    """Mutate ONE field on a copy of REAL output and verify the exact same comparator catches it."""
    _, closes, common = _fixture(symbols=2, initial_capital=50_000.0, contract_sizes=(10.0, 1.0), fee_rates=(0.001, 0.0005))
    targets = np.zeros((len(closes), 2), dtype=np.float64)
    targets[1:5] = [1500.0, -240.0]
    real = run_shared_portfolio_target_market(**common, targets=targets, target_kind="notional", admission_policy="reduce_first_then_increase", report_level="audit").payload
    # Original passes
    _assert_shared_reconciliation(real, initial_capital=50_000.0, n_symbols=2)
    # Mutate portfolio_symbol_fee[0] on a copy -> must fail naming portfolio_symbol_fee
    bad_fee = deepcopy(dict(real))
    arr = np.array(bad_fee["portfolio_symbol_fee"], dtype=np.float64)
    arr[0] += 0.25
    bad_fee["portfolio_symbol_fee"] = arr
    with pytest.raises(AssertionError, match="portfolio_symbol_fee"):
        _assert_shared_reconciliation(bad_fee, initial_capital=50_000.0, n_symbols=2)
    # Mutate final_equity on a copy -> must fail naming final_equity
    bad_eq = deepcopy(dict(real))
    bad_eq["final_equity"] = float(bad_eq["final_equity"]) + 0.01
    with pytest.raises(AssertionError, match="final_equity"):
        _assert_shared_reconciliation(bad_eq, initial_capital=50_000.0, n_symbols=2)
