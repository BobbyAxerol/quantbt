"""Cold loan reference, not a ledger or an actual/requested-fill accountant.

Counts are quote units of 1e-8; clocks are nonnegative integer nanoseconds.
Only one draw and one repayment attempt are supported. A partial repayment is
terminal for this reference, but its unpaid principal and interest remain due.
Cash snapshots are supplied independently by event clock, never inferred from
proceeds, positions, fills, or native postings. No snapshot implies accrual.
"""

from dataclasses import dataclass, replace
from fractions import Fraction


Q = 100_000_000
DAY_NS = 86_400_000_000_000
YEAR_NS = 365 * DAY_NS


def _nonnegative_integer(name: str, value: int) -> None:
    if type(value) is not int or value < 0:
        raise ValueError(f"{name} must be a nonnegative integer")


@dataclass(frozen=True)
class LoanTerms:
    draw_at_ns: int
    repay_at_ns: int
    capacity_count: int
    principal_count: int = 1000 * Q
    law: str = "nominal_apr"
    rate: Fraction = Fraction(1, 20)
    year_ns: int = YEAR_NS
    capitalizing: bool = False
    quote_quantum: Fraction = Fraction(1, Q)

    def __post_init__(self) -> None:
        for name in ("draw_at_ns", "repay_at_ns", "capacity_count", "principal_count", "year_ns"):
            _nonnegative_integer(name, getattr(self, name))
        if self.repay_at_ns < self.draw_at_ns:
            raise ValueError("repayment clock precedes draw")
        if self.principal_count == 0:
            raise ValueError("declared principal must be positive")
        if (self.law != "nominal_apr" or type(self.rate) is not Fraction
                or self.rate != Fraction(1, 20) or self.year_ns != YEAR_NS
                or self.capitalizing is not False
                or type(self.quote_quantum) is not Fraction
                or self.quote_quantum != Fraction(1, Q)):
            raise ValueError("only simple 5% nominal APR Actual/365 at quote 1e-8 is supported")


@dataclass(frozen=True)
class LoanPoint:
    terms: LoanTerms
    at_ns: int
    cursor_ns: int | None = None
    principal_count: int = 0
    interest_count: int = 0
    drawn: bool = False
    repaid: bool = False

    def __post_init__(self) -> None:
        for name in ("at_ns", "principal_count", "interest_count"):
            _nonnegative_integer(name, getattr(self, name))
        if type(self.drawn) is not bool or type(self.repaid) is not bool:
            raise ValueError("lifecycle flags must be boolean")
        if not self.drawn:
            if (self.cursor_ns is not None or self.principal_count or self.interest_count
                    or self.repaid or self.at_ns > self.terms.draw_at_ns):
                raise ValueError("undrawn point must have no cursor or debt and precede draw")
            return
        _nonnegative_integer("cursor_ns", self.cursor_ns)
        if (self.cursor_ns != self.at_ns
                or not self.terms.draw_at_ns <= self.at_ns <= self.terms.repay_at_ns):
            raise ValueError("drawn point has a stale cursor or out-of-contract clock")
        if (self.principal_count > self.terms.principal_count
                or self.terms.principal_count > self.terms.capacity_count):
            raise ValueError("point exceeds declared principal or capacity")
        if self.repaid:
            if self.at_ns != self.terms.repay_at_ns:
                raise ValueError("repayment point must use declared repayment clock")
            if self.interest_count and self.principal_count != self.terms.principal_count:
                raise ValueError("principal cannot be paid before interest")
        elif self.principal_count != self.terms.principal_count:
            raise ValueError("principal may change only at repayment")

    @property
    def debt_count(self) -> int:
        return self.principal_count + self.interest_count


@dataclass(frozen=True)
class FinancialSnapshot:
    """Actual spendable quote cash immediately before/after a specified event."""

    at_ns: int
    available_cash_count: int

    def __post_init__(self) -> None:
        _nonnegative_integer("at_ns", self.at_ns)
        _nonnegative_integer("available_cash_count", self.available_cash_count)


@dataclass(frozen=True)
class LoanAmounts:
    """One event's immutable resulting point and quote-count movements."""

    point: LoanPoint
    proceeds_count: int = 0
    accrued_count: int = 0
    interest_paid_count: int = 0
    principal_paid_count: int = 0

    def __post_init__(self) -> None:
        for name in ("proceeds_count", "accrued_count", "interest_paid_count", "principal_paid_count"):
            _nonnegative_integer(name, getattr(self, name))

    @property
    def paid_count(self) -> int:
        return self.interest_paid_count + self.principal_paid_count

    @property
    def cash_delta_count(self) -> int:
        return self.proceeds_count - self.paid_count

    @property
    def nav_delta_count(self) -> int:
        """Loan-only NAV movement: draw and debt settlement are not income."""
        return -self.accrued_count


