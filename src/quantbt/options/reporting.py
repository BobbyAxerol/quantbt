"""Cold-path option result, report, and delta-hedge materialization."""

from __future__ import annotations

import hashlib
from typing import Dict, Iterable, Mapping, Optional, Sequence

import numpy as np
import pandas as pd

from ..core.market_tape import is_positional_market_index, labeled_market_index, market_utc_index, require_same_market_clock
from ..core.results import OptionBacktestResult
from ..core.schema import AccountConfig
from .capabilities import OptionCapabilityError
from .data import _exact_int64_series
from .hedging import OptionHedgeConfig, run_delta_hedge_path
from .ledger import OptionLedger
from .margin import OptionLiquidationAudit, OptionMarginRequirement
from .schema import OptionInstrumentRegistry, OptionInstrumentSpec
from .tape import PreparedOptionTape
from .validation import conversion_rate as _conversion_rate_to_reporting, finite_number


def snapshot_marks(tape: PreparedOptionTape, snapshot_idx: int) -> Dict[str, float]:
    rows = tape.snapshot_slice(snapshot_idx)
    return {
        tape.instrument_id[idx]: float(tape.mark_price[idx])
        for idx in range(rows.start, rows.stop)
    }


def snapshot_underlyings(tape: PreparedOptionTape, snapshot_idx: int) -> Dict[str, float]:
    rows = tape.snapshot_slice(snapshot_idx)
    prices_by_symbol = {}
    prices_by_underlying = {}
    identities_by_underlying = {}
    registry = tape.registry.by_symbol
    for idx in range(rows.start, rows.stop):
        symbol = tape.instrument_id[idx]
        instrument = registry[symbol]
        price = float(
            tape.index_price[idx]
            if np.isfinite(tape.index_price[idx])
            else tape.forward_price[idx]
        )
        underlying = instrument.underlying_id
        identities_by_underlying.setdefault(underlying, set()).add(
            (instrument.underlying_index_id, instrument.quote_currency)
        )
        prices_by_underlying[underlying] = price
        prices_by_symbol[symbol] = price
    aliases = {
        underlying: price for underlying, price in prices_by_underlying.items()
        if len(identities_by_underlying[underlying]) == 1
    }
    return {**aliases, **prices_by_symbol}


