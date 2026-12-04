"""Caller-declared frozen research choices, not authenticated outcome access."""
from dataclasses import asdict, dataclass

from quantbt.mode5.diagnostics.identity import digest

from .baseline import PortfolioBaseline
from .contracts import RunKey, integer, sha, text
from .errors import EvidenceError
from .endpoint_weights import APFEndpointWeights
from .recipes import APFMandate, APFRecipe


@dataclass(frozen=True, kw_only=True)
class APFResearchRegistration:
    registration_id: str
    registered_at_ns: int
    reviewed_at_ns: int
    recipe: APFRecipe
    mandate: APFMandate | None = None
    baseline: PortfolioBaseline | None = None
    outcomes_accessed_at_ns: int | None = None
    prior_result_identity: str | None = None
    revision_reason: str | None = None
    endpoint_weights: APFEndpointWeights | None = None

    def __post_init__(self):
        text(self.registration_id, "registration identity")
        integer(self.registered_at_ns, "registration clock")
        integer(self.reviewed_at_ns, "review clock")
        if self.registered_at_ns > self.reviewed_at_ns:
            raise EvidenceError("review cannot precede registration")
        if not isinstance(self.recipe, APFRecipe):
            raise TypeError("typed registered APFRecipe required")
        for value, kind in ((self.mandate, APFMandate), (self.baseline, PortfolioBaseline)):
            if value is not None and not isinstance(value, kind):
                raise TypeError("typed registered mandate/baseline required")
        if self.endpoint_weights is not None and not isinstance(self.endpoint_weights, APFEndpointWeights):
            raise TypeError("typed registered APFEndpointWeights required")
        if self.outcomes_accessed_at_ns is not None:
            integer(self.outcomes_accessed_at_ns, "outcome access clock")
            if self.outcomes_accessed_at_ns > self.reviewed_at_ns:
                raise EvidenceError("review cannot precede declared outcome access")
        if self.prior_result_identity is not None:
            sha(self.prior_result_identity)
            if self.outcomes_accessed_at_ns is None or self.revision_reason is None:
                raise EvidenceError("prior result requires declared outcome access and revision reason")
        if self.revision_reason is not None:
            text(self.revision_reason, "revision reason")

    def to_dict(self):
        data = dict(schema="quantbt.apf_research_registration.v1",
            registration_id=self.registration_id, registered_at_ns=self.registered_at_ns,
            reviewed_at_ns=self.reviewed_at_ns, outcomes_accessed_at_ns=self.outcomes_accessed_at_ns,
            recipe=asdict(self.recipe), mandate=asdict(self.mandate) if self.mandate is not None else None,
            baseline=self.baseline.record.data if self.baseline is not None else None,
            prior_result_identity=self.prior_result_identity, revision_reason=self.revision_reason)
        if self.endpoint_weights is not None:
            data.update(schema="quantbt.apf_research_registration.v2", endpoint_weights=self.endpoint_weights.to_dict())
        return data

    @classmethod
    def from_dict(cls, data):
        if not isinstance(data, dict) or data.get("schema") not in (
                "quantbt.apf_research_registration.v1", "quantbt.apf_research_registration.v2"):
            raise EvidenceError("versioned research registration required")
        config = dict(data)
        schema = config.pop("schema")
        if schema.endswith(".v1") and "endpoint_weights" in config:
            raise EvidenceError("V1 registration cannot contain endpoint weights")
        if schema.endswith(".v2"):
            config["endpoint_weights"] = APFEndpointWeights.from_dict(config.get("endpoint_weights"))
        recipe = dict(config["recipe"])
        for name in ("lags", "mi_bins"):
            if name in recipe:
                recipe[name] = tuple(recipe[name])
        if "factor_runs" in recipe:
            recipe["factor_runs"] = tuple(RunKey(**row) for row in recipe["factor_runs"])
        config["recipe"] = APFRecipe(**recipe)
        if config.get("mandate") is not None:
            mandate = dict(config["mandate"])
            mandate["sizes"] = tuple(mandate["sizes"])
            if mandate.get("replacement") is not None:
                mandate["replacement"] = RunKey(**mandate["replacement"])
            config["mandate"] = APFMandate(**mandate)
        if config.get("baseline") is not None:
            config["baseline"] = PortfolioBaseline.from_dict(config["baseline"])
        return cls(**config)

    @property
    def identity(self):
        return digest(self.to_dict())

    def review(self, *, recipe, mandate, baseline, asof_ns, endpoint_weights=None):
        integer(asof_ns, "review cutoff")
        if self.reviewed_at_ns > asof_ns:
            raise EvidenceError("research review exceeds dossier knowledge frontier")
        if not isinstance(recipe, APFRecipe):
            raise TypeError("typed current APFRecipe required")
        for value, kind in ((mandate, APFMandate), (baseline, PortfolioBaseline)):
            if value is not None and not isinstance(value, kind):
                raise TypeError("typed current mandate/baseline required")
        if endpoint_weights is not None and not isinstance(endpoint_weights, APFEndpointWeights):
            raise TypeError("typed current APFEndpointWeights required")
        if self.endpoint_weights is not None and endpoint_weights is None:
            raise EvidenceError("explicit current endpoint weights required for weighted registration")
        def identities(r, m, b):
            return dict(recipe=r.identity, mandate=m.identity if m is not None else None,
                        baseline=b.record.identity if b is not None else None)
        registered = identities(self.recipe, self.mandate, self.baseline)
        current = identities(recipe, mandate, baseline)
        weighted = self.endpoint_weights is not None or endpoint_weights is not None
        if weighted:
            registered["endpoint_weights"] = self.endpoint_weights.identity if self.endpoint_weights is not None else None
            current["endpoint_weights"] = endpoint_weights.identity if endpoint_weights is not None else None
        changed = [name for name in registered if registered[name] != current[name]]
        if changed:
            status = ("EXPLORATORY_POST_OUTCOME_REVISION" if self.prior_result_identity is not None
                      else "EXPLORATORY_CHANGED_CHOICES")
        elif self.outcomes_accessed_at_ns is None:
            status = "CHRONOLOGY_UNVERIFIED"
        elif self.registered_at_ns >= self.outcomes_accessed_at_ns:
            status = "EXPLORATORY_POST_OUTCOME_REGISTRATION"
        else:
            status = "REGISTERED_CHOICES_MATCH_NOT_CONFIRMATORY"
        data = dict(schema="quantbt.apf_registration_review.v1", status=status,
            chronology_status="CHRONOLOGY_UNVERIFIED" if self.outcomes_accessed_at_ns is None
                else "DECLARED_ACCESS_NOT_AUTHENTICATED",
            changed_components=changed, registration_identity=self.identity,
            registration=self.to_dict(), registered_choice_ids=registered, current_choice_ids=current,
            registered_materiality=self.mandate.materiality if self.mandate is not None else None,
            current_materiality=mandate.materiality if mandate is not None else None,
            chronology_basis="CALLER_DECLARED_ACCESS_NOT_EXTERNAL_AUTHENTICATION",
            scope="RECIPE_MANDATE_BASELINE_CHOICES_NOT_FULL_PROCEDURE_OR_DATA_REGISTRATION",
            independent_oos_certified=False, automatic_approval=False)
        if weighted:
            data.update(schema="quantbt.apf_registration_review.v2",
                scope="RECIPE_MANDATE_BASELINE_AND_DECLARED_ENDPOINT_PRIORITIES_NOT_WEIGHTED_ESTIMATION",
                endpoint_weight_review=dict(
                    registered=self.endpoint_weights.to_dict() if self.endpoint_weights is not None else None,
                    current=endpoint_weights.to_dict() if endpoint_weights is not None else None,
                    scope="CALLER_DECLARED_ENDPOINT_PRIORITIES_AUDIT_ONLY",
                    applied_to_estimator=False, applied_to_intervals=False, applied_to_canonical_verdict=False))
        return data


def public_registration(review):
    """Do not disclose registration IDs, original choices or prior-result identities."""
    return {name: review[name] for name in ("schema", "status", "chronology_status", "changed_components", "chronology_basis",
        "scope", "independent_oos_certified", "automatic_approval")}
