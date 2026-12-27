"""Translate order amendments and reconcile their explicitly received effects."""
from dataclasses import dataclass

from ..contracts._shared import ContractError, canonical_json, require_digest, require_identifier, strict_json, timestamp_ns
from ..contracts.numeric import checked_count
from .venue_execution import VenueExecutionContextV1, amount, validate_context


def _normalize_clock(record):
    # Compare and store the same UTC-ns values, including for duplicate receipts.
    fields = ("economic_at_ns", "available_at_ns", "received_at_ns")
    for field in fields:
        object.__setattr__(record, field, timestamp_ns(getattr(record, field), field.removesuffix("_ns")))
    if not record.economic_at_ns <= record.available_at_ns <= record.received_at_ns:
        raise ValueError("venue effect clocks must satisfy economic <= available <= received")


@dataclass(frozen=True, slots=True, kw_only=True)
class VenueWorkingLimitV1:
    venue_symbol: str
    account_id: str
    venue_order_id: str
    definition_sha256: str
    revision: int
    filled_lots: int
    total_lots: int
    price_ticks: int
    side: int
    economic_at_ns: int
    available_at_ns: int
    received_at_ns: int
    reduce_only: bool = False

    def __post_init__(self):
        for name in ("venue_symbol", "account_id", "venue_order_id"):
            require_identifier(getattr(self, name), name)
        require_digest(self.definition_sha256)
        for name in ("revision", "filled_lots", "total_lots", "price_ticks", "side"):
            object.__setattr__(self, name, checked_count(getattr(self, name)))
        if (not 0 <= self.filled_lots < self.total_lots or self.price_ticks <= 0
                or self.revision < 0 or self.side not in (-1, 1) or type(self.reduce_only) is not bool):
            raise ValueError("a working limit needs remaining lots, a price and an exact revision")
        _normalize_clock(self)


@dataclass(frozen=True, slots=True)
class VenueAmendmentV1:
    context: VenueExecutionContextV1
    working: VenueWorkingLimitV1
    request_id: str
    requested_total: int
    limit_ticks: int
    route: str
    payload_json: str

    def __post_init__(self):
        # A reconstructed request must have the same semantics as its wire fields.
        try:
            payload = strict_json(self.payload_json)
            if not isinstance(payload, dict):
                raise ValueError("expected an object")
            fields = _amendment_fields(
                self.context, self.working, request_id=self.request_id,
                quantity_basis="total", quantity_lots=self.requested_total,
                new_price_ticks=self.limit_ticks if "newPx" in payload or "price" in payload else None,
                cancel_on_failure=payload.get("cxlOnFail", False),
            )
            if fields == (self.requested_total, checked_count(self.limit_ticks), self.route, self.payload_json):
                object.__setattr__(self, "requested_total", fields[0])
                object.__setattr__(self, "limit_ticks", fields[1])
                return
        except (ValueError, TypeError) as exc:
            raise ValueError("invalid venue amendment payload or binding") from exc
        raise ValueError("venue amendment differs from its typed request")

    @property
    def payload(self):
        return strict_json(self.payload_json)

    @property
    def method(self):
        return "POST" if self.context.profile.venue == "okx_swap" else "PUT"

    @property
    def requested_leaves_at_submit(self):
        return max(0, self.requested_total - self.working.filled_lots)


def compile_venue_amendment(context, working, *, request_id, quantity_basis,
                            quantity_lots, new_price_ticks=None, cancel_on_failure=False):
    """Compile one ordinary-limit wire request against a received working revision."""
    fields = _amendment_fields(
        context, working, request_id=request_id, quantity_basis=quantity_basis,
        quantity_lots=quantity_lots, new_price_ticks=new_price_ticks, cancel_on_failure=cancel_on_failure,
    )
    return VenueAmendmentV1(context, working, request_id, *fields)


