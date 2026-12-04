"""Independent cold terminal accounting for the bounded Q121-16.6 joint owner.

``audit(request, cold.result)`` never runs an account, policy or matcher. Its
scope is account 0; USDT/ETH/USD currencies 0/1/2 (1e-8); spot symbol 0;
linear perp symbol 1/instrument 0 and modeled TA symbol 2/instrument 1;
0.001 lots, 0.01 ticks, multiplier 1, quote-notional fee 0.0004.

Seven-bucket journal continuity is separate from economic verification against
original fills and source carry facts. Fees, conversions and funding use exact
rational half-even arithmetic. Realized PnL uses the declared binary-pricing
boundary, independently calculated from actual fills, not native PnL getters.
``audit_history`` additionally certifies requested observations against committed
journal prefixes and source price vintages. Equivalent economic states do not
imply an identifiable exact commit ordinal. Execution fidelity, policy,
margin admission and campaign acceptance remain outside scope. Unsupported paths
cannot yield ``financial_pass=True``. A mismatch raises AccountingMismatch.
"""
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
from fractions import Fraction
from math import isfinite

import numpy as np

from .cold164.oracles import book_count
from .family164_oracle import _pairs as _pair_rows, _price, _near

Q, LOT, TICK = Fraction(1, 10**8), Fraction(1, 1000), Fraction(1, 100)
RATE, CARRY_BASE = Fraction(1, 2500), 1 << 62
BUCKET_SIGN = (1, 1, 1, -1, -1, 1, -1)
MAX_CELLS = 32_000_000
CONTROLLER_KINDS = frozenset(("ta_bar_configure_v1", "ta_bar_configure_v2",
                              "ta_bar_open_v1", "ta_bar_range_v1"))


class AccountingMismatch(AssertionError):
    """An observed money/identity/clock/validity witness contradicts the inputs."""


class UnsupportedAccounting(ValueError):
    """A required independent witness or economic convention is not supported."""


def _need(condition, message):
    if not condition:
        raise AccountingMismatch(message)


def _a(owner, name, width=1, dtype="<i8"):
    value = owner[name] if isinstance(owner, dict) else getattr(owner, name)
    _need(type(value) is np.ndarray and value.ndim == 1 and not value.flags.writeable
          and value.dtype == np.dtype(dtype) and value.size <= MAX_CELLS
          and value.size % width == 0, "immutable typed array: " + name)
    return value if width == 1 else value.reshape(-1, width)


def _count(amount):
    return book_count(amount, Q, rounding="nearest_even")


def _pairs(keys, values, label):
    try:
        return _pair_rows(keys, values, label)
    except AssertionError as exc:
        raise AccountingMismatch(str(exc)) from exc


def _near_value(actual, expected, label):
    try:
        _near(actual, expected, label)
    except AssertionError as exc:
        raise AccountingMismatch(str(exc)) from exc


def _scope(r):
    if (tuple(r.accounts) != (0,) or r.reporting_currency != 0 or len(r.currencies) != 3
            or any(Fraction(c.quantum) != Q or c.rounding != "half_even" for c in r.currencies)
            or len(r.instruments) != 2 or len(r.fx) != 3 or len(r.marks) != 2):
        raise UnsupportedAccounting("account/currency/instrument scope differs")
    for instrument, settlement in zip(r.instruments, (0, 2), strict=True):
        if (instrument.settlement != settlement or instrument.product != "linear"
                or Fraction(instrument.quantity_quantum) != LOT
                or Fraction(instrument.multiplier) != 1 or instrument.price_domain != "positive"):
            raise UnsupportedAccounting("linear instrument units differ")
    if r.order_bundle is None:
        raise UnsupportedAccounting("original order reports require an order bundle")
    bindings = {b.symbol: b for b in r.order_bundle.instruments}
    if len(bindings) != 3 or len(r.order_bundle.instruments) != 3:
        raise UnsupportedAccounting("three unique symbol bindings required")
    for symbol, expected in enumerate((("spot", 1, 0, None),
                                       ("position", None, None, 0), ("position", None, None, 1))):
        b = bindings.get(symbol)
        if b is None or (b.kind, b.base, b.quote, b.instrument) != expected or (
                Fraction(b.quantity_quantum), Fraction(b.price_quantum)) != (LOT, TICK):
            raise UnsupportedAccounting("spot/perp/TA binding units differ")
        for fees in (b.maker_fees, b.taker_fees):
            if len(fees) != 1 or (fees[0].currency, fees[0].basis, Fraction(fees[0].rate),
                                 fees[0].minimum_count) != (2 if symbol == 2 else 0,
                                                          "quote_notional", RATE, 0):
                raise UnsupportedAccounting("unsupported fee convention")
    if r.order_bundle.definition_events:
        raise UnsupportedAccounting("dynamic instrument definitions require a revision oracle")
    for profile in r.order_bundle.fee_profiles:
        for schedule in profile.schedules:
            for tier in schedule.tiers:
                for fees in (tier.maker_fees, tier.taker_fees):
                    if len(fees) != 1 or (fees[0].currency, fees[0].basis,
                            Fraction(fees[0].rate), fees[0].minimum_count) != (
                                profile.currency, "quote_notional", RATE, 0):
                        raise UnsupportedAccounting("dynamic fee convention differs")