def build_option_result(
    *,
    tape: PreparedOptionTape,
    registry: OptionInstrumentRegistry,
    ledger: OptionLedger,
    account: AccountConfig,
    report_ccy: str,
    conversion_rates: Dict[str, float],
    snapshots: Sequence[Dict],
    fills_with_fees: Sequence[tuple],
    order_report: pd.DataFrame,
    package_report: pd.DataFrame,
    settlements: Sequence,
    settlement_records: Sequence[Mapping],
    margin: OptionMarginRequirement,
    margin_timeline: Sequence[Mapping],
    liquidation_audits: Sequence[OptionLiquidationAudit],
    liquidated: bool,
    metadata: Dict,
) -> OptionBacktestResult:
    # Several transitions can share an instant; retain their final account state.
    snapshots = list({int(snap["timestamp_ns"]): snap for snap in snapshots}.values())
    index = pd.DatetimeIndex(
        pd.to_datetime([snap["timestamp_ns"] for snap in snapshots], utc=True)
    ).tz_convert(None)
    equity = pd.Series(
        [snap["equity"] for snap in snapshots], index=index, name="equity"
    )
    returns = equity.pct_change(fill_method=None).replace([np.inf, -np.inf], np.nan).fillna(0.0)
    returns = returns.mask(equity.isna() | equity.shift().isna())
    if len(returns):
        returns.iloc[0] = equity.iloc[0] / account.initial_capital - 1.0

    symbols = list(registry.symbols)
    positions = pd.DataFrame(
        [
            {
                f"Position_{symbol}": snap["positions"].get(symbol, 0.0)
                for symbol in symbols
            }
            for snap in snapshots
        ],
        index=equity.index,
        columns=[f"Position_{symbol}" for symbol in symbols],
    )
    closes = pd.DataFrame(
        [
            {
                f"Close_{symbol}": snap["marks"].get(symbol, np.nan)
                for symbol in symbols
            }
            for snap in snapshots
        ],
        index=equity.index,
        columns=[f"Close_{symbol}" for symbol in symbols],
    ).ffill()
    unvalued_expiries = [snap["unvalued_expiries"] for snap in snapshots]
    for stamp, unvalued in zip(index, unvalued_expiries, strict=True):
        if unvalued:
            closes.loc[stamp, [f"Close_{symbol}" for symbol in unvalued]] = np.nan
    valuations = pd.DataFrame(
        {"status": ["awaiting_expiry_settlement" if symbols else "available" for symbols in unvalued_expiries],
         "unvalued_expiries": unvalued_expiries},
        index=index,
    )
    cash_report = _cash_report(snapshots, equity.index)
    marks_report = _marks_report(tape)
    greeks_report = _greeks_report(tape)
    fills_report = _fills_report(fills_with_fees, conversion_rates, report_ccy)
    fees = pd.Series(0.0, index=equity.index, name="fees")
    event_rows = {int(snap["timestamp_ns"]): idx for idx, snap in enumerate(snapshots)}
    if not fills_report.empty:
        for row in fills_report.itertuples(index=False):
            if int(row.timestamp) not in event_rows:
                raise ValueError("applied option fee timestamp is missing from the account timeline")
            idx = event_rows[int(row.timestamp)]
            fees.iloc[idx] = finite_number(fees.iloc[idx] + row.fee_reporting_value, "event fee reporting value", minimum=0.0)
    settlements_report = _settlements_report(settlements, settlement_records)
    margin_timeline_report = pd.DataFrame(margin_timeline)
    liquidation_report = _liquidation_report(liquidation_audits)
    attribution_report = _attribution_report(
        ledger, account, equity.iloc[-1], report_ccy, conversion_rates
    )
    accounting_reconciliation = _accounting_reconciliation(
        fills_report, ledger, conversion_rates, report_ccy
    )
    accounting_reconciliation["common_fee_reporting_value"] = finite_number(float(fees.sum()), "common fee total", minimum=0.0)
    accounting_reconciliation["reconciled"] = bool(
        accounting_reconciliation["reconciled"]
        and np.isclose(fees.sum(), accounting_reconciliation["ledger_fee_reporting_value"], rtol=1e-10, atol=1e-8)
    )
    run_manifest = {
        "backend": "native_option",
        "result_contract": "OptionBacktestResult",
        "symbols": symbols,
        "snapshot_count": int(tape.snapshot_count),
        "row_count": int(tape.row_count),
        "initial_capital": float(account.initial_capital),
        "final_equity": float(equity.iloc[-1]),
        "reporting_currency": report_ccy,
        "data_hash": _chain_data_hash(marks_report),
        "chain_fingerprint": tape.signature.chain_fingerprint,
        "snapshot_quote_policy": tape.signature.snapshot_quote_policy,
        "registry_signature_hash": _stable_hash(repr(registry.signature.signature)),
        "convention_versions": sorted(
            {
                instrument.convention_version
                for instrument in registry.instruments
                if instrument.convention_version
            }
        ),
        "fee_schedule": metadata.get("fee_schedule_id", "execution_fee_rate"),
        "margin_model": str(getattr(margin.model, "value", margin.model)),
        "pricing_model": "observed_chain_bid_ask_mark",
        "deterministic_replay": True,
        "random_seed": metadata.get("random_seed"),
        "fidelity_manifest": {
            "tape": "prepared_csr_option_chain",
            "execution": "top_of_book_bbo",
            "limit_fidelity": metadata.get("limit_fidelity"),
            "depth_fidelity": metadata.get("depth_fidelity"),
            "margin": str(getattr(margin.model, "value", margin.model)),
            "venue_exact_margin": bool(margin.venue_exact),
            "prepared_cache_used": bool(metadata.get("prepared_cache_used", False)),
            "settlement_policy": metadata.get("settlement_policy"),
            "settlement_certified": bool(
                metadata.get("settlement_certified", False)
            ),
            "accounting_authority": metadata.get("accounting_authority"),
        },
        "option_reports": [
            "fills_report",
            "packages_report",
            "cash_report",
            "marks_report",
            "greeks_report",
            "settlements_report",
            "margin_report",
            "margin_timeline_report",
            "valuation_status_report",
            "liquidation_report",
            "accounting_reconciliation",
            "attribution_report",
        ],
    }
    result_metadata = {
        **metadata,
        "order_report": order_report,
        "fills_report": fills_report,
        "packages_report": package_report,
        "cash_report": cash_report,
        "marks_report": marks_report,
        "greeks_report": greeks_report,
        "settlements_report": settlements_report,
        "margin_report": margin.detail_report,
        "margin_timeline_report": margin_timeline_report,
        "valuation_status_report": valuations,
        "option_valuation_path_complete": not any(unvalued_expiries),
        "liquidation_report": liquidation_report,
        "accounting_reconciliation": accounting_reconciliation,
        "attribution_report": attribution_report,
        "run_manifest": run_manifest,
        "ledger_event_report": ledger.event_report(),
        "equity_identity": ledger.equity_identity_report(
            conversion_rates=conversion_rates,
            marks=snapshot_marks(tape, tape.snapshot_count - 1),
            instruments=registry.by_symbol,
            reporting_currency=report_ccy,
        ),
    }
    return OptionBacktestResult(
        equity=equity,
        returns=returns,
        positions=positions,
        closes=closes,
        symbols=symbols,
        initial_capital=float(account.initial_capital),
        leverage=float(account.leverage),
        liquidated=bool(liquidated),
        fills=tuple(fill for fill, _ in fills_with_fees),
        fees=fees,
        margin=margin.detail_report,
        diagnostics=package_report,
        metadata=result_metadata,
        fills_report=fills_report,
        packages_report=package_report,
        cash_report=cash_report,
        marks_report=marks_report,
        greeks_report=greeks_report,
        settlements_report=settlements_report,
        margin_report=margin.detail_report,
        attribution_report=attribution_report,
        run_manifest=run_manifest,
    )


