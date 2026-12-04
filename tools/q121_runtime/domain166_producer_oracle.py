"""Read-only arithmetic gates for the two frozen public producer controls.

Accept completed public records, never an endpoint or a wire archive. The closed
result codec owns field/alias preservation. This oracle neither repairs results
nor simulates risk, settlement, execution, or FX. Source qualification uses the
existing no-native package bootstrap before importing the public record types.
"""
from __future__ import annotations

from math import fsum, isfinite
from numbers import Integral, Real

import pandas as pd

from quantbt.core.intrabar_reference import IntrabarFill, IntrabarFillReason
from quantbt.core.orders import Fill
from quantbt.core.results import BacktestResultV2, OptionBacktestResult
from quantbt.core.schema import OrderSide


ACCOUNT_ATOL = 1e-9
QUANTITY_ATOL = 1e-12
_HOUR_NS = 3_600_000_000_000
_INTRABAR_START = 1_735_689_600_000_000_000
_OPTIONS_START = 1_767_225_600_000_000_000


def _require(ok, message):
    if not ok:
        raise ValueError(message)


def _number(value, label, *, minimum=None):
    _require(isinstance(value, Real) and not isinstance(value, bool), label + " must be numeric")
    number = float(value)
    _require(isfinite(number), label + " must be finite")
    _require(minimum is None or number >= minimum, label + " below minimum")
    return number


def _integer(value, label):
    _require(isinstance(value, Integral) and not isinstance(value, bool), label + " must be integer ns/count")
    return int(value)


def _near(actual, expected, label, tolerance=ACCOUNT_ATOL):
    _require(abs(_number(actual, label) - expected) <= tolerance, label + " mismatch")


def _clock(index, times, label):
    _require(isinstance(index, pd.DatetimeIndex) and not index.hasnans, label + " needs datetime clock")
    _require([stamp.value for stamp in index] == times, label + " clock mismatch")


def _series(series, times, label):
    _require(isinstance(series, pd.Series), label + " must be Series")
    _clock(series.index, times, label)
    return [_number(value, label) for value in series]


def _frame(frame, columns, label):
    _require(isinstance(frame, pd.DataFrame) and frame.columns.is_unique, label + " must be unambiguous DataFrame")
    _require(set(columns) <= set(frame.columns), label + " missing source columns")
    return frame.to_dict("records")


def _common(kind, result, inputs):
    _require(type(inputs) is dict, "inputs must be JSON object")
    _require(set(("name", "initial_capital", "times_ns", "symbols")) <= set(inputs), "inputs missing fields")
    _require(type(inputs["name"]) is str and bool(inputs["name"]), "input name required")
    _require(type(inputs.get("case_contract", {})) is dict, "case_contract must be JSON object")
    _require(type(inputs["times_ns"]) is list and bool(inputs["times_ns"]), "input times_ns required")
    row_times = [_integer(value, "input timestamp") for value in inputs["times_ns"]]
    _require(row_times == sorted(row_times), "input clocks must be ordered")
    times = list(dict.fromkeys(row_times))
    symbols = inputs["symbols"]
    _require(type(symbols) is list and symbols and all(type(s) is str and s for s in symbols), "input symbols required")
    _require(len(set(symbols)) == len(symbols), "duplicate input symbols")
    cls = OptionBacktestResult if kind == "options" else BacktestResultV2
    _require(type(result) is cls, "wrong public result type")
    _require(result.symbols == symbols, "result symbols mismatch")
    capital = _number(inputs["initial_capital"], "input initial_capital", minimum=1.0)
    _near(result.initial_capital, capital, "initial_capital")
    _require(type(result.metadata) is dict, "result metadata must be dict")
    equity = _series(result.equity, times, "equity")
    returns = _series(result.returns, times, "returns")
    previous = [capital, *equity[:-1]]
    for value, nav, baseline in zip(returns, equity, previous):
        _require(baseline > 0.0, "nonpositive return baseline outside frozen scope")
        _near(value, nav / baseline - 1.0, "opening-baseline returns", QUANTITY_ATOL)
    for field, prefix in (("positions", "Position_"), ("closes", "Close_")):
        frame = getattr(result, field)
        columns = [prefix + symbol for symbol in symbols]
        _frame(frame, columns, field)
        _require(list(frame.columns) == columns, field + " column identity mismatch")
        _clock(frame.index, times, field)
        for row in frame.itertuples(index=False, name=None):
            for value in row:
                _number(value, field)
    fees = _series(result.fees, times, "fees")
    _require(all(value >= 0.0 for value in fees), "negative posted fee")
    _require(isinstance(result.funding, pd.Series), "funding must be Series")
    if not result.funding.empty:
        for value in _series(result.funding, times, "funding"):
            _near(value, 0.0, "funding")
    _require(type(result.fills) in (tuple, list), "typed fills required")
    _require(result.liquidated is False and result.liquidation_bar == -1, "unexpected liquidation")
    return times, symbols, equity, fees, row_times


