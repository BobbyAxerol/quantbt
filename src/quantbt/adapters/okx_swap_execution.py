"""Source-versioned OKX SWAP payloads, without account or matching ownership."""

from __future__ import annotations

from dataclasses import dataclass
import re

from .venue_conditional_placement import VenuePlacementReferenceV1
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
class OKXSwapExecutionAdapter:
    context: VenueExecutionContextV1

    def __post_init__(self):
        validate_context(self.context, "okx_swap", "contracts")
        units = self.context.definition.units
        if units.quote_asset not in {"USDT", "USDC"}:
            raise NotImplementedError("OKX SWAP requires explicit USDT/USDC quote settlement")
        if not self.context.venue_symbol.endswith("-SWAP"):
            raise NotImplementedError("OKX adapter requires a SWAP instrument suffix")
        suffix = "-" + units.quote_asset + "-SWAP"
        if (not self.context.venue_symbol.endswith(suffix)
                or len(self.context.venue_symbol) <= len(suffix)):
            raise ValueError("SWAP symbol must match the explicitly declared quote asset")

    def translate(
        self, order: VenueOrderSpecV1, *, attached: tuple[VenueAttachedExitV1, ...] = (),
        placement_reference: VenuePlacementReferenceV1 | None = None,
    ) -> VenueOrderMappingV1:
        validate_order(self.context, order)
        if (type(attached) is not tuple
                or any(type(child) is not VenueAttachedExitV1 for child in attached)):
            raise TypeError("attached exits must be an exact immutable typed tuple")
        if order.client_id is not None and (
            type(order.client_id) is not str
            or re.fullmatch(r"[A-Za-z0-9]{1,32}", order.client_id) is None
        ):
            raise ValueError("OKX client_id must be ASCII alphanumeric and at most 32 characters")
        if order.close_all:
            raise NotImplementedError("OKX Close-All is not supported by this source profile")
        if order.tif == "gtd":
            raise NotImplementedError("OKX GTD is not supported by this source profile")
        payload = {
            "instId": self.context.venue_symbol,
            "tdMode": "cross",
            "posSide": "net",
            "side": "buy" if order.side == 1 else "sell",
            "sz": amount(self.context.definition.quantity_step, order.lots),
            "reduceOnly": order.reduce_only,
        }
        if order.kind in {"market", "limit"}:
            if order.kind == "market" and order.tif != "gtc":
                raise NotImplementedError("OKX market orders require default GTC")
            payload["ordType"] = (
                "post_only" if order.post_only else
                order.tif if order.tif != "gtc" else order.kind
            )
            if order.limit_ticks is not None:
                payload["px"] = amount(self.context.definition.price_tick, order.limit_ticks)
            if order.client_id is not None:
                payload["clOrdId"] = order.client_id
            if attached:
                payload["attachAlgoOrds"] = self._attached_payload(order, attached)
            return mapping(self.context, order, "/api/v5/trade/order", payload, attached,
                           placement_reference=placement_reference)

        if attached:
            raise NotImplementedError("attached exits require an ordinary GTC market/limit parent")
        if order.tif != "gtc" or order.post_only:
            raise NotImplementedError("OKX independent conditionals require default GTC without post-only")
        prefix = "tp" if order.kind.startswith("take_profit_") else "sl"
        payload.update({
            "ordType": "conditional",
            prefix + "TriggerPx": amount(self.context.definition.price_tick, order.trigger_ticks),
            prefix + "TriggerPxType": order.trigger_source,
            prefix + "OrdPx": self._order_price(order.limit_ticks),
        })
        if order.client_id is not None:
            payload["algoClOrdId"] = order.client_id
        return mapping(self.context, order, "/api/v5/trade/order-algo", payload,
                       placement_reference=placement_reference)

    def amend(self, working, *, request_id, quantity_basis, quantity_lots,
              new_price_ticks=None, cancel_on_failure=False):
        """Compile one ordinary limit amendment against a received revision."""
        from .venue_order_effects import compile_venue_amendment

        return compile_venue_amendment(self.context, working, request_id=request_id,
            quantity_basis=quantity_basis, quantity_lots=quantity_lots, new_price_ticks=new_price_ticks,
            cancel_on_failure=cancel_on_failure)

    def limit_with_pending_margin(self, order, snapshot):
        """Bind ordinary placement to the supplied OKX net margin preflight."""
        from .okx_pending_margin import quote_okx_net_pending_margin
        from ..contracts._shared import ContractError

        reserve = quote_okx_net_pending_margin(self.context, snapshot, order)
        if not reserve.passes:
            raise ContractError("INSUFFICIENT_PENDING_MARGIN", "quantity",
                "position, working limit orders and candidate exceed modeled quote equity",
                details={"snapshot_id": reserve.snapshot_id, "required_cash_counts": reserve.required_cash_counts})
        return self.translate(order), reserve

    def limit_batch_with_pending_margin(self, orders, snapshot):
        """Reserve provisional holds in the caller's published batch order."""
        from .okx_pending_margin import quote_okx_net_pending_margin

        if type(orders) is not tuple or not 1 <= len(orders) <= 20:
            raise ValueError("declare one to twenty ordinary limits in deterministic batch order")
        identifiers = [row.client_id for row in orders if type(row) is VenueOrderSpecV1]
        if any(not value for value in identifiers) or len(set(identifiers)) != len(orders):
            raise ValueError("every proposed limit requires a distinct client ID")
        accepted, results = [], []
        for order in orders:
            reserve = quote_okx_net_pending_margin(self.context, snapshot, order, earlier_limits=accepted)
            mapping = None
            if reserve.passes:
                mapping = self.translate(order)
                accepted.append(order)
            results.append((mapping, reserve))
        return tuple(results)

    def _order_price(self, ticks):
        return "-1" if ticks is None or ticks == -1 else amount(self.context.definition.price_tick, ticks)

    def _attached_payload(self, order, attached):
        if order.tif != "gtc" or order.reduce_only or order.post_only:
            raise NotImplementedError("attached exits require a GTC parent without reduce-only/post-only")
        tps = tuple(child for child in attached if child.kind == "tp")
        sls = tuple(child for child in attached if child.kind == "sl")
        if len(tps) > 10 or len(sls) > 1:
            raise ValueError("OKX attached exits allow at most 10 TP and 1 SL")
        if len(tps) == 1 and tps[0].lots is not None:
            raise ValueError("a single attached TP has no independent lots")
        if len(tps) >= 2:
            if any(child.lots is None for child in tps):
                raise ValueError("every split TP requires explicit lots")
            if sum(child.lots for child in tps) != order.lots:
                raise ValueError("split TP lots must equal parent lots; no runner or oversubscription")
            if len({child.tp_kind for child in tps}) != 1:
                raise ValueError("split TP records must use the same tp_kind")
            if len({child.trigger_source for child in tps}) != 1:
                raise ValueError("split TP records must use the same trigger source")
            levels = tuple(
                child.trigger_ticks if child.tp_kind == "condition" else child.order_ticks
                for child in tps
            )
            if len(set(levels)) != len(levels):
                raise ValueError("split TP records require distinct applicable prices")

        records = []
        for child in attached:
            prefix = "tp" if child.kind == "tp" else "sl"
            record = {prefix + "OrdPx": self._order_price(child.order_ticks)}
            if child.kind == "tp":
                record["tpOrdKind"] = child.tp_kind
            if child.trigger_ticks is not None:
                record[prefix + "TriggerPx"] = amount(
                    self.context.definition.price_tick, child.trigger_ticks,
                )
                record[prefix + "TriggerPxType"] = child.trigger_source
            if child.lots is not None:
                if child.lots < self.context.minimum_lots:
                    raise ValueError("split TP is below the explicitly declared minimum_lots")
                record["sz"] = amount(self.context.definition.quantity_step, child.lots)
            records.append(record)
        return records
