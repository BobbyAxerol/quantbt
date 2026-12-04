"""Hand-built public records only; execution needs separate source admission."""
from copy import deepcopy
from dataclasses import fields, replace
import json

import pandas as pd
import pytest

from quantbt.core.intrabar_reference import IntrabarFill, IntrabarFillReason
from quantbt.core.orders import Fill
from quantbt.core.results import BacktestResultV2, OptionBacktestResult
from quantbt.core.schema import OrderSide
from tools.q121_runtime.domain166_producer_oracle import check_result


def intrabar_golden():
    index = pd.date_range("2025-01-01", periods=3, freq="h", tz="UTC")
    equity = pd.Series([10000.0, 9994.922, 9994.922], index=index, name="equity")
    result = BacktestResultV2(
        equity=equity,
        returns=pd.Series([0.0, 9994.922 / 10000.0 - 1.0, 0.0], index=index),
        positions=pd.DataFrame({"Position_BTC": [0.0] * 3}, index=index),
        closes=pd.DataFrame({"Close_BTC": [100.0] * 3}, index=index),
        symbols=["BTC"], initial_capital=10000.0, leverage=3.0,
        fills=(IntrabarFill(1, 0, index[1], 1, 1.0, 100.0, .04, IntrabarFillReason.ENTRY),
               IntrabarFill(1, 1, index[1], -1, 1.0, 95.0, .038, IntrabarFillReason.STOP_LOSS)),
        fees=pd.Series([0.0, .078, 0.0], index=index),
        funding=pd.Series([0.0] * 3, index=index),
    )
    inputs = dict(name="intrabar", initial_capital=10000.0, symbols=["BTC"],
                  times_ns=[int(stamp.value) for stamp in index],
                  case_contract={"sizing_mode": "units", "same_bar_policy": "conservative",
                                 "level_mode": "percent_distance"})
    return result, inputs