def _ledger(r, n):
    wallet = {c: [0] * 7 for c in range(3)}
    seen = set()
    for account, currency, counts in r.opening_balances:
        _need(account == 0 and currency in wallet and currency not in seen
              and len(counts) == 7 and all(type(v) is int and v >= 0 for v in counts),
              "opening seven-bucket wallet")
        seen.add(currency)
        wallet[currency] = list(counts)
    meta, counts = _a(n, "posting_metadata", 7), _a(n, "posting_counts", 2)
    _need(len(meta) == len(counts) == n.audit_posting_rows == n.posting_count,
          "full posting retention/count")
    operations, closed, previous, available = {}, set(), None, -(1 << 63)
    for row, (before, after) in zip(meta, counts, strict=True):
        op, source, economic, at, account, currency, bucket = map(int, row)
        op, source = op % (1 << 64), source % (1 << 64)
        _need(account == 0 and currency in wallet and 0 <= bucket < 7
              and economic <= at <= r.as_of and at >= available, "posting identity/clock")
        if op != previous:
            _need(op not in closed, "noncontiguous/reused operation")
            closed.add(op)
            operations[op] = dict(source=source, economic=economic, available=at, delta=Counter())
        group = operations[op]
        _need((source, economic, at) == (group["source"], group["economic"], group["available"])
              and wallet[currency][bucket] == int(before) and int(after) >= 0,
              "posting before/after chain")
        wallet[currency][bucket] = int(after)
        group["delta"][currency, bucket] += int(after) - int(before)
        previous, available = op, at
    terminal = _pairs(_a(n, "balance_keys", 2, "<u4"),
                      _a(n, "balance_counts", 7), "terminal wallet")
    _need(set(terminal) <= {(0, c) for c in wallet}, "terminal wallet identity")
    for currency, values in wallet.items():
        _need(tuple(map(int, terminal.get((0, currency), (0,) * 7))) == tuple(values),
              "terminal seven-bucket balance")
    return wallet, operations


def _fills(n):
    o = n.order_execution
    if o is None or not o.reports_available or o.correction_count:
        raise UnsupportedAccounting("original retained reports without corrections required")
    ids, keys, times = _a(o, "report_ids", 6, "<u8"), _a(o, "report_keys", 2, "<u4"), _a(o, "report_times", 3)
    codes, qty = _a(o, "report_codes", 2, "u1"), _a(o, "report_quantities", 5)
    side, lots, ticks = _a(o, "report_sides", dtype="i1"), _a(o, "report_fill_delta_lots"), _a(o, "report_fill_price_ticks")
    masks = {name: _a(o, name, width, "?") for name, width in (
        ("report_ids_valid", 6), ("report_keys_valid", 2), ("report_codes_valid", 2),
        ("report_quantities_valid", 5), ("report_sides_valid", 1), ("report_fill_price_valid", 1))}
    _need(all(len(a) == len(ids) for a in (keys, times, codes, qty, side, lots, ticks, *masks.values()))
          and len(set(map(int, ids[:, 0]))) == len(ids), "report shape/identity")
    fee_ids, currencies, amounts = (_a(o, name, dtype=dtype) for name, dtype in (
        ("report_fee_report_ids", "<u8"), ("report_fee_currencies", "<u4"), ("report_fee_counts", "<i8")))
    _need(len(fee_ids) == len(currencies) == len(amounts), "fee array alignment")
    fees = _pairs([(int(i),) for i in fee_ids], list(zip(currencies, amounts, strict=True)), "fill fee")
    fills = []
    for i, code in enumerate(codes[:, 0]):
        if int(code) in (4, 5):
            raise UnsupportedAccounting("corrected/reconciled report lineage")
        if int(code) != 3:
            _need(int(lots[i]) == 0, "non-fill actual quantity")
            continue
        _need(all(bool(masks[name][i, col]) for name, col in (
            ("report_ids_valid", 0), ("report_ids_valid", 1), ("report_keys_valid", 0),
            ("report_keys_valid", 1), ("report_codes_valid", 0), ("report_codes_valid", 1),
            ("report_quantities_valid", 4))) and masks["report_sides_valid"][i]
            and masks["report_fill_price_valid"][i], "masked original fill")
        symbol, account = map(int, keys[i])
        economic, available, received = map(int, times[i])
        _need(account == 0 and symbol in (0, 1, 2) and int(side[i]) in (-1, 1)
              and int(codes[i, 1]) in (0, 1) and int(lots[i]) > 0 and int(ticks[i]) > 0
              and economic <= available <= received, "fill units/clock")
        fee, currency = _count(int(lots[i]) * LOT * int(ticks[i]) * TICK * RATE), 2 if symbol == 2 else 0
        actual = fees.pop((int(ids[i, 0]),), None)
        _need((actual is None and fee == 0) or actual is not None
              and tuple(map(int, actual)) == (currency, fee), "forged/missing fill fee")
        fills.append(dict(report=int(ids[i, 0]), order=int(ids[i, 1]), symbol=symbol,
                          economic=economic, available=available, received=received,
                          quantity=int(side[i]) * int(lots[i]), price=int(ticks[i]) * TICK,
                          fee=fee, currency=currency, cumulative=int(qty[i, 4])))
    _need(not fees and len(fills) == o.original_fill_count, "orphan fee/fill count")
    cumulative, last = Counter(), -(1 << 63)
    for fill in fills:
        _need(fill["available"] >= last, "fill commit order")
        cumulative[fill["order"]] += abs(fill["quantity"])
        _need(fill["cumulative"] == cumulative[fill["order"]], "actual cumulative fill quantity")
        last = fill["available"]
    return fills


def _clean(delta):
    return {key: int(value) for key, value in delta.items() if value}


def _claim(operations, used, op, expected, economic, available):
    actual = operations.get(op)
    _need(op not in used, "reused financial operation join")
    if actual is None:
        _need(not _clean(expected), "missing economic posting operation")
    else:
        _need(actual["economic"] == economic and actual["available"] == available
              and _clean(actual["delta"]) == _clean(expected), "economic posting delta/clock")
    used.add(op)


