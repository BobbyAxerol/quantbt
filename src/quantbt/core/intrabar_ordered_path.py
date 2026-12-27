"""Reference-only single-position path geometry, with no fill/account replay."""
from dataclasses import dataclass
import math

from .equity_accumulation import post_equity
from .quantity_lattice import signed_grid_value
from .event_chronology import first_passage_fraction, risk_crossing_fraction
from .intrabar_primitives import _snap_protective_touch


@dataclass(frozen=True, slots=True)
class OrderedIntrabarBoundaryV1:
    equity: float
    reference: float
    reason: str | None
    limit_price: float | None
    funding: float
    ambiguous: bool
    funding_applied: bool = False
    residual: float = 0.0


def ordered_intrabar_boundary(*, equity, position, last_reference, open_price,
                             high, low, close, stop, target, contract_size,
                             maintenance_ratio, high_first, close_funding_rate=None,
                             improve_tp_gap=False, tick_size=0., qty_step=0., residual=0.):
    """Find the first exit, or return the post-settlement closing mark.

    The caller still owns actual execution price/fees/position mutations. A bar
    label is not an observed intrabar fill timestamp.
    """
    side = 1 if position > 0 else -1
    equity, residual = post_equity(equity, residual, signed_grid_value(position, open_price-last_reference, contract_size, qty_step))
    current = open_price
    funding = 0.
    stop_point = _snap_protective_touch(low if side > 0 else high, stop, tick_size)
    target_point = _snap_protective_touch(high if side > 0 else low, target, tick_size)
    stop_hit = math.isfinite(stop) and (stop_point <= stop if side > 0 else stop_point >= stop)
    tp_hit = math.isfinite(target) and (target_point >= target if side > 0 else target_point <= target)
    ambiguous = bool(stop_hit and tp_hit)
    points = (open_price, open_price, high, low, close) if high_first else (
        open_price, open_price, low, high, close)

    def risk(start, end):
        return risk_crossing_fraction(equity, [position], [start], [end], [start],
            [end], [contract_size], [maintenance_ratio], quantity_steps=[qty_step],
            residual=residual)

    for segment in range(4):
        end = points[segment+1]
        events = []
        for level, above, priority, reason in ((stop, side < 0, 1, "stop_loss"),
                                              (target, side > 0, 2, "take_profit")):
            if math.isfinite(level):
                crossed = _protection_crossing(current, end, level, above, tick_size)
                if crossed is not None:
                    events.append((crossed, priority, reason))
        event = min(events) if events else None
        # Evaluate maintenance at the actual first protective price. Two
        # independently interpolated fractions can reverse an exact tie.
        reference = end
        if event is not None:
            fraction, _, reason = event
            if fraction == 0.:
                reference = current
            elif fraction < 1.:
                reference = stop if reason == "stop_loss" else target
        crossed = risk(current, reference)
        if crossed is not None:
            if crossed < 1.:
                reference = current + (reference-current)*crossed
            equity, residual = post_equity(equity, residual, signed_grid_value(position, reference-current, contract_size, qty_step))
            return OrderedIntrabarBoundaryV1(equity, reference, "liquidation", None, funding, ambiguous, residual=residual)
        if event is not None and (segment != 3 or event[0] < 1.):
            equity, residual = post_equity(equity, residual, signed_grid_value(position, reference-current, contract_size, qty_step))
            limit = target if reason == "take_profit" else None
            if limit is not None and segment == 0 and improve_tp_gap:
                limit = max(open_price, target) if side > 0 else min(open_price, target)
            return OrderedIntrabarBoundaryV1(equity, reference, reason, limit, funding, ambiguous, residual=residual)
        equity, residual = post_equity(equity, residual, signed_grid_value(position, end-current, contract_size, qty_step))
        current = end
        if segment == 3:
            # Price-arrival risk precedes settlement; a credit cannot rescue it.
            if risk(current, current) is not None:
                return OrderedIntrabarBoundaryV1(equity, current, "liquidation", None, funding, ambiguous, residual=residual)
            if close_funding_rate is not None:
                funding = signed_grid_value(position, current, contract_size, qty_step)*close_funding_rate
                equity, residual = post_equity(equity, residual, -funding)
            if risk(current, current) is not None:
                return OrderedIntrabarBoundaryV1(equity, current, "liquidation", None, funding, ambiguous, close_funding_rate is not None, residual=residual)
            if event is not None:
                reason = event[2]
                return OrderedIntrabarBoundaryV1(equity, current, reason,
                    target if reason == "take_profit" else None, funding, ambiguous, close_funding_rate is not None, residual=residual)
    return OrderedIntrabarBoundaryV1(equity, current, None, None, funding, ambiguous, close_funding_rate is not None, residual=residual)


def _protection_crossing(start, end, level, above, tick_size):
    return first_passage_fraction(
        _snap_protective_touch(start, level, tick_size),
        _snap_protective_touch(end, level, tick_size),
        level,
        above,
    )
