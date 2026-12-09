"""
Execution-depth preflight for Nautilus-style package validation.

This module is intentionally dependency-free from NautilusTrader. It gives
QuantBT a deterministic, fast, auditable preflight layer for package orders
before a heavier event backend is used.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field, replace
from decimal import Decimal
from fractions import Fraction
from hashlib import sha256
import json
from math import nextafter
from typing import Dict, Iterable, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

from .orders import OrderIntent
from .schema import OrderSide, OrderType, TimeInForce
from .structured_orders import is_bracket_exit, oco_scope, validate_structured_oco_entries


SUPPORTED_DEPTH_MODELS = ("ohlcv_volume_cap", "synthetic_book", "l2_replay")


@dataclass(frozen=True)
class NautilusExecutionDepthConfig:
    """
    Optional execution-depth policy for package-order validation.

    Defaults are intentionally conservative and mostly observational: existing
    endpoints are unchanged unless callers explicitly run this preflight layer.
    """

    all_or_none_packages: bool = False
    all_or_none_package_types: Tuple[str, ...] = ("basket_package", "arbitrage_package")
    allow_partial_fills: bool = False
    max_participation_rate: Optional[float] = None
    queue_ahead_qty: float = 0.0
    latency_bars: int = 0
    depth_model: str = "ohlcv_volume_cap"
    synthetic_spread_bps: float = 2.0
    synthetic_level_spacing_bps: Optional[float] = None
    synthetic_levels: int = 5
    synthetic_base_depth_qty: Optional[float] = None
    synthetic_base_depth_notional: Optional[float] = None
    synthetic_depth_slope: float = 0.0
    activate_oco_after_entry_fill: bool = True
    cancel_oco_sibling_on_first_exit_fill: bool = True
    cap_reduce_only_to_position: bool = True
    metadata: Dict = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.depth_model not in SUPPORTED_DEPTH_MODELS:
            raise ValueError(f"depth_model must be one of {SUPPORTED_DEPTH_MODELS}")
        if self.max_participation_rate is not None and not 0.0 <= self.max_participation_rate <= 1.0:
            raise ValueError("max_participation_rate must be in [0, 1]")
        if self.queue_ahead_qty < 0.0:
            raise ValueError("queue_ahead_qty must be >= 0")
        if self.latency_bars < 0:
            raise ValueError("latency_bars must be >= 0")
        if self.synthetic_spread_bps < 0.0:
            raise ValueError("synthetic_spread_bps must be >= 0")
        if self.synthetic_level_spacing_bps is not None and self.synthetic_level_spacing_bps < 0.0:
            raise ValueError("synthetic_level_spacing_bps must be >= 0")
        if self.synthetic_levels <= 0:
            raise ValueError("synthetic_levels must be > 0")
        if self.synthetic_base_depth_qty is not None and self.synthetic_base_depth_qty <= 0.0:
            raise ValueError("synthetic_base_depth_qty must be > 0")
        if self.synthetic_base_depth_notional is not None and self.synthetic_base_depth_notional <= 0.0:
            raise ValueError("synthetic_base_depth_notional must be > 0")
        if self.synthetic_depth_slope < -1.0:
            raise ValueError("synthetic_depth_slope must be >= -1")


@dataclass(frozen=True)
class PackageDepthPreflightResult:
    orders: Tuple[OrderIntent, ...]
    order_report: pd.DataFrame
    package_report: pd.DataFrame
    metadata: Dict = field(default_factory=dict)


def l2_replay_available(provider: object = None) -> bool:
    """
    Return whether a real L2 replay provider is configured.

    QuantBT intentionally does not synthesize Level-3 venue claims. A provider
    must expose venue snapshots, incremental book updates, and trade prints.
    """
    required = ("snapshots", "updates", "trades")
    return provider is not None and all(hasattr(provider, name) for name in required)


def simulate_nautilus_order_package_depth(
    orders: Sequence[OrderIntent],
    data: Dict[str, pd.DataFrame],
    config: Optional[NautilusExecutionDepthConfig] = None,
    *,
    _native_lifecycle: bool = False,
) -> PackageDepthPreflightResult:
    """
    Simulate lightweight package execution constraints on OHLCV bars.

    This is not a full matching engine. It is a deterministic package preflight
    for domain checks that Nautilus package routes need before deeper adapter
    integration: touch eligibility, latency, queue/volume caps, partial fills,
    reduce-only caps, OCO sibling cancellation, and all-or-none package reject.
    """
    cfg = config or NautilusExecutionDepthConfig()
    if cfg.depth_model == "l2_replay":
        raise NotImplementedError(
            "depth_model='l2_replay' requires real venue L2 snapshots, incremental updates, "
            "trade prints, and a provider adapter. Use depth_model='synthetic_book' for deterministic stress tests."
        )
    if not orders:
        return PackageDepthPreflightResult(
            orders=tuple(),
            order_report=_empty_order_report(),
            package_report=_empty_package_report(),
            metadata={"accepted_orders": 0, "input_orders": 0},
        )

    validate_structured_oco_entries(orders)
    frames = _normalize_data(data)
    states = _State()
    accepted: list[OrderIntent] = []
    rows: list[Dict] = []
    package_rows: list[Dict] = []

    planned = [_PlannedOrder(index, order, _effective_timestamp(order, frames, cfg))
               for index, order in enumerate(orders)]
    planned.sort(key=lambda item: (item.effective_timestamp.value if item.effective_timestamp is not None else np.iinfo(np.int64).max))

    groups: Dict[Tuple[pd.Timestamp, str, str], list[_PlannedOrder]] = {}
    singles: list[_PlannedOrder] = []
    for item in planned:
        package_id = _package_id(item.order)
        package_type = _package_type(item.order)
        if cfg.all_or_none_packages and package_type in set(cfg.all_or_none_package_types) and package_id:
            key = (_utc_timestamp(item.order.timestamp), package_type, package_id)
            groups.setdefault(key, []).append(item)
        else:
            singles.append(item)

    immediate = _native_immediate_depth(singles, groups, cfg) if _native_lifecycle else set()
    immediate_policy = vars(replace(cfg, metadata={})) if immediate else None
    native_lifecycle = _bind_native_lifecycle(singles, planned, frames, cfg, immediate) if _native_lifecycle else {}
    timeline = sorted(
        [(min(item.effective_timestamp or key[0] for item in values), "group", key, values)
         for key, values in groups.items()]
        + [(item.effective_timestamp or _utc_timestamp(item.order.timestamp), "single", None, [item]) for item in singles],
        key=lambda value: value[0].value,
    )

    previous_clock = None
    for clock, kind, group_key, items in timeline:
        if clock != previous_clock:
            states.participation_used.clear()
            states.synthetic_books.clear()
            previous_clock = clock
        if kind == "group":
            package_id = group_key[2]
            clocks = {item.effective_timestamp for item in items}
            if len(clocks) != 1 or None in clocks:
                reason = "all_or_none_execution_clock_mismatch"
                rows.extend(_reject(_base_row(item, cfg), reason).row
                            for item in items)
                package_rows.append(_package_row(package_id, items, "rejected", reason))
                continue
            trial = states.copy()
            trial_rows: list[Dict] = []
            trial_orders: list[OrderIntent] = []
            for item in items:
                evaluated = _evaluate_order(item, frames, cfg, trial)
                trial_rows.append(evaluated.row)
                if evaluated.accepted_order is not None:
                    trial_orders.append(evaluated.accepted_order)
            group_ok = bool(trial_orders) and all(row["status"] == "filled" for row in trial_rows)
            if group_ok:
                states = trial
                accepted.extend(trial_orders)
                rows.extend(trial_rows)
                package_rows.append(_package_row(package_id, items, "accepted", "all_or_none_filled"))
            else:
                for row in trial_rows:
                    rows.append({**row, "status": "rejected", "reject_reason": "all_or_none_package_rejected",
                                 "filled_qty": 0.0, "filled_notional": 0.0, "fill_price": np.nan,
                                 "levels_consumed": 0})
                package_rows.append(_package_row(package_id, items, "rejected", "all_or_none_package_rejected"))
            continue

        item = items[0]
        evaluated = _evaluate_order(
            item, frames, cfg, states,
            native_lifecycle=item.index in native_lifecycle,
            parent_index=native_lifecycle.get(item.index),
            immediate_policy=immediate_policy if item.index in immediate else None,
        )
        rows.append(evaluated.row)
        if evaluated.accepted_order is not None:
            accepted.append(evaluated.accepted_order)

    if immediate:
        bindings = _native_depth_admission_bindings(accepted, frames)
        for index, binding in bindings.items():
            order = accepted[index]
            accepted[index] = replace(order, metadata={**order.metadata, "_native_depth_binding": binding})

    order_report = pd.DataFrame(rows, columns=_ORDER_REPORT_COLUMNS)
    package_report = pd.DataFrame(package_rows, columns=_PACKAGE_REPORT_COLUMNS)
    metadata = {
        "input_orders": int(len(orders)),
        "accepted_orders": int(len(accepted)),
        "rejected_orders": int((order_report["status"] == "rejected").sum()) if not order_report.empty else 0,
        "partial_orders": int((order_report["status"] == "partial").sum()) if not order_report.empty else 0,
        "canceled_orders": int((order_report["status"] == "canceled").sum()) if not order_report.empty else 0,
        "native_lifecycle_orders": int((order_report["status"] == "native_lifecycle").sum()),
        "latency_bars": int(cfg.latency_bars),
        "allow_partial_fills": bool(cfg.allow_partial_fills),
        "all_or_none_packages": bool(cfg.all_or_none_packages),
        "depth_model": str(cfg.depth_model),
        "supported_depth_models": SUPPORTED_DEPTH_MODELS,
        **cfg.metadata,
    }
    return PackageDepthPreflightResult(
        orders=tuple(accepted),
        order_report=order_report,
        package_report=package_report,
        metadata=metadata,
    )


_BookLevels = Tuple[Tuple[float, Fraction], ...]


@dataclass
class _State:
    position: Dict[str, Fraction] = field(default_factory=dict)
    participation_used: Dict[str, Fraction] = field(default_factory=dict)
    synthetic_books: Dict[Tuple[str, OrderSide], _BookLevels] = field(default_factory=dict)
    filled_tags: set[tuple] = field(default_factory=set)
    canceled_oco_groups: set[tuple] = field(default_factory=set)
    filled_oco_groups: set[tuple] = field(default_factory=set)

    def copy(self) -> "_State":
        return _State(
            position=dict(self.position),
            participation_used=dict(self.participation_used),
            synthetic_books=dict(self.synthetic_books),
            filled_tags=set(self.filled_tags),
            canceled_oco_groups=set(self.canceled_oco_groups),
            filled_oco_groups=set(self.filled_oco_groups),
        )


@dataclass(frozen=True)
class _PlannedOrder:
    index: int
    order: OrderIntent
    effective_timestamp: Optional[pd.Timestamp]


@dataclass(frozen=True)
class _EvaluatedOrder:
    row: Dict
    accepted_order: Optional[OrderIntent]


@dataclass(frozen=True)
class _DepthFill:
    fillable: bool
    fill_price: float
    reason: str
    available_qty: Fraction
    levels_consumed: int = 0
    remaining_levels: Optional[_BookLevels] = None


_ORDER_REPORT_COLUMNS = [
    "depth_order_index",
    "timestamp",
    "effective_timestamp",
    "symbol",
    "side",
    "order_type",
    "qty",
    "filled_qty",
    "fill_price",
    "status",
    "reject_reason",
    "package_id",
    "package_type",
    "leg_role",
    "oco_group_id",
    "latency_bars",
    "available_qty",
    "depth_model",
    "levels_consumed",
    "spread_bps",
    "queue_ahead_qty",
    "participation_cap_qty",
    "requested_notional",
    "filled_notional",
]

_PACKAGE_REPORT_COLUMNS = ["package_id", "package_type", "timestamp", "orders", "status", "reason"]


def _evaluate_order(
    item: _PlannedOrder,
    frames: Dict[str, pd.DataFrame],
    cfg: NautilusExecutionDepthConfig,
    state: _State,
    *,
    native_lifecycle: bool = False,
    parent_index: Optional[int] = None,
    immediate_policy: Optional[dict] = None,
) -> _EvaluatedOrder:
    order = item.order
    ts = item.effective_timestamp
    base = _base_row(item, cfg)
    if ts is None:
        return _reject(base, "latency_out_of_range")
    if order.symbol not in frames:
        return _reject(base, "missing_symbol_data")
    frame = frames[order.symbol]
    if ts not in frame.index:
        return _reject(base, "timestamp_not_in_data")
    if native_lifecycle:
        metadata = {
            **order.metadata,
            "depth_order_index": item.index,
            "depth_effective_timestamp": ts,
            "depth_status": "native_lifecycle",
            "depth_parent_index": parent_index,
            "depth_max_participation_rate": cfg.max_participation_rate,
        }
        if immediate_policy is not None:
            metadata["_native_immediate_depth"] = immediate_policy
        return _EvaluatedOrder(
            row={**base, "status": "native_lifecycle"},
            accepted_order=replace(order, timestamp=ts, metadata=metadata),
        )
    if _is_oco_exit(order) and cfg.activate_oco_after_entry_fill:
        parent_tag = order.metadata.get("parent_tag")
        if parent_tag and _parent_fill_key(order, parent_tag) not in state.filled_tags:
            return _reject(base, "parent_entry_not_filled")
    oco_group = oco_scope(order.symbol, order.metadata)
    if (oco_group and oco_group in state.canceled_oco_groups
            and (oco_group[0] == "declared" or _is_oco_exit(order))):
        row = {**base, "status": "canceled", "reject_reason": "oco_sibling_already_filled"}
        return _EvaluatedOrder(row=row, accepted_order=None)

    bar = frame.loc[ts]
    requested = Fraction(str(order.qty))
    quantity_limit = requested
    if order.reduce_only and cfg.cap_reduce_only_to_position:
        current = state.position.get(order.symbol, Fraction(0))
        if current * int(order.side.sign) >= 0:
            return _reject(base, "reduce_only_no_opposite_position")
        quantity_limit = min(requested, abs(current))

    participation_cap = None
    remaining = None
    used = state.participation_used.get(order.symbol, Fraction(0))
    if cfg.max_participation_rate is not None:
        volume = float(bar["volume"])
        if not np.isfinite(volume) or volume < 0.0:
            return _reject(base, "invalid_participation_volume")
        participation_cap = Fraction(str(volume)) * Fraction(str(cfg.max_participation_rate))
        remaining = max(Fraction(0), participation_cap - used)
    book_side = (order.symbol, order.side)
    levels = state.synthetic_books.get(book_side)
    depth_fill = _evaluate_depth_fill(order, bar, cfg, quantity_limit, remaining, levels)
    if not depth_fill.fillable:
        return _reject(base, depth_fill.reason)

    capacity = depth_fill.available_qty
    available = float(capacity)
    if not available:
        return _reject({**base, "available_qty": 0.0}, "no_queue_capacity")
    filled_qty = available
    submitted = Fraction(str(filled_qty))
    if submitted > capacity:
        filled_qty = nextafter(filled_qty, 0.)
        submitted = Fraction(str(filled_qty))
    if not submitted:
        return _reject({**base, "available_qty": 0.0}, "no_queue_capacity")
    if order.tif is TimeInForce.FOK and submitted < requested:
        return _reject({**base, "available_qty": available}, "fok_requires_full_quantity")
    if not cfg.allow_partial_fills and submitted < quantity_limit:
        return _reject({**base, "available_qty": available}, "insufficient_queue_capacity")
    if submitted < capacity and depth_fill.remaining_levels is not None:
        # Debit only the quantity that can cross the public float boundary.
        depth_fill = _evaluate_depth_fill(order, bar, cfg, submitted, remaining, levels)
    filled_notional = filled_qty * depth_fill.fill_price
    if not np.isfinite(filled_notional):
        return _reject(base, "nonfinite_fill_notional")

    status = "partial" if submitted < requested else "filled"
    metadata = {
        **order.metadata,
        "depth_order_index": item.index,
        "depth_original_qty": float(requested),
        "depth_effective_timestamp": ts,
        "depth_status": status,
        "depth_model": cfg.depth_model,
    }
    accepted_order = replace(order, timestamp=ts, qty=float(filled_qty), metadata=metadata)

    _commit_fill(state, accepted_order)
    if depth_fill.remaining_levels is not None:
        state.synthetic_books[book_side] = depth_fill.remaining_levels
    if participation_cap is not None:
        state.participation_used[order.symbol] = used + submitted
    if accepted_order.tag:
        state.filled_tags.add(_parent_fill_key(accepted_order, accepted_order.tag))
    if oco_group and _is_oco_exit(order) and cfg.cancel_oco_sibling_on_first_exit_fill:
        state.filled_oco_groups.add(oco_group)
        state.canceled_oco_groups.add(oco_group)

    row = {
        **base,
        "filled_qty": float(filled_qty),
        "fill_price": float(depth_fill.fill_price),
        "status": status,
        "reject_reason": "",
        "available_qty": float(available),
        "levels_consumed": int(depth_fill.levels_consumed),
        "participation_cap_qty": np.nan if participation_cap is None else float(participation_cap),
        "requested_notional": float(requested) * depth_fill.fill_price,
        "filled_notional": float(filled_notional),
    }
    return _EvaluatedOrder(row=row, accepted_order=accepted_order)


def _parent_fill_key(order: OrderIntent, tag: str) -> tuple:
    scope = oco_scope(order.symbol, order.metadata)
    return (scope if scope and scope[0] != "declared" else None, tag)


def _commit_fill(state: _State, order: OrderIntent) -> None:
    current = state.position.get(order.symbol, Fraction(0))
    sign = int(order.side.sign)
    delta = Fraction(str(order.qty)) * sign
    if order.reduce_only and current * sign < 0:
        delta = min(abs(delta), abs(current)) * sign
    state.position[order.symbol] = current + delta


def _fillability(order: OrderIntent, bar: pd.Series) -> tuple[bool, float, str]:
    if order.order_type is OrderType.MARKET:
        close = float(bar["close"])
        if not np.isfinite(close) or close <= 0.0:
            return False, np.nan, "invalid_market_close"
        return True, close, ""
    triggered = True
    if order.order_type in (OrderType.STOP_MARKET, OrderType.STOP_LIMIT):
        trigger = float(order.trigger_price)
        trigger_bound = float(bar["high"] if order.side is OrderSide.BUY else bar["low"])
        if not np.isfinite(trigger_bound) or trigger_bound <= 0.0:
            return False, np.nan, "invalid_stop_observation"
        triggered = trigger_bound >= trigger if order.side is OrderSide.BUY else trigger_bound <= trigger
        if order.order_type is OrderType.STOP_MARKET:
            return triggered, trigger, "" if triggered else "stop_not_triggered"
    if order.order_type in (OrderType.LIMIT, OrderType.STOP_LIMIT):
        price = float(order.price)
        touch_bound = float(bar["low"] if order.side is OrderSide.BUY else bar["high"])
        if not np.isfinite(touch_bound) or touch_bound <= 0.0:
            return False, np.nan, "invalid_limit_observation"
        touched = touch_bound <= price if order.side is OrderSide.BUY else touch_bound >= price
        ok = triggered and touched
        reason = "limit_not_touched" if order.order_type is OrderType.LIMIT else "stop_limit_not_triggered_or_touched"
        return ok, price, "" if ok else reason
    return False, np.nan, "unsupported_order_type"


def _evaluate_depth_fill(order, bar, cfg, quantity_limit, remaining, levels) -> _DepthFill:
    fillable, fill_price, reason = _fillability(order, bar)
    if not fillable:
        return _DepthFill(False, fill_price, reason, Fraction(0))
    available = quantity_limit if remaining is None else min(quantity_limit, remaining)
    if cfg.depth_model == "synthetic_book":
        close = float(bar["close"])
        if not np.isfinite(close) or close <= 0.0:
            return _DepthFill(False, np.nan, "invalid_close_for_synthetic_book", Fraction(0))
        if levels is None:
            levels = _synthetic_book_levels(order, close, cfg)
            if levels is None:
                return _DepthFill(False, np.nan, "invalid_synthetic_book_level", Fraction(0))
        return _synthetic_book_fill(order, levels, available, fill_price)

    if not np.isfinite(cfg.queue_ahead_qty):
        available = Fraction(0)
    elif remaining is not None:
        available = min(quantity_limit, max(Fraction(0), remaining - Fraction(str(cfg.queue_ahead_qty))))
    return _DepthFill(
        fillable=True,
        fill_price=float(fill_price),
        reason="",
        available_qty=available,
        levels_consumed=1,
    )


class ImmediateDepthBudget:
    """Capacity for one native submission bar, debited by committed fills."""

    def __init__(
        self, bar: pd.Series, config: NautilusExecutionDepthConfig, projected_seeds: Iterable[OrderIntent] = (),
    ):
        self.bar = bar
        self.config = config
        self.books: dict[OrderSide, _BookLevels] = {
            order.side: self._book_levels(order) for order in projected_seeds
        }
        self.used = Fraction(0)
        self.cap = None
        self.invalid_volume = False
        if config.max_participation_rate is not None:
            volume = float(bar["volume"])
            if np.isfinite(volume) and volume >= 0.:
                self.cap = Fraction(str(volume)) * Fraction(str(config.max_participation_rate))
            else:
                self.invalid_volume = True

    def _book_levels(self, order: OrderIntent) -> _BookLevels:
        levels = _synthetic_book_levels(order, float(self.bar["close"]), self.config)
        if levels is None:
            raise RuntimeError("native depth has no valid modeled book levels")
        return levels

    def authorize(self, order: OrderIntent, eligible: Decimal, increment: Decimal) -> tuple[Decimal, str]:
        if self.invalid_volume:
            return Decimal(0), "invalid_participation_volume"
        remaining = None if self.cap is None else self.cap - self.used
        fill = _evaluate_depth_fill(
            order, self.bar, self.config, Fraction(eligible), remaining, self.books.get(order.side),
        )
        if not fill.fillable:
            return Decimal(0), fill.reason
        quantity = (fill.available_qty // Fraction(increment)) * increment
        if order.tif is TimeInForce.FOK and quantity < eligible:
            return Decimal(0), "fok_requires_full_quantity"
        if not quantity:
            return Decimal(0), "no_queue_capacity"
        if not self.config.allow_partial_fills and quantity < eligible:
            return Decimal(0), "insufficient_queue_capacity"
        return quantity, ""

    def record_fill(self, order: OrderIntent, quantity: Decimal) -> None:
        executed = Fraction(quantity)
        if self.invalid_volume or (self.cap is not None and self.used + executed > self.cap):
            raise RuntimeError("actual native fill exceeded the modeled gross participation budget")
        if self.config.depth_model == "synthetic_book":
            levels = self.books.get(order.side)
            if levels is None:
                levels = self._book_levels(order)
            fill = _synthetic_book_fill(order, levels, executed, float(self.bar["close"]))
            if fill.available_qty != executed or fill.remaining_levels is None:
                raise RuntimeError("actual native fill exceeded the modeled synthetic book")
            self.books[order.side] = fill.remaining_levels
        self.used += executed


def _synthetic_book_fill(order, levels: _BookLevels, target_qty, executable_price) -> _DepthFill:
    if target_qty <= 0:
        return _DepthFill(True, executable_price, "", Fraction(0))

    limit = float(order.price) if order.order_type in (OrderType.LIMIT, OrderType.STOP_LIMIT) else None
    remaining_levels = list(levels)
    remaining = target_qty
    filled = Fraction(0)
    notional = 0.0
    consumed = 0
    for j, (price, level_qty) in enumerate(levels):
        if limit is not None and (price > limit if order.side is OrderSide.BUY else price < limit):
            break
        if level_qty <= 0:
            continue
        take = min(remaining, level_qty)
        if take <= 0:
            break
        remaining_levels[j] = (price, level_qty - take)
        filled += take
        notional += float(take) * float(price)
        remaining -= take
        consumed += 1
        if not remaining:
            break

    if not filled or not float(filled):
        return _DepthFill(True, executable_price, "", Fraction(0), levels_consumed=consumed)
    return _DepthFill(
        fillable=True,
        fill_price=notional / float(filled),
        reason="",
        available_qty=filled,
        levels_consumed=int(consumed),
        remaining_levels=tuple(remaining_levels),
    )


def _synthetic_book_levels(
    order: OrderIntent,
    reference_price: float,
    cfg: NautilusExecutionDepthConfig,
) -> Optional[_BookLevels]:
    half_spread = reference_price * float(cfg.synthetic_spread_bps) / 20_000.0
    spacing_bps = cfg.synthetic_level_spacing_bps
    if spacing_bps is None:
        spacing_bps = max(float(cfg.synthetic_spread_bps), 1.0)
    spacing = reference_price * float(spacing_bps) / 10_000.0

    if not all(np.isfinite(value) for value in (
        cfg.queue_ahead_qty, cfg.synthetic_depth_slope, cfg.synthetic_base_depth_qty or 0.,
        cfg.synthetic_base_depth_notional or 0.,
    )):
        return None
    if cfg.synthetic_base_depth_qty is not None:
        base_qty = Fraction(str(cfg.synthetic_base_depth_qty))
    elif cfg.synthetic_base_depth_notional is not None:
        base_qty = Fraction(str(cfg.synthetic_base_depth_notional)) / Fraction(str(reference_price))
    else:
        base_qty = Fraction(str(order.qty))

    remaining_queue = Fraction(str(cfg.queue_ahead_qty))
    slope = Fraction(str(cfg.synthetic_depth_slope))
    out: list[Tuple[float, Fraction]] = []
    for level in range(int(cfg.synthetic_levels)):
        if order.side is OrderSide.BUY:
            price = reference_price + half_spread + level * spacing
        else:
            price = reference_price - half_spread - level * spacing
        quantity = base_qty * (1 + slope * level)
        if quantity <= 0:
            continue
        if not np.isfinite(price) or price <= 0.0:
            return None
        queue_take = min(quantity, remaining_queue)
        remaining_queue -= queue_take
        out.append((float(price), quantity - queue_take))
    return tuple(out)


def _effective_timestamp(
    order: OrderIntent,
    frames: Dict[str, pd.DataFrame],
    cfg: NautilusExecutionDepthConfig,
) -> Optional[pd.Timestamp]:
    ts = _utc_timestamp(order.timestamp)
    if cfg.latency_bars == 0:
        return ts
    frame = frames.get(order.symbol)
    if frame is None or frame.empty:
        return None
    index = frame.index
    pos = index.searchsorted(ts)
    if pos >= len(index) or index[pos] != ts:
        return None
    target = pos + int(cfg.latency_bars)
    if target >= len(index):
        return None
    return pd.Timestamp(index[target])


def _native_immediate_depth(singles, groups, cfg) -> set[int]:
    # Once protection has a native submission clock, later immediate orders on
    # the symbol also need its actual position and shared capacity.
    first_by_symbol = {}
    for item in singles:
        order = item.order
        if (item.effective_timestamp is not None and is_bracket_exit(order.metadata)
                and order.tif in (TimeInForce.IOC, TimeInForce.FOK)):
            first_by_symbol.setdefault(order.symbol, item.effective_timestamp)
    for values in groups.values():
        for item in values:
            order = item.order
            first = first_by_symbol.get(order.symbol)
            if first is None:
                continue
            if (order.reduce_only and cfg.cap_reduce_only_to_position
                    and item.effective_timestamp is not None and item.effective_timestamp >= first):
                raise NotImplementedError("all-or-none reduce-only depth requires inventory independent of native immediate orders")
    return {
        item.index for item in singles
        if item.order.symbol in first_by_symbol and item.effective_timestamp is not None
        and item.effective_timestamp >= first_by_symbol[item.order.symbol]
        and (item.order.tif is not TimeInForce.GTC or item.order.order_type is OrderType.MARKET)
    }


_DEPTH_BINDING_FIELDS = (
    "depth_order_index", "depth_original_qty", "depth_status", "depth_parent_index",
    "depth_max_participation_rate", "_native_immediate_depth", "structured_type",
    "package_id", "package_type", "leg_role", "oco_group_id", "parent_tag", "target_units",
)


def _native_depth_admission_bindings(
    orders: Sequence[OrderIntent], frames: Dict[str, pd.DataFrame],
) -> dict[int, str]:
    """Identify each instrument's shared depth roster and its observed bars."""
    clocks: dict[str, set[pd.Timestamp]] = defaultdict(set)
    stamps = [_utc_timestamp(order.timestamp) for order in orders]
    for order, stamp in zip(orders, stamps, strict=True):
        if "_native_immediate_depth" in order.metadata:
            clocks[order.symbol].add(stamp)
    last_clock = {symbol: max(bars) for symbol, bars in clocks.items()}
    members: dict[str, list[int]] = defaultdict(list)
    for index, (order, stamp) in enumerate(zip(orders, stamps, strict=True)):
        symbol = order.symbol
        if symbol not in last_clock:
            continue
        may_rest = ((order.order_type is not OrderType.MARKET and order.tif is TimeInForce.GTC)
                    or order.order_type in (OrderType.STOP_MARKET, OrderType.STOP_LIMIT))
        if stamp in clocks[symbol] or (may_rest and stamp <= last_clock[symbol]):
            members[symbol].append(index)

    bindings = {}
    for symbol, indices in members.items():
        roster = []
        for index in indices:
            order = orders[index]
            if order.metadata.get("depth_order_index") is None:
                raise ValueError("orders sharing native depth capacity require a common package preflight")
            roster.append((
                stamps[index].value, order.side, order.order_type, order.tif, order.qty,
                order.price, order.trigger_price, order.reduce_only, order.order_id, order.tag,
                tuple(order.metadata.get(name) for name in _DEPTH_BINDING_FIELDS),
            ))
        bar_clocks = sorted(clocks[symbol])
        frame = frames[symbol]
        if not frame.index.is_unique or not all(stamp in frame.index for stamp in bar_clocks):
            raise ValueError("native depth binding requires a unique observed bar at every submission clock")
        bars = frame.loc[bar_clocks, ["open", "high", "low", "close", "volume"]].to_numpy(dtype=float)
        observations = [(stamp.value, tuple(float(value).hex() for value in bar))
                        for stamp, bar in zip(bar_clocks, bars, strict=True)]
        payload = json.dumps((symbol, roster, observations), sort_keys=True, separators=(",", ":"), default=str)
        binding = sha256(payload.encode()).hexdigest()
        bindings.update(dict.fromkeys(indices, binding))
    return bindings