def _positions(r, n, fills, operations, used):
    states = {i: [0, 0., 0] for i in (0, 1)}
    opened = set()
    for account, instrument, lots, basis, realized in r.opening_positions:
        _need(account == 0 and instrument in states and instrument not in opened
              and type(lots) is int and type(realized) is int and isfinite(basis)
              and (basis > 0 if lots else basis == 0), "opening position")
        opened.add(instrument)
        states[instrument] = [lots, float(basis), realized]
    keys, lots, bases = _a(n, "position_posting_keys", 6), _a(n, "position_posting_lots", 2), _a(n, "position_posting_basis", 2, "<f8")
    _need(len(keys) == len(lots) == len(bases), "position posting alignment")
    cursor, joins = 0, {}
    for fill in fills:
        if fill["symbol"] == 0:
            continue
        instrument = fill["symbol"] - 1
        old, basis, total_realized = states[instrument]
        quantity, price = fill["quantity"], float(fill["price"])
        after, realized, next_basis = old + quantity, 0, basis
        if not old or old * quantity > 0:
            old_qty, added = float(abs(old) * LOT), float(abs(quantity) * LOT)
            next_basis = (old_qty * basis + added * price) / (old_qty + added)
        else:
            realized = round((price - basis) * float(min(abs(old), abs(quantity)) * LOT)
                             * (1 if old > 0 else -1) / float(Q))
            next_basis = 0. if not after else basis if old * after > 0 else price
        _need(cursor < len(keys), "missing position posting")
        row, before_after, before_basis = keys[cursor], lots[cursor], bases[cursor]
        op = int(row[0]) % (1 << 64)
        _need(int(row[1]) % (1 << 64) == op
              and tuple(map(int, row[2:])) == (fill["economic"], fill["available"], 0, instrument)
              and tuple(map(int, before_after)) == (old, after), "position posting fill quantity/clock")
        _near_value(before_basis[0], basis, "before basis")
        _near_value(before_basis[1], next_basis, "after basis")
        _claim(operations, used, op, {(fill["currency"], 0): realized - fill["fee"]},
               fill["economic"], fill["available"])
        states[instrument] = [after, next_basis, total_realized + realized]
        joins[fill["report"]] = (after, next_basis)
        cursor += 1
    _need(cursor == len(keys), "orphan position postings")
    terminal = _pairs(_a(n, "position_keys", 2, "<u4"),
        list(zip(_a(n, "position_lots"), _a(n, "position_basis", dtype="<f8"),
                 _a(n, "position_realized_counts"), strict=True)), "terminal position")
    _need(set(terminal) <= {(0, 0), (0, 1)}, "terminal position keys")
    for i, (lots, basis, realized) in states.items():
        observed = terminal.get((0, i), (0, 0., 0))
        _need(int(observed[0]) == lots and int(observed[2]) == realized, "terminal lots/realized PnL")
        _near_value(observed[1], basis, "terminal position basis")
    return states, joins


def _spot(fills, operations, used):
    candidates = defaultdict(list)
    for op, row in operations.items():
        if op not in used:
            candidates[row["economic"], row["available"], tuple(sorted(_clean(row["delta"]).items()))].append(op)
    for fill in fills:
        if fill["symbol"] != 0:
            continue
        quantity = fill["quantity"]
        expected = {(1, 0): _count(quantity * LOT),
                    (0, 0): -_count(quantity * LOT * fill["price"]) - fill["fee"]}
        matches = candidates[fill["economic"], fill["available"], tuple(sorted(_clean(expected).items()))]
        if len(matches) > 1:
            raise UnsupportedAccounting("ambiguous spot report/operation join")
        _need(len(matches) == 1, "spot wallet/quantity/fee join")
        _claim(operations, used, matches.pop(), expected, fill["economic"], fill["available"])


def _source_prices(r, n=None):
    from .joint166_price_order import source_prices
    return source_prices(r, n, read_array=_a)


def _update_source_price(prices, e):
    if e.kind in ("fx", "mark"):
        index, age = e.payload
        key, value = (0 if e.kind == "fx" else 1, index), Fraction(e.reference)
    else:
        key = (1, 1)
        if key not in prices:
            raise UnsupportedAccounting("controller mark age policy missing")
        age = prices[key][2]
        value = Fraction(str(float(e.payload[2 if e.kind == "ta_bar_open_v1" else 5]) / 100.))
    prices[key] = (e.economic_at, e.available_at, age, e.revision, value)


