"""Independent ledger and timing oracles for public endpoints and SDK readback."""

from dataclasses import replace
import pickle

import pandas as pd
import pytest

from quantbt import (
    AccountConfig, ChronologicalOHLCV1, CloseIngressOHLCV1, NativeOptionConfig,
    OptionInstrumentRegistry, OptionLedger, OptionMarginConfig, OptionPackageIntent,
    OptionPackageLeg, QuantBTEndpoint, build_portfolio_nautilus_validation_report,
    calculate_option_margin, liquidate_option_positions,
)
from quantbt.core.funding_clock import FundingEventRates
from quantbt.core.orders import Fill, OrderCommand
from quantbt.core.schema import LiquiditySide, OrderSide, OrderType
from tests.options.conftest import _row, ns
from tests.options.test_phase6_margin import _linear_spec
from tests.q12116.test_chronological_input_funding_replacement import prepared_result


OPTION = replace(_linear_spec("BTC-USD-LITERAL-C"), quote_currency="USD",
                 settlement_currency="USD", premium_currency="USD")
PORTFOLIO_INDEX = pd.date_range("2026-01-01T06:00Z", periods=5, freq="h")
BTC, ETH = "BTCUSDT-PERP.BINANCE", "ETHUSDT-PERP.BINANCE"


@pytest.mark.parametrize("mark,ask,enabled,close_price,nav", [
    (106., 100., True, 100., 102.),
    (106., 104., True, 104., 98.),
    (102., 100., True, None, 100.),
    (106., 100., False, None, 96.),
])
def test_options_decide_on_mark_and_execute_on_adverse_quote(mark, ask, enabled, close_price, nav):
    now = ns("2026-01-01 00:00")
    rows = [
        _row(now + i * 1_000_000_000, i + 1, OPTION.symbol, OPTION.strike, "call", OPTION.expiry_ns,
             100_000., 100., ask if i else 100., .5)
        for i in range(2)
    ]
    for row in rows:
        row.update(underlying_id=OPTION.underlying_id, settlement_currency="USD")
    rows[-1]["mark_price"] = mark
    config = NativeOptionConfig(
        account=AccountConfig(initial_capital=102.),
        margin=OptionMarginConfig(maintenance_ratio=.95, short_option_margin_rate=0.),
        liquidate_on_maintenance_breach=enabled,
    )
    order = OptionPackageIntent(
        timestamp_ns=now, package_id="short",
        legs=(OptionPackageLeg(instrument_id=OPTION.symbol, side=OrderSide.SELL, ratio=1.),),
    )
    result = QuantBTEndpoint.options(option_config=config).backtest(
        chain=pd.DataFrame(rows), instruments=OptionInstrumentRegistry.from_iterable([OPTION]), packages=(order,),
    )
    expected = [(-1, 100.)] + ([(1, close_price)] if close_price is not None else [])
    assert [(fill.side.sign, fill.price) for fill in result.fills] == expected
    assert bool(result.liquidated) is (close_price is not None)
    assert result.equity.iloc[-1] == pytest.approx(nav)
    assert result.positions.iat[-1, 0] == (0. if close_price is not None else -1.)


@pytest.mark.parametrize("bad_quote", ["crossed", "future", None])
def test_option_sdk_validates_all_quotes_and_releases_all_option_margin(bad_quote):
    other = replace(OPTION, symbol="OTHER")
    instruments = {spec.symbol: spec for spec in (OPTION, other)}
    ledger = OptionLedger.from_cash({"USD": 20.})
    for spec in instruments.values():
        ledger.apply_fill(Fill(timestamp=1, symbol=spec.symbol, side=OrderSide.SELL,
                               qty=1., price=10., liquidity=LiquiditySide.TAKER), spec, timestamp_ns=1)
    requirement = calculate_option_margin(
        ledger, instruments, dict.fromkeys(instruments, 18.), {OPTION.underlying_id: 100_000.},
        config=OptionMarginConfig(maintenance_ratio=.9, short_option_margin_rate=0.),
    )
    before = ledger.clone()
    bids = dict.fromkeys(instruments, 17.)
    if bad_quote == "crossed":
        bids[other.symbol] = 20.
    kwargs = dict(bid_prices=bids, ask_prices=dict.fromkeys(instruments, 19.),
                  margin_requirement=requirement, conversion_rates={}, timestamp_ns=2,
                  fee_rate=.01, quote_timestamp_ns=3 if bad_quote == "future" else 2)
    if bad_quote:
        with pytest.raises(ValueError, match="crossed" if bad_quote == "crossed" else "quote_timestamp_ns"):
            liquidate_option_positions(ledger, instruments, **kwargs)
        assert ledger == before
    else:
        result = liquidate_option_positions(ledger, instruments, **kwargs)
        assert result.breached and result.final_positions == {}
        assert ledger.cash == {"USD": pytest.approx(1.62)}
        assert ledger.fees == {"USD": pytest.approx(.38)}
        assert before.margin_locked == {"USD": 36.}
        assert ledger.margin_locked == {"USD": 0.}


