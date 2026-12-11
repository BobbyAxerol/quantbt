"""Financial WFO planning records; no account execution or scientific reducer."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Mapping

from ..contracts._shared import require_digest

DAY_NS = 86_400_000_000_000


@dataclass(frozen=True, slots=True, kw_only=True)
class FinancialWfoPeriodV1:
    opening_at_ns: int
    closing_at_ns: int
    interval_ns: int
    first_action_at_ns: int
    schema_version: int = field(default=1, init=False)

    def __post_init__(self):
        for name in ("opening_at_ns", "closing_at_ns", "interval_ns", "first_action_at_ns"):
            value = getattr(self, name)
            if type(value) is not int or not -(1 << 63) < value < (1 << 63):
                raise ValueError("financial WFO clocks require exact usable int64 UTC nanoseconds")
        if (not 0 < self.interval_ns <= DAY_NS or DAY_NS % self.interval_ns
                or self.opening_at_ns % DAY_NS or self.closing_at_ns % DAY_NS
                or self.closing_at_ns <= self.opening_at_ns
                or not self.opening_at_ns < self.first_action_at_ns < self.closing_at_ns):
            raise ValueError("financial WFO requires explicit complete UTC days and a later permitted action")

    @property
    def daily_grid(self):
        return tuple(range(self.opening_at_ns+DAY_NS, self.closing_at_ns+1, DAY_NS))


@dataclass(frozen=True, slots=True, kw_only=True)
class FinancialWfoPolicyV1:
    period: FinancialWfoPeriodV1
    params: Mapping

    def __post_init__(self):
        if type(self.period) is not FinancialWfoPeriodV1 or not isinstance(self.params, Mapping):
            raise TypeError("financial WFO policy requires a typed period and parameter mapping")
        from ..wfo_execution import _assembly_params
        object.__setattr__(self, "params", _assembly_params(self.params))


@dataclass(frozen=True, slots=True, kw_only=True)
class FinancialWfoBuildRequestV1:
    period: FinancialWfoPeriodV1
    policies: tuple[FinancialWfoPolicyV1, ...]
    account_role: str
    source_signature: str
    economics_id: str
    retention: str
    schema_version: int = field(default=1, init=False)

    def __post_init__(self):
        if type(self.period) is not FinancialWfoPeriodV1 or type(self.policies) is not tuple or not self.policies:
            raise TypeError("financial WFO build requires immutable explicit periods/policies")
        if self.account_role not in {"independent_diagnostic", "continuous_deployment"}:
            raise ValueError("financial WFO account role must be explicit")
        if self.retention not in {"score", "compact", "audit"}:
            raise ValueError("financial WFO retention is not a financial policy")
        require_digest(self.source_signature, "source_signature")
        require_digest(self.economics_id, "economics_id")
        if any(type(policy) is not FinancialWfoPolicyV1 for policy in self.policies):
            raise TypeError("financial WFO policies must be typed immutable records")
        if any(policy.period.interval_ns != self.period.interval_ns for policy in self.policies):
            raise ValueError("financial WFO policies must retain one declared execution calendar")
        if (self.policies[0].period.opening_at_ns != self.period.opening_at_ns
                or self.policies[-1].period.closing_at_ns != self.period.closing_at_ns):
            raise ValueError("financial WFO policies must cover the declared account horizon")
        for left, right in zip(self.policies, self.policies[1:]):
            if left.period.closing_at_ns != right.period.opening_at_ns:
                raise ValueError("financial WFO policies must be consecutive without state-reset gaps")
        if self.account_role == "independent_diagnostic" and len(self.policies) != 1:
            raise ValueError("an independent candidate has exactly one policy, not a stitched account")


@dataclass(frozen=True, slots=True, kw_only=True)
class FinancialWfoExecutionV1:
    request: object
    strategy_factory: Callable | None = None
    portfolio: object | None = None

    def __post_init__(self):
        from .financial_transport import financial_component
        financial_component(self.request)
        if self.strategy_factory is not None and not callable(self.strategy_factory):
            raise TypeError("financial WFO callback requires a fresh strategy factory")
        if self.portfolio is not None:
            from ..alpha_portfolio._runner import AlphaPortfolioEndpoint

            if (type(self.portfolio) is not AlphaPortfolioEndpoint or self.strategy_factory is not None
                    or self.request is not self.portfolio.market.request):
                raise TypeError("financial WFO requires the exact typed portfolio endpoint and its request")


@dataclass(frozen=True, slots=True, kw_only=True)
class FinancialWfoProviderV1:
    """Cold builder over caller-prepared immutable facts, never account state.

    The callback must build one request for the entire requested account role.
    It cannot return an equity path or a set of independently capitalized runs.
    The scheduler supplies only already sealed policies to final deployment.
    """

    provider_id: str
    economics_id: str
    build: Callable[[FinancialWfoBuildRequestV1], FinancialWfoExecutionV1] = field(repr=False)
    trial_retention: str = "score"
    schema_version: int = field(default=1, init=False)

    def __post_init__(self):
        if type(self.provider_id) is not str or not self.provider_id.strip() or not callable(self.build):
            raise ValueError("financial WFO provider requires a versioned identity and builder")
        require_digest(self.economics_id, "economics_id")
        if self.trial_retention not in ("score", "audit"):
            raise ValueError("financial WFO trials require score or audit retention")

    def prepare(self, value):
        if type(value) is not FinancialWfoBuildRequestV1 or value.economics_id != self.economics_id:
            raise ValueError("financial WFO provider and declared economics differ")
        output = self.build(value)
        if type(output) is not FinancialWfoExecutionV1:
            raise TypeError("financial WFO builder must return one typed execution, not account outputs")
        if output.portfolio is not None and (self.trial_retention != "audit" or value.retention != "audit"):
            raise ValueError("MAC financial WFO requires explicit audit retention in trials and execution")
        from .financial_transport import financial_component
        request = financial_component(output.request)
        from .financial_wfo_economics import financial_wfo_economics_identity
        if financial_wfo_economics_identity(request) != self.economics_id:
            raise ValueError("financial WFO actual request economics/opening state differ from provider")
        plan = request.observation_plan
        if (request.as_of != value.period.closing_at_ns or request.retention != value.retention
                or plan is None or plan.opening_at != value.period.opening_at_ns
                or plan.grid_times != value.period.daily_grid):
            raise ValueError("financial WFO request must preserve the approved account and daily measurement horizon")
        bundle = request.order_bundle
        if bundle is not None:
            if bundle.algorithm_bundle is not None or bundle.package_bundle is not None:
                raise NotImplementedError("FINANCIAL_WFO_PROFILE_UNSUPPORTED: autonomous order clocks not certified")
            closing = value.period.closing_at_ns
            boundaries = {policy.period.closing_at_ns for policy in value.policies}
            if any(t >= closing or t in boundaries or not any(
                    p.period.first_action_at_ns <= t < p.period.closing_at_ns
                    for p in value.policies) for t in bundle.decision_times):
                raise ValueError("closing valuation cannot schedule new order decisions")
            for item in bundle.scheduled_commands:
                policy = next((p for p in value.policies if
                    p.period.opening_at_ns <= item.received_at < p.period.closing_at_ns), None)
                if policy is None or min(item.economic_at, item.available_at, item.received_at) < policy.period.first_action_at_ns:
                    raise ValueError("financial WFO commands must follow the declared first permitted action")
        return output
