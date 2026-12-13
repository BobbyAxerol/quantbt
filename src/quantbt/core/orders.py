"""
quantbt.core.orders
-------------------
Order, fill, and trade records used by event-driven backends and result V2.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass, field
from enum import Enum
from math import isfinite
from typing import Dict, Optional, Sequence, Tuple

from .schema import LiquiditySide, OrderSide, OrderType, TimeInForce
from .fill_group_policy import ActualFillGroupV1
from .owned_protection import OwnedProtectionV2


class OrderAction(str, Enum):
    """Lifecycle command consumed by the native-event v2 compiler."""

    PLACE = "place"
    CANCEL = "cancel"
    REPLACE = "replace"
    AMEND = "amend"
    CANCEL_ALL = "cancel_all"


class OrderActivationPolicy(str, Enum):
    """When a placed child order becomes eligible for matching."""

    IMMEDIATE = "immediate"
    ON_PARENT_FIRST_FILL = "on_parent_first_fill"
    ON_PARENT_FULL_FILL = "on_parent_full_fill"


def _validate_venue_requirements(metadata) -> None:
    """Reject unsupported execution instructions even at recompile after metadata edits."""
    if not metadata:
        return
    for key in ("post_only", "working_im", "placement_reference", "mark_px"):
        if key in metadata and metadata[key] is not None and metadata[key] is not False:
            raise NotImplementedError(
                f"{key} cannot be enforced through candle order metadata. "
                "Use the typed venue adapter, order book or native account contract."
            )


def _require_positive_order_value(value: Optional[float], message: str) -> None:
    try:
        if value is not None and isfinite(value) and float(value) > 0.0:
            return
    except (OverflowError, TypeError):
        pass
    raise ValueError(f"{message} and finite")


def _validate_order_prices(
    order_type: Optional[OrderType], price: Optional[float], trigger_price: Optional[float], *, record: str,
) -> None:
    if order_type in (OrderType.LIMIT, OrderType.STOP_LIMIT):
        _require_positive_order_value(price, f"limit {record} require price > 0")
    elif price is not None:
        _require_positive_order_value(price, "price must be > 0")
    if order_type in (OrderType.STOP_MARKET, OrderType.STOP_LIMIT):
        _require_positive_order_value(trigger_price, f"stop {record} require trigger_price > 0")
    elif trigger_price is not None:
        _require_positive_order_value(trigger_price, "trigger_price must be > 0")


def _validate_command_values(
    action: OrderAction,
    order_type: Optional[OrderType],
    qty: Optional[float],
    price: Optional[float],
    trigger_price: Optional[float],
) -> None:
    if action in (OrderAction.PLACE, OrderAction.REPLACE):
        _require_positive_order_value(qty, f"{action.value} command requires qty > 0")
        _validate_order_prices(order_type, price, trigger_price, record="commands")
    elif action is OrderAction.AMEND:
        if qty is not None:
            _require_positive_order_value(qty, "amend qty must be > 0")
        _validate_order_prices(None, price, trigger_price, record="commands")


@dataclass(frozen=True)
class OrderIntent:
    timestamp: object
    symbol: str
    side: OrderSide
    order_type: OrderType
    qty: float
    price: Optional[float] = None
    trigger_price: Optional[float] = None
    tif: TimeInForce = TimeInForce.GTC
    reduce_only: bool = False
    order_id: Optional[str] = None
    tag: Optional[str] = None
    metadata: Dict = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.symbol:
            raise ValueError("symbol is required")
        self._validate_numeric_fields()

    def _validate_numeric_fields(self) -> None:
        _validate_venue_requirements(self.metadata)
        _require_positive_order_value(self.qty, "qty must be > 0")
        _validate_order_prices(self.order_type, self.price, self.trigger_price, record="orders")

    @property
    def signed_qty(self) -> float:
        return self.qty * self.side.sign


@dataclass(frozen=True)
class OrderCommand:
    """
    Canonical order-lifecycle command for native-event v2 and adapters.

    `OrderIntent` remains the backwards-compatible shorthand for an immediate
    PLACE command. Phase 30A only defines and compiles this contract; lifecycle
    matching is wired into a dedicated v2 engine phase.
    """

    timestamp: object
    action: OrderAction = OrderAction.PLACE
    symbol: Optional[str] = None
    side: Optional[OrderSide] = None
    order_type: Optional[OrderType] = None
    qty: Optional[float] = None
    price: Optional[float] = None
    trigger_price: Optional[float] = None
    tif: TimeInForce = TimeInForce.GTC
    reduce_only: bool = False
    order_id: Optional[str] = None
    target_order_id: Optional[str] = None
    parent_order_id: Optional[str] = None
    group_id: Optional[str] = None
    oco_group_id: Optional[str] = None
    activation_policy: OrderActivationPolicy = OrderActivationPolicy.IMMEDIATE
    expires_at: Optional[object] = None
    tag: Optional[str] = None
    metadata: Dict = field(default_factory=dict)
    tag_prefix: Optional[str] = None
    close_group_on_flat_fill: bool = False
    actual_fill_group: Optional["ActualFillGroupV1"] = None
    strategy_id: Optional[str] = None
    owned_protection: Optional[OwnedProtectionV2] = None
    portfolio_target: object = None
    venue_digest: Optional[str] = field(default=None, kw_only=True)

    def __post_init__(self) -> None:
        action = _normalize_order_action(self.action)
        object.__setattr__(self, "action", action)

        activation = _normalize_activation_policy(self.activation_policy)
        object.__setattr__(self, "activation_policy", activation)
        if self.strategy_id is not None and (not isinstance(self.strategy_id,str)
                or not self.strategy_id.strip() or self.strategy_id=='__account__'):
            raise ValueError('strategy_id must be a nonempty nonreserved string')
        from .fill_group_policy import validate_actual_fill_command
        validate_actual_fill_command(self)
        from .owned_protection import validate_owned_command
        validate_owned_command(self)
        from .portfolio_conditional import validate_target_command
        validate_target_command(self)

        if type(self.close_group_on_flat_fill) is not bool:
            raise TypeError('close_group_on_flat_fill must be bool')
        if self.close_group_on_flat_fill and (
            action not in (OrderAction.PLACE,OrderAction.REPLACE) or not self.reduce_only
            or not isinstance(self.group_id,str) or not self.group_id.strip()
        ):
            raise ValueError('close_group_on_flat_fill requires a reduce-only PLACE/REPLACE and group_id')

        if action in (OrderAction.PLACE, OrderAction.REPLACE):
            if not self.symbol:
                raise ValueError(f"{action.value} command requires symbol")
            if self.side is None:
                raise ValueError(f"{action.value} command requires side")
            if self.order_type is None:
                raise ValueError(f"{action.value} command requires order_type")
            if action is OrderAction.REPLACE and not self.target_order_id:
                raise ValueError("replace command requires target_order_id")
        elif action in (OrderAction.CANCEL, OrderAction.AMEND):
            if not self.target_order_id:
                raise ValueError(f"{action.value} command requires target_order_id")
        elif action is not OrderAction.CANCEL_ALL:
            raise NotImplementedError(f"unsupported order action={action!r}")
        self._validate_numeric_fields()

    def _validate_numeric_fields(self) -> None:
        _validate_venue_requirements(self.metadata)
        _validate_command_values(self.action, self.order_type, self.qty, self.price, self.trigger_price)

    @classmethod
    def from_intent(cls, intent: OrderIntent) -> "OrderCommand":
        return cls(
            timestamp=intent.timestamp,
            action=OrderAction.PLACE,
            symbol=intent.symbol,
            side=intent.side,
            order_type=intent.order_type,
            qty=float(intent.qty),
            price=intent.price,
            trigger_price=intent.trigger_price,
            tif=intent.tif,
            reduce_only=intent.reduce_only,
            order_id=intent.order_id,
            tag=intent.tag,
            metadata=dict(intent.metadata),
        )

    def to_intent(self) -> OrderIntent:
        from .venue_command import bound
        if bound(self):
            raise ValueError("venue command requires the original V4 lifecycle and binding")
        if (self.close_group_on_flat_fill or self.actual_fill_group is not None
                or self.strategy_id is not None or self.owned_protection is not None or self.portfolio_target is not None):
            raise ValueError('OrderIntent cannot represent close_group_on_flat_fill/actual_fill_group/strategy_id; retain OrderCommand')
        if self.action is not OrderAction.PLACE:
            raise ValueError("only place commands can be converted to OrderIntent")
        if self.symbol is None or self.side is None or self.order_type is None or self.qty is None:
            raise ValueError("place command is incomplete")
        return OrderIntent(
            timestamp=self.timestamp,
            symbol=self.symbol,
            side=self.side,
            order_type=self.order_type,
            qty=float(self.qty),
            price=self.price,
            trigger_price=self.trigger_price,
            tif=self.tif,
            reduce_only=self.reduce_only,
            order_id=self.order_id,
            tag=self.tag,
            metadata=dict(self.metadata),
        )

    @property
    def signed_qty(self) -> float:
        if self.side is None or self.qty is None:
            return 0.0
        return float(self.qty) * self.side.sign


@dataclass(frozen=True)
class BasketIntent:
    timestamp: object
    basket_id: str
    signal: float
    gross_notional: Optional[float] = None
    tag: Optional[str] = None
    metadata: Dict = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.basket_id:
            raise ValueError("basket_id is required")


@dataclass(frozen=True)
class Fill:
    timestamp: object
    symbol: str
    side: OrderSide
    qty: float
    price: float
    fee: float = 0.0
    liquidity: LiquiditySide = LiquiditySide.TAKER
    order_id: Optional[str] = None
    trade_id: Optional[str] = None
    metadata: Dict = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.symbol:
            raise ValueError("symbol is required")
        if self.qty <= 0.0:
            raise ValueError("qty must be > 0")
        if self.price <= 0.0:
            raise ValueError("price must be > 0")
        if self.fee < 0.0:
            raise ValueError("fee must be >= 0")

    @property
    def signed_qty(self) -> float:
        return self.qty * self.side.sign

    @property
    def notional(self) -> float:
        return self.qty * self.price


@dataclass(frozen=True)
class Trade:
    symbol: str
    qty: float
    side: OrderSide
    opened_at: object
    closed_at: object
    avg_entry: float
    avg_exit: float
    realized_pnl: float
    fees: float = 0.0
    trade_id: Optional[str] = None
    metadata: Dict = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.symbol:
            raise ValueError("symbol is required")
        if self.qty <= 0.0:
            raise ValueError("qty must be > 0")
        if self.avg_entry <= 0.0 or self.avg_exit <= 0.0:
            raise ValueError("avg_entry and avg_exit must be > 0")
        if self.fees < 0.0:
            raise ValueError("fees must be >= 0")


def _normalize_order_action(action: OrderAction | str) -> OrderAction:
    if isinstance(action, OrderAction):
        return action
    return OrderAction(str(action))


def _normalize_activation_policy(policy: OrderActivationPolicy | str) -> OrderActivationPolicy:
    if isinstance(policy, OrderActivationPolicy):
        return policy
    return OrderActivationPolicy(str(policy))


def _available_lifecycle_id(prefix: str, index: int, used: set[str]) -> str:
    identifier = f"{prefix}-{index}"
    while identifier in used:
        index += 1
        identifier = f"{prefix}-{index}"
    used.add(identifier)
    return identifier


def _intent_order_ids(orders: Sequence[OrderIntent], *, linked_metadata: bool) -> tuple[str, ...]:
    ids = [order.order_id or order.tag or f"order-{i}" for i, order in enumerate(orders)]
    explicit = [order.order_id for order in orders if order.order_id]
    if len(explicit) != len(set(explicit)):
        raise ValueError("duplicate explicit lifecycle order_id")
    used = set(ids)
    if linked_metadata:
        # A disambiguated ID must not acquire a child that declared a
        # different or absent parent.
        used.update(
            str(parent) for order in orders
            if (parent := order.metadata.get("parent_order_id")) is not None
        )
    counts = Counter(ids)
    for index, order in enumerate(orders):
        if not order.order_id and counts[ids[index]] > 1:
            ids[index] = _available_lifecycle_id("order", index, used)
    return tuple(ids)


def _intent_group_id(metadata: Dict):
    return metadata.get("group_id") or metadata.get("package_id") or metadata.get("arb_id")


def _intent_link_scope(order: OrderIntent) -> tuple:
    metadata = order.metadata
    return (order.symbol, metadata.get("execution_strategy_id_v1"), metadata.get("structured_type"),
            metadata.get("package_id"), _intent_group_id(metadata))


def _linked_oco_ids(orders: Sequence[OrderIntent], scopes: Sequence[tuple]) -> tuple[str | None, ...]:
    ids = []
    groups = defaultdict(set)
    for order, scope in zip(orders, scopes, strict=True):
        role = str(order.metadata.get("leg_role", "")).lower().strip()
        oco_id = order.metadata.get("oco_group_id") if order.reduce_only or role in {
            "take_profit", "stop_loss", "exit",
        } else None
        structured = scope if order.metadata.get("structured_type") in {"bracket_oco", "dca_grid"} else None
        ids.append((str(oco_id), structured) if oco_id else (None, None))
        if oco_id:
            groups[str(oco_id)].add(structured)
    scoped_ids = {}
    used = set(groups)
    result = []
    for index, (oco_id, scope) in enumerate(ids):
        if scope is not None and len(groups[oco_id]) > 1:
            key = (oco_id, scope)
            if key not in scoped_ids:
                scoped_ids[key] = _available_lifecycle_id("oco", index, used)
            oco_id = scoped_ids[key]
        result.append(oco_id)
    return tuple(result)


def order_intents_to_lifecycle_commands(
    orders: Sequence[OrderIntent],
    *,
    linked_metadata: bool = True,
) -> Tuple[OrderCommand, ...]:
    """
    Convert `OrderIntent` records into lifecycle-v2 `OrderCommand` records.

    Structured package builders already carry parent/OCO information in
    metadata. This helper lifts those fields into the explicit command contract
    while preserving all old order intent fields for compatibility.
    """
    order_ids = _intent_order_ids(orders, linked_metadata=linked_metadata)
    scopes = tuple(map(_intent_link_scope, orders)) if linked_metadata else ()
    oco_ids = _linked_oco_ids(orders, scopes) if linked_metadata else ()
    scoped_tags = defaultdict(list)
    if linked_metadata:
        for index, order in enumerate(orders):
            if order.tag:
                scoped_tags[(scopes[index], order.tag)].append(index)

    commands = []
    for index, order in enumerate(orders):
        metadata = dict(order.metadata)
        policy=metadata.get('actual_fill_group')
        if policy is not None:
            policy=ActualFillGroupV1.from_metadata(policy)
            metadata['actual_fill_group']=policy.to_metadata()
        order_id = order_ids[index]
        parent_id = None
        oco_group_id = None
        activation = OrderActivationPolicy.IMMEDIATE
        group_id = None
        if linked_metadata:
            group_id = _intent_group_id(metadata)
            oco_group_id = oco_ids[index]
            parent_id = metadata.get("parent_order_id")
            parent_tag = metadata.get("parent_tag")
            if parent_id is None and parent_tag is not None:
                matches = scoped_tags.get((scopes[index], parent_tag), ())
                if len(matches) != 1 or matches[0] == index:
                    raise ValueError(f"parent_tag {parent_tag!r} requires one parent in the order scope")
                parent_id = order_ids[matches[0]]
            if parent_id is not None:
                activation = OrderActivationPolicy.ON_PARENT_FIRST_FILL
        commands.append(
            OrderCommand(
                timestamp=order.timestamp,
                action=OrderAction.PLACE,
                symbol=order.symbol,
                side=order.side,
                order_type=order.order_type,
                qty=float(order.qty),
                price=order.price,
                trigger_price=order.trigger_price,
                tif=order.tif,
                reduce_only=order.reduce_only,
                order_id=order_id,
                parent_order_id=None if parent_id is None else str(parent_id),
                group_id=None if group_id is None else str(group_id),
                oco_group_id=oco_group_id,
                activation_policy=activation,
                tag=order.tag,
                metadata=metadata,
                close_group_on_flat_fill=metadata.get('close_group_on_flat_fill',False),
                actual_fill_group=policy,
                strategy_id=metadata.get('execution_strategy_id_v1'),
                owned_protection=(OwnedProtectionV2.from_metadata(metadata['owned_protection_v2'])
                                  if 'owned_protection_v2' in metadata else None),
            )
        )
    return tuple(commands)
