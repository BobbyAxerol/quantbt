"""Admission of fixed legacy package quantities on the native lot lattice."""

from collections import defaultdict
from decimal import Decimal, ROUND_DOWN

import pandas as pd

from ...core.execution_depth import require_resting_participation
from ...core.schema import OrderType, TimeInForce
from ...core.structured_orders import oco_scope


def require_legacy_bracket_clock(orders) -> None:
    """Require an owned vertex clock when a bracket's entry can rest or trigger."""
    protection_groups = {
        oco_scope(order.symbol, order.metadata) for order in orders
        if order.metadata.get("structured_type") == "bracket_oco"
        and order.metadata.get("leg_role") in {"take_profit", "stop_loss"}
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
        if (order.metadata.get("structured_type") != "bracket_oco"
                or order.metadata.get("leg_role") not in {"take_profit", "stop_loss"}):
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
        if status in {"filled", "partial"} and tif is not TimeInForce.FOK:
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
