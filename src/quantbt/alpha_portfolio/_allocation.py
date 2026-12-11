"""Exact opening capital grants on the account's existing minor-unit grid."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from decimal import Decimal
from fractions import Fraction
from types import MappingProxyType

from ..contracts._shared import ContractError, content_digest
from ..contracts.numeric import checked_count
from .spec import _decimal_text, _identifier


@dataclass(frozen=True, slots=True, weakref_slot=True, init=False)
class StaticAllocation:
    """Compute opening grants without posting cash or holding controller state."""

    weights: Mapping[str, Decimal]
    _fractions: Mapping[str, Fraction] = field(repr=False)

    def __init__(self, weights):
        if not isinstance(weights, Mapping) or not weights:
            raise ContractError("INVALID_WEIGHTS", "weights", "expected an explicit nonempty owner weight mapping")
        normalized = {}
        fractions = {}
        for owner, value in weights.items():
            _identifier(owner, "weights.owner")
            path = f"weights.{owner}"
            if isinstance(value, Mapping):
                if set(value) != {"$decimal"} or type(value["$decimal"]) is not str:
                    raise ContractError("INVALID_WEIGHTS", path, "expected an exact decimal tag")
                value = value["$decimal"]
            amount = Decimal(_decimal_text(value, path))
            if amount < 0:
                raise ContractError("INVALID_WEIGHTS", path, "weight must be nonnegative")
            normalized[owner] = amount
            fractions[owner] = Fraction(amount)
        if sum(fractions.values(), Fraction(0)) > 1:
            raise ContractError("INVALID_WEIGHTS", "weights", "total weight must not exceed one")
        object.__setattr__(self, "weights", MappingProxyType(normalized))
        object.__setattr__(self, "_fractions", MappingProxyType(fractions))

    @classmethod
    def from_params(cls, params):
        """Use as the trusted registry factory with a declared weights mapping."""
        if not isinstance(params, Mapping) or set(params) != {"weights"}:
            raise ContractError("INVALID_FIELDS", "capital_policy.params", "expected a weights mapping")
        return cls(params["weights"])

    def initial_grants(self, opening_count: int, owners: tuple[str, ...]) -> tuple[tuple[str, int], ...]:
        if type(opening_count) is not int or opening_count < 0:
            raise ContractError("INVALID_COUNT", "opening_count", "expected a nonnegative exact int64 count")
        checked_count(opening_count)
        if type(owners) is not tuple:
            raise ContractError("INVALID_FIELDS", "owners", "expected an ordered owner tuple")
        for owner in owners:
            _identifier(owner, "owners")
        if len(set(owners)) != len(owners):
            raise ContractError("DUPLICATE_OWNER", "owners", "opening priority must list each owner once")
        if set(owners) != self.weights.keys():
            raise ContractError("WEIGHT_OWNER_MISMATCH", "weights", "every known owner requires an explicit weight",
                                details={"missing": sorted(set(owners) - self.weights.keys()),
                                         "unknown": sorted(self.weights.keys() - set(owners))})
        return tuple((owner, (opening_count * self._fractions[owner].numerator) // self._fractions[owner].denominator)
                     for owner in owners)

    def to_params(self):
        """Canonical parameters for a versioned ComponentRef."""
        return {"weights": {owner: {"$decimal": format(value, "f")} for owner, value in self.weights.items()}}

    def to_metadata(self):
        return {"schema": "quantbt.mac.static-allocation.v1", "activation": "opening_only",
                "rounding": "floor_native_count", "params": self.to_params()}

    @property
    def fingerprint(self):
        return content_digest(self.to_metadata())
