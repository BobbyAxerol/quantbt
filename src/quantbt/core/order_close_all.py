"""Quantity-free account-position intent; native resolves committed lots once."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

from .order_algorithms import ExecutionAlgorithmBundle, ExecutionAlgorithmObservation, ExecutionAlgorithmTask
from .order_execution import _I64_MAX, _I64_MIN, _choice, _integer, _tuple

CAPABILITY = "order_account_close_all_v1"
__all__ = ["AccountPositionCloseAllMandateV1", "AccountPositionCloseAllTaskV1",
           "ExecutionAlgorithmBundleV2", "CAPABILITY", "required_capabilities"]


@dataclass(frozen=True, slots=True, kw_only=True)
class AccountPositionCloseAllMandateV1:
    """Explicit caller authority over the entire net account/instrument position.

    Fingerprints declare the source identities; they are not venue credentials
    or proof of external authorization. Native also validates numeric bindings.
    """

    mandate_id: int
    revision: int
    account: int
    symbol: int
    instrument: int
    profile_revision: int
    definition_revision: int
    known_at: int
    effective_from: int
    effective_to: int
    profile_fingerprint: str
    definition_fingerprint: str
    whole_position_authorized: bool
    scope: Literal["whole_net_position"] = "whole_net_position"
    venue: Literal["binance_usdm"] = "binance_usdm"
    position_mode: Literal["net"] = "net"
    margin_mode: Literal["cross"] = "cross"

    def __post_init__(self):
        for name in ("mandate_id", "revision", "profile_revision", "definition_revision"):
            _integer(getattr(self, name), name)
        for name in ("account", "instrument"):
            _integer(getattr(self, name), name, high=(1 << 32)-1)
        _integer(self.symbol, "symbol", high=255)
        for name in ("known_at", "effective_from", "effective_to"):
            _integer(getattr(self, name), name, _I64_MIN, _I64_MAX)
        if self.effective_from >= self.effective_to:
            raise ValueError("mandate requires a finite ordered effective interval")
        for name in ("profile_fingerprint", "definition_fingerprint"):
            value = getattr(self, name)
            if type(value) is not str or len(value) != 64 or any(c not in "0123456789abcdef" for c in value):
                raise ValueError(name+" must be exact lowercase SHA-256")
        if type(self.whole_position_authorized) is not bool or not self.whole_position_authorized:
            raise ValueError("explicit whole-position authorization is required")
        for name, value in (("scope", "whole_net_position"), ("venue", "binance_usdm"),
                ("position_mode", "net"), ("margin_mode", "cross")):
            _choice(getattr(self, name), name, (value,))


@dataclass(frozen=True, slots=True, kw_only=True)
class AccountPositionCloseAllTaskV1:
    """No quantity or place template. This is not an entry/campaign bracket."""

    policy_id: int
    profile_revision: int
    task_id: int
    order_id: int
    command_id_base: int
    account: int
    symbol: int
    instrument: int
    side: int
    source: Literal["last", "mark"]
    trigger_kind: Literal["stop_market", "take_profit_market"]
    trigger_ticks: int
    starts_at: int
    submit_at: int
    deadline_at: int
    mandate: AccountPositionCloseAllMandateV1
    kind: Literal["account_position_close_all_v1"] = field(default="account_position_close_all_v1", init=False)

    def __post_init__(self):
        for name in ("policy_id", "profile_revision", "task_id"):
            _integer(getattr(self, name), name)
        _integer(self.order_id, "order_id", high=_I64_MAX)
        _integer(self.command_id_base, "command_id_base", high=_I64_MAX-1)
        for name in ("account", "instrument"):
            _integer(getattr(self, name), name, high=(1 << 32)-1)
        _integer(self.symbol, "symbol", high=255)
        _integer(self.side, "side", -1, 1)
        if self.side == 0:
            raise ValueError("side must be -1 or +1")
        _choice(self.source, "source", ("last", "mark"))
        _choice(self.trigger_kind, "trigger_kind", ("stop_market", "take_profit_market"))
        _integer(self.trigger_ticks, "trigger_ticks", 1, _I64_MAX)
        for name in ("starts_at", "submit_at", "deadline_at"):
            _integer(getattr(self, name), name, _I64_MIN, _I64_MAX)
        if (not self.starts_at <= self.submit_at < self.deadline_at
                or self.deadline_at-self.starts_at > 10**18):
            raise ValueError("bounded task requires starts_at <= submit_at < deadline_at")
        if type(self.mandate) is not AccountPositionCloseAllMandateV1:
            raise TypeError("exact whole-position mandate required")
        self.mandate.__post_init__()
        for name in ("account", "symbol", "instrument", "profile_revision"):
            if getattr(self.mandate, name) != getattr(self, name):
                raise ValueError("mandate numeric binding mismatch: "+name)
        if (self.mandate.known_at > self.starts_at or self.mandate.effective_from > self.starts_at
                or self.deadline_at > self.mandate.effective_to):
            raise ValueError("mandate must be known and effective throughout task lifetime")


@dataclass(frozen=True, slots=True, kw_only=True)
class ExecutionAlgorithmBundleV2(ExecutionAlgorithmBundle):
    """Explicit close-all-only scope; legacy V1 serialized shape is unchanged."""

    close_all_tasks: tuple[AccountPositionCloseAllTaskV1, ...] = ()
    schema_version: int = field(default=2, init=False)

    def __post_init__(self):
        _tuple(self.tasks, "tasks", ExecutionAlgorithmTask, 64)
        if self.tasks:
            raise NotImplementedError("algorithm v2 does not yet admit mixed legacy policies")
        _tuple(self.observations, "observations", ExecutionAlgorithmObservation, 100_000)
        _tuple(self.close_all_tasks, "close_all_tasks", AccountPositionCloseAllTaskV1, 64)
        if not self.close_all_tasks:
            raise ValueError("algorithm v2 requires close_all_tasks")
        for task in self.close_all_tasks:
            if type(task) is not AccountPositionCloseAllTaskV1:
                raise TypeError("exact close-all tasks required")
            task.__post_init__()
        for name in ("policy_id", "task_id", "order_id"):
            if len({getattr(task, name) for task in self.close_all_tasks}) != len(self.close_all_tasks):
                raise ValueError("close-all tasks need unique "+name)
        ranges = sorted((t.command_id_base, t.command_id_base+1) for t in self.close_all_tasks)
        if any(a[1] >= b[0] for a, b in zip(ranges, ranges[1:])):
            raise ValueError("close-all command ranges must not overlap")
        keys = {(t.account, t.symbol) for t in self.close_all_tasks}
        positions = {(t.account, t.instrument) for t in self.close_all_tasks}
        if len(keys) != len(self.close_all_tasks) or len(positions) != len(self.close_all_tasks):
            raise ValueError("one close-all mandate per physical account/position and symbol")


def required_capabilities(request) -> tuple[str, ...]:
    from ._order_close_all_validation import validate_request
    orders = getattr(request, "order_bundle", None)
    algorithms = getattr(orders, "algorithm_bundle", None)
    if isinstance(algorithms, ExecutionAlgorithmBundleV2) and type(algorithms) is not ExecutionAlgorithmBundleV2:
        raise TypeError("exact ExecutionAlgorithmBundleV2 required")
    if type(algorithms) is not ExecutionAlgorithmBundleV2:
        return ()
    from .financial_replay import FinancialReplayRequest
    if type(request) is not FinancialReplayRequest:
        raise TypeError("close-all requires exact FinancialReplayRequest")
    validate_request(request)
    return (CAPABILITY,)
