"""Economic and reporting boundary for the 08:00 UTC funding debit."""

from dataclasses import replace
from decimal import Decimal

import pandas as pd
import pytest

from quantbt import (
    AccountConfig, BacktestEngineV2, ExecutionConfig, FillReplayTapeV2,
    FundingReplayTapeV2, OrderSide, OrderType, QuantBTEndpoint,
)
from quantbt.core.orders import OrderAction, OrderCommand, OrderIntent


def bars():
    index = pd.date_range("2026-01-01 07:57", periods=6, freq="min", tz="UTC")
    return pd.DataFrame(dict(open=100., high=100., low=100., close=100., volume=50.), index=index)


def replay(mm, *, phase="after_fills_at_close", fee=0., level="audit", side=1, rate=.006):
    endpoint = QuantBTEndpoint.fill_replay(
        accounting_backend="rust_v2", initial_capital=5.1, leverage=200.,
        maintenance_ratio=mm, funding_phase=phase, liquidation_fee_rate=fee, report_level=level,
    )
    fills = FillReplayTapeV2.from_frame(pd.DataFrame([
        dict(bar_index=1, signed_qty=side * 10., price=100., fee=0., symbol="A"),
    ]), symbols=("A",), contract_sizes=(1.,))
    funding = FundingReplayTapeV2.from_frame(pd.DataFrame([
        dict(bar_index=3, rate=side * rate, symbol="A"),
    ]), symbols=("A",))
    return endpoint.backtest(data=bars(), symbols=["A"], fill_replay=fills, funding_replay=funding)


@pytest.mark.parametrize("phase", ["before_fills_at_close", "after_fills_at_close"])
@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("level", ["standard", "audit"])
@pytest.mark.parametrize("fee", [0., .0003])
def test_forced_fill_preserves_signed_cash_and_one_terminal_deficit(phase, side, level, fee):
    result = replay(.005, phase=phase, fee=fee, side=side, level=level)
    expected = float((Decimal("0.006") + Decimal(str(fee))) * 1000 - Decimal("5.1"))
    assert result.funding.tolist() == pytest.approx([0, 0, 0, 6, 0, 0])
    assert result.fees.sum() == pytest.approx(1000 * fee)
    assert result.positions.iloc[:, 0].tolist() == [0, side * 10, side * 10, 0, 0, 0]
    assert result.equity.iloc[-1] == pytest.approx(-expected)
    assert result.liquidated and result.liquidation_bar == 3
    assert result.diagnostics.liquidation_state.tolist() == [0, 0, 0, 6, 6, 6]
    assert result.metadata["bankruptcy_deficit"] == pytest.approx(expected)
    assert result.diagnostics.bankruptcy_deficit.tolist() == pytest.approx([0, 0, 0, expected, 0, 0])
    assert result.metadata["bankruptcy_ledger_v1"]["equity_treatment"] == "signed_terminal_balance"


def test_disabled_maintenance_carries_exposure_without_fabricating_an_insurance_claim():
    result = replay(0.)
    assert not result.liquidated and result.liquidation_bar == -1
    assert result.positions.iloc[-1, 0] == 10
    assert result.equity.iloc[-1] == pytest.approx(-.9)
    assert result.metadata["bankruptcy_deficit"] == 0
    assert result.metadata["ending_deficit"] == pytest.approx(.9)
    assert not result.metadata["liquidation_certified"]
    assert result.diagnostics.bankruptcy_deficit.sum() == 0


def order(index):
    return OrderCommand(timestamp=index[1], order_id="e", symbol="A", side=OrderSide.BUY,
                        order_type=OrderType.MARKET, qty=10.)


