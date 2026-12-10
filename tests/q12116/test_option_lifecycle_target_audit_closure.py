"""Independent lifecycle and accounting oracles for the NEXT-07 audit findings."""

from dataclasses import replace

import numpy as np
import pandas as pd
import pytest

from quantbt import (
    AccountConfig, IntrabarIntentTape, NativeOptionConfig, OptionInstrumentRegistry,
    OptionMarginConfig, OptionPackageIntent, OptionPackageLeg, OptionSettlementEvent,
    QuantBTEndpoint, build_portfolio_nautilus_validation_report,
)
from quantbt.core.intrabar_reference import IntrabarLevelMode
from quantbt.core.schema import OrderSide
from quantbt.options.cache import OptionPreparedRunCache
from quantbt.options.execution import OptionExecutionConfig, execute_option_package
from quantbt.options.tape import prepare_option_tape
from tests.options.conftest import _row, ns
from tests.q12116.test_endpoint_domain_audit_closure import BTC, OPTION, PORTFOLIO_INDEX, _candles


START = ns("2026-01-01 00:00")
END = START + 1_000_000_000
LONG = replace(OPTION, symbol="A-LONG", strike=101_000., expiry_ns=START + 5)
SHORT = replace(OPTION, symbol="B-SHORT", expiry_ns=START + 5)
MARGIN = OptionMarginConfig(maintenance_ratio=.95, short_option_margin_rate=0., long_option_margin_rate=0.)


def _quote(clock, spec=OPTION, *, price=100., mark=None, ask_size=12.):
    source = _row(clock, clock-START+1, spec.symbol, spec.strike, "call", spec.expiry_ns,
                  100_000., price, price, .5)
    source.update(underlying_id=spec.underlying_id, settlement_currency="USD", ask_size=ask_size)
    if mark is not None:
        source["mark_price"] = mark
    return source


def _package(clock, name, spec=OPTION, side=OrderSide.BUY):
    return OptionPackageIntent(clock, name, (OptionPackageLeg(spec.symbol, side, 1.),))


def _event(clock, spec, *, source_clock=None, intrinsic=0.):
    return OptionSettlementEvent(
        spec.symbol, clock, spec.strike + intrinsic,
        source="settlement_fixture", source_timestamp_ns=clock if source_clock is None else source_clock,
        last_trading_timestamp_ns=START, expiry_timestamp_ns=spec.expiry_ns, source_is_official=True,
    )


def _engine(quotes, packages, *, specs=(OPTION,), settlements=(), capital=1000., margin=MARGIN, prepared_cache=None,
            **config):
    endpoint = QuantBTEndpoint.options(
        option_config=NativeOptionConfig(account=AccountConfig(initial_capital=capital), margin=margin, **config),
    )
    return endpoint.backtest(
        chain=pd.DataFrame(quotes), instruments=OptionInstrumentRegistry.from_iterable(specs),
        packages=packages, settlement_events=settlements, prepared_cache=prepared_cache,
    )


@pytest.mark.parametrize("next_clock,depth,reject_first,expected", [
    (START, 1., False, [START]),
    (START+1, 1., False, [START]),
    (END, 1., False, [START, END]),
    (START, 2., False, [START, START]),
    (START, 1., True, [START]),
])
def test_quote_capacity_follows_the_committed_snapshot(next_clock, depth, reject_first, expected):
    first = _package(START, "a-first")
    if reject_first:
        first = replace(first, max_debit=50.)
    result = _engine([_quote(START, ask_size=depth), _quote(END, ask_size=1.)],
                     [first, _package(next_clock, "b-second")])
    assert [fill.timestamp for fill in result.fills] == expected
    assert sum(fill.qty for fill in result.fills) == len(expected)
    if reject_first:
        assert all(fill.metadata["package_id"] == "b-second" for fill in result.fills)


@pytest.mark.parametrize("available", [1., 2.])
def test_atomic_shared_quote_rolls_back_in_sdk_and_endpoint(available):
    first = _package(START, "a-atomic")
    first = replace(first, legs=first.legs * 2)
    quotes = [_quote(START, ask_size=available)]
    registry = OptionInstrumentRegistry.from_iterable([OPTION])
    tape = prepare_option_tape(pd.DataFrame(quotes), registry)
    package = execute_option_package(first, tape)
    assert len(package.fills) == (2 if available == 2. else 0)
    assert package.cash == (-200. if available == 2. else 0.)
    result = _engine(quotes, [first, _package(START, "b-single")])
    assert [fill.metadata["package_id"] for fill in result.fills] == (
        ["a-atomic", "a-atomic"] if available == 2. else ["b-single"]
    )