def _carry(r, n, fills, operations, used):
    events = () if r.carry_bundle is None else r.carry_bundle.events
    sources = {e.event_id: e for e in events}
    _need(len(sources) == len(events), "duplicate source carry identity")
    traces = _a(n, "carry_trace", 9)
    actual = _pairs(traces[:, :1], [tuple(map(int, row)) for row in traces], "carry trace")
    entitlements, payments, conversions, outstanding, prices = {}, {}, {}, [], {}
    prefixes = {}
    for instrument in (0, 1):
        selected = [f for f in fills if f["symbol"] == instrument + 1]
        economic, available, cumulative = [], [], [0]
        for fill in selected:
            if economic and fill["economic"] < economic[-1]:
                raise UnsupportedAccounting("out-of-order fill economic history for funding")
            economic.append(fill["economic"])
            available.append(fill["available"])
            cumulative.append(cumulative[-1] + fill["quantity"])
        opening = next((v[2] for v in r.opening_positions if v[:2] == (0, instrument)), 0)
        prefixes[instrument] = (economic, available, cumulative, opening)
    for kind, values in ((0, r.fx), (1, r.marks)):
        prices.update({(kind, i): _price(p) for i, p in enumerate(values) if p is not None})
    seen = set()
    for key, row in actual.items():
        identifier = key[0] % (1 << 64)
        e = sources.get(identifier)
        if e is None:
            raise UnsupportedAccounting("generated carry trace lacks a request source")
        _need(e.available_at <= r.as_of and e.economic_at <= e.available_at
              and row[1:3] == (e.economic_at, e.available_at), "carry source clock")
        if e.fees:
            raise UnsupportedAccounting("carry fees")
        seen.add(identifier)
        account, currency, eligible, amount, requested, disposition = -1, -1, 0, 0, 0, 1
        delta = Counter()
        if e.kind in ("fx", "mark"):
            index, age = e.payload
            _need(index in (range(3) if e.kind == "fx" else range(2)) and age >= 0
                  and Fraction(e.reference) > 0, "price source units")
            currency = index if e.kind == "fx" else -1
            prices[(0 if e.kind == "fx" else 1, index)] = (
                e.economic_at, e.available_at, age, e.revision, Fraction(e.reference))
        elif e.kind in CONTROLLER_KINDS:
            continue  # Controller money is joined to its original fills separately.
        elif e.kind == "funding_estimate":
            continue  # A predictor is not an entitlement or a cash payment.
        elif e.kind == "funding_entitlement":
            account, instrument, requested = e.payload
            _need(account == 0 and instrument in (0, 1) and Fraction(e.reference) > 0,
                  "funding instrument/reference")
            currency, disposition = (0 if instrument == 0 else 2), 0
            economic, available, cumulative, opening = prefixes[instrument]
            cutoff = min(bisect_left(economic, e.economic_at), bisect_right(available, e.available_at))
            eligible = opening + cumulative[cutoff]
            entitlements[identifier] = (eligible, Fraction(e.reference), requested, currency)
        elif e.kind in ("funding_payment", "funding_correction"):
            (source,) = e.payload
            if e.kind == "funding_correction":
                _need(source in payments and e.revision == payments[source][2] + 1, "funding correction revision")
                entitlement, previous, _ = payments[source]
            else:
                entitlement, previous = source, 0
                _need(source not in {v[0] for v in payments.values()}, "duplicate funding payment")
            _need(entitlement in entitlements, "payment before entitlement")
            eligible, reference, requested, currency = entitlements[entitlement]
            corrected = _count(-eligible * LOT * reference * Fraction(e.rate))
            account, amount, disposition = 0, corrected - previous, 0
            delta[currency, 0] = amount
            payments[source if e.kind == "funding_correction" else identifier] = (entitlement, corrected, e.revision)
        elif e.kind == "redeem_request":
            account, asset, output, requested, expiry, capacity, minimum = e.payload
            _need((account, asset, output) == (0, 0, 2) and requested > 0 and capacity >= 0
                  and 0 < minimum <= requested and expiry >= e.available_at
                  and Fraction(e.rate) > 0, "USD conversion request")
            currency, amount, disposition = 0, requested, 0
            delta.update({(0, 0): -requested, (0, 2): requested})
            conversions[identifier] = [requested, 0, capacity, minimum, expiry, Fraction(e.rate)]
        elif e.kind in ("redeem_accept", "redeem_payment"):
            source, count = e.payload
            _need(source in conversions and count > 0, "conversion source/quantity")
            conversion = conversions[source]
            account, currency, disposition = 0, 2, 0
            if e.kind == "redeem_accept":
                locked, pending, capacity, minimum, expiry, rate = conversion
                _need(minimum <= count <= min(locked, capacity) and e.available_at <= expiry,
                      "conversion accepted beyond terms")
                eligible, requested, amount = count, count, _count(count * Q * rate)
                _need(amount > 0, "zero conversion credit")
                conversion[:3] = locked - count, pending + amount, capacity - count
                delta.update({(0, 2): -count, (2, 5): amount})
            else:
                _need(count <= conversion[1], "conversion payment exceeds receivable")
                conversion[1] -= count
                amount = count
                delta.update({(2, 5): -count, (2, 0): count})
        else:
            raise UnsupportedAccounting("carry kind: " + e.kind)
        _need(row[3:] == (account, currency, eligible, amount, requested, disposition),
              "carry entitlement/payment trace")
        _claim(operations, used, CARRY_BASE + identifier * 16, delta, e.economic_at, e.available_at)
    # Controller inputs dispatch through OrderAction, not CarryReport.trace.
    _need({e.event_id for e in events if e.available_at <= r.as_of
           and e.kind not in CONTROLLER_KINDS} <= seen,
          "missing committed carry source")
    paid = {v[0] for v in payments.values()}
    outstanding.extend("funding:" + str(key) for key in entitlements if key not in paid)
    outstanding.extend("conversion:" + str(key) for key, value in conversions.items() if value[0] or value[1])
    prices = {(kind, i): _price(p) for kind, values in ((0, r.fx), (1, r.marks))
              for i, p in enumerate(values) if p is not None}
    for e in _source_prices(r, n):
        _update_source_price(prices, e)
    return prices, outstanding


def _controller(n, fills, joins):
    controller = n.bar_controller
    ta = [f for f in fills if f["symbol"] == 2]
    if controller is None:
        _need(not ta, "TA fill without controller report")
        return
    _need((controller.get("account"), controller.get("symbol"), controller.get("instrument")) == (0, 2, 1),
          "controller account/instrument")
    if controller.get("audit_detail_status") != "AVAILABLE" or controller.get("audit_dropped") != 0:
        raise UnsupportedAccounting("complete TA controller audit required")
    if controller.get("schema_version") == 2:
        budget = controller.get("audit_budget", {})
        _need(budget.get("schema_version") == 2 and type(budget.get("maximum_rows")) is int
              and 1 <= budget["maximum_rows"] <= 200_000
              and len(controller["audit"]) <= budget["maximum_rows"], "typed V2 audit budget")
    elif controller.get("schema_version") != 1:
        raise UnsupportedAccounting("controller schema")
    rows = [row for row in controller["audit"] if row["status"] == "IOC_COMMITTED"]
    _need(len(rows) == len(ta), "controller/report fill count")
    for row, fill in zip(rows, ta, strict=True):
        lots, basis = joins[fill["report"]]
        _need(row["order_id"] == fill["order"] and row["committed_at"] == fill["available"]
              and row["source_economic_at"] <= row["committed_at"]
              and row["actual_fill_lots"] == abs(fill["quantity"])
              and row["actual_position_lots"] == lots, "controller/report quantity/identity join")
        _near_value(row["average_entry"], basis, "controller average entry")
    if ta:
        _need(controller["actual_position_lots"] == joins[ta[-1]["report"]][0], "terminal controller lots")
        _near_value(controller["average_entry"], joins[ta[-1]["report"]][1], "terminal controller basis")


