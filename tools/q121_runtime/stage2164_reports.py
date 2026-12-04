"""Cold Stage 2 actual reports; no matching, policy execution or loan reducer.

Callback commands below are permission bounds, not evidence that a callback
issued an order or that any requested quantity filled. Pair funding/debt must
be reconciled separately with the loan witness. ``prefixes`` is available-only.
"""
from collections import defaultdict
from dataclasses import dataclass
from fractions import Fraction

from .family164_oracle import _array, _pairs, _require
from .spot164_math import (
    Currency, CurrencyCount, SpotFee, SpotFill, SpotLeg, fill_fees,
    fill_flows, require_funded,
)
from .spot164_policy import command
from .stage2164_pair import DEFINITIONS, PairExitSetup, Q, ceil
from .stage2164_venue import VenueExitSetup, _command as venue_command

_I64_MAX = (1 << 63) - 1
_ROLES = {0: "maker", 1: "taker"}


@dataclass(frozen=True, slots=True)
class ActualFill:
    account: int
    economic: int
    available: int
    received: int
    task: int
    fill: SpotFill

    @property
    def flows(self):
        return fill_flows(self.fill)


@dataclass(frozen=True, slots=True)
class SourceCommand:
    command: object
    starts_at: int
    deadline_at: int
    order_span: int = 0
    command_span: int = 0
    callback: bool = False


def bindings(request, family):
    if family == "stat_arb_pair":
        names, accounts, bases = ("USDT", "ETH", "BTC"), (0,), (1, 2)
    elif family == "cross_exchange":
        names, accounts, bases = ("USDT", "ETH"), (0, 1), (1, 1)
    else:
        raise ValueError("Stage 2 borrowed pair/prefunded venue only")
    _require(tuple(request.accounts) == accounts and len(request.currencies) == len(names),
             "Stage 2 account/currency roster differs")
    _require(all(c.rounding == "half_even" and Fraction(c.quantum) == Fraction(1, Q)
                 for c in request.currencies), "Stage 2 currency units/rounding differ")
    if family == "cross_exchange":
        _require(not any(c.principal_limit for c in request.currencies), "venue must be prefunded without credit")
    bundle = request.order_bundle
    _require(bundle is not None and bundle.package_bundle is not None
             and not bundle.scheduled_commands and not bundle.recorded_reports
             and not bundle.fee_profiles and not bundle.definition_events
             and bundle.algorithm_bundle is None and bundle.liquidity_bundle is None,
             "bounded original package/opportunity reports required")
    currencies = tuple(Currency(name, c.quantum) for name, c in zip(names, request.currencies, strict=True))
    instruments = {b.symbol: b for b in bundle.instruments}
    _require(len(bundle.instruments) == len(instruments) == 2 and set(instruments) == {0, 1},
             "two unique Stage 2 spot symbols required")
    legs = {}
    for symbol, base in enumerate(bases):
        binding = instruments[symbol]
        _require(binding.kind == "spot" and (binding.base, binding.quote) == (base, 0)
                 and binding.maker_fees == binding.taker_fees,
                 "spot binding and identical explicit maker/taker tariffs required")
        _require(all(0 <= f.currency < len(currencies) for f in binding.taker_fees),
                 "undeclared fee currency")
        fees = tuple(SpotFee(currencies[f.currency], f.basis, f.rate, f.minimum_count)
                     for f in binding.taker_fees)
        legs[symbol] = SpotLeg(str(symbol), currencies[base], currencies[0],
            binding.quantity_quantum, binding.price_quantum, fees)
    return currencies, legs