def options_golden(ordinals=(0, 1, 4), *, zero_fees=False):
    """Author a 32-clock report with explicit trades, not a producer invocation."""
    index = pd.date_range("2026-01-01", periods=32, freq="15min")
    times = [int(stamp.value) for stamp in index]
    symbols = [f"BTC-O{i:04d}.TEST" for i in range(4)]
    package_ids = [f"bench-{i:05d}" for i in range(16)]
    quotes = [dict(timestamp_ns=times[t], instrument_id=symbol,
                   bid_price=10.0 * (s + 1) + t * .25 - 1.0,
                   ask_price=10.0 * (s + 1) + t * .25 + 1.0,
                   mark_price=10.0 * (s + 1) + t * .25)
              for t in range(32) for s, symbol in enumerate(symbols)]
    fills, fill_rows, fee_path = [], [], [0.0] * 32
    for ordinal in ordinals:
        symbol = symbols[ordinal % 4]
        side = OrderSide.BUY if ordinal % 2 == 0 else OrderSide.SELL
        qty = {1: .5, 4: .25}.get(ordinal, 1.0)
        price = 10.0 * (ordinal % 4 + 1) + ordinal * .25 + side.sign
        fee = 0.0 if zero_fees else {0: .1, 1: .2, 4: .05}.get(ordinal, .1)
        fee_path[ordinal] = fee
        metadata = dict(package_id=package_ids[ordinal], contract_multiplier=1.0,
                        decision_timestamp_ns=times[ordinal], quote_timestamp_ns=times[ordinal],
                        effective_timestamp_ns=times[ordinal], fee_currency="USD", applied_fee=fee,
                        quoted_execution_fee=3.0 + fee, fee_authority="option_ledger")
        fill = Fill(timestamp=times[ordinal], symbol=symbol, side=side, qty=qty,
                    price=price, fee=fee, order_id=f"order-{ordinal}", metadata=metadata)
        fills.append(fill)
        fill_rows.append(dict(timestamp=fill.timestamp, effective_timestamp_ns=fill.timestamp,
                              decision_timestamp_ns=fill.timestamp, quote_timestamp_ns=fill.timestamp,
                              symbol=symbol, side=side.value, qty=qty, price=price,
                              order_id=fill.order_id, package_id=package_ids[ordinal],
                              applied_fee=fee, fee_currency="USD", fee_conversion_rate=1.0,
                              fee_conversion_timestamp_ns=fill.timestamp,
                              fee_reporting_currency="USD", fee_reporting_value=fee,
                              execution_fee=3.0 + fee, liquidation=False))
    cash, quantities, nav_path, cash_path, position_rows = 100000.0, dict.fromkeys(symbols, 0.0), [], [], []
    for t in range(32):
        for fill in fills:
            if fill.timestamp == times[t]:
                cash -= fill.side.sign * fill.qty * fill.price + fill.fee
                quantities[fill.symbol] += fill.side.sign * fill.qty
        inventory = sum(quantities[symbol] * (10.0 * (s + 1) + t * .25)
                        for s, symbol in enumerate(symbols))
        cash_path.append(cash)
        nav_path.append(cash + inventory)
        position_rows.append({"Position_" + symbol: quantities[symbol] for symbol in symbols})
    equity = pd.Series(nav_path, index=index, name="equity")
    returns = pd.Series([nav / baseline - 1.0 for nav, baseline in
                         zip(nav_path, [100000.0, *nav_path[:-1]])], index=index)
    closes = pd.DataFrame({"Close_" + symbol: [10.0 * (s + 1) + t * .25 for t in range(32)]
                           for s, symbol in enumerate(symbols)}, index=index)
    packages = []
    for ordinal, package_id in enumerate(package_ids):
        filled = ordinal in ordinals
        partial = ordinal in (1, 4)
        packages.append(dict(package_id=package_id, status=("partial" if partial else "filled") if filled else "rejected",
                             reject_reason="" if filled else "INSUFFICIENT_AVAILABLE_COLLATERAL",
                             requested_orders=1, financial_admission="accepted" if filled else "rejected"))
    total_fee = sum(fee_path)
    identity = dict(reporting_currency="USD", cash_equity=cash, mark_equity=inventory,
                    equity=nav_path[-1], cash={"USD": cash}, fees={"USD": total_fee},
                    realized_pnl={}, settlement_cashflows={}, margin_locked={}, reconciled=True,
                    reconciliation_scope="finite_cash_plus_mark_valuation_not_independent_account_replay")
    reconciliation = dict(
        reporting_currency="USD", per_currency={"USD": dict(fills=total_fee, ledger=total_fee, difference=0.0)},
        fills_fee_reporting_value=total_fee, ledger_fee_reporting_value=total_fee,
        common_fee_reporting_value=total_fee, reconciled=True,
        reconciliation_scope="applied_fill_fees_equal_ledger_fees_not_full_account_reconciliation")
    result = OptionBacktestResult(
        equity=equity, returns=returns, positions=pd.DataFrame(position_rows, index=index),
        closes=closes, symbols=symbols, initial_capital=100000.0, fills=tuple(fills),
        fees=pd.Series(fee_path, index=index),
        fills_report=pd.DataFrame(fill_rows), packages_report=pd.DataFrame(packages),
        cash_report=pd.DataFrame({"USD": cash_path}, index=index), marks_report=pd.DataFrame(quotes),
        greeks_report=pd.DataFrame({"delta": [.5, -.5, .5, -.5]}),
        settlements_report=pd.DataFrame(), margin_report=pd.DataFrame(),
        attribution_report=pd.DataFrame(), hedge_report=pd.DataFrame(),
        option_equity=equity.copy(), combined_equity=equity.copy(), combined_returns=returns.copy(),
        run_manifest={"reporting_currency": "USD", "random_seed": 731},
        metadata={"equity_identity": identity, "accounting_reconciliation": reconciliation},
    )
    inputs = dict(name="options", initial_capital=100000.0, times_ns=times, symbols=symbols.copy(),
                  multipliers=dict.fromkeys(symbols, 1.0), package_ids=package_ids, quotes=quotes,
                  case_contract={"snapshots": 32, "contracts": 4, "quotes": 128, "packages": 16,
                                 "option_config": {"random_seed": 731}})
    return result, inputs


def reset_returns(result):
    nav = result.equity.tolist()
    result.returns.iloc[:] = [value / baseline - 1.0 for value, baseline in
                             zip(nav, [result.initial_capital, *nav[:-1]])]


def test_intrabar_independent_exact_arithmetic_and_flat_activity():
    result, inputs = intrabar_golden()
    evidence = check_result("intrabar", result, inputs)
    assert json.loads(json.dumps(evidence, allow_nan=False)) == evidence
    assert evidence["status"] == "PASS" and evidence["fill_count"] == 2
    assert evidence["fees"] == .078
    assert evidence["equity"] == [10000.0, 9994.922, 9994.922]
    assert evidence["terminal_positions"] == {"BTC": 0.0}
    assert 10000.0 + (95.0 - 100.0) - (.04 + .038) == 9994.922


