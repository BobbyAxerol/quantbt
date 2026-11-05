"""Resolve immutable identity/profile history once at the preparation boundary."""

from __future__ import annotations

from dataclasses import dataclass

from ._shared import ContractError, content_digest, timestamp_ns
from .identity import IdentityRegistryV1
from .profiles import InstrumentDefinitionV1, ProfileRevisionV1, resolve_revision


@dataclass(frozen=True)
class DefinitionBindingV1:
    instrument_ids: tuple[str, ...]
    definitions: tuple[InstrumentDefinitionV1, ...]
    profiles: tuple[ProfileRevisionV1, ...]
    effective_at_ns: int
    known_at_ns: int
    allow_counterfactual: bool
    catalog_digest: str

    @property
    def fingerprint(self):
        return content_digest(self)

    def metadata(self):
        return {
            "schema": "quantbt.definition_binding.v1",
            "fingerprint": self.fingerprint,
            "catalog_digest": self.catalog_digest,
            "instrument_ids": list(self.instrument_ids),
            "definition_digests": [item.fingerprint for item in self.definitions],
            "profile_digests": [item.fingerprint for item in self.profiles],
            "effective_at_ns": self.effective_at_ns, "known_at_ns": self.known_at_ns,
            "rules_basis": "current_rules_counterfactual" if self.allow_counterfactual else "historical_vintage",
        }


@dataclass(frozen=True)
class InstrumentCatalogV1:
    identities: IdentityRegistryV1
    definitions: tuple[InstrumentDefinitionV1, ...]
    profiles: tuple[ProfileRevisionV1, ...]

    def __post_init__(self):
        if not isinstance(self.identities, IdentityRegistryV1):
            raise ContractError("CATALOG_TYPE", "identities", "expected IdentityRegistryV1")
        ids = {item.key for item in self.identities.instruments}
        assets = {item.key for item in self.identities.assets}
        for name, kind in (("definitions", InstrumentDefinitionV1), ("profiles", ProfileRevisionV1)):
            items = tuple(getattr(self, name))
            if any(not isinstance(item, kind) for item in items):
                raise ContractError("CATALOG_TYPE", name, f"expected {kind.__name__}")
            keys = [(item.instrument_id, item.revision) if name == "definitions" else
                    (item.ref.kind, item.ref.profile_id, item.ref.revision) for item in items]
            if len(keys) != len(set(keys)):
                raise ContractError("DUPLICATE_REVISION", name, "a revision is immutable; publish a new revision instead")
            object.__setattr__(self, name, tuple(sorted(items, key=lambda item: item.fingerprint)))
        profile_refs = {item.ref for item in self.profiles}
        for definition in self.definitions:
            if definition.instrument_id not in ids:
                raise ContractError("MISSING_BINDING", "definitions", "undeclared stable instrument")
            units = definition.units
            if not {units.base_asset, units.quote_asset, units.settlement_asset}.issubset(assets):
                raise ContractError("MISSING_ASSET", "units", "base/quote/settlement must reference explicit asset identities")
            if not set(definition.profiles).issubset(profile_refs):
                raise ContractError("MISSING_PROFILE", "definitions.profiles", "unresolved revision reference")
        if any(not set(item.instrument_ids).issubset(ids) for item in self.profiles):
            raise ContractError("MISSING_BINDING", "profiles", "profile applicability has an undeclared instrument")

    @property
    def fingerprint(self):
        return content_digest(self)

    def bind(self, symbols, *, effective_at, known_at, allow_counterfactual=False):
        if type(allow_counterfactual) is not bool:
            raise ContractError("PROFILE_BASIS", "allow_counterfactual", "explicit boolean consent required")
        effective, knowledge = timestamp_ns(effective_at), timestamp_ns(known_at)
        ids = self.identities.dense_ids(symbols)
        selected, profiles = [], []
        for identity in ids:
            definition = resolve_revision((item for item in self.definitions if item.instrument_id == identity),
                effective_at=effective, known_at=knowledge, allow_counterfactual=allow_counterfactual)
            selected.append(definition)
            for ref in definition.profiles:
                profile = next(item for item in self.profiles if item.ref == ref)
                if (identity not in profile.instrument_ids or not profile.window.permits(
                        effective, knowledge, allow_counterfactual=allow_counterfactual)):
                    raise ContractError("PROFILE_HISTORY_GAP", "profiles", "referenced revision is unavailable or inapplicable at the requested cutoffs")
                profiles.append(profile)
        unique_profiles = tuple(sorted(set(profiles), key=lambda item: item.fingerprint))
        return DefinitionBindingV1(ids, tuple(selected), unique_profiles, effective,
                                   knowledge, allow_counterfactual, self.fingerprint)

    def require_static(self, binding, symbols, *, start_ns, end_ns):
        """Legacy lowering has no definition-change scheduler. Refuse, do not freeze silently."""
        start, end = timestamp_ns(start_ns), timestamp_ns(end_ns)
        if start > end or binding.catalog_digest != self.fingerprint:
            raise ContractError("BINDING_MISMATCH", "catalog", "interval/catalog differs from prepared binding")
        times = {start, end}
        for item in (*self.definitions, *self.profiles):
            for value in (item.window.effective_from_ns, item.window.effective_to_ns, item.window.known_at_ns):
                if value is not None and start <= value <= end:
                    times.add(value)
        expected = ([item.fingerprint for item in binding.definitions],
                    [item.fingerprint for item in binding.profiles])
        for value in sorted(times):
            knowledge = binding.known_at_ns if binding.allow_counterfactual else max(value, binding.known_at_ns)
            actual = self.bind(symbols, effective_at=value, known_at=knowledge,
                               allow_counterfactual=binding.allow_counterfactual)
            if ([item.fingerprint for item in actual.definitions],
                    [item.fingerprint for item in actual.profiles]) != expected:
                raise ContractError("DEFINITION_SCHEDULER_REQUIRED", "effective_interval",
                                    "definition/profile changes inside the run require a versioned runtime capability")
