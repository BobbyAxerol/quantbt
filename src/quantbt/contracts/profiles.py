"""Immutable bitemporal definitions and explicit economic-profile references."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from ._shared import (ContractError, canonical_json, content_digest, require_identifier,
                      strict_json, timestamp_ns)
from .numeric import DecimalQuantumV1, PriceDomain, QuantityUnit


@dataclass(frozen=True)
class RevisionWindowV1:
    effective_from_ns: int
    known_at_ns: int
    effective_to_ns: int | None = None
    basis: str = "historical_vintage"

    def __post_init__(self):
        for name in ("effective_from_ns", "known_at_ns", "effective_to_ns"):
            if getattr(self, name) is not None:
                object.__setattr__(self, name, timestamp_ns(getattr(self, name), name))
        if self.effective_to_ns is not None and self.effective_to_ns <= self.effective_from_ns:
            raise ContractError("INVALID_INTERVAL", "effective_to_ns", "definition intervals are [from,to)")
        if self.basis not in ("historical_vintage", "current_rules_counterfactual"):
            raise ContractError("PROFILE_BASIS", "basis", "declare historical vintage or current-rules counterfactual")

    def permits(self, effective_ns, knowledge_ns, *, allow_counterfactual=False):
        return (self.effective_from_ns <= effective_ns
                and (self.effective_to_ns is None or effective_ns < self.effective_to_ns)
                and (self.known_at_ns <= knowledge_ns or
                     (self.basis == "current_rules_counterfactual" and allow_counterfactual))
                and (self.basis != "current_rules_counterfactual" or allow_counterfactual))


@dataclass(frozen=True)
class ProfileRefV1:
    kind: str
    profile_id: str
    revision: str

    def __post_init__(self):
        if self.kind not in ("product", "fee", "carry", "risk", "settlement"):
            raise ContractError("PROFILE_KIND", "kind", "unknown economic profile kind")
        for name in ("profile_id", "revision"):
            require_identifier(getattr(self, name), name)


@dataclass(frozen=True)
class ProfileRevisionV1:
    ref: ProfileRefV1
    window: RevisionWindowV1
    payload_json: str
    instrument_ids: tuple[str, ...]

    def __post_init__(self):
        if not isinstance(self.ref, ProfileRefV1) or not isinstance(self.window, RevisionWindowV1):
            raise ContractError("PROFILE_TYPE", "profile", "typed ref and window required")
        if not isinstance(self.payload_json, str):
            raise ContractError("PROFILE_PAYLOAD", "payload_json", "expected a JSON object encoded as a string")
        try:
            value = strict_json(self.payload_json)
        except ValueError as error:
            raise ContractError("PROFILE_PAYLOAD", "payload_json", str(error)) from error
        if not isinstance(value, dict):
            raise ContractError("PROFILE_PAYLOAD", "payload", "expected a JSON object")
        object.__setattr__(self, "payload_json", canonical_json(value))
        ids = tuple(sorted(self.instrument_ids))
        if not ids or len(ids) != len(set(ids)):
            raise ContractError("PROFILE_APPLICABILITY", "instrument_ids", "explicit unique applicability required")
        for value in ids:
            require_identifier(value, "instrument_ids")
        object.__setattr__(self, "instrument_ids", ids)

    @property
    def fingerprint(self):
        return content_digest(self)

    @property
    def payload(self):
        return strict_json(self.payload_json)


@dataclass(frozen=True)
class ProductUnitsV1:
    base_asset: str
    quote_asset: str
    settlement_asset: str
    quantity_unit: QuantityUnit
    multiplier: Decimal
    price_domain: PriceDomain = PriceDomain.POSITIVE
    payoff: str = "linear"
    fixed_quote_face: Decimal | None = None
    quanto_fx_ref: str | None = None
    quanto_payoff_ref: str | None = None
    price_min: Decimal | None = None
    price_max: Decimal | None = None

    def __post_init__(self):
        for name in ("base_asset", "quote_asset", "settlement_asset"):
            require_identifier(getattr(self, name), name)
        try:
            object.__setattr__(self, "quantity_unit", QuantityUnit(self.quantity_unit))
            object.__setattr__(self, "price_domain", PriceDomain(self.price_domain))
        except ValueError as error:
            raise ContractError("UNIT_DOMAIN", "product", str(error)) from error
        # Decimal quantum validates exact finite positive coefficients without float arithmetic.
        object.__setattr__(self, "multiplier", DecimalQuantumV1(self.multiplier).step)
        if self.price_domain.value == "bounded":
            try:
                lower, upper = Decimal(str(self.price_min)), Decimal(str(self.price_max))
                if not lower.is_finite() or not upper.is_finite() or lower > upper:
                    raise ValueError("finite ordered bounds required")
            except (ValueError, ArithmeticError) as error:
                raise ContractError("PRICE_DOMAIN", "price_min/price_max", str(error)) from error
            object.__setattr__(self, "price_min", lower)
            object.__setattr__(self, "price_max", upper)
        elif self.price_min is not None or self.price_max is not None:
            raise ContractError("PRICE_DOMAIN", "price_min/price_max", "bounds require the bounded domain")
        if self.payoff not in ("linear", "spot_exchange", "inverse", "quanto", "option_premium", "signed_spread", "receipt"):
            raise ContractError("PAYOFF_KIND", "payoff", "unknown payoff convention")
        if self.payoff == "inverse":
            if (self.fixed_quote_face is None or self.price_domain is not PriceDomain.POSITIVE
                    or self.quantity_unit is not QuantityUnit.CONTRACTS
                    or self.settlement_asset != self.base_asset):
                raise ContractError("INVERSE_PREREQUISITE", "product", "requires positive underlying, contracts, fixed quote face and base settlement")
            object.__setattr__(self, "fixed_quote_face", DecimalQuantumV1(self.fixed_quote_face).step)
        elif self.fixed_quote_face is not None:
            raise ContractError("UNIT_DOMAIN", "fixed_quote_face", "fixed quote face is specific to inverse contracts")
        if self.payoff == "quanto":
            require_identifier(self.quanto_fx_ref, "quanto_fx_ref")
            require_identifier(self.quanto_payoff_ref, "quanto_payoff_ref")
        elif self.quanto_fx_ref is not None or self.quanto_payoff_ref is not None:
            raise ContractError("UNIT_DOMAIN", "quanto_fx_ref", "quanto conversion must be explicit, not silently ignored")


@dataclass(frozen=True)
class InstrumentDefinitionV1:
    instrument_id: str
    revision: str
    window: RevisionWindowV1
    units: ProductUnitsV1
    price_tick: DecimalQuantumV1
    quantity_step: DecimalQuantumV1
    profiles: tuple[ProfileRefV1, ...]

    def __post_init__(self):
        for name in ("instrument_id", "revision"):
            require_identifier(getattr(self, name), name)
        if (not isinstance(self.window, RevisionWindowV1) or not isinstance(self.units, ProductUnitsV1)
                or not isinstance(self.price_tick, DecimalQuantumV1)
                or not isinstance(self.quantity_step, DecimalQuantumV1)):
            raise ContractError("DEFINITION_TYPE", "definition", "typed window, product units and exact grids required")
        refs = tuple(self.profiles)
        if any(not isinstance(ref, ProfileRefV1) for ref in refs):
            raise ContractError("PROFILE_TYPE", "profiles", "typed references required")
        if {ref.kind for ref in refs} != {"product", "fee", "carry", "risk", "settlement"} or len(refs) != 5:
            raise ContractError("MISSING_PROFILE", "profiles", "declare exactly one product/fee/carry/risk/settlement revision")
        object.__setattr__(self, "profiles", tuple(sorted(refs, key=lambda ref: ref.kind)))

    @property
    def fingerprint(self):
        return content_digest(self)


def resolve_revision(items, *, effective_at, known_at, allow_counterfactual=False):
    effective = timestamp_ns(effective_at, "effective_at")
    knowledge = timestamp_ns(known_at, "known_at")
    matches = [item for item in items if item.window.permits(effective, knowledge,
                allow_counterfactual=allow_counterfactual)]
    if not matches:
        raise ContractError("PROFILE_HISTORY_GAP", "revision", "no definition available at both effective and knowledge cutoffs")
    newest = max(item.window.known_at_ns for item in matches)
    matches = [item for item in matches if item.window.known_at_ns == newest]
    if len(matches) != 1:
        raise ContractError("AMBIGUOUS_REVISION", "revision", "multiple applicable revisions at the same knowledge time")
    return matches[0]