def test_options_signed_premiums_applied_fees_and_open_inventory():
    result, inputs = options_golden()
    evidence = check_result("options", result, inputs)
    assert json.loads(json.dumps(evidence, allow_nan=False)) == evidence
    assert evidence["fill_count"] == 3 and evidence["requested_packages"] == 16
    assert evidence["package_dispositions"] == {"filled": 1, "partial": 2, "rejected": 13}
    assert evidence["fees"] == pytest.approx(.35, abs=1e-12, rel=0.0)
    assert evidence["signed_premium_usd"] == 11.0 - .5 * 19.25 + .25 * 12.0
    assert evidence["terminal_cash_usd"] == pytest.approx(99995.275, abs=1e-9, rel=0.0)
    assert evidence["terminal_inventory_usd"] == 1.25 * 17.75 - .5 * 27.75 == 8.3125
    assert evidence["terminal_equity"] == pytest.approx(100003.5875, abs=1e-9, rel=0.0)
    assert evidence["terminal_positions"] == dict(zip(inputs["symbols"], (1.25, -.5, 0.0, 0.0)))
    assert result.returns.iloc[0] != 0.0


@pytest.mark.parametrize("ordinals", ((0,), tuple(range(16))))
def test_options_accepts_nonempty_actual_fill_counts_not_forced_sixteen(ordinals):
    result, inputs = options_golden(ordinals)
    assert check_result("options", result, inputs)["fill_count"] == len(ordinals)


def test_options_zero_applied_fees_do_not_use_quoted_execution_fee():
    result, inputs = options_golden(zero_fees=True)
    assert (result.fills_report["execution_fee"] > 0.0).all()
    assert check_result("options", result, inputs)["fees"] == 0.0


def test_options_report_join_is_identity_based_not_row_order():
    result, inputs = options_golden()
    result.fills_report = result.fills_report.iloc[::-1].copy()
    result.packages_report = result.packages_report.iloc[::-1].copy()
    assert check_result("options", result, inputs)["fill_count"] == 3


def test_options_complete_input_quote_row_clock_is_supported():
    result, inputs = options_golden()
    inputs["times_ns"] = [row["timestamp_ns"] for row in inputs["quotes"]]
    assert check_result("options", result, inputs)["fill_count"] == 3


@pytest.mark.parametrize("kind", ("intrabar", "options"))
def test_checks_do_not_change_any_public_field_or_retained_alias(kind):
    result, inputs = intrabar_golden() if kind == "intrabar" else options_golden()
    before, input_before = deepcopy(result), deepcopy(inputs)
    identities = {field.name: id(getattr(result, field.name)) for field in fields(result)}
    metadata_ids = {key: id(value) for key, value in result.metadata.items()}
    check_result(kind, result, inputs)
    assert inputs == input_before
    assert identities == {field.name: id(getattr(result, field.name)) for field in fields(result)}
    assert metadata_ids == {key: id(value) for key, value in result.metadata.items()}
    for field in fields(result):
        actual, original = getattr(result, field.name), getattr(before, field.name)
        if isinstance(actual, pd.Series):
            pd.testing.assert_series_equal(actual, original, check_exact=True)
        elif isinstance(actual, pd.DataFrame):
            pd.testing.assert_frame_equal(actual, original, check_exact=True)
        elif field.name != "metadata":
            assert actual == original
    for key in ("equity_identity", "accounting_reconciliation"):
        if key in result.metadata:
            assert result.metadata[key] == before.metadata[key]


