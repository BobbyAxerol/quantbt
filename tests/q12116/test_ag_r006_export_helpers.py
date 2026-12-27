"""AG-R006: Direct tests for QuantBTEndpoint.export_orders, export_fills, and latest_orders.

Reconciles exported CSV rows and `latest_orders` directly against the executed
result's order/fill records (count, order/fill identifiers, sides, quantities,
prices) plus checks empty-result / missing-result failure contracts.
"""
from __future__ import annotations

from dataclasses import dataclass
import pandas as pd
import pytest

from quantbt.core.results import BacktestResultV2
from quantbt.endpoint import QuantBTEndpoint


@dataclass(frozen=True)
class _FillStub:
    order_id: int
    symbol: str
    side: int
    qty: float
    price: float
    fee: float


@dataclass(frozen=True)
class _OrderStub:
    order_id: int
    symbol: str
    side: int
    qty: float
    status: str


def _endpoint_with_result(result: BacktestResultV2) -> QuantBTEndpoint:
    ep = QuantBTEndpoint.orders()
    ep.result = result
    return ep


def _sample_result(*, fills=(), orders=(), metadata=None) -> BacktestResultV2:
    idx = pd.date_range("2026-01-01", periods=3, freq="1h", tz="UTC")
    res = BacktestResultV2(
        equity=pd.Series([10_000.0, 10_005.0, 10_002.0], index=idx),
        returns=pd.Series([0.0, 0.0005, -0.0003], index=idx),
        positions=pd.DataFrame({"BTC": [0.0, 1.0, 0.0]}, index=idx),
        trades=[],
        closes=pd.DataFrame({"BTC": [100.0, 105.0, 102.0]}, index=idx),
        symbols=["BTC"],
        initial_capital=10_000.0,
        metadata={} if metadata is None else metadata,
    )
    res.fills = tuple(fills)
    res.orders = tuple(orders)
    return res


def test_latest_orders_matches_result_orders_and_empty_control():
    orders = (
        _OrderStub(10, "BTC", 1, 2.0, "FILLED"),
        _OrderStub(11, "BTC", -1, 2.0, "FILLED"),
    )
    ep = _endpoint_with_result(_sample_result(orders=orders))
    assert ep.latest_orders == orders

    empty_ep = _endpoint_with_result(_sample_result())
    assert empty_ep.latest_orders == ()


def test_export_fills_csv_reconciles_with_fill_ledger(tmp_path):
    fills = (
        _FillStub(10, "BTC", 1, 2.0, 100.0, 0.2),
        _FillStub(11, "BTC", -1, 2.0, 105.0, 0.21),
    )
    out = tmp_path / "fills.csv"
    ep = _endpoint_with_result(_sample_result(fills=fills))
    ep.export_fills(out)
    df = pd.read_csv(out)
    assert len(df) == len(fills)
    assert df["order_id"].tolist() == [10, 11]
    assert df["side"].tolist() == [1, -1]
    assert df["qty"].tolist() == [2.0, 2.0]
    assert df["price"].tolist() == [100.0, 105.0]
    assert df["fee"].tolist() == pytest.approx([0.2, 0.21])


def test_export_orders_csv_prefers_order_report_then_orders_report(tmp_path):
    report = pd.DataFrame(
        [
            {"order_id": 10, "symbol": "BTC", "side": 1, "qty": 2.0, "status": "FILLED"},
            {"order_id": 11, "symbol": "BTC", "side": -1, "qty": 2.0, "status": "FILLED"},
        ]
    )
    out1 = tmp_path / "orders.csv"
    _endpoint_with_result(_sample_result(metadata={"order_report": report})).export_orders(out1)
    pd.testing.assert_frame_equal(pd.read_csv(out1, index_col=0), report)

    out2 = tmp_path / "nautilus_orders.csv"
    _endpoint_with_result(_sample_result(metadata={"orders_report": report})).export_orders(out2)
    pd.testing.assert_frame_equal(pd.read_csv(out2, index_col=0), report)


def test_export_helpers_fail_loudly_without_result(tmp_path):
    ep = QuantBTEndpoint.orders()
    with pytest.raises(RuntimeError):
        _ = ep.latest_orders
    with pytest.raises(RuntimeError):
        ep.export_orders(tmp_path / "missing_o.csv")
    with pytest.raises(RuntimeError):
        ep.export_fills(tmp_path / "missing_f.csv")
