"""Cold actual-report spot flows and package resource ceilings; no execution."""
from collections import defaultdict
from dataclasses import dataclass
from fractions import Fraction

from .family164_oracle import _array, _require
from .spot164_math import Currency, CurrencyCount, SpotFee, SpotFill, SpotLeg, fill_fees, fill_flows
from .spot164_request import definitions


@dataclass(frozen=True, slots=True)
class ActualFill:
    economic: int
    available: int
    received: int
    task: int
    fill: SpotFill


def bindings(request, family):
    names, _ = definitions(family)
    currencies = tuple(Currency(name, c.quantum) for name, c in zip(names, request.currencies, strict=True))
    legs = {}
    for binding in request.order_bundle.instruments:
        _require(binding.kind == "spot" and binding.maker_fees == binding.taker_fees,
                 "oracle requires spot and identical explicitly supplied maker/taker tariffs")
        fees = tuple(SpotFee(currencies[f.currency], f.basis, f.rate, f.minimum_count) for f in binding.taker_fees)
        legs[binding.symbol] = SpotLeg(str(binding.symbol), currencies[binding.base], currencies[binding.quote],
            binding.quantity_quantum, binding.price_quantum, fees)
    return currencies, legs


def reports(native, request, family):
    order = native.order_execution
    _require(order is not None and order.reports_available and order.correction_count == 0,
             "complete original actual-fill reports required")
    currencies, legs = bindings(request, family)
    codes, ids, keys = _array(order, "report_codes", 2), _array(order, "report_ids", 6), _array(order, "report_keys", 2)
    times, sides = _array(order, "report_times", 3, kind="i"), _array(order, "report_sides", kind="i")
    deltas, ticks = _array(order, "report_fill_delta_lots", kind="i"), _array(order, "report_fill_price_ticks", kind="i")
    masks = {n: _array(order, n, w, kind="b") for n, w in (("report_ids_valid", 6),
        ("report_keys_valid", 2), ("report_codes_valid", 2), ("report_sides_valid", 1), ("report_fill_price_valid", 1))}
    _require(len(codes) <= 4096 and len({int(row[0]) for row in ids}) == len(ids)
             and all(len(a) == len(codes) for a in (ids, keys, times, sides, deltas, ticks, *masks.values())),
             "report lengths/IDs/capacity differ")
    fee_ids = _array(order, "report_fee_report_ids")
    fee_ccy, fee_counts = _array(order, "report_fee_currencies"), _array(order, "report_fee_counts", kind="i")
    _require(len(fee_ids) == len(fee_ccy) == len(fee_counts), "fee column lengths differ")
    fees = defaultdict(dict)
    for ident, currency, count in zip(fee_ids, fee_ccy, fee_counts, strict=True):
        ident, currency, count = int(ident), int(currency), int(count)
        _require(0 <= currency < len(currencies) and currency not in fees[ident], "duplicate or undeclared fee currency")
        fees[ident][currency] = count
    tasks = {node.command.task_id: (p, node) for p in request.order_bundle.package_bundle.plans for node in p.nodes}
    rows = []
    for i, (code, _role) in enumerate(codes):
        _require(code != 4, "fill corrections are outside this bounded oracle")
        if code != 3:
            _require(int(deltas[i]) == 0 and int(ids[i, 0]) not in fees, "nonfill has fill/fee delta")
            continue
        _require(all(masks["report_ids_valid"][i, :3]) and all(masks["report_keys_valid"][i])
                 and masks["report_codes_valid"][i, 0] and masks["report_sides_valid"][i]
                 and masks["report_fill_price_valid"][i], "masked actual fill")
        symbol, account = map(int, keys[i])
        economic, available, received = map(int, times[i])
        task, side, lots, tick = int(ids[i, 2]), int(sides[i]), int(deltas[i]), int(ticks[i])
        _require(task in tasks and symbol in legs and account == 0 and side in (-1, 1)
                 and lots > 0 and tick > 0 and economic <= available <= received <= request.as_of, "invalid actual fill")
        plan, node = tasks[task]
        _require((node.command.symbol, node.command.side) == (symbol, side)
                 and plan.starts_at <= node.not_before <= economic <= plan.deadline_at,
                 "actual fill differs from sealed policy binding/activation")
        _require(node.command.order_id <= int(ids[i, 1]) <= node.command.order_id+plan.maximum_attempts+2,
                 "actual order outside reserved template range")
        fill = SpotFill(str(int(ids[i, 0])), legs[symbol], "buy" if side == 1 else "sell", lots, tick)
        expected = defaultdict(int)
        for fee in fill_fees(fill):
            expected[currencies.index(fee.currency)] += fee.count
        actual = fees.pop(int(ids[i, 0]), {})
        _require({k: v for k, v in expected.items() if v} == {k: v for k, v in actual.items() if v},
                 "actual fee differs from independent per-fill/currency rounding")
        rows.append(ActualFill(economic, available, received, task, fill))
    _require(not fees and len(rows) == order.original_fill_count, "unreconciled fill/fee lineage")
    _require(all(a.economic <= b.economic and a.available <= b.available for a, b in zip(rows, rows[1:])),
             "out-of-order actual fill observations")
    # Bound reported fills against the registered finite opportunity witnesses;
    # this does not pretend that independent OHLC opens are an observed book.
    consumed = defaultdict(int)
    for row in rows:
        matching = [o for o in request.order_bundle.opportunities if o.symbol == int(row.fill.leg.leg_id)
            and o.side == (1 if row.fill.side == "buy" else -1) and o.price_ticks == row.fill.price_ticks
            and o.available_at <= row.economic and o.received_at <= row.available
            and row.economic-o.economic_at <= o.maximum_age_ns]
        _require(len(matching) == 1, "actual fill has no unique registered finite opportunity")
        o = matching[0]
        consumed[o.liquidity_id] += row.fill.lots
        _require(consumed[o.liquidity_id] <= o.lots, "shared opportunity capacity exceeded")
    resource_checks = resources(rows, request, currencies)
    return currencies, tuple(rows), resource_checks