def _bind_native_lifecycle(
    singles: Sequence[_PlannedOrder],
    planned: Sequence[_PlannedOrder],
    frames: Dict[str, pd.DataFrame],
    cfg: NautilusExecutionDepthConfig,
    immediate: set[int],
) -> Dict[int, Optional[int]]:
    """Admit native resting orders when preflight capacity cannot bind.

    This is a gross input bound. It uses every eligible request and can
    reject a workload even if many orders would expire without a fill.
    Prices and future touches never select or resize submitted orders.
    """
    first_by_symbol = {}
    delegated = set(immediate)
    singleton_indices = {item.index for item in singles}
    immediate_symbols = {item.order.symbol for item in singles if item.index in immediate}
    for item in planned:
        order = item.order
        frame = frames.get(order.symbol)
        standalone = item.index in singleton_indices
        if ((standalone or order.symbol in immediate_symbols)
                and order.tif is TimeInForce.GTC and order.order_type is not OrderType.MARKET
                and frame is not None and item.effective_timestamp in frame.index):
            first_by_symbol.setdefault(order.symbol, item.effective_timestamp)
            if standalone:
                delegated.add(item.index)
    if not delegated and not first_by_symbol:
        return {}
    if first_by_symbol and (cfg.depth_model != "ohlcv_volume_cap" or cfg.queue_ahead_qty != 0.0):
        raise NotImplementedError(
            "native resting orders require depth without a queue or synthetic book; "
            "use explicit NautilusCandleExecutionV2 vertex liquidity for modeled resting depth"
        )

    for item in planned:
        order = item.order
        first = first_by_symbol.get(order.symbol)
        if not (order.reduce_only and first is not None and item.effective_timestamp is not None
                and item.effective_timestamp >= first):
            continue
        if item.index not in singleton_indices:
            raise NotImplementedError("all-or-none reduce-only depth requires inventory independent of native resting orders")
        delegated.add(item.index)

    for symbol, first in first_by_symbol.items():
        frame = frames[symbol]
        if not frame.index.is_unique:
            raise ValueError("native resting depth requires a unique observed bar calendar")
        active = frame.index.searchsorted(first)
        ohlc = frame.iloc[active:][["open", "high", "low", "close"]].to_numpy(dtype=float)
        if not np.all(np.isfinite(ohlc) & (ohlc > 0.0)):
            raise ValueError("native resting depth requires positive finite observed OHLC")
        if cfg.max_participation_rate is None:
            continue
        scheduled = (
            (item.effective_timestamp, item.order.qty, item.order.tif)
            for item in planned if item.order.symbol == symbol
        )
        require_resting_participation(frame, scheduled, first, cfg.max_participation_rate, symbol)
    parents = {}
    for item in planned:
        order = item.order
        if order.tag:
            parents.setdefault(_native_parent_key(order, order.tag), []).append(item.index)
    bindings = {}
    for item in singles:
        if item.index not in delegated:
            continue
        order = item.order
        tag = order.metadata.get("parent_tag")
        parent = None
        if tag and cfg.activate_oco_after_entry_fill:
            matches = parents.get(_native_parent_key(order, tag), ())
            if len(matches) != 1 or matches[0] == item.index:
                raise ValueError("native resting depth requires a unique declared parent order")
            parent = matches[0]
        bindings[item.index] = parent
    return bindings


