"""Cold shared-spot actual-output arithmetic; never matching or execution.

One account, USDT/ETH/BTC (1e-8), existing quote debt and static locked cash.
Supplied fills alone determine trading flows; supplied carry identities alone
advance the exact loan cursor. PostingChain checks structural reservations, NOT
independent margin admission. Callback IDs below are permission envelopes, not
proof of commands issued or of the received-state policy (audited separately).
"""
from collections import defaultdict
from fractions import Fraction

import numpy as np

from .family164_oracle import (
    _array, _check_prices, _eligible, _history, _near, _pairs, _price, _require, _slice,
)
from .spot164_math import Currency, SpotFee, SpotFill, SpotLeg, fill_fees
from .stage2164_loan import DAY_NS, YEAR_NS, LoanFact, LoanPoint, LoanTerms, evaluate
from .stage2164_native_oracle import PostingChain, fill_prefixes
from .stage2164_reports import ActualFill

__all__ = ("audit", "reports")
Q = 100_000_000
_PRINCIPAL = 500 * Q
_BUDGET = 2000 * Q
_ROLES = {0: "maker", 1: "taker"}


def _scope(request):
    _require(request.accounts == (0,) and type(request.accounts[0]) is int
             and len(request.currencies) == 3 and request.reporting_currency == 0
             and not request.instruments and not request.marks and not request.operations
             and not request.opening_positions and not request.opening_reservations
             and not request.opening_transfer_claims and request.product_bundle is None,
             "bounded account-0 shared spot scope required")
    _require(all(c.quantum == "0.00000001" and c.rounding == "half_even"
                 and c.principal_limit == (_PRINCIPAL if i == 0 else 0)
                 for i, c in enumerate(request.currencies)), "shared currency units/credit differ")
    currencies = tuple(Currency(n, c.quantum) for n, c in
                       zip(("USDT", "ETH", "BTC"), request.currencies, strict=True))
    opening = {}
    for a, c, buckets in request.opening_balances:
        _require(type(a) is int and a == 0 and type(c) is int and c in (0, 1, 2)
                 and (a, c) not in opening and len(buckets) == 7
                 and all(type(v) is int and v >= 0 for v in buckets), "invalid shared opening wallet")
        opening[a, c] = tuple(buckets)
    zero = (0,) * 7
    quote, eth, btc = (opening.get((0, c), zero) for c in range(3))
    _require(quote[1] == 0 and quote[2] in (0, 15000 * Q)
             and quote[3:] == (_PRINCIPAL, 0, 0, 0)
             and eth == (Q // 2, 0, 0, 0, 0, 0, 0) and btc == zero,
             "opening inventory, static lock or existing debt differs")
    plan, bundle = request.observation_plan, request.order_bundle
    _require(plan is not None and plan.capture_events is True and bundle is not None
             and bundle.package_bundle is None and not bundle.scheduled_commands
             and not bundle.recorded_reports and not bundle.fee_profiles and not bundle.definition_events
             and bundle.algorithm_bundle is None and bundle.liquidity_bundle is None,
             "ordinary callback orders and full event observations required")
    times = tuple(bundle.decision_times)
    _require(len(times) == 5 and all(type(v) is int for v in times)
             and all(a < b for a, b in zip(times, times[1:]))
             and times[0] == plan.opening_at == bundle.started_at and times[-1] == request.as_of,
             "registered shared decision/horizon clocks differ")
    _require(len(request.fx) == 3 and all(p is not None for p in request.fx), "three explicit opening FX required")
    prices = {(0, c): _price(p) for c, p in enumerate(request.fx)}
    _require(_eligible(prices, (0, 0), times[0]) == 1, "reporting currency FX differs")
    net = sum(((sum(v[:3]) - sum(v[3:5])) * currencies[c].quantum
               * _eligible(prices, (0, c), times[0]) for (a, c), v in opening.items()), Fraction(0))
    _require(net == 20000, "opening net capital must be 20000, not gross cash")
    instruments = {b.symbol: b for b in bundle.instruments}
    _require(len(bundle.instruments) == len(instruments) == 2 and set(instruments) == {0, 1},
             "two unique shared spot symbols required")
    legs = {}
    for symbol, quantum in enumerate(("0.0001", "0.000001")):
        b = instruments[symbol]
        _require(b.kind == "spot" and b.base == symbol + 1 and b.quote == 0
                 and b.quantity_quantum == quantum and b.price_quantum == "0.01"
                 and b.maker_fees == b.taker_fees and len(b.taker_fees) == 1,
                 "shared spot binding/units/tariff differs")
        fee, = b.taker_fees
        _require((fee.currency, fee.basis, fee.rate, fee.minimum_count)
                 == (0, "quote_notional", "0.0004", 0), "explicit shared quote tariff required")
        legs[symbol] = SpotLeg(str(symbol), currencies[symbol + 1], currencies[0], quantum, "0.01",
                              (SpotFee(currencies[0], fee.basis, fee.rate),))
    return currencies, legs, opening, times


def reports(native, request):
    """Read original fills; bounds do not stand in for actual callback readback."""
    currencies, legs, _opening, times = _scope(request)
    opening, entry, cancel, exit_at, end = times
    order = native.order_execution
    _require(order is not None and order.reports_available and order.correction_count == 0,
             "complete original shared reports required")
    columns = {n: _array(order, n, w, kind=k) for n, w, k in (
        ("report_codes", 2, "iu"), ("report_ids", 6, "iu"), ("report_keys", 2, "iu"),
        ("report_times", 3, "i"), ("report_sides", 1, "i"),
        ("report_fill_delta_lots", 1, "i"), ("report_fill_price_ticks", 1, "i"),
        ("report_ids_valid", 6, "b"), ("report_keys_valid", 2, "b"),
        ("report_codes_valid", 2, "b"), ("report_sides_valid", 1, "b"),
        ("report_fill_price_valid", 1, "b"))}
    n = len(columns["report_codes"])
    _require(n <= 4096 and all(len(v) == n for v in columns.values()), "shared report lengths/capacity differ")
    ids = tuple(int(row[0]) for row in columns["report_ids"])
    _require(len(set(ids)) == n and all(0 < v < 1 << 63 for v in ids), "duplicate/invalid shared report ID")
    fees = defaultdict(list)
    fee_ids, fee_ccy = (_array(order, n) for n in ("report_fee_report_ids", "report_fee_currencies"))
    fee_counts = _array(order, "report_fee_counts", kind="i")
    _require(len(fee_ids) == len(fee_ccy) == len(fee_counts) <= 4096, "shared fee lengths/capacity differ")
    for ident, currency, count in zip(fee_ids, fee_ccy, fee_counts, strict=True):
        _require(int(ident) in ids and 0 <= int(currency) < 3 and int(count) >= 0, "orphan/invalid shared fee")
        fees[int(ident)].append((int(currency), int(count)))
    quotes = request.order_bundle.opportunities
    _require(len({o.event_id for o in quotes}) == len(quotes)
             and len({o.liquidity_id for o in quotes}) == len(quotes), "duplicate finite opportunity identity")
    bindings = {b.symbol: b for b in request.order_bundle.instruments}
    used_quote, used_lots, consumed, fills = defaultdict(int), defaultdict(int), defaultdict(int), []
    for i, (kind, role) in enumerate(columns["report_codes"]):
        ident = ids[i]
        economic, available, received = map(int, columns["report_times"][i])
        _require(columns["report_ids_valid"][i, 0] and columns["report_codes_valid"][i, 0]
                 and 0 <= kind <= 10 and kind != 4
                 and opening <= economic <= available <= received <= end,
                 "masked/unknown/corrected shared report or invalid clock")
        if kind != 3:
            _require(int(columns["report_fill_delta_lots"][i]) == 0 and ident not in fees,
                     "nonfill/cancellation has fill or fee delta")
            continue
        _require(all(columns["report_ids_valid"][i, :5]) and all(columns["report_keys_valid"][i])
                 and columns["report_codes_valid"][i, 1] and columns["report_sides_valid"][i]
                 and columns["report_fill_price_valid"][i] and int(role) in _ROLES, "masked shared fill/role")
        _report, order_id, task, command_id, revision = map(int, columns["report_ids"][i, :5])
        symbol, account = map(int, columns["report_keys"][i])
        side, lots, tick = (int(columns[name][i]) for name in
                            ("report_sides", "report_fill_delta_lots", "report_fill_price_ticks"))
        _require(task in (201, 202, 401, 402) and symbol == task % 100 - 1 and account == 0
                 and (order_id, revision) == (task * 256, 1)
                 and side == (1 if task < 400 else -1) and lots > 0,
                 "shared fill differs from bounded callback identity/side")
        if command_id != task * 256:
            from .shared164_provenance import pending_cancel
            pending_cancel(order, request, task=task, order_id=order_id, command_id=command_id,
                revision=revision, account=account, symbol=symbol, side=side,
                economic=economic, available=available, received=received)
        b = bindings[symbol]
        _require(b.lower_price_ticks <= tick <= b.upper_price_ticks and lots <= b.maximum_lots,
                 "shared fill outside frozen symbol bounds")
        used_lots[task] += lots
        _require(used_lots[task] <= b.maximum_lots, "cumulative shared source lot limit exceeded")
        if side == 1:
            _require(entry <= economic <= cancel + request.order_bundle.profile.cancel_latency_ns,
                     "buy outside entry/cancel permission window")
        else:
            _require(exit_at <= economic <= end, "sell precedes exit permission window")
            bought = sum(f.fill.lots for f in fills if f.task == 201 + symbol and f.received <= economic)
            _require(used_lots[task] <= bought, "sell exceeds received acquired lots; opening inventory is protected")
        fill = SpotFill(str(ident), legs[symbol], "buy" if side == 1 else "sell", lots, tick)
        expected = [(currencies.index(f.currency), f.count) for f in fill_fees(fill) if f.count]
        _require(sorted(expected) == sorted((c, v) for c, v in fees.pop(ident, []) if v),
                 "shared fee differs from per-fill half-even oracle")
        if side == 1:
            used_quote[task] += fill.leg.quote.count(lots * fill.leg.quantity_quantum * tick * fill.leg.price_quantum)
            used_quote[task] += sum(v for c, v in expected if c == 0)
            _require(used_quote[task] <= _BUDGET, "cumulative fee-inclusive 2000 quote budget exceeded")
        matching = [o for o in quotes if (o.symbol, o.side, o.price_ticks, o.role)
                    == (symbol, side, tick, _ROLES[int(role)])
                    and o.economic_at <= o.available_at <= economic
                    and economic - o.economic_at <= o.maximum_age_ns]
        _require(len(matching) == 1, "fill has no unique exchange-available finite opportunity")
        opportunity, = matching
        consumed[opportunity.liquidity_id] += lots
        _require(consumed[opportunity.liquidity_id] <= opportunity.lots, "shared opportunity capacity exceeded")
        fills.append(ActualFill(0, economic, available, received, task, fill))
    _require(not fees and len(fills) == order.original_fill_count, "unreconciled shared fill/fee lineage")
    _require(all(a.economic <= b.economic and a.available <= b.available and a.received <= b.received
                 for a, b in zip(fills, fills[1:])), "out-of-order shared actual fills")
    return currencies, tuple(fills)


def _carry(request, native, currency):
    events = tuple(request.carry_bundle.events)
    by_id = {e.event_id: e for e in events}
    _require(len(by_id) == len(events) and all(type(e.event_id) is int and 0 < e.event_id < 1 << 56
             for e in events), "duplicate/out-of-range shared carry identity")
    opening, end = request.observation_plan.opening_at, request.as_of
    terms = [e for e in events if e.kind == "borrow_terms"]
    _require(len(terms) == 1, "one opening quote terms vintage required")
    term, = terms
    _require(term.payload[:6] == (0, 0, YEAR_NS, 0, _PRINCIPAL, 0) and len(term.payload) == 7
             and term.rate == "0.05" and term.law == "nominal_apr"
             and term.economic_at == term.available_at == opening,
             "opening simple 5% Actual/365 finite terms differ")
    loan_terms = LoanTerms(currency, opening, term.payload[6], _PRINCIPAL, _PRINCIPAL)
    initial = LoanPoint(currency, opening, loan_terms, opening, _PRINCIPAL)
    point, effects, expected, accruals = initial, {}, {}, []
    for e in events:
        _require(e.kind in ("fx", "borrow_terms", "accrue") and not e.fees and not e.revision
                 and not e.causes and opening <= e.available_at <= end
                 and e.economic_at <= e.available_at <= (e.available_at if e.received_at is None else e.received_at) <= end,
                 "unsupported/revised shared carry or clock")
        if e.kind == "fx":
            _require(len(e.payload) == 2 and e.payload[0] in (1, 2) and e.payload[1] >= 0
                     and Fraction(e.reference) > 0, "shared FX source/currency differs")
            expected[e.event_id] = (e.event_id, e.economic_at, e.available_at, -1, e.payload[0], 0, 0, 0, 1)
            continue
        _require(e.economic_at == e.available_at and e.received_at in (None, e.available_at),
                 "on-time quote debt facts required")
        if e.kind == "accrue":
            _require(e.payload == (0, 0, 0) and (e.rate, e.reference, e.law) == ("0", "0", "per_period"),
                     "only noncapitalizing quote accrual supported")
            accruals.append(e.economic_at)
        fact = LoanFact(str(e.event_id), e.economic_at, "terms" if e is term else "accrue",
                        terms=loan_terms if e is term else None)
        effect, = evaluate(point, (fact,), as_of_ns=e.economic_at)
        effects[e.event_id] = effect
        expected[e.event_id] = (e.event_id, e.economic_at, e.available_at, 0, 0,
            _PRINCIPAL if e.kind == "accrue" else 0, effect.accrued_count, 0, 1 if e is term else 0)
        point = effect.point
    _require(tuple(accruals) == tuple(range(opening + DAY_NS, end, DAY_NS)) + (end,),
             "daily and terminal accrual boundaries differ")
    trace = _array(native, "carry_trace", 9, kind="i")
    rows = {int(row[0]): tuple(map(int, row)) for row in trace}
    _require(len(rows) == len(trace) and rows == expected, "shared carry trace differs from exact source/loan oracle")
    _loan_postings(native, effects, by_id)
    return by_id, initial, effects


def _loan_postings(native, effects, events):
    # V1 derives operation/source IDs from the supplied event ID, never amount.
    expected = {(1 << 62) + ident * 16: (events[ident], effect)
                for ident, effect in effects.items() if effect.accrued_count}
    meta, counts = _array(native, "posting_metadata", 7, kind="i"), _array(native, "posting_counts", 2, kind="i")
    _require(len(meta) == len(counts), "shared posting lengths differ")
    seen = set()
    for row, (before, after) in zip(meta, counts, strict=True):
        op, source, economic, available, account, currency, bucket = map(int, row)
        _require(bucket != 3, "existing principal cannot be drawn, repaid or capitalized")
        if bucket != 4 and op not in expected and source not in expected:
            continue
        _require(op == source and op in expected and op not in seen,
                 "interest posting has no unique source-bound carry operation")
        event, effect = expected[op]
        _require((economic, available, account, currency, bucket)
                 == (event.economic_at, event.available_at, 0, 0, 4)
                 and int(before) == effect.before.interest_count and int(after) == effect.point.interest_count,
                 "source-bound interest posting clock/count differs")
        seen.add(op)
    _require(seen == expected.keys(), "missing source-bound interest postings")


def audit(result, request):
    """Reconcile all supplied snapshots and terminal counts without mutation."""
    currencies, _legs, opening, _times = _scope(request)
    native = result.native
    _require(not np.asarray(native.transfer_claims).size and not np.asarray(native.capital_flows).size
             and not native.carry_pending_events and not native.carry_rejected and not native.carry_shortfalls,
             "unexpected shared carry/transfer/flow outcome")
    for name in ("position_keys", "position_lots", "position_basis", "position_realized_counts"):
        _require(not np.asarray(getattr(native, name)).size, "derivative outside shared spot scope")
    currencies, fills = reports(native, request)
    keys, states, fees = fill_prefixes(request, fills, currencies)
    events, point, effects = _carry(request, native, currencies[0])
    b, chain = _history(result.observation_history, request), PostingChain(native, request)
    prices = {(0, c): _price(p) for c, p in enumerate(request.fx)}
    seen, cursor, interest_total, maximum_error = set(), 0, 0, 0.0
    wallet, nav = {}, Fraction(0)
    for i, kind in enumerate(b["kinds"]):
        sampled, economic, available, received = map(int, b["clocks"][i])
        identity, source, sequence = map(int, b["identities"][i])
        _require(economic <= available <= received and available <= sampled and kind in (0, 1, 4, 5),
                 "unsupported shared observation clock/kind")
        event = None
        if kind == 1:
            _require(identity > 0 and identity not in seen, "duplicate/missing committed shared identity")
            seen.add(identity)
            event = events.get(identity)
            if event is not None:
                _require((economic, available, received, source, sequence) == (
                    event.economic_at, event.available_at,
                    event.available_at if event.received_at is None else event.received_at,
                    event.source_id, event.source_sequence), "shared event source/clock differs")
                if event.kind == "fx":
                    prices[0, event.payload[0]] = (economic, available, event.payload[1],
                                                  event.revision, Fraction(event.reference))
                else:
                    effect = effects[identity]
                    _require(point == effect.before, "missing/unordered debt observation")
                    point = effect.point
                    interest_total += effect.accrued_count
        else:
            _require((economic, available, received) == (sampled,) * 3
                     and (identity, source, sequence) == (0, 0, 0), "shared boundary identity/clock differs")
        _check_prices(b, i, prices)
        wallet = _pairs(_slice(b, "wallet", i, "wallet_keys"),
            [tuple(map(int, v)) for v in _slice(b, "wallet", i, "wallet_counts")], "shared wallet")
        for (a, c), v in wallet.items():
            _require(a == 0 and c in (0, 1, 2) and min(v) >= 0 and not any(v[5:])
                     and v[2] == opening.get((a, c), (0,) * 7)[2]
                     and v[3:5] == ((point.principal_count, point.interest_count) if c == 0 else (0, 0)),
                     "observed shared debt/static lock/claim differs")
        _require(not _slice(b, "position", i, "position_keys").size, "observed derivative in shared spot scope")
        actual = tuple(sum(wallet.get(k, (0,) * 7)[:2]) for k in keys)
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
        else:
            low = high = cursor
        matches = [j for j in range(low, high + 1) if states[j] == actual]
        _require(len(matches) == 1, f"snapshot {i} missing/ambiguous shared actual-fill prefix")
        cursor = matches[0]
        _require(min(actual) >= 0 and (cursor == len(fills) or fills[cursor].available >= sampled),
                 "unfunded or overdue shared actual fill")
        chain.check(wallet, sampled, flush=kind in (4, 5))
        nav = sum(((count + opening.get(k, (0,) * 7)[2] - (point.debt_count if k[1] == 0 else 0))
            * currencies[k[1]].quantum * _eligible(prices, (0, k[1]), sampled)
            for k, count in zip(keys, actual, strict=True)), Fraction(0))
        _require(bool(b["valid"][i]), "invalid shared native NAV")
        _near(b["nav"][i], nav, f"shared NAV {i}")
        maximum_error = max(maximum_error, abs(float(b["nav"][i]) - float(nav)))
        _require(tuple(map(int, _slice(b, "account", i, "account_ids"))) == (0,)
                 and all(_slice(b, "account", i, "account_valid")), "shared account roster/validity differs")
        _near(_slice(b, "account", i, "account_nav")[0], nav, "shared account NAV")
    _require(events.keys() <= seen and cursor == len(fills) and chain.cursor == len(chain.meta),
             "unreconciled terminal shared facts")
    terminal = _pairs(_array(native, "balance_keys", 2),
        [tuple(map(int, v)) for v in _array(native, "balance_counts", 7, kind="i")], "terminal shared wallet")
    _require(terminal == wallet, "terminal shared wallet differs from closing snapshot")
    _near(native.nav, nav, "terminal shared NAV")
    return dict(status="RECONCILED_STAGE3_SHARED_COUNTS_LOAN_AND_NAV", family="portfolio",
        observations_checked=len(b["nav"]), original_fills=len(fills), terminal_nav=float(nav),
        maximum_nav_abs_error=maximum_error,
        terminal_wallet_counts={f"{a}/{currencies[c].code}": list(v) for (a, c), v in sorted(wallet.items())},
        fees_currency_counts={c.code: n for c, n in zip(currencies, fees, strict=True)},
        principal_count=point.principal_count, interest_count=point.interest_count,
        accrued_interest_count=interest_total,
        limits=["Observed reservation continuity, not independent risk/admission sizing",
            "Callback permission envelopes only; actual received-state behavior needs separate readback",
            "Finite exchange-available opportunity compatibility, not an independent matcher or venue calibration",
            "Same-clock dispatch requires a unique monotone fill prefix; no standalone-equity composition"])
