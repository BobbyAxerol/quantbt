"""
Option margin and liquidation approximations.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from enum import Enum
from operator import index
from typing import Callable, Dict, Mapping, Optional, Protocol, Tuple

import pandas as pd

from ..core.orders import Fill
from ..core.schema import LiquiditySide, OrderSide
from .fees import OptionFeeResult
from .ledger import OptionLedger
from .schema import OptionInstrumentSpec
from .validation import conversion_rate as _conversion_rate, finite_number, monetary_product


class OptionMarginModel(str, Enum):
    LONG_PREMIUM_ONLY = "long_premium_only"
    STANDARD_VENUE_APPROX = "standard_venue_approx"
    SCENARIO_PM_APPROX = "scenario_pm_approx"
    NO_MARGIN_RESEARCH = "no_margin_research"
    EXTERNAL_VALIDATOR = "external_validator"


class ExternalOptionMarginValidator(Protocol):
    def calculate_margin(
        self,
        ledger: OptionLedger,
        instruments: Dict[str, OptionInstrumentSpec],
        marks: Dict[str, float],
        underlying_prices: Dict[str, float],
        reporting_currency: str,
        conversion_rates: Dict[str, float],
    ) -> "OptionMarginRequirement":
        ...


@dataclass(frozen=True)
class OptionMarginConfig:
    model: OptionMarginModel = OptionMarginModel.STANDARD_VENUE_APPROX
    maintenance_ratio: float = 0.20
    long_option_margin_rate: float = 1.0
    short_option_margin_rate: float = 0.15
    scenario_shocks: Tuple[float, ...] = (-0.20, -0.10, 0.0, 0.10, 0.20)
    liquidation_fee_rate: float = 0.0
    metadata: Dict = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "model", _coerce_model(self.model))
        for name in ("maintenance_ratio", "long_option_margin_rate", "short_option_margin_rate", "liquidation_fee_rate"):
            finite_number(getattr(self, name), name, minimum=0.0)
        if not self.scenario_shocks:
            raise ValueError("scenario_shocks cannot be empty")
        object.__setattr__(self, "scenario_shocks", tuple(
            finite_number(shock, "scenario_shocks") for shock in self.scenario_shocks
        ))


@dataclass(frozen=True)
class OptionMarginRequirement:
    initial_margin: float
    maintenance_margin: float
    model: OptionMarginModel
    venue_exact: bool
    reporting_currency: str
    detail_report: pd.DataFrame
    metadata: Dict = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "model", _coerce_model(self.model))
        validate_margin_requirement(self, self.reporting_currency)


def validate_margin_requirement(requirement: OptionMarginRequirement, reporting_currency: str) -> None:
    if not isinstance(requirement, OptionMarginRequirement):
        raise ValueError("external margin validator must return OptionMarginRequirement")
    finite_number(requirement.initial_margin, "initial_margin", minimum=0.0)
    finite_number(requirement.maintenance_margin, "maintenance_margin", minimum=0.0)
    if not str(requirement.reporting_currency).strip() or str(requirement.reporting_currency).upper() != str(reporting_currency).upper():
        raise ValueError("margin requirement reporting_currency must match the account")
    if not isinstance(requirement.venue_exact, bool):
        raise ValueError("margin requirement venue_exact must be bool")
    for name in ("requirement", "initial_margin", "maintenance_margin"):
        if name in requirement.detail_report:
            for value in requirement.detail_report[name]:
                finite_number(value, f"margin detail {name}", minimum=0.0)


@dataclass(frozen=True)
class OptionLiquidationAudit:
    breached: bool
    breach_reason: str
    equity_before: float
    maintenance_margin: float
    equity_after: float
    final_cash: Dict[str, float]
    final_positions: Dict[str, float]
    liquidation_orders: pd.DataFrame
    fills_with_fees: Tuple[tuple[Fill, Optional[OptionFeeResult]], ...] = ()
    metadata: Dict = field(default_factory=dict)


def calculate_option_margin(
    ledger: OptionLedger,
    instruments: Dict[str, OptionInstrumentSpec],
    marks: Dict[str, float],
    underlying_prices: Dict[str, float],
    *,
    config: Optional[OptionMarginConfig] = None,
    reporting_currency: str = "USD",
    conversion_rates: Optional[Dict[str, float]] = None,
    external_validator: Optional[ExternalOptionMarginValidator] = None,
) -> OptionMarginRequirement:
    cfg = config or OptionMarginConfig()
    rates = conversion_rates or {}
    if cfg.model is OptionMarginModel.EXTERNAL_VALIDATOR:
        if external_validator is None:
            raise ValueError("external_validator is required for external margin model")
        # A validator sees a preview, never authority over the live account.
        result = external_validator.calculate_margin(ledger.clone(), instruments, marks, underlying_prices, reporting_currency, rates)
        validate_margin_requirement(result, reporting_currency)
        ledger.margin_locked[str(reporting_currency).upper()] = float(result.initial_margin)
        return result
    rows = []
    total_initial = 0.0
    for symbol, position in ledger.positions.items():
        if position.is_flat:
            continue
        instrument = instruments.get(symbol)
        if instrument is None:
            raise ValueError(f"missing instrument for {symbol}")
        mark = _positive_map_value(marks, symbol, "mark")
        conversion = _conversion_rate(instrument.premium_currency, rates, reporting_currency)
        qty = finite_number(position.qty, f"position qty for {symbol}")
        value = monetary_product(qty, mark, instrument.multiplier, conversion)
        long_value = max(value, 0.0)
        short_abs_value = max(-value, 0.0)
        underlying = _underlying_price(instrument, underlying_prices)
        short_floor = 0.0
        if qty < 0.0 and cfg.model in (
            OptionMarginModel.STANDARD_VENUE_APPROX, OptionMarginModel.SCENARIO_PM_APPROX,
        ):
            # Underlying prices are in quote currency. Scenario PnL and
            # premium values below use the separate premium currency.
            quote_conversion = _conversion_rate(instrument.quote_currency, rates, reporting_currency)
            short_floor = monetary_product(
                -qty, underlying, instrument.multiplier, quote_conversion, cfg.short_option_margin_rate
            )
        if cfg.model is OptionMarginModel.NO_MARGIN_RESEARCH:
            requirement = 0.0
            reason = "research_no_margin"
        elif cfg.model is OptionMarginModel.LONG_PREMIUM_ONLY:
            requirement = long_value * cfg.long_option_margin_rate
            reason = "long_premium_only"
        elif cfg.model is OptionMarginModel.STANDARD_VENUE_APPROX:
            requirement = long_value * cfg.long_option_margin_rate + max(short_abs_value, short_floor)
            reason = "standard_short_notional_approx" if qty < 0.0 else "long_premium_only"
        elif cfg.model is OptionMarginModel.SCENARIO_PM_APPROX:
            requirement = _scenario_requirement(
                position_qty=qty, mark=mark, underlying=underlying, instrument=instrument,
                cfg=cfg, conversion=conversion, short_floor=short_floor,
            )
            reason = "scenario_pm_approx"
        else:
            raise ValueError(f"unsupported margin model: {cfg.model}")
        finite_number(requirement, f"margin requirement for {symbol}", minimum=0.0)
        total_initial = finite_number(total_initial + requirement, "initial_margin", minimum=0.0)
        rows.append(
            {
                "symbol": symbol,
                "qty": qty,
                "mark": mark,
                "underlying_price": underlying,
                "premium_currency": instrument.premium_currency,
                "requirement": float(requirement),
                "reason": reason,
                "venue_exact": False,
            }
        )
    maintenance = finite_number(total_initial * cfg.maintenance_ratio, "maintenance_margin", minimum=0.0)
    ledger.margin_locked[str(reporting_currency).upper()] = float(total_initial)
    return OptionMarginRequirement(
        initial_margin=float(total_initial),
        maintenance_margin=float(maintenance),
        model=cfg.model,
        venue_exact=False,
        reporting_currency=str(reporting_currency).upper(),
        detail_report=pd.DataFrame(rows),
        metadata={"venue_exact": False, **cfg.metadata},
    )


def liquidate_option_positions(
    ledger: OptionLedger,
    instruments: Dict[str, OptionInstrumentSpec],
    *,
    bid_prices: Dict[str, float],
    ask_prices: Dict[str, float],
    margin_requirement: OptionMarginRequirement,
    conversion_rates: Dict[str, float],
    reporting_currency: str = "USD",
    timestamp_ns: int,
    fee_rate: float = 0.0,
    fee_resolver: Optional[Callable[[Fill, OptionInstrumentSpec], Optional[OptionFeeResult]]] = None,
    quote_timestamp_ns: Optional[int] = None,
    valuation_marks: Optional[Dict[str, float]] = None,
    _executable_quantities: Optional[Mapping[str, float]] = None,
) -> OptionLiquidationAudit:
    """Close eligible option quantities at adverse bid/ask prices if breached."""
    timestamp_ns = index(timestamp_ns)
    quote_ns = timestamp_ns if quote_timestamp_ns is None else index(quote_timestamp_ns)
    if quote_ns > timestamp_ns:
        raise ValueError("liquidation quote_timestamp_ns must be at or before the decision timestamp")
    validate_margin_requirement(margin_requirement, reporting_currency)
    finite_number(fee_rate, "liquidation fee_rate", minimum=0.0)
    bbo_marks = _marks_from_bbo(bid_prices, ask_prices)
    marks = bbo_marks if valuation_marks is None else valuation_marks
    equity_before = ledger.equity(
        conversion_rates=conversion_rates,
        marks=marks,
        instruments=instruments,
        reporting_currency=reporting_currency,
    )
    if equity_before >= margin_requirement.maintenance_margin:
        return OptionLiquidationAudit(
            breached=False,
            breach_reason="equity_above_maintenance",
            equity_before=float(equity_before),
            maintenance_margin=float(margin_requirement.maintenance_margin),
            equity_after=float(equity_before),
            final_cash=dict(ledger.cash),
            final_positions={symbol: pos.qty for symbol, pos in ledger.positions.items() if not pos.is_flat},
            liquidation_orders=pd.DataFrame(),
            fills_with_fees=(),
            metadata={"venue_exact": margin_requirement.venue_exact},
        )
    rows = []
    preview = ledger.clone()
    fills_with_fees = []
    for symbol, position in list(ledger.positions.items()):
        if position.is_flat:
            continue
        instrument = instruments.get(symbol)
        if instrument is None:
            raise ValueError(f"missing instrument for {symbol}")
        qty = abs(float(position.qty))
        if _executable_quantities is not None:
            available = finite_number(_executable_quantities.get(symbol, 0.), f"executable quantity for {symbol}", minimum=0.)
            qty = min(qty, available)
        if qty <= 1e-12:
            continue
        side = OrderSide.SELL if position.qty > 0.0 else OrderSide.BUY
        prices = bid_prices if side is OrderSide.SELL else ask_prices
        price = _positive_map_value(prices, symbol, "bid" if side is OrderSide.SELL else "ask")
        fee = qty * price * instrument.multiplier * float(fee_rate)
        fill = Fill(
            timestamp=int(timestamp_ns),
            symbol=symbol,
            side=side,
            qty=qty,
            price=price,
            fee=fee,
            liquidity=LiquiditySide.TAKER,
            metadata={
                "liquidation": True,
                "adverse_bid_ask": True,
                "quote_timestamp_ns": quote_ns,
                "decision_timestamp_ns": int(timestamp_ns),
                "effective_timestamp_ns": int(timestamp_ns),
            },
        )
        fee_result = fee_resolver(fill, instrument) if fee_resolver is not None else None
        applied_fee = float(fee_result.fee if fee_result is not None else fee)
        applied_fill = replace(
            fill,
            fee=applied_fee,
            metadata={
                **fill.metadata,
                "applied_fee": applied_fee,
                "fee_authority": "option_ledger",
                "fee_currency": fee_result.currency if fee_result is not None else instrument.premium_currency,
                "contract_multiplier": float(instrument.multiplier),
            },
        )
        preview.apply_fill(applied_fill, instrument, fee=fee_result, timestamp_ns=timestamp_ns)
        fills_with_fees.append((applied_fill, fee_result))
        rows.append(
            {
                "timestamp_ns": int(timestamp_ns),
                "symbol": symbol,
                "side": side.value,
                "qty": qty,
                "price": price,
                "fee": applied_fee,
                "reason": "maintenance_margin_breach",
                "adverse_bid_ask": True,
            }
        )
    equity_after = preview.equity(
        conversion_rates=conversion_rates,
        marks=marks,
        instruments=instruments,
        reporting_currency=reporting_currency,
    )
    residual = {symbol: pos.qty for symbol, pos in preview.positions.items() if not pos.is_flat}
    if fills_with_fees:
        ledger.cash = preview.cash
        ledger.positions = preview.positions
        ledger.fees = preview.fees
        ledger.realized_pnl = preview.realized_pnl
        if not residual:
            ledger.margin_locked = dict.fromkeys(preview.margin_locked, 0.0)
        ledger.events = preview.events
    return OptionLiquidationAudit(
        breached=True,
        breach_reason="maintenance_margin_breach",
        equity_before=float(equity_before),
        maintenance_margin=float(margin_requirement.maintenance_margin),
        equity_after=float(equity_after),
        final_cash=dict(ledger.cash),
        final_positions=residual,
        liquidation_orders=pd.DataFrame(rows),
        fills_with_fees=tuple(fills_with_fees),
        metadata={
            "venue_exact": margin_requirement.venue_exact,
            "liquidation_sequence": (
                "all_positions_adverse_bid_ask" if _executable_quantities is None else "eligible_top_of_book"
            ),
            "liquidation_execution_status": "complete" if not residual else "partial" if fills_with_fees else "pending",
            "residual_positions": residual,
            "fee_rate": float(fee_rate),
        },
    )


def _scenario_requirement(
    *,
    position_qty: float,
    mark: float,
    underlying: float,
    instrument: OptionInstrumentSpec,
    cfg: OptionMarginConfig,
    conversion: float,
    short_floor: float,
) -> float:
    if position_qty >= 0.0:
        return abs(position_qty) * mark * instrument.multiplier * conversion * cfg.long_option_margin_rate
    worst_loss = 0.0
    base_value = mark
    for shock in cfg.scenario_shocks:
        shocked_mark = max(mark * (1.0 + abs(float(shock)) * underlying / max(underlying, 1e-12)), 0.0)
        pnl = float(position_qty) * (shocked_mark - base_value) * instrument.multiplier * conversion
        worst_loss = max(worst_loss, -pnl)
    return max(worst_loss, short_floor)


def _underlying_price(instrument: OptionInstrumentSpec, underlying_prices: Dict[str, float]) -> float:
    if instrument.symbol in underlying_prices:
        return _positive_map_value(underlying_prices, instrument.symbol, "underlying")
    return _positive_map_value(underlying_prices, instrument.underlying_id, "underlying")


def _marks_from_bbo(bid_prices: Dict[str, float], ask_prices: Dict[str, float]) -> Dict[str, float]:
    marks = {}
    for symbol in sorted(set(bid_prices) | set(ask_prices)):
        bid = _positive_map_value(bid_prices, symbol, "bid")
        ask = _positive_map_value(ask_prices, symbol, "ask")
        if bid > ask:
            raise ValueError(f"crossed liquidation quote for {symbol}: bid must be <= ask")
        marks[symbol] = bid + (ask - bid) / 2
    return marks


def _positive_map_value(values: Dict[str, float], key: str, label: str) -> float:
    if key not in values:
        raise ValueError(f"missing {label} for {key}")
    return finite_number(values[key], f"{label} for {key}", positive=True)


def _coerce_model(value) -> OptionMarginModel:
    if isinstance(value, OptionMarginModel):
        return value
    try:
        return OptionMarginModel(str(value))
    except ValueError as exc:
        raise ValueError("invalid option margin model") from exc