@pytest.mark.parametrize("tamper", (
    "fill_fee", "posted_fee", "position", "NAV", "close", "fill_clock", "fill_bar", "sequence",
    "reason", "side", "quantity", "missing_fill", "funding", "empty_funding", "liquidation",
    "liquidation_bar", "fee_clock", "return", "nan_fee",
))
def test_intrabar_rejects_tampered_evidence(tamper):
    result, inputs = intrabar_golden()
    entry, exit_fill = result.fills
    if tamper == "fill_fee":
        result.fills = (replace(entry, fee=.041), exit_fill)
    elif tamper == "posted_fee":
        result.fees.iloc[1] += .001
    elif tamper == "position":
        result.positions.iloc[-1, 0] = 1.0
    elif tamper == "NAV":
        result.equity.iloc[-1] += 1.0
        reset_returns(result)
    elif tamper == "close":
        result.closes.iloc[0, 0] = 99.0
    elif tamper == "fill_clock":
        result.fills = (entry, replace(exit_fill, timestamp=result.equity.index[2]))
    elif tamper == "fill_bar":
        result.fills = (replace(entry, bar_index=0), exit_fill)
    elif tamper == "sequence":
        result.fills = (entry, replace(exit_fill, sequence=entry.sequence))
    elif tamper == "reason":
        result.fills = (entry, replace(exit_fill, reason=IntrabarFillReason.TAKE_PROFIT))
    elif tamper == "side":
        result.fills = (entry, replace(exit_fill, side=1))
    elif tamper == "quantity":
        result.fills = (replace(entry, qty=2.0), exit_fill)
    elif tamper == "missing_fill":
        result.fills = (entry,)
    elif tamper == "funding":
        result.funding.iloc[1] = .01
    elif tamper == "empty_funding":
        result.funding = pd.Series(dtype=float)
    elif tamper == "liquidation":
        result.liquidated = True
    elif tamper == "liquidation_bar":
        result.liquidation_bar = 1
    elif tamper == "fee_clock":
        result.fees.index = result.fees.index + pd.Timedelta(1, unit="ns")
    elif tamper == "return":
        result.returns.iloc[1] = 0.0
    elif tamper == "nan_fee":
        result.fees.iloc[1] = float("nan")
    with pytest.raises(ValueError):
        check_result("intrabar", result, inputs)


@pytest.mark.parametrize("tamper", (
    "negative_fee", "applied_fee", "posted_fee", "fee_clock", "position", "flatten", "NAV",
    "cash", "double_fee", "mark", "input_mark", "fill_clock", "report_clock", "quote_clock", "conversion_clock",
    "fill_order", "fill_symbol", "fill_qty", "fill_price", "fill_side", "missing_fill", "no_fills",
    "package_missing", "package_status", "rejection_reason", "fee_currency", "missing_currency",
    "FX", "foreign_cash", "settlement", "funding", "return", "multiplier", "nan_NAV",
))
def test_options_rejects_tampered_evidence(tamper):
    result, inputs = options_golden()
    if tamper == "negative_fee":
        result.fills_report.loc[0, "applied_fee"] = -.1
    elif tamper == "applied_fee":
        result.fills_report.loc[0, "applied_fee"] += .01
    elif tamper == "posted_fee":
        result.fees.iloc[0] += .01
    elif tamper == "fee_clock":
        result.fees.iloc[2], result.fees.iloc[0] = result.fees.iloc[0], 0.0
    elif tamper in ("position", "flatten"):
        result.positions.iloc[-1, 0] = 2.0 if tamper == "position" else 0.0
    elif tamper in ("NAV", "double_fee"):
        result.equity.iloc[-1] += 1.0 if tamper == "NAV" else -.35
        reset_returns(result)
    elif tamper == "cash":
        result.cash_report.iloc[-1, 0] += 1.0
    elif tamper == "mark":
        result.closes.iloc[-1, 0] += 1.0
    elif tamper == "input_mark":
        inputs["quotes"][-4]["mark_price"] += .5
    elif tamper == "fill_clock":
        result.fills = (replace(result.fills[0], timestamp=inputs["times_ns"][1]), *result.fills[1:])
    elif tamper == "report_clock":
        result.fills_report.loc[0, "effective_timestamp_ns"] += 1
    elif tamper == "conversion_clock":
        result.fills_report.loc[0, "fee_conversion_timestamp_ns"] += 1
    elif tamper == "quote_clock":
        inputs["quotes"][0]["timestamp_ns"] += 1
    elif tamper == "fill_order":
        result.fills_report.loc[0, "order_id"] = "another-order"
    elif tamper == "fill_symbol":
        result.fills_report.loc[0, "symbol"] = inputs["symbols"][1]
    elif tamper == "fill_qty":
        result.fills_report.loc[0, "qty"] = 2.0
    elif tamper == "fill_price":
        result.fills = (replace(result.fills[0], price=10.0), *result.fills[1:])
    elif tamper == "fill_side":
        result.fills = (replace(result.fills[0], side=OrderSide.SELL), *result.fills[1:])
    elif tamper == "missing_fill":
        result.fills = result.fills[1:]
    elif tamper == "no_fills":
        result.fills, result.fills_report = (), result.fills_report.iloc[:0]
    elif tamper == "package_missing":
        result.packages_report = result.packages_report.iloc[:-1]
    elif tamper == "package_status":
        result.packages_report.loc[0, "status"] = "rejected"
    elif tamper == "rejection_reason":
        result.packages_report.loc[2, "reject_reason"] = ""
    elif tamper == "fee_currency":
        result.fills_report.loc[0, "fee_currency"] = "EUR"
    elif tamper == "missing_currency":
        result.fills_report = result.fills_report.drop(columns="fee_currency")
    elif tamper == "FX":
        result.fills_report.loc[0, "fee_conversion_rate"] = 2.0
    elif tamper == "foreign_cash":
        result.cash_report["EUR"] = 0.0
    elif tamper == "settlement":
        result.settlements_report = pd.DataFrame({"cashflow": [0.0]})
    elif tamper == "funding":
        result.funding = pd.Series(.01, index=result.equity.index)
    elif tamper == "return":
        result.returns.iloc[0] = 0.0
    elif tamper == "multiplier":
        inputs["multipliers"][inputs["symbols"][0]] = 2.0
    elif tamper == "nan_NAV":
        result.equity.iloc[-1] = float("nan")
    with pytest.raises(ValueError):
        check_result("options", result, inputs)