def _valuation(r, n, wallet, positions, prices, *, index=-1, buffers=None):
    h = n.observation_history
    if h is None or h.schema_version != 1 or h.complete is not True:
        raise UnsupportedAccounting("complete native terminal observation required")
    clocks, kinds = _a(h, "clocks", 4), _a(h, "kinds", dtype="u1")
    _need(len(kinds) == len(clocks) >= 2 and kinds[-1] == 5
          and tuple(map(int, clocks[-1])) == (r.as_of,) * 4, "closing observation clock")
    index = len(clocks) - 1 if index == -1 else index
    _need(0 <= index < len(clocks), "snapshot index")
    sampled, terminal = int(clocks[index, 0]), index == len(clocks) - 1
    def tail(group, name, width=1, dtype="<i8"):
        if buffers is None:
            offsets, values = _a(h, group + "_offsets"), _a(h, name, width, dtype)
            _need(len(offsets) == len(clocks) + 1 and offsets[0] == 0 and offsets[-1] == len(values)
                  and np.all(offsets[1:] >= offsets[:-1]), "terminal observation offsets")
        else:
            offsets, values = buffers[group + "_offsets"], buffers[name]
        return values[int(offsets[index]):int(offsets[index + 1])]
    observed_wallet = _pairs(tail("wallet", "wallet_keys", 2, "<u4"),
                             tail("wallet", "wallet_counts", 7), "closing wallet")
    _need(set(observed_wallet) <= {(0, c) for c in wallet}, "closing wallet identity")
    for currency, counts in wallet.items():
        _need(tuple(map(int, observed_wallet.get((0, currency), (0,) * 7))) == tuple(counts),
              "closing wallet differs from terminal journal")
    pkeys = tail("price", "price_keys", 2, "<u4")
    pvalues = tail("price", "price_values", dtype="<f8")
    pclocks = tail("price", "price_clocks", 3)
    revisions = tail("price", "price_revisions", dtype="<u8")
    actual = _pairs(pkeys, list(zip(pclocks, revisions, pvalues, strict=True)), "terminal prices")
    _need(set(actual) == set(prices), "terminal price witness coverage")
    for key, value in prices.items():
        at, revision, price = actual[key]
        _need(tuple(map(int, at)) == value[:3] and int(revision) == value[3]
              and float(price) == float(value[4]), "terminal source price witness")
    missing = []
    def price(key):
        p = prices.get(key)
        if p is None or not p[0] <= p[1] <= sampled or p[2] < sampled - p[0] or p[4] <= 0:
            missing.append(key)
            return None
        return p[4]
    nav = Fraction(0)
    for currency, buckets in wallet.items():
        # Native valuation prices gross assets and liabilities separately, even if net is zero.
        if any(buckets):
            fx = price((0, currency))
            if fx is not None:
                nav += sum(v * s for v, s in zip(buckets, BUCKET_SIGN, strict=True)) * Q * fx
    position_values = {}
    for instrument, (lots, basis, _) in positions.items():
        position_values[instrument] = None
        if lots:
            settlement = r.instruments[instrument].settlement
            mark = price((1, instrument))
            fx = price((0, settlement))
            if mark is not None:
                position_values[instrument] = lots * LOT * (mark - Fraction(str(basis)))
                if fx is not None:
                    nav += position_values[instrument] * fx
    observed_positions = _pairs(tail("position", "position_keys", 2, "<u4"), list(zip(
        tail("position", "position_lots"), tail("position", "position_basis", dtype="<f8"),
        tail("position", "position_value", dtype="<f8"),
        tail("position", "position_valid", dtype="?"), strict=True)), "closing position")
    _need(set(observed_positions) <= {(0, 0), (0, 1)}, "closing position identity")
    for instrument, (lots, basis, _) in positions.items():
        if (0, instrument) not in observed_positions:
            _need(not lots and basis == 0, "missing closing position exposure")
            continue
        observed = observed_positions[0, instrument]
        _need(int(observed[0]) == lots, "closing position lots")
        _near_value(observed[1], basis, "closing position basis")
        value = position_values[instrument]
        _need(bool(observed[3]) == (value is not None), "closing position value mask")
        if value is None:
            _need(np.isnan(observed[2]), "unavailable position value must be NaN")
        else:
            _near_value(observed[2], value, "closing position value")
    observed = [tail("account", "account_nav", dtype="<f8")[0], _a(h, "nav", dtype="<f8")[index]]
    if terminal:
        ids, values, valid = _a(n, "account_ids", dtype="<u4"), _a(n, "account_nav", dtype="<f8"), _a(n, "account_nav_valid", dtype="?")
        _need(tuple(map(int, ids)) == (0,) and len(values) == len(valid) == 1
              and bool(valid[0]) == (not missing), "terminal FX/NAV validity mask")
        observed.extend((n.nav, values[0]))
    _need(bool(_a(h, "valid", dtype="?")[index]) == (not missing), "closing NAV validity mask")
    _need(tuple(map(int, tail("account", "account_ids", dtype="<u4"))) == (0,)
          and tuple(map(bool, tail("account", "account_valid", dtype="?"))) == (not missing,),
          "closing account validity/identity")
    if missing:
        _need((not terminal or n.nav is None and n.status == "UNPRICEABLE")
              and all(np.isnan(v) for v in observed[:2]),
              "invalid NAV must remain unavailable")
        return dict(status="RECONCILED_UNAVAILABLE", missing_prices=[list(k) for k in sorted(set(missing))])
    _need(not terminal or n.status == "COMPLETE" and n.nav is not None, "valid terminal NAV unavailable")
    for value in observed:
        _near_value(value, nav, "independent terminal NAV" if terminal else f"independent NAV snapshot {index}")
    return dict(status="PASS", nav=float(nav))


