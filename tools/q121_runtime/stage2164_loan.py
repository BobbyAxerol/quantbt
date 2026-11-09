"""Cold, single-currency loan witnesses for supplied facts, not an account engine.

Native source contract: carry/borrowing.rs and carry/math.rs. Terms revisions
accrue under OLD terms; draw, accrue, repay and recall advance the carry cursor.
Spot fills and observations do not. Each interval rounds half-even separately,
without fractional dust, capitalization, terminal accrual or fabricated fills.
The Stage 2 baseline is simple 5% Actual/365; rate revisions must be explicit.
Only on-time economic facts are represented; delayed corrections are out of scope.
"""

from dataclasses import dataclass, replace
from fractions import Fraction
from typing import Literal

from .spot164_math import Currency, CurrencyCount, SpotFill, require_funded

DAY_NS = 86_400_000_000_000
YEAR_NS = 365 * DAY_NS

__all__ = (
    "DAY_NS", "YEAR_NS", "LoanTerms", "LoanPoint", "LoanFact", "LoanEvidence",
    "CurrencyMark", "LoanObservation", "LoanReconciliation", "evaluate",
    "net_value", "reconcile",
)


def _integer(value: int, name: str, minimum: int = 0) -> None:
    if type(value) is not int:
        raise TypeError(f"{name} must be an integer, not bool/float")
    if value < minimum:
        raise ValueError(f"{name} must be >= {minimum}")


def _identifier(value: str) -> None:
    if type(value) is not str or not value or value.strip() != value:
        raise ValueError("nonempty unpadded event identifier required")


def _currency(value: Currency) -> None:
    if type(value) is not Currency:
        raise TypeError("Currency required")


def _wallet(rows: tuple[CurrencyCount, ...]) -> dict[str, CurrencyCount]:
    result = {}
    for row in rows:
        if type(row) is not CurrencyCount:
            raise TypeError("CurrencyCount wallet records required")
        if row.count < 0 or row.currency.code in result:
            raise ValueError("negative or duplicate available currency")
        result[row.currency.code] = row
    return result


def _compatible(currencies: tuple[Currency, ...]) -> None:
    known = {}
    for currency in currencies:
        _currency(currency)
        if currency.code in known and known[currency.code] != currency:
            raise ValueError("conflicting currency quantum")
        known[currency.code] = currency


@dataclass(frozen=True, slots=True)
class LoanTerms:
    currency: Currency
    available_at_ns: int
    maximum_age_ns: int
    capacity_count: int
    principal_limit_count: int
    rate: Fraction = Fraction(1, 20)
    grace_until_ns: int = 0
    free_count: int = 0
    minimum_accrual_count: int = 0
    law: str = "nominal_apr"
    period_ns: int = YEAR_NS
    rounding: str = "half_even"
    capitalizing: bool = False

    def __post_init__(self) -> None:
        _currency(self.currency)
        for name in ("available_at_ns", "maximum_age_ns", "capacity_count",
                     "principal_limit_count", "grace_until_ns", "free_count",
                     "minimum_accrual_count", "period_ns"):
            _integer(getattr(self, name), name)
        if type(self.rate) is not Fraction:
            raise TypeError("rate must be an exact Fraction")
        if self.rate < 0:
            raise ValueError("negative borrowing rate")
        if (self.law != "nominal_apr" or self.period_ns != YEAR_NS
                or self.rounding != "half_even" or self.capitalizing is not False):
            raise ValueError("only noncapitalizing nominal APR Actual/365 half_even supported")


@dataclass(frozen=True, slots=True)
class LoanPoint:
    currency: Currency
    at_ns: int
    terms: LoanTerms | None = None
    cursor_ns: int | None = None
    principal_count: int = 0
    interest_count: int = 0
    recalled: bool = False

    def __post_init__(self) -> None:
        _currency(self.currency)
        for name in ("at_ns", "principal_count", "interest_count"):
            _integer(getattr(self, name), name)
        if type(self.recalled) is not bool:
            raise TypeError("recalled must be bool")
        if self.terms is None:
            if self.cursor_ns is not None or self.debt_count or self.recalled:
                raise ValueError("debt/cursor requires supplied terms")
        else:
            if type(self.terms) is not LoanTerms or self.terms.currency != self.currency:
                raise ValueError("terms must match loan currency")
            _integer(self.cursor_ns, "cursor_ns")
            if not self.terms.available_at_ns <= self.cursor_ns <= self.at_ns:
                raise ValueError("invalid accrual cursor or future terms")

    @property
    def debt_count(self) -> int:
        return self.principal_count + self.interest_count


