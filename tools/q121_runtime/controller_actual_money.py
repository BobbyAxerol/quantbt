"""Independent report/fee/position/posting joins for the eleven fixed controls."""
from decimal import Decimal, ROUND_HALF_EVEN
from math import isclose

from .controller_controls_oracle import _array, GOLDENS, audit_money


def _need(condition, reason):
    if not condition:
        raise ValueError("fixed execution accounting: " + reason)


def audit(name, native):
    """No replay: reconcile retained actual executions on the fixed lot/tick grid."""
    money = audit_money(name, native)
    order = native.order_execution
    _need(order.reports_available and not order.correction_count, "full uncorrected audit required")
    ids = _array(order.report_ids, 6, "u")
    keys = _array(order.report_keys, 2, "u")
    times = _array(order.report_times, 3, "i")
    codes = _array(order.report_codes, 2, "u")
    lots = _array(order.report_fill_delta_lots, 1, "i")
    prices = _array(order.report_fill_price_ticks, 1, "i")
    sides = _array(order.report_sides, 1, "i")
    idmask, keymask = _array(order.report_ids_valid, 6, "b"), _array(order.report_keys_valid, 2, "b")
    pricemask = _array(order.report_fill_price_valid, 1, "b")
    sidemask, codemask = _array(order.report_sides_valid, 1, "b"), _array(order.report_codes_valid, 2, "b")
    _need(all(len(a) == order.report_count for a in (ids, keys, times, codes, lots, prices, sides,
        idmask, keymask, pricemask, sidemask, codemask)), "complete report alignment")
    _need(len({int(i[0]) for i in ids}) == len(ids), "unique report IDs")
    fills = {}
    for index, row in enumerate(ids):
        _need(bool(idmask[index, 0]), "report ID mask")
        if codes[index, 0] != 3:
            _need(lots[index, 0] == 0, "non-fill carries a fill delta")
            continue
        _need(idmask[index, 1] and keymask[index].all() and pricemask[index, 0]
              and sidemask[index, 0] and codemask[index, 0], "fill identity/price masks")
        _need(tuple(map(int, keys[index])) == (2, 0), "TA symbol/account ownership")
        _need(tuple(map(int, times[index])) == (int(times[index, 0]),)*3,
              "fixed zero-latency fill clocks")
        rid, oid = map(int, row[:2])
        fills[rid] = dict(order=oid, at=int(times[index, 0]), lots=int(lots[index, 0]),
                          side=int(sides[index, 0]), ticks=int(prices[index, 0]))
    controller = [r for r in native.bar_controller["audit"] if r["status"] == "IOC_COMMITTED"]
    _need(len(controller) == len(fills) == order.original_fill_count, "actual fill population")
    ordered, used = [], set()
    for row in controller:
        matching = [(rid, r) for rid,r in fills.items() if r["order"] == row["order_id"]
                    and r["at"] == row["committed_at"]]
        _need(len(matching) == 1 and matching[0][0] not in used, "unique controller/report join")
        rid, fill = matching[0]
        used.add(rid)
        expected_ticks = row["stop_ticks"] if row["reason"] == "STOP" else 10000
        _need(fill["lots"] == row["actual_fill_lots"] > 0 and fill["ticks"] == expected_ticks,
              "actual controller/report quantity and execution price")
        _need(fill["side"] == (1 if row["reason"] == "ENTRY" else -1), "actual fill side")
        ordered.append((rid, fill))
    fee_ids = _array(order.report_fee_report_ids, 1, "u")
    fee_currencies, fee_counts = _array(order.report_fee_currencies, 1, "u"), _array(order.report_fee_counts, 1, "i")
    _need(len(fee_ids) == len(fee_currencies) == len(fee_counts), "fee alignment")
    paid = {rid:0 for rid in fills}
    for ident, currency, count in zip(fee_ids, fee_currencies, fee_counts, strict=True):
        rid = int(ident[0])
        _need(rid in fills and int(currency[0]) == 2, "fee report ID and USD currency join")
        paid[rid] += int(count[0])
    for rid, fill in ordered:
        fee = int((Decimal(fill["ticks"])*fill["lots"]*Decimal("0.4")).quantize(
            Decimal(1), rounding=ROUND_HALF_EVEN))
        _need(paid[rid] == fee, "literal per-fill fee on declared grid")
    _need(sum(paid.values()) == GOLDENS[name].fees_count, "whole posted fee total")
    pkeys = _array(native.position_posting_keys, 6, "i")
    plots, pbasis = _array(native.position_posting_lots, 2, "i"), _array(native.position_posting_basis, 2, "f")
    _need(len(pkeys) == len(plots) == len(pbasis) == len(ordered), "complete position posting population")
    metadata, changes = _array(native.posting_metadata, 7, "i"), _array(native.posting_counts, 2, "i")
    before_lots, before_basis, realized = 0, Decimal(0), 0
    for (rid, fill), key, position, basis in zip(ordered, pkeys, plots, pbasis, strict=True):
        operation, _source, economic, available, account, instrument = map(int, key)
        _need((economic, available, account, instrument) == (fill["at"], fill["at"], 0, 1),
              "position posting clock/owner join")
        delta = fill["side"]*fill["lots"]
        after_lots = before_lots+delta
        price = Decimal(fill["ticks"])*Decimal("0.01")
        gain = (0 if delta > 0 else int((price-before_basis)*(-delta)*Decimal("0.001")*100_000_000))
        after_basis = (price if delta > 0 else before_basis) if after_lots else Decimal(0)
        _need(tuple(map(int, position)) == (before_lots, after_lots), "actual position lot chain")
        _need(isclose(float(basis[0]), float(before_basis), abs_tol=1e-12, rel_tol=0)
              and isclose(float(basis[1]), float(after_basis), abs_tol=1e-12, rel_tol=0),
              "actual average-entry basis chain")
        rows = [(m, c) for m,c in zip(metadata, changes, strict=True) if int(m[0]) == operation]
        _need(rows and all(int(m[1]) == _source and tuple(map(int, m[2:]))
                          == (economic, available, 0, 2, 0) for m,c in rows),
              "fill financial operation posting currency/bucket/clock join")
        _need(sum(int(c[1])-int(c[0]) for m,c in rows) == gain-paid[rid],
              "position realization minus fee equals financial posting delta")
        realized += gain
        before_lots, before_basis = after_lots, after_basis
    _need(realized == GOLDENS[name].realized_count, "realized PnL from actual fill prices")
    for key, basis in zip(_array(native.position_keys, 2, "u"), _array(native.position_basis, 1, "f"), strict=True):
        if tuple(map(int, key)) == (0, 1):
            _need(isclose(float(basis[0]), float(before_basis), abs_tol=1e-12, rel_tol=0), "terminal basis")
    return dict(money, scope="ACTUAL_SAVED_FIXED_CONTROL_NOT_GENERIC_MATCHING_PROOF",
                execution_report_fee_position_posting_join=True, joined_fills=len(fills))
