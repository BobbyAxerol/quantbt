"""Read-only, bounded Q121-16.4 *no-debt* accounting oracle.

``audit(result, financial_request, fee_rate="0.0004")`` needs audit-retained
native reports/postings and complete event-capturing observation buffers, not
``result.score``. Only account 0, USDT/ETH currency 0/1 (both 1e-8), spot symbol
0 (ETH/USDT), and linear symbol 1/instrument 0 (1e-4 ETH, multiplier 1,
0.01 price ticks) are supported. Opening is 20,000 USDT, otherwise flat.

Every opening/event/grid/closing NAV, account NAV, wallet and position is
checked. Exact rational arithmetic independently supplies fees, spot resources,
weighted entry basis, realized PNL and individually half-even-rounded funding.
Funding uses actual lots strictly before its economic boundary. Price witnesses
must equal request prices committed by *observed event identity*, with original
economic/availability/age/revision clocks; no requested orders/signals or current
candle prices supply valuations. Missing/stale required prices stop this audit.

Native postings ONLY check seven-bucket wallet continuity (including temporary
reservations); independent fill/funding arithmetic checks wallet economic net.
Reservation sizing, spending permission, order policy and exact fill-cause
identity are not certified. At an unresolved same-clock order dispatch, a unique
monotone actual-fill prefix must explain the snapshot; ambiguous prefixes reject.
Fills must be reported in economic/availability order, without corrections.

Financing, even an endogenous package that finishes debt-free, is unsupported:
no claim is made about principal, simple 5% nominal APR Actual/365 accrual,
rounding or repayment. Use a separately independent literal oracle for it.
Transfers, capital flows, locked resources, claims, products, invalid NAVs,
nonzero revisions on funding, and incomplete/censored histories also reject.
This module never executes finance, mutates inputs, writes artifacts or runs a
policy. A reconciliation is not a pilot/campaign/activity acceptance certificate.
"""
from __future__ import annotations

from bisect import bisect_left, bisect_right
from dataclasses import dataclass
from fractions import Fraction
from math import isfinite

import numpy as np

__all__ = ["audit", "UnsupportedOraclePath", "UnsupportedFinancingError"]

_Q, _LOT = Fraction(1, 100_000_000), Fraction(1, 10_000)
_OPENING = 20_000 * 100_000_000
_MAX_ROWS = 100_000
_LIMITS = (
    "No principal/APR/accrual/repayment certification; use a separate literal oracle.",
    "Reservation buckets check posting continuity, not independent sizing/admission.",
    "Same-clock order dispatch checks unique fill prefixes, not exact fill-cause identity.",
    "No policy, requested-fill, activity, campaign or broad pilot acceptance claim.",
)


class UnsupportedOraclePath(ValueError):
    """The result/request is outside this oracle's explicitly bounded scope."""


class UnsupportedFinancingError(UnsupportedOraclePath):
    """Independent principal, Actual/365 accrual and repayment proof is absent."""


def _require(condition, message):
    if not condition:
        raise AssertionError(message)


def _rational(value):
    return Fraction(str(value))


def _count(amount):
    return round(amount / _Q)


def _array(owner, name, width=1, *, kind="iu"):
    value = owner[name] if isinstance(owner, dict) else getattr(owner, name)
    array = np.asarray(value)
    if value is None or array.dtype.kind not in kind or array.size > 7_000_000:
        raise ValueError(f"missing, nonnumeric or oversized {name}")
    if array.ndim not in (1, 2) or array.size % width:
        raise ValueError(f"invalid {name} width")
    return array.reshape(-1) if width == 1 else array.reshape(-1, width)


def _pairs(keys, values, label):
    _require(len(keys) == len(values), f"{label} length mismatch")
    result = {}
    for key, value in zip(keys, values, strict=True):
        key = tuple(map(int, key))
        _require(key not in result, f"duplicate {label} key")
        result[key] = value
    return result


def _near(actual, expected, label, tolerance=1e-8):
    _require(isfinite(float(actual)) and abs(float(actual) - float(expected)) <= tolerance,
             f"{label} differs from independent oracle")