def _lifecycle(r, n, wallet, positions, outstanding):
    """Terminal MTM may retain inventory; it must not hide debt or claims."""
    expected = [f"account0/instrument{i}: open lots={state[0]}"
                for i, state in positions.items() if state[0]]
    actual = n.carry_outstanding
    _need(isinstance(actual, (list, tuple)) and all(type(s) is str for s in actual),
          "native outstanding disclosure type")
    position_rows = [s for s in actual if s.startswith("account") and "/instrument" in s]
    _need(Counter(position_rows) == Counter(expected), "open-position outstanding disclosure mismatch")
    expected_status = "OUTSTANDING_OR_CENSORED" if actual or n.carry_pending_events else "NO_OUTSTANDING_OBLIGATIONS"
    _need(n.lifecycle_status == expected_status, "native lifecycle disposition mismatch")
    unmatched = list((Counter(actual) - Counter(expected)).elements())
    pending = bool(outstanding or n.carry_pending_events or unmatched
        or _a(n, "transfer_claims", 5).size or _a(n, "reservation_metadata_u64", 4, "<u8").size
        or any(any(b[2:]) for b in wallet.values())
        or r.opening_transfer_claims or r.opening_reservations)
    if outstanding or any(any(b[2:]) for b in wallet.values()):
        _need(bool(unmatched) and n.lifecycle_status == "OUTSTANDING_OR_CENSORED",
              "missing outstanding lifecycle disclosure")
    return dict(status="UNSUPPORTED" if pending else "PASS", lifecycle_complete=not pending and not expected,
                terminal_policy="MARK_TO_MARKET_NO_FORCED_FLATTEN", expected_open_positions=expected,
                native_outstanding=list(actual), unmatched_outstanding=unmatched,
                source_outstanding=list(outstanding), pending_events=int(n.carry_pending_events),
                reason="debt/claim/reservation/pending completion not certified" if pending else None)


def audit(request, result):
    """Reconcile normalized cold output; missing capability is never a full PASS.

    Raw schema violations and financial contradictions raise AccountingMismatch.
    Unsupported paths return a partial report with explicit dependency gaps.
    No input is modified, no ledger is re-executed and no requested fill is used.
    """
    r, n = getattr(request, "financial", request), getattr(result, "native", None)
    checks, missing = {}, []
    if n is None or getattr(result, "exception", None) is not None or getattr(result, "capture_errors", ()):
        return dict(schema_version=1, status="PARTIAL_UNSUPPORTED", financial_pass=False,
                    checks=dict(partial_output=dict(status="NOT_EVALUATED")),
                    missing=["partial/exception/capture-error output is not financial PASS"])
    if type(n.schema_version) is not int or n.schema_version != 1:
        return dict(schema_version=1, status="PARTIAL_UNSUPPORTED", financial_pass=False,
                    checks=dict(contract=dict(status="UNSUPPORTED")), missing=["native financial schema"])
    def run(name, function):
        try:
            value = function()
            checks[name] = value if isinstance(value, dict) and "status" in value else dict(status="PASS")
            return value
        except UnsupportedAccounting as exc:
            checks[name] = dict(status="UNSUPPORTED", reason=str(exc))
            missing.append(name + ": " + str(exc))
            return None
    run("contract", lambda: _scope(r))
    if missing:
        return dict(schema_version=1, status="PARTIAL_UNSUPPORTED", financial_pass=False,
                    checks=checks, missing=missing)
    wallet, operations = _ledger(r, n)
    checks["seven_bucket_ledger"] = dict(status="PASS", rows=n.posting_count)
    used = set()
    fills = run("original_fills_and_fees", lambda: _fills(n))
    if fills is not None:
        _need(all(f["available"] <= r.as_of for f in fills), "fill past terminal horizon")
        if r.operations or r.product_bundle is not None:
            return dict(schema_version=1, status="PARTIAL_UNSUPPORTED", financial_pass=False,
                        checks=checks, missing=["direct financial operations/products require a source oracle; "
                                                "only journal continuity and original fill fees checked"])
        positions, joins = _positions(r, n, fills, operations, used)
        checks["position_basis_realized_join"] = dict(status="PASS", fills=len(joins))
        run("spot_wallet_join", lambda: _spot(fills, operations, used))
        if r.operations or r.product_bundle is not None:
            missing.append("direct financial operations/products need an independent source oracle")
        else:
            carry = run("carry_conversion_funding", lambda: _carry(r, n, fills, operations, used))
            if carry is not None:
                prices, outstanding = carry
                checks["carry_conversion_funding"] = dict(status="PASS", source_events=len(_a(n, "carry_trace", 9)))
                for op, group in operations.items():
                    if op not in used:
                        delta = _clean(group["delta"])
                        _need(all(bucket in (0, 1) for _, bucket in delta)
                              and all(sum(v for (c, _), v in delta.items() if c == currency) == 0
                                      for currency in range(3)), "unexplained economic/debt posting")
                checks["unexplained_postings"] = dict(status="PASS")
                run("terminal_nav", lambda: _valuation(r, n, wallet, positions, prices))
                checks["lifecycle"] = _lifecycle(r, n, wallet, positions, outstanding)
                if checks["lifecycle"]["status"] != "PASS":
                    missing.append("outstanding/opening debt, claims, locks or pending lifecycle: independent completion not certified")
        run("controller_report_join", lambda: _controller(n, fills, joins))
    if getattr(n, "carry_rejected", 0) or getattr(n, "carry_shortfalls", 0):
        missing.append("rejected/shortfall carry requires separate rejection oracle")
    if _a(n, "capital_flows", 6).size or _a(n, "product_pending_claims").size:
        missing.append("external flows/product claims need an independent lifecycle oracle")
    passed = not missing and all(c.get("status") in ("PASS", "RECONCILED_UNAVAILABLE") for c in checks.values())
    return dict(schema_version=1, status="RECONCILED_SUPPORTED_SCOPE" if passed else "PARTIAL_UNSUPPORTED",
                financial_pass=passed, checks=checks, missing=missing,
                lifecycle_complete=checks.get("lifecycle", {}).get("lifecycle_complete", False),
                limits=["Terminal accounting only; no interim NAV/path or execution/admission certification.",
                        "Reservation sizing, policy equivalence, activity and economic benefit are not certified."])


