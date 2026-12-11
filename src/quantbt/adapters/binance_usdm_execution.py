"""Pure Binance USD-M research mappings, not signed live REST requests."""

from __future__ import annotations

from dataclasses import dataclass
import re

from .venue_execution import (
    VenueAttachedExitV1,
    VenueExecutionContextV1,
    VenueOrderMappingV1,
    VenueOrderSpecV1,
    amount,
    mapping,
    validate_context,
    validate_order,
)


@dataclass(frozen=True, slots=True)
class BinanceUsdMExecutionAdapter:
    context: VenueExecutionContextV1

    def __post_init__(self):
        validate_context(self.context, "binance_usdm", "base")
        units = self.context.definition.units
        if units.multiplier != 1 or units.settlement_asset not in {"USDT", "USDC"}:
            raise NotImplementedError("Binance USD-M requires multiplier 1 and explicit USDT/USDC settlement")

    def translate(
        self,
        order: VenueOrderSpecV1,
        *,
        attached: tuple[VenueAttachedExitV1, ...] = (),
    ) -> VenueOrderMappingV1:
        validate_order(self.context, order)
        if type(attached) is not tuple or any(type(item) is not VenueAttachedExitV1 for item in attached):
            raise TypeError("attached exits must be an exact immutable typed tuple")
        if attached:
            raise NotImplementedError("Binance attached exits are not supported by this profile")
        if order.trigger_source == "index":
            raise NotImplementedError("Binance USD-M does not support index triggers in this profile")
        if order.client_id is not None and (
            type(order.client_id) is not str
            or re.fullmatch(r"[.A-Z:/a-z0-9_-]{1,36}", order.client_id) is None
        ):
            raise ValueError("Binance client_id must match ^[.A-Z:/a-z0-9_-]{1,36}$")

        conditional = order.kind not in {"market", "limit"}
        limit = order.limit_ticks is not None
        if not limit and order.tif != "gtc":
            raise NotImplementedError("market orders require default GTC in this profile")
        if order.tif == "gtd":
            expiry = order.expires_at_ns
            if expiry % 1_000_000_000:
                raise ValueError("Binance GTD expiry must be an exact whole second")
            if expiry <= self.context.decision_ns + 600 * 1_000_000_000:
                raise ValueError("Binance GTD expiry must be strictly more than 600 seconds after decision")
            if expiry // 1_000_000 >= 253402300799000:
                raise ValueError("Binance GTD expiry must be below 253402300799000 milliseconds")

        payload = {
            "symbol": self.context.venue_symbol,
            "side": "BUY" if order.side == 1 else "SELL",
            "type": {
                "market": "MARKET",
                "limit": "LIMIT",
                "stop_market": "STOP_MARKET",
                "stop_limit": "STOP",
                "take_profit_market": "TAKE_PROFIT_MARKET",
                "take_profit_limit": "TAKE_PROFIT",
            }[order.kind],
        }
        definition = self.context.definition
        if order.close_all:
            payload["closePosition"] = "true"
        else:
            payload["quantity"] = amount(definition.quantity_step, order.lots)
            if order.reduce_only:
                payload["reduceOnly"] = "true"
        if limit:
            payload["price"] = amount(definition.price_tick, order.limit_ticks)
            payload["timeInForce"] = "GTX" if order.post_only else order.tif.upper()
        if order.tif == "gtd":
            payload["goodTillDate"] = order.expires_at_ns // 1_000_000
        if conditional:
            payload["algoType"] = "CONDITIONAL"
            payload["triggerPrice"] = amount(definition.price_tick, order.trigger_ticks)
            payload["workingType"] = "MARK_PRICE" if order.trigger_source == "mark" else "CONTRACT_PRICE"
        if order.client_id is not None:
            payload["clientAlgoId" if conditional else "newClientOrderId"] = order.client_id
        route = "/fapi/v1/algoOrder" if conditional else "/fapi/v1/order"
        return mapping(self.context, order, route, payload)

    def amend(self, working, *, request_id, quantity_basis, quantity_lots, new_price_ticks=None):
        """Compile a LIMIT modify request with Binance's total quantity."""
        from .venue_order_effects import compile_venue_amendment

        return compile_venue_amendment(self.context, working, request_id=request_id,
            quantity_basis=quantity_basis, quantity_lots=quantity_lots, new_price_ticks=new_price_ticks)