def _contract(request, native):
    if request.operations:
        raise UnsupportedFinancingError("direct operations need a separate literal financing oracle")
    for _a, _c, values in request.opening_balances:
        if values[3] or values[4]:
            raise UnsupportedFinancingError("opening principal/interest is unsupported")
    if (request.opening_positions or request.opening_reservations
            or request.opening_transfer_claims or request.product_bundle is not None):
        raise UnsupportedOraclePath("opening inventory/reservations/claims or products")
    balances = _pairs([row[:2] for row in request.opening_balances],
                      [tuple(row[2]) for row in request.opening_balances], "opening wallet")
    if balances.pop((0, 0), None) != (_OPENING, 0, 0, 0, 0, 0, 0) or any(
            key != (0, 1) or value != (0,) * 7 for key, value in balances.items()):
        raise UnsupportedOraclePath("opening must be flat with exactly 20,000 USDT")
    if (tuple(request.accounts) != (0,) or request.reporting_currency != 0
            or len(request.currencies) != 2 or len(request.instruments) != 1
            or any(_rational(c.quantum) != _Q or c.rounding != "half_even"
                   for c in request.currencies)):
        raise UnsupportedOraclePath("account/currency convention differs")
    instrument = request.instruments[0]
    if (instrument.settlement != 0 or instrument.product != "linear"
            or _rational(instrument.quantity_quantum) != _LOT
            or _rational(instrument.multiplier) != 1):
        raise UnsupportedOraclePath("linear instrument convention differs")
    bundle = request.order_bundle
    if bundle is None:
        raise UnsupportedOraclePath("original order audit reports are required")
    if sorted(binding.symbol for binding in bundle.instruments) != [0, 1]:
        raise UnsupportedOraclePath("exactly the spot/perp bindings are required")
    for binding in bundle.instruments:
        expected = ("spot", 1, 0, None) if binding.symbol == 0 else ("position", None, None, 0)
        if (binding.symbol not in (0, 1)
                or (binding.kind, binding.base, binding.quote, binding.instrument) != expected
                or _rational(binding.quantity_quantum) != _LOT
                or _rational(binding.price_quantum) != Fraction(1, 100)):
            raise UnsupportedOraclePath("spot/perp binding convention differs")
    packages = bundle.package_bundle
    # Keep this cold tool independent of runtime imports, including in fake tests.
    if packages is not None and any(type(node).__name__ != "PackageTrade"
                                    for plan in packages.plans for node in plan.nodes):
        raise UnsupportedFinancingError("endogenous package financial nodes need a literal oracle")
    if (len(request.fx) != 2 or len(request.marks) != 1 or request.fx[0] is None
            or _rational(request.fx[0].value) != 1):
        raise UnsupportedOraclePath("USDT reporting FX must be one; expected two FX and one mark slots")
    if np.asarray(native.transfer_claims).size or np.asarray(native.capital_flows).size:
        raise UnsupportedOraclePath("transfers/capital flows are unsupported")
    if native.carry_pending_events or native.carry_rejected or native.carry_shortfalls:
        raise UnsupportedOraclePath("pending/rejected/shortfall carry is unsupported")
    plan = request.observation_plan
    if plan is None or not plan.capture_events:
        raise UnsupportedOraclePath("complete event-capturing observations are required")


@dataclass(frozen=True)
class _Fill:
    economic: int
    available: int
    symbol: int
    quantity: int
    price: Fraction
    fee: int


@dataclass(frozen=True)
class _State:
    quote: int = _OPENING
    base: int = 0
    lots: int = 0
    basis: Fraction = Fraction(0)
    realized: int = 0
    fees: int = 0

    def fill(self, fill):
        quote, base, lots, basis, realized = self.quote, self.base, self.lots, self.basis, 0
        qty, price = fill.quantity, fill.price
        if fill.symbol == 0:
            quote -= _count(qty * _LOT * price)
            base += qty * 10_000
        else:
            lots += qty
            if not self.lots or self.lots * qty > 0:
                basis = (abs(self.lots) * basis + abs(qty) * price) / abs(lots)
            else:
                realized = _count(min(abs(self.lots), abs(qty)) * _LOT
                                  * (price - basis) * (1 if self.lots > 0 else -1))
                basis = Fraction(0) if not lots else basis if self.lots * lots > 0 else price
        return _State(quote - fill.fee + realized, base, lots, basis,
                      self.realized + realized, self.fees + fill.fee)