def _history_layout(r, h):
    """Validate the actual observation SoA once, before per-row reductions."""
    if r.observation_plan is None or h is None or h.schema_version != 1 or h.complete is not True:
        raise UnsupportedAccounting("complete native observation history/plan required")
    groups = dict(account=(("account_ids", 1, "<u4"), ("account_nav", 1, "<f8"), ("account_valid", 1, "?")),
        wallet=(("wallet_keys", 2, "<u4"), ("wallet_counts", 7, "<i8")),
        position=(("position_keys", 2, "<u4"), ("position_lots", 1, "<i8"),
                  ("position_basis", 1, "<f8"), ("position_value", 1, "<f8"), ("position_valid", 1, "?")),
        price=(("price_keys", 2, "<u4"), ("price_clocks", 3, "<i8"),
               ("price_revisions", 1, "<u8"), ("price_values", 1, "<f8")))
    b = {name: _a(h, name, width, dtype) for name, width, dtype in (
        ("clocks", 4, "<i8"), ("identities", 3, "<u8"), ("kinds", 1, "u1"),
        ("nav", 1, "<f8"), ("valid", 1, "?"), ("flow_counts", 1, "<u8"))}
    size = len(b["clocks"])
    _need(2 <= size <= r.observation_plan.maximum_snapshots
          and all(len(v) == size for v in b.values()), "history snapshot dimensions/budget")
    cells = 0
    for group, fields in groups.items():
        offsets = b[group + "_offsets"] = _a(h, group + "_offsets")
        for name, width, dtype in fields:
            b[name] = _a(h, name, width, dtype)
        rows = len(b[fields[0][0]])
        _need(len(offsets) == size + 1 and offsets[0] == 0 and offsets[-1] == rows
              and np.all(offsets[1:] >= offsets[:-1])
              and all(len(b[name]) == rows for name, _, _ in fields), "history ragged offsets/alignment")
        cells += rows
    _need(cells <= getattr(r.observation_plan, "maximum_cells", 1_000_000)
          and not np.any(b["flow_counts"]), "history cell/flow budget")
    _need(b["kinds"][0] == 0 and b["kinds"][-1] == 5
          and np.count_nonzero(b["kinds"] == 0) == np.count_nonzero(b["kinds"] == 5) == 1
          and np.all(b["clocks"][1:, 0] >= b["clocks"][:-1, 0])
          and b["clocks"][0, 0] == r.observation_plan.opening_at
          and b["clocks"][-1, 0] == r.as_of, "history opening/closing/order")
    _need(tuple(map(int, b["clocks"][b["kinds"] == 4, 0])) == tuple(r.observation_plan.grid_times),
          "missing/duplicate requested grid")
    _need(len(h.issues) == size, "history issue sidecar length")
    return b


def _equivalent_prefix(candidates):
    """Earliest feasible frontier preserves existence of a monotone prefix path."""
    _need(bool(candidates), "event snapshot has no committed money/position prefix")
    first = candidates[0]
    def signature(candidate):
        _, wallet, positions = candidate
        return (tuple((c, tuple(v)) for c, v in sorted(wallet.items())),
                tuple((p, v[0], float(v[1]).hex(), v[2]) for p, v in sorted(positions.items())))
    if any(signature(c) != signature(first) for c in candidates[1:]):
        raise UnsupportedAccounting("multiple compatible prefixes have different economic states")
    return first, dict(candidate_count=len(candidates), earliest_cursor=first[0],
        latest_cursor=candidates[-1][0], exact_commit_ordinal_known=len(candidates) == 1)


