"""Immutable actual-fill bracket inputs; native owns activation and resolution.

The price anchor and resolved levels freeze at activation. Target quantities
use cumulative actual entry lots through the shared native allocator, not the
activation quantity or requested-price estimates. No mutable campaign lives here.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

from ..contracts._shared import ContractError
from ..contracts.contingent import LevelSpecV1, QuantitySpecV1
from ..contracts.numeric import RoundingMode
from .order_execution import (FEEDBACK_POLICIES, OrderExecutionCommand, OrderExecutionInstrument,
                              _I64_MAX, _I64_MIN, _choice, _integer, _tuple)

__all__ = ["FillProfitTarget", "ActualFillBracket", "CAPABILITY", "required_capabilities"]

CAPABILITY = "order_contingent_bracket_v1"


def _exact(value: object, name: str, record_type: type) -> None:
    if type(value) is not record_type:
        raise TypeError(f"{name} must be exact {record_type.__name__}")


@dataclass(frozen=True, slots=True, kw_only=True)
class FillProfitTarget:
    trigger: LevelSpecV1
    limit: LevelSpecV1
    quantity: QuantitySpecV1
    rounding: RoundingMode

    def __post_init__(self) -> None:
        _exact(self.trigger, "trigger", LevelSpecV1)
        _exact(self.limit, "limit", LevelSpecV1)
        _exact(self.quantity, "quantity", QuantitySpecV1)
        _exact(self.rounding, "rounding", RoundingMode)


@dataclass(frozen=True, slots=True, kw_only=True)
class ActualFillBracket:
    """Opt-in fill basis; fixed/mixed quotas require strict full activation.

    First-fill and terminal-with-fill activation permit only shares because
    actual entry can be partial. Stop expiry bounds are checked against the
    parent task without changing take-profit expiry or legacy bracket defaults.
    """

    activation: Literal["first_fill", "full_fill", "parent_terminal_with_fill"]
    anchor: Literal["first_fill", "activation_vwap"]
    oco: Literal["fill", "trigger"]
    source: Literal["last", "mark", "index"]
    stop: LevelSpecV1
    stop_rounding: RoundingMode
    take_profits: tuple[FillProfitTarget, ...]
    stop_limit: LevelSpecV1 | None = None
    stop_expires_at: int | None = None
    kind: Literal["bracket_actual_fill_v1"] = field(default="bracket_actual_fill_v1", init=False)

    def __post_init__(self) -> None:
        _choice(self.activation, "activation", ("first_fill", "full_fill", "parent_terminal_with_fill"))
        _choice(self.anchor, "anchor", ("first_fill", "activation_vwap"))
        _choice(self.oco, "oco", ("fill", "trigger"))
        _choice(self.source, "source", ("last", "mark", "index"))
        _exact(self.stop, "stop", LevelSpecV1)
        _exact(self.stop_rounding, "stop_rounding", RoundingMode)
        if self.stop_limit is not None:
            _exact(self.stop_limit, "stop_limit", LevelSpecV1)
        if self.stop_expires_at is not None:
            _integer(self.stop_expires_at, "stop_expires_at", _I64_MIN, _I64_MAX)
        _tuple(self.take_profits, "take_profits", FillProfitTarget, 64)
        if not self.take_profits:
            raise ValueError("take_profits must be nonempty")
        for target in self.take_profits:
            _exact(target, "take_profits item", FillProfitTarget)
            if self.activation != "full_fill" and target.quantity.kind != "share":
                raise ValueError("fixed or mixed targets require activation='full_fill'; "
                                 "partial activation requires shares")


def required_capabilities(request) -> tuple[str, ...]:
    """Discover only exact task/policy records without an algorithm import cycle."""
    from .order_algorithms import ExecutionAlgorithmTask

    orders = getattr(request, "order_bundle", None)
    algorithms = getattr(orders, "algorithm_bundle", None)
    required = set()
    for task in getattr(algorithms, "tasks", ()):
        if type(task) is ExecutionAlgorithmTask and type(task.policy) is ActualFillBracket:
            required.add(CAPABILITY)
            if task.policy.stop_expires_at is not None:
                required.add("order_protective_expiry_v1")
    return tuple(sorted(required))


def validate_modeled_bar_path_protection(orders, accounts, *, execution_end_at, active_maintenance=False, physical_hedge=False):
    """Admit the declared native protection shape before session setup."""
    from ._order_algorithm_compatibility import validate_algorithm_combinations
    from .order_algorithms import ExecutionAlgorithmBundle, ExecutionAlgorithmTask

    field = "financial.order_bundle.algorithm_bundle"
    code = "UNSUPPORTED_MODELED_BAR_PATH_PROTECTION"
    bundle = orders.algorithm_bundle
    if (type(bundle) is not ExecutionAlgorithmBundle or type(bundle.tasks) is not tuple
            or len(bundle.tasks) not in ((1, 2) if physical_hedge else (1,))
            or type(bundle.observations) is not tuple or bundle.observations):
        raise ContractError(code, field, "expected native bracket tasks without external trigger observations")
    for task in bundle.tasks:
        if type(task) is not ExecutionAlgorithmTask or type(task.policy) is not ActualFillBracket or task.locus != "native":
            raise ContractError(code, field, "expected a native ActualFillBracket task")
        policy = task.policy
        if (policy.activation not in ("first_fill", "full_fill") or policy.source != "last" or policy.oco != "fill"
                or type(policy.stop_limit) is not LevelSpecV1 or policy.stop_expires_at is not None
                or type(policy.take_profits) is not tuple or len(policy.take_profits) != 1
                or type(policy.take_profits[0]) is not FillProfitTarget
                or type(policy.take_profits[0].quantity) is not QuantitySpecV1
                or policy.take_profits[0].quantity.kind != "share"):
            raise ContractError(code, field, "expected last-price first/full-fill protection with fill OCO, "
                                "a stop-limit and one share-based profit target")
        from .liquidity_execution import ModeledBarPathCrossMarketProfileV1
        profile = getattr(orders.liquidity_bundle, "profile", None)
        instrument_count = len(profile.market_symbols) if isinstance(profile, ModeledBarPathCrossMarketProfileV1) else 1
        if (type(accounts) is not tuple or len(accounts) != 1 or type(orders.instruments) is not tuple
                or len(orders.instruments) != instrument_count or type(orders.instruments[0]) is not OrderExecutionInstrument
                or orders.instruments[0].kind != ("position" if active_maintenance else "spot")):
            raise ContractError(code, field, "protection requires one account and the selected position or cash-spot instrument")
        template = task.template
        if (type(template) is not OrderExecutionCommand or template.account != accounts[0]
                or template.symbol != orders.instruments[0].symbol or template.side not in ((-1, 1) if physical_hedge else (1,)) or template.action != "place"
                or template.style != "limit" or template.tif != "gtc" or template.demand_unit != "lots"
                or template.reduce_only or template.post_only):
            raise ContractError(code, field, "expected a plain GTC limit entry in lots on the bound account and symbol")
        if task.starts_at < orders.started_at or task.deadline_at <= execution_end_at:
            raise ContractError(code, field, "the native task must start within the order lifetime and expire after the execution end")
    if orders.fee_profiles or orders.definition_events:
        raise ContractError(code, field, "protection requires static fees and a fixed instrument grid")
    validate_algorithm_combinations(orders)


def validate_modeled_bar_path_protection_feedback(orders, feedback_policy):
    from .liquidity_execution import (MODELED_BAR_PATH_LIFECYCLE_CAPABILITY, MODELED_BAR_PATH_MAINTENANCE_FIDELITIES,
                                      MODELED_BAR_PATH_SUFFIX_CAPABILITY)

    if (orders is not None and orders.algorithm_bundle is not None and orders.liquidity_bundle is not None
            and orders.liquidity_bundle.profile.fidelity in (MODELED_BAR_PATH_SUFFIX_CAPABILITY,
                    MODELED_BAR_PATH_LIFECYCLE_CAPABILITY, *MODELED_BAR_PATH_MAINTENANCE_FIDELITIES)
            and (type(feedback_policy) is not str or feedback_policy not in FEEDBACK_POLICIES)):
        raise ContractError("BAR1M_FEEDBACK_POLICY", "feedback_policy",
                            "native protection requires explicit sequential or sealed feedback")
