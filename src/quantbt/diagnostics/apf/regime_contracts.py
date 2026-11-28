"""Explicit caller-owned inputs for a scoped APF regime comparison."""
from __future__ import annotations

from dataclasses import dataclass
from math import fsum, isclose
from typing import TYPE_CHECKING

from .baseline import PortfolioBaseline
from .contracts import RunKey, integer, number, sha
from .errors import EvidenceError
from .recipes import APFMandate, APFRecipe

if TYPE_CHECKING:
    from ..quick_context import QuickContextV1, QuickSourceAccessV1


@dataclass(frozen=True, slots=True)
class APFRegimeRunAccessV1:
    run: RunKey
    sources: tuple[QuickSourceAccessV1, ...]

    def __post_init__(self):
        from ..quick_context import QuickSourceAccessV1

        if (type(self.run) is not RunKey or type(self.sources) is not tuple or not self.sources
                or any(type(source) is not QuickSourceAccessV1 for source in self.sources)):
            raise EvidenceError("exact run and immutable source revision grants required")


@dataclass(frozen=True, slots=True)
class APFRegimeComparisonV1:
    context: QuickContextV1
    clock_run: RunKey
    grants: tuple[APFRegimeRunAccessV1, ...]
    baseline: PortfolioBaseline
    candidate: RunKey
    mandate: APFMandate
    recipe: APFRecipe

    def __post_init__(self):
        from ..quick_context import QuickContextV1

        if (type(self.context) is not QuickContextV1 or type(self.baseline) is not PortfolioBaseline
                or type(self.mandate) is not APFMandate or type(self.recipe) is not APFRecipe
                or type(self.clock_run) is not RunKey or type(self.candidate) is not RunKey):
            raise EvidenceError("typed context, decision clock and APF comparison inputs required")
        if (type(self.grants) is not tuple or not 2 <= len(self.grants) <= 16
                or any(type(grant) is not APFRegimeRunAccessV1 for grant in self.grants)):
            raise EvidenceError("two to sixteen immutable APF run grants required")
        baseline = self.baseline.record.data
        incumbents = {RunKey(**row["run_key"]) for row in baseline["constituents"]}
        runs = {grant.run for grant in self.grants}
        if (len(runs) != len(self.grants) or runs != incumbents | {self.candidate}
                or self.candidate in incumbents or self.clock_run not in incumbents):
            raise EvidenceError("exact distinct baseline, candidate and incumbent clock run required")
        if baseline["scope_id"] != self.context.scope_id:
            raise EvidenceError("regime axis must be registered for the baseline scope")
        if baseline["available_at_ns"] > self.recipe.evaluation_start_ns:
            raise EvidenceError("baseline must be available by the declared comparison opening")
        if (self.mandate.funding_rule == "new_capital" or len(self.mandate.sizes) != 2
                or self.mandate.sizes[0] != 0 or self.mandate.sizes[1] <= 0):
            raise EvidenceError("explicit same-capital funding and sizes (zero, one nonzero) required")


@dataclass(frozen=True, slots=True)
class APFRegimeAllocationV1:
    """One predeclared decision using a separately available training prefix."""

    comparison_id: str
    training_grants: tuple[APFRegimeRunAccessV1, ...]
    training_start_ns: int
    training_end_ns: int
    decision_cutoff_ns: int
    effective_at_ns: int
    pretrade_at_ns: int
    pretrade_weights: tuple[float, ...]
    pretrade_cash: float
    fallback: str
    policy: str
    recipe: APFRecipe
    mode: str = "plan_only"

    def __post_init__(self):
        sha(self.comparison_id)
        for name in ("training_start_ns", "training_end_ns", "decision_cutoff_ns",
                     "effective_at_ns", "pretrade_at_ns"):
            integer(getattr(self, name), name)
        if not (self.training_start_ns < self.training_end_ns <= self.decision_cutoff_ns < self.effective_at_ns
                and self.pretrade_at_ns <= self.decision_cutoff_ns):
            raise EvidenceError("ordered prefix, pretrade, decision and future effective clocks required")
        if (type(self.recipe) is not APFRecipe or self.policy not in {"fixed",self.recipe.allocator}
                or self.fallback not in {"cash","incumbent"} or self.mode not in {"plan_only","joint_replay"}):
            raise EvidenceError("explicit qualified allocation policy, fallback and mode required")
        if (type(self.training_grants) is not tuple or not 2 <= len(self.training_grants) <= 16
                or any(type(row) is not APFRegimeRunAccessV1 for row in self.training_grants)):
            raise EvidenceError("bounded exact immutable training grants required")
        if type(self.pretrade_weights) is not tuple or len(self.pretrade_weights) != len(self.training_grants):
            raise EvidenceError("pretrade sleeve order must match the comparison roster")
        weights = (*self.pretrade_weights, self.pretrade_cash)
        if any(not 0 <= number(value, "pretrade weight") <= 1 for value in weights) or not isclose(
                fsum(weights), 1., rel_tol=0., abs_tol=1e-12):
            raise EvidenceError("explicit funded pretrade weights and cash must sum to one")
