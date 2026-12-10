"""Admission of fixed legacy package quantities on the native lot lattice."""

from collections import defaultdict
from collections.abc import Mapping
from decimal import Decimal, ROUND_DOWN

import numpy as np
import pandas as pd

from ...contracts._shared import ContractError
from ...core.arbitrage import PackageExecutionKind
from ...core.execution_depth import (
    ImmediateDepthBudget, NautilusExecutionDepthConfig, _native_depth_admission_bindings, require_resting_participation,
)
from ...core.orders import OrderIntent
from ...core.schema import OrderSide, OrderType, TimeInForce
from ...core.structured_orders import is_bracket_exit, oco_scope


def require_no_close_funding(data, *, use_funding, rate, route):
    if not use_funding:
        return
    frames = data.values() if isinstance(data, Mapping) else (data,)
    funding_columns = {"funding_rate", "funding", "funding_event_mask", "funding_event"}
    embedded = any(isinstance(frame, pd.DataFrame)
                   and funding_columns.intersection(str(column).lower() for column in frame.columns)
                   for frame in frames)
    if embedded or (rate is not None and not (np.isscalar(rate) and rate == 0.0)):
        raise ContractError(
            f"NAUTILUS_{route.upper()}_FUNDING_UNSUPPORTED", "funding_rate",
            f"the close-bar adapter has no {route} funding posting",
            action=f"Use a funding-capable {route} backend or set use_funding=False",
        )


def require_native_quantity_rules_for_explicit_orders(has_overrides):
    if has_overrides:
        raise ContractError(
            "NAUTILUS_EXPLICIT_QUANTITY_CONSTRAINTS_UNSUPPORTED", "quantity_constraints",
            "explicit Nautilus orders use the native instrument's quantity grid",
            action="Use a native-event backend for custom lot or minimum quantity and notional rules",
        )


def require_best_effort_arbitrage_policy(policy):
    if policy != PackageExecutionKind.BEST_EFFORT:
        raise ContractError(
            "NAUTILUS_PACKAGE_EXECUTION_UNSUPPORTED", "execution_policy.kind",
            "the bar adapter commits legs independently",
            action="Select best_effort for a leg-level check or use a native package backend",
        )


def projected_conditional_immediate(order: OrderIntent) -> bool:
    return (order.metadata.get("depth_status") in {"filled", "partial"}
            and order.order_type in (OrderType.STOP_MARKET, OrderType.STOP_LIMIT)
            and order.tif in (TimeInForce.IOC, TimeInForce.FOK))


def require_legacy_bracket_clock(orders) -> None:
    """Require an owned vertex clock when a bracket's entry can rest or trigger."""
    protection_groups = {
        oco_scope(order.symbol, order.metadata) for order in orders
        if is_bracket_exit(order.metadata)
    }
    protection_groups.discard(None)
    if protection_groups and any(
        order.metadata.get("leg_role") == "entry"
        and order.order_type is not OrderType.MARKET
        and oco_scope(order.symbol, order.metadata) in protection_groups
        for order in orders
    ):
        error = NotImplementedError(
            "NAUTILUS_BRACKET_REQUIRES_TYPED_CANDLE: bracket protection after a price-based entry "
            "requires NautilusCandleExecutionV1 or NautilusCandleExecutionV2 with an explicit path."
        )
        error.quantbt_preflight_refusal_v1 = {
            "native_owner_started": False,
            "contract": "legacy_nautilus_bar",
            "reason": "same_bar_bracket_clock_unavailable",
        }
        raise error


def bind_legacy_bracket_parents(orders) -> dict[int, int | None]:
    """Bind each legacy bracket exit to its entry in the submitted roster."""
    entries = {
        oco_scope(order.symbol, order.metadata): index for index, order in enumerate(orders)
        if order.metadata.get("structured_type") == "bracket_oco" and order.metadata.get("leg_role") == "entry"
    }
    parents = {}
    for index, order in enumerate(orders):
        if not is_bracket_exit(order.metadata):
            continue
        scope = oco_scope(order.symbol, order.metadata)
        tag = order.metadata.get("parent_tag")
        parent = entries.get(scope)
        if scope is None or not tag or (parent is None and "depth_order_index" not in order.metadata):
            raise ValueError("legacy Nautilus bracket protection requires its declared parent")
        if parent is not None:
            source = orders[parent]
            depth_parent = order.metadata.get("depth_parent_index")
            if source.tag != tag or (depth_parent is not None
                    and source.metadata.get("depth_order_index") != depth_parent):
                raise ValueError("legacy Nautilus bracket protection requires its declared parent")
            if source.side == order.side:
                raise ValueError("legacy Nautilus bracket exit must oppose its declared parent")
        # A depth projection can retain an exit when its entry was omitted
        # from the execution roster. Preserve the row for a refusal receipt.
        parents[index] = parent
    return parents