def _native_parent_key(order: OrderIntent, tag: str) -> tuple:
    scope = oco_scope(order.symbol, order.metadata)
    if scope and scope[0] in {"bracket_oco", "dca_grid"}:
        return scope, tag
    return order.symbol, _package_id(order), tag


def require_resting_participation(frame, scheduled, first, rate, symbol) -> None:
    """Prove a gross per-bar bound for immediate requests and live leaves."""
    error = (
        f"native resting depth can exceed the bar participation budget for {symbol}; "
        "use explicit NautilusCandleExecutionV2 vertex liquidity for modeled resting depth"
    )
    changes = {}
    for timestamp, qty, tif in scheduled:
        if timestamp not in frame.index:
            continue
        start = frame.index.get_loc(timestamp)
        lots = Fraction(str(qty))
        changes[start] = changes.get(start, 0) + lots
        if tif in (TimeInForce.IOC, TimeInForce.FOK):
            changes[start + 1] = changes.get(start + 1, 0) - lots
    active = frame.index.searchsorted(first)
    observed = frame["volume"].to_numpy(dtype=float)
    if not np.all(np.isfinite(observed[active:]) & (observed[active:] >= 0.)):
        raise NotImplementedError(error)
    fraction = Fraction(str(rate))
    required = Fraction()
    start = active
    # Live quantity is constant between scheduled changes. Compare against the
    # smallest observed volume in each interval on the declared decimal inputs.
    for end, delta in [*sorted(changes.items()), (len(frame), 0)]:
        if end > start and Fraction(str(observed[start:end].min())) * fraction < required:
            raise NotImplementedError(error)
        required += delta
        start = max(start, end)


