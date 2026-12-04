"""Cold controller-work scalars, not producer authentication or scoring bars.

The caller qualifies the producer and account custody. Reading these values
never imports native code, operates an account, or reconstructs work from IDs.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, fields


_U64_MAX = (1 << 64) - 1
_U32_MAX = (1 << 32) - 1
_UNIT = "native_bar_controller_completed_ohlc_range_phases_v1"
_IDENTITIES = ("policy_id", "policy_account", "symbol", "instrument")
_COUNTERS = (
    "open_dispatch_attempts", "range_dispatch_attempts", "opened_bar_phases",
    "started_range_phases", "completed_range_phases", "duplicate_open_dispatches",
    "duplicate_range_dispatches",
)
_PHASE_IDS = (
    ("opened_bar_phases", "last_open_bar_id"),
    ("started_range_phases", "last_range_bar_id"),
    ("completed_range_phases", "last_completed_bar_id"),
)


def _uint(value: object, name: str, *, maximum: int = _U64_MAX,
          positive: bool = False, nullable: bool = False) -> None:
    if nullable and value is None:
        return
    if type(value) is not int or not int(positive) <= value <= maximum:
        raise ValueError(f"{name}: exact {'positive ' if positive else ''}"
                         f"unsigned integer <= {maximum} required, never bool")


@dataclass(frozen=True, slots=True)
class NativeControllerWorkSnapshotV1:
    """Detached observations, including failed prefixes and sticky-null overflow.

    IDs identify the last observed phase, not its count or a scoring calendar.
    A declared request need not yet have installed a configured controller.
    """

    schema_version: int
    unit: str
    account_owner: int
    account_generation: int
    request_declares_controller: bool
    configured: bool
    controller_state_present: bool
    policy_id: int | None
    policy_account: int | None
    symbol: int | None
    instrument: int | None
    open_dispatch_attempts: int | None
    range_dispatch_attempts: int | None
    opened_bar_phases: int | None
    started_range_phases: int | None
    completed_range_phases: int | None
    duplicate_open_dispatches: int | None
    duplicate_range_dispatches: int | None
    last_open_bar_id: int | None
    last_range_bar_id: int | None
    last_completed_bar_id: int | None
    failed_event: int | None
    uncertain_event: int | None
    capture_complete: bool

    def __post_init__(self) -> None:
        if type(self.schema_version) is not int or self.schema_version != 1:
            raise ValueError("schema_version: exact integer 1 required")
        if type(self.unit) is not str or self.unit != _UNIT:
            raise ValueError(f"unit: expected {_UNIT}")
        _uint(self.account_owner, "account_owner", positive=True)
        _uint(self.account_generation, "account_generation")
        for name in ("request_declares_controller", "configured",
                     "controller_state_present", "capture_complete"):
            if type(getattr(self, name)) is not bool:
                raise ValueError(f"{name}: exact bool required")
        _uint(self.policy_id, "policy_id", positive=True, nullable=True)
        for name in _IDENTITIES[1:]:
            _uint(getattr(self, name), name, maximum=_U32_MAX, nullable=True)
        for name in (*_COUNTERS, *(name for _, name in _PHASE_IDS)):
            _uint(getattr(self, name), name, nullable=True)
        for name in ("failed_event", "uncertain_event"):
            _uint(getattr(self, name), name, nullable=True)

        identities = tuple(getattr(self, name) for name in _IDENTITIES)
        if self.configured:
            if not self.request_declares_controller:
                raise ValueError("configured: request-declared controller required")
            if any(value is None for value in identities):
                raise ValueError("configured: all four controller identities required")
        elif any(value is not None for value in identities) or self.controller_state_present:
            raise ValueError("configured: false requires no identities or controller state")

        for count_name, id_name in _PHASE_IDS:
            count, bar_id = getattr(self, count_name), getattr(self, id_name)
            if count is not None:
                if (count == 0) != (bar_id is None):
                    raise ValueError(f"{id_name}: must match known {count_name} availability")
                if count > 0 and not self.configured:
                    raise ValueError(f"{count_name}: installed phases require configured controller")

        phases = (self.opened_bar_phases, self.started_range_phases,
                  self.completed_range_phases)
        # Check every known pair even if an intervening counter overflowed.
        for index, earlier in enumerate(phases):
            for later in phases[index + 1:]:
                if earlier is not None and later is not None and later > earlier:
                    raise ValueError("completed_range_phases <= started_range_phases "
                                     "<= opened_bar_phases required for known counters")
        for attempt_name, installed, duplicate in (
            ("open_dispatch_attempts", self.opened_bar_phases, self.duplicate_open_dispatches),
            ("range_dispatch_attempts", self.started_range_phases, self.duplicate_range_dispatches),
        ):
            attempts = getattr(self, attempt_name)
            # Known terms are lower bounds; a null term is never a measured zero.
            known = tuple(value for value in (installed, duplicate) if value is not None)
            if attempts is not None and sum(known) > attempts:
                raise ValueError(f"{attempt_name}: must cover installed and duplicate dispatches")

        complete = (all(getattr(self, name) is not None for name in _COUNTERS)
                    and self.uncertain_event is None
                    and (not self.configured or self.controller_state_present))
        if self.capture_complete is not complete:
            raise ValueError("capture_complete: must match counters, uncertainty and controller state")

    def metadata(self) -> dict[str, object]:
        """Fresh scalar metadata with no retained producer or account handle."""
        return asdict(self)


def read_native_controller_work(snapshot: object) -> NativeControllerWorkSnapshotV1:
    """Read only declared getters once; missing/raising getters propagate unchanged.

    This validates a scalar contract, not the producer's native provenance.
    """
    return NativeControllerWorkSnapshotV1(**{
        field.name: getattr(snapshot, field.name)
        for field in fields(NativeControllerWorkSnapshotV1)
    })
