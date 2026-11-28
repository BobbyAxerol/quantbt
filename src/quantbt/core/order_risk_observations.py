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


@dataclass(frozen=True, slots=True)
class OrderRiskObservationPlanV2:
    """Committed prices across modeled execution and native due-currency risk.

    This selects the source of prices, not a margin model or automatic action.
    Physical accounts and native gross/currency policies retain authority.
    """
    source: Literal["committed_carry_prices_v2"] = "committed_carry_prices_v2"
    schema_version: int = field(default=2, init=False)

    def __post_init__(self):
        if type(self.source) is not str or self.source != "committed_carry_prices_v2":
            raise ValueError("unsupported order-risk observation V2 source")

    def validate_bundle(self, bundle):
        risk = bundle.initial_risk
        if risk is None:
            raise ValueError("order-risk observations V2 require initial_risk price/rule policies")
        if bundle.recorded_reports:
            raise ValueError("order-risk observations V2 cannot reinterpret recorded facts")
        from .risk import uses_cross_margin
        pooled = uses_cross_margin(risk)
        if pooled and (bundle.package_bundle is not None or bundle.algorithm_bundle is not None):
            raise ValueError("cross gross order margin requires live V2 ordinary or depth orders")
        _validate_v2_policy(risk, allow_cross=pooled)
        packages = getattr(bundle, 'package_bundle', None)
        for update in (() if packages is None else packages.risk_updates):
            _validate_v2_policy(update.request)
            if (update.request.frame.risk_currency != risk.frame.risk_currency
                    or len(update.request.frame.fx) != len(risk.frame.fx)
                    or len(update.request.frame.marks) != len(risk.frame.marks)):
                raise ValueError("live V2 policy update changes price identity/dimensions")


def _validate_v2_policy(risk, *, allow_cross=False):
    methods = ("gross", "cross_gross") if allow_cross else ("gross",)
    if (not risk.profiles or any(p.method not in methods for p in risk.profiles)
            or risk.scenarios or risk.commitments or risk.planner is not None
            or risk.factor_bands):
        raise ValueError("order-risk observations V2 require native gross risk without scenario/factor/planner reinterpretation")