def concat_reports(frames: Iterable[pd.DataFrame]) -> pd.DataFrame:
    items = [frame for frame in frames if frame is not None and not frame.empty]
    return pd.concat(items, ignore_index=True) if items else pd.DataFrame()


def attach_delta_hedge_contract(
    result: OptionBacktestResult,
    *,
    tape: PreparedOptionTape,
    registry: OptionInstrumentRegistry,
    underlying: Optional[pd.DataFrame | pd.Series],
    hedge_policy: OptionHedgeConfig,
    net_option_delta: Optional[pd.Series],
    account: AccountConfig,
    report_ccy: str,
    conversion_rates: Mapping[str, float] | None = None,
) -> OptionBacktestResult:
    path_timestamps = np.array([stamp.value for stamp in result.equity.index], dtype=np.int64)
    index = _datetime_index_from_ns(path_timestamps)
    option_equity = result.equity.copy().rename("option_equity")
    positions = result.positions.copy()
    closes = result.closes.copy()
    fees = result.fees.copy()
    result.metadata["option_path_method"] = "authoritative_event_snapshots"
    instruments = registry.by_symbol
    held = [instruments[symbol] for symbol in registry.symbols if positions[f"Position_{symbol}"].ne(0.).any()]
    underlyings = {instrument.underlying_id for instrument in held}
    if not held and underlying is None:
        underlyings = {instruments[symbol].underlying_id for symbol in tape.instrument_id}
    if len(underlyings) > 1:
        raise OptionCapabilityError(
            "OPTION_HEDGE_MULTIPLE_UNDERLYINGS",
            "the single-instrument delta hedge requires one underlying across held options",
            metadata={"underlyings": sorted(underlyings)},
        )
    underlying_id = next(iter(underlyings), None)
    hedge_instruments = held or [instruments[symbol] for symbol in set(tape.instrument_id)]
    quote_currencies = {instrument.quote_currency for instrument in hedge_instruments}
    price_currency = getattr(hedge_policy, "underlying_price_currency", None)
    if price_currency is None or underlying is None:
        if len(quote_currencies) != 1:
            raise OptionCapabilityError(
                "OPTION_HEDGE_PRICE_CURRENCY_REQUIRED",
                "delta hedge requires one quote currency or an explicit underlying price series with a currency",
                metadata={"quote_currencies": sorted(quote_currencies)},
            )
        quote_currency, = quote_currencies
        if price_currency is not None and price_currency != quote_currency:
            raise OptionCapabilityError(
                "OPTION_HEDGE_PRICE_CURRENCY_MISMATCH",
                "the chain index price uses the option quote currency",
            )
        price_currency = quote_currency
    fx_rate = _conversion_rate_to_reporting(price_currency, conversion_rates or {}, report_ccy)
    deltas = _normalize_net_delta(
        net_option_delta, result.greeks_report, positions, registry, index
    )
    prices, underlying_source = _normalize_underlying_prices(
        underlying, tape, index, underlying_id=underlying_id, price_currency=price_currency,
    )

    hedge = run_delta_hedge_path(
        timestamps_ns=list(path_timestamps),
        underlying_prices=prices.to_numpy(dtype=np.float64),
        net_option_deltas=deltas.to_numpy(dtype=np.float64),
        config=hedge_policy,
    )
    hedge_report = hedge.hedge_report.copy()
    hedge_report.index = index
    hedge_report["hedge_pnl_currency"] = price_currency
    hedge_report["reporting_currency"] = report_ccy
    hedge_report["hedge_fx_rate"] = fx_rate
    for column in ("hedge_pnl_for_prior_move", "cumulative_hedge_pnl"):
        converted = hedge_report[column] * fx_rate
        if not np.isfinite(converted).all():
            raise ValueError("hedge PnL in reporting currency must be finite")
        hedge_report[f"{column}_reporting"] = converted
    combined = (option_equity + hedge_report["cumulative_hedge_pnl_reporting"]).rename("equity")
    combined_returns = (
        combined.pct_change().replace([np.inf, -np.inf], np.nan).fillna(0.0)
    )
    if len(combined_returns):
        combined_returns.iloc[0] = combined.iloc[0] / account.initial_capital - 1.0

    result.option_equity = option_equity
    result.hedge_report = hedge_report
    result.combined_equity = combined
    result.combined_returns = combined_returns
    result.equity = combined
    result.returns = combined_returns
    result.positions = positions
    result.closes = closes
    result.fees = fees
    result.metadata["option_equity"] = option_equity
    result.metadata["hedge_report"] = hedge_report
    result.metadata["combined_equity"] = combined
    result.metadata["combined_returns"] = combined_returns
    result.metadata["delta_hedge_contract"] = {
        "enabled": True,
        "underlying_source": underlying_source,
        "underlying_id": underlying_id,
        "policy": hedge_policy.policy.value,
        "target_delta": float(hedge_policy.target_delta),
        "final_hedge_qty": float(hedge.final_hedge_qty),
        "hedge_pnl": float(hedge_report["cumulative_hedge_pnl_reporting"].iloc[-1]),
        "hedge_pnl_native": float(hedge.hedge_pnl),
        "hedge_pnl_currency": price_currency,
        "reporting_currency": report_ccy,
        "hedge_fx_rate": fx_rate,
        "hedge_fx_policy": "constant_run_rate",
        "hedge_cost_model": "frictionless_price_overlay",
        "hedge_rebalances": int(hedge_report["should_rebalance"].sum())
        if not hedge_report.empty
        else 0,
        "option_path_method": result.metadata.get(
            "option_path_method", "linear_quote_replay"
        ),
    }
    result.run_manifest["delta_hedge"] = result.metadata["delta_hedge_contract"]
    result.run_manifest["final_equity"] = float(combined.iloc[-1])
    result.metadata["run_manifest"] = result.run_manifest
    return result