def test_prepared_option_cache_reuses_data_and_resets_depth_each_run():
    quotes = [_quote(START, ask_size=1.)]
    registry = OptionInstrumentRegistry.from_iterable([OPTION])
    cache = OptionPreparedRunCache.from_chain(pd.DataFrame(quotes), registry)
    packages = [_package(START, "first"), _package(START, "second")]
    for _ in range(2):
        result = _engine(quotes, packages, prepared_cache=cache)
        assert sum(fill.qty for fill in result.fills) == 1.
        assert result.fills[0].metadata["package_id"] == "first"


@pytest.mark.parametrize("fee_rate", [0., .01])
@pytest.mark.parametrize("size,fill_qty,cash,nav,residual", [
    (0., 0., 202., 96., -1.),
    (.25, .25, 177., 97.5, -.75),
    (1., 1., 102., 102., 0.),
])
def test_liquidation_is_bounded_by_ask_depth(size, fill_qty, cash, nav, residual, fee_rate):
    result = _engine([_quote(START), _quote(END, mark=106., ask_size=size)],
                     [_package(START, "short", side=OrderSide.SELL)], capital=102.,
                     margin=replace(MARGIN, liquidation_fee_rate=fee_rate))
    closeouts = [fill for fill in result.fills if fill.metadata.get("liquidation")]
    assert sum(fill.qty for fill in closeouts) == fill_qty
    assert result.positions.iat[-1, 0] == residual
    fee = 100. * fill_qty * fee_rate
    assert result.fees.sum() == pytest.approx(fee)
    assert result.equity.iloc[-1] == pytest.approx(nav-fee)
    reconstructed_cash = 102. - sum(fill.side.sign * fill.qty * fill.price + fill.fee for fill in result.fills)
    assert reconstructed_cash == pytest.approx(cash-fee)
    assert bool(result.liquidated) == bool(closeouts)
    report = result.metadata["liquidation_report"].iloc[-1]
    assert report["residual_positions"] == ({OPTION.symbol: residual} if residual else {})
    assert report["liquidation_execution_status"] == ("complete" if size == 1. else "partial" if size else "pending")


@pytest.mark.parametrize("clock,refresh,expected", [
    (START+5, None, START),
    (START+10, None, START),
    (START+11, None, None),
    (START+11, START+11, START+11),
    (START+11, START+12, START+12),
])
def test_received_quote_age_and_retry(clock, refresh, expected):
    quotes = [_quote(START), _quote(START, LONG, price=20.)]
    if refresh is not None:
        quotes.append(_quote(refresh))
    result = _engine(
        quotes, [_package(START, "a-short", side=OrderSide.SELL), _package(START, "b-long", LONG)],
        specs=(OPTION, LONG), settlements=[_event(clock, LONG)], capital=105.,
        option_execution=OptionExecutionConfig(max_quote_age_ns=10),
    )
    closeouts = [fill for fill in result.fills if fill.metadata.get("liquidation")]
    if expected is None:
        assert not closeouts
        assert result.positions.iat[-1, 0] == -1.
    else:
        fill, = closeouts
        assert fill.metadata["quote_timestamp_ns"] == expected
        assert fill.timestamp == max(clock, expected)
    if clock == START+11 and refresh != clock:
        first = result.metadata["liquidation_report"].iloc[0]
        assert first["fill_count"] == 0
        assert first["residual_reasons"] == {OPTION.symbol: "stale_quote"}