@dataclass(frozen=True, slots=True)
class LoanFact:
    event_id: str
    at_ns: int
    kind: Literal["terms", "draw", "accrue", "repay", "recall", "fill"]
    count: int = 0
    terms: LoanTerms | None = None
    fill: SpotFill | None = None
    available: tuple[CurrencyCount, ...] = ()
    interest_first: bool = True
    partial: bool = True

    def __post_init__(self) -> None:
        _identifier(self.event_id)
        _integer(self.at_ns, "at_ns")
        _integer(self.count, "count")
        if self.kind not in ("terms", "draw", "accrue", "repay", "recall", "fill"):
            raise ValueError("unsupported loan fact kind")
        if type(self.interest_first) is not bool or type(self.partial) is not bool:
            raise TypeError("repayment flags must be bool")
        available = tuple(self.available)
        _wallet(available)
        object.__setattr__(self, "available", available)
        if (self.kind == "terms") != (self.terms is not None):
            raise ValueError("terms payload required only for terms fact")
        if self.terms is not None and type(self.terms) is not LoanTerms:
            raise TypeError("LoanTerms payload required")
        if (self.kind == "fill") != (self.fill is not None):
            raise ValueError("fill payload required only for fill fact")
        if self.fill is not None and type(self.fill) is not SpotFill:
            raise TypeError("SpotFill payload required")
        if self.kind in ("draw", "repay"):
            _integer(self.count, "draw count / repayment budget", 1)
        elif self.count:
            raise ValueError("count belongs only to draw or repayment budget")
        if self.kind not in ("fill", "repay", "recall") and available:
            raise ValueError("pre-event availability belongs only to fill/repay/recall")


@dataclass(frozen=True, slots=True)
class LoanEvidence:
    fact: LoanFact
    before: LoanPoint
    point: LoanPoint
    wallet_deltas: tuple[CurrencyCount, ...] = ()
    accrued_count: int = 0
    drawn_count: int = 0
    interest_paid_count: int = 0
    principal_paid_count: int = 0
    requested_count: int = 0
    disposition: Literal["APPLIED", "OBSERVATION", "REJECTED", "SHORTFALL"] = "APPLIED"

    def __post_init__(self) -> None:
        if type(self.fact) is not LoanFact:
            raise TypeError("LoanFact required")
        if type(self.before) is not LoanPoint or type(self.point) is not LoanPoint:
            raise TypeError("LoanPoint evidence required")
        if self.before.currency != self.point.currency:
            raise ValueError("evidence loan currency differs")
        for name in ("accrued_count", "drawn_count", "interest_paid_count",
                     "principal_paid_count", "requested_count"):
            _integer(getattr(self, name), name)
        deltas = tuple(self.wallet_deltas)
        if any(type(delta) is not CurrencyCount for delta in deltas):
            raise TypeError("CurrencyCount deltas required")
        if len({delta.currency.code for delta in deltas}) != len(deltas):
            raise ValueError("duplicate wallet delta currency")
        _compatible((self.point.currency, *(delta.currency for delta in deltas)))
        object.__setattr__(self, "wallet_deltas", deltas)
        if self.disposition not in ("APPLIED", "OBSERVATION", "REJECTED", "SHORTFALL"):
            raise ValueError("unsupported evidence disposition")

    @property
    def paid_count(self) -> int:
        return self.interest_paid_count + self.principal_paid_count

    @property
    def loan_nav_delta(self) -> CurrencyCount:
        """Loan-only expense; repayment of booked interest is not another loss."""
        return CurrencyCount(self.point.currency, -self.accrued_count)


def _interest(point: LoanPoint, at_ns: int) -> int:
    terms = point.terms
    if terms is None:
        raise ValueError("borrow terms required before carry event")
    if at_ns > terms.available_at_ns + terms.maximum_age_ns:
        raise ValueError("stale borrow rate")
    elapsed = max(0, at_ns - max(point.cursor_ns, terms.grace_until_ns))
    eligible = max(0, point.principal_count - terms.free_count)
    if not elapsed or not eligible or not terms.rate:
        return 0
    amount = eligible * point.currency.quantum * terms.rate * Fraction(elapsed, YEAR_NS)
    return max(terms.minimum_accrual_count, point.currency.count(amount))


