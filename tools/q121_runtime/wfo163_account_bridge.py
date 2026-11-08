"""Independent read-only checks on original carry audit facts; never fills/orders."""
from decimal import Decimal, ROUND_HALF_EVEN

import numpy as np

Q = Decimal("0.00000001")
LOT = Decimal("0.001")
HOUR = 3_600_000_000_000


def net(fields):
    available, reserved, locked, principal, interest, receivable, payable = map(int, fields)
    return available+reserved+locked-principal-interest+receivable-payable


def count(value):
    return int((value/Q).to_integral_value(rounding=ROUND_HALF_EVEN))


def audit_bridge(result, request, facts):
    native, history, score = result.native, result.observation_history.buffers, result.score
    orders = native.order_execution
    if not orders.reports_available or orders.correction_count:
        raise ValueError("bridge requires original available audit reports, no corrections")
    if request.operations or request.opening_positions or request.opening_reservations:
        raise ValueError("bridge has no authority for undeclared opening operations")
    codes = orders.report_codes.reshape(-1, 2)[:, 0]
    ids, keys = orders.report_ids.reshape(-1, 6), orders.report_keys.reshape(-1, 2)
    times, sides = orders.report_times.reshape(-1, 3), orders.report_sides
    deltas, ticks = orders.report_fill_delta_lots, orders.report_fill_price_ticks
    filled = np.flatnonzero(codes == 3)
    fees = {}
    for identifier, currency, amount in zip(orders.report_fee_report_ids,
            orders.report_fee_currencies, orders.report_fee_counts, strict=True):
        if int(currency) != 0 or int(identifier) in fees:
            raise AssertionError("unexpected fee currency/duplicate charge in recipe")
        fees[int(identifier)] = int(amount)
    fills, trade_cash, base_count, fee_count = [], 0, 0, 0
    for row in filled:
        identifier, symbol, side = int(ids[row, 0]), int(keys[row, 0]), int(sides[row])
        lots, price = int(deltas[row]), Decimal(int(ticks[row]))/100
        if lots <= 0 or symbol not in (0, 1) or side not in (-1, 1):
            raise AssertionError("unsupported original fill")
        expected_fee = count(LOT*lots*price*Decimal("0.0004"))
        if fees.pop(identifier, 0) != expected_fee:
            raise AssertionError("quote fee differs from independent decimal expected value")
        fee_count += expected_fee
        if symbol == 0:
            trade_cash -= side*count(LOT*lots*price)
            base_count += side*lots*100_000
        fills.append((int(times[row, 0]), symbol, side*lots, price))
    if fees or len(fills) != orders.original_fill_count:
        raise AssertionError("fee/fill lineage mismatch")
    traces = {int(row[0]): row for row in native.carry_trace.reshape(-1, 9)}
    entitlements, funding_count = {}, 0
    for event in request.carry_bundle.events:
        if event.kind == "funding_entitlement":
            lots = sum(qty for at, symbol, qty, _price in fills
                       if symbol == 1 and at < event.economic_at)
            entitlements[event.event_id] = (lots, Decimal(event.reference))
            if int(traces[event.event_id][5]) != lots:
                raise AssertionError("entitlement is not actual pre-boundary filled lots")
        elif event.kind == "funding_payment":
            lots, reference = entitlements[event.payload[0]]
            expected = count(-Decimal(lots)*LOT*reference*Decimal(event.rate))
            if int(traces[event.event_id][6]) != expected:
                raise AssertionError("funding amount/rounding differs from independent oracle")
            funding_count += expected
    terminal = {tuple(map(int, key)): tuple(map(int, values)) for key, values in zip(
        native.balance_keys.reshape(-1, 2), native.balance_counts.reshape(-1, 7), strict=True)}
    if int(native.position_realized_counts.sum()):
        raise ValueError("initial real bridge does not certify realized-close basis arithmetic")
    quote_expected = 20_000*100_000_000+trade_cash-fee_count+funding_count
    if net(terminal[(0, 0)]) != quote_expected or net(terminal.get((0, 1), (0,)*7)) != base_count:
        raise AssertionError("fill/fee/funding cash bridge does not reconcile terminal wallets")
    positions = sum(qty for _at, symbol, qty, _price in fills if symbol == 1)
    if int(native.position_lots.sum()) != positions:
        raise AssertionError("actual filled hedge lots differ from terminal position")
    # This first-control oracle deliberately certifies only one opening hedge.
    hedge_fills = [row for row in fills if row[1] == 1]
    if len(hedge_fills) != 1 or float(native.position_basis[0]) != float(hedge_fills[0][3]):
        raise ValueError("initial real bridge needs one independently priced opening hedge")
    state = {tuple(key[:2]): list(key[2]) for key in request.opening_balances}
    posts = native.posting_metadata.reshape(-1, 7)
    amounts = native.posting_counts.reshape(-1, 2)
    cursor, maximum_error, grids = 0, 0., 0
    spot = {at: close for at, _open, close in facts.spot}
    perp = {at: close for at, _open, close in facts.perpetual}
    for at, original in zip(score.end_times_ns, score.nav, strict=True):
        while cursor < len(posts) and posts[cursor, 3] <= at:
            row, (before, after) = posts[cursor], amounts[cursor]
            key, bucket = (int(row[4]), int(row[5])), int(row[6])
            wallet = state.setdefault(key, [0]*7)
            if wallet[bucket] != int(before):
                raise AssertionError("posting before/after chain is broken")
            wallet[bucket] = int(after)
            cursor += 1
        matches = np.flatnonzero((history["clocks"][:, 0] == at)
            & np.isin(history["kinds"], (4, 5)))
        if not len(matches):
            raise AssertionError("daily original observation is absent")
        i = int(matches[-1])
        low, high = map(int, history["wallet_offsets"][i:i+2])
        actual = {tuple(map(int, key)): list(map(int, values)) for key, values in zip(
            history["wallet_keys"][low:high], history["wallet_counts"][low:high], strict=True)}
        if any(actual.get(key, [0]*7) != state.get(key, [0]*7) for key in actual.keys() | state.keys()):
            raise AssertionError("daily wallet snapshot differs from audit posting chain")
        cash = sum(float(Decimal(net(v))*Q)*
            (1. if key[1] == 0 else float(spot[int(at)-HOUR])) for key, v in state.items())
        low, high = map(int, history["position_offsets"][i:i+2])
        upl = sum(float(lots)*.001*(float(perp[int(at)-HOUR])-float(basis))
            for lots, basis in zip(history["position_lots"][low:high],
                                  history["position_basis"][low:high], strict=True))
        error = abs(cash+upl-float(original))
        maximum_error = max(maximum_error, error)
        if error > 1e-8:
            raise AssertionError("daily NAV differs from independent source-price wallet/position bridge")
        grids += 1
    if cursor != len(posts):
        raise AssertionError("unreconciled terminal postings")
    final_spot = float(Decimal(base_count)*Q*Decimal(spot[request.as_of-HOUR]))
    final_upl = positions*.001*(float(perp[request.as_of-HOUR])-float(hedge_fills[0][3]))
    return dict(status="PASS_BOUNDED_ORIGINAL_730D_CONTROL", daily_grids_checked=grids,
        original_fills=len(fills), quote_count=quote_expected, base_count=base_count,
        fees_quote_count=fee_count, funding_quote_count=funding_count,
        spot_trade_cash_count=trade_cash, terminal_spot_value=final_spot,
        terminal_perp_upl=final_upl, maximum_daily_nav_abs_error=maximum_error,
        posting_rows=len(posts), entitlement_rows=len(entitlements),
        oracle_scope="ACTUAL_FILLS_FEES_FUNDING_WALLETS_DAILY_NAV_NO_REALIZED_CLOSE",
        not_qualified="policy exit recovery, realized-close basis and whole-study economics")