@pytest.mark.parametrize("block,field", (
    ("equity_identity", "cash_equity"), ("equity_identity", "mark_equity"),
    ("equity_identity", "equity"), ("equity_identity", "reconciled"),
    ("accounting_reconciliation", "fills_fee_reporting_value"),
    ("accounting_reconciliation", "ledger_fee_reporting_value"),
    ("accounting_reconciliation", "common_fee_reporting_value"),
    ("accounting_reconciliation", "reconciled"),
))
def test_retained_source_accounting_metadata_must_match(block, field):
    result, inputs = options_golden()
    result.metadata[block][field] = False if field == "reconciled" else 123.0
    with pytest.raises(ValueError):
        check_result("options", result, inputs)


@pytest.mark.parametrize("tamper", ("guessed_cash_column", "per_currency", "identity_currency", "hidden_settlement"))
def test_no_guessed_metadata_columns_or_currency_aggregation(tamper):
    result, inputs = options_golden()
    if tamper == "guessed_cash_column":
        identity = result.metadata["equity_identity"]
        identity["cash_value"] = identity.pop("cash_equity")
    elif tamper == "per_currency":
        result.metadata["accounting_reconciliation"]["per_currency"]["USD"]["ledger"] += .01
    elif tamper == "identity_currency":
        result.metadata["equity_identity"]["cash"]["EUR"] = 1.0
    elif tamper == "hidden_settlement":
        result.metadata["equity_identity"]["settlement_cashflows"] = {"USD": 1.0}
    with pytest.raises(ValueError):
        check_result("options", result, inputs)


def test_metadata_not_retained_does_not_invent_reconciliation():
    result, inputs = options_golden()
    del result.metadata["equity_identity"], result.metadata["accounting_reconciliation"]
    assert check_result("options", result, inputs)["status"] == "PASS"


@pytest.mark.parametrize("field,offset,accepted", (
    ("equity", .5e-9, True), ("equity", 2e-9, False),
    ("positions", .5e-12, True), ("positions", 2e-12, False),
))
def test_account_and_quantity_tolerances_are_absolute(field, offset, accepted):
    result, inputs = options_golden()
    if field == "equity":
        result.equity.iloc[-1] += offset
        reset_returns(result)
    else:
        result.positions.iloc[-1, 0] += offset
    if accepted:
        assert check_result("options", result, inputs)["status"] == "PASS"
    else:
        with pytest.raises(ValueError):
            check_result("options", result, inputs)


@pytest.mark.parametrize("kind", ("unknown", "native_option", None))
def test_unregistered_kind_rejected(kind):
    result, inputs = intrabar_golden()
    with pytest.raises(ValueError):
        check_result(kind, result, inputs)


@pytest.mark.parametrize("tamper", ("missing_inputs", "wrong_record", "missing_report", "wrong_clock_type"))
def test_malformed_evidence_raises_value_error(tamper):
    result, inputs = options_golden()
    if tamper == "missing_inputs":
        del inputs["symbols"]
    elif tamper == "wrong_record":
        result = object()
    elif tamper == "missing_report":
        result.fills_report = None
    elif tamper == "wrong_clock_type":
        result.equity.index = pd.RangeIndex(32)
    with pytest.raises(ValueError):
        check_result("options", result, inputs)
