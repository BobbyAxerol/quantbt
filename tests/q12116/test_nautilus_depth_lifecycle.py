import pandas as pd
import pytest

from quantbt import (
    BracketOrderSpec,
    DcaGridSpec,
    NautilusExecutionDepthConfig,
    OrderSide,
    QuantBTEndpoint,
    TimeInForce,
    build_nautilus_depth_execution_report,
    build_nautilus_depth_parity_summary,
)


SYMBOL = "ETHUSDT-PERP.BINANCE"


def _market():
    calendar = pd.date_range("2026-02-01T06:00Z", periods=5, freq="h")
    return pd.DataFrame({
        "open": 100., "high": 100., "low": 100., "close": 100., "volume": 1000.,
    }, index=calendar)


def _dca(frame, tif, depth):
    spec = DcaGridSpec(
        symbol=SYMBOL, entry_timestamp=frame.index[1], side=OrderSide.BUY,
        entry_price=100., base_qty=1., safety_qty=1., safety_order_count=1,
        step_pct=.05, safety_tif=tif,
    )
    return QuantBTEndpoint.nautilus_dca_grid(
        spec=spec, initial_capital=1000., use_funding=False, nautilus_depth_config=depth,
    ).simulate(data=frame)


def _fill_rows(result):
    return [(fill.timestamp, fill.side, fill.qty, fill.price) for fill in result.fills]


@pytest.mark.parametrize("tif", [TimeInForce.GTC, TimeInForce.IOC, TimeInForce.FOK])
@pytest.mark.parametrize("touch_bar", [1, 2])
def test_depth_dca_respects_submission_and_later_gtc_touch(tif, touch_bar):
    pytest.importorskip("nautilus_trader")
    frame = _market()
    frame.loc[frame.index[touch_bar], "low"] = 90.
    frame.loc[frame.index[2]:, ["high", "close"]] = 105.
    depth = NautilusExecutionDepthConfig(max_participation_rate=1.)
    result = _dca(frame, tif, depth)
    native = _dca(frame, tif, None)
    expected = [(frame.index[1], OrderSide.BUY, 1., 100.)]
    if tif is TimeInForce.GTC and touch_bar == 2:
        expected.append((frame.index[2], OrderSide.BUY, 1., 95.))
    assert _fill_rows(result) == _fill_rows(native) == expected
    if tif is TimeInForce.GTC:
        assert list(result.metadata["nautilus_depth_order_report"]["status"]) == ["filled", "native_lifecycle"]
        summary = build_nautilus_depth_parity_summary(result)
        assert summary["status"] == "native_lifecycle_unmodeled"
        report = build_nautilus_depth_execution_report(result)
        assert report["receipt_count"].tolist() == [1, len(expected) - 1]
    assert result.positions.iloc[-1, 0] == len(expected)
    assert result.fees.sum() == pytest.approx(.059 if len(expected) == 2 else .04)
    assert result.equity.iloc[-1] == pytest.approx(1014.941 if len(expected) == 2 else 1004.96)


@pytest.mark.parametrize(("touch", "price"), [("tp", 110.), ("sl", 90.), ("both", 110.)])
def test_depth_bracket_uses_native_parent_fill_and_oco_ack(touch, price):
    pytest.importorskip("nautilus_trader")
    frame = _market()
    if touch in {"tp", "both"}:
        frame.loc[frame.index[3], "high"] = 111.
    if touch in {"sl", "both"}:
        frame.loc[frame.index[3], "low"] = 89.
    spec = BracketOrderSpec(
        symbol=SYMBOL, entry_timestamp=frame.index[1], exit_timestamp=frame.index[2],
        side=OrderSide.BUY, qty=1., take_profit_price=110., stop_loss_price=90.,
    )
    result = QuantBTEndpoint.nautilus_bracket_orders(
        spec=spec, initial_capital=1000., use_funding=False,
        nautilus_depth_config=NautilusExecutionDepthConfig(max_participation_rate=1.),
    ).simulate(data=frame)
    assert _fill_rows(result) == [
        (frame.index[1], OrderSide.BUY, 1., 100.),
        (frame.index[3], OrderSide.SELL, 1., price),
    ]
    assert result.positions.iloc[-1, 0] == 0.
    assert result.fees.sum() == pytest.approx(.062 if price == 110. else .076)
    assert result.equity.iloc[-1] == pytest.approx(1009.938 if price == 110. else 989.924)
    cancel, = result.metadata["oco_cancellations"]
    ack, = result.metadata["oco_cancel_acknowledgments"]
    assert cancel["canceled_client_order_id"] == ack["client_order_id"]
    assert ack["timestamp_ns"] == frame.index[3].value
    assert not result.metadata["oco_cancel_errors"]


