"""Independent cold arithmetic for supplied spot fills, never a fill/account engine.

Amounts are exact Fractions; integer money counts round half-even per fill/rule.
There is no price matching, clock, borrowing, reservation or wallet mutation here.
Resource operations return successor evidence snapshots, not shared live state;
callers must not merge branches or treat undebited allocated dust as unallocated.
"""
from dataclasses import dataclass, replace
from decimal import Decimal
from fractions import Fraction
from typing import Literal

__all__ = (
    "Currency", "CurrencyCount", "SpotFee", "SpotLeg", "SpotFill",
    "ResourceAllocation", "SpotResource", "fill_flows", "fill_fees",
    "require_funded", "fee_inclusive_buy_lots", "resource_from_fills",
    "allocate", "consume",
)


def _integer(value, name, minimum=None):
    if type(value) is not int:
        raise TypeError(f"{name} must be an integer, not bool/float")
    if minimum is not None and value < minimum:
        raise ValueError(f"{name} must be >= {minimum}")
    return value


def _number(value):
    if type(value) not in (int, str, Decimal, Fraction):
        raise TypeError("exact int/decimal string/Decimal/Fraction required")
    try:
        return Fraction(value)
    except (ValueError, OverflowError, ZeroDivisionError) as error:
        raise ValueError("finite exact number required") from error


def _positive(value):
    value = _number(value)
    if value <= 0:
        raise ValueError("positive quantum required")
    return value


def _identifier(value):
    if type(value) is not str or not value or value.strip() != value:
        raise ValueError("nonempty unpadded identifier required")


@dataclass(frozen=True, slots=True)
class Currency:
    code: str
    quantum: Fraction

    def __post_init__(self):
        _identifier(self.code)
        object.__setattr__(self, "quantum", _positive(self.quantum))

    def count(self, amount, *, exact=False) -> int:
        """Convert currency units to counts; exact=True forbids quantization."""
        if type(exact) is not bool:
            raise TypeError("exact must be bool")
        scaled = _number(amount) / self.quantum
        whole, remainder = divmod(scaled.numerator, scaled.denominator)
        if exact:
            if remainder:
                raise ValueError("amount is not representable in currency quantum")
            return whole
        twice = remainder * 2
        return whole + int(twice > scaled.denominator or
                           (twice == scaled.denominator and whole % 2 != 0))


@dataclass(frozen=True, slots=True)
class CurrencyCount:
    currency: Currency
    count: int

    def __post_init__(self):
        if type(self.currency) is not Currency:
            raise TypeError("declared Currency required")
        _integer(self.count, "currency count")

    @property
    def amount(self) -> Fraction:
        return self.count * self.currency.quantum


@dataclass(frozen=True, slots=True)
class SpotFee:
    """Rate units: fee-currency units per base unit, quote unit, or quantity lot.

    A third-currency rate is an explicit conversion tariff, never an inferred FX
    rate or peg. Negative rebates are outside this no-credit oracle contract.
    """
    currency: Currency
    basis: Literal["base_quantity", "quote_notional", "native_per_lot"]
    rate: Fraction
    minimum_count: int = 0

    def __post_init__(self):
        if type(self.currency) is not Currency:
            raise TypeError("declared fee Currency required")
        if type(self.basis) is not str or self.basis not in (
                "base_quantity", "quote_notional", "native_per_lot"):
            raise ValueError("unsupported fee basis")
        rate = _number(self.rate)
        if rate < 0:
            raise ValueError("negative fee outside no-credit contract")
        object.__setattr__(self, "rate", rate)
        _integer(self.minimum_count, "minimum fee count", 0)


def _currency_map(currencies):
    result = {}
    for currency in currencies:
        if type(currency) is not Currency:
            raise TypeError("declared Currency required")
        if currency.code in result and result[currency.code] != currency:
            raise ValueError("conflicting currency quanta")
        result[currency.code] = currency
    return result


@dataclass(frozen=True, slots=True)
class SpotLeg:
    leg_id: str
    base: Currency
    quote: Currency
    quantity_quantum: Fraction
    price_quantum: Fraction
    fees: tuple[SpotFee, ...] = ()

    def __post_init__(self):
        _identifier(self.leg_id)
        fees = tuple(self.fees)
        if any(type(fee) is not SpotFee for fee in fees):
            raise TypeError("SpotFee records required")
        _currency_map((self.base, self.quote, *(fee.currency for fee in fees)))
        if self.base.code == self.quote.code:
            raise ValueError("spot base and quote must differ")
        object.__setattr__(self, "fees", fees)
        object.__setattr__(self, "quantity_quantum", _positive(self.quantity_quantum))
        object.__setattr__(self, "price_quantum", _positive(self.price_quantum))
        self.base.count(self.quantity_quantum, exact=True)