def evaluate(point: LoanPoint, facts: tuple[LoanFact, ...], *,
             as_of_ns: int) -> tuple[LoanEvidence, ...]:
    """Check ordered supplied facts; no sorting, event scheduling or account writes.

    For repay, count is a positive budget, not an asserted payment. Supplied
    actual available base bounds payment; quote cash never repays base debt.
    Draw rejection and nonpartial shortfall still retain that event's accrual.
    """
    if type(point) is not LoanPoint:
        raise TypeError("LoanPoint required")
    _integer(as_of_ns, "as_of_ns")
    if point.at_ns > as_of_ns:
        raise ValueError("future opening point")
    output = []
    seen, fills = set(), set()
    for fact in facts:
        if type(fact) is not LoanFact:
            raise TypeError("LoanFact required")
        if fact.event_id in seen:
            raise ValueError("duplicate event identifier")
        seen.add(fact.event_id)
        if not point.at_ns <= fact.at_ns <= as_of_ns:
            raise ValueError("unordered or future event clock")
        before = point
        _compatible((point.currency, *(r.currency for r in fact.available)))
        if fact.kind == "fill":
            if fact.fill.fill_id in fills:
                raise ValueError("duplicate fill identifier")
            fills.add(fact.fill.fill_id)
            flows = require_funded(fact.fill, fact.available)
            _compatible((point.currency, *(r.currency for r in flows)))
            point = replace(point, at_ns=fact.at_ns)
            output.append(LoanEvidence(fact, before, point, flows))
            continue
        if fact.kind == "terms":
            if fact.terms.currency != point.currency or fact.terms.available_at_ns != fact.at_ns:
                raise ValueError("terms currency or availability clock differs")
            accrued = 0 if point.terms is None else _interest(point, fact.at_ns)
            point = replace(point, at_ns=fact.at_ns, cursor_ns=fact.at_ns,
                            terms=fact.terms, interest_count=point.interest_count + accrued)
            output.append(LoanEvidence(fact, before, point, accrued_count=accrued,
                                       disposition="OBSERVATION"))
            continue
        accrued = _interest(point, fact.at_ns)
        point = replace(point, at_ns=fact.at_ns, cursor_ns=fact.at_ns,
                        interest_count=point.interest_count + accrued)
        drawn = interest_paid = principal_paid = requested = 0
        disposition = "APPLIED"
        if fact.kind == "draw":
            requested = fact.count
            if (point.recalled or point.principal_count + requested >
                    min(point.terms.capacity_count, point.terms.principal_limit_count)):
                disposition = "REJECTED"
            else:
                drawn = requested
                point = replace(point, principal_count=point.principal_count + drawn)
        elif fact.kind == "repay":
            requested = min(fact.count, point.debt_count)
            funds = _wallet(fact.available).get(point.currency.code)
            paid = min(requested, 0 if funds is None else funds.count)
            if paid < requested:
                disposition = "SHORTFALL"
                if not fact.partial:
                    paid = 0
            if fact.interest_first:
                interest_paid = min(paid, point.interest_count)
                principal_paid = paid - interest_paid
            else:
                principal_paid = min(paid, point.principal_count)
                interest_paid = paid - principal_paid
            point = replace(point, principal_count=point.principal_count - principal_paid,
                            interest_count=point.interest_count - interest_paid)
        elif fact.kind == "recall":
            point = replace(point, recalled=True)
            requested = point.debt_count
            funds = _wallet(fact.available).get(point.currency.code)
            if requested > (0 if funds is None else funds.count):
                disposition = "SHORTFALL"
        delta = drawn - interest_paid - principal_paid
        flows = () if not delta else (CurrencyCount(point.currency, delta),)
        output.append(LoanEvidence(fact, before, point, flows, accrued, drawn,
                                   interest_paid, principal_paid, requested, disposition))
    return tuple(output)


@dataclass(frozen=True, slots=True)
class CurrencyMark:
    currency: Currency
    value: Fraction
    at_ns: int
    available_at_ns: int
    maximum_age_ns: int

    def __post_init__(self) -> None:
        _currency(self.currency)
        if type(self.value) is not Fraction:
            raise TypeError("mark value must be an exact Fraction")
        if self.value <= 0:
            raise ValueError("positive currency mark required")
        for name in ("at_ns", "available_at_ns", "maximum_age_ns"):
            _integer(getattr(self, name), name)
        if self.available_at_ns < self.at_ns:
            raise ValueError("mark availability precedes economic clock")


