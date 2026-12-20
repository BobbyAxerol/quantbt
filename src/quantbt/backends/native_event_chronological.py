"""Modeled chronological OHLC walker using the existing reactive account owner.

Routing and result contracts are separate. This walker owns no inventory,
cash, fees, orders or independent accounting calculations.
"""
from __future__ import annotations

import numpy as np

from ..core.equity_accumulation import post_equity, post_fill
from ..core.event_chronology import first_passage_fraction, mark_boundary, risk_crossing_fraction, simultaneous_sum
from ..core.quantity_lattice import below_grid_minimum, signed_grid_value
from ..core.event import (
    LIQ_INTRABAR, LIQ_AFTER_FUNDING, ORDER_STATUS_CANCELED, REJECT_FOK_INSUFFICIENT_QUANTITY,
    REJECT_INSUFFICIENT_MARGIN, REJECT_MIN_NOTIONAL_AT_FILL, REJECT_NONE,
)
from ..core.schema import OrderType, TimeInForce
from ..core.event_chronology_contract import ChronologicalOHLCV1, expiry_ns
from ..core.close_ingress import CloseIngressOHLCV1


def point_fill(order_type, side, price, trigger, armed, current, slippage):
    """Evaluate only the current point, never an already-consumed bar range."""
    if order_type in (OrderType.STOP_MARKET, OrderType.STOP_LIMIT) and not armed:
        armed = current >= trigger if side > 0 else current <= trigger
        if not armed:
            return False, 0.0, False, 0, 0
    slipped = current * (1.0 + side * slippage)
    if order_type in (OrderType.MARKET, OrderType.STOP_MARKET):
        return True, float(slipped), bool(armed), 0, 0
    touched = current <= price if side > 0 else current >= price
    execution = min(price, slipped) if side > 0 else max(price, slipped)
    return bool(touched), float(execution) if touched else 0.0, bool(armed), 0, 0


def chronological_margins(owner, changed=None, proposed=0.0):
    """Value the whole proposed book before rounding either margin total."""
    initial, maintenance = [], []
    for symbol, held in enumerate(owner.current_pos):
        qty = proposed if symbol == changed else held
        if qty == 0.0:
            continue
        value = signed_grid_value(abs(qty), owner._chronology_prices[symbol],
                                  owner.contract_sizes[symbol], owner.constraints.qty_step[symbol])
        initial.append(value / owner.leverages[symbol])
        maintenance.append(value * owner.maintenance_ratio)
    label = "chronological post-fill margin"
    return simultaneous_sum(initial, label), simultaneous_sum(maintenance, label)


def margin_allows_fill(owner, bar, symbol, delta, execution, fee, reduce_only):
    """Admit against post-fill equity and margin at the current valuation point."""
    current = owner.current_pos[symbol]
    point = owner._chronology_prices[symbol]
    multiplier = owner.contract_sizes[symbol]
    pnl = signed_grid_value(delta, point - execution, multiplier, owner.constraints.qty_step[symbol])
    projected_equity, _ = post_fill(owner.equity, owner._equity_residual, float(pnl), float(fee), True)
    if not np.isfinite(projected_equity):
        raise ValueError("chronological post-fill equity arithmetic overflow")
    reduction = current * delta < 0.0 and abs(delta) <= abs(current)
    if reduce_only and reduction:
        return bool(projected_equity >= 0.0)
    projected_initial, projected_maintenance = chronological_margins(owner, symbol, current + delta)
    return bool(projected_equity >= projected_initial
                and (reduction or projected_maintenance <= 0.0
                     or projected_equity > projected_maintenance))


def replacement_is_due(owner, command, symbol):
    """A dormant stop and a waiting child retain their ordinary lifecycle."""
    if command.tif is not TimeInForce.FOK:
        return False
    if command.order_type not in (OrderType.STOP_MARKET, OrderType.STOP_LIMIT):
        return True
    _, _, armed, _, _ = point_fill(
        command.order_type, command.side.sign, command.price, command.trigger_price,
        False, owner._chronology_prices[symbol], owner.slippage,
    )
    return armed


def replacement_expired_at_ingress(owner, bar, command):
    """A replacement must be live before it can release the working order."""
    if owner.chronology is None or command.expires_at is None:
        return False
    clock = (owner.chronology.opening_ns[bar] if owner._chronology_trace["phase"] == "OPEN"
             else owner.idx[bar].as_unit("ns").value)
    return expiry_ns(command.expires_at) <= clock