def engine(route, *, capital=5.1, rate=.006, size=1., data=None, commands=None):
    frame = bars() if data is None else data
    idx = frame.index
    entry = replace(order(idx), qty=10. / size)
    if route.startswith("target"):
        inputs = dict(target_units=pd.Series(10. / size, index=idx), target_runtime=route.split("-")[1])
    elif route == "intent":
        inputs = dict(orders=[OrderIntent(idx[1], "A", entry.side, entry.order_type, entry.qty)])
    else:
        inputs = dict(order_commands=[entry] if commands is None else commands,
                      native_backend=route, event_engine_version="v2")
    return BacktestEngineV2(
        data=frame, symbols=["A"], backend="native_vectorized" if route.startswith("target") else "native_event",
        account=AccountConfig(capital, leverage=200.), execution=ExecutionConfig(slippage_bps=0.),
        contract_size=size, funding_rate=rate, **inputs,
    ).result


@pytest.mark.parametrize("route", ["target-numba", "target-rust", "intent", "python", "rust"])
@pytest.mark.parametrize("size", [1., 10.])
@pytest.mark.parametrize(("capital", "expected"), [(5.1, .9), (6., 0.), (8., 0.)])
def test_zero_floor_exposes_only_uncovered_loss(route, size, capital, expected):
    result = engine(route, size=size, capital=capital)
    assert result.liquidated and result.liquidation_bar == 3
    assert result.equity.tolist() == pytest.approx([capital] * 3 + [0] * 3)
    assert result.positions.iloc[2, 0] * size == 10 and result.positions.iloc[3, 0] == 0
    assert result.funding.tolist() == pytest.approx([0, 0, 0, 6, 0, 0])
    assert result.metadata["bankruptcy_deficit"] == pytest.approx(expected)
    assert result.diagnostics.bankruptcy_deficit.tolist() == pytest.approx([0, 0, 0, expected, 0, 0])
    record = result.metadata["bankruptcy_ledger_v1"]
    assert record["equity_treatment"] == "zero_equity_legacy"
    assert record["pre_floor_equity"] == pytest.approx(capital - 6)
    assert record["bar"] == 3 and record["timestamp_ns"] == bars().index[3].value


@pytest.mark.parametrize("route", ["python", "rust"])
def test_v2_amend_reprices_and_resizes_a_working_limit(route):
    idx = bars().index
    entry = replace(order(idx), price=95., order_type=OrderType.LIMIT)
    amend = OrderCommand(timestamp=idx[2], action=OrderAction.AMEND, target_order_id="e", qty=1., price=101.)
    result = engine(route, capital=1000., rate=0., commands=[entry, amend])
    assert [(fill.order_id, fill.qty) for fill in result.fills] == [("e", 1.)]
    assert result.positions.iloc[:, 0].tolist() == [0., 0., 1., 1., 1., 1.]


@pytest.mark.parametrize("route", ["python", "rust"])
@pytest.mark.parametrize("requirement", ["mark_px", "post_only", "working_im"])
def test_legacy_event_cannot_silently_claim_venue_semantics(route, requirement):
    frame = bars()
    entry = replace(order(frame.index), order_type=OrderType.LIMIT, price=101.)
    if requirement == "mark_px":
        frame["mark_px"] = [100., 100., 1., 1., 1., 1.]
    else:
        entry.metadata[requirement] = True
    with pytest.raises(NotImplementedError, match=requirement):
        engine(route, capital=1000., rate=0., data=frame, commands=[entry])


@pytest.mark.parametrize("route", ["target-numba", "target-rust", "intent", "python", "rust"])
def test_funding_floor_uses_the_carried_mark_change_not_just_the_debit(route):
    frame = bars()
    frame.iloc[3:, :4] = 101.
    result = engine(route, data=frame, size=10., rate=.016)
    assert result.funding.iloc[3] == pytest.approx(16.16)
    assert result.metadata["bankruptcy_deficit"] == pytest.approx(1.06)


