"""Explicit venue rules bound to the existing native bracket owner.

This module compiles immutable intent only. It does not activate children,
inspect positions, resolve actual fills or simulate venue matching.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib

from ..contracts._shared import canonical_json, require_identifier
from ..contracts.contingent import LevelSpecV1, QuantitySpecV1
from ..contracts.numeric import RoundingMode
from ..contracts.profiles import RevisionWindowV1
from ..core.order_algorithms import ExecutionAlgorithmTask
from ..core.order_contingent import ActualFillBracket, FillProfitTarget
from ..core.order_execution import OrderExecutionCommand, _integer
from .venue_execution import VenueOrderMappingV1

OKX_ATTACHED_SOURCE = (
    "https://www.okx.com/help/okx-announcement-on-optimizing-order-placement-for-order-attached-take"
)


@dataclass(frozen=True, slots=True, kw_only=True)
class OKXAttachedRuleV1:
    """Caller-declared vintage; publication day does not select a rollout clock."""

    revision: str
    profile_fingerprint: str
    window: RevisionWindowV1
    single_activation: str
    source_url: str = OKX_ATTACHED_SOURCE

    def __post_init__(self):
        require_identifier(self.revision, "revision")
        if (type(self.profile_fingerprint) is not str or len(self.profile_fingerprint) != 64
                or any(c not in "0123456789abcdef" for c in self.profile_fingerprint)):
            raise ValueError("profile_fingerprint must be an exact lowercase SHA-256")
        if type(self.window) is not RevisionWindowV1:
            raise TypeError("exact RevisionWindowV1 required")
        if type(self.single_activation) is not str or self.single_activation not in ("full_fill", "full_or_canceled"):
            raise ValueError("single_activation must be full_fill or full_or_canceled")
        if self.source_url != OKX_ATTACHED_SOURCE:
            raise ValueError("explicit supported OKX attached-rule source required")


def _policy(mapping, rule):
    if type(mapping) is not VenueOrderMappingV1 or type(rule) is not OKXAttachedRuleV1:
        raise TypeError("exact venue mapping and OKX attached rule required")
    rule.__post_init__()
    mapping._validate_binding()
    context = mapping.context
    if context.profile.venue != "okx_swap" or not mapping.attached:
        raise ValueError("OKX mapping with attached exits required")
    if context.profile.fingerprint != rule.profile_fingerprint:
        raise ValueError("attached rule belongs to a different venue profile")
    if not rule.window.permits(context.decision_ns, context.known_at_ns,
            allow_counterfactual=context.allow_counterfactual):
        raise ValueError("attached rule unavailable at effective/knowledge cutoffs")
    order = mapping.order
    if (order.kind not in ("market", "limit") or order.tif != "gtc"
            or order.reduce_only or order.post_only or order.close_all):
        raise NotImplementedError("attached execution requires an ordinary GTC entry")
    targets = tuple(c for c in mapping.attached if c.kind == "tp")
    stops = tuple(c for c in mapping.attached if c.kind == "sl")
    if not targets or len(stops) != 1:
        raise NotImplementedError("attached binding requires TP and exactly one SL")
    if any(c.tp_kind != "condition" or c.order_ticks == -1 for c in targets):
        raise NotImplementedError("market or resting attached TP is not representable")
    if len({c.trigger_source for c in mapping.attached}) != 1:
        raise NotImplementedError("attached binding requires a common trigger source")
    stop = stops[0]
    direction = order.side
    if stop.order_ticks != -1 and direction * (stop.order_ticks - stop.trigger_ticks) > 0:
        raise ValueError("attached stop-limit direction is incompatible with native bracket")
    if any(direction * (price - stop.trigger_ticks) <= 0
            for c in targets for price in (c.trigger_ticks, c.order_ticks)):
        raise ValueError("attached TP must be on the profit side of the SL")
    if any(direction * (right.trigger_ticks - left.trigger_ticks) <= 0
            for left, right in zip(targets, targets[1:])):
        raise ValueError("attached TP trigger order is incompatible with native bracket")
    activation = ("full_fill" if len(targets) > 1 or rule.single_activation == "full_fill"
                  else "parent_terminal_with_fill")
    absolute = lambda ticks: LevelSpecV1("absolute_ticks", ticks)
    rounding = RoundingMode.HALF_EVEN
    return ActualFillBracket(activation=activation, anchor="activation_vwap", oco="fill",
        source=stop.trigger_source, stop=absolute(stop.trigger_ticks), stop_rounding=rounding,
        stop_limit=None if stop.order_ticks == -1 else absolute(stop.order_ticks),
        take_profits=tuple(FillProfitTarget(trigger=absolute(c.trigger_ticks),
            limit=absolute(c.order_ticks), rounding=rounding,
            quantity=QuantitySpecV1("share", 1) if len(targets) == 1
                     else QuantitySpecV1("fixed_lots", c.lots)) for c in targets))


@dataclass(frozen=True, slots=True, kw_only=True)
class VenueAttachedBindingV1:
    """One exact static task, with explicit string-to-native settlement binding."""

    mapping: VenueOrderMappingV1
    rule: OKXAttachedRuleV1
    task: ExecutionAlgorithmTask
    settlement_currency: int

    def __post_init__(self):
        expected = _policy(self.mapping, self.rule)
        if type(self.task) is not ExecutionAlgorithmTask:
            raise TypeError("exact ExecutionAlgorithmTask required")
        _integer(self.settlement_currency, "settlement_currency", high=(1 << 16)-1)
        order, template = self.mapping.order, self.task.template
        if (self.task.locus != "native" or type(self.task.policy) is not ActualFillBracket
                or self.task.policy != expected):
            raise ValueError("task must contain the exact native attached policy")
        if self.task.starts_at != self.mapping.context.decision_ns:
            raise ValueError("task starts_at must equal mapping decision_ns")
        if (template.demand_unit != "lots" or template.demand_count != order.lots
                or template.side != order.side or template.style != order.kind
                or template.price_ticks != order.limit_ticks or template.tif != "gtc"
                or template.reduce_only or template.post_only):
            raise ValueError("entry template does not match mapped parent")

    @classmethod
    def compile(cls, mapping, rule, *, template: OrderExecutionCommand,
                settlement_currency: int, policy_id: int, profile_revision: int,
                starts_at: int, submit_at: int, deadline_at: int,
                maximum_actions: int, command_id_base: int):
        task = ExecutionAlgorithmTask(policy_id=policy_id, profile_revision=profile_revision,
            locus="native", starts_at=starts_at, submit_at=submit_at,
            deadline_at=deadline_at, maximum_actions=maximum_actions,
            command_id_base=command_id_base, template=template, policy=_policy(mapping, rule))
        return cls(mapping=mapping, rule=rule, task=task, settlement_currency=settlement_currency)

    @property
    def fingerprint(self):
        fields = asdict(self)
        if self.mapping.context.profile.policy is None:
            del fields["mapping"]["context"]["profile"]["policy"]
        return hashlib.sha256(canonical_json(fields).encode()).hexdigest()

    def validate_request(self, request):
        from ._venue_attached_validation import validate_request
        # Recheck a caller-supplied binding before native access, including tampering.
        self.__post_init__()
        validate_request(self, request)

    def to_metadata(self):
        self.__post_init__()
        return dict(schema="quantbt.venue-attached-binding.v1", fingerprint=self.fingerprint,
            mapping=self.mapping.to_metadata(), rule=asdict(self.rule),
            account=self.task.template.account, symbol=self.task.template.symbol,
            settlement_currency=self.settlement_currency, policy_id=self.task.policy_id,
            activation=self.task.policy.activation, native_policy=self.task.policy.kind,
            execution_authority="EXISTING_NATIVE_FINANCIAL_OWNER",
            venue_execution_equivalence=False, matching_certified=False,
            scope="EXPLICIT_MODELED_ATTACHED_SUBSET_NOT_VENUE_CERTIFICATION")