def _chain_data_hash(frame: pd.DataFrame) -> str:
    if frame.empty:
        return "0"
    hashed = pd.util.hash_pandas_object(
        frame.sort_index(axis=1), index=False
    ).to_numpy(dtype="uint64")
    return str(int(hashed.sum(dtype="uint64")))


def _stable_hash(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()[:16]


def _normalize_net_delta(
    net_option_delta: Optional[pd.Series],
    greeks_report: pd.DataFrame,
    positions: pd.DataFrame,
    registry: OptionInstrumentRegistry,
    index: pd.DatetimeIndex,
) -> pd.Series:
    if net_option_delta is not None:
        series = _coerce_series_index(net_option_delta, "net_option_delta")
        return (
            series.sort_index().reindex(index, method="ffill")
            .rename("net_option_delta")
        )
    total = np.zeros(len(index))
    instruments = registry.by_symbol
    greek_rows = greeks_report.groupby("instrument_id", sort=False).indices
    for symbol in registry.symbols:
        units = positions[f"Position_{symbol}"].to_numpy(dtype=np.float64)
        active = units != 0.
        if not active.any():
            continue
        rows = greeks_report.iloc[greek_rows.get(symbol, [])]
        clocks = _datetime_index_from_ns(rows["timestamp_ns"].to_numpy(dtype=np.int64))
        observed = pd.Series(rows["delta"].to_numpy(dtype=np.float64), index=clocks)
        observed = observed[~observed.index.duplicated(keep="last")]
        deltas = observed.reindex(index, method="ffill").to_numpy(dtype=np.float64)
        missing = active & ~np.isfinite(deltas)
        if missing.any():
            first_missing = int(np.flatnonzero(missing)[0])
            raise OptionCapabilityError(
                "OPTION_HEDGE_MISSING_DELTA", f"no finite delta for held option {symbol!r}",
                metadata={"symbol": symbol, "timestamp_ns": int(index[first_missing].value)},
            )
        total[active] += units[active] * deltas[active] * float(instruments[symbol].multiplier)
    return pd.Series(total, index=index, name="net_option_delta")


def _normalize_underlying_prices(
    underlying: Optional[pd.DataFrame | pd.Series],
    tape: PreparedOptionTape,
    index: pd.DatetimeIndex,
    *,
    underlying_id: str | None,
    price_currency: str,
) -> tuple[pd.Series, str]:
    if underlying is None:
        tape_index = _datetime_index_from_ns(tape.timestamp_ns.astype(np.int64))
        eligible_symbols = {
            spec.symbol for spec in tape.registry.instruments
            if spec.underlying_id == underlying_id and spec.quote_currency == price_currency
        }
        base = pd.Series(
            [
                snapshot_underlying_price(tape, i, eligible_symbols)
                for i in range(tape.snapshot_count)
            ],
            index=tape_index,
            name="underlying_price",
        )
        return _align_price_series(base.dropna(), index), "option_chain_index_price"
    if isinstance(underlying, pd.Series):
        series = _coerce_series_index(underlying, "underlying_price")
        return _align_price_series(series, index), "underlying_series"
    if not isinstance(underlying, pd.DataFrame):
        raise TypeError("underlying must be a pandas Series or DataFrame")
    frame = underlying
    clocks = []
    if "timestamp_ns" in frame.columns:
        clocks.append(market_utc_index(_exact_int64_series(frame["timestamp_ns"], "timestamp_ns")))
    if "time" in frame.columns:
        clocks.append(_option_series_clock(frame["time"], "time"))
    label_clock = labeled_market_index(frame.index)
    if label_clock is not None:
        clocks.append(label_clock)
    if not clocks:
        raise ValueError(
            "underlying DataFrame requires timestamp_ns, time, or a timestamp index"
        )
    for clock in clocks[1:]:
        require_same_market_clock(clocks[0], clock)
    column = (
        "close"
        if "close" in frame.columns
        else ("price" if "price" in frame.columns else None)
    )
    if column is None:
        raise ValueError("underlying DataFrame requires close or price column")
    series = pd.Series(
        pd.to_numeric(frame[column], errors="raise").to_numpy(dtype=np.float64),
        index=clocks[0].tz_convert(None),
        name="underlying_price",
    )
    return _align_price_series(series, index), f"underlying_dataframe:{column}"


def _align_price_series(
    series: pd.Series, index: pd.DatetimeIndex
) -> pd.Series:
    out = series.sort_index()
    out = out[~out.index.duplicated(keep="last")]
    out = out.reindex(index, method="ffill")
    if not np.isfinite(out.to_numpy(dtype=np.float64)).all() or bool((out <= 0.0).any()):
        raise ValueError("underlying prices must align to option tape and be finite > 0")
    return out.rename("underlying_price")


def _coerce_series_index(series: pd.Series, name: str) -> pd.Series:
    out = series.copy()
    out.index = _option_series_clock(out.index, name).tz_convert(None)
    out = pd.to_numeric(out, errors="raise").astype("float64")
    out.name = name
    return out


def _option_series_clock(values, name: str) -> pd.DatetimeIndex:
    index = pd.Index(values)
    if is_positional_market_index(index):
        return market_utc_index(_exact_int64_series(pd.Series(index), name))
    return market_utc_index(index)


def _datetime_index_from_ns(timestamps_ns: np.ndarray) -> pd.DatetimeIndex:
    return pd.DatetimeIndex(pd.to_datetime(timestamps_ns, utc=True)).tz_convert(None)


def _mark_lookup(tape: PreparedOptionTape) -> Dict[tuple[int, str], float]:
    out: Dict[tuple[int, str], float] = {}
    for snap_idx, ts in enumerate(tape.timestamp_ns):
        slc = tape.snapshot_slice(snap_idx)
        for idx in range(slc.start, slc.stop):
            out[(int(ts), tape.instrument_id[idx])] = float(tape.mark_price[idx])
    return out


def snapshot_underlying_price(
    tape: PreparedOptionTape, snapshot_idx: int, eligible_symbols: set[str],
) -> float:
    rows = tape.snapshot_slice(snapshot_idx)
    for idx in range(rows.stop - 1, rows.start - 1, -1):
        if tape.instrument_id[idx] not in eligible_symbols:
            continue
        price = (
            tape.index_price[idx]
            if np.isfinite(tape.index_price[idx])
            else tape.forward_price[idx]
        )
        if np.isfinite(price) and price > 0.0:
            return float(price)
    return np.nan


def _cash_report(
    snapshots: Sequence[Dict], index: pd.DatetimeIndex
) -> pd.DataFrame:
    currencies = sorted(
        {currency for snap in snapshots for currency in snap["cash"]}
    )
    return pd.DataFrame(
        [
            {currency: snap["cash"].get(currency, 0.0) for currency in currencies}
            for snap in snapshots
        ],
        index=index,
        columns=currencies,
    )


def _marks_report(tape: PreparedOptionTape) -> pd.DataFrame:
    rows = []
    for snap_idx, ts in enumerate(tape.timestamp_ns):
        slc = tape.snapshot_slice(snap_idx)
        for idx in range(slc.start, slc.stop):
            rows.append(
                {
                    "timestamp_ns": int(ts),
                    "instrument_id": tape.instrument_id[idx],
                    "bid_price": float(tape.bid_price[idx]),
                    "ask_price": float(tape.ask_price[idx]),
                    "mark_price": float(tape.mark_price[idx]),
                    "index_price": float(tape.index_price[idx]),
                    "forward_price": float(tape.forward_price[idx]),
                    "bid_size": float(tape.bid_size[idx]),
                    "ask_size": float(tape.ask_size[idx]),
                }
            )
    return pd.DataFrame(rows)


def _greeks_report(tape: PreparedOptionTape) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "timestamp_ns": np.repeat(tape.timestamp_ns, np.diff(tape.row_ptr)),
            "instrument_id": tape.instrument_id,
            "mark_iv": tape.mark_iv,
            "bid_iv": tape.bid_iv,
            "ask_iv": tape.ask_iv,
            "delta": tape.delta,
            "gamma": tape.gamma,
            "vega": tape.vega,
            "theta": tape.theta,
        }
    )


