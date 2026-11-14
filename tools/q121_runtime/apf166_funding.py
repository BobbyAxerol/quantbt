"""Opt-in matched USD reserve inputs; native carry remains the only ledger."""
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from types import MappingProxyType

from .cold164.oracles import book_count

QUANTUM = "0.00000001"
CASES = MappingProxyType({
    "P0": (0, 2000, 0), "Pcash5": (5, 1900, 0), "Pnew5": (5, 1900, 100),
    "Pcash10": (10, 1800, 0), "Pnew10": (10, 1800, 200),
})


@dataclass(frozen=True)
class FundingQuote:
    usd_per_usdt: str
    economic_at_ns: int
    available_at_ns: int
    source_revision: str

    def __post_init__(self):
        if type(self.usd_per_usdt) is not str or type(self.source_revision) is not str:
            raise ValueError("exact decimal text and source revision required")
        try:
            value = Decimal(self.usd_per_usdt)
        except InvalidOperation as error:
            raise ValueError("invalid FX decimal text") from error
        if (not value.is_finite() or value <= 0
                or any(type(v) is not int for v in (self.economic_at_ns, self.available_at_ns))
                or self.available_at_ns < self.economic_at_ns
                or len(self.source_revision) != 64
                or any(c not in "0123456789abcdef" for c in self.source_revision)):
            raise ValueError("explicit positive source/revision/clock qualified USD/USDT quote required")


@dataclass(frozen=True)
class JointCase:
    name: str
    opening_at_ns: int
    quote: FundingQuote

    def __post_init__(self):
        if self.name not in CASES or type(self.opening_at_ns) is not int or type(self.quote) is not FundingQuote:
            raise ValueError("exact joint case/opening/quote required")
        if (self.quote.available_at_ns > self.opening_at_ns
                or self.opening_at_ns + 4 * 10**6 - self.quote.economic_at_ns > 7200 * 10**9):
            raise ValueError("funding quote future or stale at opening; no refresh/backfill")

    @property
    def reserve_input_count(self):
        percent = CASES[self.name][0]
        return 20_000 * percent // 100 * 100_000_000

    @property
    def entry_caps(self):
        return {"carry_usdt": CASES[self.name][1], "ta_usd": CASES[self.name][2]}


def funding_events(case, *, accepted_input_count=None, paid_output_count=None):
    """Lower a declared quote, not account state; do not apply these rows in Python.

    Payment amount is an explicit modeled input computed with the existing
    exact fixture equation. Native acceptance/postings must independently
    validate it. Rejection never authorizes a fabricated payment or USD credit.
    """
    from quantbt.core.carry import CarryEvent

    if type(case) is not JointCase:
        raise TypeError("funding requires a qualified joint case")
    requested = case.reserve_input_count
    if not requested:
        if accepted_input_count is not None or paid_output_count is not None:
            raise ValueError("P0 has no reserve conversion")
        return ()
    accepted = requested if accepted_input_count is None else accepted_input_count
    if type(accepted) is not int or not 0 < accepted <= requested:
        raise ValueError("accepted input exceeds the single finite reserve")
    expected = book_count(Fraction(accepted) * Fraction(QUANTUM) * Fraction(case.quote.usd_per_usdt),
                          QUANTUM, rounding="nearest_even")
    paid = expected if paid_output_count is None else paid_output_count
    if type(paid) is not int or not 0 <= paid <= expected:
        raise ValueError("payment exceeds modeled receivable")
    # Fixed identities prohibit refilling the same quote capacity using new IDs.
    request_id = 900_000_000 + list(CASES).index(case.name) * 16
    opening = case.opening_at_ns
    rows = [CarryEvent(request_id, "redeem_request",
        (0, 0, 2, requested, opening + 10**9, requested, 1),
        opening + 2 * 10**6, opening + 2 * 10**6, 121166, 1,
        rate=case.quote.usd_per_usdt, received_at=opening + 2 * 10**6),
        CarryEvent(request_id + 1, "redeem_accept", (request_id, accepted),
        opening + 3 * 10**6, opening + 3 * 10**6, 121166, 2,
        received_at=opening + 3 * 10**6)]
    if paid:
        rows.append(CarryEvent(request_id + 2, "redeem_payment", (request_id, paid),
            opening + 4 * 10**6, opening + 4 * 10**6, 121166, 3,
            received_at=opening + 4 * 10**6))
    return tuple(rows)