@dataclass(frozen=True, slots=True)
class SpotFill:
    """One externally supplied actual fill; construction does not execute it."""
    fill_id: str
    leg: SpotLeg
    side: Literal["buy", "sell"]
    lots: int
    price_ticks: int

    def __post_init__(self):
        _identifier(self.fill_id)
        if type(self.leg) is not SpotLeg:
            raise TypeError("SpotLeg required")
        if type(self.side) is not str or self.side not in ("buy", "sell"):
            raise ValueError("side must be buy or sell")
        _integer(self.lots, "fill lots", 1)
        _integer(self.price_ticks, "fill price ticks", 1)


def _terms(leg, lots, ticks):
    quantity = leg.quantity_quantum * lots
    notional = quantity * leg.price_quantum * ticks
    bases = {"base_quantity": quantity, "quote_notional": notional,
             "native_per_lot": lots}
    fees = tuple(CurrencyCount(fee.currency, max(fee.minimum_count,
        fee.currency.count(bases[fee.basis] * fee.rate))) for fee in leg.fees)
    return leg.base.count(quantity, exact=True), leg.quote.count(notional), fees


def fill_flows(fill: SpotFill) -> tuple[CurrencyCount, ...]:
    """Net signed counts, including fees, from this actual fill only."""
    if type(fill) is not SpotFill:
        raise TypeError("SpotFill required")
    base, quote, fees = _terms(fill.leg, fill.lots, fill.price_ticks)
    if quote <= 0:
        raise ValueError("fill notional rounds to zero")
    sign = 1 if fill.side == "buy" else -1
    currencies = _currency_map((fill.leg.base, fill.leg.quote,
                                *(fee.currency for fee in fees)))
    counts = {code: 0 for code in currencies}
    counts[fill.leg.base.code] = sign * base
    counts[fill.leg.quote.code] = -sign * quote
    for fee in fees:
        counts[fee.currency.code] -= fee.count
    return tuple(CurrencyCount(currencies[code], count)
                 for code, count in sorted(counts.items()))


def fill_fees(fill: SpotFill) -> tuple[CurrencyCount, ...]:
    """Separate per-rule fees; do not aggregate fills before rounding."""
    fill_flows(fill)
    return _terms(fill.leg, fill.lots, fill.price_ticks)[2]


def require_funded(fill: SpotFill, available: tuple[CurrencyCount, ...]) -> tuple[CurrencyCount, ...]:
    """Validate supplied available counts; no reservations, new credit or posting."""
    flows = fill_flows(fill)
    funds = {}
    for row in available:
        if type(row) is not CurrencyCount:
            raise TypeError("CurrencyCount availability required")
        if row.count < 0 or row.currency.code in funds:
            raise ValueError("negative or duplicate available currency")
        funds[row.currency.code] = row
    _currency_map(tuple(row.currency for row in flows) +
                  tuple(row.currency for row in funds.values()))
    for flow in flows:
        if flow.count < 0:
            row = funds.get(flow.currency.code)
            if row is None or row.count < -flow.count:
                raise ValueError(f"unfunded debit in {flow.currency.code}")
    return flows


def fee_inclusive_buy_lots(leg: SpotLeg, price_ticks: int,
                           budget: CurrencyCount, maximum_lots: int) -> int:
    """Monotone quote-only affordability bound, not a proposed/executed fill.

    Output/third-currency fees are NOT free: require_funded must also check the
    eventual actual fill against all its currency balances. Zero means no lots.
    """
    if type(leg) is not SpotLeg or type(budget) is not CurrencyCount:
        raise TypeError("SpotLeg and CurrencyCount required")
    _integer(price_ticks, "price ticks", 1)
    _integer(maximum_lots, "maximum lots", 0)
    if budget.currency != leg.quote or budget.count < 0:
        raise ValueError("nonnegative quote-currency budget required")
    low, high = 0, maximum_lots
    while low < high:
        middle = (low + high + 1) // 2
        _, quote, fees = _terms(leg, middle, price_ticks)
        cost = quote + sum(fee.count for fee in fees if fee.currency == leg.quote)
        if cost <= budget.count:
            low = middle
        else:
            high = middle - 1
    return low if low and _terms(leg, low, price_ticks)[1] > 0 else 0