def _fills_report(fills_with_fees: Sequence[tuple], conversion_rates: Mapping[str, float], reporting_currency: str) -> pd.DataFrame:
    rows = []
    for fill, fee in fills_with_fees:
        amount = finite_number(fee.fee if fee is not None else fill.fee, "applied fee", minimum=0.0)
        currency = fee.currency if fee is not None else str(fill.metadata.get("fee_currency", ""))
        rate = _conversion_rate_to_reporting(currency, conversion_rates, reporting_currency)
        rows.append(
            {
                "timestamp": fill.timestamp,
                "effective_timestamp_ns": int(fill.timestamp),
                "decision_timestamp_ns": fill.metadata.get("decision_timestamp_ns", int(fill.timestamp)),
                "quote_timestamp_ns": fill.metadata.get("quote_timestamp_ns"),
                "quote_sequence_id": fill.metadata.get("quote_sequence_id"),
                "symbol": fill.symbol,
                "side": fill.side.value,
                "qty": float(fill.qty),
                "price": float(fill.price),
                "notional": float(fill.notional),
                "contract_notional": float(fill.qty)
                * float(fill.price)
                * float(fill.metadata.get("contract_multiplier", 1.0)),
                "execution_fee": float(
                    fill.metadata.get("quoted_execution_fee", fill.fee)
                ),
                "applied_fee": amount,
                "fee_currency": currency,
                "fee_conversion_rate": rate,
                "fee_reporting_currency": reporting_currency,
                "fee_reporting_value": finite_number(amount * rate, "fee reporting value", minimum=0.0),
                "fee_conversion_timestamp_ns": int(fill.timestamp),
                "fee_conversion_policy": "constant_run_rate_at_effective_event",
                "liquidity": fill.liquidity.value,
                "order_id": fill.order_id,
                "package_id": fill.metadata.get("package_id"),
                "fee_authority": fill.metadata.get(
                    "fee_authority", "execution_quote"
                ),
                "liquidation": bool(fill.metadata.get("liquidation", False)),
            }
        )
    return pd.DataFrame(rows)