def net_value(point: LoanPoint, available: tuple[CurrencyCount, ...],
              marks: tuple[CurrencyMark, ...], *, at_ns: int) -> Fraction:
    """Assets less principal AND accrued interest, using explicit common units.

    This bounded wallet view excludes reservations, claims and derivatives.
    Missing marks never imply zero/peg. Valuation never invents new accrual.
    """
    if type(point) is not LoanPoint:
        raise TypeError("LoanPoint required")
    _integer(at_ns, "at_ns")
    if at_ns < point.at_ns:
        raise ValueError("future loan point at valuation")
    wallet = _wallet(available)
    prices = {}
    for mark in marks:
        if type(mark) is not CurrencyMark:
            raise TypeError("CurrencyMark required")
        if mark.currency.code in prices:
            raise ValueError("duplicate currency mark")
        if mark.available_at_ns > at_ns or at_ns - mark.at_ns > mark.maximum_age_ns:
            raise ValueError("future or stale currency mark")
        prices[mark.currency.code] = mark
    currencies = (point.currency, *(r.currency for r in wallet.values()),
                  *(m.currency for m in prices.values()))
    _compatible(currencies)
    amounts = {code: row.amount for code, row in wallet.items()}
    code = point.currency.code
    amounts[code] = amounts.get(code, Fraction(0)) - point.debt_count * point.currency.quantum
    value = Fraction(0)
    for code, amount in amounts.items():
        if not amount:
            continue
        if code not in prices:
            raise ValueError(f"missing currency mark for {code}")
        value += amount * prices[code].value
    return value


@dataclass(frozen=True, slots=True)
class LoanObservation:
    event_id: str
    at_ns: int
    available: tuple[CurrencyCount, ...]
    principal_count: int
    interest_count: int
    nav: Fraction
    marks: tuple[CurrencyMark, ...]

    def __post_init__(self) -> None:
        _identifier(self.event_id)
        for name in ("at_ns", "principal_count", "interest_count"):
            _integer(getattr(self, name), name)
        if type(self.nav) is not Fraction:
            raise TypeError("observation NAV must be an exact Fraction")
        object.__setattr__(self, "available", tuple(self.available))
        object.__setattr__(self, "marks", tuple(self.marks))
        _wallet(self.available)
        if any(type(mark) is not CurrencyMark for mark in self.marks):
            raise TypeError("CurrencyMark records required")


@dataclass(frozen=True, slots=True)
class LoanReconciliation:
    observations_checked: int
    terminal: LoanObservation
    point: LoanPoint


def _same_wallet(left: tuple[CurrencyCount, ...], right: tuple[CurrencyCount, ...]) -> bool:
    _compatible(tuple(row.currency for row in (*left, *right)))
    return ({r.currency.code: r.count for r in left if r.count}
            == {r.currency.code: r.count for r in right if r.count})


def _check_observation(point: LoanPoint, observation: LoanObservation) -> None:
    if (observation.at_ns != point.at_ns
            or observation.principal_count != point.principal_count
            or observation.interest_count != point.interest_count):
        raise AssertionError("observation clock/principal/interest differs")
    if net_value(point, observation.available, observation.marks,
                 at_ns=observation.at_ns) != observation.nav:
        raise AssertionError("observation NAV omits debt or double-counts flows")


def reconcile(evidence: tuple[LoanEvidence, ...], *, opening: LoanObservation,
              observations: tuple[LoanObservation, ...]) -> LoanReconciliation:
    """Check one post-event observation per supplied fact, including same-time order.

    Local arithmetic only; no native buffers/imports or shared account mutation.
    Nonzero quote cash and unsold/bought-back borrowed base remain in wallets.
    """
    evidence, observations = tuple(evidence), tuple(observations)
    if not evidence or len(evidence) != len(observations):
        raise ValueError("one observation per evidence event required")
    if type(opening) is not LoanObservation:
        raise TypeError("LoanObservation opening required")
    point = evidence[0].before
    _check_observation(point, opening)
    previous = opening
    seen = {opening.event_id}
    for event, observation in zip(evidence, observations, strict=True):
        if type(event) is not LoanEvidence or type(observation) is not LoanObservation:
            raise TypeError("LoanEvidence and LoanObservation required")
        if event.before != point:
            raise AssertionError("disconnected evidence chain")
        if observation.event_id != event.fact.event_id or observation.event_id in seen:
            raise AssertionError("observation event identity/order differs")
        seen.add(observation.event_id)
        if event.fact.kind in ("fill", "repay", "recall") and not _same_wallet(
                previous.available, event.fact.available):
            raise AssertionError("pre-event available wallet differs")
        expected = _wallet(previous.available)
        _compatible(tuple(row.currency for row in (*previous.available, *event.wallet_deltas)))
        for delta in event.wallet_deltas:
            old = expected.get(delta.currency.code)
            count = (0 if old is None else old.count) + delta.count
            if count < 0:
                raise AssertionError("wallet delta spends unavailable currency")
            expected[delta.currency.code] = CurrencyCount(delta.currency, count)
        if not _same_wallet(tuple(expected.values()), observation.available):
            raise AssertionError("observed wallet differs from event flows")
        _check_observation(event.point, observation)
        previous, point = observation, event.point
    return LoanReconciliation(len(observations) + 1, previous, point)