@pytest.mark.parametrize("rate", [.0002, -.006])
def test_maintenance_breach_is_distinct_from_bankruptcy(rate):
    result = replay(.005, rate=rate)
    assert result.liquidated == (rate > 0)
    assert result.equity.iloc[-1] == pytest.approx(5.1 - 1000 * rate)
    assert result.metadata["bankruptcy_deficit"] == 0
    assert result.diagnostics.bankruptcy_deficit.sum() == 0


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("new_at_fixing", [False, True])
def test_chronological_point_includes_only_fills_before_funding(backend, version, new_at_fixing):
    from quantbt import ChronologicalOHLCV1, CloseIngressOHLCV1
    from quantbt.core.funding_clock import FundingEventRates

    frame = bars()
    index = frame.index
    cls = ChronologicalOHLCV1 if version == 4 else CloseIngressOHLCV1
    profile = cls(opening_ns=tuple((index - pd.Timedelta(minutes=1)).asi8.tolist()), path="OHLC")
    rates = FundingEventRates(pd.Series([.006], index=index[3:4]))
    endpoint = QuantBTEndpoint.event_driven_chronological(
        chronology=profile, input_mode="orders", profile="audit", backend=backend,
        initial_capital=5.1, leverage=200., fee_rate=0., slippage_bps=0.,
        use_funding=True, funding_rate=rates, qty_step=1.,
    )
    entry = replace(order(index), timestamp=index[3 if new_at_fixing else 1])
    result = endpoint.simulate(data=frame, symbols=["A"], order_commands=[entry])
    if version == 5 and new_at_fixing:
        assert not result.liquidated and result.funding.sum() == 0.
        assert result.positions.iloc[-1, 0] == 10.
        assert "bankruptcy_ledger_v1" not in result.metadata
        return
    assert result.liquidated and result.liquidation_bar == 3
    assert result.funding.sum() == pytest.approx(6)
    assert result.metadata["bankruptcy_ledger_v1"]["source"] == "chronological_liquidation_v1"
    assert result.diagnostics.bankruptcy_deficit.sum() == pytest.approx(.9)
    assert result.metadata["chronological_liquidation_v1"]["pre_liquidation_equity"] == pytest.approx(-.9)
    ledger = result.metadata["accounting_ledger_v1"]
    assert ledger.bankruptcy_deficit.sum() == pytest.approx(.9)
    assert ledger.equity_residual.abs().max() < 1e-12


@pytest.mark.parametrize("requirement", ["post_only", "working_im", "placement_reference", "mark_px"])
@pytest.mark.parametrize("cls", [OrderCommand, OrderIntent])
def test_candle_metadata_cannot_enable_an_unsupported_contract(cls, requirement):
    options = dict(timestamp=bars().index[1], symbol="A", order_type=OrderType.LIMIT,
                   side=OrderSide.BUY, price=100., qty=1.)
    with pytest.raises(NotImplementedError, match=requirement):
        cls(**options, metadata={requirement: True})
    assert cls(**options, metadata={"post_only": False}).qty == 1.


@pytest.mark.parametrize("backend", ["python", "rust"])
def test_net_funding_charge_reconciles_across_contract_sizes_and_opposite_sides(backend):
    frame = bars()
    idx = frame.index
    entry = order(idx)
    second = replace(entry, symbol="B", order_id="short", side=OrderSide.SELL, qty=1.)
    result = BacktestEngineV2(
        data={"A": frame, "B": frame}, symbols=["A", "B"], backend="native_event",
        account=AccountConfig(10.1, leverage=200.), execution=ExecutionConfig(slippage_bps=0.),
        contract_size={"A": 1., "B": 10.}, funding_rate={"A": .014, "B": .003},
        native_backend=backend, event_engine_version="v2", order_commands=[entry, second],
    ).result
    assert result.positions.iloc[2].tolist() == [10., -1.]
    assert result.funding.sum() == pytest.approx(11.)
    assert result.metadata["bankruptcy_deficit"] == pytest.approx(.9)
    assert result.diagnostics.bankruptcy_deficit.sum() == pytest.approx(.9)


@pytest.mark.parametrize("label", ["mark_px", "MARK_PX"])
def test_preparation_cannot_discard_the_mark_stream(label):
    from quantbt.core.event_chronology_contract import chronological_market_frames

    with pytest.raises(NotImplementedError, match="mark_px"):
        chronological_market_frames({"A": bars().assign(**{label: 1.})})