def _amendment_fields(context, working, *, request_id, quantity_basis, quantity_lots,
                      new_price_ticks, cancel_on_failure):
    if type(context) is not VenueExecutionContextV1 or type(working) is not VenueWorkingLimitV1:
        raise TypeError("exact venue execution context and working limit required")
    venue = context.profile.venue
    validate_context(context, venue, "contracts" if venue == "okx_swap" else "base")
    if context.profile.policy is not None and context.profile.policy.scope.service != "ordinary":
        raise ValueError("amendment requires the ordinary-order policy")
    if (context.venue_symbol, context.account_id, context.definition.fingerprint) != (
            working.venue_symbol, working.account_id, working.definition_sha256):
        raise ContractError("ORDER_BINDING_MISMATCH", "working", "amend is for an exact account, instrument and definition")
    if working.received_at_ns > min(context.known_at_ns, context.decision_ns):
        raise ContractError("ORDER_REVISION_UNAVAILABLE", "working", "amend requires a received working revision")
    require_identifier(request_id, "request_id")
    if type(cancel_on_failure) is not bool or type(quantity_basis) is not str or quantity_basis not in ("total", "leaves"):
        raise ValueError("declare total or leaves and an exact boolean cancel policy")
    quantity = checked_count(quantity_lots)
    if quantity < 0:
        raise ValueError("amendment size cannot be negative")
    total = checked_count(quantity + working.filled_lots if quantity_basis == "leaves" else quantity)
    limit = working.price_ticks if new_price_ticks is None else checked_count(new_price_ticks)
    if total <= 0 or limit <= 0:
        raise ValueError("wire total and limit price must be positive")
    if total > working.filled_lots and total < context.minimum_lots:
        raise ValueError("amendment size is below the bound product minimum")
    quantity_text = amount(context.definition.quantity_step, total)
    price_text = amount(context.definition.price_tick, limit)
    if venue == "okx_swap":
        if not request_id.isascii() or not request_id.isalnum() or len(request_id) > 32:
            raise ValueError("OKX reqId requires at most 32 ASCII alphanumeric characters")
        route = "/api/v5/trade/amend-order"
        payload = dict(instId=context.venue_symbol, ordId=working.venue_order_id, reqId=request_id,
                       newSz=quantity_text, cxlOnFail=cancel_on_failure)
        if new_price_ticks is not None:
            payload["newPx"] = price_text
    else:
        if cancel_on_failure:
            raise ValueError("Binance amend has its own exchange cancellation rules")
        identifiers = (working.venue_order_id, request_id)
        if any(not value.isascii() or not value.isdecimal() or len(value) > 19 for value in identifiers):
            raise ValueError("Binance amendment requires int64 order and modification IDs")
        order_id, modify_id = (checked_count(int(value)) for value in identifiers)
        if min(order_id, modify_id) <= 0 or str(modify_id) != request_id:
            raise ValueError("Binance order and modification IDs must be positive and the modification ID canonical")
        route = "/fapi/v1/order"
        payload = dict(symbol=context.venue_symbol, orderId=order_id, modifyId=modify_id,
                       side="BUY" if working.side > 0 else "SELL", quantity=quantity_text, price=price_text)
        if working.reduce_only:
            payload["reduceOnly"] = "true"
    return total, limit, route, canonical_json(payload)


def modeled_amend_quantity(amendment, *, cumulative_at_effect):
    """Reference quantity effect when the venue has accepted the amendment."""
    if type(amendment) is not VenueAmendmentV1:
        raise TypeError("exact venue amendment required")
    filled = checked_count(cumulative_at_effect)
    before = amendment.working
    if not before.filled_lots <= filled < before.total_lots:
        raise ValueError("amend quantity effect requires a still-working exact order revision")
    if amendment.requested_total > filled:
        return "WORKING", filled, amendment.requested_total - filled
    return ("FILLED" if amendment.context.profile.venue == "okx_swap" else "CANCELED"), filled, 0


@dataclass(frozen=True, slots=True, kw_only=True)
class VenueOrderEffectV1:
    event_id: str
    request_id: str
    venue_symbol: str
    account_id: str
    venue_order_id: str
    revision: int
    state: str
    filled_lots: int
    working_lots: int
    economic_at_ns: int
    available_at_ns: int
    received_at_ns: int

    def __post_init__(self):
        for name in ("event_id", "request_id", "venue_symbol", "account_id", "venue_order_id"):
            require_identifier(getattr(self, name), name)
        for name in ("revision", "filled_lots", "working_lots"):
            count = checked_count(getattr(self, name))
            object.__setattr__(self, name, count)
            if count < 0:
                raise ValueError("effect revision and quantities must be nonnegative")
        if self.state not in ("REQUEST_ACCEPTED", "WORKING", "FILLED", "CANCELED", "REJECTED"):
            raise ValueError("unknown venue order effect")
        if self.state in ("FILLED", "CANCELED") and self.working_lots != 0:
            raise ValueError("terminal effect cannot retain a working quantity")
        if self.state == "WORKING" and self.working_lots == 0:
            raise ValueError("working effect must retain a positive working quantity")
        _normalize_clock(self)