def _candles(values):
    return pd.DataFrame({key: values for key in ("open", "high", "low", "close")},
                        index=PORTFOLIO_INDEX).assign(volume=1000.)


def _portfolio(data, targets, **kwargs):
    pytest.importorskip("nautilus_trader")
    return QuantBTEndpoint.portfolio(
        backend="nautilus", initial_capital=kwargs.pop("initial_capital", 1000.),
        sizing="target_units", use_funding=False, report_level="full", **kwargs,
    ).simulate(data=data, positions=pd.DataFrame(targets, index=PORTFOLIO_INDEX))


@pytest.mark.parametrize("leverage,qty,nav", [(1., 0., 102.), (20., 3., 131.8866)])
def test_close_bar_leverage_uses_actual_account(leverage, qty, nav):
    result = _portfolio({BTC: _candles([100., 100., 100., 110., 110.])},
                        {BTC: [0., 3., 3., 0., 0.]}, leverage=leverage, initial_capital=102.)
    assert result.leverage == result.metadata["run_config"]["account"]["leverage"] == leverage
    assert result.positions.iat[1, 0] == qty
    assert len(result.fills) == (2 if qty else 0)
    assert result.equity.iloc[-1] == pytest.approx(nav)


@pytest.mark.parametrize("short_step", (1., 2.))
def test_close_bar_neutral_blocks_single_sided_entry_after_lot_rounding(short_step):
    result = _portfolio({BTC: _candles([100., 100., 100., 130., 130.]), ETH: _candles(100.)},
                        {BTC: [0., 1., 1., 0., 0.], ETH: [0., -1., -1., 0., 0.]},
                        portfolio_mode="market_neutral", qty_step={BTC: 1., ETH: short_step})
    paired = short_step == 1.
    assert result.positions.iloc[1].tolist() == ([1., -1.] if paired else [0., 0.])
    assert len(result.fills) == (4 if paired else 0)
    assert result.equity.iloc[-1] == pytest.approx(1029.8786 if paired else 1000.)
    assert result.metadata["portfolio_net_notional"].iloc[1] == 0.
    if not paired:
        assert {receipt["reason"] for receipt in result.metadata["nautilus_order_refusals"]} == {
            "market_neutral_requires_both_sides",
        }