def replacement_reject_reason(owner, bar, command, symbol):
    """Preview a due FOK at its matching priority without touching the old order."""
    from .chronological_capacity import available, configured
    from .owned_protection import entry_can_fill
    from ..core.quantity_lattice import normalize_lot_quantity

    touched, execution, *_ = point_fill(
        command.order_type, command.side.sign, command.price, command.trigger_price,
        False, owner._chronology_prices[symbol], owner.slippage,
    )
    if not touched:
        return REJECT_FOK_INSUFFICIENT_QUANTITY
    if not entry_can_fill(owner, command):
        return 12  # owned protection is missing its eligible children
    eligible = min(float(command.qty), available(owner, symbol))
    if command.reduce_only:
        positions = owner.strategy_inventory
        entitled = (positions.quantity(command.strategy_id, symbol)
                    if positions is not None and positions.enabled else owner.current_pos[symbol])
        if entitled * command.side.sign >= 0.0:
            return REJECT_FOK_INSUFFICIENT_QUANTITY
        eligible = min(eligible, abs(entitled))
    step = float(owner.constraints.qty_step[symbol])
    requested = float(command.qty)
    if step > 0.0:
        eligible = normalize_lot_quantity(eligible, step)
        requested = normalize_lot_quantity(requested, step)
    if eligible <= 0.0 or eligible < requested:
        return REJECT_FOK_INSUFFICIENT_QUANTITY
    notional = signed_grid_value(eligible, execution, owner.contract_sizes[symbol], step)
    if not command.reduce_only:
        if configured(owner) and below_grid_minimum(eligible, step, 1., 1., owner.constraints.min_qty[symbol]):
            return 13  # modeled capacity is below the minimum lot quantity
        if below_grid_minimum(eligible, step, execution, owner.contract_sizes[symbol],
                              owner.constraints.min_notional[symbol]):
            return REJECT_MIN_NOTIONAL_AT_FILL
    fee = notional * owner.fee_rates[symbol]
    if not margin_allows_fill(owner, bar, symbol, eligible * command.side.sign, execution, fee, command.reduce_only):
        return REJECT_INSUFFICIENT_MARGIN
    if owner.strategy_inventory is not None:
        owner.strategy_inventory.check_capacity(command.strategy_id, symbol)
    return REJECT_NONE


def _order_crossings(owner, end):
    crossings = []
    for state in owner.pending:
        if not state.active or not owner._is_pending(state):
            continue
        from .chronological_capacity import can_cross
        if not can_cross(owner,state):continue
        command = state.command
        kind = command.order_type
        if kind is None or command.side is None:
            continue
        if kind in (OrderType.STOP_MARKET, OrderType.STOP_LIMIT) and not state.trigger_armed:
            threshold, above = state.working_trigger, command.side.sign > 0
        elif kind in (OrderType.LIMIT, OrderType.STOP_LIMIT):
            threshold, above = state.working_price, command.side.sign < 0
        else:
            crossings.append((0.0, state.symbol_col, None))
            continue
        fraction = first_passage_fraction(owner._chronology_prices[state.symbol_col],
            end[state.symbol_col], threshold, above)
        if fraction is not None:
            crossings.append((fraction, state.symbol_col, threshold))
    return crossings


def _constrain_touch(prices, start, end, crossings):
    """Resolve near ties before allowing another book to consume capital."""
    import math

    symbol = crossings[0][1]
    if all(s == symbol for _, s, _ in crossings):
        nearest = min if start[symbol] < end[symbol] else max
        prices[symbol] = nearest(p for _, _, p in crossings)
        return

    # Use the segment origin, even after a fill. An interpolated mark
    # rounded by one ULP must not break a later tie on the original path.
    from fractions import Fraction

    def passage(symbol, level):
        origin = Fraction(float(start[symbol]))
        return (Fraction(float(level)) - origin) / (Fraction(float(end[symbol])) - origin)

    times = {(s, p): passage(s, p) for _, s, p in crossings}
    first = min(times.values())

    # A price interpolated on another book may round onto a later limit.
    # Retain one representable step until that order's own contact.
    for _, symbol, level in crossings:
        if times[symbol, level] == first:
            prices[symbol] = level
        elif start[symbol] < end[symbol]:
            prices[symbol] = min(prices[symbol], math.nextafter(level, -math.inf))
        else:
            prices[symbol] = max(prices[symbol], math.nextafter(level, math.inf))