def source_commands(request, family):
    """Registered package templates plus once-only callback permission envelopes.

    Reconstruct only immutable exit setup from the sealed request. In particular
    demand_count on a callback envelope is a maximum, never an actual fill.
    """
    bindings(request, family)
    bundle = request.order_bundle
    result, borrowed_sales = {}, []
    for plan in bundle.package_bundle.plans:
        nodes = {n.node_id: n for n in plan.nodes}
        for node in plan.nodes:
            if not hasattr(node, "command"):
                _require(family == "stat_arb_pair" and node.event.kind in ("borrow", "repay")
                         and not node.event.fees, "unsupported package financial node")
                continue
            c = node.command
            _require(c.account == plan.account and c.action == "place"
                     and c.style == "market" and c.tif == "ioc" and not c.post_only and not c.reduce_only
                     and (family != "cross_exchange" or (c.symbol == c.account and node.resource is None)),
                     "package trade account/symbol/style/resource differs")
            _require(c.task_id not in result, "duplicate source task")
            result[c.task_id] = SourceCommand(c, max(plan.starts_at, node.not_before),
                plan.deadline_at, plan.maximum_attempts + 2, plan.maximum_steps + plan.maximum_attempts + 32)
            if node.resource is not None:
                ancestor = nodes[node.resource.from_node]
                if hasattr(ancestor, "event") and ancestor.event.kind == "borrow":
                    _require(c.side == -1 and node.resource.currency == ancestor.event.payload[1],
                             "registered borrowed-base sale required")
                    borrowed_sales.append(c)
    instruments = {b.symbol: b for b in bundle.instruments}
    if family == "stat_arb_pair":
        _require(len(borrowed_sales) == 1, "one borrowed-base sale required")
        sale = borrowed_sales[0]
        b = instruments[sale.symbol]
        _require(len(b.taker_fees) == 1 and b.taker_fees[0].currency == 0
                 and b.taker_fees[0].basis == "quote_notional" and b.taker_fees[0].rate == "0.0004"
                 and b.taker_fees[0].minimum_count == 0, "registered pair buyback tariff required")
        gross = Fraction(b.quantity_quantum) * Fraction(b.price_quantum) * b.upper_price_ticks * Q
        maximum = min(b.maximum_lots, 2000 * Q // (ceil(gross) + ceil(gross * Fraction(1, 2500))))
        setup = PairExitSetup(sale.symbol, b.base, int(Fraction(b.quantity_quantum) * Q), maximum)
        callbacks = (command(1_000_000, DEFINITIONS[setup.short_symbol], 1, setup.maximum_buyback_lots),)
    else:
        entries = sorted(result.values(), key=lambda r: r.command.account)
        _require(len(entries) == 2 and tuple(r.command.account for r in entries) == (0, 1),
                 "two account-local venue entries required")
        setup = VenueExitSetup(tuple(instruments[i] for i in (0, 1)), tuple(r.command.side for r in entries))
        callbacks = tuple(venue_command(setup.exit_task_id_base + account, account, -side)
                          for account, side in enumerate(setup.entry_sides) if side)
    _require(setup.decision_at in bundle.decision_times, "registered exit decision clock absent")
    for c in callbacks:
        _require(c.task_id not in result, "callback/source task collision")
        result[c.task_id] = SourceCommand(c, setup.decision_at, request.as_of, callback=True)
    return result


def reports(native, request, family):
    order = native.order_execution
    _require(order is not None and order.reports_available and order.correction_count == 0,
             "complete original actual-fill reports required")
    currencies, legs = bindings(request, family)
    commands = source_commands(request, family)
    codes, ids, keys = _array(order, "report_codes", 2), _array(order, "report_ids", 6), _array(order, "report_keys", 2)
    times = _array(order, "report_times", 3, kind="i")
    sides = _array(order, "report_sides", kind="i")
    deltas = _array(order, "report_fill_delta_lots", kind="i")
    ticks = _array(order, "report_fill_price_ticks", kind="i")
    masks = {name: _array(order, name, width, kind="b") for name, width in (
        ("report_ids_valid", 6), ("report_keys_valid", 2), ("report_codes_valid", 2),
        ("report_sides_valid", 1), ("report_fill_price_valid", 1))}
    _require(len(codes) <= 4096 and all(len(a) == len(codes)
             for a in (ids, keys, times, sides, deltas, ticks, *masks.values())), "report lengths/capacity differ")
    report_ids = tuple(int(row[0]) for row in ids)
    _require(len(set(report_ids)) == len(report_ids) and all(0 < i <= _I64_MAX for i in report_ids),
             "duplicate or out-of-bound report identity")
    fee_ids, fee_ccy = _array(order, "report_fee_report_ids"), _array(order, "report_fee_currencies")
    fee_counts = _array(order, "report_fee_counts", kind="i")
    _require(len(fee_ids) == len(fee_ccy) == len(fee_counts) <= 4096 * 16,
             "fee column lengths/capacity differ")
    # Native fees retain one row per rule, even when currencies repeat.
    fees = defaultdict(list)
    for ident, currency, count in zip(fee_ids, fee_ccy, fee_counts, strict=True):
        ident, currency, count = int(ident), int(currency), int(count)
        _require(ident in report_ids and 0 <= currency < len(currencies) and count >= 0,
                 "orphan or undeclared fee currency")
        fees[ident].append((currency, count))
    rows, used_lots, used_quote, consumed = [], defaultdict(int), defaultdict(int), defaultdict(int)
    instruments = {b.symbol: b for b in request.order_bundle.instruments}
    for i, (kind, role) in enumerate(codes):
        _require(masks["report_ids_valid"][i, 0] and masks["report_codes_valid"][i, 0]
                 and 0 <= kind <= 10 and kind != 4, "masked/unknown report or unsupported fill correction")
        ident = report_ids[i]
        if kind != 3:
            _require(int(deltas[i]) == 0 and ident not in fees, "nonfill has fill/fee delta")
            continue
        _require(all(masks["report_ids_valid"][i, :5]) and all(masks["report_keys_valid"][i])
                 and masks["report_codes_valid"][i, 1] and masks["report_sides_valid"][i]
                 and masks["report_fill_price_valid"][i] and int(role) in _ROLES, "masked actual fill/role")
        symbol, account = map(int, keys[i])
        economic, available, received = map(int, times[i])
        _report, order_id, task, command_id, revision = map(int, ids[i, :5])
        side, lots, tick = int(sides[i]), int(deltas[i]), int(ticks[i])
        _require(task in commands and symbol in legs and account in request.accounts and side in (-1, 1)
                 and lots > 0 and tick > 0
                 and request.observation_plan.opening_at <= economic <= available <= received <= request.as_of,
                 "invalid actual fill account/symbol/task/clock")
        source = commands[task]
        c, binding = source.command, instruments[symbol]
        _require((c.account, c.symbol, c.side, c.revision_id) == (account, symbol, side, revision)
                 and source.starts_at <= economic <= source.deadline_at,
                 "actual fill differs from source binding/activation")
        _require(c.order_id <= order_id <= c.order_id + source.order_span
                 and c.command_id <= command_id <= c.command_id + source.command_span,
                 "actual order/command outside reserved source range")
        _require(binding.lower_price_ticks <= tick <= binding.upper_price_ticks and lots <= binding.maximum_lots,
                 "actual fill exceeds frozen symbol bounds")
        used_lots[task] += lots
        if c.demand_unit == "lots":
            _require(used_lots[task] <= c.demand_count, "cumulative source/callback lots exceeded")
        if source.callback and family == "cross_exchange":
            entered = sum(r.fill.lots for r in rows if r.account == account and not commands[r.task].callback
                          and r.received <= source.starts_at)
            _require(used_lots[task] <= entered, "venue exit exceeds received actual local entry lots")
        fill = SpotFill(str(ident), legs[symbol], "buy" if side == 1 else "sell", lots, tick)
        expected = [(currencies.index(f.currency), f.count) for f in fill_fees(fill) if f.count]
        actual = fees.pop(ident, [])
        _require(sorted(expected) == sorted((k, v) for k, v in actual if v),
                 "actual fee differs from independent per-rule/per-fill rounding")
        if c.demand_unit != "lots":
            _require(c.demand_unit in ("quote_notional", "quote_fee_inclusive"), "unsupported source demand unit")
            used_quote[task] += fill.leg.quote.count(
                lots * fill.leg.quantity_quantum * tick * fill.leg.price_quantum)
            if c.demand_unit == "quote_fee_inclusive":
                used_quote[task] += sum(v for k, v in expected if currencies[k] == fill.leg.quote)
            _require(used_quote[task] <= c.demand_count, "cumulative source quote demand exceeded")
        # Exchange matching need not wait for client receipt of the quote.
        matching = [o for o in request.order_bundle.opportunities if o.symbol == symbol
            and o.side == side and o.price_ticks == tick and o.role == _ROLES[int(role)]
            and o.economic_at <= o.available_at <= economic
            and economic - o.economic_at <= o.maximum_age_ns]
        _require(len(matching) == 1, "actual fill has no unique registered finite opportunity")
        opportunity = matching[0]
        consumed[opportunity.liquidity_id] += lots
        _require(consumed[opportunity.liquidity_id] <= opportunity.lots, "shared opportunity capacity exceeded")
        rows.append(ActualFill(account, economic, available, received, task, fill))
    _require(not fees and len(rows) == order.original_fill_count, "unreconciled fill/fee lineage")
    _require(all(a.economic <= b.economic and a.available <= b.available and a.received <= b.received
                 for a, b in zip(rows, rows[1:])), "out-of-order actual fill observations")
    if family == "cross_exchange":
        opening = {(a, c): buckets[0] for a, c, buckets in request.opening_balances}
        _require(len(opening) == len(request.opening_balances)
                 and all(not any(b[1:]) for _a, _c, b in request.opening_balances),
                 "available-only local opening wallets required")
        prefixes(rows, currencies, opening)
    return currencies, tuple(rows), resources(rows, request, currencies, native)


def _borrow_output(native, plan, ancestor, package, actual):
    account, currency, requested = ancestor.event.payload
    _require(account == plan.account and ancestor.event.kind == "borrow" and not ancestor.event.fees,
             "only fee-free actual base borrowing can fund this financial ancestor")
    ids = _array(package, "trace_ids", 3)
    valid = _array(package, "trace_valid", 3, kind="b")
    values = _array(package, "trace_values", 2, kind="i")
    kinds = package.trace_kinds
    _require(kinds is not None and len(ids) == len(valid) == len(values) == len(kinds) <= 4096,
             "complete bounded financial ancestor traces required")
    effective = [tuple(map(int, v)) for key, mask, v, kind in zip(ids, valid, values, kinds, strict=True)
                 if tuple(map(int, key[:2])) == (plan.package_id, ancestor.node_id)
                 and all(mask[:2]) and kind == "FINANCIAL_EFFECTIVE"]
    _require(len(effective) <= 1, "duplicate financial ancestor effect")
    if not effective:
        _require(int(actual[6]) == 0, "attempted borrow has no actual financial effect trace")
        return 0, None
    (at, count), = effective
    _require(int(actual[6]) == 1 and max(plan.starts_at, ancestor.not_before) <= at <= plan.deadline_at
             and count == requested,
             "financial ancestor activation/request differs")
    feedback = [int(v[0]) for key, mask, v, kind in zip(ids, valid, values, kinds, strict=True)
                if tuple(map(int, key[:2])) == (plan.package_id, ancestor.node_id)
                and all(mask[:2]) and kind == "FINANCIAL_FEEDBACK"]
    _require(len(feedback) <= 1 and all(t >= at for t in feedback), "invalid financial ancestor feedback")
    available = at if plan.locus == "native" else (feedback[0] if feedback else None)
    traces = _array(native, "carry_trace", 9, kind="i")
    candidates = [tuple(map(int, r)) for r in traces if tuple(map(int, r[1:5])) == (at, at, account, currency)
                  and int(r[7]) == requested]
    _require(len(candidates) <= 1, "ambiguous actual borrow lineage")
    if not candidates:
        return 0, available
    trace, = candidates
    ident, _economic, _available, _account, _currency, _eligible, amount, _requested, disposition = trace
    _require(0 < ident <= _I64_MAX and ((disposition == 0 and amount == requested)
             or (disposition == 3 and amount == 0)), "actual borrow amount/disposition differs")
    meta = _array(native, "posting_metadata", 7, kind="i")
    counts = _array(native, "posting_counts", 2, kind="i")
    _require(len(meta) == len(counts), "borrow posting lengths differ")
    # Carry operation V1 has a distinct namespace: base + event*16 + slot.
    # This bounded first draw has no pre-existing principal/accrual or fees,
    # so its Borrow is slot zero. Bind identity before checking amounts.
    operation = (1 << 62) + ident * 16
    _require(operation <= _I64_MAX, "borrow operation identity outside signed output range")
    deltas = defaultdict(int)
    for m, (before, after) in zip(meta, counts, strict=True):
        if int(m[0]) == operation or int(m[1]) == operation:
            _require(int(m[0]) == int(m[1]) == operation, "borrow operation/source identity differs")
            _require(tuple(map(int, m[2:6])) == (at, at, account, currency), "borrow posting scope differs")
            deltas[int(m[6])] += int(after) - int(before)
    _require(deltas[0] == deltas[3] == amount and all(v == 0 for k, v in deltas.items() if k not in (0, 3)),
             "actual borrow base/principal postings differ")
    return amount, available


def resources(rows, request, currencies, native):
    resources_needed = [(p, n) for p in request.order_bundle.package_bundle.plans
                        for n in p.nodes if n.resource is not None]
    if not resources_needed:
        return []
    package = native.order_execution.packages
    _require(package is not None and package.audit_available and package.schema_version == 1,
             "actual native package resource audit required")
    leg_ids, leg_values = _array(package, "leg_ids", 2), _array(package, "leg_values", 8, kind="i")
    actual = _pairs(leg_ids, leg_values, "package leg")
    by_task, allocations, checked = defaultdict(list), defaultdict(int), []
    for row in rows:
        by_task[row.task].append(row)
    for plan, node in resources_needed:
        resource = node.resource
        nodes = {n.node_id: n for n in plan.nodes}
        _require(resource.from_node in nodes and resource.account == plan.account
                 and 0 <= resource.currency < len(currencies), "resource ancestor/account/currency differs")
        ancestor = nodes[resource.from_node]
        ancestor_key = (plan.package_id, ancestor.node_id)
        _require(ancestor_key in actual, "missing actual package ancestor leg")
        consumer = by_task[node.command.task_id]
        currency = currencies[resource.currency]
        if hasattr(ancestor, "command"):
            source = by_task[ancestor.command.task_id]
            _require(int(actual[ancestor_key][2]) == sum(r.fill.lots for r in source),
                     "package actual ancestor fill lots differ")
            output = sum(f.count for row in source for f in row.flows if f.currency == currency)
            available = max((r.received for r in source), default=None)
        else:
            _require(ancestor.event.payload[:2] == (resource.account, resource.currency),
                     "borrow ancestor must supply the actual resource base")
            output, available = _borrow_output(native, plan, ancestor, package, actual[ancestor_key])
        _require(not consumer or (available is not None and available <= min(r.economic for r in consumer)),
                 "consumer spent unavailable predecessor output")
        key = (plan.package_id, node.node_id)
        _require(key in actual, "missing actual package resource leg")
        values = actual[key]
        allocated, attempts = int(values[7]), int(values[6])
        _require(0 <= attempts <= plan.maximum_attempts and (not consumer or attempts > 0),
                 "actual package consumer attempt bound differs")
        ceiling = min(resource.maximum_count, max(output, 0) * resource.numerator // resource.denominator)
        _require(0 <= allocated <= ceiling and (not attempts and not allocated or allocated == ceiling),
                 "native resource allocation differs from actual ancestor ceiling")
        allocations[plan.package_id, resource.from_node, resource.account, resource.currency] += allocated
        _require(allocations[plan.package_id, resource.from_node, resource.account, resource.currency] <= max(output, 0),
                 "ancestor output oversubscribed")
        _require(int(values[2]) == sum(r.fill.lots for r in consumer), "package actual fill lots differ")
        debit = -sum(f.count for row in consumer for f in row.flows if f.currency == currency)
        _require(0 <= debit <= allocated, "actual net resource debit exceeds predecessor allocation")
        checked.append(dict(package=plan.package_id, node=node.node_id, account=resource.account,
            currency=currency.code, actual_predecessor_net_count=output, allocated_ceiling_count=ceiling,
            native_allocated_count=allocated, actual_consumer_debit_count=debit, retained_count=allocated - debit))
    return checked


def prefixes(rows, currencies, opening):
    """Available-only {(account, currency_index): count} snapshots and fees.

    Missing currencies are zero, never other-wallet credit. Pair loan cashflows
    require the separate loan witness, not a fill-only opening-wallet prefix.
    """
    counts, totals = dict(opening), defaultdict(int)
    _require(all(a in (0, 1) and 0 <= c < len(currencies) and type(v) is int and v >= 0
                 for (a, c), v in counts.items()), "invalid local opening counts")
    states = [dict(counts)]
    for row in rows:
        available = tuple(CurrencyCount(currency, counts.get((row.account, i), 0))
                          for i, currency in enumerate(currencies))
        for flow in require_funded(row.fill, available):
            key = (row.account, currencies.index(flow.currency))
            counts[key] = counts.get(key, 0) + flow.count
        for fee in fill_fees(row.fill):
            totals[row.account, currencies.index(fee.currency)] += fee.count
        states.append(dict(counts))
    return states, dict(totals)
