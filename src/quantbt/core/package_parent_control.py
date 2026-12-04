"""Bounded parent quantity requests; native owns effectiveness and receipts.

Source clocks describe the declared client request, not a predeclared effect.
Dispatch, cancel/amend latency, acknowledgement and matched-quantity checks stay
with the existing native scheduler and account owner. Parent revision starts at
zero; stale requests remain representable for native business rejection.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

from .order_execution import _I64_MAX, _U32_MAX, _choice, _event, _integer, _tuple

CAPABILITY = "package_parent_control_v1"
__all__ = ["PackageParentCommandV1", "PackageParentControlPlanV1", "CAPABILITY"]


def required_capabilities(request: object) -> tuple[str, ...]:
    from .package_execution import PackageExecutionBundleV2
    orders = getattr(request, "order_bundle", None)
    if orders is not None and type(orders.package_bundle) is PackageExecutionBundleV2:
        PackageExecutionBundleV2.__post_init__(orders.package_bundle)
        return (CAPABILITY,)
    return ()


@dataclass(frozen=True, slots=True, kw_only=True)
class PackageParentCommandV1:
    """One logical cancel or replacement TOTAL, with separate transport identity.

    TOTAL is the accepted package-unit target, never additional or remaining
    units. Neither a request nor its source receipt implies native acceptance.
    """

    event_id: int
    command_id: int
    package_id: int
    account: int
    expected_revision: int
    new_revision: int
    action: Literal["cancel", "replace_total"]
    economic_at: int
    available_at: int
    received_at: int
    source_id: int
    source_sequence: int
    target_total_units: int | None = None
    microstep: int = 0
    event_revision: int = 0
    causes: tuple[int, ...] = ()

    def __post_init__(self) -> None:
        _event(self)
        for name in ("command_id", "package_id", "expected_revision", "new_revision"):
            _integer(getattr(self, name), name)
        _integer(self.account, "account", high=_U32_MAX)
        if self.new_revision != self.expected_revision + 1:
            raise ValueError("new_revision must equal expected_revision + 1")
        _choice(self.action, "action", ("cancel", "replace_total"))
        if self.action == "cancel":
            if self.target_total_units is not None:
                raise ValueError("cancel carries no target_total_units")
        else:
            _integer(self.target_total_units, "target_total_units", 1, _I64_MAX)
        _integer(self.event_revision, "event_revision", high=_U32_MAX)
        _tuple(self.causes, "causes", int, 16)
        for cause in self.causes:
            _integer(cause, "causes item", high=(1 << 56) - 1)
            if cause == self.event_id:
                raise ValueError("an event cannot cause itself")
        if len(set(self.causes)) != len(self.causes):
            raise ValueError("causes must be distinct")


def _logical_payload(command: PackageParentCommandV1) -> tuple:
    # Causal metadata belongs to each transport; only economic intent is retried.
    return (command.package_id, command.account, command.expected_revision,
            command.new_revision, command.action, command.target_total_units)


@dataclass(frozen=True, slots=True, kw_only=True)
class PackageParentControlPlanV1:
    """A nonempty global command roster, retaining every charged transport row.

    A logical command_id may recur only with identical economic payload. This
    validates successor arithmetic, not a simulated sequence of acceptances.
    """

    commands: tuple[PackageParentCommandV1, ...]
    schema_version: int = field(default=1, init=False)

    def __post_init__(self) -> None:
        _integer(self.schema_version, "schema_version", 1, 1)
        _tuple(self.commands, "commands", PackageParentCommandV1, 4096)
        if not self.commands:
            raise ValueError("parent controls require nonempty commands")
        logical = {}
        identities = {}
        sources = {}
        for command in self.commands:
            if type(command) is not PackageParentCommandV1:
                raise TypeError("commands must be exact PackageParentCommandV1 records")
            PackageParentCommandV1.__post_init__(command)
            payload = _logical_payload(command)
            if command.command_id in logical and logical[command.command_id] != payload:
                raise ValueError("conflicting logical parent command_id payload")
            logical[command.command_id] = payload
            if command.event_id in identities and identities[command.event_id] != command:
                raise ValueError("conflicting parent control event_id")
            key = (command.source_id, command.source_sequence)
            if key in sources and sources[key] != command.event_id:
                raise ValueError("duplicate parent control source sequence")
            identities[command.event_id] = command
            sources[key] = command.event_id