def _fills(native, rate):
    order = native.order_execution
    if order is None or not order.reports_available or order.correction_count:
        raise UnsupportedOraclePath("original retained reports without corrections required")
    codes = _array(order, "report_codes", 2)
    ids, keys = _array(order, "report_ids", 6), _array(order, "report_keys", 2)
    times = _array(order, "report_times", 3, kind="i")
    sides = _array(order, "report_sides", kind="i")
    deltas = _array(order, "report_fill_delta_lots", kind="i")
    ticks = _array(order, "report_fill_price_ticks", kind="i")
    _require(len(codes) <= _MAX_ROWS and all(len(a) == len(codes)
             for a in (ids, keys, times, sides, deltas, ticks)), "report lengths/capacity differ")
    _require(len(set(map(int, ids[:, 0]))) == len(ids), "duplicate report identity")
    if np.any(codes[:, 0] == 4):
        raise UnsupportedOraclePath("corrected reports are unsupported")
    fee_ids = _array(order, "report_fee_report_ids")
    currencies = _array(order, "report_fee_currencies")
    amounts = _array(order, "report_fee_counts", kind="i")
    _require(len(fee_ids) == len(currencies) == len(amounts), "fee lengths differ")
    fees = {}
    for identifier, currency, amount in zip(fee_ids, currencies, amounts, strict=True):
        _require(int(currency) == 0 and int(identifier) not in fees, "fee currency/duplicate lineage")
        fees[int(identifier)] = int(amount)
    fills = []
    masks = {name: _array(order, name, width, kind="b") for name, width in (
        ("report_ids_valid", 6), ("report_keys_valid", 2), ("report_codes_valid", 2),
        ("report_sides_valid", 1), ("report_fill_price_valid", 1))}
    _require(all(len(a) == len(codes) for a in masks.values()), "report mask lengths differ")
    for i, code in enumerate(codes[:, 0]):
        if code != 3:
            _require(int(deltas[i]) == 0, "non-fill report has an actual fill delta")
            continue
        _require(bool(masks["report_ids_valid"][i, 0])
                 and all(masks["report_keys_valid"][i])
                 and bool(masks["report_codes_valid"][i, 0])
                 and bool(masks["report_sides_valid"][i])
                 and bool(masks["report_fill_price_valid"][i]), "masked actual fill")
        symbol, account = map(int, keys[i])
        economic, available, received = map(int, times[i])
        side, lots, tick = int(sides[i]), int(deltas[i]), int(ticks[i])
        _require(symbol in (0, 1) and account == 0 and side in (-1, 1)
                 and lots > 0 and tick > 0 and economic <= available <= received,
                 "unsupported actual fill")
        price = Fraction(tick, 100)
        fee = _count(lots * _LOT * price * rate)
        _require(fees.pop(int(ids[i, 0]), 0) == fee, "fee differs from independent half-even count")
        fills.append(_Fill(economic, available, symbol, side * lots, price, fee))
    _require(not fees and len(fills) == order.original_fill_count, "unreconciled fill/fee lineage")
    if any((b.economic < a.economic or b.available < a.available)
           for a, b in zip(fills, fills[1:])):
        raise UnsupportedOraclePath("out-of-order actual fills")
    return fills


