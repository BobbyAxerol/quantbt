"""Independent supplied-wallet NAV reduction, not a live account or simulator."""
from dataclasses import dataclass
from fractions import Fraction

from .spot164_math import Currency


def integer(value, label):
    if type(value) is not int:
        raise TypeError(label+" must be an exact integer")


@dataclass(frozen=True, slots=True)
class Wallet:
    currency: Currency
    buckets: tuple[int, ...]

    def __post_init__(self):
        if type(self.currency) is not Currency:
            raise TypeError("declared Currency required")
        values = tuple(self.buckets)
        if len(values) != 7:
            raise ValueError("seven declared native wallet buckets required")
        for value in values:
            integer(value, "wallet count")
            if value < 0:
                raise ValueError("negative wallet bucket")
        object.__setattr__(self, "buckets", values)

    @property
    def net_count(self):
        available, reserved, locked, principal, interest, receivable, payable = self.buckets
        return available+reserved+locked+receivable-principal-interest-payable


@dataclass(frozen=True, slots=True)
class Fx:
    currency: Currency
    value: Fraction
    economic_at: int
    available_at: int
    maximum_age_ns: int

    def __post_init__(self):
        if type(self.currency) is not Currency or type(self.value) not in (str, int, Fraction):
            raise TypeError("declared currency and exact price required")
        value = Fraction(self.value)
        if value <= 0:
            raise ValueError("positive FX required")
        for item in (self.economic_at, self.available_at, self.maximum_age_ns):
            integer(item, "price clock")
        if self.economic_at > self.available_at or self.maximum_age_ns < 0:
            raise ValueError("invalid explicit FX clocks")
        object.__setattr__(self, "value", value)


def nav(wallets: tuple[Wallet, ...], prices: tuple[Fx, ...], *, as_of: int) -> Fraction:
    """Value only supplied observations; no price discovery, forward fill or UPL."""
    integer(as_of, "valuation clock")
    fx = {}
    for price in prices:
        if type(price) is not Fx or price.currency.code in fx:
            raise ValueError("unique explicit FX records required")
        fx[price.currency.code] = price
    result, seen = Fraction(0), set()
    for row in wallets:
        if type(row) is not Wallet or row.currency.code in seen:
            raise ValueError("unique explicit wallet records required")
        seen.add(row.currency.code)
        price = fx.get(row.currency.code)
        if price is None or price.currency != row.currency:
            raise ValueError("missing or conflicting FX")
        if price.available_at > as_of or not 0 <= as_of-price.economic_at <= price.maximum_age_ns:
            raise ValueError("stale or future FX")
        result += row.net_count*row.currency.quantum*price.value
    return result
