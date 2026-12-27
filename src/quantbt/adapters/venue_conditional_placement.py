"""Causal reference binding for a new venue conditional order."""
from dataclasses import dataclass

from ..contracts._shared import ContractError, require_digest, require_identifier, timestamp_ns
from ..contracts.numeric import checked_count


@dataclass(frozen=True, slots=True, kw_only=True)
class VenuePlacementReferenceV1:
    """One caller-supplied, instrument-bound price received before placement."""

    venue_symbol: str
    definition_sha256: str
    event_id: str
    source: str
    price_ticks: int
    economic_at_ns: int
    available_at_ns: int
    received_at_ns: int
    maximum_age_ns: int

    def __post_init__(self):
        require_identifier(self.venue_symbol, "venue_symbol")
        require_identifier(self.event_id, "event_id")
        object.__setattr__(self, "definition_sha256", require_digest(self.definition_sha256))
        if type(self.source) is not str or self.source not in ("last", "mark", "index"):
            raise ValueError("placement reference source must be last, mark, or index")
        ticks = checked_count(self.price_ticks)
        age = checked_count(self.maximum_age_ns)
        if ticks <= 0 or age < 0:
            raise ValueError("placement reference needs positive price ticks and nonnegative maximum age")
        object.__setattr__(self, "price_ticks", ticks)
        object.__setattr__(self, "maximum_age_ns", age)
        for name in ("economic_at_ns", "available_at_ns", "received_at_ns"):
            object.__setattr__(self, name, timestamp_ns(getattr(self, name), name))
        if not self.economic_at_ns <= self.available_at_ns <= self.received_at_ns:
            raise ValueError("placement reference clocks must satisfy economic <= available <= received")


# OKX API v5 error codes, keyed by source and (buy TP, buy SL, sell TP, sell SL).
_OKX_TRIGGER_CODES = {
    "last": (51277, 51278, 51279, 51280),
    "mark": (51300, 51302, 51303, 51304),
    "index": (51305, 51306, 51307, 51308),
}


def validate_okx_placement(context, order, reference, attached):
    """Check direction at new placement on the declared source and knowledge clock."""
    if type(reference) is not VenuePlacementReferenceV1:
        raise TypeError("exact VenuePlacementReferenceV1 required")
    if attached or order.trigger_ticks is None:
        raise ContractError("PLACEMENT_CHECK_UNSUPPORTED", "order", "expected an independent conditional")
    if (reference.venue_symbol != context.venue_symbol
            or reference.definition_sha256 != context.definition.fingerprint
            or reference.source != order.trigger_source):
        raise ContractError("PLACEMENT_REFERENCE_MISMATCH", "placement_reference",
                            "instrument, price grid and trigger source must match the order")
    context.definition.price_tick.amount(reference.price_ticks)
    cutoff = min(context.known_at_ns, context.decision_ns)
    if reference.received_at_ns > cutoff:
        raise ContractError("PLACEMENT_REFERENCE_UNAVAILABLE", "placement_reference",
                            "the trigger reference arrived after the placement knowledge cutoff")
    if context.decision_ns - reference.economic_at_ns > reference.maximum_age_ns:
        raise ContractError("PLACEMENT_REFERENCE_STALE", "placement_reference",
                            "the trigger reference expired before placement")
    distance = order.side * (order.trigger_ticks - reference.price_ticks)
    if distance == 0:
        raise ContractError("PLACEMENT_TRIGGER_AT_REFERENCE", "trigger_ticks",
                            "equality requires the venue placement verdict at the same clock")
    stop_loss = order.kind.startswith("stop_")
    if (distance < 0) == stop_loss:
        code_index = (2 if order.side == -1 else 0) + int(stop_loss)
        code = _OKX_TRIGGER_CODES[reference.source][code_index]
        raise ContractError(
            "TRIGGER_PRICE_ALREADY_CROSSED", "trigger_ticks",
            f"OKX conditional placement would violate the {reference.source} price direction (code {code})",
            details={"venue_code": code, "event_id": reference.event_id, "source": reference.source,
                     "reference_ticks": reference.price_ticks, "placement_ns": context.decision_ns},
        )