def _mark(owner, prices):
    result = mark_boundary(owner.equity, owner.current_pos, owner._chronology_prices,
        prices, prices, owner.contract_sizes, owner.leverages,
        [owner.maintenance_ratio] * owner.n_symbols, quantity_steps=owner.constraints.qty_step,
        residual=owner._equity_residual)
    owner.equity, owner._equity_residual = result.equity, result.residual
    owner._chronology_prices = np.array(prices, dtype=float, copy=True)
    owner.margin_dirty = True


def check_risk(owner, bar, reason):
    from .native_capacity_closeout import pending, advance
    if pending(owner):
        advance(owner, bar, reason)
        return bool(owner.liquidated)
    _, maintenance = owner._refresh_close_margin(bar)
    if np.any(owner.current_pos != 0.0) and owner.equity <= maintenance:
        owner._liquidate(bar, reason)
        for state in tuple(owner.pending):
            if owner._is_pending(state):
                owner._cancel_state(bar, state, "liquidate", ORDER_STATUS_CANCELED, state.command)
        return bool(owner.liquidated)
    return False


def _expire(owner, bar, clock):
    for state in tuple(owner.pending):
        if owner._is_pending(state) and state.command.expires_at is not None:
            if expiry_ns(state.command.expires_at) <= clock:
                owner._cancel_state(bar, state, "expire", ORDER_STATUS_CANCELED, state.command)


def _walk_segment(owner, bar, end, segment, closing):
    progress = 0.0
    origin = owner._chronology_prices
    while not owner.liquidated:
        from .native_capacity_closeout import pending
        if pending(owner):
            _mark(owner, end)
            owner._chronology_trace.update(phase="PATH", segment=segment, segment_fraction=1.)
            return
        start = owner._chronology_prices
        crossings = _order_crossings(owner, end)
        order_fraction = min((row[0] for row in crossings), default=None)
        risk_fraction = None
        if np.any(owner.current_pos != 0.0):
            risk_fraction = risk_crossing_fraction(owner.equity, owner.current_pos,
                start, end, start, end, owner.contract_sizes,
                [owner.maintenance_ratio] * owner.n_symbols, quantity_steps=owner.constraints.qty_step,
                residual=owner._equity_residual)
        candidates = [value for value in (order_fraction, risk_fraction) if value is not None]
        fraction = min(candidates) if candidates else 1.0
        prices = start + (end - start) * fraction
        if fraction == 1.0:
            prices = end
        elif fraction > 0.0 and order_fraction == fraction:
            _constrain_touch(prices, origin, end, crossings)
        _mark(owner, prices)
        progress += (1.0 - progress) * fraction
        owner._chronology_trace.update(phase="PATH", segment=segment, segment_fraction=float(progress))
        if risk_fraction is not None and risk_fraction == fraction:
            owner._liquidate(bar, LIQ_INTRABAR)
            for state in tuple(owner.pending):
                if owner._is_pending(state):
                    owner._cancel_state(bar, state, "liquidate", ORDER_STATUS_CANCELED, state.command)
            if pending(owner):
                _mark(owner, end)
                owner._chronology_trace.update(phase="PATH", segment=segment, segment_fraction=1.)
            return
        # Price-arrival maintenance also applies exactly at close. An account
        # already liquidated cannot be revived by a later funding credit.
        if fraction == 1.0 and closing:
            return
        before = (owner.fill_count, owner.event_count)
        if check_risk(owner, bar, LIQ_INTRABAR):
            return
        owner._match_orders(bar)
        if fraction == 1.0 or owner.liquidated:
            return
        if fraction == 0.0 and before == (owner.fill_count, owner.event_count):
            raise RuntimeError("chronological matching made no progress at a due crossing")


def _ingress_commands(owner,bar):
    """Apply one admitted batch at the selected frontier, on the same owner."""
    commands=owner.scheduled.pop(bar, ())
    from .native_capacity_closeout import latched
    targets=[] if latched(owner) else [c for c in commands if c.portfolio_target is not None]
    if targets:
        from .portfolio_target import supersede
        for command in targets:supersede(owner,bar,command)
        owner._match_orders(bar)
        if owner.liquidated:return ()
    replacements = []
    for command in commands:
        apply_ingress_command(owner, bar, command, replacements=replacements)
    return replacements