def test_order_and_liquidation_share_same_snapshot_depth():
    # After the long expires worthless, the short needs liquidation.
    # The earlier .75 lot reduction already consumed part of its only ask.
    short = replace(_package(START, "a-short", side=OrderSide.SELL), quantity=2.)
    reduction = replace(_package(START, "c-reduce"), quantity=.75)
    result = _engine(
        [_quote(START, ask_size=1.), _quote(START, LONG, price=90.)],
        [short, _package(START, "b-long", LONG), reduction], specs=(OPTION, LONG),
        settlements=[_event(START+5, LONG)], capital=205.,
    )
    short_buys = [fill for fill in result.fills if fill.symbol == OPTION.symbol and fill.side is OrderSide.BUY]
    assert [(fill.qty, fill.timestamp) for fill in short_buys] == [(.75, START), (.25, START+5)]
    assert not short_buys[0].metadata.get("liquidation") and short_buys[1].metadata["liquidation"]
    assert result.equity.iloc[-1] == 115.
    assert result.metadata["liquidation_report"].iloc[-1]["residual_positions"] == {OPTION.symbol: -1.}


@pytest.mark.parametrize("source_delay", [0, 1])
def test_expiry_source_must_exist_before_posting(source_delay):
    spec = replace(OPTION, expiry_ns=END)
    event = _event(END, spec, source_clock=END+source_delay, intrinsic=15.)
    args = dict(specs=(spec,), settlements=[event], capital=102.)
    if source_delay:
        with pytest.raises(ValueError, match="OPTION_SETTLEMENT_SOURCE_AFTER_POSTING"):
            _engine([_quote(START, spec)], [_package(START, "short", spec, OrderSide.SELL)], **args)
    else:
        result = _engine([_quote(START, spec)], [_package(START, "short", spec, OrderSide.SELL)], **args)
        assert result.settlements_report["cashflow"].tolist() == [-15.]
        assert result.equity.iloc[-1] == 187.


@pytest.mark.parametrize("short_delay,reverse", [(0, False), (0, True), (1, False)])
def test_same_clock_expiries_and_untradable_residual(short_delay, reverse):
    events = [_event(START+5, LONG), _event(START+5+short_delay, SHORT)]
    if reverse:
        events.reverse()
    result = _engine(
        [_quote(START, LONG, price=20.), _quote(START, SHORT)],
        [_package(START, "first-short", SHORT, OrderSide.SELL), _package(START, "second-long", LONG)],
        specs=(LONG, SHORT), settlements=events, capital=105.,
    )
    assert len(result.fills) == 2 and not result.liquidated
    assert result.equity.iloc[-1] == 185. and result.positions.iloc[-1].tolist() == [0., 0.]
    assert result.settlements_report["cashflow"].tolist() == [0., 0.]
    if short_delay:
        report = result.metadata["liquidation_report"].iloc[0]
        assert report["residual_reasons"] == {SHORT.symbol: "awaiting_expiry_settlement"}
        assert report["fill_count"] == 0


@pytest.mark.parametrize("prepared", (False, True))
@pytest.mark.parametrize("side", (OrderSide.BUY, OrderSide.SELL))
def test_sparse_quote_preserves_expiry_cash_and_receipt_without_certifying_nav(prepared, side):
    gap = START + 7
    receipt = START + 11
    quotes = [_quote(START, LONG), _quote(START), _quote(gap), _quote(receipt)]
    packages = [_package(START, "hold", LONG, side), _package(gap, "blocked"), _package(receipt, "resume")]
    cache = None
    if prepared:
        cache = OptionPreparedRunCache.from_chain(
            pd.DataFrame(quotes), OptionInstrumentRegistry.from_iterable((LONG, OPTION)),
        )
    result = _engine(quotes, packages, specs=(LONG, OPTION), prepared_cache=cache,
                     settlements=[_event(receipt, LONG, source_clock=START+5, intrinsic=125.)])
    stamp = pd.Timestamp(gap)
    assert [(fill.symbol, fill.timestamp) for fill in result.fills] == [(LONG.symbol, START), (OPTION.symbol, receipt)]
    assert result.fees.sum() == 0 and not result.liquidated
    assert result.positions[f"Position_{LONG.symbol}"].tolist() == [side.sign, side.sign, 0.]
    assert result.cash_report["USD"].tolist() == [1000.-100.*side.sign, 1000.-100.*side.sign, 900.+25.*side.sign]
    assert np.isnan(result.equity.loc[stamp]) and np.isnan(result.closes.loc[stamp, f"Close_{LONG.symbol}"])
    assert result.returns.iloc[1:].isna().all()
    assert result.equity.iloc[-1] == 1000. + 25. * side.sign
    assert result.settlements_report["cashflow"].tolist() == [125. * side.sign]
    unavailable = result.metadata["valuation_status_report"].loc[stamp]
    assert unavailable["status"] == "awaiting_expiry_settlement"
    assert unavailable["unvalued_expiries"] == (LONG.symbol,)
    gap_margin = result.metadata["margin_timeline_report"].query("timestamp_ns == @gap")
    assert gap_margin["maintenance_breached"].isna().all() and gap_margin["maintenance_margin"].isna().all()
    assert "PENDING_SETTLEMENT_VALUATION_UNAVAILABLE" in result.packages_report["reject_reason"].tolist()
    with pytest.raises(ValueError, match="complete valuation path"):
        result.full_report()
    from quantbt.metrics.report_contracts import ReportingContractV1
    from quantbt.metrics.reporting.adapters import account_from_completed

    contract = ReportingContractV1(scope="full", unit="account_period", currency="USD",
        baseline_equity=1000., baseline_time_ns=START, scope_end_ns=receipt, sampling="observed_bar",
        annual_periods=365., equity_clock="bar_close")
    with pytest.raises(LookupError, match="scope includes unavailable valuation"):
        account_from_completed(result, contract, result_identity="options-gap", naive_timezone="UTC")


