"""Detached schema-1 native work observations, without native imports.

The caller qualifies the actual native class and producer before reading. This
module only validates the scalar contract, so cold doubles use the same parser.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, fields


_U64_MAX = (1 << 64) - 1
_DEFINITIONS = (
    ("fill_definition", "committed_nonzero_execution_fill_events_v1"),
    ("command_definition", "submitted_execution_commands_including_rejected_v1"),
    ("scored_bar_definition", "actually_executed_scoring_bars_v1"),
)
_COMMAND_ORIGINS = (
    "static_external_submissions",
    "callback_submissions",
    "algorithm_submissions",
    "package_submissions",
    "bar_controller_submissions",
    "atomic_package_submissions",
)
_NO_BARS_REASON = "EVENT_ONLY_FINANCIAL_OWNER_HAS_NO_SCORING_BAR_POPULATION_V1"
_CONTROLLER_BARS_REASON = "BAR_CONTROLLER_SCORING_CALENDAR_NOT_QUALIFIED"


def _u64(value: object, name: str, *, nullable: bool = False) -> None:
    if nullable and value is None:
        return
    if type(value) is not int or not 0 <= value <= _U64_MAX:
        raise ValueError(f"{name}: exact u64 integer required, never bool")


def _exact_text(value: object, expected: str, name: str) -> None:
    if type(value) is not str or value != expected:
        raise ValueError(f"{name}: expected {expected}")


def _command_total(subtotals: tuple[int | None, ...]) -> int | None:
    total = 0
    for value in subtotals:
        if value is None or total + value > _U64_MAX:
            return None
        total += value
    return total


@dataclass(frozen=True, slots=True)
class NativeWorkSnapshotV1:
    """Immutable values for every FinancialActualWorkCore scalar getter.

    Raw callback ingress replaces the typed subtotal. The typed count is kept
    for consistency checks only, never added to the six disjoint origins.
    """

    schema_version: int
    account_owner: int
    account_generation: int
    fill_definition: str
    command_definition: str
    scored_bar_definition: str
    original_nonzero_fills: int | None
    order_contract: bool
    submitted_commands: int | None
    command_status: str
    static_external_submissions: int | None
    callback_submissions: int | None
    typed_callback_submissions: int | None
    algorithm_submissions: int | None
    package_submissions: int | None
    bar_controller_submissions: int | None
    atomic_package_submissions: int | None
    bar_controller_contract: bool
    scored_bars: int | None
    scored_bars_status: str
    scored_bars_reason: str
    capture_complete: bool

    def __post_init__(self) -> None:
        if type(self.schema_version) is not int or self.schema_version != 1:
            raise ValueError("schema_version: exact integer 1 required")
        _u64(self.account_owner, "account_owner")
        if self.account_owner == 0:
            raise ValueError("account_owner: positive owner required")
        _u64(self.account_generation, "account_generation")
        for name, expected in _DEFINITIONS:
            _exact_text(getattr(self, name), expected, name)
        for name in ("order_contract", "bar_controller_contract", "capture_complete"):
            if type(getattr(self, name)) is not bool:
                raise ValueError(f"{name}: exact bool required")
        for name in ("original_nonzero_fills", "submitted_commands",
                     *_COMMAND_ORIGINS, "typed_callback_submissions"):
            _u64(getattr(self, name), name, nullable=True)

        raw, typed = self.callback_submissions, self.typed_callback_submissions
        if raw is not None and (typed is None or raw < typed):
            raise ValueError(
                "callback_submissions: known raw ingress must cover typed_callback_submissions")

        subtotals = tuple(value for _, value in self.command_subtotals)
        expected_total: int | None
        if not self.order_contract:
            if any(value not in (None, 0) for value in (*subtotals, typed)):
                raise ValueError("NOT_APPLICABLE commands cannot carry positive subtotals")
            expected_status, expected_total = "NOT_APPLICABLE", None
        else:
            # Rust's checked sum is unavailable for either a null origin or overflow.
            expected_total = _command_total(subtotals)
            expected_status = "UNAVAILABLE" if expected_total is None else "MEASURED"
        _exact_text(self.command_status, expected_status, "command_status")
        if self.submitted_commands != expected_total:
            raise ValueError(
                "submitted_commands: total must match disjoint command origins and status")

        if self.scored_bars is not None:
            raise ValueError("scored_bars: schema 1 requires null, never an inferred zero")
        if self.bar_controller_contract:
            bars_status, bars_reason = "UNAVAILABLE", _CONTROLLER_BARS_REASON
        else:
            bars_status, bars_reason = "NOT_APPLICABLE", _NO_BARS_REASON
        _exact_text(self.scored_bars_status, bars_status, "scored_bars_status")
        _exact_text(self.scored_bars_reason, bars_reason, "scored_bars_reason")

        complete = (self.original_nonzero_fills is not None
                    and (not self.order_contract or expected_total is not None)
                    and not self.bar_controller_contract)
        if self.capture_complete is not complete:
            raise ValueError("capture_complete: must match native fill/command/bar availability")

    @property
    def command_subtotals(self) -> tuple[tuple[str, int | None], ...]:
        """Six disjoint origins in native order; typed callbacks are not additive."""
        return tuple((name, getattr(self, name)) for name in _COMMAND_ORIGINS)

    def metadata(self) -> dict[str, object]:
        """Fresh JSON-compatible scalars, without a native owner or getter handle."""
        return asdict(self)


def read_native_work(snapshot: object) -> NativeWorkSnapshotV1:
    """Read each declared scalar getter exactly once, retaining no native object.

    Missing getters and getter failures propagate without retries or guessed
    values. Native class/binary qualification belongs to the invoking bridge.
    """
    return NativeWorkSnapshotV1(**{
        field.name: getattr(snapshot, field.name)
        for field in fields(NativeWorkSnapshotV1)
    })
