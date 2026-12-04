"""Distinct economic-response estimands for retained development controls."""

from dataclasses import asdict, dataclass
from math import fsum

from quantbt.mode5.diagnostics.identity import digest

from ..apf.contracts import number, sha, text


@dataclass(frozen=True, slots=True)
class LatentResponseComponentsV1:
    """Externally specified conditional components with explicit model assumptions."""

    model_id: str
    component_witness: str
    assumptions: str
    unit: str
    if_absent: float
    if_present: float

    def __post_init__(self):
        text(self.model_id, "latent model")
        sha(self.component_witness)
        text(self.assumptions, "latent component assumptions")
        text(self.unit, "target unit")
        number(self.if_absent, "response given absent state")
        number(self.if_present, "response given present state")

    @property
    def identity(self):
        return digest(dict(schema="quantbt.ri.latent_response_components.v1", **asdict(self)))


def _probability(value):
    if not 0 <= number(value, "registered binary-state probability") <= 1:
        raise ValueError("registered probability must lie in [0, 1]")
    return value


def describe_probability_estimands(samples, *, forecast_probability, unit, conditional_components=None):
    """Describe attribution, an empirical conditional mean and an explicit latent model."""
    if type(samples) is not tuple or any(type(row) is not tuple or len(row) != 2 for row in samples):
        raise TypeError("immutable probability and observed target pairs required")
    probability = _probability(forecast_probability)
    text(unit, "target unit")
    for p, target in samples:
        _probability(p)
        number(target, "observed target")
    if conditional_components is not None and (
            type(conditional_components) is not LatentResponseComponentsV1 or conditional_components.unit != unit):
        raise ValueError("conditional component model must carry the same target units")

    mass = fsum(p for p, _ in samples), fsum(1-p for p, _ in samples)
    support = len(samples)
    targets = [value for p,value in samples if p==probability]
    observed = fsum((target/support for _,target in samples)) if support else None
    contributions = tuple(fsum((weight(p)/support*target for p,target in samples)) if support else None
                          for weight in (lambda p: p, lambda p: 1-p))
    ready = bool(support) and min(mass) > 0
    present, absent = (contributions[i]/(mass[i]/support) if mass[i] else None for i in (0,1))
    predictive = fsum(target/len(targets) for target in targets) if targets else None
    misuse = probability*present + (1-probability)*absent if ready else None
    latent = conditional_components
    return dict(unit=unit, forecast_probability=probability,
        fractional_attribution=dict(semantics="FRACTIONAL_ATTRIBUTION", scope="DESCRIPTIVE_ONLY",
            sample_count=support, present_weight=mass[0], absent_weight=mass[1],
            present_mean=present, absent_mean=absent, overall_mean=observed,
            weighted_contributions=contributions, status="OBSERVED" if ready else "INSUFFICIENT_MEMBERSHIP_MASS",
            naive_mixture_control=misuse, naive_mixture_scope="UNQUALIFIED_ECONOMIC_RESPONSE"),
        direct_response=dict(semantics="DIRECT_CONDITIONAL_RESPONSE", scope="FINITE_EXACT_FEATURE_CELL",
            observed=bool(targets), support=len(targets), conditional_mean=predictive),
        latent_response=dict(semantics="LATENT_MIXTURE_RESPONSE",
            expected_value=(probability*latent.if_present + (1-probability)*latent.if_absent) if latent else None,
            model_id=latent.identity if latent else None, assumptions=latent.assumptions if latent else None,
            status="ASSUMPTION_SCOPED" if latent else "EXPLICIT_CONDITIONAL_COMPONENTS_REQUIRED"))