def _normalize_data(data: Dict[str, pd.DataFrame]) -> Dict[str, pd.DataFrame]:
    out = {}
    for symbol, frame in data.items():
        df = frame.copy()
        if not isinstance(df.index, pd.DatetimeIndex):
            df.index = pd.to_datetime(df.index)
        df.index = df.index.tz_localize("UTC") if df.index.tz is None else df.index.tz_convert("UTC")
        rename = {col: str(col).lower() for col in df.columns}
        df = df.rename(columns=rename)
        if "close" not in df:
            raise ValueError(f"data for {symbol!r} must include close")
        for col in ("open", "high", "low", "volume"):
            if col not in df:
                df[col] = df["close"] if col != "volume" else 0.0
        out[symbol] = df[["open", "high", "low", "close", "volume"]].sort_index()
    return out


def _base_row(item: _PlannedOrder, cfg: NautilusExecutionDepthConfig) -> Dict:
    order = item.order
    return {
        "depth_order_index": item.index,
        "timestamp": _utc_timestamp(order.timestamp),
        "effective_timestamp": item.effective_timestamp,
        "symbol": order.symbol,
        "side": order.side.value if isinstance(order.side, OrderSide) else str(order.side),
        "order_type": order.order_type.value if isinstance(order.order_type, OrderType) else str(order.order_type),
        "qty": float(order.qty),
        "filled_qty": 0.0,
        "fill_price": np.nan,
        "status": "pending",
        "reject_reason": "",
        "package_id": _package_id(order),
        "package_type": _package_type(order),
        "leg_role": order.metadata.get("leg_role"),
        "oco_group_id": order.metadata.get("oco_group_id"),
        "latency_bars": int(cfg.latency_bars),
        "available_qty": np.nan,
        "depth_model": str(cfg.depth_model),
        "levels_consumed": 0,
        "spread_bps": float(cfg.synthetic_spread_bps) if cfg.depth_model == "synthetic_book" else np.nan,
        "queue_ahead_qty": float(cfg.queue_ahead_qty),
        "participation_cap_qty": np.nan,
        "requested_notional": np.nan,
        "filled_notional": 0.0,
    }