def observed_amend_effect(amendment, effect, *, cutoff_ns):
    """Accept a received effect bound to a request, never a transport ACK."""
    if type(amendment) is not VenueAmendmentV1 or type(effect) is not VenueOrderEffectV1:
        raise TypeError("exact venue amendment and effect required")
    cutoff = timestamp_ns(cutoff_ns, "cutoff_ns")
    if effect.received_at_ns > cutoff:
        return None
    context, before = amendment.context, amendment.working
    if (effect.request_id, effect.account_id, effect.venue_symbol, effect.venue_order_id) != (
            amendment.request_id, before.account_id, before.venue_symbol, before.venue_order_id):
        raise ContractError("AMEND_EFFECT_MISMATCH", "effect", "effect identity differs from the bound amend request")
    if effect.economic_at_ns < context.decision_ns:
        raise ContractError("AMEND_EFFECT_CLOCK", "effect", "effect predates the request")
    if effect.state == "REQUEST_ACCEPTED":
        return None
    if effect.filled_lots < before.filled_lots or effect.revision < before.revision:
        raise ContractError("AMEND_EFFECT_REGRESSION", "effect", "received effect regressed cumulative quantity or revision")
    filled = int(effect.filled_lots)
    total_at_receipt = filled + int(effect.working_lots)
    old_total = int(before.total_lots)
    requested_total = amendment.requested_total
    # A racing fill may still use the old total. Only a newer effective
    # revision can authorize the additional lots of a requested increase.
    can_increase = effect.revision > before.revision and effect.state != "REJECTED"
    maximum = max(old_total, requested_total) if can_increase else old_total
    if total_at_receipt > maximum:
        raise ContractError("AMEND_EFFECT_QUANTITY", "effect", "effect exceeds the authorized total")
    if effect.state == "FILLED":
        # A racing fill can finish the old order before the amendment takes effect.
        filled_original = filled == old_total
        filled_amended = filled == requested_total and filled > before.filled_lots
        # OKX marks a shrink at or below cumulative fills as filled. Binance cancels it.
        okx_shrink = context.profile.venue == "okx_swap" and requested_total <= filled < old_total
        if not (filled_original or filled_amended or okx_shrink):
            raise ContractError("AMEND_EFFECT_QUANTITY", "effect", "filled effect cannot finish either order size")
    if effect.state == "WORKING" and (
        effect.revision == before.revision or total_at_receipt != requested_total
    ):
        raise ContractError("AMEND_EFFECT_QUANTITY", "effect", "working effect must bind its new total and revision")
    return effect


@dataclass(frozen=True, slots=True)
class ProtectionPairReadbackV1:
    """Cumulative protection effects ordered as the supplied TP and SL IDs."""

    state: str
    filled_lots: int
    remaining_lots: int
    effects: tuple[VenueOrderEffectV1 | None, VenueOrderEffectV1 | None]


def _terminal_leg(effect: VenueOrderEffectV1) -> bool:
    # A rejected edit may leave the previous revision live on the book.
    return effect.state in ("FILLED", "CANCELED", "REJECTED") and effect.working_lots == 0


def read_protection_pair_v1(effects, *, account_id, venue_symbol, order_ids, authorized_lots, cutoff_ns):
    """Project owned residual size and per-order working leaves at a received cutoff."""
    if not isinstance(order_ids, tuple) or len(order_ids) != 2 or len(set(order_ids)) != 2:
        raise ValueError("an exact TP and SL order ID must be declared")
    authorized_lots = checked_count(authorized_lots)
    if authorized_lots <= 0:
        raise ValueError("a protection pair requires positive authorized lots")
    cutoff = timestamp_ns(cutoff_ns, "cutoff_ns")
    known, identities = {}, {}
    for row in effects:
        if type(row) is not VenueOrderEffectV1:
            raise TypeError("exact order effects required")
        if row.received_at_ns > cutoff:
            continue
        if row.account_id != account_id or row.venue_symbol != venue_symbol or row.venue_order_id not in order_ids:
            raise ContractError("PROTECTION_EFFECT_MISMATCH", "effects", "unbound protection leg")
        previous = identities.setdefault(row.event_id, row)
        if previous != row:
            raise ContractError("PROTECTION_EFFECT_CONFLICT", "effects", "effect ID binds different rows")
    for row in sorted(identities.values(), key=lambda item: (item.economic_at_ns, item.revision, item.available_at_ns)):
        if row.state == "REQUEST_ACCEPTED":
            continue
        previous = known.get(row.venue_order_id)
        if previous is not None and (row.revision < previous.revision or row.filled_lots < previous.filled_lots):
            raise ContractError("PROTECTION_EFFECT_REGRESSION", "effects", "decreasing protection revision or cumulative fill")
        if previous is not None and row.economic_at_ns == previous.economic_at_ns and row.revision == previous.revision:
            raise ContractError("PROTECTION_EFFECT_ORDER", "effects", "same-clock effects need an explicit source revision")
        if previous is not None and _terminal_leg(previous) and (
            row.state != previous.state or row.filled_lots != previous.filled_lots or row.working_lots
        ):
            raise ContractError("PROTECTION_TERMINAL_REGRESSION", "effects", "terminal leg cannot change state or quantities")
        known[row.venue_order_id] = row
    filled = sum(int(row.filled_lots) for row in known.values())
    if filled > authorized_lots:
        raise ContractError("PROTECTION_OVERFILL", "effects", "paired cumulative fills exceed authorized position")
    terminal_count = sum(_terminal_leg(row) for row in known.values())
    if len(known) != 2:
        state = "AWAITING_EFFECT"
    elif terminal_count == 2:
        state = "TERMINAL"
    elif terminal_count:
        state = "AWAITING_SIBLING_EFFECT"
    else:
        state = "WORKING"
    return ProtectionPairReadbackV1(state, filled, authorized_lots - filled,
                                    (known.get(order_ids[0]), known.get(order_ids[1])))


def protection_pair_state(effects, *, account_id, venue_symbol, order_ids, authorized_lots, cutoff_ns):
    """Read the existing state-and-cumulative-fill projection."""
    readback = read_protection_pair_v1(effects, account_id=account_id, venue_symbol=venue_symbol,
                                      order_ids=order_ids, authorized_lots=authorized_lots, cutoff_ns=cutoff_ns)
    return readback.state, readback.filled_lots
