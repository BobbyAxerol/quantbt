"""Observed native currency quantization; never a cash or matching owner."""
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
import math


def validate_money_quantization(actual, ideal, precision):
    """A native monetary value may differ only by its half currency unit.

    The small ULP allowance covers the independently reconstructed floating
    average cost, not an account residual or a relative NAV tolerance.
    """
    if type(precision) is not int or not 0 <= precision <= 12:
        raise ValueError("native currency precision required")
    value = Decimal(str(actual))
    quantum = Decimal(1).scaleb(-precision)
    if not value.is_finite() or not math.isfinite(ideal) or value.quantize(quantum) != value:
        raise ValueError("observed money must lie on its finite currency lattice")
    error = abs(value - Decimal(str(ideal)))
    allowance = quantum / 2 + Decimal(str(8 * math.ulp(float(ideal))))
    if error > allowance:
        raise ValueError("native money differs from the independently observed basis beyond quantization")
    return float(value)


@dataclass(frozen=True)
class NativeCashChangeV1:
    wallet_before: str
    wallet_after: str
    commission: str
    precision: int

    def __post_init__(self):
        if type(self.precision) is not int or not 0 <= self.precision <= 12:
            raise ValueError("actual native currency precision required")
        quantum = Decimal(1).scaleb(-self.precision)
        for name in ("wallet_before", "wallet_after", "commission"):
            text = getattr(self, name)
            try:
                value = Decimal(text) if type(text) is str else Decimal("NaN")
                valid = value.is_finite() and value.quantize(quantum) == value
            except InvalidOperation:
                valid = False
            if not valid:
                raise ValueError("exact finite native currency amount required")
        if Decimal(self.commission) < 0:
            raise ValueError("native commission must be nonnegative")

    @property
    def realized_gross(self):
        return Decimal(self.wallet_after) - Decimal(self.wallet_before) + Decimal(self.commission)


class NativeMoneyObserverV1:
    """Observe committed fills/marks against one physical average-cost basis."""

    def __init__(self, symbols, quantity_steps, precision):
        from .bar_outcome_journal import BarOutcomeJournalV1
        self.journal = BarOutcomeJournalV1(symbols, [1.] * len(symbols),
            quantity_steps=quantity_steps, limit=0)
        self.precision = precision
        self.realized_rounding = [0.] * len(symbols)

    def fill(self, fact, *, symbol, bar):
        witness = fact.cash_change
        if type(witness) is not NativeCashChangeV1 or witness.precision != self.precision:
            raise ValueError("actual per-execution native wallet witness required")
        gross = float(witness.realized_gross)
        ideal = self.journal.fill(bar=bar, symbol=symbol, before=self.journal.positions[symbol],
            quantity=fact.signed_quantity, price=fact.price, fee=fact.commission,
            recorded_gross=gross, recorded_money_precision=self.precision)
        self.realized_rounding[symbol] += gross - ideal

    def mark(self, *, prices, native_unrealized, inventory):
        if len(native_unrealized) != len(self.journal.symbols):
            raise ValueError("complete native per-symbol marks required")
        ideal = self.journal.unrealized(prices)
        for symbol, (actual, expected) in enumerate(zip(native_unrealized, ideal)):
            validate_money_quantization(actual, expected, self.precision)
            inventory.observe_currency_rounding(symbol=symbol,
                amount=self.realized_rounding[symbol] + actual - expected)
