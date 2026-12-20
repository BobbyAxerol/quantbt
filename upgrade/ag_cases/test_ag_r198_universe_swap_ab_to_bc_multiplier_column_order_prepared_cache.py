"""AG198 independent audit: Swap active universe [A, B] -> [B, C] and permute
column order ([A, B] vs [B, A], [B, C] vs [C, B]) while A & C share identical
prices (100 -> 110 -> 115) with DIFFERENT contract multipliers (A=2.0, B=1.0, C=5.0).
Verify direct == prepared parity, exact Decimal PnL/fee oracle, and stale cache
refusal when reusing [A, B] prepared_market/instruments on [B, C].

Seed: 20261198.
Route: QuantBTEndpoint.event_driven_chronological(ChronologicalOHLCV1,
       backend in ('python', 'rust'), prepare_market + prepare_instruments).
Timeline:
  bar 0: 100 (flat)
  bar 1: 100 (BUY 1 lot of sym at bar 1 OPEN = 100)
  bar 2: 110 (unrealized +10 * mult)
  bar 3: 115 (SELL 1 lot of sym at bar 3 OPEN = 115) -> realized +15 * mult,
         fees = 0.001 * (100 + 115) * mult = 0.215 * mult.
  A (mult=2): net = +30 - 0.43 = +29.57 -> eq = 10029.57
  B (mult=1): net = +15 - 0.215 = +14.785 -> eq = 10014.785
  C (mult=5): net = +75 - 1.075 = +73.925 -> eq = 10073.925

Pre-recorded falsifiable Decimal hypotheses (pinned a535935, ELF c5c9d637):
- H1 ([A,B] == [B,A], direct == prepared, python == rust):
  exact equity = 10000 + 29.57 + 14.785 = 10044.355; total fees = 0.645.
- H2 ([B,C] == [C,B], direct == prepared, python == rust):
  exact equity = 10000 + 14.785 + 73.925 = 10088.710; total fees = 1.290;
  C PnL/fee scaling relative to A is exact 5/2 = 2.5.
- H3 (Stale cache guard): passing prepared_market or prepared_instruments built
  for [A, B] into a [B, C] run raises explicit ValueError/KeyError (never silently
  applies A's mult=2.0 to C!); real-output mutation fails AssertionError.
"""
from __future__ import annotations

from decimal import Decimal
import json
import os
from pathlib import Path

import pandas as pd
import pytest

from quantbt import ChronologicalOHLCV1, OrderSide, OrderType, QuantBTEndpoint, TimeInForce
from quantbt.core.orders import OrderCommand

SEED = 20261198
FEE = Decimal("0.001")
CAP = Decimal("10000")


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _make_data(symbols: list[str]):
    idx = pd.date_range("2026-01-01", periods=4, freq="1h", tz="UTC").as_unit("ns")
    openings = tuple(int(t) - 3600_000_000_000 for t in idx.asi8)
    prices = [100.0, 100.0, 110.0, 115.0]
    data = {
        s: pd.DataFrame(
            {"open": prices, "high": prices, "low": prices, "close": prices, "volume": [1000.0] * 4},
            index=idx,
        )
        for s in symbols
    }
    return idx, openings, data


def _make_cmds(idx, symbols: list[str]):
    cmds = []
    for s in symbols:
        cmds.append(OrderCommand(timestamp=idx[1], symbol=s, side=OrderSide.BUY, order_type=OrderType.MARKET, qty=1.0, order_id=f"buy-{s}", tif=TimeInForce.IOC))
        cmds.append(OrderCommand(timestamp=idx[3], symbol=s, side=OrderSide.SELL, order_type=OrderType.MARKET, qty=1.0, order_id=f"sell-{s}", tif=TimeInForce.IOC))
    return tuple(cmds)


def _decimal_oracle(mults: list[Decimal]) -> tuple[Decimal, Decimal]:
    total_pnl = sum(Decimal("15") * m for m in mults)
    total_fees = sum(FEE * Decimal("215") * m for m in mults)
    return CAP + total_pnl - total_fees, total_fees


