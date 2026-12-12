"""Static limits for overlapping NET reductions and allocation of actual mandates."""

from collections import defaultdict
from dataclasses import dataclass

from ..core.outcome_source import OutcomeInvalid
from .netted_risk_attribution import split_counts


def opening_books(rows):
    books = defaultdict(dict)
    if type(rows) is not tuple:
        raise ValueError("opening splits must be immutable")
    for row in rows:
        if type(row) is not tuple or len(row) != 4:
            raise ValueError("expected account, instrument, alpha and signed opening lots")
        account, instrument, alpha, lots = row
        if (
            type(account) is not int
            or type(instrument) is not int
            or type(alpha) is not str
            or not alpha
            or alpha != alpha.strip()
            or type(lots) is not int
            or not lots
            or alpha in books[account, instrument]
        ):
            raise ValueError("invalid or duplicate opening split")
        books[account, instrument][alpha] = lots
    return books


def reduction_limits(roots, owners, initial, commands, maxima):
    """Reserve the highest requested TOTAL once per order, never add amend leaves."""
    limits = defaultdict(lambda: defaultdict(int))
    for order, cmd in commands.items():
        root = roots[order]
        if len(owners[root.key]) < 2:
            continue
        owned = initial.get(root.key, {}).get(root.owner, 0)
        if cmd.demand_unit != "lots" or maxima.get(order) is None or owned * cmd.side >= 0:
            raise ValueError("shared reductions cannot consume unconfirmed or foreign opening lots")
        limits[root.key][root.owner] += maxima[order]
        if limits[root.key][root.owner] > abs(owned):
            raise ValueError("shared reductions exceed the owner's uncommitted opening lots")
    return limits


@dataclass(frozen=True, slots=True)
class OwnerPortion:
    owner: str
    signed_lots: int
    physical_realized_count: int
    fees: tuple[tuple[int, int], ...]


def forced_lots(lots, held):
    """Only actual pre-fill exposure can affect allocation, never future amendments."""
    weights = tuple((alpha, abs(value)) for alpha, value in sorted(held.items()))
    total = sum(weight for _, weight in weights)
    if any(value * lots > 0 for value in held.values()) or abs(lots) > total:
        raise OutcomeInvalid("maintenance exceeds authorized physical exposure")
    return tuple((alpha, n) for alpha, n in split_counts(lots, weights, total) if n)


def portions(lots, assigned, realized, fees):
    weights = tuple((alpha, abs(size)) for alpha, size in assigned)
    values = dict(split_counts(realized, weights, abs(lots)))
    charges = defaultdict(list)
    for currency, count in fees:
        for alpha, amount in split_counts(count, weights, abs(lots)):
            charges[alpha].append((currency, amount))
    return tuple(OwnerPortion(alpha, size, values[alpha], tuple(charges[alpha])) for alpha, size in assigned)