def test_missing_live_mark_and_expired_position_without_receipt_still_fail_closed():
    package = [_package(START, "hold", LONG)]
    kwargs = dict(specs=(LONG, OPTION))
    with pytest.raises(ValueError, match="missing mark for A-LONG"):
        _engine([_quote(START, LONG), _quote(START+4)], package, **kwargs)
    with pytest.raises(ValueError, match="OPTION_SETTLEMENT_EVENT_REQUIRED"):
        _engine([_quote(START, LONG), _quote(START+7)], package, **kwargs)


@pytest.mark.parametrize("runtime", ["reference", "numba", "rust"])
def test_intrabar_funding_preserves_explicit_zero_event_identity(runtime):
    market = QuantBTEndpoint.intrabar_bracket_chronological(
        path="OLHC", backend=runtime, initial_capital=1000., leverage=1., maintenance_ratio=0.,
        use_funding=True, fee_rate=0., funding_rate=pd.Series(0., index=PORTFOLIO_INDEX),
        level_mode=IntrabarLevelMode.ABSOLUTE_PRICE,
    )
    orders = IntrabarIntentTape.from_arrays(
        entry_side=[1, 0, 0, 0, 0], entry_size=[1., 0., 0., 0., 0.],
        stop_value=[90.] + [np.nan] * 4, take_profit_value=[110.] + [np.nan] * 4,
        level_mode=IntrabarLevelMode.ABSOLUTE_PRICE,
    )
    signatures = []
    for idx, rate, count, cost in ((PORTFOLIO_INDEX[:0], [], 0, 0.), (PORTFOLIO_INDEX[2:3], [0.], 1, 0.),
                                   (PORTFOLIO_INDEX[2:3], [.01], 1, 1.)):
        kwargs = dict(funding_event_timestamps=idx, funding_event_rates=pd.Series(rate, index=idx, dtype=float))
        prepared = market.prepare_intrabar(data=_candles(100.), symbols=[BTC], **kwargs)
        assert int(prepared.market.funding_event_mask.sum()) == count
        signatures.append(prepared.market.signature)
        for result in (prepared.run(orders), market.simulate(data=_candles(100.), intent=orders, symbols=[BTC], **kwargs)):
            assert result.funding.sum() == pytest.approx(cost)
            assert result.equity.iloc[-1] == pytest.approx(1000. - cost)
    assert len(set(signatures)) == 3
    with pytest.raises(ValueError, match="must match"):
        market.prepare_intrabar(data=_candles(100.), symbols=[BTC],
                               funding_event_timestamps=PORTFOLIO_INDEX[:0], funding_event_rates=[.01])