def _intrabar(result, inputs, times, symbols, equity, fees, row_times):
    expected_times = [_INTRABAR_START + bar * _HOUR_NS for bar in range(3)]
    _require(times == row_times == expected_times and symbols == ["BTC"], "frozen intrabar input mismatch")
    _near(inputs["initial_capital"], 10000.0, "intrabar opening capital")
    _near(result.leverage, 3.0, "intrabar leverage", QUANTITY_ATOL)
    _require(len(result.fills) == 2, "intrabar needs two actual fills")
    expected = ((1, 100.0, .04, IntrabarFillReason.ENTRY),
                (-1, 95.0, .038, IntrabarFillReason.STOP_LOSS))
    sequences = []
    for fill, (side, price, fee, reason) in zip(result.fills, expected):
        _require(type(fill) is IntrabarFill, "intrabar fill must be typed IntrabarFill")
        _require(type(fill.timestamp) is pd.Timestamp and fill.timestamp.value == times[1], "intrabar fill clock mismatch")
        _require(_integer(fill.bar_index, "fill bar_index") == 1, "intrabar fill bar mismatch")
        sequences.append(_integer(fill.sequence, "fill sequence"))
        _require(type(fill.side) is int and fill.side == side and fill.reason is reason, "intrabar side/reason mismatch")
        _near(fill.qty, 1.0, "intrabar fill quantity", QUANTITY_ATOL)
        _near(fill.price, price, "intrabar fill price", QUANTITY_ATOL)
        _near(fill.fee, fee, "intrabar fill fee")
    _require(0 <= sequences[0] < sequences[1], "intrabar fill sequence mismatch")
    expected_equity = [10000.0, 9994.922, 9994.922]
    for actual, expected_nav in zip(equity, expected_equity):
        _near(actual, expected_nav, "intrabar equity")
    for actual, expected_fee in zip(fees, (0.0, .078, 0.0)):
        _near(actual, expected_fee, "intrabar posted fee")
    _require(not result.funding.empty, "intrabar funding path required")
    for value in result.positions.iloc[:, 0]:
        _near(value, 0.0, "intrabar flat positions", QUANTITY_ATOL)
    for value in result.closes.iloc[:, 0]:
        _near(value, 100.0, "intrabar closes", QUANTITY_ATOL)
    return {"fill_count": 2, "fees": .078, "terminal_equity": 9994.922,
            "terminal_positions": {"BTC": 0.0}, "funding": 0.0,
            "fill_timestamp_ns": times[1], "equity": expected_equity}


