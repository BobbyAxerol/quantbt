"""Independent exact-count dust reference, not an account or risk engine.

Only positive-price multiplier-one spot buys with a nonnegative quote fee and
half-even quote rounding are modeled. No native sizing/accounting code is used.
"""
from dataclasses import dataclass
from fractions import Fraction


def integer(value, name, *, minimum=0):
    if type(value) is not int or not minimum <= value <= 2**63 - 1:
        raise ValueError(name + " must be a bounded nonnegative integer")
    return value


def half_even(value):
    value = Fraction(value)
    if value < 0:
        return -half_even(-value)
    whole, remainder = divmod(value.numerator, value.denominator)
    return whole + (2 * remainder > value.denominator
                    or 2 * remainder == value.denominator and whole % 2 == 1)


@dataclass(frozen=True)
class QuoteBuy:
    quantity_quantum: str = "0.0001"
    price_quantum: str = "0.01"
    quote_quantum: str = "0.00000001"
    fee_rate: str = "0.0004"
    mode: str = "fee_inclusive"
    lattice_step: int = 1
    maximum_lots: int = 1_000_000_000

    def __post_init__(self):
        if any(type(v) is not str or Fraction(v) <= 0 for v in (
                self.quantity_quantum, self.price_quantum, self.quote_quantum)):
            raise ValueError("positive exact spot/currency quanta required")
        if type(self.fee_rate) is not str or Fraction(self.fee_rate) < 0:
            raise ValueError("reference requires a nonnegative quote fee")
        if self.mode not in ("fee_inclusive", "trade_notional"):
            raise ValueError("declared quote-budget mode required")
        integer(self.lattice_step, "lattice step", minimum=1)
        integer(self.maximum_lots, "maximum lots", minimum=1)

    def amounts(self, lots, price_ticks):
        integer(lots, "lots"); integer(price_ticks, "price ticks", minimum=1)
        if lots > self.maximum_lots or lots % self.lattice_step:
            raise ValueError("lot cap/lattice exceeded")
        principal = (lots * Fraction(self.quantity_quantum) * price_ticks
                     * Fraction(self.price_quantum) / Fraction(self.quote_quantum))
        notional, fee = half_even(principal), half_even(principal * Fraction(self.fee_rate))
        if lots and notional == 0:
            raise ValueError("subquantum notional outside this reference scope")
        consumed = notional + (fee if self.mode == "fee_inclusive" else 0)
        return dict(notional_count=notional, fee_count=fee, consumed_count=consumed)

    def affordable(self, budget, price_ticks):
        integer(budget, "budget"); integer(price_ticks, "price ticks", minimum=1)
        # This restriction makes the independent monotone oracle unambiguous;
        # it is not a new production rule for subquantum/Exact currency profiles.
        block = (self.lattice_step * Fraction(self.quantity_quantum) * price_ticks
                 * Fraction(self.price_quantum) / Fraction(self.quote_quantum))
        if block < 1:
            raise ValueError("subquantum lattice outside this reference scope")
        low, high = 0, self.maximum_lots // self.lattice_step
        while low < high:
            midpoint = (low + high + 1) // 2
            if self.amounts(midpoint * self.lattice_step, price_ticks)["consumed_count"] <= budget:
                low = midpoint
            else:
                high = midpoint - 1
        return low * self.lattice_step


def compressed_mask(mask, active_bits):
    """Project a logical subset onto its executable bits; no risk calculation."""
    integer(mask, "mask")
    if (mask >= 256 or type(active_bits) not in (tuple, list)
        or any(type(bit) is not int or bit < 0 or bit >= 8 for bit in active_bits)
        or tuple(sorted(set(active_bits))) != tuple(active_bits)):
        raise ValueError("ordered unique bit positions in the eight-slot scope required")
    return sum(1 << index for index, bit in enumerate(active_bits) if mask & (1 << bit))


def require_capacity(pending_count):
    integer(pending_count, "pending count")
    if pending_count + 1 > 8:
        raise ValueError("pending slots plus candidate exceed eight, including zero completions")


def literal_control():
    terms = QuoteBuy()
    budget, lots, actual, reserve = 200_000_000_000, 5251, 380703, 478534
    paid = terms.amounts(lots, actual)
    remaining = budget - paid["consumed_count"]
    return dict(scope="INDEPENDENT_FIXED_PRICE_REFERENCE_NOT_NATIVE_EXECUTION",
        original_budget_count=budget, actual_fill_lots=lots, actual_fill=paid,
        affordable_lots_at_original_budget=terms.affordable(budget, actual),
        remaining_count=remaining, reserve_price_ticks=reserve,
        reserve_one_lot=terms.amounts(1, reserve),
        reserve_completion_lots=terms.affordable(remaining, reserve),
        actual_price_completion_lots=terms.affordable(remaining, actual),
        repricing_ticks=100000, repricing_completion_lots=terms.affordable(remaining, 100000),
        next_lot_cost_at_repricing=terms.amounts(2, 100000)["consumed_count"],
        maximum_pending_slots=7,
        limits=["Quote rounding is half-even; no minimum fee/rebate/foreign-fee/derivative coverage",
            "Zero completion at one fixed price does not imply no future executable fill",
            "No margin/account/venue execution simulation or production parity claim"])