def test_portfolio_report_detects_intermediate_nav_and_market_mismatch():
    pytest.importorskip("nautilus_trader")
    target = pd.DataFrame({BTC: [0., 1., 1., 0., 0.]}, index=PORTFOLIO_INDEX)

    def run(backend, prices):
        return QuantBTEndpoint.portfolio(
            backend=backend, initial_capital=1000., sizing="target_units", fee_rate=.00018,
            use_funding=False, report_level="full",
        ).simulate(data={BTC: _candles(prices)}, positions=target)

    native = run("native_portfolio", 100.)
    matched = run("nautilus", 100.)
    changed = run("nautilus", [100., 100., 50., 100., 100.])
    assert build_portfolio_nautilus_validation_report(native, matched)["status"] == "pass"
    report = build_portfolio_nautilus_validation_report(native, changed)
    assert report["status"] == "diff" and report["final_equity_diff"] == pytest.approx(0.)
    assert report["max_abs_equity_path_diff"] == pytest.approx(50.)
    assert report["first_equity_difference_at"] == PORTFOLIO_INDEX[2].isoformat()
    assert report["checks"]["valuation_calendars_match"]
    assert not report["checks"]["valuation_closes_match"]
    missing = replace(matched, closes=matched.closes * np.nan)
    assert build_portfolio_nautilus_validation_report(native, missing)["status"] == "unavailable"


@pytest.mark.parametrize("prepared", [False, True])
@pytest.mark.parametrize("updated_size", [0., 1.])
@pytest.mark.parametrize("reverse_rows", [False, True])
def test_snapshot_uses_latest_option_sequence_for_matching_marks_and_greeks(prepared, updated_size, reverse_rows):
    old = {**_quote(START, ask_size=2.), "sequence_id": 1, "delta": .9}
    latest = {**_quote(START, price=120., ask_size=updated_size), "sequence_id": 2, "delta": .4}
    quotes = [old, latest] if not reverse_rows else [latest, old]
    quotes.append(_quote(END, price=120.))
    registry = OptionInstrumentRegistry.from_iterable([OPTION])
    cache = OptionPreparedRunCache.from_chain(pd.DataFrame(quotes), registry) if prepared else None
    packages = [_package(START, name) for name in ("a", "b")]
    result = _engine(quotes, packages, prepared_cache=cache)
    assert [(fill.qty, fill.price, fill.metadata["quote_sequence_id"]) for fill in result.fills] == (
        [(1., 120., 2)] if updated_size else []
    )
    assert result.positions.iloc[-1, 0] == updated_size
    assert result.cash_report["USD"].iloc[-1] == 1000. - 120. * updated_size
    assert result.equity.tolist() == [1000., 1000.]
    assert result.greeks_report.query("timestamp_ns == @START")["delta"].tolist() == [.4]
    assert result.run_manifest["row_count"] == 2
    assert result.run_manifest["snapshot_quote_policy"] == "latest_sequence_per_instrument_v1"


@pytest.mark.parametrize("tif", ["ioc", "fok"])
def test_ioc_and_fok_use_only_the_latest_option_depth(tif):
    quotes = [
        {**_quote(START, ask_size=3.), "sequence_id": 1},
        {**_quote(START, price=120., ask_size=1.), "sequence_id": 2},
    ]
    original = _package(START, "first")
    first = replace(original, quantity=2., execution_policy="best_effort", legs=(replace(original.legs[0], tif=tif),))
    result = _engine(quotes, [first, _package(START, "second")])
    fill, = result.fills
    assert fill.metadata["package_id"] == ("first" if tif == "ioc" else "second")
    assert (fill.qty, fill.price) == (1., 120.)


@pytest.mark.parametrize("side,field", [(OrderSide.BUY, "ask_size"), (OrderSide.SELL, "bid_size")])
@pytest.mark.parametrize("size", [0., np.nan, np.inf, -np.inf])
@pytest.mark.parametrize("prepared", [False, True])
def test_invalid_depth_cannot_be_used_by_an_option_order(side, field, size, prepared):
    quote = {**_quote(START), field: size}
    registry = OptionInstrumentRegistry.from_iterable([OPTION])

    def run():
        cache = OptionPreparedRunCache.from_chain(pd.DataFrame([quote]), registry) if prepared else None
        return _engine([quote], [_package(START, "order", side=side)], prepared_cache=cache)

    if np.isinf(size):
        with pytest.raises(ValueError, match=field):
            run()
    else:
        result = run()
        assert not result.fills
        assert result.equity.iloc[-1] == result.cash_report["USD"].iloc[-1] == 1000.
        assert result.positions.iloc[-1, 0] == result.fees.sum() == 0.


