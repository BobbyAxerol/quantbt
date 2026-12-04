"""Q121-02 cold-path oracle; no matching, account state, or actual-fill estimates.

V1 grids use int64 counts, symmetric signed-128 checked intermediates and at
most 18 decimal places. Decimal construction never depends on caller context.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Context, Decimal, InvalidOperation
from enum import Enum
from fractions import Fraction
from math import gcd, isfinite
from numbers import Integral

from ._shared import ContractError, require_identifier

I64_MIN, I64_MAX = -(2**63), 2**63 - 1
I128_MAX, MAX_SCALE = 2**127 - 1, 18


class PriceDomain(str, Enum):
    POSITIVE = "positive"
    STRICT_POSITIVE = "positive"
    NONNEGATIVE = "nonnegative"
    SIGNED = "signed"
    BOUNDED = "bounded"


class QuantityUnit(str, Enum):
    BASE = "base"
    QUOTE = "quote"
    CONTRACTS = "contracts"
    SHARES = "shares"
    DEBT = "debt"


class RoundingMode(str, Enum):
    EXACT = "exact"
    FLOOR = "floor"
    CEILING = "ceiling"
    TOWARD_ZERO = "toward_zero"
    HALF_EVEN = "half_even"


class PricePurpose(str, Enum):
    LIMIT_BUY = "limit_buy"
    LIMIT_SELL = "limit_sell"
    TRIGGER_BUY = "trigger_buy"
    TRIGGER_SELL = "trigger_sell"
    MARK = "mark"


class BudgetMode(str, Enum):
    NOTIONAL = "notional"
    FEE_INCLUSIVE = "fee_inclusive"


class FeeCurrencyRole(str, Enum):
    QUOTE = "quote"
    BASE = "base"
    THIRD = "third"


def _fail(code, field, message):
    raise ContractError(code, field, message)


def _enum(kind, value):
    try:
        return kind(value)
    except (TypeError, ValueError):
        _fail("INVALID_NUMERIC_POLICY", kind.__name__, "unknown policy value")


def _checked(value):
    if abs(value) > I128_MAX:
        _fail("NUMERIC_OVERFLOW", "intermediate", "signed-128 intermediate exceeded")
    return value


def checked_count(value) -> int:
    """Validate an exact int64 count; booleans and float counts are not counts."""
    if isinstance(value, bool) or not isinstance(value, Integral):
        _fail("INVALID_COUNT", "count", "expected an integer, not a rounded float")
    value = int(value)
    if not I64_MIN <= value <= I64_MAX:
        _fail("NUMERIC_OVERFLOW", "count", "int64 count exceeded")
    return value


def _parts(value):
    if isinstance(value, bool) or not isinstance(value, (Decimal, str, Integral, float)):
        _fail("INVALID_NUMBER", "value", "expected a finite decimal-compatible scalar")
    try:
        number = (value if isinstance(value, Decimal) else
                  Decimal(str(value), context=Context(traps=[InvalidOperation])))
    except (InvalidOperation, ValueError):
        _fail("INVALID_NUMBER", "value", "invalid decimal")
    if not number.is_finite():
        _fail("NONFINITE_NUMBER", "value", "NaN and infinity are not contract values")
    sign, digits, exponent = number.as_tuple()
    digits = list(digits)
    if not any(digits):
        return 0, 0
    while digits[-1] == 0:
        digits.pop()
        exponent += 1
    if len(digits) + max(exponent, 0) > 39:
        _fail("NUMERIC_OVERFLOW", "value", "decimal coefficient exceeds signed-128")
    if exponent < -MAX_SCALE:
        _fail("NUMERIC_PRECISION", "value", "more than 18 decimal places required")
    coefficient = int("".join(map(str, digits))) * (-1 if sign else 1)
    return _checked(coefficient * 10**max(exponent, 0)), max(-exponent, 0)


def _decimal(coefficient, scale):
    coefficient = _checked(coefficient)
    return Decimal((int(coefficient < 0), tuple(map(int, str(abs(coefficient)))), -scale))


def _ratio(value):
    coefficient, scale = _parts(value)
    return Fraction(coefficient, 10**scale)


def _rounded(numerator, denominator, rounding):
    mode = _enum(RoundingMode, rounding)
    count, remainder = divmod(abs(numerator), denominator)
    sign = -1 if numerator < 0 else 1
    if mode is RoundingMode.EXACT and remainder:
        _fail("OFF_GRID", "value", "value is not an exact quantum multiple")
    if remainder and ((mode is RoundingMode.FLOOR and sign < 0)
                      or (mode is RoundingMode.CEILING and sign > 0)
                      or (mode is RoundingMode.HALF_EVEN
                          and (remainder > denominator - remainder
                               or (remainder == denominator - remainder and count % 2)))):
        count += 1
    return checked_count(sign * count)


@dataclass(frozen=True)
class DecimalQuantumV1:
    """Positive exact decimal grid with int64 ticks/lots, not a float epsilon."""

    step: Decimal

    def __post_init__(self):
        coefficient, scale = _parts(self.step)
        if coefficient <= 0:
            _fail("INVALID_QUANTUM", "step", "quantum must be strictly positive")
        object.__setattr__(self, "step", _decimal(coefficient, scale))

    def count(self, value, rounding=RoundingMode.EXACT) -> int:
        n, s = _parts(value)
        q, t = _parts(self.step)
        return _rounded(_checked(n * 10**max(t - s, 0)),
                        _checked(q * 10**max(s - t, 0)), rounding)

    def amount(self, count) -> Decimal:
        q, scale = _parts(self.step)
        return _decimal(_checked(q * checked_count(count)), scale)

    def quantize(self, value, rounding=RoundingMode.EXACT) -> Decimal:
        return self.amount(self.count(value, rounding))


@dataclass(frozen=True)
class QuantityV1:
    count: int
    quantum: DecimalQuantumV1
    unit: QuantityUnit

    def __post_init__(self):
        object.__setattr__(self, "count", checked_count(self.count))
        object.__setattr__(self, "unit", _enum(QuantityUnit, self.unit))
        if not isinstance(self.quantum, DecimalQuantumV1):
            _fail("INVALID_QUANTUM", "quantum", "expected DecimalQuantumV1")
        self.quantum.amount(self.count)

    @property
    def amount(self) -> Decimal:
        return self.quantum.amount(self.count)

    def checked_add(self, other) -> QuantityV1:
        if not isinstance(other, QuantityV1) or (self.quantum, self.unit) != (other.quantum, other.unit):
            _fail("UNIT_MISMATCH", "quantity", "addition requires identical units and quantum")
        return QuantityV1(checked_count(self.count + other.count), self.quantum, self.unit)

    def checked_sub(self, other) -> QuantityV1:
        if not isinstance(other, QuantityV1) or (self.quantum, self.unit) != (other.quantum, other.unit):
            _fail("UNIT_MISMATCH", "quantity", "subtraction requires identical units and quantum")
        return QuantityV1(checked_count(self.count - other.count), self.quantum, self.unit)

    def checked_mul(self, multiplier) -> QuantityV1:
        return QuantityV1(checked_count(self.count * checked_count(multiplier)), self.quantum, self.unit)


def common_lot_step(steps, ratios=None) -> Decimal:
    """Exact package quantum; ratios are positive native quantities/package-unit.

    This solves only the exact rational lattice, not residual optimization.
    Nonterminating decimal results, oversized intermediates and empty legs fail.
    """
    if isinstance(steps, (str, bytes)) or isinstance(ratios, (str, bytes)):
        _fail("INVALID_LOTS", "steps/ratios", "expected collections, not a single scalar")
    try:
        steps = tuple(steps)
        ratios = (1,) * len(steps) if ratios is None else tuple(ratios)
    except TypeError:
        _fail("INVALID_LOTS", "steps/ratios", "expected iterable steps and ratios")
    if not steps or len(steps) != len(ratios):
        _fail("INVALID_LOTS", "steps", "nonempty equally-sized steps and ratios required")
    numerator, denominator = 1, 0
    for step, ratio in zip(steps, ratios):
        a, s = _parts(step)
        b, t = _parts(ratio)
        if a <= 0 or b <= 0:
            _fail("INVALID_LOTS", "steps/ratios", "steps and native/package ratios must be positive")
        fraction = Fraction(_checked(a * 10**t), _checked(b * 10**s))
        numerator = _checked((numerator // gcd(numerator, fraction.numerator)) * fraction.numerator)
        denominator = gcd(denominator, fraction.denominator)
    twos = fives = 0
    rest = denominator
    while rest % 2 == 0:
        rest //= 2
        twos += 1
    while rest % 5 == 0:
        rest //= 5
        fives += 1
    scale = max(twos, fives)
    if rest != 1 or scale > MAX_SCALE:
        _fail("NUMERIC_PRECISION", "common_lot", "common package step is not a bounded exact decimal")
    coefficient = _checked(numerator * (10**scale // denominator))
    return _decimal(coefficient, scale)


@dataclass(frozen=True)
class PricePolicyV1:
    """Explicit price domain, with inclusive finite bounds only for BOUNDED."""

    quantum: DecimalQuantumV1
    domain: PriceDomain = PriceDomain.POSITIVE
    lower_bound: Decimal | None = None
    upper_bound: Decimal | None = None

    def __post_init__(self):
        object.__setattr__(self, "domain", _enum(PriceDomain, self.domain))
        if not isinstance(self.quantum, DecimalQuantumV1):
            _fail("INVALID_QUANTUM", "quantum", "expected DecimalQuantumV1")
        if self.domain is PriceDomain.BOUNDED:
            if self.lower_bound is None or self.upper_bound is None:
                _fail("INVALID_NUMERIC_POLICY", "bounds", "bounded prices require inclusive lower and upper bounds")
            for field in ("lower_bound", "upper_bound"):
                object.__setattr__(self, field, _decimal(*_parts(getattr(self, field))))
            if self.lower_bound > self.upper_bound:
                _fail("INVALID_NUMERIC_POLICY", "bounds", "lower bound must not exceed upper bound")
        elif self.lower_bound is not None or self.upper_bound is not None:
            _fail("INVALID_NUMERIC_POLICY", "bounds", "bounds require the bounded price domain")

    def validate(self, value) -> Decimal:
        n, s = _parts(value)
        value = _decimal(n, s)
        if ((self.domain is PriceDomain.POSITIVE and n <= 0)
                or (self.domain is PriceDomain.NONNEGATIVE and n < 0)
                or (self.domain is PriceDomain.BOUNDED
                    and not self.lower_bound <= value <= self.upper_bound)):
            _fail("PRICE_DOMAIN", "price", "price violates its declared domain")
        return value

    def quantize(self, value, purpose) -> Decimal:
        """Buy limits/sell triggers floor; sell limits/buy triggers ceil.

        Marks use half-even. Revalidate after rounding, including zero/bounds.
        """
        purpose = _enum(PricePurpose, purpose)
        mode = (RoundingMode.HALF_EVEN if purpose is PricePurpose.MARK else
                RoundingMode.FLOOR if purpose in (PricePurpose.LIMIT_BUY, PricePurpose.TRIGGER_SELL)
                else RoundingMode.CEILING)
        return self.validate(self.quantum.quantize(self.validate(value), mode))


def validate_rate(value, *, allow_negative=False) -> Decimal:
    """Rates/rebates are not prices; negative borrow rates require opt-in."""
    if not isinstance(allow_negative, bool):
        _fail("INVALID_NUMERIC_POLICY", "allow_negative", "expected a boolean")
    n, s = _parts(value)
    if n < 0 and not allow_negative:
        _fail("RATE_DOMAIN", "rate", "negative rate requires an explicit policy")
    return _decimal(n, s)


def quote_budget_to_base(budget, price, lot, *, mode, fee_role, fee_rate="0") -> Decimal:
    """Planning gross base only, at one assumed positive price, before posting.

    Gross base is lot * floor(budget / (price * lot * (1 + fee_rate))) for
    quote-fee-inclusive mode; notional mode omits the fee factor. Negative
    rates denote explicit rebates.
    No depth, fee minimum, posting round, reservation or available net output is
    simulated, so this does not guarantee an affordable posted fill. Inclusive
    non-quote fees need a separate conversion policy.
    """
    mode, role = _enum(BudgetMode, mode), _enum(FeeCurrencyRole, fee_role)
    if not isinstance(lot, DecimalQuantumV1):
        _fail("INVALID_QUANTUM", "lot", "expected DecimalQuantumV1")
    b, p, rate, step = map(_ratio, (budget, price, fee_rate, lot.step))
    if b < 0 or p <= 0 or rate <= -1:
        _fail("INVALID_BUDGET", "budget/price/rate", "requires budget >= 0, price > 0, rate > -1")
    if mode is BudgetMode.FEE_INCLUSIVE and role is not FeeCurrencyRole.QUOTE:
        _fail("UNSUPPORTED_BUDGET", "fee_role", "inclusive non-quote fee needs explicit FX/net-output policy")
    factor = Fraction(1)
    if mode is BudgetMode.FEE_INCLUSIVE:
        factor = Fraction(_checked(rate.denominator + rate.numerator), rate.denominator)
    # Check every rational intermediate, including products before reduction.
    value = b
    for divisor in (p, factor, step):
        value = Fraction(_checked(value.numerator * divisor.denominator),
                         _checked(value.denominator * divisor.numerator))
    return lot.amount(_rounded(value.numerator, value.denominator, RoundingMode.FLOOR))


@dataclass(frozen=True)
class CurrencyRoundingPolicyV1:
    currency: str
    quantum: DecimalQuantumV1
    rounding: RoundingMode = RoundingMode.HALF_EVEN

    def __post_init__(self):
        require_identifier(self.currency, "currency")
        if not isinstance(self.quantum, DecimalQuantumV1):
            _fail("INVALID_QUANTUM", "quantum", "expected DecimalQuantumV1")
        object.__setattr__(self, "rounding", _enum(RoundingMode, self.rounding))

    def post(self, amount) -> Decimal:
        """Round one posting event; callers must not silently coalesce events."""
        return self.quantum.quantize(amount, self.rounding)


@dataclass(frozen=True)
class NumericToleranceV1:
    unit: str
    absolute: float
    relative: float

    def __post_init__(self):
        require_identifier(self.unit, "unit")
        for field in ("absolute", "relative"):
            value = getattr(self, field)
            if isinstance(value, bool) or not isinstance(value, (float, Integral)):
                _fail("INVALID_TOLERANCE", field, "finite nonnegative tolerance required")
            try:
                value = float(value)
            except (ValueError, OverflowError):
                _fail("INVALID_TOLERANCE", field, "finite nonnegative tolerance required")
            if not isfinite(value) or value < 0:
                _fail("INVALID_TOLERANCE", field, "finite nonnegative tolerance required")
            object.__setattr__(self, field, value)

    def close(self, left, right, *, unit) -> bool:
        """Analytical-only abs+relative tolerance in one explicitly named unit."""
        if unit != self.unit:
            _fail("UNIT_MISMATCH", "tolerance", "comparison requires the policy's unit")
        values = []
        for value in (left, right):
            if isinstance(value, bool) or not isinstance(value, (float, Integral)):
                _fail("INVALID_NUMBER", "comparison", "expected a real analytical scalar")
            try:
                values.append(float(value))
            except (ValueError, OverflowError):
                _fail("NUMERIC_OVERFLOW", "comparison", "analytical scalar exceeds f64")
        left, right = values
        if not isfinite(left) or not isfinite(right):
            _fail("NONFINITE_NUMBER", "comparison", "finite analytical values required")
        difference = abs(left - right)
        bound = self.absolute + self.relative * max(abs(left), abs(right))
        if not isfinite(difference) or not isfinite(bound):
            _fail("NUMERIC_OVERFLOW", "comparison", "tolerance intermediate overflow")
        return difference <= bound
