"""Frozen prefix-only successor and independent cold gates; never execution.

Only matcher opportunities are source-band checked, not valuation/risk frames.
Root obligations share the opening wallet across ALL plans; descendant outputs
remain conditional and never finance this gate. No grant, seal or run is issued.
"""
from dataclasses import asdict, replace
from fractions import Fraction
from math import lcm

from .spot164_facts import START, END, HOUR, MS
from .spot164_math import Currency
from .spot164_native_inputs import sealed_pilot
from .spot164_policy import Pilot
from .spot164_request import definitions

__all__ = ("make_banded_pilot", "inspect_bands")

MULTIPLIER = Fraction(5, 4)
_COUNTS = Currency("COUNT", 1)
_ROUNDING = {"exact", "half_even", "floor", "ceiling", "toward_zero"}


def _ceil(value):
    return -(-value.numerator // value.denominator)


def _fraction(value):
    if type(value) not in (str, int, Fraction):
        raise TypeError("exact decimal string/integer/Fraction required")
    return Fraction(value)


def _round(value, policy):
    if policy in ("half_even", "exact"):
        return _COUNTS.count(value, exact=policy == "exact")
    if policy == "floor":
        return value.numerator // value.denominator
    if policy == "ceiling":
        return _ceil(value)
    if policy == "toward_zero":
        return int(value)
    raise ValueError("unsupported currency rounding policy")


def _frozen_bands(market, family):
    _, specs = definitions(family)
    names = tuple(s.name for s in specs)
    view, fingerprint = market.view(START + MS, names)
    if (view.cutoff != START + MS or view.available_at != START + MS
            or tuple(row[0] for row in view.prices) != names
            or any(row[1] != START - HOUR for row in view.prices)):
        raise ValueError("exact completed prior-hour Jan3 prefix required")
    bands = []
    for spec, row in zip(specs, view.prices, strict=True):
        close, tick = _fraction(row[2]), _fraction(spec.tick)
        if close <= 0 or tick <= 0:
            raise ValueError("positive prefix close/tick required")
        bands.append(dict(symbol=spec.symbol, name=spec.name,
            price_quantum=spec.tick, completed_close=row[2],
            upper_price_ticks=_ceil(close * MULTIPLIER / tick)))
    return dict(cutoff=START + MS, available_at=view.available_at,
        fingerprint=fingerprint, view=asdict(view), multiplier="5/4",
        frozen_through=END, selection="COMPLETED_PRIOR_HOUR_CLOSE_ONLY"), bands


def make_banded_pilot(market, family, scenario) -> Pilot:
    """Verify original bytes, replace only upper ticks and spec definitions.

    Construction does not imply PASS: inspect_bands is a separate required gate.
    In particular no future quote is read to select, repair or widen a band.
    """
    pilot, _encoded = sealed_pilot(market, family, scenario)
    _prefix, bands = _frozen_bands(market, family)
    selected = {row["symbol"]: row["upper_price_ticks"] for row in bands}
    bundle = pilot.request.order_bundle
    bindings = tuple(replace(b, upper_price_ticks=selected[b.symbol])
                     for b in bundle.instruments)
    if len(bindings) != len(selected) or {b.symbol for b in bindings} != set(selected):
        raise ValueError("exact original binding roster required")
    by_symbol = {b.symbol: b for b in bindings}
    request = replace(pilot.request, order_bundle=replace(bundle, instruments=bindings))
    spec = replace(pilot.spec, instruments=tuple(replace(b,
        definition=by_symbol[b.definition.symbol]) for b in pilot.spec.instruments))
    return replace(pilot, request=request, spec=spec)


def _lot_terms(binding, currencies, ticks, fees):
    quantity = _fraction(binding.quantity_quantum)
    price = _fraction(binding.price_quantum) * ticks
    quanta = tuple(_fraction(c.quantum) for c in currencies)
    if (quantity <= 0 or price <= 0 or any(q <= 0 for q in quanta)
            or any(c.rounding not in _ROUNDING for c in currencies)):
        raise ValueError("positive exact quanta and supported rounding required")
    # Spot base posting is exact even when that currency uses rounded cash fees.
    _COUNTS.count(quantity / quanta[binding.base], exact=True)
    principal = quantity * price / quanta[binding.quote]
    raw_fees = []
    step = principal.denominator if currencies[binding.quote].rounding == "exact" else 1
    for fee in fees:
        rate = _fraction(fee.rate)
        if rate < 0:
            raise ValueError("rebates outside the no-credit Stage1 gate")
        amount = {"quote_notional": quantity * price,
                  "base_quantity": quantity, "native_per_lot": Fraction(1)}[fee.basis]
        raw = amount * rate / quanta[fee.currency]
        raw_fees.append(raw)
        if currencies[fee.currency].rounding == "exact":
            step = lcm(step, raw.denominator)
    return principal, tuple(raw_fees), step


def _root_role(binding, currencies, command, fees, role):
    principal, raw_fees, step = _lot_terms(binding, currencies,
        binding.upper_price_ticks, fees)
    inclusive = command.demand_unit == "quote_fee_inclusive"

    def amounts(lots):
        # Native quote principal is rounded with the BUY debit sign first.
        notional = abs(_round(-principal * lots, currencies[binding.quote].rounding))
        fee_counts = tuple(max(f.minimum_count,
            _round(raw * lots, currencies[f.currency].rounding))
            for f, raw in zip(fees, raw_fees, strict=True))
        cost = notional + (sum(count for f, count in zip(fees, fee_counts, strict=True)
                              if f.currency == binding.quote) if inclusive else 0)
        return notional, fee_counts, cost

    low, high = 0, binding.maximum_lots // step
    while low < high:
        middle = (low + high + 1) // 2
        if amounts(middle * step)[2] <= command.demand_count:
            low = middle
        else:
            high = middle - 1
    lots = low * step
    notional, fee_counts, cost = amounts(lots) if lots else (0, (), 0)
    if notional == 0:
        lots = 0
    minimum = _ceil(Fraction(binding.minimum_lots, step)) * step
    minimum_notional, minimum_fees, minimum_cost = amounts(minimum)
    reasons = []
    if lots < binding.minimum_lots:
        reasons.append("QUANTITY_MINIMUM")
    if lots and notional < binding.minimum_quote_notional_count:
        reasons.append("NOTIONAL_MINIMUM")

    # Every exact block can be a separate fill. Ceil each positive fee per
    # block before multiplying; aggregate half-even fees are not a cash bound.
    fee_bounds = {}
    for fee, raw in zip(fees, raw_fees, strict=True):
        count = max(fee.minimum_count, _ceil(raw * step)) * (lots // step)
        fee_bounds[fee.currency] = fee_bounds.get(fee.currency, 0) + count
    quote_fees = fee_bounds.pop(binding.quote, 0)
    principal_bound = _ceil(principal * step) * (lots // step)
    quote_obligation = (max(command.demand_count, principal_bound + quote_fees)
                        if inclusive else max(command.demand_count, principal_bound) + quote_fees)
    obligations = {binding.quote: quote_obligation, **fee_bounds}
    return dict(role=role, exact_lot_multiple=step, affordable_lots=lots,
        minimum_lots=binding.minimum_lots, minimum_admissible_lots=minimum,
        minimum_notional_count=minimum_notional, minimum_fee_counts=list(minimum_fees),
        minimum_budget_count=minimum_cost, notional_count=notional,
        fee_counts=list(fee_counts), budget_consumed_count=cost,
        cash_obligations=[dict(currency=c, count=n) for c, n in sorted(obligations.items())],
        status="BLOCKED" if reasons else "PASS", reasons=reasons)


def _affordability(pilot, bindings):
    request = pilot.request
    if (request.opening_reservations or request.opening_positions
            or request.opening_transfer_claims or request.operations
            or any(c.principal_limit != 0 for c in request.currencies)):
        raise ValueError("opening cash only; no credit, reservations or anticipated flows")
    available = {}
    for account, currency, buckets in request.opening_balances:
        key = (account, currency)
        if key in available or buckets[0] < 0 or any(buckets[1:]):
            raise ValueError("unique unencumbered opening cash required")
        available[key] = buckets[0]
    totals, roots, conditional = {}, [], 0
    for plan in request.order_bundle.package_bundle.plans:
        for node in plan.nodes:
            if node.resource is not None:
                conditional += 1
                continue
            command = node.command
            if (command.side != 1 or command.demand_unit not in
                    ("quote_notional", "quote_fee_inclusive") or command.style != "market"
                    or command.tif != "ioc" or command.account != plan.account):
                raise ValueError("Stage1 root must be an explicit market IOC quote-budget buy")
            binding = bindings[command.symbol]
            roles = [_root_role(binding, request.currencies, command, fees, role)
                     for role, fees in (("maker", binding.maker_fees), ("taker", binding.taker_fees))]
            worst = {}
            for role in roles:
                for row in role["cash_obligations"]:
                    currency, count = row["currency"], row["count"]
                    worst[currency] = max(worst.get(currency, 0), count)
            for currency, count in worst.items():
                key = (command.account, currency)
                totals[key] = totals.get(key, 0) + count
            roots.append(dict(package_id=plan.package_id, node_id=node.node_id,
                account=command.account, symbol=command.symbol, demand_unit=command.demand_unit,
                budget_count=command.demand_count, roles=roles,
                status="BLOCKED" if any(r["status"] == "BLOCKED" for r in roles) else "PASS"))
    if not roots:
        raise ValueError("nonempty original root budget roster required")
    wallets = [dict(account=a, currency=c, required_count=n,
        available_count=available.get((a, c), 0),
        status="PASS" if n <= available.get((a, c), 0) else "BLOCKED")
        for (a, c), n in sorted(totals.items())]
    return dict(status="BLOCKED" if any(row["status"] == "BLOCKED" for row in roots + wallets) else "PASS",
        roots=roots, shared_wallets=wallets, conditional_nodes=conditional,
        conditional_resources="ACTUAL_OUTPUT_ONLY_NOT_PREFUNDED_OR_CERTIFIED",
        budget_scope="ALL_ROOTS_ALL_PLANS_NO_RECYCLING_OF_FUTURE_RECEIPTS")


def inspect_bands(market, pilot) -> dict:
    """JSON-safe independent prefix, matcher-band and root-affordability report.

    A source suffix may BLOCK this gate but can never affect selected bounds.
    This is not a fill prediction, risk-frame band rule or financial authority.
    """
    result = dict(schema="quantbt.q121164.stage1.bands.v1", family=pilot.family,
        scenario=pilot.scenario, status="BLOCKED", prefix=None, bands=[],
        source_band=dict(status="BLOCKED", checked=0, violations=[]),
        affordability=dict(status="BLOCKED"), reasons=[], financial_execution="NOT_AUTHORIZED")
    try:
        prefix, selected = _frozen_bands(market, pilot.family)
        result.update(prefix=prefix, bands=selected)
        bindings = {b.symbol: b for b in pilot.request.order_bundle.instruments}
        if len(bindings) != len(selected) or set(bindings) != {r["symbol"] for r in selected}:
            raise ValueError("exact binding roster required")
        _, specs = definitions(pilot.family)
        for row, definition in zip(selected, specs, strict=True):
            binding = bindings[row["symbol"]]
            if (binding.kind != "spot" or binding.base != definition.base
                    or binding.quote != definition.quote or binding.price_quantum != definition.tick):
                raise ValueError("original spot pair/tick binding required")
            row["declared_upper_price_ticks"] = binding.upper_price_ticks
            row["lower_price_ticks"] = binding.lower_price_ticks
            row["status"] = "PASS" if binding.upper_price_ticks == row["upper_price_ticks"] else "BLOCKED"
        if any(row["status"] == "BLOCKED" for row in selected):
            result["reasons"].append("FROZEN_PREFIX_BAND_MISMATCH")
        if (len(pilot.spec.instruments) != len(bindings) or any(
                b.definition != bindings.get(b.definition.symbol) for b in pilot.spec.instruments)):
            result["reasons"].append("FAMILY_SPEC_BINDING_MISMATCH")
        names = {s.symbol: s.name for s in specs}
        violations, checked = [], 0
        for quote in pilot.request.order_bundle.opportunities:
            binding = bindings[quote.symbol]
            source = market.bar(names[quote.symbol], quote.economic_at)
            ticks = _fraction(source.opening) / _fraction(binding.price_quantum)
            checked += 1
            if (ticks.denominator != 1 or ticks != quote.price_ticks
                    or binding.upper_price_ticks is None
                    or quote.price_ticks > binding.upper_price_ticks
                    or (binding.lower_price_ticks is not None and quote.price_ticks < binding.lower_price_ticks)):
                violations.append(dict(event_id=quote.event_id, symbol=quote.symbol,
                    economic_at=quote.economic_at, price_ticks=quote.price_ticks,
                    source_open=source.opening, reason="SOURCE_EXECUTION_QUOTE_OUTSIDE_BAND_OR_MISMATCH"))
        if not checked:
            result["reasons"].append("NO_SOURCE_EXECUTION_QUOTES")
        result["source_band"] = dict(status="BLOCKED" if violations or not checked else "PASS",
            checked=checked, violations=violations, scope="MATCHER_OPPORTUNITIES_ONLY")
        if violations:
            result["reasons"].append("SOURCE_EXECUTION_BAND_BLOCKED_NO_WIDENING")
        result["affordability"] = _affordability(pilot, bindings)
        if result["affordability"]["status"] == "BLOCKED":
            result["reasons"].append("ROOT_AFFORDABILITY_BLOCKED")
        if not result["reasons"]:
            result["status"] = "PASS_BOUNDED_BANDS_PURE_NOT_EXECUTED"
    except (ValueError, TypeError, KeyError, IndexError, OverflowError, ZeroDivisionError) as error:
        result["reasons"].append(type(error).__name__ + ":" + str(error))
    return result