def _carry(request, native, fills):
    events = {} if request.carry_bundle is None else {
        event.event_id: event for event in request.carry_bundle.events}
    if request.carry_bundle is not None:
        _require(len(events) == len(request.carry_bundle.events), "duplicate carry identity")
    expected, entitlements, payments = {}, {}, {}
    fill_times, available_times, perp_prefix = [f.economic for f in fills], [f.available for f in fills], [0]
    for fill in fills:
        perp_prefix.append(perp_prefix[-1] + (fill.quantity if fill.symbol == 1 else 0))
    for event in events.values():
        if event.kind in ("borrow_terms", "borrow", "accrue", "repay", "recall"):
            raise UnsupportedFinancingError("borrow/APR/accrue/repay requires a separate literal oracle")
        if event.kind not in ("fx", "mark", "funding_entitlement", "funding_payment"):
            raise UnsupportedOraclePath(f"unsupported carry kind: {event.kind}")
        if event.fees or event.revision and event.kind.startswith("funding"):
            raise UnsupportedOraclePath("carry fees/funding revisions")
        if not request.observation_plan.opening_at <= event.available_at <= request.as_of:
            raise UnsupportedOraclePath("carry outside observation horizon")
        account, currency, eligible, amount, requested, disposition = -1, -1, 0, 0, 0, 1
        if event.kind in ("fx", "mark"):
            identifier, age = event.payload
            _require(identifier in ((0, 1) if event.kind == "fx" else (0,))
                     and age >= 0 and _rational(event.reference) > 0, "invalid price event")
            currency = identifier if event.kind == "fx" else -1
        elif event.kind == "funding_entitlement":
            account, instrument, requested = event.payload
            _require((account, instrument) == (0, 0) and _rational(event.reference) > 0,
                     "funding entitlement convention differs")
            cutoff = min(bisect_left(fill_times, event.economic_at),
                         bisect_right(available_times, event.available_at))
            eligible = perp_prefix[cutoff]
            entitlements[event.event_id] = (eligible, _rational(event.reference), requested)
            currency, disposition = 0, 0
        expected[event.event_id] = [event.event_id, event.economic_at, event.available_at,
                                   account, currency, eligible, amount, requested, disposition]
    paid = set()
    for event in events.values():
        if event.kind != "funding_payment":
            continue
        (source,) = event.payload
        _require(source in entitlements and source not in paid, "funding payment lineage differs")
        paid.add(source)
        qty, reference, requested = entitlements[source]
        amount = _count(-qty * _LOT * reference * _rational(event.rate))
        expected[event.event_id][3:] = [0, 0, qty, amount, requested, 0]
        payments[event.event_id] = (source, amount)
    traces = _array(native, "carry_trace", 9, kind="i")
    actual = _pairs(traces[:, :1], [tuple(map(int, r)) for r in traces], "carry trace")
    _require(actual == {(key,): tuple(value) for key, value in expected.items()},
             "carry_trace differs from independent event/funding oracle")
    return events, payments, entitlements


class _WalletChain:
    """Structural bucket witness only; never an economic source of truth."""

    def __init__(self, native, request):
        self.meta = _array(native, "posting_metadata", 7, kind="i")
        self.counts = _array(native, "posting_counts", 2, kind="i")
        _require(len(self.meta) == len(self.counts), "posting lengths differ")
        if any(int(row[6]) in (3, 4) for row in self.meta):
            raise UnsupportedFinancingError("transient principal/interest posting needs a literal oracle")
        self.wallet = {tuple(row[:2]): list(row[2]) for row in request.opening_balances}
        self.cursor = 0

    def check(self, actual, at, *, flush=False):
        def equal():
            return all(tuple(actual.get(k, (0,) * 7)) == tuple(self.wallet.get(k, (0,) * 7))
                       for k in actual.keys() | self.wallet.keys())

        while self.cursor < len(self.meta) and (flush or not equal()):
            first = self.meta[self.cursor]
            if int(first[3]) > at:
                break
            operation = int(first[0])
            while self.cursor < len(self.meta) and int(self.meta[self.cursor, 0]) == operation:
                row = self.meta[self.cursor]
                before, after = map(int, self.counts[self.cursor])
                key, bucket = tuple(map(int, row[4:6])), int(row[6])
                _require(key in ((0, 0), (0, 1)) and bucket in (0, 1),
                         "unsupported wallet posting bucket/key")
                wallet = self.wallet.setdefault(key, [0] * 7)
                _require(int(row[3]) <= at and wallet[bucket] == before and after >= 0,
                         "posting before/after chain differs")
                wallet[bucket] = after
                self.cursor += 1
        _require(equal(), "wallet snapshot differs from seven-bucket posting chain")