def _option_inputs(inputs, times, symbols, row_times):
    _near(inputs["initial_capital"], 100000.0, "options opening USD")
    _require(times == [_OPTIONS_START + i * _HOUR_NS // 4 for i in range(32)], "frozen options clock mismatch")
    _require(symbols == [f"BTC-O{i:04d}.TEST" for i in range(4)], "frozen options registry mismatch")
    multipliers = inputs.get("multipliers")
    _require(type(multipliers) is dict and set(multipliers) == set(symbols), "input multipliers required")
    for value in multipliers.values():
        _near(value, 1.0, "registered linear multiplier", QUANTITY_ATOL)
    package_ids = inputs.get("package_ids")
    _require(type(package_ids) is list and package_ids == [f"bench-{i:05d}" for i in range(16)], "frozen package IDs mismatch")
    quotes = inputs.get("quotes")
    _require(type(quotes) is list and len(quotes) == 128, "128 input quotes required")
    lookup, quote_times = {}, []
    for row in quotes:
        _require(type(row) is dict and set(("timestamp_ns", "instrument_id", "bid_price", "ask_price", "mark_price")) <= set(row), "input quote missing fields")
        timestamp = _integer(row["timestamp_ns"], "quote timestamp")
        symbol = row["instrument_id"]
        _require(timestamp in times and symbol in symbols, "input quote identity mismatch")
        key = timestamp, symbol
        _require(key not in lookup, "duplicate input quote")
        bid, ask, mark = [_number(row[name], "input " + name, minimum=0.0)
                          for name in ("bid_price", "ask_price", "mark_price")]
        _require(0.0 < bid <= mark <= ask, "input BBO/mark mismatch")
        lookup[key] = (bid, ask, mark)
        quote_times.append(timestamp)
    _require(row_times == times or row_times == quote_times, "input quote-row clock mismatch")
    _require(set(lookup) == {(t, s) for t in times for s in symbols}, "incomplete input quote grid")
    return package_ids, lookup, multipliers


def _option_fills(result, times, symbols, package_ids, quotes, multipliers):
    columns = ("timestamp effective_timestamp_ns decision_timestamp_ns quote_timestamp_ns "
               "symbol side qty price order_id package_id applied_fee fee_currency "
               "fee_conversion_rate fee_conversion_timestamp_ns fee_reporting_currency fee_reporting_value").split()
    rows = _frame(result.fills_report, columns, "fills_report")
    _require(1 <= len(result.fills) <= 16 and len(rows) == len(result.fills), "options needs 1..16 actual fills and matching report")
    by_package = {}
    for row in rows:
        package_id = row["package_id"]
        _require(package_id in package_ids and package_id not in by_package, "fill report package identity mismatch")
        by_package[package_id] = row
    quantities = {symbol: [] for symbol in symbols}
    premiums, applied_fees, seen, clocks = [], [], set(), []
    fee_by_time = {time: [] for time in times}
    for fill in result.fills:
        _require(type(fill) is Fill and type(fill.metadata) is dict, "options fill must be typed Fill")
        package_id = fill.metadata.get("package_id")
        _require(package_id in by_package and package_id not in seen, "typed fill package identity mismatch")
        seen.add(package_id)
        row = by_package[package_id]
        ordinal = package_ids.index(package_id)
        timestamp = _integer(fill.timestamp, "fill timestamp")
        _require(timestamp == times[ordinal], "fill package clock mismatch")
        clocks.append(timestamp)
        symbol = symbols[ordinal % len(symbols)]
        side = OrderSide.BUY if ordinal % 2 == 0 else OrderSide.SELL
        _require(fill.symbol == row["symbol"] == symbol and fill.side is side and row["side"] == side.value, "fill symbol/side identity mismatch")
        _require(fill.order_id == row["order_id"], "fill order identity mismatch")
        for name in ("timestamp", "effective_timestamp_ns", "decision_timestamp_ns", "quote_timestamp_ns", "fee_conversion_timestamp_ns"):
            _require(_integer(row[name], "fills_report " + name) == timestamp, "fill report clock mismatch")
        for name in ("effective_timestamp_ns", "decision_timestamp_ns", "quote_timestamp_ns"):
            if name in fill.metadata:
                _require(_integer(fill.metadata[name], name) == timestamp, "fill metadata clock mismatch")
        qty = _number(fill.qty, "fill qty", minimum=0.0)
        _require(0.0 < qty <= 1.0 + QUANTITY_ATOL, "one-leg requested quantity exceeded")
        _near(row["qty"], qty, "fill report qty", QUANTITY_ATOL)
        price = _number(fill.price, "fill price", minimum=0.0)
        bid, ask, _ = quotes[timestamp, symbol]
        _near(price, ask if side is OrderSide.BUY else bid, "fill BBO price", QUANTITY_ATOL)
        _near(row["price"], price, "fill report price", QUANTITY_ATOL)
        fee = _number(row["applied_fee"], "applied fill fee", minimum=0.0)
        _require(row["fee_currency"] == row["fee_reporting_currency"] == "USD", "non-USD fill fee outside frozen scope")
        _near(row["fee_conversion_rate"], 1.0, "USD fee conversion", QUANTITY_ATOL)
        _near(row["fee_reporting_value"], fee, "reported USD fill fee")
        _near(_number(fill.fee, "typed fill fee", minimum=0.0), fee, "typed/applied fill fee")
        if "fee_currency" in fill.metadata:
            _require(fill.metadata["fee_currency"] == "USD", "fill metadata fee currency mismatch")
        if "applied_fee" in fill.metadata:
            _near(fill.metadata["applied_fee"], fee, "fill metadata applied fee")
        if "contract_multiplier" in fill.metadata:
            _near(fill.metadata["contract_multiplier"], 1.0, "fill multiplier", QUANTITY_ATOL)
        _require(not fill.metadata.get("liquidation", False) and not row.get("liquidation", False), "unexpected liquidation fill")
        signed_qty = qty if side is OrderSide.BUY else -qty
        quantities[symbol].append(signed_qty)
        premiums.append(signed_qty * price * multipliers[symbol])
        applied_fees.append(fee)
        fee_by_time[timestamp].append(fee)
    _require(clocks == sorted(clocks), "actual fill clocks out of order")
    _require(seen == set(by_package), "unmatched fill report")
    return {symbol: fsum(values) for symbol, values in quantities.items()}, fsum(premiums), fsum(applied_fees), fee_by_time, seen


def _packages(result, package_ids, filled):
    rows = _frame(result.packages_report, ("package_id", "status", "reject_reason", "requested_orders"), "packages_report")
    _require(len(rows) == 16 and {row["package_id"] for row in rows} == set(package_ids), "all attempted package dispositions required")
    counts = {"filled": 0, "partial": 0, "rejected": 0}
    for row in rows:
        status = row["status"]
        _require(status in counts, "unknown package disposition")
        _require(_integer(row["requested_orders"], "requested_orders") == 1, "package must request one leg")
        has_fill = row["package_id"] in filled
        _require(has_fill == (status in ("filled", "partial")), "package disposition/fill mismatch")
        if status == "rejected":
            _require(type(row["reject_reason"]) is str and bool(row["reject_reason"]), "rejected package needs actual reason")
        if "financial_admission" in row:
            _require(row["financial_admission"] == ("accepted" if has_fill else "rejected"), "financial admission mismatch")
        counts[status] += 1
    return counts


def _usd_map(value, label, *, expected=None):
    _require(type(value) is dict and set(value) <= {"USD"}, label + " has unsupported currency")
    for amount in value.values():
        _number(amount, label)
    if expected is not None:
        _near(value.get("USD", 0.0), expected, label)


def _metadata(result, cash, inventory, nav, fees):
    metadata = result.metadata
    if "equity_identity" in metadata:
        identity = metadata["equity_identity"]
        _require(type(identity) is dict, "equity_identity must be source dict")
        fields = ("reporting_currency cash_equity mark_equity equity cash fees "
                  "realized_pnl settlement_cashflows margin_locked reconciled reconciliation_scope").split()
        _require(set(fields) <= set(identity), "equity_identity missing source columns")
        _require(identity["reporting_currency"] == "USD" and identity["reconciled"] is True, "equity_identity not reconciled USD")
        _require(identity["reconciliation_scope"] == "finite_cash_plus_mark_valuation_not_independent_account_replay", "equity_identity scope mismatch")
        for field, expected in (("cash_equity", cash), ("mark_equity", inventory), ("equity", nav)):
            _near(identity[field], expected, "equity_identity " + field)
        _usd_map(identity["cash"], "equity_identity cash", expected=cash)
        _usd_map(identity["fees"], "equity_identity fees", expected=fees)
        _usd_map(identity["settlement_cashflows"], "equity_identity settlements", expected=0.0)
        for field in ("realized_pnl", "margin_locked"):
            _usd_map(identity[field], "equity_identity " + field)
    if "accounting_reconciliation" in metadata:
        reconciliation = metadata["accounting_reconciliation"]
        fields = ("reconciliation_scope reporting_currency per_currency fills_fee_reporting_value "
                  "ledger_fee_reporting_value common_fee_reporting_value reconciled").split()
        _require(type(reconciliation) is dict and set(fields) <= set(reconciliation), "accounting_reconciliation missing source columns")
        _require(reconciliation["reporting_currency"] == "USD" and reconciliation["reconciled"] is True, "accounting_reconciliation not reconciled USD")
        _require(reconciliation["reconciliation_scope"] == "applied_fill_fees_equal_ledger_fees_not_full_account_reconciliation", "accounting_reconciliation scope mismatch")
        for field in ("fills_fee_reporting_value", "ledger_fee_reporting_value", "common_fee_reporting_value"):
            _near(reconciliation[field], fees, "accounting_reconciliation " + field)
        per_currency = reconciliation["per_currency"]
        _require(type(per_currency) is dict and set(per_currency) == {"USD"}, "accounting_reconciliation fee currencies mismatch")
        row = per_currency["USD"]
        _require(type(row) is dict and {"fills", "ledger", "difference"} <= set(row), "per_currency missing source columns")
        for field, expected in (("fills", fees), ("ledger", fees), ("difference", 0.0)):
            _near(row[field], expected, "per_currency USD " + field)


def _options(result, inputs, times, symbols, equity, fees, row_times):
    package_ids, quotes, multipliers = _option_inputs(inputs, times, symbols, row_times)
    quantities, premium, fee_total, fee_by_time, filled = _option_fills(result, times, symbols, package_ids, quotes, multipliers)
    dispositions = _packages(result, package_ids, filled)
    _near(fsum(fees), fee_total, "posted/fill fee total")
    for timestamp, actual in zip(times, fees):
        _near(actual, fsum(fee_by_time[timestamp]), "posted fill fee clock")
    cash = 100000.0 - premium - fee_total
    inventory_values = []
    for symbol in symbols:
        _near(result.positions["Position_" + symbol].iloc[-1], quantities[symbol], "terminal position " + symbol, QUANTITY_ATOL)
        mark = _number(result.closes["Close_" + symbol].iloc[-1], "terminal close")
        _near(mark, quotes[times[-1], symbol][2], "terminal input mark " + symbol, QUANTITY_ATOL)
        inventory_values.append(quantities[symbol] * mark * multipliers[symbol])
    inventory = fsum(inventory_values)
    nav = cash + inventory
    _near(equity[-1], nav, "terminal NAV cash plus marked inventory")
    _frame(result.cash_report, ("USD",), "cash_report")
    _require(list(result.cash_report.columns) == ["USD"], "cash_report has unsupported currency/FX aggregation")
    _clock(result.cash_report.index, times, "cash_report")
    for value in result.cash_report["USD"]:
        _number(value, "cash_report USD")
    _near(result.cash_report["USD"].iloc[-1], cash, "terminal USD cash")
    _require(isinstance(result.settlements_report, pd.DataFrame) and result.settlements_report.empty, "unexpected settlement; terminal inventory must stay open")
    _metadata(result, cash, inventory, nav, fee_total)
    return {"fill_count": len(result.fills), "requested_packages": 16,
            "package_dispositions": dispositions, "fees": fee_total,
            "signed_premium_usd": premium, "terminal_cash_usd": cash,
            "terminal_inventory_usd": inventory, "terminal_equity": nav,
            "terminal_positions": quantities, "funding": 0.0}


def check_result(kind, result, inputs) -> dict:
    """Return JSON-safe arithmetic evidence or raise ValueError on mismatch.

    ``inputs`` holds name, initial_capital, times_ns and symbols; options also
    needs multipliers, package_ids and quote records. times_ns may be the unique
    snapshot clock or the complete ordered quote-row clock. case_contract, when
    present, remains builder-owned provenance, not an alternative expected PnL.
    This is not codec, native-ownership, risk-model or full-path certification.
    """
    _require(kind in ("intrabar", "options"), "unsupported producer kind")
    try:
        common = _common(kind, result, inputs)
        evidence = (_intrabar if kind == "intrabar" else _options)(result, inputs, *common)
    except (AttributeError, KeyError, TypeError, IndexError, OverflowError) as exc:
        raise ValueError("malformed public producer evidence: " + str(exc)) from exc
    return {"schema": "quantbt.q121166.producer_oracle.v1", "kind": kind,
            "name": inputs["name"], "status": "PASS", "account_atol": ACCOUNT_ATOL,
            "quantity_atol": QUANTITY_ATOL, **evidence}
