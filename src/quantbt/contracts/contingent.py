"""Exact contingent levels and actual-Q0 quotas, not double working reservations.

The caller owns anchor selection and activation policy. These pure resolvers
do not match orders, reserve capital, infer fills, or calculate fees.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from math import gcd
from numbers import Integral

from .numeric import (
    ContractError as ContractError, RoundingMode, _checked, _fail, _rounded, checked_count,
)


_MAX_TARGETS = 64


def _positive_count(value, field):
    value = checked_count(value)
    if value <= 0:
        _fail("INVALID_COUNT", field, "expected a strictly positive count")
    return value


def _positive_anchor(value, field):
    # Actual price*quantity sums may exceed int64; anchors retain i128 units.
    if isinstance(value, bool) or not isinstance(value, Integral):
        _fail("INVALID_COUNT", field, "expected an exact integer anchor component")
    value = _checked(int(value))
    if value <= 0:
        _fail("INVALID_ANCHOR", field, "anchor components must be strictly positive")
    return value


@dataclass(frozen=True, slots=True)
class LevelSpecV1:
    kind: str
    numerator: int
    denominator: int = 1

    def __post_init__(self):
        if not isinstance(self.kind, str) or self.kind not in {
            "absolute_ticks", "distance_ticks", "fraction",
        }:
            _fail("INVALID_LEVEL_SPEC", "kind", "unsupported contingent level kind")
        numerator = _positive_count(self.numerator, "numerator")
        denominator = _positive_count(self.denominator, "denominator")
        if self.kind != "fraction" and denominator != 1:
            _fail("INVALID_LEVEL_SPEC", "denominator", "tick counts require denominator one")
        object.__setattr__(self, "numerator", numerator)
        object.__setattr__(self, "denominator", denominator)


def resolve_level_v1(spec: LevelSpecV1, *, anchor_numerator: int, anchor_denominator: int,
                     entry_side: int, is_profit: bool, rounding: RoundingMode) -> int:
    """Resolve positive ticks from an exact actual-fill or actual-VWAP anchor."""
    if not isinstance(spec, LevelSpecV1):
        _fail("INVALID_LEVEL_SPEC", "spec", "expected LevelSpecV1")
    anchor_numerator = _positive_anchor(anchor_numerator, "anchor_numerator")
    anchor_denominator = _positive_anchor(anchor_denominator, "anchor_denominator")
    anchor = Fraction(anchor_numerator, anchor_denominator)
    entry_side = checked_count(entry_side)
    if entry_side not in {-1, 1}:
        _fail("INVALID_SIDE", "entry_side", "entry side must be -1 or 1")
    if not isinstance(is_profit, bool):
        _fail("INVALID_LEVEL_SPEC", "is_profit", "expected an explicit boolean")
    direction = entry_side if is_profit else -entry_side
    if spec.kind == "absolute_ticks":
        numerator, denominator = spec.numerator, 1
    elif spec.kind == "distance_ticks":
        distance = _checked(spec.numerator * anchor.denominator)
        numerator = _checked(anchor.numerator + direction * distance)
        denominator = anchor.denominator
    else:
        distance = Fraction(spec.numerator, spec.denominator)
        factor_numerator = _checked(distance.denominator + direction * distance.numerator)
        if factor_numerator <= 0:
            _fail("PRICE_DOMAIN", "level", "resolved price must be strictly positive")
        factor = Fraction(factor_numerator, distance.denominator)
        # Match native ratio cancellation before checked products.
        left = gcd(anchor.numerator, factor.denominator)
        right = gcd(factor.numerator, anchor.denominator)
        numerator = _checked((anchor.numerator // left) * (factor.numerator // right))
        denominator = _checked((anchor.denominator // right) * (factor.denominator // left))
    if numerator <= 0:
        _fail("PRICE_DOMAIN", "level", "resolved price must be strictly positive")
    ticks = _rounded(numerator, denominator, rounding)
    if ticks <= 0:
        _fail("PRICE_DOMAIN", "level", "rounded price must be strictly positive")
    return ticks


@dataclass(frozen=True, slots=True)
class QuantitySpecV1:
    kind: str
    numerator: int
    denominator: int = 1

    def __post_init__(self):
        if not isinstance(self.kind, str) or self.kind not in {"fixed_lots", "share"}:
            _fail("INVALID_QUANTITY_SPEC", "kind", "unsupported contingent quantity kind")
        numerator = _positive_count(self.numerator, "numerator")
        denominator = _positive_count(self.denominator, "denominator")
        if self.kind == "fixed_lots" and denominator != 1:
            _fail("INVALID_QUANTITY_SPEC", "denominator", "fixed lots require denominator one")
        if self.kind == "share" and numerator > denominator:
            _fail("INVALID_QUANTITY_SPEC", "share", "target share must be in (0, 1]")
        object.__setattr__(self, "numerator", numerator)
        object.__setattr__(self, "denominator", denominator)


@dataclass(frozen=True, slots=True)
class TargetAllocationV1:
    target_lots: tuple[int, ...]
    runner_lots: int

    def __post_init__(self):
        if not isinstance(self.target_lots, tuple) or not 1 <= len(self.target_lots) <= _MAX_TARGETS:
            _fail("INVALID_ALLOCATION", "target_lots", "expected 1..64 immutable target counts")
        targets = tuple(checked_count(value) for value in self.target_lots)
        runner = checked_count(self.runner_lots)
        if runner < 0 or any(value < 0 for value in targets):
            _fail("INVALID_ALLOCATION", "lots", "allocated lots must be nonnegative")
        _positive_count(_checked(sum(targets) + runner), "actual_lots")
        object.__setattr__(self, "target_lots", targets)
        object.__setattr__(self, "runner_lots", runner)


def allocate_targets_v1(actual_lots: int, targets: tuple[QuantitySpecV1, ...]) -> TargetAllocationV1:
    """Floor each share of the same actual Q0; leave unallocated lots to the runner."""
    actual_lots = _positive_count(actual_lots, "actual_lots")
    if not isinstance(targets, tuple) or not 1 <= len(targets) <= _MAX_TARGETS:
        _fail("INVALID_TARGETS", "targets", "expected a tuple of 1..64 QuantitySpecV1 targets")
    total_share = Fraction(0)
    fixed_lots = 0
    # Validate exact quotas before any independent Q0 floor rounding.
    for target in targets:
        if not isinstance(target, QuantitySpecV1):
            _fail("INVALID_QUANTITY_SPEC", "targets", "expected QuantitySpecV1")
        if target.kind == "share":
            share = Fraction(target.numerator, target.denominator)
            common = gcd(total_share.denominator, share.denominator)
            numerator = _checked(
                _checked(total_share.numerator * (share.denominator // common))
                + _checked(share.numerator * (total_share.denominator // common))
            )
            denominator = _checked(total_share.denominator * (share.denominator // common))
            total_share = Fraction(numerator, denominator)
            if total_share > 1:
                _fail("TARGET_OVERSUBSCRIPTION", "shares", "exact target shares exceed one")
        else:
            fixed_lots = _checked(fixed_lots + target.numerator)
            if fixed_lots > actual_lots:
                _fail("TARGET_OVERSUBSCRIPTION", "fixed_lots", "fixed target lots exceed actual Q0")
    allocations = []
    allocated = 0
    for target in targets:
        if target.kind == "fixed_lots":
            lots = target.numerator
        else:
            share = Fraction(target.numerator, target.denominator)
            lots = _rounded(_checked(actual_lots * share.numerator), share.denominator,
                            RoundingMode.FLOOR)
        allocated = _checked(allocated + lots)
        if allocated > actual_lots:
            _fail("TARGET_OVERSUBSCRIPTION", "target_lots", "target lots exceed actual Q0")
        allocations.append(lots)
    return TargetAllocationV1(tuple(allocations), checked_count(actual_lots - allocated))