@pytest.mark.parametrize("updated_size", [0., .25])
def test_option_liquidation_uses_remaining_depth_of_the_latest_sequence(updated_size):
    result = _engine([
        _quote(START),
        {**_quote(END, mark=106., ask_size=12.), "sequence_id": 1},
        {**_quote(END, mark=106., ask_size=updated_size), "sequence_id": 2},
    ], [_package(START, "short", side=OrderSide.SELL)], capital=102.)
    fills = [fill for fill in result.fills if fill.metadata.get("liquidation")]
    assert [(fill.qty, fill.price, fill.metadata["quote_sequence_id"]) for fill in fills] == (
        [(.25, 100., 2)] if updated_size else []
    )
    assert result.positions.iloc[-1, 0] == -1. + updated_size


def test_previous_prepared_quote_policy_requires_reprepare():
    quotes = [_quote(START)]
    registry = OptionInstrumentRegistry.from_iterable([OPTION])
    cache = OptionPreparedRunCache.from_chain(pd.DataFrame(quotes), registry)
    legacy = replace(cache.tape, signature=replace(cache.tape.signature, snapshot_quote_policy=None))
    with pytest.raises(ValueError, match="obsolete snapshot quote policy"):
        _engine(quotes, [_package(START, "one")], prepared_cache=OptionPreparedRunCache(legacy))
    with pytest.raises(ValueError, match="obsolete snapshot quote policy"):
        execute_option_package(_package(START, "one"), legacy)


@pytest.mark.parametrize("prepared", [False, True])
@pytest.mark.parametrize("explicit_price_currency", [False, True])
def test_option_hedge_fx_converts_native_price_pnl_once(prepared, explicit_price_currency):
    from quantbt import OptionHedgeConfig

    other = replace(OPTION, symbol="OTHER-EUR", quote_currency="EUR", premium_currency="EUR", settlement_currency="EUR")
    quotes = [
        {**_quote(START), "index_price": 100_000., "sequence_id": 1},
        {**_quote(START, other), "quote_currency": "EUR", "settlement_currency": "EUR",
         "index_price": 50_000., "sequence_id": 9},
        {**_quote(END), "index_price": 100_200., "sequence_id": 2},
        {**_quote(END, other), "quote_currency": "EUR", "settlement_currency": "EUR",
         "index_price": 70_000., "sequence_id": 9},
    ]
    registry = OptionInstrumentRegistry.from_iterable([OPTION, other])
    chain = pd.DataFrame(quotes)
    explicit_underlying = (
        pd.Series([50_000., 50_100.], index=pd.to_datetime([START, END], utc=True))
        if explicit_price_currency else None
    )
    for report_ccy, usd_rate, eur_rate in (("USD", 1., 2.), ("EUR", .5, 1.)):
        endpoint = QuantBTEndpoint.options(option_config=NativeOptionConfig(
            account=AccountConfig(initial_capital=1000. * usd_rate),
            initial_balances={"USD": 1000.}, reporting_currency=report_ccy,
            option_execution=OptionExecutionConfig(fee_rate=.01),
            conversion_rates={"USD": usd_rate, "EUR": eur_rate},
        ))
        config = OptionHedgeConfig(underlying_price_currency="eur" if explicit_price_currency else None)
        cache = OptionPreparedRunCache.from_chain(chain, registry) if prepared else None
        result = endpoint.backtest(
            chain=chain, instruments=registry, packages=[_package(START, "entry")],
            underlying=explicit_underlying, hedge_policy=config, prepared_cache=cache,
        )
        prices, raw_pnl, fx_rate, currency = (
            ([50_000., 50_100.], -50., eur_rate, "EUR") if explicit_price_currency
            else ([100_000., 100_200.], -100., usd_rate, "USD")
        )
        assert result.hedge_report["underlying_price"].tolist() == prices
        assert result.hedge_report["cumulative_hedge_pnl"].tolist() == [0., raw_pnl]
        assert result.hedge_report["cumulative_hedge_pnl_reporting"].tolist() == [0., -100. * usd_rate]
        assert result.returns.iloc[-1] == pytest.approx(-100. / 999.)
        assert result.equity.iloc[-1] == result.run_manifest["final_equity"] == 899. * usd_rate
        assert result.fees.sum() == usd_rate
        assert result.run_manifest["delta_hedge"]["hedge_fx_rate"] == fx_rate
        assert result.run_manifest["delta_hedge"]["hedge_pnl_currency"] == currency


