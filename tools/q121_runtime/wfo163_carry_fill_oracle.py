"""Cold independent P-CARRY reconciliation of actual fills, funding and NAV."""
from decimal import Decimal

import numpy as np

from .wfo163_account_bridge import Q, LOT, HOUR, count, net


def position_fill(lots, basis, quantity, price):
    """Linear lots and realized quote counts; never emits a financial operation."""
    after = lots+quantity
    if not lots or lots*quantity > 0:
        return after, (basis*abs(lots)+price*abs(quantity))/abs(after), 0
    closed = min(abs(lots), abs(quantity))
    realized = count(Decimal(closed)*LOT*(price-basis)*(1 if lots > 0 else -1))
    return after, Decimal(0) if not after else basis if lots*after > 0 else price, realized


def audit_actual_carry(result, request, facts):
    native, history, score = result.native, result.observation_history.buffers, result.score
    order = native.order_execution
    if (not order.reports_available or order.correction_count or request.operations
            or request.opening_positions or request.opening_reservations
            or request.opening_transfer_claims):
        raise ValueError("carry oracle requires original ordinary fills and declared opening cash only")
    codes = order.report_codes.reshape(-1, 2)[:, 0]
    ids, keys = order.report_ids.reshape(-1, 6), order.report_keys.reshape(-1, 2)
    times = order.report_times.reshape(-1, 3)
    fees = {}
    for identifier, currency, amount in zip(order.report_fee_report_ids,
            order.report_fee_currencies, order.report_fee_counts, strict=True):
        if int(currency) != 0 or int(identifier) in fees:
            raise AssertionError("carry fee lineage/currency differs")
        fees[int(identifier)] = int(amount)
    fills = []
    for row in np.flatnonzero(codes == 3):
        symbol, side, lots = int(keys[row, 0]), int(order.report_sides[row]), int(order.report_fill_delta_lots[row])
        if symbol not in (0, 1) or side not in (-1, 1) or lots <= 0:
            raise ValueError("unsupported actual fill in public carry oracle")
        price = Decimal(int(order.report_fill_price_ticks[row]))/100
        fee = count(lots*LOT*price*Decimal("0.0004"))
        if fees.pop(int(ids[row, 0]), 0) != fee:
            raise AssertionError("actual quote fee differs from independent decimal fee")
        fills.append((int(times[row, 0]), symbol, side*lots, price, fee))
    if fees or len(fills) != order.original_fill_count:
        raise AssertionError("unreconciled original fills/fees")
    traces = {int(row[0]): row for row in native.carry_trace.reshape(-1, 9)}
    entitlements, payments = {}, []
    for event in request.carry_bundle.events:
        if event.kind == "funding_entitlement":
            qty = sum(q for at, symbol, q, _p, _f in fills if symbol == 1 and at < event.economic_at)
            entitlements[event.event_id] = qty, Decimal(event.reference)
            if int(traces[event.event_id][5]) != qty:
                raise AssertionError("funding uses requested or post-boundary rather than actual prior lots")
        elif event.kind == "funding_payment":
            qty, price = entitlements[event.payload[0]]
            amount = count(-Decimal(qty)*LOT*price*Decimal(event.rate))
            if int(traces[event.event_id][6]) != amount:
                raise AssertionError("funding count differs from decimal half-even oracle")
            payments.append((event.available_at, amount))
    opening = sum(net(values) for account, currency, values in request.opening_balances
                  if account == 0 and currency == 0)
    if opening != 20_000*100_000_000 or any(currency != 0 for _a, currency, _v in request.opening_balances):
        raise ValueError("public carry oracle opening contract changed")
    spot = {at: Decimal(close) for at, _open, close in facts.spot}
    perp = {at: Decimal(close) for at, _open, close in facts.perpetual}
    quote, base, lots, basis, realized, fee_total = opening, 0, 0, Decimal(0), 0, 0
    cursor, max_error = 0, 0.
    for at, original in zip(score.end_times_ns, score.nav, strict=True):
        while cursor < len(fills) and fills[cursor][0] <= at:
            _t, symbol, quantity, price, fee = fills[cursor]
            quote -= fee
            fee_total += fee
            if symbol == 0:
                quote -= count(Decimal(quantity)*LOT*price)
                base += quantity*100_000
            else:
                lots, basis, pnl = position_fill(lots, basis, quantity, price)
                realized += pnl
                quote += pnl
            cursor += 1
        funding = sum(amount for clock, amount in payments if clock <= at)
        rows = np.flatnonzero((history["clocks"][:, 0] == at) & np.isin(history["kinds"], (4, 5)))
        i = int(rows[-1])
        low, high = map(int, history["wallet_offsets"][i:i+2])
        wallet = {tuple(map(int, k)): net(v) for k, v in zip(
            history["wallet_keys"][low:high], history["wallet_counts"][low:high], strict=True)}
        if wallet.get((0, 0), 0) != quote+funding or wallet.get((0, 1), 0) != base:
            raise AssertionError("daily native wallets differ from actual-fill/funding oracle")
        low, high = map(int, history["position_offsets"][i:i+2])
        if int(history["position_lots"][low:high].sum()) != lots:
            raise AssertionError("daily native position differs from actual fills")
        expected = float(Decimal(quote+funding)*Q + Decimal(base)*Q*spot[int(at)-HOUR]
                         + Decimal(lots)*LOT*(perp[int(at)-HOUR]-basis))
        max_error = max(max_error, abs(expected-float(original)))
        if abs(expected-float(original)) > 1e-8:
            raise AssertionError("daily native NAV differs from independent original-source oracle")
    if cursor != len(fills) or int(native.position_realized_counts.sum()) != realized:
        raise AssertionError("realized close PnL or terminal fills are unreconciled")
    return dict(status="PASS_BOUNDED_ACTUAL_FILL_ORACLE", original_fills=len(fills),
        daily_grids_checked=len(score.nav), funding_quote_count=sum(v for _t, v in payments),
        fees_quote_count=fee_total, realized_perp_quote_count=realized,
        terminal_spot_count=base, terminal_perp_lots=lots, terminal_basis=str(basis),
        maximum_daily_nav_abs_error=max_error, terminal_nav=float(score.nav[-1]),
        scope="PUBLIC_LINEAR_CARRY_NO_DEBT_TRANSFER_CORRECTION_OR_REQUESTED_FILL_SUBSTITUTION")
