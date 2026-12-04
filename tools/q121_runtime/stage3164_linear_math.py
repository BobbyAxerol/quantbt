"""Independent cold arithmetic for externally supplied linear derivative fills.

Basis, marks and fixings are prices in currency units, not ticks. Quantity is
signed lots times quantity_quantum; multiplier is applied once to PnL/notional.
Realized PnL and nonnegative notional fees round separately, half-even per fill,
through spot164_math.Currency. Basis and unrealized PnL are never quantized.
Exact inputs accept int, decimal string, Decimal or Fraction, never bool/float.

No matching, scheduling, wallet, margin, funding or native execution lives here.
Instrument IDs are labels; callers supply the correct instrument's position and
terms, fill order and uniqueness. Claim snapshots prevent payment-ID replay only
along one successor chain; callers must not merge branches or fix a position
twice. Supplied fixing/availability facts are not a lifecycle or causal proof.
"""
from dataclasses import dataclass, replace
from decimal import Decimal
from fractions import Fraction

from .spot164_math import Currency

__all__ = (
    "LinearPosition", "LinearFill", "LinearFillResult", "apply_fill",
    "unrealized", "CashSettlementClaim", "LinearSettlementResult",
    "fix_cash_settlement", "pay_claim",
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
        raise ValueError("positive price/quantum/multiplier required")
    return value


def _identifier(value):
    if type(value) is not str or not value or value.strip() != value:
        raise ValueError("nonempty unpadded identifier required")


def _currency(value):
    if type(value) is not Currency:
        raise TypeError("declared Currency required")


@dataclass(frozen=True, slots=True)
class LinearPosition:
    """One instrument's signed lots and exact weighted entry price.

    Flat positions require zero basis; nonflat positions require positive basis.
    Fees are separate cash costs, never capitalized into basis.
    """
    lots: int = 0
    basis: Fraction = Fraction(0)

    def __post_init__(self):
        _integer(self.lots, "position lots")
        basis = _number(self.basis)
        if (self.lots == 0 and basis != 0) or (self.lots != 0 and basis <= 0):
            raise ValueError("zero basis required when flat; positive basis otherwise")
        object.__setattr__(self, "basis", basis)


@dataclass(frozen=True, slots=True)
class LinearFill:
    """A supplied actual fill, with nonzero signed lots and positive ticks."""
    fill_id: str
    instrument: int
    signed_lots: int
    price_ticks: int

    def __post_init__(self):
        _identifier(self.fill_id)
        _integer(self.instrument, "instrument", 0)
        _integer(self.signed_lots, "signed fill lots")
        if self.signed_lots == 0:
            raise ValueError("nonzero signed fill lots required")
        _integer(self.price_ticks, "fill price ticks", 1)


@dataclass(frozen=True, slots=True)
class LinearFillResult:
    """Signed realized counts and nonnegative fee-debit counts in supplied Currency."""
    position: LinearPosition
    realized_count: int
    fee_count: int

    def __post_init__(self):
        if type(self.position) is not LinearPosition:
            raise TypeError("LinearPosition required")
        _integer(self.realized_count, "realized count")
        _integer(self.fee_count, "fee count", 0)


def apply_fill(position: LinearPosition, fill: LinearFill, *, quantity_quantum,
               price_quantum, multiplier, currency: Currency,
               fee_rate) -> LinearFillResult:
    """Apply only this fill; no principal cash flow, funding or margin is inferred.

    Fees use abs(fill lots) * quantity_quantum * fill price * multiplier * rate,
    including both closing and reopening lots in a reversal. Negative rebates
    and nonpositive prices are outside this deliberately narrow contract.
    """
    if type(position) is not LinearPosition or type(fill) is not LinearFill:
        raise TypeError("LinearPosition and LinearFill required")
    quantity, tick, factor = (_positive(value) for value in
                              (quantity_quantum, price_quantum, multiplier))
    _currency(currency)
    rate = _number(fee_rate)
    if rate < 0:
        raise ValueError("nonnegative fee rate required")
    price = fill.price_ticks * tick
    old, change = position.lots, fill.signed_lots
    lots = old + change
    realized = Fraction(0)
    if old == 0 or (old > 0) == (change > 0):
        basis = (abs(old) * position.basis + abs(change) * price) / abs(lots)
    else:
        closed = min(abs(old), abs(change))
        realized = (price - position.basis) * closed * (1 if old > 0 else -1)
        if lots == 0:
            basis = Fraction(0)
        elif (lots > 0) == (old > 0):
            basis = position.basis
        else:
            basis = price
    return LinearFillResult(
        LinearPosition(lots, basis), currency.count(realized * quantity * factor),
        currency.count(abs(change) * quantity * price * factor * rate),
    )


def unrealized(position: LinearPosition, mark, *, quantity_quantum,
               multiplier) -> Fraction:
    """Exact signed PnL at a supplied price-unit mark, with no cash posting."""
    if type(position) is not LinearPosition:
        raise TypeError("LinearPosition required")
    price, quantity, factor = (_positive(value) for value in
                               (mark, quantity_quantum, multiplier))
    return (price - position.basis) * position.lots * quantity * factor


@dataclass(frozen=True, slots=True)
class CashSettlementClaim:
    """Fixed signed PnL counts, positive receivable or negative payable.

    payments contains (payment_id, at, signed_count) tuples. Times use the same
    caller-declared nonnegative integer clock as available_at. This is evidence
    of supplied payments, not payment execution or a spendable balance.
    """
    currency: Currency
    fixed_count: int
    available_at: int
    payments: tuple[tuple[str, int, int], ...] = ()

    def __post_init__(self):
        _currency(self.currency)
        _integer(self.fixed_count, "fixed claim count")
        _integer(self.available_at, "available_at", 0)
        payments = tuple(tuple(row) for row in self.payments)
        identifiers = set()
        for identifier, at, count in payments:
            _identifier(identifier)
            _integer(at, "payment time", 0)
            _integer(count, "signed payment count")
            if identifier in identifiers:
                raise ValueError("payment ID already applied")
            identifiers.add(identifier)
            if at < self.available_at:
                raise ValueError("claim not yet available")
            if count == 0 or count * self.fixed_count <= 0:
                raise ValueError("nonzero payment must have the claim sign")
        object.__setattr__(self, "payments", payments)
        if abs(sum(count for _, _, count in payments)) > abs(self.fixed_count):
            raise ValueError("payment exceeds remaining claim")

    @property
    def remaining_count(self) -> int:
        return self.fixed_count - sum(count for _, _, count in self.payments)


@dataclass(frozen=True, slots=True)
class LinearSettlementResult:
    """Flat successor plus fixed claim, not an additional cash/PnL posting."""
    position: LinearPosition
    claim: CashSettlementClaim

    def __post_init__(self):
        if type(self.position) is not LinearPosition or self.position.lots != 0:
            raise ValueError("flat LinearPosition required")
        if type(self.claim) is not CashSettlementClaim:
            raise TypeError("CashSettlementClaim required")


def fix_cash_settlement(position: LinearPosition, fixing, *, quantity_quantum,
                        multiplier, currency: Currency,
                        available_at: int) -> LinearSettlementResult:
    """Replace one nonflat position's UPL with one rounded claim, not cash.

    The caller must use the flat successor and count the claim once in NAV.
    Availability does not automatically pay it. No fee, principal exchange,
    physical delivery or new realized-count posting is invented at fixing.
    """
    if type(position) is not LinearPosition:
        raise TypeError("LinearPosition required")
    if position.lots == 0:
        raise ValueError("nonflat position required for fixing")
    _currency(currency)
    pnl = unrealized(position, fixing, quantity_quantum=quantity_quantum,
                     multiplier=multiplier)
    claim = CashSettlementClaim(currency, currency.count(pnl), available_at)
    return LinearSettlementResult(LinearPosition(), claim)


def pay_claim(claim: CashSettlementClaim, payment_id: str, signed_count: int, *,
              at: int) -> CashSettlementClaim:
    """Record a partial/full payment once; cash changes by signed_count externally.

    The same signed amount leaves the remaining claim, so payment creates no
    new PnL. No clocks are advanced, funds checked or wallets mutated here.
    """
    if type(claim) is not CashSettlementClaim:
        raise TypeError("CashSettlementClaim required")
    return replace(claim, payments=(*claim.payments, (payment_id, at, signed_count)))
