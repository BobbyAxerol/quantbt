"""Exact input quantization for the opt-in TA grid research profile, not a matcher."""
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from fractions import Fraction

PROFILE = "packet_b_ta_grid_v1"
MAX_COUNT = 2**63 - 1


def positive(value):
    if not isinstance(value, (str, int, Fraction)) or isinstance(value, bool):
        raise ValueError("exact positive decimal/rational required; no float coercion")
    try:
        if isinstance(value, str):
            if len(value) > 128:
                raise ValueError("bounded numeric text required")
            decimal = Decimal(value)
            if not decimal.is_finite() or abs(decimal.as_tuple().exponent) > 128:
                raise ValueError("bounded finite decimal required")
        result = Fraction(value)
    except (ValueError, InvalidOperation, ZeroDivisionError) as error:
        raise ValueError("invalid exact decimal/rational") from error
    if result <= 0 or max(result.numerator.bit_length(), result.denominator.bit_length()) > 256:
        raise ValueError("bounded positive value required")
    return result


def count(value, *, up):
    result = -(-value.numerator // value.denominator) if up else value.numerator // value.denominator
    if not 0 < result <= MAX_COUNT:
        raise ValueError("nonpositive or unrepresentable grid count")
    return result


@dataclass(frozen=True)
class Protection:
    side: int
    entry_price: Fraction
    raw_stop: Fraction
    raw_take: Fraction
    stop_ticks: int
    take_ticks: int
    tick: Fraction

    @property
    def errors(self):
        return (self.stop_ticks * self.tick - self.raw_stop,
                self.take_ticks * self.tick - self.raw_take)


@dataclass(frozen=True)
class TAGrid:
    tick: Fraction = Fraction(1, 100)
    lot: Fraction = Fraction(1, 1000)

    def __post_init__(self):
        if self.tick != Fraction(1, 100) or self.lot != Fraction(1, 1000):
            raise ValueError("grid v1 fixes USD tick .01 and ETH lot .001")

    def price_ticks(self, source_price):
        ticks = positive(source_price) / self.tick
        if ticks.denominator != 1:
            raise ValueError("off-grid source price; never snap observed OHLC")
        return count(ticks, up=False)

    def entry_lots(self, budget_usd, executable_price):
        # Cap is notional, not fee-inclusive. Native charges the declared fee
        # separately and can reject/reduce a request under shared capital.
        self.price_ticks(executable_price)
        return count(positive(budget_usd) / positive(executable_price) / self.lot, up=False)

    def protection(self, *, side, actual_fill_price, stop_distance):
        if type(side) is not int or side not in (-1, 1):
            raise ValueError("one signed actual entry side required")
        entry, distance = positive(actual_fill_price), positive(stop_distance)
        stop, take = entry * (1 - side * distance), entry * (1 + side * 2 * distance)
        if stop <= 0 or take <= 0:
            raise ValueError("nonpositive protection; no clipping")
        stop_ticks = count(stop / self.tick, up=side == 1)
        take_ticks = count(take / self.tick, up=side == 1)
        quantized_stop, quantized_take = stop_ticks * self.tick, take_ticks * self.tick
        if not (quantized_stop < entry < quantized_take if side == 1
                else quantized_take < entry < quantized_stop):
            raise ValueError("quantization collapsed or crossed protection")
        return Protection(side, entry, stop, take, stop_ticks, take_ticks, self.tick)


def expected_bar_exit(protection, *, opening, high, low, closing):
    """Independent completed-bar golden only; never a live callback/fill fact.

    The native bridge must establish its own causal bar authority. This helper
    cannot authorize a synthetic OHLC path, reserve funds or book an execution.
    """
    if type(protection) is not Protection:
        raise TypeError("versioned grid protection required")
    o, h, l, c = map(positive, (opening, high, low, closing))
    if not l <= min(o, c) <= max(o, c) <= h:
        raise ValueError("inconsistent completed OHLC")
    stop, take = protection.stop_ticks * protection.tick, protection.take_ticks * protection.tick
    if protection.side == 1:
        if l <= stop:
            return "STOP", min(o, stop)
        if h >= take:
            return "TAKE", take
    else:
        if h >= stop:
            return "STOP", max(o, stop)
        if l <= take:
            return "TAKE", take
    return None