def prepare_package_quantities(orders, frames, instruments) -> tuple[Decimal, ...]:
    """Bind the quantities that will actually be submitted before starting the owner."""
    quantities = []
    resting = {}
    for order in orders:
        instrument = instruments[order.symbol]
        requested = Decimal(str(order.qty))
        status = order.metadata.get("depth_status")
        tif = order.tif
        if tif is TimeInForce.FOK and order.reduce_only and order.order_type not in (OrderType.MARKET, OrderType.LIMIT):
            raise NotImplementedError("legacy Nautilus reduce-only FOK requires MARKET or LIMIT at the submission clock")
        submitted = requested
        if ((status in {"filled", "partial"} or "_native_immediate_depth" in order.metadata)
                and tif is not TimeInForce.FOK):
            step = instrument.size_increment.as_decimal()
            submitted = (requested / step).to_integral_value(rounding=ROUND_DOWN) * step
            if not submitted:
                raise ValueError(f"Nautilus depth leaves less than one executable lot for {order.symbol}")
        native = instrument.make_qty(submitted).as_decimal()
        if tif is TimeInForce.FOK and native != requested:
            raise ValueError(f"Nautilus FOK requires an exact instrument lot quantity for {order.symbol}")
        quantities.append(native)

        rate = order.metadata.get("depth_max_participation_rate")
        if (status == "native_lifecycle" and rate is not None and tif is TimeInForce.GTC
                and order.order_type is not OrderType.MARKET):
            timestamp = pd.to_datetime(order.timestamp, utc=True)
            first, prior_rate = resting.get(order.symbol, (timestamp, rate))
            if prior_rate != rate:
                raise ValueError("native resting orders for one symbol require a common participation budget")
            resting[order.symbol] = min(first, timestamp), rate

    if resting:
        scheduled = defaultdict(list)
        for order, native in zip(orders, quantities, strict=True):
            if order.symbol in resting:
                scheduled[order.symbol].append((pd.to_datetime(order.timestamp, utc=True), native, order.tif))
        for symbol, (first, rate) in resting.items():
            require_resting_participation(frames[symbol], scheduled[symbol], first, rate, symbol)
    return tuple(quantities)


class NativeImmediateDepth:
    """Bind each deferred order and actual fill to one instrument and bar budget."""

    def __init__(self, orders: tuple[OrderIntent, ...], frames, instrument_ids):
        bindings = _native_depth_admission_bindings(orders, frames)
        if any(order.metadata.get("_native_depth_binding") != bindings.get(index)
               for index, order in enumerate(orders)):
            raise ValueError("native depth requires a common package preflight with the same roster and bars")
        self.orders = orders
        self.frames = frames
        self.symbols = {instrument: symbol for symbol, instrument in instrument_ids.items()}
        self.policies: dict[tuple[str, int], NautilusExecutionDepthConfig] = {}
        keys = [(instrument_ids[order.symbol], pd.to_datetime(order.timestamp, utc=True).value) for order in orders]
        for key, order in zip(keys, orders, strict=True):
            policy = order.metadata.get("_native_immediate_depth")
            if policy is None:
                continue
            config = NautilusExecutionDepthConfig(**policy)
            if self.policies.setdefault(key, config) != config:
                raise ValueError("orders at one native submission clock require the same depth policy")
        self.projected_seeds: dict[tuple[str, int], dict[OrderSide, OrderIntent]] = {}
        for key, order in zip(keys, orders, strict=True):
            policy = self.policies.get(key)
            if (policy is not None and policy.depth_model == "synthetic_book"
                    and order.metadata.get("depth_status") == "filled"):
                # Keep the initial book behind the admitted package even
                # when its first candidate is later denied by native risk.
                self.projected_seeds.setdefault(key, {}).setdefault(order.side, order)
        self.current: dict[str, tuple[int, ImmediateDepthBudget]] = {}

    def _budget(self, instrument_id: str, timestamp: int) -> ImmediateDepthBudget | None:
        policy = self.policies.get((instrument_id, timestamp))
        if policy is None:
            return None
        current = self.current.get(instrument_id)
        if current is not None and current[0] == timestamp:
            return current[1]
        bar = self.frames[self.symbols[instrument_id]].loc[pd.Timestamp(timestamp, tz="UTC")]
        seeds = self.projected_seeds.get((instrument_id, timestamp), {})
        budget = ImmediateDepthBudget(bar, policy, seeds.values())
        self.current[instrument_id] = timestamp, budget
        return budget

    def authorize(self, item: dict, timestamp: int, eligible: Decimal, increment: Decimal) -> tuple[Decimal, str]:
        budget = self._budget(item["instrument_id"], timestamp)
        if budget is None:
            raise RuntimeError("native immediate order is outside its declared depth clock")
        return budget.authorize(self.orders[item["package_order_index"]], eligible, increment)

    def record_fill(self, item: dict, timestamp: int, quantity: Decimal) -> None:
        order = self.orders[item["package_order_index"]]
        if item["depth_immediate"] and pd.to_datetime(order.timestamp, utc=True).value != timestamp:
            raise RuntimeError("native immediate order filled outside its declared depth clock")
        budget = self._budget(item["instrument_id"], timestamp)
        if budget is not None:
            budget.record_fill(order, quantity)
