"""Explicit native order-risk price source; no valuation or timestamp refresh."""
from dataclasses import dataclass, field
from typing import Literal


@dataclass(frozen=True, slots=True)
class OrderRiskObservationPlan:
    source: Literal["committed_carry_prices_v1"] = "committed_carry_prices_v1"
    schema_version: int = field(default=1, init=False)

    def __post_init__(self):
        if type(self.source) is not str or self.source != "committed_carry_prices_v1":
            raise ValueError("unsupported order-risk observation source")

    def validate_bundle(self, bundle):
        risk = bundle.initial_risk
        if risk is None:
            raise ValueError("order-risk observations require initial_risk price/rule policies")
        if (bundle.recorded_reports or bundle.package_bundle is not None
                or bundle.algorithm_bundle is not None or bundle.liquidity_bundle is not None):
            raise ValueError("order-risk observations v1 require ordinary modeled orders")
        if (not risk.profiles or any(p.method != "gross" for p in risk.profiles)
                or risk.scenarios or risk.obligations or risk.horizons or risk.commitments
                or risk.planner is not None or risk.factor_bands):
            raise ValueError("order-risk observations v1 require bounded gross initial risk")
