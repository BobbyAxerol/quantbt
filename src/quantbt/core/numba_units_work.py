"""Raw Numba-units progress, not a capture, work certificate, or scored calendar.

The caller owns one fresh buffer per invocation. Validate before delegation;
freeze only after that delegation has terminated, never while a kernel runs.
Lifetime, identity, process/thread/task custody and once-only dispatch belong to
the future caller/collector, not this buffer contract.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


WORK_SIZE = 24
WORK_LAYOUT_VERSION = 1
UINT64_MAX = (1 << 64) - 1

WORK_VERSION = 0
WORK_ENTERED = 1
WORK_STARTED = 2
WORK_OPENING_ENTERED = 3
WORK_OPENING_COMPLETED = 4
WORK_EXECUTABLE_ENTERED = 5
WORK_EXECUTABLE_COMPLETED = 6
WORK_LIQUIDATION_COMPLETED = 7
WORK_TAIL_ENTERED = 8
WORK_TAIL_COMPLETED = 9
WORK_SUBMITTED_COMMANDS = 10
WORK_COMMITTED_FILLS = 11
WORK_UNRESOLVED_TARGET_REJECTS = 12
WORK_LAST_ENTERED_BAR_PLUS_ONE = 13
WORK_LAST_COMPLETED_BAR_PLUS_ONE = 14
WORK_STAGE = 15
WORK_LIQUIDATION_REASON = 16
# Historical slot name: original return tuple ready, not Python dispatcher return.
WORK_RETURNED = 17
WORK_OVERFLOW_MASK = 18
WORK_INTEGRITY_MASK = 19
WORK_RESERVED = (20, 21, 22, 23)

STAGE_FRESH = 0
STAGE_ENTERED = 1
STAGE_STARTED = 2
STAGE_OPENING = 3
STAGE_OPENING_COMPLETED = 4
STAGE_EXECUTABLE = 5
STAGE_LIQUIDATION_TAIL = 6
STAGE_LIQUIDATION_TRANSITION = 7
STAGE_EXECUTABLE_COMPLETED = 8
STAGE_RETURNED = 9

WORK_FIELDS = (
    "layout_version", "entered", "started", "opening_entered",
    "opening_completed", "executable_entered", "executable_completed",
    "liquidation_transition_completed", "tail_entered", "tail_completed",
    "submitted_commands", "committed_fills", "unresolved_target_rejects",
    "last_entered_bar_plus_one", "last_completed_bar_plus_one", "stage",
    "liquidation_reason", "kernel_returned", "overflow_mask", "integrity_mask",
    "reserved_0", "reserved_1", "reserved_2", "reserved_3",
)
WORK_COUNT_SLOTS = (*range(WORK_ENTERED, WORK_UNRESOLVED_TARGET_REJECTS + 1), WORK_RETURNED)
WORK_OBSERVATION_SLOTS = tuple(range(WORK_ENTERED, WORK_RETURNED + 1))
WORK_OVERFLOW_ALLOWED = sum(1 << slot for slot in (
    *WORK_COUNT_SLOTS, WORK_LAST_ENTERED_BAR_PLUS_ONE, WORK_LAST_COMPLETED_BAR_PLUS_ONE,
))
WORK_INTEGRITY_ALLOWED = sum(1 << slot for slot in WORK_OBSERVATION_SLOTS)
SCORING_CALENDAR_UNRATIFIED = "NUMBA_SCORING_CALENDAR_MAPPING_UNRATIFIED"


def new_numba_units_work() -> np.ndarray:
    """Allocate the fixed 192-byte raw buffer; never reset or pool an old one."""
    work = np.zeros(WORK_SIZE, dtype=np.uint64)
    work[WORK_VERSION] = WORK_LAYOUT_VERSION
    return work


def _read_words(work: np.ndarray) -> tuple[int, ...]:
    if type(work) is not np.ndarray:
        raise TypeError("work must be an exact numpy.ndarray")
    if work.dtype != np.dtype(np.uint64) or work.shape != (WORK_SIZE,):
        raise ValueError("work must have native uint64 dtype and shape (24,)")
    if (not work.flags.c_contiguous or not work.flags.aligned
            or not work.flags.writeable or not work.flags.owndata or work.base is not None):
        raise ValueError("work must be contiguous, aligned, writable and own its storage")
    return tuple(int(word) for word in work)


def _validate_values(values: tuple[int, ...]) -> None:
    if type(values) is not tuple or len(values) != WORK_SIZE:
        raise TypeError("raw values must be an exact 24-word tuple")
    if any(type(word) is not int for word in values):
        raise TypeError("raw words must be exact Python integers")
    if any(word < 0 or word > UINT64_MAX for word in values):
        raise ValueError("raw word outside uint64 range")
    if values[WORK_VERSION] != WORK_LAYOUT_VERSION:
        raise ValueError("unknown work layout version")
    if any(values[slot] != 0 for slot in WORK_RESERVED):
        raise ValueError("reserved work words must be zero")
    if values[WORK_OVERFLOW_MASK] & ~WORK_OVERFLOW_ALLOWED:
        raise ValueError("unknown work overflow bits")
    if values[WORK_INTEGRITY_MASK] & ~WORK_INTEGRITY_ALLOWED:
        raise ValueError("unknown work integrity bits")
    for slot in WORK_OBSERVATION_SLOTS:
        if values[WORK_OVERFLOW_MASK] & (1 << slot) and values[slot] != UINT64_MAX:
            raise ValueError("overflow bit without a maximum raw prefix")

    unavailable = values[WORK_OVERFLOW_MASK] | values[WORK_INTEGRITY_MASK]

    def known(slot):
        return None if unavailable & (1 << slot) else values[slot]

    def require(slot, expected):
        actual = known(slot)
        if actual is not None and actual != expected:
            raise ValueError("inconsistent work frontier: " + WORK_FIELDS[slot])

    def at_most(left, right):
        a, b = known(left), known(right)
        if a is not None and b is not None and a > b:
            raise ValueError("inconsistent work counts: " + WORK_FIELDS[left])

    for slot in (WORK_ENTERED, WORK_STARTED, WORK_OPENING_ENTERED,
                 WORK_OPENING_COMPLETED, WORK_RETURNED):
        if known(slot) not in (None, 0, 1):
            raise ValueError("work marker must be zero or one")
    if known(WORK_LIQUIDATION_COMPLETED) not in (None, 0, 1):
        raise ValueError("more than one liquidation transition")
    if values[WORK_STAGE] not in range(STAGE_RETURNED + 1):
        raise ValueError("unknown work stage")
    if values[WORK_LIQUIDATION_REASON] not in (0, 1, 2, 3):
        raise ValueError("unknown liquidation reason")

    for left, right in (
        (WORK_STARTED, WORK_ENTERED),
        (WORK_OPENING_ENTERED, WORK_STARTED),
        (WORK_OPENING_COMPLETED, WORK_OPENING_ENTERED),
        (WORK_RETURNED, WORK_OPENING_COMPLETED),
        (WORK_EXECUTABLE_COMPLETED, WORK_EXECUTABLE_ENTERED),
        (WORK_LIQUIDATION_COMPLETED, WORK_EXECUTABLE_COMPLETED),
        (WORK_TAIL_ENTERED, WORK_EXECUTABLE_ENTERED),
        (WORK_TAIL_COMPLETED, WORK_TAIL_ENTERED),
        (WORK_TAIL_COMPLETED, WORK_EXECUTABLE_COMPLETED),
        (WORK_COMMITTED_FILLS, WORK_SUBMITTED_COMMANDS),
    ):
        at_most(left, right)

    if known(WORK_ENTERED) == 0:
        for slot in range(WORK_STARTED, WORK_RETURNED + 1):
            require(slot, 0)
    if known(WORK_STARTED) == 0:
        for slot in (*range(WORK_OPENING_ENTERED, WORK_STAGE), WORK_LIQUIDATION_REASON, WORK_RETURNED):
            require(slot, 0)
    steps = known(WORK_EXECUTABLE_ENTERED)
    completed = known(WORK_EXECUTABLE_COMPLETED)
    if known(WORK_OPENING_COMPLETED) == 0:
        require(WORK_EXECUTABLE_ENTERED, 0)
    if steps == 0:
        for slot in (WORK_EXECUTABLE_COMPLETED, WORK_LIQUIDATION_COMPLETED,
                     WORK_TAIL_ENTERED, WORK_TAIL_COMPLETED, WORK_SUBMITTED_COMMANDS,
                     WORK_COMMITTED_FILLS, WORK_UNRESOLVED_TARGET_REJECTS, WORK_LIQUIDATION_REASON):
            require(slot, 0)
    if steps is not None and steps > 0:
        require(WORK_OPENING_COMPLETED, 1)
    if steps is not None and completed is not None and steps - completed > 1:
        raise ValueError("more than one unfinished executable step")
    for count, cursor in (
        (WORK_EXECUTABLE_ENTERED, WORK_LAST_ENTERED_BAR_PLUS_ONE),
        (WORK_EXECUTABLE_COMPLETED, WORK_LAST_COMPLETED_BAR_PLUS_ONE),
    ):
        value = known(count)
        if value is not None:
            require(cursor, value + 1 if value else 0)

    transition, tail = known(WORK_LIQUIDATION_COMPLETED), known(WORK_TAIL_COMPLETED)
    if transition is not None and tail is not None and completed is not None:
        if transition + tail > completed:
            raise ValueError("liquidation completions exceed executable completions")
    if known(WORK_LIQUIDATION_REASON) == 0:
        for slot in (WORK_LIQUIDATION_COMPLETED, WORK_TAIL_ENTERED, WORK_TAIL_COMPLETED):
            require(slot, 0)
    if known(WORK_TAIL_ENTERED) is not None and known(WORK_TAIL_ENTERED) > 0:
        require(WORK_LIQUIDATION_COMPLETED, 1)

    stage = known(WORK_STAGE)
    if stage is not None:
        if stage == STAGE_FRESH:
            require(WORK_ENTERED, 0)
        else:
            require(WORK_ENTERED, 1)
        if stage >= STAGE_STARTED:
            require(WORK_STARTED, 1)
        if stage >= STAGE_OPENING:
            require(WORK_OPENING_ENTERED, 1)
        if stage >= STAGE_OPENING_COMPLETED:
            require(WORK_OPENING_COMPLETED, 1)
        if stage == STAGE_ENTERED:
            require(WORK_STARTED, 0)
        if stage == STAGE_STARTED:
            require(WORK_OPENING_ENTERED, 0)
        if stage == STAGE_OPENING:
            require(WORK_OPENING_COMPLETED, 0)
        if stage == STAGE_OPENING_COMPLETED:
            require(WORK_EXECUTABLE_ENTERED, 0)
        if stage in (STAGE_EXECUTABLE, STAGE_LIQUIDATION_TAIL,
                     STAGE_LIQUIDATION_TRANSITION, STAGE_EXECUTABLE_COMPLETED):
            if steps == 0:
                raise ValueError("executable stage without an entered step")
            if steps is not None and completed is not None:
                expected = completed if stage == STAGE_EXECUTABLE_COMPLETED else completed + 1
                if steps != expected:
                    raise ValueError("stage disagrees with executable prefix")
        if stage in (STAGE_LIQUIDATION_TAIL, STAGE_LIQUIDATION_TRANSITION):
            if known(WORK_LIQUIDATION_REASON) == 0:
                raise ValueError("liquidation stage without a reason")
        if stage == STAGE_LIQUIDATION_TRANSITION:
            for slot in (WORK_LIQUIDATION_COMPLETED, WORK_TAIL_ENTERED, WORK_TAIL_COMPLETED):
                require(slot, 0)
        if stage == STAGE_LIQUIDATION_TAIL and known(WORK_TAIL_COMPLETED) is not None:
            require(WORK_TAIL_ENTERED, known(WORK_TAIL_COMPLETED) + 1)
        if stage in (STAGE_EXECUTABLE_COMPLETED, STAGE_RETURNED):
            if known(WORK_TAIL_ENTERED) is not None:
                require(WORK_TAIL_COMPLETED, known(WORK_TAIL_ENTERED))
            if known(WORK_LIQUIDATION_REASON) not in (None, 0):
                require(WORK_LIQUIDATION_COMPLETED, 1)
        if stage == STAGE_RETURNED:
            require(WORK_RETURNED, 1)
        else:
            require(WORK_RETURNED, 0)
    if known(WORK_RETURNED) == 1:
        require(WORK_STAGE, STAGE_RETURNED)
        if steps is not None:
            require(WORK_EXECUTABLE_COMPLETED, steps)
        if known(WORK_TAIL_ENTERED) is not None:
            require(WORK_TAIL_COMPLETED, known(WORK_TAIL_ENTERED))


def validate_numba_units_work(work: np.ndarray, *, fresh: bool = False) -> None:
    """Strict raw storage/frontier validation, outside financial execution only."""
    if type(fresh) is not bool:
        raise TypeError("fresh must be an exact boolean")
    values = _read_words(work)
    _validate_values(values)
    if fresh and values != (WORK_LAYOUT_VERSION, *(0 for _ in range(WORK_SIZE - 1))):
        raise ValueError("work buffer is not fresh")


@dataclass(frozen=True, slots=True)
class NumbaUnitOwnerSnapshot:
    """Detached prefix. WORK_RETURNED means tuple-ready, not dispatcher success.

    Bar cursors come only from the original successfully allocated NumPy bar
    range: 1 <= i < n_bars <= np.iinfo(np.intp).max. They do not accept arbitrary
    uint64 indices. Capture/adapter outcomes and custody remain caller-owned.
    """

    values: tuple[int, ...]

    def __post_init__(self):
        _validate_values(self.values)

    def value(self, slot: int) -> int | None:
        """Return an available observation; raw saturated prefixes stay in values."""
        if type(slot) is not int or slot not in WORK_OBSERVATION_SLOTS:
            raise ValueError("not a work observation slot")
        flags = self.values[WORK_OVERFLOW_MASK] | self.values[WORK_INTEGRITY_MASK]
        return None if flags & (1 << slot) else self.values[slot]

    @property
    def scored_bars(self) -> None:
        return None

    @property
    def scored_bars_reason(self) -> str:
        return SCORING_CALENDAR_UNRATIFIED

    def metadata(self) -> dict:
        return {
            "layout_version": WORK_LAYOUT_VERSION,
            "raw": dict(zip(WORK_FIELDS, self.values)),
            "observations": {WORK_FIELDS[slot]: self.value(slot) for slot in WORK_OBSERVATION_SLOTS},
            "scored_bars": None,
            "scored_bars_reason": SCORING_CALENDAR_UNRATIFIED,
        }


def freeze_numba_units_work(work: np.ndarray) -> NumbaUnitOwnerSnapshot:
    """Detach exact Python integers after the caller observes delegation end."""
    return NumbaUnitOwnerSnapshot(_read_words(work))