def resources(rows, request, currencies):
    checked = []
    by_task = defaultdict(list)
    for row in rows:
        by_task[row.task].append(row)
    for plan in request.order_bundle.package_bundle.plans:
        nodes = {n.node_id: n for n in plan.nodes}
        allocations = defaultdict(int)
        for node in plan.nodes:
            resource = node.resource
            if resource is None:
                continue
            ancestor = nodes[resource.from_node]
            source, consumer = by_task[ancestor.command.task_id], by_task[node.command.task_id]
            currency = currencies[resource.currency]
            output = sum(flow.count for row in source for flow in fill_flows(row.fill) if flow.currency == currency)
            if consumer:
                _require(source and max(r.available for r in source) <= min(r.economic for r in consumer),
                         "consumer spent unavailable predecessor output")
            ceiling = min(resource.maximum_count, max(output, 0)*resource.numerator//resource.denominator)
            allocations[resource.from_node, resource.currency] += ceiling
            _require(allocations[resource.from_node, resource.currency] <= max(output, 0), "ancestor output oversubscribed")
            debit = -sum(flow.count for row in consumer for flow in fill_flows(row.fill) if flow.currency == currency)
            _require(0 <= debit <= ceiling, "actual net resource debit exceeds predecessor allocation")
            checked.append(dict(package=plan.package_id, node=node.node_id, currency=currency.code,
                actual_predecessor_net_count=output, allocated_ceiling_count=ceiling, actual_consumer_debit_count=debit,
                retained_count=ceiling-debit))
    return checked


def prefixes(rows, currencies, opening):
    states = [tuple(opening)]
    fee_totals = [0]*len(currencies)
    for row in rows:
        counts = list(states[-1])
        for flow in fill_flows(row.fill):
            counts[currencies.index(flow.currency)] += flow.count
        _require(min(counts) >= 0, "actual supplied fills need undeclared currency credit")
        for fee in fill_fees(row.fill):
            fee_totals[currencies.index(fee.currency)] += fee.count
        states.append(tuple(counts))
    return states, fee_totals
