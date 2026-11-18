"""Independent terminal-ledger fixtures; zero account/market executions."""
from copy import deepcopy

import pandas as pd
import pytest

from quantbt.core.accounting_contracts import build_native_accounting_audit
from quantbt.core.orders import Fill
from quantbt.core.results import BacktestResultV2
from quantbt.core.schema import OrderSide


def fixture(*, suffix=0, point=True):
    idx = pd.date_range("2024-01-01", periods=3+suffix, freq="4h", tz="UTC")
    equity = pd.Series([1000., 999.24, 0.] + [0.]*suffix, index=idx)
    metadata = {"liquidation_reason": 2}
    if point:
        metadata["chronological_liquidation_v1"] = dict(prices=(105.,), positions=(19.,),
            close_timestamp_ns=idx[2].value, pre_liquidation_equity=-102.76)
    return BacktestResultV2(equity=equity, returns=equity.pct_change().fillna(0),
        positions=pd.DataFrame({"Position_A": [0., 19., 0.] + [0.]*suffix}, index=idx),
        closes=pd.DataFrame({"Close_A": [100., 100., 105.] + [300.]*suffix}, index=idx),
        symbols=["A"], initial_capital=1000., leverage=2., liquidated=True, liquidation_bar=2,
        fills=(Fill(timestamp=idx[1], symbol="A", side=OrderSide.BUY, qty=19., price=100., fee=.76),),
        fees=pd.Series([0., .76, 0.] + [0.]*suffix, index=idx),
        funding=pd.Series([0., 0., 1197.] + [0.]*suffix, index=idx),
        margin=pd.DataFrame({"initial_margin": [0., 950., 0.] + [0.]*suffix,
            "maintenance_margin": [0., 9.5, 0.] + [0.]*suffix}, index=idx), metadata=metadata)


@pytest.mark.parametrize("suffix", [0, 2])
@pytest.mark.parametrize("point", [False, True])
def test_terminal_transfer_reconciles_without_fictitious_trade(suffix, point):
    result = fixture(suffix=suffix, point=point)
    audit = build_native_accounting_audit(result)
    assert audit.invariants["passed"]
    assert audit.ledger["equity_expected"].tolist() == pytest.approx(result.equity.tolist())
    row = audit.ledger.iloc[2]
    assert row["terminal_position_pnl"] == 95
    assert row["liquidation_cost"] == pytest.approx(-102.76)
    assert row["realized_pnl"] == 0 and row["unrealized_pnl"] == 0
    assert len(result.fills) == 1 and result.fills[0].qty == 19
    assert not bool(audit.liquidation_report.iloc[0]["allocation_is_exchange_fee"])
    assert audit.liquidation_report.iloc[0]["attribution_kind"] == (
        "chronological_point_terminal_allocation" if point else "legacy_terminal_equity_allocation")
    assert audit.symbol_ledger.iloc[2]["terminal_position_pnl"] == 95
    assert audit.symbol_ledger.iloc[2]["position_qty"] == 0


@pytest.mark.parametrize("suffix", [0, 2])
@pytest.mark.parametrize("field", ["equity", "positions"])
def test_expected_paths_do_not_copy_invalid_actual_after_liquidation(suffix, field):
    result = fixture(suffix=suffix)
    if field == "equity":
        result.equity.iloc[-1] = 7
    else:
        result.positions.iloc[-1, 0] = 1
    audit = build_native_accounting_audit(result)
    assert not audit.invariants["passed"]
    assert audit.ledger["equity_expected"].iloc[-1] == pytest.approx(0)
    assert audit.symbol_ledger["position_qty"].iloc[-1] == 0


@pytest.mark.parametrize("key,value", [("prices", (float("nan"),)), ("prices", (0.,)),
    ("positions", (18.,)), ("close_timestamp_ns", 1), ("pre_liquidation_equity", -95.)])
def test_liquidation_point_requires_inventory_clock_and_money_reconciliation(key, value):
    result = fixture()
    result.metadata["chronological_liquidation_v1"][key] = value
    with pytest.raises(ValueError, match="chronological"):
        build_native_accounting_audit(result)


def test_audit_is_projection_and_does_not_mutate_source_money():
    result = fixture(suffix=2)
    before = deepcopy(result)
    build_native_accounting_audit(result)
    pd.testing.assert_series_equal(before.equity, result.equity)
    pd.testing.assert_frame_equal(before.positions, result.positions)
    assert before.fills == result.fills
    assert before.metadata == result.metadata


def test_fills_after_liquidation_cannot_be_hidden_by_flat_projection():
    result = fixture(suffix=2)
    result.fills = (*result.fills, Fill(timestamp=result.equity.index[3], symbol="A",
        side=OrderSide.BUY, qty=1., price=300., fee=0.))
    audit = build_native_accounting_audit(result)
    assert not audit.invariants["passed"]
    assert audit.invariants["fills_after_liquidation_count"] == 1
