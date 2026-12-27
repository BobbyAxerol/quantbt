"""OKX linear SWAP net cross preflight on a sealed single-instrument view."""
from dataclasses import dataclass
from fractions import Fraction
from math import ceil

from ..contracts._shared import ContractError, require_identifier
from ..contracts.numeric import checked_count
from .venue_execution import VenueExecutionContextV1, VenueOrderSpecV1, validate_context, validate_order
from .venue_order_effects import VenueWorkingLimitV1
from .venue_conditional_placement import VenuePlacementReferenceV1


@dataclass(frozen=True, slots=True, kw_only=True)
class OKXNetMarginInputV1:
    snapshot_id: str
    mark: VenuePlacementReferenceV1
    position_lots: int
    equity_before_order_holds: str
    leverage: str
    positive_fee_rate: str
    cash_quantum: str
    working: tuple[VenueWorkingLimitV1, ...]

    def __post_init__(self):
        require_identifier(self.snapshot_id, "snapshot_id")
        checked_count(self.position_lots)
        if type(self.mark) is not VenuePlacementReferenceV1 or self.mark.source != "mark":
            raise TypeError("pending margin requires a typed mark price")
        if type(self.working) is not tuple or any(type(item) is not VenueWorkingLimitV1 for item in self.working):
            raise TypeError("working orders must be exact received limit rows")
        if len({item.venue_order_id for item in self.working}) != len(self.working):
            raise ValueError("each working order needs a distinct venue order ID")
        terms = (self.equity_before_order_holds, self.leverage, self.positive_fee_rate, self.cash_quantum)
        if any(type(value) is not str for value in terms):
            raise TypeError("use exact decimal strings for margin inputs")
        if Fraction(self.leverage) <= 0 or Fraction(self.cash_quantum) <= 0 or Fraction(self.positive_fee_rate) < 0:
            raise ValueError("invalid leverage, positive fee ceiling or cash grid")


@dataclass(frozen=True, slots=True)
class OKXNetMarginQuoteV1:
    snapshot_id: str
    cutoff_ns: int
    initial_margin: Fraction
    order_loss: Fraction
    order_fees: Fraction
    required_cash_counts: int
    passes: bool


def quote_okx_net_pending_margin(context, snapshot, candidate, *, earlier_limits=()):
    """Project net mode IM, order loss and an explicit positive fee reserve."""
    if type(context) is not VenueExecutionContextV1 or type(snapshot) is not OKXNetMarginInputV1:
        raise TypeError("exact OKX context and quote margin snapshot required")
    validate_context(context, "okx_swap", "contracts")
    definition = context.definition
    if definition.units.settlement_asset != "USDT" or definition.units.quote_asset != "USDT":
        raise ValueError("net pending margin is scoped to ordinary GTC limits on linear USDT SWAP")
    candidates = (*earlier_limits, candidate)
    for item in candidates:
        validate_order(context, item)
        if type(item) is not VenueOrderSpecV1 or item.kind != "limit" or item.tif != "gtc":
            raise ValueError("net pending margin is scoped to ordinary GTC limits on linear USDT SWAP")
    cutoff = min(context.decision_ns, context.known_at_ns)
    mark = snapshot.mark
    if (mark.venue_symbol != context.venue_symbol or mark.definition_sha256 != definition.fingerprint
            or mark.received_at_ns > cutoff or context.decision_ns - mark.economic_at_ns > mark.maximum_age_ns):
        raise ContractError("MARGIN_MARK_UNAVAILABLE", "mark", "bind a fresh instrument mark at the margin frontier")
    for row in snapshot.working:
        if (row.venue_symbol, row.account_id, row.definition_sha256) != (
                context.venue_symbol, context.account_id, definition.fingerprint) or row.received_at_ns > cutoff:
            raise ContractError("MARGIN_ORDER_UNAVAILABLE", "working", "each order must be known and instrument-bound")
    items = [(row.side, row.total_lots - row.filled_lots, row.price_ticks, row.reduce_only) for row in snapshot.working]
    items.extend((row.side, row.lots, row.limit_ticks, row.reduce_only) for row in candidates)
    positive_fee = Fraction(snapshot.positive_fee_rate)
    quote_per_lot_tick = (
        Fraction(str(definition.price_tick.amount(1))) * Fraction(str(definition.quantity_step.amount(1)))
        * Fraction(definition.units.multiplier)
    )
    position = snapshot.position_lots * mark.price_ticks * quote_per_lot_tick
    opening = {-1: Fraction(0), 1: Fraction(0)}
    loss = fees = Fraction(0)
    reducing = 0
    for side, lots, ticks, reduce_only in items:
        order_value = lots * ticks * quote_per_lot_tick
        if reduce_only:
            if side * snapshot.position_lots >= 0:
                raise ContractError("REDUCE_ONLY_SCOPE", "working", "reducing orders must own an opposite net position")
            reducing += lots
        else:
            opening[side] += order_value
        loss += max(0, side * (ticks - mark.price_ticks)) * lots * quote_per_lot_tick
        fees += order_value * positive_fee
    if reducing > abs(snapshot.position_lots):
        raise ContractError("REDUCE_ONLY_SCOPE", "working", "pending reductions exceed the net position")
    initial = max(position + opening[1], -position + opening[-1]) / Fraction(snapshot.leverage)
    quantum = Fraction(snapshot.cash_quantum)
    required = ceil((initial + loss + fees) / quantum)
    return OKXNetMarginQuoteV1(snapshot.snapshot_id, cutoff, initial, loss, fees, required,
                               required * quantum <= Fraction(snapshot.equity_before_order_holds))
