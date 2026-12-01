"""Explicit price-source and freshness binding for native conditional tasks."""
from dataclasses import dataclass

from ..contracts._shared import ContractError, content_digest
from ..core.order_algorithms import AlgorithmBracket, AlgorithmBracketV2, AlgorithmTrailing, ExecutionAlgorithmBundle
from ..core.order_contingent import ActualFillBracket
from ..core.order_execution import OrderExecutionBundle, _I64_MAX, _choice, _integer, _tuple


@dataclass(frozen=True, slots=True, kw_only=True)
class TriggerObservationRuleV1:
    symbol: int
    source: str
    source_id: int
    maximum_age_ns: int

    def __post_init__(self):
        _integer(self.symbol, "symbol", high=255)
        _choice(self.source, "source", ("last", "mark", "index"))
        _integer(self.source_id, "source_id")
        _integer(self.maximum_age_ns, "maximum_age_ns", high=_I64_MAX)


@dataclass(frozen=True, slots=True, kw_only=True)
class ConditionalTriggerBindingV1:
    """Bind a caller-declared observation tape to existing execution tasks."""

    algorithm_bundle: ExecutionAlgorithmBundle
    source_rules: tuple[TriggerObservationRuleV1, ...]

    def __post_init__(self):
        bundle = self.algorithm_bundle
        if type(bundle) is not ExecutionAlgorithmBundle:
            raise TypeError("conditional binding requires exact ExecutionAlgorithmBundle")
        bundle.__post_init__()
        _tuple(self.source_rules, "source_rules", TriggerObservationRuleV1, 768)
        rules = {}
        for rule in self.source_rules:
            rule.__post_init__()
            key = (rule.symbol, rule.source)
            if key in rules:
                raise ContractError("TRIGGER_SOURCE_DUPLICATE", "source_rules", f"multiple rules for {key}")
            rules[key] = rule
        consumers = {}
        for task in bundle.tasks:
            if type(task.policy) not in (ActualFillBracket, AlgorithmBracket, AlgorithmBracketV2, AlgorithmTrailing):
                raise ContractError("TRIGGER_TASK_UNSUPPORTED", "algorithm_bundle", "expected a bracket or trailing task")
            key = (task.template.symbol, task.policy.source)
            if key not in rules:
                raise ContractError("TRIGGER_SOURCE_UNBOUND", "source_rules", f"no rule for {key}")
            consumers.setdefault(key, []).append(task)
        for row in bundle.observations:
            key = (row.symbol, row.source)
            rule = rules.get(key)
            if rule is None or row.source_id != rule.source_id:
                raise ContractError("TRIGGER_SOURCE_UNBOUND", "observations", f"event {row.event_id} has an unbound source")
            for task in consumers.get(key, ()):
                at = row.available_at if task.locus == "native" else row.received_at
                if task.starts_at <= at < task.deadline_at and at - row.economic_at > rule.maximum_age_ns:
                    raise ContractError("TRIGGER_SOURCE_STALE", "observations",
                                        f"event {row.event_id} is stale for {task.locus} task {task.policy_id} at {at}")

    def validate_request(self, request):
        from ..core.financial_transport import financial_component

        self.__post_init__()
        orders = financial_component(request).order_bundle
        if (type(orders) is not OrderExecutionBundle
                or type(orders.algorithm_bundle) is not ExecutionAlgorithmBundle
                or orders.algorithm_bundle != self.algorithm_bundle):
            raise ContractError("TRIGGER_TAPE_MISMATCH", "algorithm_bundle", "request differs from the bound observation tape")

    def to_metadata(self):
        return {
            "schema": "quantbt.conditional-trigger-binding.v1",
            "fingerprint": content_digest(self),
            "observation_count": len(self.algorithm_bundle.observations),
            "source_authentication": "CALLER_DECLARED",
            "native_observation_clock": "available_at",
            "client_observation_clock": "received_at",
        }