def _settlements_report(
    settlements: Sequence, records: Sequence[Mapping]
) -> pd.DataFrame:
    rows = []
    for item, provenance in zip(settlements, records):
        rows.append(
            {
                "timestamp_ns": item.timestamp_ns,
                "symbol": item.symbol,
                "settlement_price": item.settlement_price,
                "payoff_per_unit": item.payoff_per_unit,
                "cashflow": item.cashflow,
                "settlement_currency": item.settlement_currency,
                "representation": item.representation.value,
                "itm": item.itm,
                "position_closed": item.position_closed,
                "realized_pnl_by_currency": dict(item.realized_pnl_by_currency),
                **dict(provenance),
            }
        )
    return pd.DataFrame(rows)


def _liquidation_report(
    audits: Sequence[OptionLiquidationAudit],
) -> pd.DataFrame:
    rows = []
    for audit in audits:
        rows.append(
            {
                "breached": bool(audit.breached),
                "breach_reason": audit.breach_reason,
                "equity_before": float(audit.equity_before),
                "maintenance_margin": float(audit.maintenance_margin),
                "equity_after": float(audit.equity_after),
                "fill_count": len(audit.fills_with_fees),
                **dict(audit.metadata),
            }
        )
    return pd.DataFrame(rows)


def _accounting_reconciliation(
    fills_report: pd.DataFrame,
    ledger: OptionLedger,
    conversion_rates: Mapping[str, float],
    reporting_currency: str,
) -> Dict:
    fill_fees: Dict[str, float] = {}
    if not fills_report.empty:
        for amount in fills_report["applied_fee"]:
            finite_number(amount, "applied fee", minimum=0.0)
        for currency, group in fills_report.groupby("fee_currency", dropna=False):
            key = str(currency or "").upper()
            if not key or key == "NAN":
                raise ValueError("applied fee currency is required")
            fill_fees[key] = finite_number(float(group["applied_fee"].sum()), "fill fee total", minimum=0.0)
    for amount in ledger.fees.values():
        finite_number(amount, "ledger fee total", minimum=0.0)
    currencies = sorted(set(fill_fees).union(ledger.fees))
    per_currency = {
        currency: {
            "fills": float(fill_fees.get(currency, 0.0)),
            "ledger": float(ledger.fees.get(currency, 0.0)),
            "difference": float(
                fill_fees.get(currency, 0.0) - ledger.fees.get(currency, 0.0)
            ),
        }
        for currency in currencies
    }
    total_fills = sum(
        values["fills"]
        * _conversion_rate_to_reporting(
            currency, conversion_rates, reporting_currency
        )
        for currency, values in per_currency.items()
    )
    total_ledger = sum(
        values["ledger"]
        * _conversion_rate_to_reporting(
            currency, conversion_rates, reporting_currency
        )
        for currency, values in per_currency.items()
    )
    return {
        "reconciliation_scope": "applied_fill_fees_equal_ledger_fees_not_full_account_reconciliation",
        "reporting_currency": str(reporting_currency).upper(),
        "per_currency": per_currency,
        "fills_fee_reporting_value": finite_number(total_fills, "fill fees reporting total", minimum=0.0),
        "ledger_fee_reporting_value": finite_number(total_ledger, "ledger fees reporting total", minimum=0.0),
        "reconciled": bool(
            all(
                abs(values["difference"]) <= 1e-12
                for values in per_currency.values()
            )
        ),
    }