def _history_audit(r, n, b):
    _, operations = _ledger(r, n)
    # Money effects and position rows were independently checked by audit().
    position_effects = {}
    for key, lots, basis in zip(_a(n, "position_posting_keys", 6),
            _a(n, "position_posting_lots", 2), _a(n, "position_posting_basis", 2, "<f8"), strict=True):
        op = int(key[0]) % (1 << 64)
        _need(op not in position_effects, "duplicate position-operation prefix")
        position_effects[op] = (int(key[5]), int(lots[1]), float(basis[1]))
    if not position_effects.keys() <= operations.keys():
        raise UnsupportedAccounting("position-only zero-wallet operation needs an explicit commit frontier")
    timeline = [(op, row) for op, row in operations.items()
                if _clean(row["delta"]) or op in position_effects]
    wallet = {c: [0] * 7 for c in range(3)}
    for _, currency, counts in r.opening_balances:
        wallet[currency] = list(counts)
    positions = {i: [0, 0., 0] for i in (0, 1)}
    for _, instrument, lots, basis, realized in r.opening_positions:
        positions[instrument] = [lots, basis, realized]
    prices = {(kind, i): _price(p) for kind, values in ((0, r.fx), (1, r.marks))
              for i, p in enumerate(values) if p is not None}
    sources = {} if r.carry_bundle is None else {e.event_id: e for e in r.carry_bundle.events}
    price_events = _source_prices(r, n)
    price_cursor, cursor, scans, seen, unavailable = 0, 0, 0, set(), []
    equivalent = []
    def rows(group, name, i):
        lo, hi = map(int, b[group + "_offsets"][i:i + 2])
        return b[name][lo:hi]
    def update_price(e):
        _update_source_price(prices, e)
    def advance(op, row):
        for (currency, bucket), delta in row["delta"].items():
            wallet[currency][bucket] += delta
        if op in position_effects:
            instrument, lots, basis = position_effects[op]
            positions[instrument] = [lots, basis, 0]
    for i, kind in enumerate(b["kinds"]):
        sampled, economic, available, received = map(int, b["clocks"][i])
        identity, source, sequence = map(int, b["identities"][i])
        _need(economic <= available <= received and available <= sampled <= r.as_of,
              "history snapshot clocks")
        if kind not in (0, 1, 4, 5):
            raise UnsupportedAccounting("flow/unknown history row kind")
        if kind == 1:
            _need(r.observation_plan.capture_events and identity and identity not in seen,
                  "unexpected/duplicate event snapshot")
            seen.add(identity)
            e = sources.get(identity)
            if e is not None:
                _need((economic, available, received, source, sequence) == (e.economic_at, e.available_at,
                    e.available_at if e.received_at is None else e.received_at, e.source_id, e.source_sequence),
                    "history source event identity/clock")
                if e.kind in ("fx", "mark", "ta_bar_open_v1", "ta_bar_range_v1"):
                    update_price(e)
        else:
            _need((economic, available, received) == (sampled,) * 3
                  and (identity, source, sequence) == (0, 0, 0), "history boundary identity")
        if not r.observation_plan.capture_events and kind != 0:
            while price_cursor < len(price_events) and price_events[price_cursor].available_at <= sampled:
                update_price(price_events[price_cursor])
                price_cursor += 1
        observed_wallet = _pairs(rows("wallet", "wallet_keys", i), rows("wallet", "wallet_counts", i), "snapshot wallet")
        observed_positions = _pairs(rows("position", "position_keys", i), list(zip(
            rows("position", "position_lots", i), rows("position", "position_basis", i), strict=True)), "snapshot position")
        _need(set(observed_wallet) <= {(0, c) for c in range(3)}
              and set(observed_positions) <= {(0, 0), (0, 1)}, "snapshot state keys")
        def matches():
            return all(tuple(map(int, observed_wallet.get((0, c), (0,) * 7))) == tuple(v)
                for c, v in wallet.items()) and all(
                    int(observed_positions.get((0, p), (0, 0.))[0]) == v[0]
                    and isfinite(float(observed_positions.get((0, p), (0, 0.))[1]))
                    and abs(float(observed_positions.get((0, p), (0, 0.))[1]) - float(v[1])) <= 1e-8
                    for p, v in positions.items())
        if kind == 0:
            _need(cursor == 0 and matches(), "opening snapshot differs from declared state")
        else:
            while cursor < len(timeline) and timeline[cursor][1]["available"] < sampled:
                advance(*timeline[cursor])
                cursor += 1
            if kind in (4, 5):
                while cursor < len(timeline) and timeline[cursor][1]["available"] <= sampled:
                    advance(*timeline[cursor])
                    cursor += 1
                _need(matches(), "requested snapshot differs from committed prefix")
            else:
                matches_at = []
                while True:
                    scans += 1
                    if scans > MAX_CELLS:
                        raise UnsupportedAccounting("history prefix candidate budget exhausted")
                    if matches():
                        matches_at.append((cursor, {c: v.copy() for c, v in wallet.items()},
                                           {p: v.copy() for p, v in positions.items()}))
                    if cursor == len(timeline) or timeline[cursor][1]["available"] > sampled:
                        break
                    advance(*timeline[cursor])
                    cursor += 1
                selected, frontier = _equivalent_prefix(matches_at)
                cursor, wallet, positions = selected
                if not frontier["exact_commit_ordinal_known"]:
                    equivalent.append(dict(index=i, **frontier))
        verdict = _valuation(r, n, wallet, positions, prices, index=i, buffers=b)
        if verdict["status"] != "PASS":
            unavailable.append(dict(index=i, sampled_at=sampled, **verdict))
    _need(cursor == len(timeline), "history terminal prefix incomplete")
    if r.observation_plan.capture_events:
        _need({e.event_id for e in sources.values() if e.available_at <= r.as_of} <= seen,
              "missing source/controller event snapshot")
    return dict(status="PASS_REQUESTED_HISTORY" if not unavailable else "RECONCILED_UNAVAILABLE",
                history_pass=True, valuation_complete=not unavailable, snapshots_checked=len(b["kinds"]),
                grids_checked=len(r.observation_plan.grid_times), unavailable=unavailable,
                valid_grids=len(r.observation_plan.grid_times) - sum(int(b["kinds"][v["index"]] == 4) for v in unavailable),
                economically_equivalent_frontiers=equivalent,
                exact_event_commit_ordinals_known=not equivalent,
                scope="opening/event/grid/closing NAV; monotone committed prefixes with identical economic states; source price vintages")


def audit_history(request, result):
    """Independent NAV at all requested rows, gated by the terminal money audit.

    No account invocation or matching is performed. Missing/stale prices stay
    unavailable; equivalent-state frontiers and unsupported profiles are explicit.
    financial_pass/history_pass certify reconciliation, not valuation coverage:
    RECONCILED_UNAVAILABLE can pass both, while valuation_complete is false and
    unavailable/valid_grids retain the exact support for subsequent measurement.
    ``audit`` alone continues to mean terminal accounting only.
    """
    base = audit(request, result)
    if not base["financial_pass"]:
        return dict(status="UNSUPPORTED", history_pass=False, financial_pass=False,
                    reason="terminal money qualification incomplete", accounting=base)
    r, n = getattr(request, "financial", request), result.native
    try:
        if r.opening_reservations or r.opening_transfer_claims or any(
                counts[3] or counts[4] or counts[6] for _, _, counts in r.opening_balances):
            raise UnsupportedAccounting("history debt/opening reservation/claim scope")
        verdict = _history_audit(r, n, _history_layout(r, n.observation_history))
        verdict["financial_pass"] = verdict["history_pass"]
        verdict["lifecycle_complete"] = base["lifecycle_complete"]
        return verdict
    except UnsupportedAccounting as exc:
        return dict(status="UNSUPPORTED", history_pass=False, financial_pass=False, reason=str(exc))