def net_quote_count(point: LoanPoint, snapshot: FinancialSnapshot) -> int:
    """Cash less loan debt, not total portfolio NAV or a fill reconciliation."""
    if snapshot.at_ns != point.at_ns:
        raise ValueError("financial snapshot must match the point's event clock")
    return snapshot.available_cash_count - point.debt_count


def draw(point: LoanPoint, *, at_ns: int) -> LoanAmounts:
    _nonnegative_integer("at_ns", at_ns)
    if point.drawn:
        raise ValueError("repeated draw")
    if at_ns != point.terms.draw_at_ns or at_ns < point.at_ns:
        raise ValueError("draw must use its declared monotone clock")
    if point.terms.principal_count > point.terms.capacity_count:
        raise ValueError("declared principal exceeds capacity")
    after = replace(point, at_ns=at_ns, cursor_ns=at_ns,
                    principal_count=point.terms.principal_count, drawn=True)
    return LoanAmounts(after, proceeds_count=after.principal_count)


def _check_cursor(point: LoanPoint, at_ns: int, cursor_ns: int) -> None:
    _nonnegative_integer("at_ns", at_ns)
    _nonnegative_integer("cursor_ns", cursor_ns)
    if not point.drawn:
        raise ValueError("draw required before accrual or repayment")
    if point.repaid:
        raise ValueError("repayment already attempted; terminal point")
    if cursor_ns != point.cursor_ns:
        raise ValueError("stale accrual cursor")
    if at_ns < point.at_ns or at_ns > point.terms.repay_at_ns:
        raise ValueError("event clock must be monotone and no later than repayment")


def _interest(point: LoanPoint, at_ns: int) -> int:
    # Round each explicit interval, never carry fractional dust or compound I.
    return round(Fraction(point.principal_count) * point.terms.rate
                 * Fraction(at_ns - point.cursor_ns, point.terms.year_ns))


def accrue(point: LoanPoint, *, at_ns: int, cursor_ns: int) -> LoanAmounts:
    _check_cursor(point, at_ns, cursor_ns)
    if at_ns == point.at_ns:
        raise ValueError("explicit accrual clock must strictly advance")
    amount = _interest(point, at_ns)
    after = replace(point, at_ns=at_ns, cursor_ns=at_ns,
                    interest_count=point.interest_count + amount)
    return LoanAmounts(after, accrued_count=amount)


def repay(point: LoanPoint, snapshot: FinancialSnapshot, *,
          budget_count: int, cursor_ns: int) -> LoanAmounts:
    """Accrue first, then pay I before P within actual cash and explicit budget.

    ``repaid`` records an attempt, not forgiveness or necessarily full payment.
    Snapshot cash is pre-repayment; add cash_delta_count to obtain cash after.
    """
    _nonnegative_integer("budget_count", budget_count)
    _check_cursor(point, snapshot.at_ns, cursor_ns)
    if snapshot.at_ns != point.terms.repay_at_ns:
        raise ValueError("repayment must use its declared clock")
    accrued = _interest(point, snapshot.at_ns)
    due_interest = point.interest_count + accrued
    spendable = min(snapshot.available_cash_count, budget_count)
    paid_interest = min(due_interest, spendable)
    paid_principal = min(point.principal_count, spendable - paid_interest)
    after = replace(point, at_ns=snapshot.at_ns, cursor_ns=snapshot.at_ns,
                    principal_count=point.principal_count - paid_principal,
                    interest_count=due_interest - paid_interest, repaid=True)
    return LoanAmounts(after, accrued_count=accrued,
                       interest_paid_count=paid_interest, principal_paid_count=paid_principal)


def expected(terms: LoanTerms, *, accrual_times_ns: tuple[int, ...],
             repayment_cash: FinancialSnapshot, repayment_budget_count: int) -> tuple[LoanAmounts, ...]:
    """Draw, explicit accruals in supplied order, then one repayment attempt.

    No daily schedule is generated or sorted. Gaps accrue at the next explicit
    event, including repayment. Financial snapshots need not follow a flat-cash
    path; only the independently supplied repayment cash constrains payment.
    """
    events = [draw(LoanPoint(terms, terms.draw_at_ns), at_ns=terms.draw_at_ns)]
    for at_ns in accrual_times_ns:
        point = events[-1].point
        events.append(accrue(point, at_ns=at_ns, cursor_ns=point.cursor_ns))
    point = events[-1].point
    events.append(repay(point, repayment_cash, budget_count=repayment_budget_count,
                        cursor_ns=point.cursor_ns))
    return tuple(events)