def _attribution_report(
    ledger: OptionLedger,
    account: AccountConfig,
    final_equity: float,
    report_ccy: str,
    conversion_rates: Dict[str, float],
) -> pd.DataFrame:
    rows = []
    for currency, amount in ledger.cash.items():
        rate = (
            1.0
            if currency == report_ccy
            else float(conversion_rates.get(currency, np.nan))
        )
        rows.append(
            {
                "bucket": "cash",
                "currency": currency,
                "amount": float(amount),
                "reporting_value": float(amount) * rate,
            }
        )
    for currency, fee in ledger.fees.items():
        rate = (
            1.0
            if currency == report_ccy
            else float(conversion_rates.get(currency, np.nan))
        )
        rows.append(
            {
                "bucket": "fees",
                "currency": currency,
                "amount": -float(fee),
                "reporting_value": -float(fee) * rate,
            }
        )
    rows.append(
        {
            "bucket": "total",
            "currency": report_ccy,
            "amount": float(final_equity - account.initial_capital),
            "reporting_value": float(final_equity - account.initial_capital),
        }
    )
    return pd.DataFrame(rows)


__all__ = [
    "attach_delta_hedge_contract",
    "build_option_result",
    "concat_reports",
    "snapshot_marks",
    "snapshot_underlyings",
]