def apply_ingress_command(owner, bar, command, *, replacements=None, expected_target=None):
    owner._chronology_current_command = command
    owner._chronology_current_outcome = None
    try:
        accepted = owner._apply_command(bar, command, replacements=replacements, expected_target=expected_target)
        outcome = owner._chronology_current_outcome
        if outcome is None:
            if replacements and replacements[-1][1] is command:
                return None
            raise RuntimeError("chronological command has no explicit disposition")
        if owner.retain_terminal_orders:
            owner._chronology_command_outcomes.append((command, bar, *outcome))
        return accepted
    finally:
        owner._chronology_current_command = None


def process_bar(owner, bar):
    from .chronological_capacity import begin
    begin(owner,bar)
    if owner.liquidated or bar == 0:
        owner._record_bar(bar)
        return
    profile = owner.chronology
    close_ingress=isinstance(profile,CloseIngressOHLCV1)
    owner._chronology_trace = dict(chronology_profile='chronological-close-ingress-profile-v1' if close_ingress else "chronological-ohlc-profile-v1",
        execution_policy_fingerprint=owner._chronology_policy_fingerprint,
        timestamp_semantics="bar_close_label_with_modeled_phase", path=profile.path,
        phase="OPEN", segment=-1, segment_fraction=0.0,
        opening_timestamp_ns=int(profile.opening_ns[bar]),
        close_timestamp_ns=int(owner.idx[bar].as_unit("ns").value))
    _mark(owner, owner.opens_arr[bar])
    _expire(owner, bar, profile.opening_ns[bar])
    if not check_risk(owner, bar, LIQ_INTRABAR):
        replacements = () if close_ingress else _ingress_commands(owner, bar)
        if owner.liquidated:
            owner._compact_pending();owner._record_bar(bar);return
        _expire(owner, bar, profile.opening_ns[bar])
        owner._match_orders(bar, replacements=replacements)
        points = (owner.market_arrays.highs, owner.market_arrays.lows)
        if profile.path == "OLHC":
            points = points[::-1]
        for segment, values in enumerate((*points, owner.market_arrays.closes)):
            if owner.liquidated:
                break
            _walk_segment(owner, bar, values[bar], segment, closing=segment == 2)
    if not owner.liquidated:
        owner._chronology_trace.update(phase="CLOSE", segment=2, segment_fraction=1.0)
        _expire(owner, bar, owner.idx[bar].as_unit("ns").value)
        if owner.use_funding and owner.market_arrays.is_funding_bar[bar]:
            with np.errstate(over="ignore", invalid="ignore"):
                costs = np.array([
                    signed_grid_value(q, price, multiplier, step)
                    for q, price, multiplier, step in zip(
                        owner.current_pos, owner._chronology_prices, owner.contract_sizes,
                        owner.constraints.qty_step, strict=True)
                ]) * owner.market_arrays.funding[bar]
                cost = simultaneous_sum(costs, 'chronological funding')
            if not all(np.isfinite(value) for value in (cost, owner.equity - cost, owner.total_funding + cost)):
                raise ValueError("chronological funding arithmetic overflow")
            if getattr(owner,'strategy_inventory',None) is not None:
                for symbol,amount in enumerate(costs):
                    owner.strategy_inventory.funding(symbol=symbol,cost=float(amount))
            from .bar_outcome_binding import capture_python_funding
            capture_python_funding(owner, bar, costs, cost)
            owner.equity, owner._equity_residual = post_equity(owner.equity, owner._equity_residual, -cost)
            owner.total_funding += cost
            owner._chronology_account_event(bar, "funding_settlement", dict(amount=cost,
                entitlement_positions=tuple(map(float, owner.current_pos)),
                valuation_prices=tuple(map(float, owner._chronology_prices))))
            if owner.funding_path is not None:
                window = getattr(owner, "window", None)
                owner.funding_path[bar if window is None else window.local(bar)] += cost
        if not check_risk(owner, bar, LIQ_AFTER_FUNDING):
            replacements = ()
            if close_ingress:
                owner._match_orders(bar)
                if not owner.liquidated:
                    replacements = _ingress_commands(owner, bar)
                _expire(owner,bar,owner.idx[bar].as_unit('ns').value)
            if not owner.liquidated:
                owner._match_orders(bar, replacements=replacements)
    owner._compact_pending()
    owner._record_bar(bar)
