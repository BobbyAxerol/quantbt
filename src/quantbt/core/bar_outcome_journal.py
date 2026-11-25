"""Audit observer of committed linear fills and actual entitlement boundaries."""
import math
from numbers import Real

from .outcome_source import OutcomeInvalid
from .position_episodes import near


class BarOutcomeJournalV1:
    """No commands, price discovery or equity mutation; bounded attribution only."""

    def __init__(self, symbols, multipliers, *, limit=16384):
        self.symbols = tuple(symbols)
        self.multipliers = tuple(map(float, multipliers))
        self.positions = [0.] * len(self.symbols)
        self.basis = [0.] * len(self.symbols)
        self.rows = []
        self.fill_count = 0
        self.dropped_rows = 0
        self.limit = limit

    def append(self, bar, kind, symbol, before, after, quantity=0., price=0.,
               gross=0., fee=0., funding=0., adjustment=0., fill_index=-1, reason=""):
        values = (before, after, quantity, price, gross, fee, funding, adjustment)
        if not all(math.isfinite(v) for v in values):
            raise OutcomeInvalid("nonfinite committed bar outcome fact")
        if len(self.rows) < self.limit:
            self.rows.append((int(bar), kind, int(symbol), *map(float, values), int(fill_index), str(reason)))
        else:
            self.dropped_rows += 1

    def fill(self, *, bar, symbol, before, quantity, price, fee, reason="fill", recorded_gross=None):
        values = (before, quantity, price, fee) + (() if recorded_gross is None else (recorded_gross,))
        if any(isinstance(value, bool) or not isinstance(value, Real) or not math.isfinite(value) for value in values):
            raise OutcomeInvalid("finite real committed fill observations required")
        before, quantity, price, fee = map(float, (before, quantity, price, fee))
        if recorded_gross is not None:
            recorded_gross = float(recorded_gross)
        near(before, self.positions[symbol], "bar journal actual inventory", quantity=True)
        if not quantity or price <= 0 or fee < 0:
            raise OutcomeInvalid("nonzero committed quantity and positive execution price required")
        after = before + quantity
        basis = self.basis[symbol]
        reducing = before != 0 and (quantity > 0) != (before > 0)
        closed = min(abs(before), abs(quantity)) if reducing else 0.
        gross = closed * (price - basis) * (1 if before > 0 else -1) * self.multipliers[symbol]
        if recorded_gross is not None:
            near(recorded_gross, gross, "bar engine realized basis witness")
            gross = recorded_gross
        if before == 0 or not reducing:
            self.basis[symbol] = (abs(before) * basis + abs(quantity) * price) / abs(after)
        elif after == 0:
            self.basis[symbol] = 0.
        elif (after > 0) != (before > 0):
            self.basis[symbol] = price
        self.append(bar, "fill", symbol, before, after, quantity, price, gross, fee,
                    fill_index=self.fill_count, reason=reason)
        self.positions[symbol] = after
        self.fill_count += 1

    def funding(self, *, bar, symbol, position, cost):
        near(position, self.positions[symbol], "bar funding entitlement", quantity=True)
        self.append(bar, "funding", symbol, position, position, funding=cost)

    def adjustment(self, *, bar, amount):
        self.append(bar, "adjustment", -1, 0., 0., adjustment=amount, reason="liquidation_writeoff")

    def terminate(self, *, bar, positions, prices, pre_equity):
        for symbol, (position, price) in enumerate(zip(positions, prices)):
            near(position, self.positions[symbol], "bar non-fill termination inventory", quantity=True)
            if position:
                self.append(bar, "termination", symbol, position, 0., price=price,
                    reason="non_fill_liquidation")
                self.positions[symbol] = 0.
        self.adjustment(bar=bar, amount=-pre_equity)

    def unrealized(self, closes):
        return tuple(float(p * (float(price) - basis) * multiplier)
            for p, price, basis, multiplier in zip(self.positions, closes, self.basis, self.multipliers))