def _reject(base: Dict, reason: str) -> _EvaluatedOrder:
    return _EvaluatedOrder(row={**base, "status": "rejected", "reject_reason": reason}, accepted_order=None)


def _package_row(package_id: str, items: Sequence[_PlannedOrder], status: str, reason: str) -> Dict:
    first = items[0].order if items else None
    ts = _utc_timestamp(first.timestamp) if first is not None else pd.NaT
    return {
        "package_id": package_id,
        "package_type": _package_type(first) if first is not None else "",
        "timestamp": ts,
        "orders": int(len(items)),
        "status": status,
        "reason": reason,
    }


def _is_oco_exit(order: OrderIntent) -> bool:
    return order.metadata.get("leg_role") in {"take_profit", "stop_loss"} and bool(order.metadata.get("oco_group_id"))


def _package_id(order: Optional[OrderIntent]) -> str:
    if order is None:
        return ""
    return str(order.metadata.get("package_id") or order.metadata.get("basket_id") or order.metadata.get("arb_id") or "")


def _package_type(order: Optional[OrderIntent]) -> str:
    if order is None:
        return ""
    return str(order.metadata.get("package_type") or order.metadata.get("structured_type") or "")


def _utc_timestamp(value) -> pd.Timestamp:
    ts = pd.Timestamp(value)
    return ts.tz_localize("UTC") if ts.tz is None else ts.tz_convert("UTC")


def _empty_order_report() -> pd.DataFrame:
    return pd.DataFrame(columns=_ORDER_REPORT_COLUMNS)


def _empty_package_report() -> pd.DataFrame:
    return pd.DataFrame(columns=_PACKAGE_REPORT_COLUMNS)
