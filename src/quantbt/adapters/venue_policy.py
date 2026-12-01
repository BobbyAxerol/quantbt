"""Scope and activation provenance for declared venue policy revisions."""

from dataclasses import dataclass

from ..contracts._shared import ContractError, require_digest, require_identifier, timestamp_ns
from ..contracts.profiles import resolve_revision


@dataclass(frozen=True, slots=True)
class VenuePolicyScopeV1:
    venue: str
    environment: str
    region: str
    legal_entity: str
    account_id: str
    account_type: str
    collateral_mode: str
    custody_scope: str
    margin_scope: str
    stp_scope: str
    position_mode: str
    margin_mode: str
    instrument_id: str
    venue_symbol: str
    settlement_currency: str
    product_family: str
    service: str

    def __post_init__(self):
        for name in self.__dataclass_fields__:
            require_identifier(getattr(self, name), name)
        choices = {
            "environment": {"synthetic", "demo", "production-recorded"},
            "position_mode": {"net", "hedge"},
            "margin_mode": {"cash", "cross", "isolated"},
            "service": {"ordinary", "conditional", "attached"},
        }
        for field, values in choices.items():
            if getattr(self, field) not in values:
                raise ContractError("UNSUPPORTED_POLICY_SCOPE", field, "undeclared policy scope")


@dataclass(frozen=True, slots=True)
class VenuePolicyRevisionV1:
    scope: VenuePolicyScopeV1
    mode: str
    source_sha256: str
    definition_sha256: str
    scheduled_at_ns: int
    account_effective_at_ns: int | None

    def __post_init__(self):
        if type(self.scope) is not VenuePolicyScopeV1:
            raise TypeError("exact VenuePolicyScopeV1 required")
        if self.mode not in {"historical_as_of", "current_policy_counterfactual",
                             "generic_research", "legacy_reproduction"}:
            raise ContractError("UNSUPPORTED_POLICY_MODE", "mode", "declare a supported policy mode")
        for name in ("source_sha256", "definition_sha256"):
            object.__setattr__(self, name, require_digest(getattr(self, name), name))
        for name in ("scheduled_at_ns", "account_effective_at_ns"):
            value = getattr(self, name)
            if value is not None or name == "scheduled_at_ns":
                object.__setattr__(self, name, timestamp_ns(value, name))


def resolve_venue_policy(profiles, *, scope, mode, effective_at, known_at):
    """Resolve the existing profile type on an exact account, product and service."""
    from .venue_execution import VenueExecutionProfileV1

    if type(scope) is not VenuePolicyScopeV1:
        raise TypeError("exact VenuePolicyScopeV1 required")
    if type(profiles) is not tuple or not 0 < len(profiles) <= 4096:
        raise TypeError("declare an immutable timeline of one to 4096 venue profiles")
    if any(type(profile) is not VenueExecutionProfileV1 or profile.policy is None for profile in profiles):
        raise TypeError("each entry must carry an explicit policy revision")
    effective, knowledge = timestamp_ns(effective_at, "effective_at"), timestamp_ns(known_at, "known_at")
    counterfactual = mode == "current_policy_counterfactual"
    if knowledge > effective and not counterfactual:
        raise ContractError("POLICY_KNOWLEDGE_CUTOFF", "known_at", "knowledge exceeds the decision clock")
    matching = tuple(profile for profile in profiles if profile.policy.scope == scope and profile.policy.mode == mode)
    if not matching:
        raise ContractError("UNSUPPORTED_POLICY_SCOPE", "scope", "no policy in the declared mode for this scope")
    if mode == "historical_as_of":
        resolved = tuple(profile for profile in matching if profile.policy.account_effective_at_ns is not None)
        confirmed_at = {}
        for profile in resolved:
            published = profile.window.known_at_ns
            if published <= knowledge:
                confirmed_at[profile.revision] = max(confirmed_at.get(profile.revision, published), published)
        for profile in matching:
            pending = profile.policy.account_effective_at_ns is None
            published = profile.window.known_at_ns
            confirmation = confirmed_at.get(profile.revision)
            if (pending and profile.policy.scheduled_at_ns <= effective and published <= knowledge
                    and (confirmation is None or confirmation <= published)):
                raise ContractError("POLICY_ACTIVATION_UNKNOWN", "account_effective_at_ns", "account activation is unresolved")
        matching = resolved
    return resolve_revision(matching, effective_at=effective, known_at=knowledge, allow_counterfactual=counterfactual)
