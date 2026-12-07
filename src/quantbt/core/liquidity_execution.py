"""Q121-09 immutable liquidity inputs, not a matching or financial authority.

Prices, quantities and clocks retain exact integer ticks, lots and nanoseconds.
Source ordering, retry identity, epoch/reset lineage, retained book capacity and
shared consumption remain owned by the existing native execution session. Cold
validation neither sorts the tape nor invents contiguous feed sequences. Fidelity
and model identities do not imply observed-data qualification or calibration.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

from .order_execution import (
    _I64_MAX, _I64_MIN, _choice, _event, _integer, _tuple,
)

__all__ = [
    "LiquidityExecutionLevel", "LiquidityExecutionProfile", "ModeledBarPathSuffixProfileV1",
    "ModeledBarPathLifecycleProfileV1", "ModeledBarPathRiskProfileV1", "ModeledBarPathCrossMarketProfileV1",
    "ModeledBarPathPooledMarketProfileV1",
    "LiquidityExecutionEvent", "ModeledBarPathEventV1",
    "LiquidityExecutionBundle", "MODELED_BAR_PATH_PROTECTION_CAPABILITY", "MODELED_BAR_PATH_LIFECYCLE_CAPABILITY",
    "MODELED_BAR_PATH_LIFECYCLE_PROTECTION_CAPABILITY", "MODELED_BAR_PATH_ACTIVE_MAINTENANCE_CAPABILITY",
    "MODELED_BAR_PATH_CROSS_MARKET_CAPABILITY",
]

MODELED_BAR_PATH_CAPABILITY = "modeled_bar_path_v1"
MODELED_BAR_PATH_SUFFIX_CAPABILITY = "modeled_bar_path_suffix_v1"
MODELED_BAR_PATH_PROTECTION_CAPABILITY = "modeled_bar_path_protection_v1"
MODELED_BAR_PATH_LIFECYCLE_CAPABILITY = "modeled_bar_path_lifecycle_v1"
MODELED_BAR_PATH_LIFECYCLE_PROTECTION_CAPABILITY = "modeled_bar_path_lifecycle_protection_v1"
MODELED_BAR_PATH_ACTIVE_MAINTENANCE_CAPABILITY = "modeled_bar_path_active_maintenance_v1"
MODELED_BAR_PATH_CROSS_MARKET_CAPABILITY = "modeled_bar_path_cross_market_maintenance_v1"
MODELED_BAR_PATH_POOLED_MARKET_CAPABILITY = "modeled_bar_path_pooled_market_v1"
BAR1M_TWO_TRADER_CROSS_POOL_CAPABILITY = "bar1m_two_trader_cross_pool_v1"
BAR1M_THREE_TRADED_SETTLEMENT_CAPABILITY = "bar1m_three_traded_settlement_v1"
MODELED_BAR_PATH_MAINTENANCE_FIDELITIES = (MODELED_BAR_PATH_ACTIVE_MAINTENANCE_CAPABILITY,
                                           MODELED_BAR_PATH_CROSS_MARKET_CAPABILITY,
                                           MODELED_BAR_PATH_POOLED_MARKET_CAPABILITY)
_MODELED_PATH_FIDELITIES = (
    MODELED_BAR_PATH_CAPABILITY, MODELED_BAR_PATH_SUFFIX_CAPABILITY, MODELED_BAR_PATH_LIFECYCLE_CAPABILITY,
    *MODELED_BAR_PATH_MAINTENANCE_FIDELITIES,
)
_MINUTE_NS = 60_000_000_000


@dataclass(frozen=True, slots=True, kw_only=True)
class LiquidityExecutionLevel:
    """One book update: +1 is bid, -1 is ask, and lots may be a signed delta.

    Snapshot/absolute quantities are checked at their enclosing event. Zero
    quantity is explicit removal, not unknown depth or positive fill capacity.
    """

    side: int
    price_ticks: int
    lots: int

    def __post_init__(self) -> None:
        _integer(self.side, "side", -1, 1)
        if self.side == 0:
            raise ValueError("side must be -1 (ask) or +1 (bid)")
        _integer(self.price_ticks, "price_ticks", 1, _I64_MAX)
        _integer(self.lots, "lots", _I64_MIN, _I64_MAX)


@dataclass(frozen=True, slots=True, kw_only=True)
class LiquidityExecutionProfile:
    """Explicit model/fidelity identity, retained depth bound and age in ns.

    Participation is an optional exact parts-per-million bar-volume cap, never
    inferred or calibrated here. Only bar profiles may declare it, including
    an explicit zero cap.
    """

    revision: int
    model_id: int
    fidelity: Literal["synthetic", "observed_l1", "observed_l2", "bar_conditional",
                      "modeled_bar_path_v1", "modeled_bar_path_suffix_v1", "modeled_bar_path_lifecycle_v1",
                      "modeled_bar_path_active_maintenance_v1", "modeled_bar_path_cross_market_maintenance_v1",
                      "modeled_bar_path_pooled_market_v1"]
    maximum_age_ns: int
    maximum_levels: int = 100
    participation_ppm: int | None = None

    def __post_init__(self) -> None:
        _integer(self.revision, "revision")
        _integer(self.model_id, "model_id")
        _choice(self.fidelity, "fidelity",
                ("synthetic", "observed_l1", "observed_l2", "bar_conditional", *_MODELED_PATH_FIDELITIES))
        _integer(self.maximum_levels, "maximum_levels", 1, 1000)
        _integer(self.maximum_age_ns, "maximum_age_ns", high=_I64_MAX)
        if self.participation_ppm is not None:
            _integer(self.participation_ppm, "participation_ppm", high=1_000_000)
            if self.fidelity not in ("bar_conditional", *_MODELED_PATH_FIDELITIES):
                raise ValueError("participation_ppm is only valid for bar fidelity")
        profile_type = _MODELED_PATH_PROFILE_TYPES.get(self.fidelity)
        if profile_type is not None and type(self) is not profile_type:
            raise TypeError(f"{self.fidelity.removesuffix('_v1').replace('_', ' ')} requires an exact configured profile")


@dataclass(frozen=True, slots=True, kw_only=True)
class ModeledBarPathSuffixProfileV1(LiquidityExecutionProfile):
    """Bind a modeled equal-thirds clock to a half-open execution grid.

    Both clocks are signed offsets in the financial request's native clock.
    The bounds remain in a short-root request with zero admitted candles.
    """

    fidelity: Literal["modeled_bar_path_suffix_v1"] = field(default=MODELED_BAR_PATH_SUFFIX_CAPABILITY, init=False)
    execution_open_at: int
    execution_end_at: int

    def __post_init__(self) -> None:
        LiquidityExecutionProfile.__post_init__(self)
        _integer(self.execution_open_at, "execution_open_at", _I64_MIN, _I64_MAX)
        _integer(self.execution_end_at, "execution_end_at", _I64_MIN, _I64_MAX)
        span = self.execution_end_at - self.execution_open_at
        if not 0 < span <= _I64_MAX or span % _MINUTE_NS:
            raise ValueError("modeled bar path suffix requires a positive whole-minute execution interval")


@dataclass(frozen=True, slots=True, kw_only=True)
class ModeledBarPathLifecycleProfileV1(ModeledBarPathSuffixProfileV1):
    """Opt-in ordinary native GTC lifecycle on the same equal-thirds grid."""

    fidelity: Literal["modeled_bar_path_lifecycle_v1"] = field(default=MODELED_BAR_PATH_LIFECYCLE_CAPABILITY, init=False)


@dataclass(frozen=True, slots=True, kw_only=True)
class ModeledBarPathRiskProfileV1(ModeledBarPathLifecycleProfileV1):
    """Opt-in isolated linear lifecycle with independent native risk events."""

    fidelity: Literal["modeled_bar_path_active_maintenance_v1"] = field(
        default=MODELED_BAR_PATH_ACTIVE_MAINTENANCE_CAPABILITY, init=False,
    )


@dataclass(frozen=True, slots=True, kw_only=True)
class ModeledBarPathCrossMarketProfileV1(ModeledBarPathRiskProfileV1):
    """One native bracket, one prior-seal hedge entry, and joint gross marks."""

    fidelity: Literal["modeled_bar_path_cross_market_maintenance_v1"] = field(
        default=MODELED_BAR_PATH_CROSS_MARKET_CAPABILITY, init=False,
    )
    primary_symbol: int
    hedge_symbol: int

    def __post_init__(self):
        ModeledBarPathSuffixProfileV1.__post_init__(self)
        _integer(self.primary_symbol, "primary_symbol", high=(1 << 32) - 1)
        _integer(self.hedge_symbol, "hedge_symbol", high=(1 << 32) - 1)
        if self.primary_symbol == self.hedge_symbol:
            raise ValueError("modeled cross-market maintenance requires distinct native symbols")

    @property
    def market_symbols(self):
        return (self.primary_symbol, self.hedge_symbol)


@dataclass(frozen=True, slots=True, kw_only=True)
class ModeledBarPathPooledMarketProfileV1(ModeledBarPathCrossMarketProfileV1):
    """Two trading accounts with a shared gross pool on two or three markets."""

    fidelity: Literal["modeled_bar_path_pooled_market_v1"] = field(
        default=MODELED_BAR_PATH_POOLED_MARKET_CAPABILITY, init=False,
    )
    trading_accounts: tuple[int, int]
    third_symbol: int | None = None

    @property
    def market_symbols(self):
        symbols = (self.primary_symbol, self.hedge_symbol)
        return symbols if self.third_symbol is None else (*symbols, self.third_symbol)

    def __post_init__(self):
        ModeledBarPathCrossMarketProfileV1.__post_init__(self)
        if type(self.trading_accounts) is not tuple or len(self.trading_accounts) != 2:
            raise ValueError("modeled pooled market requires an ordered pair of trading accounts")
        for account in self.trading_accounts:
            _integer(account, "trading_account", high=(1 << 32) - 1)
        if self.trading_accounts[0] == self.trading_accounts[1]:
            raise ValueError("modeled pooled market requires distinct trading accounts")
        if self.third_symbol is not None:
            _integer(self.third_symbol, "third_symbol", high=(1 << 32) - 1)
            if len(set(self.market_symbols)) != 3:
                raise ValueError("modeled pooled market requires distinct native symbols")


_MODELED_PATH_PROFILE_TYPES = {
    MODELED_BAR_PATH_SUFFIX_CAPABILITY: ModeledBarPathSuffixProfileV1,
    MODELED_BAR_PATH_LIFECYCLE_CAPABILITY: ModeledBarPathLifecycleProfileV1,
    MODELED_BAR_PATH_ACTIVE_MAINTENANCE_CAPABILITY: ModeledBarPathRiskProfileV1,
    MODELED_BAR_PATH_CROSS_MARKET_CAPABILITY: ModeledBarPathCrossMarketProfileV1,
    MODELED_BAR_PATH_POOLED_MARKET_CAPABILITY: ModeledBarPathPooledMarketProfileV1,
}


@dataclass(frozen=True, slots=True, kw_only=True)
class LiquidityExecutionEvent:
    """One source fact with the existing external event/source namespaces.

    Source_sequence and book sequence are distinct uint64 fields. An optional
    previous_sequence is retained verbatim; feed continuity and gap recovery
    require native source context, not a guessed sequence increment. Reset is
    valid only on snapshots. Absolute/delta levels are ordered updates and may
    revisit a price; snapshot (side, price) keys must be unique.

    Trade aggressor_side is +1 buy/-1 sell. Bar price is an explicit modeled
    execution reference, lots is volume in instrument lots, and economic_at is
    the close, strictly after bar_open_at. Market halt is an explicit synthetic
    event, with book eligibility restored by a reset snapshot in a later epoch.
    """

    event_id: int
    source_id: int
    source_sequence: int
    economic_at: int
    available_at: int
    received_at: int
    kind: Literal["snapshot", "absolute", "delta", "trade", "gap", "bar", "market_halt"]
    symbol: int
    epoch: int
    sequence: int
    microstep: int = 0
    previous_sequence: int | None = None
    levels: tuple[LiquidityExecutionLevel, ...] = ()
    reset: bool = False
    trade_id: int | None = None
    aggressor_side: int | None = None
    price_ticks: int | None = None
    lots: int | None = None
    bar_open_at: int | None = None

    def _validate_header(self) -> None:
        _event(self)
        _integer(self.symbol, "symbol", high=255)
        _integer(self.epoch, "epoch")
        _integer(self.sequence, "sequence")
        if self.previous_sequence is not None:
            _integer(self.previous_sequence, "previous_sequence")
        _tuple(self.levels, "levels", LiquidityExecutionLevel)
        if type(self.reset) is not bool:
            raise TypeError("reset must be bool")
        if self.reset and self.kind != "snapshot":
            raise ValueError("reset is only valid for snapshot")

    def __post_init__(self) -> None:
        _choice(self.kind, "kind", ("snapshot", "absolute", "delta", "trade", "gap", "bar", "market_halt"))
        self._validate_header()
        if self.kind == "trade":
            allowed = ("trade_id", "aggressor_side", "price_ticks", "lots")
        elif self.kind == "bar":
            allowed = ("price_ticks", "lots", "bar_open_at")
        else:
            allowed = ()
        for name in ("trade_id", "aggressor_side", "price_ticks", "lots", "bar_open_at"):
            if name not in allowed and getattr(self, name) is not None:
                raise ValueError(f"{name} is not valid for {self.kind}")

        if self.kind in ("snapshot", "absolute", "delta"):
            if self.kind != "delta" and any(level.lots < 0 for level in self.levels):
                raise ValueError(f"{self.kind} level lots must be nonnegative")
            if self.kind == "snapshot":
                keys = {(level.side, level.price_ticks) for level in self.levels}
                if len(keys) != len(self.levels):
                    raise ValueError("snapshot levels must have distinct (side, price_ticks) keys")
            return
        if self.levels:
            raise ValueError(f"levels are not valid for {self.kind}")
        if self.kind == "trade":
            _integer(self.trade_id, "trade_id")
            _integer(self.aggressor_side, "aggressor_side", -1, 1)
            if self.aggressor_side == 0:
                raise ValueError("aggressor_side must be -1 or +1")
            _integer(self.price_ticks, "price_ticks", 1, _I64_MAX)
            _integer(self.lots, "lots", 1, _I64_MAX)
        elif self.kind == "bar":
            _integer(self.price_ticks, "price_ticks", 1, _I64_MAX)
            _integer(self.lots, "lots", high=_I64_MAX)
            _integer(self.bar_open_at, "bar_open_at", _I64_MIN, _I64_MAX)
            if self.bar_open_at >= self.economic_at:
                raise ValueError("bar_open_at must precede economic_at")


@dataclass(frozen=True, slots=True, kw_only=True)
class ModeledBarPathEventV1(LiquidityExecutionEvent):
    """One completed candle and one explicitly ordered native path."""

    kind: Literal["modeled_bar_path"] = "modeled_bar_path"
    path: Literal["OHLC", "OLHC"]
    open_ticks: int
    high_ticks: int
    low_ticks: int
    close_ticks: int
    volume_lots: int

    def __post_init__(self) -> None:
        _choice(self.kind, "kind", ("modeled_bar_path",))
        self._validate_header()
        _choice(self.path, "path", ("OHLC", "OLHC"))
        if self.levels or any(value is not None for value in (self.trade_id, self.aggressor_side, self.price_ticks, self.lots)):
            raise ValueError("modeled bar path uses only exact OHLC and volume fields")
        for name in ("open_ticks", "high_ticks", "low_ticks", "close_ticks"):
            _integer(getattr(self, name), name, 1, _I64_MAX)
        _integer(self.volume_lots, "volume_lots", high=_I64_MAX)
        _integer(self.bar_open_at, "bar_open_at", _I64_MIN, _I64_MAX)
        if not self.low_ticks <= min(self.open_ticks, self.close_ticks) <= max(self.open_ticks, self.close_ticks) <= self.high_ticks:
            raise ValueError("modeled bar path OHLC envelope")
        if self.bar_open_at >= self.economic_at or self.economic_at != self.available_at:
            raise ValueError("modeled bar path requires availability at the economic close after open")


@dataclass(frozen=True, slots=True, kw_only=True)
class LiquidityExecutionBundle:
    """Version-one cold inputs; preserve source order and exact retry facts.

    At most 100000 events are admitted structurally. Book reconstruction and
    profile.maximum_levels enforcement remain native-owned, so repeated ordered
    updates are not mistaken for additional retained depth. Bars require an
    explicitly declared bar profile and participation cap.
    """

    profile: (LiquidityExecutionProfile | ModeledBarPathSuffixProfileV1 | ModeledBarPathLifecycleProfileV1
              | ModeledBarPathRiskProfileV1 | ModeledBarPathCrossMarketProfileV1 | ModeledBarPathPooledMarketProfileV1)
    events: tuple[LiquidityExecutionEvent | ModeledBarPathEventV1, ...]
    schema_version: int = field(default=1, init=False)

    def __post_init__(self) -> None:
        if not isinstance(self.profile, LiquidityExecutionProfile):
            raise TypeError("profile must be a LiquidityExecutionProfile")
        _tuple(self.events, "events", LiquidityExecutionEvent, 100_000)
        if self.profile.fidelity != "synthetic" and any(event.kind == "market_halt" for event in self.events):
            raise ValueError("market_halt requires declared synthetic depth")
        if self.profile.fidelity in _MODELED_PATH_FIDELITIES:
            if self.profile.participation_ppm is None or any(type(event) is not ModeledBarPathEventV1 for event in self.events):
                raise ValueError("modeled bar path requires explicit participation and only modeled path events")
            profile_type = _MODELED_PATH_PROFILE_TYPES.get(self.profile.fidelity)
            if profile_type is not None:
                if type(self.profile) is not profile_type:
                    raise TypeError(f"{self.profile.fidelity.removesuffix('_v1').replace('_', ' ')} requires an exact configured profile")
                self.profile.__post_init__()
                opening = self.profile.execution_open_at
                end = self.profile.execution_end_at
                if any(event.bar_open_at < opening or event.economic_at > end
                       or (event.bar_open_at - opening) % _MINUTE_NS
                       or event.economic_at - event.bar_open_at != _MINUTE_NS
                       or event.received_at <= event.available_at
                       for event in self.events):
                    raise ValueError("modeled bar path suffix requires minute-grid rows and a delayed receipt")
        elif any(type(event) is ModeledBarPathEventV1 for event in self.events):
            raise ValueError("modeled path events require modeled path fidelity")
        if any(event.kind == "bar" for event in self.events):
            if self.profile.fidelity != "bar_conditional":
                raise ValueError("bar events require bar_conditional fidelity")
            if self.profile.participation_ppm is None:
                raise ValueError("bar events require explicit participation_ppm")


def modeled_bar_path_capabilities(bundle) -> tuple[str, ...]:
    if bundle is not None and (bundle.profile.fidelity in _MODELED_PATH_FIDELITIES
                               or any(type(event) is ModeledBarPathEventV1 for event in bundle.events)):
        LiquidityExecutionBundle.__post_init__(bundle)
        if bundle.profile.fidelity == MODELED_BAR_PATH_CROSS_MARKET_CAPABILITY:
            return (MODELED_BAR_PATH_ACTIVE_MAINTENANCE_CAPABILITY, MODELED_BAR_PATH_CROSS_MARKET_CAPABILITY)
        if type(bundle.profile) is ModeledBarPathPooledMarketProfileV1:
            required = (MODELED_BAR_PATH_ACTIVE_MAINTENANCE_CAPABILITY, MODELED_BAR_PATH_POOLED_MARKET_CAPABILITY,
                        BAR1M_TWO_TRADER_CROSS_POOL_CAPABILITY)
            return required if bundle.profile.third_symbol is None else (*required, BAR1M_THREE_TRADED_SETTLEMENT_CAPABILITY)
        return (bundle.profile.fidelity,)
    return ()


SYNTHETIC_DEPTH_STP_CAPABILITY = "order_synthetic_depth_stp_v1"
PACKAGE_SYNTHETIC_DEPTH_STP_CAPABILITY = "order_package_synthetic_depth_stp_v1"
PACKAGE_STP_POSITION_CLOSE_CAPABILITY = "order_package_stp_position_close_v1"
MARKET_LIFECYCLE_CAPABILITY = "order_modeled_market_lifecycle_v1"


@dataclass(frozen=True, slots=True, kw_only=True)
class SyntheticStpAccountV1:
    """Physical account, independent STP group and taker-selected policy."""

    account: int
    group: int
    mode: Literal["cancel_taker", "cancel_maker", "cancel_both"]

    def __post_init__(self) -> None:
        _integer(self.account, "STP account", high=(1 << 32) - 1)
        _integer(self.group, "STP group")
        _choice(self.mode, "STP mode", ("cancel_taker", "cancel_maker", "cancel_both"))


@dataclass(frozen=True, slots=True, kw_only=True)
class SyntheticDepthStpBundleV1(LiquidityExecutionBundle):
    """Explicit own-before-external ties and all-or-none FOK side effects.

    External observations do not contain the simulator's own resting orders.
    Every physical account has its own mapping. Equal groups only control STP.
    """

    stp_accounts: tuple[SyntheticStpAccountV1, ...]

    def __post_init__(self) -> None:
        LiquidityExecutionBundle.__post_init__(self)
        _tuple(self.stp_accounts, "stp_accounts", SyntheticStpAccountV1, 256)
        if self.profile.fidelity != "synthetic":
            raise ValueError("STP policy requires declared synthetic depth")
        accounts = tuple(entry.account for entry in self.stp_accounts)
        if not accounts or tuple(sorted(set(accounts))) != accounts:
            raise ValueError("STP accounts must be unique and sorted")