def _history(history, request):
    from .campaign164_history import history_limits

    maximum_snapshots, maximum_cells = history_limits(request.observation_plan, as_of=request.as_of)
    schema = history.header.get("schema_version")
    if type(schema) is not int or schema != 1 or history.header.get("complete") is not True:
        raise UnsupportedOraclePath("complete native observation schema v1 required")
    buffers = dict(history.buffers)
    widths = dict(clocks=4, identities=3, wallet_keys=2, wallet_counts=7,
                  position_keys=2, price_keys=2, price_clocks=3)
    floats = {"nav", "account_nav", "position_basis", "position_value", "price_values"}
    bools = {"valid", "account_valid", "position_valid"}
    for name in ("clocks", "identities", "kinds", "nav", "valid", "flow_counts",
                 "account_offsets", "account_ids", "account_nav", "account_valid",
                 "wallet_offsets", "wallet_keys", "wallet_counts", "position_offsets",
                 "position_keys", "position_lots", "position_basis", "position_value",
                 "position_valid", "price_offsets", "price_keys", "price_clocks",
                 "price_revisions", "price_values"):
        buffers[name] = _array(buffers, name, widths.get(name, 1),
                               kind="f" if name in floats else "b" if name in bools else "iu")
    n = len(buffers["nav"])
    _require(2 <= n <= maximum_snapshots, "observation capacity differs")
    for name in ("clocks", "identities", "kinds", "valid", "flow_counts"):
        _require(len(buffers[name]) == n, f"{name} snapshot length differs")
    groups = dict(account=("account_ids", "account_nav", "account_valid"),
                  wallet=("wallet_keys", "wallet_counts"),
                  position=("position_keys", "position_lots", "position_basis", "position_value", "position_valid"),
                  price=("price_keys", "price_clocks", "price_revisions", "price_values"))
    # Native conceptual cells count group rows, not scalar elements or offsets.
    cells = 0
    for group, names in groups.items():
        offsets = buffers[group + "_offsets"]
        size = len(buffers[names[0]])
        _require(len(offsets) == n + 1 and offsets[0] == 0 and offsets[-1] == size
                 and np.all(offsets[1:] >= offsets[:-1]) and all(len(buffers[k]) == size for k in names),
                 f"{group} offsets/lengths differ")
        cells += size
    _require(cells <= maximum_cells, "observation conceptual-cell capacity differs")
    kinds, clocks = buffers["kinds"], buffers["clocks"]
    _require(kinds[0] == 0 and kinds[-1] == 5 and np.count_nonzero(kinds == 0) == 1
             and np.count_nonzero(kinds == 5) == 1
             and clocks[0, 0] == request.observation_plan.opening_at
             and clocks[-1, 0] == request.as_of and np.all(clocks[1:, 0] >= clocks[:-1, 0]),
             "opening/closing observation clocks differ")
    _require(tuple(map(int, clocks[kinds == 4, 0])) == tuple(request.observation_plan.grid_times),
             "requested observation grids are absent or duplicated")
    _require(not np.any(buffers["flow_counts"]), "unexpected external flow observation")
    issues = history.header.get("issues")
    _require(issues is not None and len(issues) == n and not any(issues), "valuation issues present")
    return buffers


def _slice(buffers, group, i, name):
    low, high = map(int, buffers[group + "_offsets"][i:i + 2])
    return buffers[name][low:high]


def _price(value):
    return (value.economic_at, value.available_at, value.maximum_age_ns,
            value.revision, _rational(value.value))


def _check_prices(buffers, i, prices):
    keys = _slice(buffers, "price", i, "price_keys")
    clocks = _slice(buffers, "price", i, "price_clocks")
    revisions = _slice(buffers, "price", i, "price_revisions")
    values = _slice(buffers, "price", i, "price_values")
    actual = _pairs(keys, list(zip(clocks, revisions, values, strict=True)), "price witness")
    _require(actual.keys() == prices.keys(), "committed price witness keys differ")
    for key, (economic, available, age, revision, value) in prices.items():
        clock, rev, val = actual[key]
        _require(tuple(map(int, clock)) == (economic, available, age) and int(rev) == revision
                 and isfinite(float(val)) and float(val) == float(value), "committed price clock/revision/value differs")


def _eligible(prices, key, at):
    if key not in prices:
        raise UnsupportedOraclePath(f"missing required price {key} at {at}")
    economic, available, age, _revision, value = prices[key]
    if not economic <= available <= at or age < 0 or at - economic > age or value <= 0:
        raise UnsupportedOraclePath(f"stale/unavailable required price {key} at {at}")
    return value


