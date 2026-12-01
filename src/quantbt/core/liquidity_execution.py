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
    "LiquidityExecutionLevel", "LiquidityExecutionProfile",
    "LiquidityExecutionEvent", "LiquidityExecutionBundle",
]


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
    inferred or calibrated here. Only bar_conditional profiles may declare it;
    a bundle containing bars must supply it, including an explicit zero cap.
    """

    revision: int
    model_id: int
    fidelity: Literal["synthetic", "observed_l1", "observed_l2", "bar_conditional"]
    maximum_age_ns: int
    maximum_levels: int = 100
    participation_ppm: int | None = None

    def __post_init__(self) -> None:
        _integer(self.revision, "revision")
        _integer(self.model_id, "model_id")
        _choice(self.fidelity, "fidelity",
                ("synthetic", "observed_l1", "observed_l2", "bar_conditional"))
        _integer(self.maximum_levels, "maximum_levels", 1, 1000)
        _integer(self.maximum_age_ns, "maximum_age_ns", high=_I64_MAX)
        if self.participation_ppm is not None:
            _integer(self.participation_ppm, "participation_ppm", high=1_000_000)
            if self.fidelity != "bar_conditional":
                raise ValueError("participation_ppm is only valid for bar_conditional fidelity")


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

    def __post_init__(self) -> None:
        _event(self)
        _choice(self.kind, "kind", ("snapshot", "absolute", "delta", "trade", "gap", "bar", "market_halt"))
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
class LiquidityExecutionBundle:
    """Version-one cold inputs; preserve source order and exact retry facts.

    At most 100000 events are admitted structurally. Book reconstruction and
    profile.maximum_levels enforcement remain native-owned, so repeated ordered
    updates are not mistaken for additional retained depth. Bars require an
    explicitly declared bar_conditional profile and participation cap.
    """

    profile: LiquidityExecutionProfile
    events: tuple[LiquidityExecutionEvent, ...]
    schema_version: int = field(default=1, init=False)

    def __post_init__(self) -> None:
        if not isinstance(self.profile, LiquidityExecutionProfile):
            raise TypeError("profile must be a LiquidityExecutionProfile")
        _tuple(self.events, "events", LiquidityExecutionEvent, 100_000)
        if self.profile.fidelity != "synthetic" and any(event.kind == "market_halt" for event in self.events):
            raise ValueError("market_halt requires declared synthetic depth")
        if any(event.kind == "bar" for event in self.events):
            if self.profile.fidelity != "bar_conditional":
                raise ValueError("bar events require bar_conditional fidelity")
            if self.profile.participation_ppm is None:
                raise ValueError("bar events require explicit participation_ppm")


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