def test_depth_protection_waits_for_actual_parent_even_if_preflight_predicted_fill():
    pytest.importorskip("nautilus_trader")
    frame = _market()
    frame.loc[frame.index[3], "high"] = 111.
    spec = BracketOrderSpec(
        symbol=SYMBOL, entry_timestamp=frame.index[1], exit_timestamp=frame.index[2],
        side=OrderSide.BUY, qty=100000., take_profit_price=110., stop_loss_price=90.,
    )
    result = QuantBTEndpoint.nautilus_bracket_orders(
        spec=spec, initial_capital=1000., use_funding=False,
        nautilus_depth_config=NautilusExecutionDepthConfig(),
    ).simulate(data=frame)
    assert result.metadata["orders_report"]["status"].tolist() == ["DENIED"]
    assert result.metadata["package_order_map"]["client_order_id"].notna().tolist() == [True, False, False]
    assert not result.fills
    assert result.equity.iloc[-1] == 1000.


@pytest.mark.parametrize(("depth", "match"), [
    (NautilusExecutionDepthConfig(max_participation_rate=1., allow_partial_fills=True), "participation budget"),
    (NautilusExecutionDepthConfig(queue_ahead_qty=.01), "queue"),
    (NautilusExecutionDepthConfig(depth_model="synthetic_book"), "synthetic book"),
])
def test_depth_refuses_unowned_dynamic_capacity_before_engine(monkeypatch, depth, match):
    import quantbt.adapters.nautilus as nautilus

    def engine_must_not_start(*args, **kwargs):
        pytest.fail("unsupported resting depth reached Nautilus")

    monkeypatch.setattr(nautilus, "NautilusBacktestEngine", engine_must_not_start)
    frame = _market()
    frame.loc[frame.index[2], ["low", "volume"]] = (90., .5)
    with pytest.raises(NotImplementedError, match=match):
        _dca(frame, TimeInForce.GTC, depth)


@pytest.mark.parametrize("safety_qty", [1., 100000.])
def test_depth_parity_requires_actual_fill_for_each_projected_fill(safety_qty):
    pytest.importorskip("nautilus_trader")
    frame = _market()
    frame["volume"] = 1e7
    spec = DcaGridSpec(
        symbol=SYMBOL, entry_timestamp=frame.index[1], entry_price=100. / .95,
        side=OrderSide.BUY, base_qty=1., safety_qty=safety_qty, safety_order_count=1,
        step_pct=.05, safety_tif=TimeInForce.IOC,
    )
    result = QuantBTEndpoint.nautilus_dca_grid(
        spec=spec, initial_capital=1000., use_funding=False,
        nautilus_depth_config=NautilusExecutionDepthConfig(max_participation_rate=1.),
    ).simulate(data=frame)
    summary = build_nautilus_depth_parity_summary(result)
    assert summary["nautilus_orders"] == summary["accepted_after_depth"] == 2
    report = build_nautilus_depth_execution_report(result)
    if safety_qty == 1.:
        assert report["comparison_status"].tolist() == ["matched", "matched"]
        assert summary["passed"]
    else:
        assert result.metadata["orders_report"]["status"].tolist() == ["FILLED", "DENIED"]
        assert report["comparison_status"].tolist() == ["matched", "missing_fill"]
        assert report["filled_qty_diff"].tolist() == [0., -safety_qty]
        assert summary["status"] == "execution_diff"
        assert not summary["passed"]
