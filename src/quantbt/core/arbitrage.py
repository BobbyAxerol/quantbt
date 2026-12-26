"""
quantbt.core.arbitrage
----------------------
Phase A/B arbitrage domain schema and executable order-plan helpers.

This module intentionally stops short of a full ArbitrageBacktestEngine.  It
defines the public domain objects and deterministic package order planning
needed by golden tests before engine implementation begins.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from enum import Enum
from decimal import Decimal
from fractions import Fraction
from numbers import Real
from math import gcd, isfinite, lcm, ulp
from typing import Dict, Mapping, Optional, Tuple

import numpy as np
import pandas as pd

from .orders import OrderIntent
from .preprocessor import align_series, normalize_series_clock, reindex_series_asof, validate_datetime
from .schema import OrderSide, OrderType, TimeInForce


def _coerce_enum(enum_cls, value):
    if isinstance(value, enum_cls):
        return value
    return enum_cls(value)


class ArbitrageType(str, Enum):
    BASIS = "basis"
    CALENDAR_SPREAD = "calendar_spread"
    FUNDING = "funding"
    STAT_ARB_PAIR = "stat_arb_pair"
    LINEAR_PACKAGE = "linear_package_v1"
    INDEX_BASKET = "index_basket"
    TRIANGULAR = "triangular"
    CROSS_EXCHANGE = "cross_exchange"
    SPOT_PERP_CASH_CARRY = "spot_perp_cash_carry"
    OPTIONS_VOL = "options_vol"


class ContractType(str, Enum):
    LINEAR = "linear"
    INVERSE = "inverse"
    QUANTO = "quanto"
    SPOT = "spot"
    OPTION = "option"


class HedgePolicyKind(str, Enum):
    SIGNED_CONTRACTS = "signed_contracts"
    BASE_QTY_EQUAL = "base_qty_equal"
    DELTA_NEUTRAL = "delta_neutral"
    NOTIONAL_NEUTRAL = "notional_neutral"
    BETA_NEUTRAL = "beta_neutral"
    VEGA_NEUTRAL = "vega_neutral"


class SizingPolicyKind(str, Enum):
    TARGET_NOTIONAL_TO_BASE_QTY = "target_notional_to_base_qty"
    TARGET_GROSS_NOTIONAL = "target_gross_notional"
    TARGET_BASE_QTY = "target_base_qty"
    EQUITY_FRACTION = "equity_fraction"


class PackageExecutionKind(str, Enum):
    ATOMIC_ALL_OR_NONE = "atomic_all_or_none"
    BEST_EFFORT = "best_effort"
    SEQUENTIAL = "sequential"
    HEDGE_AFTER_PRIMARY = "hedge_after_primary"
    REBALANCE_ONLY = "rebalance_only"


class SpreadFormulaKind(str, Enum):
    PRICE_DIFF = "price_diff"
    LOG_RESIDUAL = "log_residual"
    RATIO = "ratio"
    ANNUALIZED_BASIS = "annualized_basis"
    FUNDING_SPREAD = "funding_spread"
    BASKET_RESIDUAL = "basket_residual"
    TRIANGULAR = "triangular"
    OPTIONS_VOL = "options_vol"
    CUSTOM = "custom"


class SignalModelKind(str, Enum):
    EXTERNAL = "external"
    THRESHOLD = "threshold"
    ZSCORE = "zscore"
    CUSTOM = "custom"


class CostModelKind(str, Enum):
    PER_LEG_FEE = "per_leg_fee"
    FLAT_BPS = "flat_bps"
    SPREAD_PLUS_FEE = "spread_plus_fee"
    CUSTOM = "custom"


class CarryModelKind(str, Enum):
    NONE = "none"
    FUNDING = "funding"
    BORROW = "borrow"
    CASH_YIELD = "cash_yield"
    FUNDING_AND_BORROW = "funding_and_borrow"
    CUSTOM = "custom"


class MarginModelKind(str, Enum):
    GROSS = "gross"
    HEDGED_OFFSET = "hedged_offset"
    PORTFOLIO = "portfolio"
    VENUE = "venue"
    CUSTOM = "custom"


class LifecycleModelKind(str, Enum):
    OPEN_ENDED = "open_ended"
    EXPIRY_SETTLEMENT = "expiry_settlement"
    ROLLING = "rolling"
    EXERCISE = "exercise"
    CUSTOM = "custom"


@dataclass(frozen=True)
class SpreadFormula:
    kind: SpreadFormulaKind = SpreadFormulaKind.CUSTOM
    base_symbol: Optional[str] = None
    quote_symbol: Optional[str] = None
    fair_value: Optional[float] = None
    annualization_days: float = 365.0
    metadata: Dict = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "kind", _coerce_enum(SpreadFormulaKind, self.kind))
        if self.fair_value is not None and not isfinite(float(self.fair_value)):
            raise ValueError("fair_value must be finite")
        if self.annualization_days <= 0.0:
            raise ValueError("annualization_days must be > 0")


@dataclass(frozen=True)
class SignalModel:
    kind: SignalModelKind = SignalModelKind.EXTERNAL
    entry_threshold: Optional[float] = None
    exit_threshold: Optional[float] = None
    lookback: Optional[int] = None
    metadata: Dict = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "kind", _coerce_enum(SignalModelKind, self.kind))
        if self.lookback is not None and self.lookback <= 0:
            raise ValueError("lookback must be > 0")


@dataclass(frozen=True)
class CostModel:
    kind: CostModelKind = CostModelKind.PER_LEG_FEE
    fee_bps: float = 0.0
    slippage_bps: float = 0.0
    spread_bps: float = 0.0
    metadata: Dict = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "kind", _coerce_enum(CostModelKind, self.kind))
        if self.fee_bps < 0.0 or self.slippage_bps < 0.0 or self.spread_bps < 0.0:
            raise ValueError("cost bps values must be >= 0")


@dataclass(frozen=True)
class CarryModel:
    kind: CarryModelKind = CarryModelKind.NONE
    funding_interval_hours: Optional[float] = None
    borrow_rate: float = 0.0
    cash_yield: float = 0.0
    metadata: Dict = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "kind", _coerce_enum(CarryModelKind, self.kind))
        if self.funding_interval_hours is not None and self.funding_interval_hours <= 0.0:
            raise ValueError("funding_interval_hours must be > 0")
        if self.borrow_rate < 0.0:
            raise ValueError("borrow_rate must be >= 0")


@dataclass(frozen=True)
class MarginModel:
    kind: MarginModelKind = MarginModelKind.GROSS
    hedged_margin_offset: float = 0.0
    maintenance_ratio: Optional[float] = None
    metadata: Dict = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "kind", _coerce_enum(MarginModelKind, self.kind))
        if not 0.0 <= self.hedged_margin_offset <= 1.0:
            raise ValueError("hedged_margin_offset must be in [0, 1]")
        if self.maintenance_ratio is not None and self.maintenance_ratio < 0.0:
            raise ValueError("maintenance_ratio must be >= 0")


@dataclass(frozen=True)
class LifecycleModel:
    kind: LifecycleModelKind = LifecycleModelKind.OPEN_ENDED
    roll_days_before_expiry: Optional[int] = None
    force_flat_before_expiry: bool = True
    metadata: Dict = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "kind", _coerce_enum(LifecycleModelKind, self.kind))
        if self.roll_days_before_expiry is not None and self.roll_days_before_expiry < 0:
            raise ValueError("roll_days_before_expiry must be >= 0")


@dataclass(frozen=True)
class ArbitrageLeg:
    symbol: str
    ratio: float
    role: str = "leg"
    venue: Optional[str] = None
    asset_class: str = "future"
    quote_currency: str = "USDT"
    base_currency: Optional[str] = None
    contract_type: ContractType = ContractType.LINEAR
    contract_size: float = 1.0
    qty_step: float = 0.0
    min_qty: float = 0.0
    min_notional: float = 0.0
    tick_size: float = 0.0
    fee_rate: Optional[float] = None
    funding_enabled: bool = False
    expiry: Optional[pd.Timestamp] = None
    settlement_policy: Optional[str] = None
    metadata: Dict = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "contract_type", _coerce_enum(ContractType, self.contract_type))
        if not self.symbol:
            raise ValueError("symbol is required")
        if not isfinite(float(self.ratio)) or float(self.ratio) == 0.0:
            raise ValueError("ratio must be finite and non-zero")
        if self.contract_size <= 0.0:
            raise ValueError("contract_size must be > 0")
        if self.qty_step < 0.0:
            raise ValueError("qty_step must be >= 0")
        if self.min_qty < 0.0 or self.min_notional < 0.0:
            raise ValueError("min_qty and min_notional must be >= 0")
        if self.tick_size < 0.0:
            raise ValueError("tick_size must be >= 0")
        if self.fee_rate is not None and self.fee_rate < 0.0:
            raise ValueError("fee_rate must be >= 0")
        if self.expiry is not None:
            expiry = pd.Timestamp(self.expiry)
            if expiry.tz is None:
                expiry = expiry.tz_localize("UTC")
            else:
                expiry = expiry.tz_convert("UTC")
            object.__setattr__(self, "expiry", expiry)
        if self.contract_type in (ContractType.LINEAR, ContractType.INVERSE, ContractType.QUANTO):
            if self.asset_class not in ("future", "perp", "derivative", "crypto"):
                raise ValueError("derivative contract legs must use future/perp/derivative asset_class")


@dataclass(frozen=True)
class HedgePolicy:
    kind: HedgePolicyKind
    freeze_on_entry: bool = True
    rebalance_threshold: Optional[float] = None
    rebalance_interval: Optional[str] = None
    metadata: Dict = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "kind", _coerce_enum(HedgePolicyKind, self.kind))
        if self.rebalance_threshold is not None and self.rebalance_threshold < 0.0:
            raise ValueError("rebalance_threshold must be >= 0")


@dataclass(frozen=True)
class SizingPolicy:
    kind: SizingPolicyKind
    notional: Optional[float] = None
    base_qty: Optional[float] = None
    equity_fraction: Optional[float] = None
    reference_symbol: Optional[str] = None
    metadata: Dict = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "kind", _coerce_enum(SizingPolicyKind, self.kind))
        if self.notional is not None and self.notional <= 0.0:
            raise ValueError("notional must be > 0")
        if self.base_qty is not None and self.base_qty <= 0.0:
            raise ValueError("base_qty must be > 0")
        if self.equity_fraction is not None and self.equity_fraction <= 0.0:
            raise ValueError("equity_fraction must be > 0")
        if self.kind in (SizingPolicyKind.TARGET_NOTIONAL_TO_BASE_QTY, SizingPolicyKind.TARGET_GROSS_NOTIONAL):
            if self.notional is None:
                raise ValueError(f"{self.kind.value} requires notional")
        if self.kind is SizingPolicyKind.TARGET_BASE_QTY and self.base_qty is None:
            raise ValueError("target_base_qty requires base_qty")


@dataclass(frozen=True)
class ArbExecutionPolicy:
    kind: PackageExecutionKind = PackageExecutionKind.ATOMIC_ALL_OR_NONE
    allow_partial_fill: bool = False
    order_type: OrderType = OrderType.MARKET
    tif: TimeInForce = TimeInForce.IOC
    metadata: Dict = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "kind", _coerce_enum(PackageExecutionKind, self.kind))
        object.__setattr__(self, "order_type", _coerce_enum(OrderType, self.order_type))
        object.__setattr__(self, "tif", _coerce_enum(TimeInForce, self.tif))
        if self.kind is PackageExecutionKind.ATOMIC_ALL_OR_NONE and self.allow_partial_fill:
            raise ValueError("atomic_all_or_none cannot allow partial fills")
        if self.kind is PackageExecutionKind.BEST_EFFORT and not self.allow_partial_fill:
            object.__setattr__(self, "allow_partial_fill", True)


@dataclass(frozen=True)
class ArbitrageSpec:
    arb_id: str
    legs: Tuple[ArbitrageLeg, ...]
    hedge_policy: HedgePolicy
    sizing_policy: SizingPolicy
    spread_formula: SpreadFormula = field(default_factory=SpreadFormula)
    signal_model: SignalModel = field(default_factory=SignalModel)
    cost_model: CostModel = field(default_factory=CostModel)
    carry_model: CarryModel = field(default_factory=CarryModel)
    margin_model: MarginModel = field(default_factory=MarginModel)
    lifecycle_model: LifecycleModel = field(default_factory=LifecycleModel)
    execution_policy: ArbExecutionPolicy = field(default_factory=ArbExecutionPolicy)
    arb_type: ArbitrageType = ArbitrageType.BASIS
    metadata: Dict = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "arb_type", _coerce_enum(ArbitrageType, self.arb_type))
        if not self.arb_id:
            raise ValueError("arb_id is required")
        if len(self.legs) < 2:
            raise ValueError("arbitrage spec requires at least two legs")
        symbols = [leg.symbol for leg in self.legs]
        if len(set(symbols)) != len(symbols):
            raise ValueError("arbitrage legs must have unique symbols")
        roles = [leg.role for leg in self.legs if leg.role and leg.role != "leg"]
        if len(set(roles)) != len(roles):
            raise ValueError("arbitrage legs must have unique roles")
        if self.sizing_policy.reference_symbol is not None and self.sizing_policy.reference_symbol not in symbols:
            raise ValueError("sizing_policy.reference_symbol must be one of the leg symbols")
        if self.spread_formula.base_symbol is not None and self.spread_formula.base_symbol not in symbols:
            raise ValueError("spread_formula.base_symbol must be one of the leg symbols")
        if self.spread_formula.quote_symbol is not None and self.spread_formula.quote_symbol not in symbols:
            raise ValueError("spread_formula.quote_symbol must be one of the leg symbols")
        if self.lifecycle_model.kind in (LifecycleModelKind.EXPIRY_SETTLEMENT, LifecycleModelKind.ROLLING):
            expiring = [leg for leg in self.legs if leg.expiry is not None]
            if not expiring:
                raise ValueError("expiry lifecycle requires at least one leg expiry")


def _package_number(value: object) -> bool:
    # bool is an int subclass. A zero-dimensional array also converts to float.
    return isinstance(value, (Real, Decimal)) and not isinstance(value, (bool, np.bool_))


def _check_package_values(name: str, value: object) -> None:
    """Accept numeric scalars or a numeric tape without coercing boolean rows."""
    if isinstance(value, pd.Series):
        if pd.api.types.is_integer_dtype(value.dtype) or pd.api.types.is_float_dtype(value.dtype):
            return
        if not pd.api.types.is_bool_dtype(value.dtype) and all(_package_number(v) for v in value):
            return
    elif _package_number(value):
        return
    raise ValueError(f"{name} requires numeric values")


@dataclass(frozen=True)
class LinearPackageArbSpec(ArbitrageSpec):
    """Signed linear legs with optional ratio rebalancing and gross account limits."""

    arb_type: ArbitrageType = field(default=ArbitrageType.LINEAR_PACKAGE, init=False)
    min_free_equity: float = 0.0
    max_gross_notional: Optional[float] = None

    def _validate_closes(self, closes) -> None:
        # Generic alignment keeps the first duplicate. Atomic legs must
        # have one price authority per instant before that information is lost.
        for leg in self.legs:
            source = closes[leg.symbol]
            if isinstance(source, pd.Series):
                clock = normalize_series_clock(source).index
                if not clock.is_unique or clock.hasnans:
                    raise ValueError(f"{leg.symbol} requires unique valid close timestamps")
            dtype = getattr(source, "dtype", None)
            if dtype is None:
                dtype = np.asarray(source).dtype
            if not (pd.api.types.is_integer_dtype(dtype) or pd.api.types.is_float_dtype(dtype)):
                raise ValueError(f"{leg.symbol} requires real numeric closes")

    def __post_init__(self) -> None:
        object.__setattr__(self, "legs", tuple(self.legs))
        super().__post_init__()
        for name, value in (("min_free_equity", self.min_free_equity),
                            ("max_gross_notional", self.max_gross_notional)):
            if name == "max_gross_notional" and value is None:
                continue
            if (isinstance(value, bool) or not isinstance(value, (float, int))
                    or not isfinite(value) or value < 0):
                raise ValueError(f"{name} must be a finite non-negative amount")
        policy = self.execution_policy
        if (policy.kind is not PackageExecutionKind.ATOMIC_ALL_OR_NONE
                or policy.order_type is not OrderType.MARKET or policy.tif is not TimeInForce.IOC):
            raise ValueError("linear_package_v1 requires atomic MARKET IOC")
        hedge = self.hedge_policy
        if (hedge.kind not in (HedgePolicyKind.SIGNED_CONTRACTS, HedgePolicyKind.BASE_QTY_EQUAL)
                or type(hedge.freeze_on_entry) is not bool or hedge.rebalance_threshold is not None
                or hedge.rebalance_interval is not None):
            raise ValueError("use signed_contracts or base_qty_equal without threshold or interval")
        if (self.margin_model != MarginModel() or self.cost_model != CostModel()
                or self.lifecycle_model != LifecycleModel() or self.carry_model != CarryModel()
                or self.signal_model != SignalModel() or self.spread_formula != SpreadFormula()):
            raise ValueError("use external signals, leg fees/funding and endpoint gross margin")
        sizing = self.sizing_policy
        budget = sizing.base_qty if sizing.kind is SizingPolicyKind.TARGET_BASE_QTY else sizing.notional
        if (sizing.kind is SizingPolicyKind.EQUITY_FRACTION or budget is None
                or not _package_number(budget) or not isfinite(budget)):
            raise ValueError("a finite base quantity or notional is required")
        if sizing.kind is SizingPolicyKind.TARGET_NOTIONAL_TO_BASE_QTY and not sizing.reference_symbol:
            raise ValueError("reference_symbol is required for reference notional")
        if len({leg.venue for leg in self.legs}) != 1 or len({leg.quote_currency for leg in self.legs}) != 1:
            raise ValueError("linear_package_v1 requires a single venue and quote currency")
        for leg in self.legs:
            if (leg.contract_type is not ContractType.LINEAR or not leg.quote_currency
                    or leg.expiry is not None or leg.settlement_policy is not None):
                raise ValueError("linear_package_v1 requires open-ended linear contracts")
            if type(leg.funding_enabled) is not bool:
                raise ValueError("funding_enabled must be a boolean")
            for field_name in ("ratio", "contract_size", "qty_step", "tick_size",
                               "min_qty", "min_notional", "fee_rate"):
                amount = getattr(leg, field_name)
                if field_name == "fee_rate" and amount is None:
                    continue
                if not _package_number(amount) or not isfinite(amount):
                    raise ValueError(f"linear package {field_name} must be a finite number")
        if len({leg.ratio > 0 for leg in self.legs}) != 2:
            raise ValueError("linear_package_v1 requires both long and short legs")


@dataclass(frozen=True)
class BasisArbitrageSpec(ArbitrageSpec):
    arb_type: ArbitrageType = ArbitrageType.BASIS

    def __post_init__(self) -> None:
        super().__post_init__()
        if self.hedge_policy.kind not in (HedgePolicyKind.BASE_QTY_EQUAL, HedgePolicyKind.DELTA_NEUTRAL):
            raise ValueError("BasisArbitrageSpec requires base_qty_equal or delta_neutral hedge policy")
        linear_legs = [leg for leg in self.legs if leg.contract_type is ContractType.LINEAR]
        if len(linear_legs) != len(self.legs):
            # Inverse/quanto support is planned, but Phase A keeps the clean
            # USDM linear basis contract explicit.
            raise NotImplementedError("Phase A BasisArbitrageSpec supports linear legs only")


@dataclass(frozen=True)
class CalendarSpreadSpec(ArbitrageSpec):
    arb_type: ArbitrageType = ArbitrageType.CALENDAR_SPREAD

    def __post_init__(self) -> None:
        super().__post_init__()
        expiries = [leg.expiry for leg in self.legs]
        if any(expiry is None for expiry in expiries):
            raise ValueError("CalendarSpreadSpec requires expiry on every leg")
        if len(set(expiries)) < 2:
            raise ValueError("CalendarSpreadSpec requires at least two distinct expiries")


@dataclass(frozen=True)
class FundingArbitrageSpec(ArbitrageSpec):
    arb_type: ArbitrageType = ArbitrageType.FUNDING

    def __post_init__(self) -> None:
        super().__post_init__()
        if not any(leg.funding_enabled for leg in self.legs):
            raise ValueError("FundingArbitrageSpec requires at least one funding-enabled leg")
        if self.carry_model.kind not in (CarryModelKind.NONE, CarryModelKind.FUNDING, CarryModelKind.FUNDING_AND_BORROW, CarryModelKind.CUSTOM):
            raise ValueError("FundingArbitrageSpec requires a funding-compatible carry model")


@dataclass(frozen=True)
class StatArbPairSpec(ArbitrageSpec):
    arb_type: ArbitrageType = ArbitrageType.STAT_ARB_PAIR


@dataclass(frozen=True)
class IndexBasketArbSpec(ArbitrageSpec):
    arb_type: ArbitrageType = ArbitrageType.INDEX_BASKET

    def __post_init__(self) -> None:
        super().__post_init__()
        if len(self.legs) < 3:
            raise ValueError("IndexBasketArbSpec requires at least three legs")
        if self.sizing_policy.kind is not SizingPolicyKind.TARGET_GROSS_NOTIONAL:
            raise ValueError("IndexBasketArbSpec requires target_gross_notional sizing")


@dataclass(frozen=True)
class TriangularArbSpec(ArbitrageSpec):
    arb_type: ArbitrageType = ArbitrageType.TRIANGULAR

    def __post_init__(self) -> None:
        super().__post_init__()
        if len(self.legs) != 3:
            raise ValueError("TriangularArbSpec requires exactly three legs")
        currencies = []
        for leg in self.legs:
            if not leg.base_currency or not leg.quote_currency:
                raise ValueError("TriangularArbSpec requires base_currency and quote_currency on every leg")
            currencies.append((leg.base_currency, leg.quote_currency))
        unique_currencies = {currency for pair in currencies for currency in pair}
        if len(unique_currencies) != 3:
            raise ValueError("TriangularArbSpec requires exactly three currencies")


@dataclass(frozen=True)
class CrossExchangeArbSpec(ArbitrageSpec):
    arb_type: ArbitrageType = ArbitrageType.CROSS_EXCHANGE

    def __post_init__(self) -> None:
        super().__post_init__()
        venues = [leg.venue for leg in self.legs]
        if any(venue is None or venue == "" for venue in venues):
            raise ValueError("CrossExchangeArbSpec requires venue on every leg")
        if len(set(venues)) < 2:
            raise ValueError("CrossExchangeArbSpec requires at least two venues")


@dataclass(frozen=True)
class SpotPerpCashCarrySpec(ArbitrageSpec):
    arb_type: ArbitrageType = ArbitrageType.SPOT_PERP_CASH_CARRY

    def __post_init__(self) -> None:
        super().__post_init__()
        has_spot = any(leg.contract_type is ContractType.SPOT for leg in self.legs)
        has_derivative = any(leg.contract_type in (ContractType.LINEAR, ContractType.INVERSE, ContractType.QUANTO) for leg in self.legs)
        if not has_spot or not has_derivative:
            raise ValueError("SpotPerpCashCarrySpec requires at least one spot leg and one derivative leg")
        if not any(leg.funding_enabled for leg in self.legs if leg.contract_type is not ContractType.SPOT):
            raise ValueError("SpotPerpCashCarrySpec requires a funding-enabled derivative leg")
        if self.hedge_policy.kind not in (HedgePolicyKind.BASE_QTY_EQUAL, HedgePolicyKind.DELTA_NEUTRAL):
            raise ValueError("SpotPerpCashCarrySpec requires base_qty_equal or delta_neutral hedge policy")


@dataclass(frozen=True)
class OptionsVolArbSpec(ArbitrageSpec):
    arb_type: ArbitrageType = ArbitrageType.OPTIONS_VOL

    def __post_init__(self) -> None:
        super().__post_init__()
        if not any(leg.contract_type is ContractType.OPTION for leg in self.legs):
            raise ValueError("OptionsVolArbSpec requires at least one option leg")
        if self.hedge_policy.kind not in (HedgePolicyKind.VEGA_NEUTRAL, HedgePolicyKind.DELTA_NEUTRAL):
            raise ValueError("OptionsVolArbSpec requires vega_neutral or delta_neutral hedge policy")


@dataclass(frozen=True)
class PackageRejection:
    timestamp: object
    arb_id: str
    reason: str
    failed_legs: Tuple[str, ...]
    metadata: Dict = field(default_factory=dict)


@dataclass(frozen=True)
class ArbitragePlan:
    spec: ArbitrageSpec
    orders: Tuple[OrderIntent, ...]
    target_units: pd.DataFrame
    signals: pd.Series
    entry_ratios: pd.DataFrame
    rejections: Tuple[PackageRejection, ...] = ()
    metadata: Dict = field(default_factory=dict)

    @property
    def rejection_report(self) -> pd.DataFrame:
        rows = [
            {
                "timestamp": rejection.timestamp,
                "arb_id": rejection.arb_id,
                "reason": rejection.reason,
                "failed_legs": ",".join(rejection.failed_legs),
                **rejection.metadata,
            }
            for rejection in self.rejections
        ]
        return pd.DataFrame(rows)


def build_arbitrage_order_plan(
    datetime_index,
    spec: ArbitrageSpec,
    signal: pd.Series,
    closes: Dict[str, pd.Series],
    hedge_ratios: Optional[Dict[str, pd.Series]] = None,
    min_abs_delta: float = 1e-12,
    *,
    defer_missing_closes: bool = False,
    _defer_account_delta: bool = False,
    first_executable_bar: int = 0,
    contract_sizes: Optional[Mapping[str, float]] = None,
) -> ArbitragePlan:
    """
    Convert a scalar arbitrage signal into package leg orders.

    Phase A behavior is deterministic by design:

    * units are computed on signal transitions only;
    * units are frozen while signal is unchanged;
    * package precision/min-notional rejects are explicit;
    * atomic policy rejects the whole package;
    * best-effort policy keeps valid legs and records rejected legs.
    * execution routes may defer transitions until all legs have an observation.
    """
    if not isfinite(min_abs_delta) or min_abs_delta < 0.0:
        raise ValueError("min_abs_delta must be finite and >= 0")

    idx = validate_datetime(datetime_index)
    symbols = [leg.symbol for leg in spec.legs]
    if isinstance(spec, LinearPackageArbSpec):
        # A direct planner call can receive a restored spec without ever
        # passing through endpoint or backend construction.
        spec = replace(spec)
        if contract_sizes is not None and (
            not isinstance(contract_sizes, Mapping)
            or any(not _package_number(value) for value in contract_sizes.values())
        ):
            raise ValueError("contract_sizes requires numeric multipliers by symbol")
    overrides = contract_sizes or {}
    sizes = {leg.symbol: float(overrides.get(leg.symbol, leg.contract_size)) for leg in spec.legs}
    if any(not isfinite(size) or size <= 0.0 for size in sizes.values()):
        raise ValueError("arbitrage contract sizes must be finite and > 0")
    if not set(symbols).issubset(closes.keys()):
        missing = sorted(set(symbols) - set(closes.keys()))
        raise ValueError(f"missing closes for arbitrage legs: {missing}")

    if isinstance(spec, LinearPackageArbSpec):
        spec._validate_closes(closes)
        if np.iscomplexobj(signal):
            raise ValueError("linear package signal requires real numeric values")
    close_dict = align_series(closes, symbols, idx, forward_fill=False)
    if defer_missing_closes:
        close_frame = pd.DataFrame(close_dict, index=idx)
        tradable = (np.isfinite(close_frame) & (close_frame > 0.)).to_numpy()
    else:
        _validate_plan_market_data(close_dict, symbols, idx)
        tradable = np.ones((len(idx), len(symbols)), dtype=bool)
    _reject_unsupported_contract_sizing(spec)
    custom = isinstance(spec, LinearPackageArbSpec)
    if custom:
        if isinstance(signal, pd.Series) and (
            not isinstance(signal.index, pd.DatetimeIndex)
            or not signal.index.is_unique or not signal.index.is_monotonic_increasing
        ):
            raise ValueError("linear package signal requires a unique increasing time index")
        if not np.isfinite(np.asarray(signal, dtype=float)).all():
            raise ValueError("linear package signal must be finite")
    sig = _align_signal(signal, idx)
    if custom:
        if not np.isfinite(sig).all() or set(hedge_ratios or {}) - set(symbols):
            raise ValueError("invalid signal or unknown hedge ratio symbol")
        for value in (hedge_ratios or {}).values():
            _check_package_values("hedge_ratios", value)
            if isinstance(value, pd.Series) and (not isinstance(value.index, pd.DatetimeIndex)
                    or not value.index.is_unique or not value.index.is_monotonic_increasing):
                raise ValueError("hedge ratios require a unique increasing time index")
            values = np.asarray(value, dtype=float)
            if not np.isfinite(values).all() or (values == 0).any():
                raise ValueError("hedge ratios must be finite and nonzero")
    # Freeze ratios and size orders from the same causal decision stream.
    # Retain the aligned input separately for reporting.
    aligned_signal = sig
    sig = _decision_signals(sig, spec)
    ratio_dict = _build_ratio_series(spec, hedge_ratios, symbols, idx)
    dynamic = custom and not spec.hedge_policy.freeze_on_entry
    previous_weights = None
    if custom and not dynamic:
        # Missing quotes may delay sizing at executable prices. Later hedge
        # updates cannot retroactively change the weights of a pending signal.
        transition = sig.ne(sig.shift())
        ratio_dict = {s: series.where(transition).ffill() for s, series in ratio_dict.items()}

    orders = []
    rejections = []
    current_units = {symbol: 0.0 for symbol in symbols}
    current_signal = 0.0
    target_rows = []
    ratio_rows = []
    submissions = []

    for bar, ts in enumerate(idx):
        raw_signal = float(sig.loc[ts])
        # The threshold is in contracts. Even a small signal can resize
        # a large position, and only a zero signal requests a flat target.
        changed = bar >= first_executable_bar and raw_signal != current_signal
        if dynamic:
            weights = tuple(ratio_dict[s].iat[bar] for s in symbols)
            if bar >= first_executable_bar and raw_signal and weights != previous_weights:
                changed = True
        if changed and not tradable[bar].all():
            rejections.append(PackageRejection(
                timestamp=ts,
                arb_id=spec.arb_id,
                reason="missing_execution_close",
                failed_legs=tuple(symbol for symbol, seen in zip(symbols, tradable[bar]) if not seen),
            ))
            changed = False
        if changed:
            target_units = _compute_target_units(spec, raw_signal, sizes, ts, close_dict, ratio_dict)
            failed = _validate_target_units(spec, target_units, ts, close_dict, sizes)
            if (
                not custom
                and raw_signal
                and spec.sizing_policy.kind is SizingPolicyKind.TARGET_NOTIONAL_TO_BASE_QTY
                and not any(target_units.values())
            ):
                # The common lot exceeds the budget. No leg can be sized,
                # even under best effort. Only a flat signal requests exits.
                failed = {symbol: {"below_package_quantum": 0.0} for symbol in symbols}
            if custom and raw_signal and len({ratio_dict[s].loc[ts] > 0 for s in symbols}) != 2:
                raise ValueError("ratio update must retain both long and short legs")
            # Validate all legs before emitting any. A zero delta needs no
            # order. A small nonzero delta changes the hedge, and a tiny
            # residual could prevent the next flat from closing the package.
            deltas = {}
            for symbol, amount in target_units.items():
                current = current_units[symbol]
                # Subtract on the same decimal grid as package sizing.
                delta = float(Fraction(str(amount)) - Fraction(str(current)))
                deltas[symbol] = delta
                if symbol in failed:
                    continue
                if raw_signal and (custom or amount) and abs(amount) <= min_abs_delta:
                    failed[symbol] = {"below_package_quantum": abs(amount)}
                elif not (custom and _defer_account_delta) and 0 < abs(delta) <= min_abs_delta:
                    failed[symbol] = {"delta_below_package_quantum": abs(delta)}
            if failed:
                rejections.append(
                    PackageRejection(
                        timestamp=ts,
                        arb_id=spec.arb_id,
                        reason="precision_or_min_notional",
                        failed_legs=tuple(failed.keys()),
                        metadata={"details": failed, "policy": spec.execution_policy.kind.value},
                    )
                )
                if spec.execution_policy.kind is PackageExecutionKind.ATOMIC_ALL_OR_NONE:
                    target_units = dict(current_units)
                elif spec.execution_policy.kind is PackageExecutionKind.BEST_EFFORT:
                    for failed_symbol in failed:
                        target_units[failed_symbol] = current_units[failed_symbol]

            if custom and not failed:
                submissions.append(bar)
            for symbol in symbols:
                if target_units[symbol] == current_units[symbol]:
                    continue
                delta = deltas[symbol]
                if custom and _defer_account_delta:
                    # This stage only proposes targets. A rejected IOC never
                    # becomes the baseline for the next executable delta.
                    current_units[symbol] = target_units[symbol]
                    continue
                if abs(delta) <= min_abs_delta:
                    continue
                side = OrderSide.BUY if delta > 0.0 else OrderSide.SELL
                orders.append(
                    OrderIntent(
                        timestamp=ts,
                        symbol=symbol,
                        side=side,
                        order_type=spec.execution_policy.order_type,
                        qty=abs(delta),
                        tif=spec.execution_policy.tif,
                        tag=spec.arb_id,
                        metadata={
                            "arb_id": spec.arb_id,
                            "arb_type": spec.arb_type.value,
                            "package_policy": spec.execution_policy.kind.value,
                            "hedge_policy": spec.hedge_policy.kind.value,
                            "sizing_policy": spec.sizing_policy.kind.value,
                            "target_units": target_units[symbol],
                            "previous_units": current_units[symbol],
                        },
                    )
                )
                current_units[symbol] = target_units[symbol]

            current_signal = raw_signal
            if dynamic:
                previous_weights = weights

        target_rows.append({symbol: current_units[symbol] for symbol in symbols})
        ratio_rows.append({symbol: float(ratio_dict[symbol].loc[ts]) for symbol in symbols})

    return ArbitragePlan(
        spec=spec,
        orders=tuple(orders),
        target_units=pd.DataFrame(target_rows, index=idx),
        signals=aligned_signal,
        entry_ratios=pd.DataFrame(ratio_rows, index=idx),
        rejections=tuple(rejections),
        metadata={
            "arb_id": spec.arb_id,
            "arb_type": spec.arb_type.value,
            "execution_policy": spec.execution_policy.kind.value,
            "hedge_policy": spec.hedge_policy.kind.value,
            "sizing_policy": spec.sizing_policy.kind.value,
            "contract_sizes": sizes,
            "signal_policy": "linear_local_relative_v4" if custom else "legacy_signal_floor_v1",
            **({"ioc_submissions": tuple(submissions)} if custom else {}),
        },
    )


def round_down_to_step(value: float, step: float) -> float:
    if value < 0.0:
        raise ValueError("value must be >= 0")
    if step < 0.0:
        raise ValueError("step must be >= 0")
    if step == 0.0:
        return value
    quantum = Fraction(str(step))
    return float((Fraction(str(value)) // quantum) * quantum)


def _decision_signals(signal: pd.Series, spec: ArbitrageSpec) -> pd.Series:
    """Suppress floating residue before locking weights, without looking ahead."""
    linear = isinstance(spec, LinearPackageArbSpec)
    held = 0.0
    zero_band = 0.0
    if linear:
        sizing = spec.sizing_policy
        scale = sizing.base_qty if sizing.kind is SizingPolicyKind.TARGET_BASE_QTY else sizing.notional
        # Limit cancellation noise in declared sizing units. A rejected
        # oversized signal must not suppress the next ordinary entry.
        initial_band = min(ulp(1.0), 1e-12 / float(scale))
        zero_band = initial_band
        zero_cap = 1e-6 / float(scale)
    values = signal.to_numpy(dtype=float, copy=True)
    for i, value in enumerate(values):
        if linear:
            # Compare to the last decision, not a running maximum or the
            # previous sample. Retain the cancellation band over noisy flats.
            if value == 0.0:
                zero_band = initial_band
            elif held:
                zero_band = min(abs(held) * 1e-12, zero_cap)
            if abs(value) <= zero_band:
                held = 0.0
            elif not held or abs(value - held) > min(
                8 * ulp(1.0) * abs(held), zero_cap
            ):
                # A few rounding steps in an unchanged flow must not re-lock
                # a frozen hedge. Compare against the decision, never the
                # preceding sample, so a sustained change can cross the band.
                held = float(value)
        elif abs(value) <= 1e-12:
            held = 0.0
        elif abs(value - held) > 1e-12:
            held = float(value)
        values[i] = held
    return pd.Series(values, index=signal.index, name=signal.name)


def _align_signal(signal: pd.Series, idx: pd.DatetimeIndex) -> pd.Series:
    if not isinstance(signal, pd.Series):
        signal = pd.Series(signal, index=idx)
    else:
        signal = signal.copy()
        if isinstance(signal.index, pd.DatetimeIndex):
            signal.index = signal.index.tz_localize("UTC") if signal.index.tz is None else signal.index.tz_convert("UTC")
    return reindex_series_asof(signal, idx).fillna(0.0).astype(float)


def _build_ratio_series(
    spec: ArbitrageSpec,
    hedge_ratios: Optional[Dict[str, pd.Series]],
    symbols: list[str],
    idx: pd.DatetimeIndex,
) -> Dict[str, pd.Series]:
    defaults = {leg.symbol: float(leg.ratio) for leg in spec.legs}
    if hedge_ratios is None:
        return {symbol: pd.Series(defaults[symbol], index=idx, dtype=float) for symbol in symbols}

    out = {}
    for symbol in symbols:
        value = hedge_ratios.get(symbol, defaults[symbol])
        if isinstance(value, pd.Series):
            series = value.copy()
            if isinstance(series.index, pd.DatetimeIndex):
                series.index = series.index.tz_localize("UTC") if series.index.tz is None else series.index.tz_convert("UTC")
            out[symbol] = reindex_series_asof(series, idx).fillna(defaults[symbol]).astype(float)
        else:
            out[symbol] = pd.Series(float(value), index=idx, dtype=float)
    return out


def _compute_target_units(
    spec: ArbitrageSpec,
    signal_value: float,
    sizes: Mapping[str, float],
    timestamp,
    closes: Dict[str, pd.Series],
    ratios: Dict[str, pd.Series],
) -> Dict[str, float]:
    if signal_value == 0.0:
        return dict.fromkeys(sizes, 0.0)

    side = 1 if signal_value > 0.0 else -1
    magnitude = Fraction(str(abs(signal_value)))
    multipliers = {symbol: Fraction(str(size)) for symbol, size in sizes.items()}
    weights = {symbol: Fraction(str(float(ratios[symbol].loc[timestamp]))) for symbol in sizes}
    contracts_per_unit = {
        symbol: weight / multipliers[symbol] if spec.hedge_policy.kind is HedgePolicyKind.BASE_QTY_EQUAL else weight
        for symbol, weight in weights.items()
    }
    notional_per_unit = {
        symbol: abs(contracts_per_unit[symbol]) * Fraction(str(float(closes[symbol].loc[timestamp]))) * multiplier
        for symbol, multiplier in multipliers.items()
    }
    if spec.sizing_policy.kind is SizingPolicyKind.TARGET_BASE_QTY:
        base_qty = Fraction(str(spec.sizing_policy.base_qty)) * magnitude
    elif spec.sizing_policy.kind is SizingPolicyKind.TARGET_NOTIONAL_TO_BASE_QTY:
        reference = spec.sizing_policy.reference_symbol or next(iter(sizes))
        if not notional_per_unit[reference]:
            raise ValueError("arbitrage reference leg must have a nonzero sizing ratio")
        budget = Fraction(str(spec.sizing_policy.notional)) * magnitude
        base_qty = _round_to_common_step(budget / notional_per_unit[reference], spec.legs, contracts_per_unit)
    elif spec.sizing_policy.kind is SizingPolicyKind.TARGET_GROSS_NOTIONAL:
        gross_unit_notional = sum(notional_per_unit.values())
        budget = Fraction(str(spec.sizing_policy.notional)) * magnitude
        base_qty = budget / gross_unit_notional if gross_unit_notional else Fraction(0)
    else:
        raise NotImplementedError("equity_fraction sizing is reserved for engine phase")

    if isinstance(spec, LinearPackageArbSpec):
        base_qty = _round_to_common_step(base_qty, spec.legs, contracts_per_unit)
    return {
        symbol: float(base_qty * contracts_per_unit[symbol] * side)
        for symbol in sizes
    }


def _validate_plan_market_data(
    closes: Dict[str, pd.Series],
    symbols: list[str],
    idx: pd.DatetimeIndex,
) -> None:
    for symbol in symbols:
        prices = pd.to_numeric(closes[symbol], errors="coerce").reindex(idx)
        values = prices.to_numpy(dtype=float)
        bad = prices.isna().to_numpy() | ~np.isfinite(values) | (values <= 0.0)
        if bool(bad.any()):
            first_bad = prices.index[bad][0]
            raise ValueError(
                f"arbitrage closes must be finite and > 0 for {symbol!r}; "
                f"first bad timestamp={first_bad}"
            )


def _reject_unsupported_contract_sizing(spec: ArbitrageSpec) -> None:
    unsupported = [leg.symbol for leg in spec.legs if leg.contract_type in (ContractType.INVERSE, ContractType.QUANTO)]
    if unsupported:
        raise NotImplementedError(
            "inverse/quanto contract sizing is not implemented in arbitrage order planning; "
            f"unsupported legs={unsupported}"
        )


def _round_to_common_step(
    value: Fraction,
    legs: Tuple[ArbitrageLeg, ...],
    contracts_per_unit: Mapping[str, Fraction],
) -> Fraction:
    """Project onto the intersection of the active legs' quantity grids."""
    common = Fraction(0)
    for leg in legs:
        weight = abs(contracts_per_unit[leg.symbol])
        if not leg.qty_step or not weight:
            continue
        step = Fraction(str(leg.qty_step)) / weight
        if common:
            common = Fraction(lcm(common.numerator, step.numerator), gcd(common.denominator, step.denominator))
        else:
            common = step
    return (value // common) * common if common else value


def _validate_target_units(
    spec: ArbitrageSpec,
    target_units: Dict[str, float],
    timestamp,
    closes: Dict[str, pd.Series],
    sizes: Mapping[str, float],
) -> Dict[str, Dict[str, float]]:
    failed: Dict[str, Dict[str, float]] = {}
    for leg in spec.legs:
        qty = abs(float(target_units[leg.symbol]))
        if qty == 0.0:
            continue
        price = float(closes[leg.symbol].loc[timestamp])
        notional = Fraction(str(qty)) * Fraction(str(price)) * Fraction(str(sizes[leg.symbol]))
        reasons = {}
        if leg.min_qty > 0.0 and qty < leg.min_qty:
            reasons["min_qty"] = leg.min_qty
        if leg.min_notional > 0.0 and notional < Fraction(str(leg.min_notional)):
            reasons["min_notional"] = leg.min_notional
        if leg.qty_step > 0.0:
            # Decimal quantities such as 33.73 are exactly 3373 lots of 0.01.
            # A binary floor can incorrectly remove the final lot.
            step = Fraction(str(leg.qty_step))
            nearest = float(round(Fraction(str(qty)) / step) * step)
            tolerance = 0.0 if isinstance(spec, LinearPackageArbSpec) else min(1e-12, leg.qty_step / 4)
            if abs(qty - nearest) > tolerance:
                reasons["qty_step"] = leg.qty_step
        if reasons:
            reasons["qty"] = qty
            reasons["notional"] = float(notional)
            failed[leg.symbol] = reasons
    return failed