@pytest.mark.parametrize("hold", (True, False))
def test_close_target_retries_while_active_and_readback_counts_only_fills(hold):
    result = _portfolio({BTC: _candles([100., 100., 160., 180., 180.])},
                        {BTC: [0., 1., float(hold), 0., 0.]}, min_notional=150.)
    expected = [(PORTFOLIO_INDEX[2], 160.), (PORTFOLIO_INDEX[3], 180.)] if hold else []
    assert [(fill.timestamp, fill.price) for fill in result.fills] == expected
    assert result.equity.iloc[-1] == pytest.approx(1019.9388 if hold else 1000.)
    assert result.metadata["portfolio_nautilus_validation_report"]["nautilus_fills"] == len(expected)
    if not hold:
        # Historical inputs sometimes preserve intent counts and omit all execution evidence.
        metadata = {key: value for key, value in result.metadata.items()
                    if key not in {"nautilus_execution_facts_v1", "fills_count", "executed_fills_count", "fills_report"}}
        result = replace(result, metadata=metadata)
        report = build_portfolio_nautilus_validation_report(result, result)
        assert report["status"] == "unavailable" and report["nautilus_fills"] is None


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("clock", [ChronologicalOHLCV1, CloseIngressOHLCV1])
@pytest.mark.parametrize("prepared", [False, True])
def test_funding_event_rows_own_sparse_and_zero_clock(backend, clock, prepared):
    index = pd.date_range("2025-01-01T06:00Z", periods=12, freq="h").as_unit("ns")
    opening = tuple((index - pd.Timedelta(hours=1)).asi8)
    tape = (OrderCommand(index[1], symbol="E", order_id="long", side=OrderSide.BUY, qty=1.,
                         order_type=OrderType.MARKET),)
    candles = pd.DataFrame({field: 100. for field in ("open", "high", "low", "close")}, index=index)

    def run(rate, data=candles, enabled=True):
        market = QuantBTEndpoint.event_driven_chronological(
            chronology=clock(opening, "OLHC"), input_mode="orders", backend=backend, profile="audit",
            initial_capital=10000., leverage=5., qty_step=1., fee_rate=.001, contract_size=10.,
            use_funding=enabled, funding_rate=rate,
        )
        if prepared:
            return prepared_result(market, data, tape, multiplier=10.)
        return market.simulate(data=data, order_commands=tape, symbols=["E"])

    sparse = FundingEventRates(pd.Series(.01, index=index[2:3]))
    zero = FundingEventRates(pd.Series(0., index=index[2:3]))
    empty = FundingEventRates(pd.Series(dtype=float, index=index[:0]))
    data_with_clock = candles.assign(funding_rate=0., funding_event_mask=index == index[2])
    conflict = candles.assign(funding_rate=0., funding_event_mask=index == index[1])
    empty_frame = candles.assign(funding_rate=0., funding_event_mask=False)
    for rate, data in ((zero, conflict), (zero, empty_frame), (empty, data_with_clock)):
        with pytest.raises(ValueError, match="conflicts with .* event times"):
            run(rate, data)

    def events(result):
        trace = result.metadata["chronology_lifecycle_v1"]
        return trace.loc[trace.event_name == "funding_settlement", "timestamp"].tolist()

    for rate, expected_clock, expected_cost in (
        (sparse, [index[2]], 10.), (empty, [], 0.), (.01, [index[2], index[10]], 20.),
    ):
        result = run(rate)
        assert events(result) == expected_clock and result.funding.sum() == expected_cost
        assert result.equity.iloc[-1] == 9999. - expected_cost
    assert events(run(zero, data_with_clock)) == [index[2]]
    assert events(run(sparse, conflict, enabled=False)) == []
    if prepared:
        with QuantBTEndpoint.prepare_market(empty_frame, symbols=["E"]) as handle:
            restored = pickle.loads(pickle.dumps(handle))
        assert restored.funding_schedule_declared


def test_close_growth_uses_marked_held_position_and_keeps_exit():
    result = _portfolio({BTC: _candles([100., 100., 90., 90., 90.])},
                        {BTC: [0., 1., 2., 1., 0.]}, initial_capital=120., leverage=1.)
    assert result.positions.iloc[:, 0].tolist() == [0., 1., 1., 1., 0.]
    assert result.equity.iloc[-1] == pytest.approx(109.9658)
    refusal, = result.metadata["nautilus_order_refusals"]
    assert refusal["reason"] == "insufficient_initial_margin"
    assert refusal["timestamp_ns"] == PORTFOLIO_INDEX[2].value
    restored = pickle.loads(pickle.dumps(result))
    assert build_portfolio_nautilus_validation_report(result, restored)["nautilus_fills"] == 2


def test_legacy_report_distinguishes_missing_and_observed_empty_fills():
    from quantbt.adapters.nautilus.reports import result_from_nautilus_reports

    account_report = pd.DataFrame({"total": [1000.]}, index=PORTFOLIO_INDEX[:1])
    for evidence, count in ((None, None), (pd.DataFrame(), 0)):
        result = result_from_nautilus_reports(
            account_report=account_report, symbols=[BTC], initial_capital=1000., fills_report=evidence,
        )
        report = build_portfolio_nautilus_validation_report(result, result)
        assert report["nautilus_fills"] == count
        assert (report["status"] == "unavailable") is (evidence is None)


def test_funding_overlay_validates_the_sparse_schedule_of_reusable_arrays():
    from quantbt.backends.native_event import NativeEventBackend, NativeEventConfig

    index = pd.date_range("2025-01-01T06:00Z", periods=12, freq="h").as_unit("ns")
    observed = {"E": pd.Series(100., index=index)}
    rate = FundingEventRates(pd.Series(0., index=index[2:3]))
    backend = NativeEventBackend(NativeEventConfig(account=AccountConfig(initial_capital=1000.), use_funding=True))
    arrays = backend.prepare_market_arrays(index, observed, observed, observed, funding_rate=rate)
    assert index[arrays.is_funding_bar].tolist() == [index[2]]
    backend._bind_raw_prepared_market(arrays, index, ["E"], observed, observed, observed, rate)
    backend._bind_raw_prepared_market(arrays, index, ["E"], {}, None, None, rate)
    moved = FundingEventRates(pd.Series(0., index=index[10:11]))
    with pytest.raises(ValueError, match="funding_mask|is_funding_bar"):
        backend._bind_raw_prepared_market(arrays, index, ["E"], {}, None, None, moved)