def _assert_result(res, exp_eq: Decimal, exp_fees: Decimal, symbols: list[str]):
    assert float(res.equity.iloc[-1]) == pytest.approx(float(exp_eq), abs=1e-9)
    assert float(res.fees.sum()) == pytest.approx(float(exp_fees), abs=1e-9)
    for s in symbols:
        col = f"Position_{s}" if f"Position_{s}" in res.positions.columns else s
        assert float(res.positions[col].iloc[-1]) == 0.0


@pytest.mark.parametrize("backend", ("python", "rust"))
@pytest.mark.parametrize(
    "symbols,mults",
    [
        (["A", "B"], [2.0, 1.0]),
        (["B", "A"], [1.0, 2.0]),
        (["B", "C"], [1.0, 5.0]),
        (["C", "B"], [5.0, 1.0]),
    ],
    ids=("AB", "BA", "BC", "CB"),
)
def test_ag198_h1_h2_universe_swap_reorder_direct_vs_prepared(backend, symbols, mults):
    idx, openings, data = _make_data(symbols)
    cmds = _make_cmds(idx, symbols)
    exp_eq, exp_fees = _decimal_oracle([Decimal(str(m)) for m in mults])

    ep = QuantBTEndpoint.event_driven_chronological(
        chronology=ChronologicalOHLCV1(openings, "OHLC"),
        input_mode="orders", profile="audit", backend=backend,
        initial_capital=float(CAP), leverage=10.0, fee_rate=float(FEE),
        slippage_bps=0.0, contract_size=dict(zip(symbols, mults)), qty_step=1.0, use_funding=False,
    )
    direct = ep.simulate(data=data, symbols=symbols, order_commands=cmds)
    _assert_result(direct, exp_eq, exp_fees, symbols)

    # Prepared path
    reg = QuantBTEndpoint.prepare_instruments(
        symbols=symbols, contract_size=dict(zip(symbols, mults)), leverage=10.0, qty_step=1.0, fee_rate=float(FEE),
    )
    with QuantBTEndpoint.prepare_market(data, symbols=symbols) as pm:
        prepared = ep.simulate(prepared_market=pm, prepared_instruments=reg, order_commands=cmds)
    _assert_result(prepared, exp_eq, exp_fees, symbols)

    # Negative check on real output via SAME comparator
    with pytest.raises(AssertionError):
        _assert_result(prepared, exp_eq + Decimal("1"), exp_fees, symbols)

    _record({"round": "AG198", "backend": backend, "symbols": symbols, "eq": float(prepared.equity.iloc[-1]), "fees": float(prepared.fees.sum())})


@pytest.mark.parametrize("backend", ("python", "rust"))
def test_ag198_h3_stale_ab_cache_rejected_for_bc_universe(backend):
    idx, openings, data_ab = _make_data(["A", "B"])
    _, _, data_bc = _make_data(["B", "C"])
    cmds_bc = _make_cmds(idx, ["B", "C"])

    ep_bc = QuantBTEndpoint.event_driven_chronological(
        chronology=ChronologicalOHLCV1(openings, "OHLC"),
        input_mode="orders", profile="audit", backend=backend,
        initial_capital=float(CAP), leverage=10.0, fee_rate=float(FEE),
        slippage_bps=0.0, contract_size={"B": 1.0, "C": 5.0}, qty_step=1.0, use_funding=False,
    )
    reg_ab = QuantBTEndpoint.prepare_instruments(
        symbols=["A", "B"], contract_size={"A": 2.0, "B": 1.0}, leverage=10.0, qty_step=1.0, fee_rate=float(FEE),
    )
    reg_bc = QuantBTEndpoint.prepare_instruments(
        symbols=["B", "C"], contract_size={"B": 1.0, "C": 5.0}, leverage=10.0, qty_step=1.0, fee_rate=float(FEE),
    )
    with QuantBTEndpoint.prepare_market(data_ab, symbols=["A", "B"]) as pm_ab:
        with pytest.raises((ValueError, KeyError)):
            ep_bc.simulate(prepared_market=pm_ab, prepared_instruments=reg_bc, order_commands=cmds_bc)

    with QuantBTEndpoint.prepare_market(data_bc, symbols=["B", "C"]) as pm_bc:
        with pytest.raises((ValueError, KeyError)):
            ep_bc.simulate(prepared_market=pm_bc, prepared_instruments=reg_ab, order_commands=cmds_bc)

    _record({"round": "AG198", "case": f"h3_stale_cache_rejected_{backend}"})