def test_option_hedge_requires_fx_for_explicit_underlying_currency():
    from quantbt import OptionHedgeConfig

    endpoint = QuantBTEndpoint.options(initial_capital=1000.)
    prices = pd.Series([100_000., 100_200.], index=pd.to_datetime([START, END], utc=True))
    with pytest.raises(ValueError, match="missing conversion rate for JPY->USD"):
        endpoint.backtest(
            chain=pd.DataFrame([_quote(START), _quote(END)]),
            instruments=OptionInstrumentRegistry.from_iterable([OPTION]),
            packages=[_package(START, "entry")], underlying=prices,
            hedge_policy=OptionHedgeConfig(underlying_price_currency="JPY"),
        )


def _eur_companion(clock, *, price):
    instrument = replace(OPTION, symbol="OTHER-EUR", quote_currency="EUR", premium_currency="EUR",
                         settlement_currency="EUR")
    quote = {**_quote(clock, instrument), "quote_currency": "EUR", "settlement_currency": "EUR",
             "index_price": price, "forward_price": price, "sequence_id": 2}
    return instrument, quote


@pytest.mark.parametrize("prepared", [False, True])
@pytest.mark.parametrize("risk_sensitive", [False, True])
def test_option_closeout_uses_held_contract_index_and_quote_currency(prepared, risk_sensitive):
    from quantbt import OptionFeeSchedule

    capital = 2900. if risk_sensitive else 115.
    margin = replace(MARGIN, short_option_margin_rate=.02) if risk_sensitive else MARGIN
    fees = None if risk_sensitive else OptionFeeSchedule("usd-literal", "USD", taker_rate=.0001, cap_premium_fraction=0.)
    mark, price = (300., 150_000.) if risk_sensitive else (110., 100_000.)
    initial = {**_quote(START), "index_price": 100_000., "forward_price": 100_000.}
    last = {**_quote(END, mark=mark), "index_price": price, "forward_price": price, "sequence_id": 1}
    sibling, foreign = _eur_companion(END, price=50_000.)
    specs = (OPTION, sibling)
    registry = OptionInstrumentRegistry.from_iterable(specs)
    for quotes in ([initial, last], [initial, last, foreign], [foreign, last, initial]):
        cache = OptionPreparedRunCache.from_chain(pd.DataFrame(quotes), registry) if prepared else None
        result = _engine(quotes, [_package(START, "short", side=OrderSide.SELL)], specs=specs,
                         capital=capital, margin=margin, prepared_cache=cache,
                         fee_schedule=fees, conversion_rates={"EUR": 2.})
        assert result.liquidated
        expected_fee = 0. if risk_sensitive else 10.
        assert [(fill.signed_qty, fill.price, fill.fee) for fill in result.fills] == [
            (-1., 100., expected_fee), (1., 100., expected_fee),
        ]
        assert result.equity.iloc[-1] == result.cash_report["USD"].iloc[-1] == capital - 2. * expected_fee
        assert result.positions.iloc[-1].eq(0.).all()


@pytest.mark.parametrize("prepared", [False, True])
def test_legacy_option_expiry_requires_terminal_index_in_the_contract_quote_currency(prepared):
    receipt = START + 11
    usd = {**_quote(receipt), "index_price": 101_125., "forward_price": 101_125., "sequence_id": 1}
    sibling, eur = _eur_companion(receipt, price=50_562.5)
    specs = (LONG, OPTION, sibling)
    registry = OptionInstrumentRegistry.from_iterable(specs)

    def run(rows):
        cache = OptionPreparedRunCache.from_chain(pd.DataFrame(rows), registry) if prepared else None
        return _engine(rows, [_package(START, "entry", LONG)], specs=specs, prepared_cache=cache,
                       settle_expired=True, conversion_rates={"EUR": 2.})

    assert run([_quote(START, LONG), usd]).equity.iloc[-1] == 1025.
    result = run([_quote(START, LONG), usd, eur])
    assert result.settlements_report["cashflow"].tolist() == [125.]
    assert result.equity.iloc[-1] == 1025.
    assert result.metadata["settlement_certified"] is False
    with pytest.raises(ValueError, match="no compatible USD settlement price"):
        run([_quote(START, LONG), eur])