@dataclass(frozen=True, slots=True)
class ResourceAllocation:
    consumer_id: str
    limit_count: int
    debits: tuple[tuple[str, int], ...] = ()

    def __post_init__(self):
        _identifier(self.consumer_id)
        _integer(self.limit_count, "allocation count", 0)
        debits = tuple(tuple(row) for row in self.debits)
        identifiers = set()
        for identifier, count in debits:
            _identifier(identifier)
            _integer(count, "actual debit count", 1)
            if identifier in identifiers:
                raise ValueError("fill debit already consumed")
            identifiers.add(identifier)
        object.__setattr__(self, "debits", debits)
        if self.remaining_count < 0:
            raise ValueError("allocation overspent")

    @property
    def remaining_count(self) -> int:
        return self.limit_count - sum(count for _, count in self.debits)


@dataclass(frozen=True, slots=True)
class SpotResource:
    ancestor_id: str
    currency: Currency
    output_count: int
    source_fill_ids: tuple[str, ...]
    allocations: tuple[ResourceAllocation, ...] = ()

    def __post_init__(self):
        _identifier(self.ancestor_id)
        if type(self.currency) is not Currency:
            raise TypeError("resource Currency required")
        _integer(self.output_count, "positive actual ancestor output", 1)
        ids, allocations = tuple(self.source_fill_ids), tuple(self.allocations)
        for identifier in ids:
            _identifier(identifier)
        if not ids or len(set(ids)) != len(ids):
            raise ValueError("unique actual source fill IDs required")
        consumers, debits = set(), set(ids)
        for allocation in allocations:
            if type(allocation) is not ResourceAllocation:
                raise TypeError("ResourceAllocation required")
            if allocation.consumer_id in consumers or allocation.consumer_id == self.ancestor_id:
                raise ValueError("duplicate or self-consuming allocation")
            consumers.add(allocation.consumer_id)
            for identifier, _ in allocation.debits:
                if identifier in debits:
                    raise ValueError("fill debit already consumed or is an ancestor fill")
                debits.add(identifier)
        object.__setattr__(self, "source_fill_ids", ids)
        object.__setattr__(self, "allocations", allocations)
        if self.unallocated_count < 0:
            raise ValueError("ancestor output oversubscribed")

    @property
    def unallocated_count(self) -> int:
        return self.output_count - sum(row.limit_count for row in self.allocations)

    @property
    def undebited_count(self) -> int:
        return self.output_count - sum(count for row in self.allocations for _, count in row.debits)


def resource_from_fills(ancestor_id: str, currency: Currency,
                        fills: tuple[SpotFill, ...]) -> SpotResource:
    """Seal positive NET output from a complete supplied ancestor-fill set."""
    _identifier(ancestor_id)
    if type(currency) is not Currency:
        raise TypeError("resource Currency required")
    fills = tuple(fills)
    count = 0
    for fill in fills:
        if type(fill) is not SpotFill or fill.leg.leg_id != ancestor_id:
            raise ValueError("actual fills must belong to the declared ancestor")
        for flow in fill_flows(fill):
            if flow.currency.code == currency.code:
                if flow.currency != currency:
                    raise ValueError("conflicting resource currency quantum")
                count += flow.count
    return SpotResource(ancestor_id, currency, count, tuple(fill.fill_id for fill in fills))


def allocate(resource: SpotResource, consumer_id: str, *, fraction=Fraction(1),
             maximum_count: int) -> SpotResource:
    """Floor a share of original output, cap once; never replenish on retry."""
    if type(resource) is not SpotResource:
        raise TypeError("SpotResource required")
    share = _number(fraction)
    if not 0 < share <= 1:
        raise ValueError("resource fraction must be in (0, 1]")
    _integer(maximum_count, "resource maximum count", 0)
    count = min(resource.output_count * share.numerator // share.denominator, maximum_count)
    row = ResourceAllocation(consumer_id, count)
    return replace(resource, allocations=(*resource.allocations, row))


def consume(resource: SpotResource, consumer_id: str, fill: SpotFill, *,
            available: tuple[CurrencyCount, ...]) -> SpotResource:
    """Deduct an actual consumer net debit once; all currencies must be funded."""
    if type(resource) is not SpotResource or type(fill) is not SpotFill:
        raise TypeError("SpotResource and SpotFill required")
    if fill.leg.leg_id != consumer_id:
        raise ValueError("fill does not belong to this consumer")
    flows = require_funded(fill, available)
    flow = next((row for row in flows if row.currency == resource.currency), None)
    if flow is None or flow.count >= 0:
        raise ValueError("consumer has no debit in resource currency")
    if not any(row.consumer_id == consumer_id for row in resource.allocations):
        raise ValueError("unknown consumer allocation")
    rows = tuple(replace(row, debits=(*row.debits, (fill.fill_id, -flow.count)))
                 if row.consumer_id == consumer_id else row for row in resource.allocations)
    return replace(resource, allocations=rows)