def _matches(state, wallet, positions, funding):
    quote = sum(wallet.get((0, 0), (0,) * 7)[:2])
    base = sum(wallet.get((0, 1), (0,) * 7)[:2])
    if (quote, base) != (state.quote + funding, state.base):
        return False
    if not positions:
        return state.lots == 0 and state.basis == 0
    lots, basis = positions[(0, 0)]
    return int(lots) == state.lots and isfinite(float(basis)) and abs(float(basis) - float(state.basis)) <= 1e-10


def audit(result, request, *, fee_rate="0.0004"):
    """Return narrow reconciliation counts; raise at the first failed check.

    UnsupportedFinancingError is a routing signal, never a successful finance
    proof. AssertionError denotes a mismatch; other UnsupportedOraclePath errors
    denote a precise unsupported scope. Neither request nor result is modified.
    """
    native = result.native
    _contract(request, native)
    rate = _rational(fee_rate)
    if rate < 0:
        raise ValueError("fee_rate must be finite and nonnegative")
    fills = _fills(native, rate)
    events, payments, entitlements = _carry(request, native, fills)
    buffers = _history(result.observation_history, request)
    chain = _WalletChain(native, request)
    states = [_State()]
    for fill in fills:
        _require(request.observation_plan.opening_at <= fill.economic <= fill.available <= request.as_of,
                 "fill outside observation horizon")
        states.append(states[-1].fill(fill))
    prices = {(0, i): _price(p) for i, p in enumerate(request.fx) if p is not None}
    prices.update({(1, i): _price(p) for i, p in enumerate(request.marks) if p is not None})
    seen, paid, cursor, funding, maximum_error = set(), set(), 0, 0, 0.0
    for i, kind in enumerate(buffers["kinds"]):
        sampled, economic, available, received = map(int, buffers["clocks"][i])
        identity, source, sequence = map(int, buffers["identities"][i])
        _require(economic <= available <= received and available <= sampled,
                 "observation event clocks differ")
        if kind not in (0, 1, 4, 5):
            raise UnsupportedOraclePath("pre/post-flow or unknown observation kind")
        if kind != 1:
            _require((economic, available, received) == (sampled,) * 3
                     and (identity, source, sequence) == (0, 0, 0), "boundary identity/clocks differ")
        else:
            _require(identity != 0 and identity not in seen, "duplicate/missing committed event identity")
            seen.add(identity)
        event = events.get(identity) if kind == 1 else None
        if event is not None:
            _require((economic, available, received, source, sequence) == (
                event.economic_at, event.available_at,
                event.available_at if event.received_at is None else event.received_at,
                event.source_id, event.source_sequence), "carry observation identity/clocks differ")
            if event.kind in ("fx", "mark"):
                identifier, age = event.payload
                key = (0 if event.kind == "fx" else 1, identifier)
                value = _rational(event.reference)
                _require(key != (0, 0) or value == 1, "USDT reporting FX must be one")
                prices[key] = (economic, available, age, event.revision, value)
            elif event.kind == "funding_entitlement":
                if available == economic:
                    _require(all(f.economic < economic for f in fills[:cursor] if f.symbol == 1),
                             "same-boundary fill preceded funding entitlement")
            else:
                entitlement, amount = payments[identity]
                _require(entitlement in seen, "payment before committed entitlement")
                funding += amount
                paid.add(entitlement)
        _check_prices(buffers, i, prices)
        wallet = _pairs(_slice(buffers, "wallet", i, "wallet_keys"),
                        [tuple(map(int, v)) for v in _slice(buffers, "wallet", i, "wallet_counts")], "wallet")
        for key, values in wallet.items():
            if values[3] or values[4]:
                raise UnsupportedFinancingError("observed principal/interest needs a literal oracle")
            _require(key in ((0, 0), (0, 1)) and not any(values[2:])
                     and min(values[:2]) >= 0, "unsupported wallet resources")
        pos_keys = _slice(buffers, "position", i, "position_keys")
        positions = _pairs(pos_keys, list(zip(_slice(buffers, "position", i, "position_lots"),
                           _slice(buffers, "position", i, "position_basis"), strict=True)), "position")
        _require(positions.keys() <= {(0, 0)}, "unexpected position key")
        low = cursor
        while low < len(fills) and fills[low].available < sampled:
            low += 1
        high = low
        if kind in (4, 5):
            while high < len(fills) and fills[high].available <= sampled:
                high += 1
            low = high
        elif kind == 1 and event is None:
            while high < len(fills) and (fills[high].economic, fills[high].available) == (economic, available):
                high += 1
        elif kind == 0 or event is not None:
            high = low = cursor
        matches = [j for j in range(low, high + 1) if _matches(states[j], wallet, positions, funding)]
        _require(bool(matches), f"wallet/position snapshot {i} differs from actual-fill/funding oracle")
        if len(matches) != 1:
            raise UnsupportedOraclePath("ambiguous same-clock actual-fill prefix")
        cursor = matches[0]
        state = states[cursor]
        _require(cursor == len(fills) or fills[cursor].available >= sampled,
                 "overdue fill absent from observation")
        chain.check(wallet, sampled, flush=kind in (4, 5))
        nav = Fraction(0)
        for currency, count in ((0, state.quote + funding), (1, state.base)):
            if count:
                nav += count * _Q * _eligible(prices, (0, currency), sampled)
        upl = None
        if state.lots:
            upl = state.lots * _LOT * (_eligible(prices, (1, 0), sampled) - state.basis)
            nav += upl * _eligible(prices, (0, 0), sampled)
        for val, valid in zip(_slice(buffers, "position", i, "position_value"),
                              _slice(buffers, "position", i, "position_valid"), strict=True):
            _require(bool(valid) == (upl is not None), "position value validity differs")
            if upl is not None:
                _near(val, upl, "position unrealized PNL")
            else:
                _require(np.isnan(val), "flat position value must be absent/NaN")
        _require(bool(buffers["valid"][i]), "invalid NAV observation")
        _near(buffers["nav"][i], nav, f"NAV snapshot {i}")
        maximum_error = max(maximum_error, abs(float(buffers["nav"][i]) - float(nav)))
        accounts = _slice(buffers, "account", i, "account_ids")
        _require(tuple(map(int, accounts)) == (0,)
                 and all(_slice(buffers, "account", i, "account_valid")), "account NAV identity/validity differs")
        _near(_slice(buffers, "account", i, "account_nav")[0], nav, "account NAV")
    _require(events.keys() <= seen and paid == entitlements.keys(), "missing committed carry/payment observations")
    _require(cursor == len(fills) and chain.cursor == len(chain.meta), "unreconciled terminal fills/postings")
    terminal_wallet = _pairs(_array(native, "balance_keys", 2),
                             [tuple(map(int, v)) for v in _array(native, "balance_counts", 7, kind="i")], "terminal wallet")
    _require(terminal_wallet == wallet, "terminal wallets differ from closing observation")
    terminal_positions = _pairs(_array(native, "position_keys", 2), list(zip(
        _array(native, "position_lots", kind="i"), _array(native, "position_basis", kind="f"), strict=True)), "terminal position")
    _require(terminal_positions == positions, "terminal position differs from closing observation")
    realized = _array(native, "position_realized_counts", kind="i")
    _require(len(realized) == len(terminal_positions) and sum(map(int, realized)) == state.realized,
             "terminal realized PNL differs from independent per-fill rounding")
    _near(native.nav, nav, "terminal NAV")
    return dict(status="RECONCILED_BOUNDED_NO_DEBT", scope="Q121_16_4_LINEAR_SPOT_PERP_NO_DEBT_V1",
                observations_checked=len(buffers["nav"]), original_fills=len(fills),
                funding_entitlements_checked=len(entitlements), funding_quote_count=funding,
                fees_quote_count=state.fees, realized_perp_quote_count=state.realized,
                terminal_quote_count=state.quote + funding, terminal_spot_count=state.base,
                terminal_perp_lots=state.lots, terminal_basis=str(state.basis), terminal_nav=float(nav),
                maximum_nav_abs_error=maximum_error, limits=list(_LIMITS))
