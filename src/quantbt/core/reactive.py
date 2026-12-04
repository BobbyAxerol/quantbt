"""
Reactive native-event strategy context.

These records are intentionally lightweight and read-only. Strategies inspect
engine state after each bar and return `OrderCommand` objects for the next bar.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Mapping, MutableSequence, Optional, Protocol, Sequence, Tuple, runtime_checkable

import numpy as np
import pandas as pd

from .orders import OrderCommand
from .context_snapshot import seal_context_market
from .schema import OrderSide
from ..errors import EngineErrorContext, StrategyCallbackError


@dataclass(frozen=True)
class NativeFillEvent:
    timestamp: pd.Timestamp
    symbol: str
    side: OrderSide
    qty: float
    price: float
    fee: float
    order_id: Optional[str] = None
    tag: Optional[str] = None
    campaign_id: Optional[str] = None
    cycle_id: Optional[str] = None
    level_id: Optional[str] = None
    parent_order_id: Optional[str] = None
    oco_group_id: Optional[str] = None
    metadata: Mapping = field(default_factory=dict)


@dataclass(frozen=True)
class NativeOrderEvent:
    timestamp: pd.Timestamp
    bar: int
    event_name: str
    status: int
    order_id: Optional[str] = None
    target_order_id: Optional[str] = None
    parent_order_id: Optional[str] = None
    oco_group_id: Optional[str] = None
    tag: Optional[str] = None
    campaign_id: Optional[str] = None
    cycle_id: Optional[str] = None
    level_id: Optional[str] = None
    original_index: int = -1
    related_original_index: int = -1
    metadata: Mapping = field(default_factory=dict)


@dataclass(frozen=True)
class NativeActiveOrderSnapshot:
    order_id: Optional[str]
    symbol: Optional[str]
    side: Optional[str]
    order_type: Optional[str]
    status: int
    remaining_qty: float
    price: float
    trigger_price: float
    reduce_only: bool
    parent_order_id: Optional[str] = None
    group_id: Optional[str] = None
    oco_group_id: Optional[str] = None
    tag: Optional[str] = None
    campaign_id: Optional[str] = None
    cycle_id: Optional[str] = None
    level_id: Optional[str] = None
    policy_disabled: bool = False


@dataclass(frozen=True, slots=True)
class NativeCommandBatch:
    """Optional compact callback container for reactive command batches.

    Existing strategies may continue returning ``list[OrderCommand]`` or a
    tuple.  This wrapper makes the batch boundary explicit for strategies that
    already build a fixed command tuple, without changing command semantics or
    the public ``OrderCommand`` type.
    """

    commands: Tuple[OrderCommand, ...] = field(default_factory=tuple)

    @classmethod
    def from_commands(cls, commands: Sequence[OrderCommand]) -> "NativeCommandBatch":
        return cls(tuple(commands))

    def __iter__(self):
        return iter(self.commands)

    def __len__(self) -> int:
        return len(self.commands)

    def __bool__(self) -> bool:
        return bool(self.commands)


class _LazyTimestampDescriptor:
    """Materialize only ``NativeStrategyContext.timestamp`` on first read.

    Assigning this descriptor after dataclass construction leaves ``timestamp``
    in the generated constructor, repr, equality, and ``asdict`` field list.
    Unlike an instance-wide ``__getattribute__`` hook, normal hot fields such
    as ``bar_index`` and ``equity`` keep their ordinary attribute path.
    """

    def __get__(self, instance, owner=None):
        if instance is None:
            return self
        timestamp = object.__getattribute__(instance, "_timestamp_value")
        if not object.__getattribute__(instance, "_timestamp_is_ns"):
            return timestamp
        materialized = pd.Timestamp(int(timestamp), unit="ns", tz="UTC")
        object.__setattr__(instance, "_timestamp_value", materialized)
        object.__setattr__(instance, "_timestamp_is_ns", False)
        counter = object.__getattribute__(instance, "_timestamp_materialization_counter")
        if counter is not None:
            counter[0] += 1
        return materialized

    def __set__(self, instance, value) -> None:
        object.__setattr__(instance, "_timestamp_value", value)


@dataclass(frozen=True)
class NativeStrategyContext:
    """Immutable callback snapshot with an optional lazy timestamp.

    The public ``timestamp`` attribute always resolves to the same
    timezone-aware :class:`pandas.Timestamp` supplied by the historical
    contract.  Native event sessions may initially store a UTC nanosecond
    value, however, because most every-bar strategies do not inspect a
    timestamp on bars where they emit no command.  Materializing it on first
    access keeps retained snapshots independent without paying Pandas boxing
    cost for every callback.
    """

    bar_index: int
    timestamp: pd.Timestamp | int
    open: np.ndarray
    high: np.ndarray
    low: np.ndarray
    close: np.ndarray
    volume: np.ndarray
    equity: float
    available_equity: float
    initial_margin: float
    maintenance_margin: float
    positions: Mapping[str, float]
    fills_this_bar: Sequence[NativeFillEvent]
    order_events_this_bar: Sequence[NativeOrderEvent]
    active_orders: Sequence[NativeActiveOrderSnapshot]
    liquidated: bool
    symbols: Tuple[str, ...] = field(default_factory=tuple)
    size_order: Callable[..., float] = field(default=lambda **_: 0.0, repr=False, compare=False)
    strategy_positions: Mapping[str, Mapping[str,float]] = field(default_factory=dict)
    strategy_inventory: Mapping = field(default_factory=dict)
    _timestamp_is_ns: bool = field(default=False, repr=False, compare=False)
    _timestamp_materialization_counter: MutableSequence[int] | None = field(
        default=None,
        repr=False,
        compare=False,
    )

    def __post_init__(self) -> None:
        seal_context_market(self)

    def __getstate__(self):
        return self.__dict__.copy()

    def __setstate__(self, state) -> None:
        for name, value in state.items():
            object.__setattr__(self, name, value)
        seal_context_market(self)

    @classmethod
    def from_timestamp_ns(
        cls,
        *,
        timestamp_ns: int,
        timestamp_materialization_counter: MutableSequence[int] | None = None,
        **kwargs,
    ) -> "NativeStrategyContext":
        """Build a normal public context while deferring Timestamp boxing.

        This is intentionally an internal construction helper.  Callers of
        ``context.timestamp`` observe a ``pd.Timestamp`` immediately; only the
        inactive backing representation differs before that first access.
        """

        return cls(
            timestamp=int(timestamp_ns),
            _timestamp_is_ns=True,
            _timestamp_materialization_counter=timestamp_materialization_counter,
            **kwargs,
        )



# Keep the dataclass field while specializing just this cold conversion. The
# descriptor is installed after ``@dataclass`` has generated its constructor.
NativeStrategyContext.timestamp = _LazyTimestampDescriptor()


class NativeEventStrategyError(StrategyCallbackError):
    """Raised when a reactive strategy callback fails."""

    def __init__(
        self,
        callback: str,
        bar_index: int,
        timestamp: pd.Timestamp,
        original: Exception,
        *,
        strategy_id: Optional[str] = None,
    ):
        self.callback = callback
        self.bar_index = int(bar_index)
        self.timestamp = timestamp
        self.original = original
        self.strategy_id = strategy_id
        timestamp_ns = int(pd.Timestamp(timestamp).value)
        strategy_detail = "" if strategy_id is None else f", strategy_id={strategy_id!r}"
        super().__init__(
            f"native-event strategy callback {callback!r} failed at "
            f"bar_index={bar_index}, timestamp={timestamp}{strategy_detail}: "
            f"{type(original).__name__}: {original}",
            context=EngineErrorContext(
                StrategyCallbackError.error_code,
                "strategy_callback",
                bar_index=int(bar_index),
                timestamp_ns=timestamp_ns,
                strategy_id=strategy_id,
            ),
        )


class NativeEventStrategyProtocol:
    """
    Optional protocol-like base class for user strategies.

    Subclassing is not required; duck typing is used by the backend.
    """

    def initialize(self, context: NativeStrategyContext) -> Sequence[OrderCommand]:
        return ()

    def on_bar_close(self, context: NativeStrategyContext) -> Sequence[OrderCommand]:
        return ()

    def finalize(self, context: NativeStrategyContext) -> Sequence[OrderCommand]:
        return ()


@runtime_checkable
class NativeEventStrategy(Protocol):
    """Public structural protocol for stateful native-event strategies.

    Implementations are discovered by duck typing; subclassing this protocol
    is optional. A strategy may optionally declare
    ``native_context_requirements`` to reduce callback context materialization
    for score/optimization runs.
    """

    def initialize(self, context: NativeStrategyContext) -> Sequence[OrderCommand]:
        ...

    def on_bar_close(self, context: NativeStrategyContext) -> Sequence[OrderCommand]:
        ...

    def finalize(self, context: NativeStrategyContext) -> Sequence[OrderCommand]:
        ...
