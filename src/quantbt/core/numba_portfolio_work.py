"""Portfolio-loop progress; leg executions are not closed trades or Rust FFI."""
from dataclasses import dataclass

import numpy as np
from numba import njit

WORK_SIZE = 16
WORK_LAYOUT_VERSION = 1
VERSION, ENTERED, STARTED, OPENING = 0, 1, 2, 3
STEPS_ENTERED, STEPS_COMPLETED, LIQUIDATIONS, TAIL_STEPS = 4, 5, 6, 7
REBALANCES, SUBMITTED_LEGS, EXECUTED_LEGS = 8, 9, 10
LAST_ENTERED, LAST_COMPLETED, RETURNED, OVERFLOW, INTEGRITY = 11, 12, 13, 14, 15
UINT64_MAX = (1 << 64) - 1
FIELDS = ("layout_version", "kernel_entries", "account_starts", "opening_writes",
          "executable_entered", "executable_completed", "liquidation_transitions",
          "liquidated_tail_steps", "rebalance_evaluations", "submitted_leg_changes",
          "committed_leg_executions", "last_entered_bar_plus_one",
          "last_completed_bar_plus_one", "kernel_tuple_ready", "overflow_mask", "integrity_mask")
SCHEMA = "quantbt.actual_work.numba_portfolio.owner.v1"
STEP_UNIT = "numba_portfolio_opening_exclusive_calendar_steps_v1"


@njit(cache=True, inline='always')
def bump(work, slot):
    if work[slot] == np.uint64(18446744073709551615):
        work[OVERFLOW] |= np.uint64(1) << np.uint64(slot)
    else:
        work[slot] += np.uint64(1)


@njit(cache=True, inline='always')
def begin(work):
    if work is not None:
        if work.ndim != 1 or work.size != WORK_SIZE or work[VERSION] != 1:
            raise ValueError('portfolio work buffer layout differs')
        for slot in range(1, WORK_SIZE):
            if work[slot] != 0:
                raise ValueError('portfolio work buffer must be fresh')
        bump(work, ENTERED)


@njit(cache=True, inline='always')
def started(work):
    if work is not None:
        bump(work, STARTED)


@njit(cache=True, inline='always')
def opening(work):
    if work is not None:
        bump(work, OPENING)


@njit(cache=True, inline='always')
def submitted(work, target, current, delta):
    if work is not None:
        if not np.isfinite(target) or not np.isfinite(current) or not np.isfinite(delta):
            work[INTEGRITY] |= np.uint64(1) << np.uint64(SUBMITTED_LEGS)
        elif abs(delta) > 1e-12:
            bump(work, SUBMITTED_LEGS)


@njit(cache=True, inline='always')
def enter(work, bar):
    if work is not None:
        bump(work, STEPS_ENTERED)
        work[LAST_ENTERED] = np.uint64(bar) + np.uint64(1)


@njit(cache=True, inline='always')
def complete(work, bar):
    if work is not None:
        bump(work, STEPS_COMPLETED)
        work[LAST_COMPLETED] = np.uint64(bar) + np.uint64(1)


@njit(cache=True, inline='always')
def returned(work):
    if work is not None:
        bump(work, RETURNED)


def new_numba_portfolio_work():
    work = np.zeros(WORK_SIZE, dtype=np.uint64)
    work[VERSION] = WORK_LAYOUT_VERSION
    return work


def _words(work):
    if (type(work) is not np.ndarray or work.dtype != np.dtype(np.uint64)
            or not work.dtype.isnative or work.dtype.metadata is not None or work.shape != (WORK_SIZE,)):
        raise ValueError('portfolio work requires exact native uint64 ndarray shape (16,)')
    if (not work.flags.c_contiguous or not work.flags.aligned or not work.flags.writeable
            or not work.flags.owndata or work.base is not None):
        raise ValueError('portfolio work must own contiguous aligned writable storage')
    return tuple(int(value) for value in work)


def _validate(values):
    if (type(values) is not tuple or len(values) != WORK_SIZE
            or any(type(v) is not int or not 0 <= v <= UINT64_MAX for v in values)):
        raise ValueError('portfolio owner requires exact bounded integer words')
    if values[VERSION] != WORK_LAYOUT_VERSION or values[INTEGRITY] & ~(1 << SUBMITTED_LEGS):
        raise ValueError('portfolio owner version/integrity differs')
    flags = values[OVERFLOW]
    if flags & ~sum(1 << slot for slot in range(ENTERED, RETURNED + 1)):
        raise ValueError('portfolio owner unknown overflow bits')
    for slot in range(ENTERED, RETURNED + 1):
        if flags & (1 << slot) and values[slot] != UINT64_MAX:
            raise ValueError('portfolio overflow requires retained saturated prefix')
    def known(slot):
        return None if (flags | values[INTEGRITY]) & (1 << slot) else values[slot]
    def equal(slot, expected):
        if known(slot) is not None and known(slot) != expected:
            raise ValueError('portfolio frontier differs: ' + FIELDS[slot])
    def at_most(left, right):
        a, b = known(left), known(right)
        if a is not None and b is not None and a > b:
            raise ValueError('portfolio count relation differs: ' + FIELDS[left])
    for slot in (ENTERED, STARTED, OPENING, LIQUIDATIONS, RETURNED):
        if known(slot) not in (None, 0, 1):
            raise ValueError('portfolio once-only marker differs: ' + FIELDS[slot])
    for left, right in ((STARTED, ENTERED), (OPENING, STARTED), (RETURNED, OPENING),
                        (STEPS_COMPLETED, STEPS_ENTERED), (LIQUIDATIONS, STEPS_COMPLETED),
                        (TAIL_STEPS, STEPS_COMPLETED), (REBALANCES, STEPS_ENTERED),
                        (EXECUTED_LEGS, SUBMITTED_LEGS)):
        at_most(left, right)
    if known(REBALANCES) == 0:
        leg_bits = (1 << SUBMITTED_LEGS) | (1 << EXECUTED_LEGS)
        if values[SUBMITTED_LEGS] or values[EXECUTED_LEGS] or (flags | values[INTEGRITY]) & leg_bits:
            raise ValueError('portfolio leg activity requires a rebalance evaluation')
    if known(ENTERED) == 0:
        if flags or values[INTEGRITY]:
            raise ValueError('unentered portfolio owner cannot have capture flags')
        for slot in range(STARTED, RETURNED + 1):
            equal(slot, 0)
    if known(OPENING) == 0:
        for slot in range(STEPS_ENTERED, RETURNED + 1):
            equal(slot, 0)
    entered, completed = known(STEPS_ENTERED), known(STEPS_COMPLETED)
    if entered == 0:
        for slot in (REBALANCES, SUBMITTED_LEGS, EXECUTED_LEGS, LIQUIDATIONS, TAIL_STEPS):
            equal(slot, 0)
        if values[INTEGRITY]:
            raise ValueError('no executable step for portfolio integrity flag')
    if entered is not None and completed is not None and entered - completed > 1:
        raise ValueError('portfolio has more than one unfinished step')
    for count, cursor in ((entered, LAST_ENTERED), (completed, LAST_COMPLETED)):
        if count is not None:
            equal(cursor, count + 1 if count else 0)
    if completed is not None and known(LIQUIDATIONS) is not None and known(TAIL_STEPS) is not None:
        if known(LIQUIDATIONS) + known(TAIL_STEPS) > completed:
            raise ValueError('portfolio liquidation/tail exceeds completed steps')
    if known(TAIL_STEPS) not in (None, 0):
        equal(LIQUIDATIONS, 1)
    if known(RETURNED) == 1 and entered is not None:
        equal(STEPS_COMPLETED, entered)


def validate_numba_portfolio_work(work, *, fresh=False):
    if type(fresh) is not bool:
        raise TypeError('portfolio freshness must be an exact bool')
    words = _words(work)
    _validate(words)
    if fresh and words != (WORK_LAYOUT_VERSION, *(0 for _ in range(WORK_SIZE - 1))):
        raise ValueError('portfolio work buffer must be fresh')


@dataclass(frozen=True, slots=True)
class NumbaPortfolioOwnerSnapshot:
    values: tuple[int, ...]

    def __post_init__(self):
        _validate(self.values)

    def value(self, slot):
        if type(slot) is not int or not ENTERED <= slot <= RETURNED:
            raise ValueError('not a portfolio observation slot')
        return None if (self.values[OVERFLOW] | self.values[INTEGRITY]) & (1 << slot) else self.values[slot]

    @property
    def kernel_returned(self):
        value = self.value(RETURNED)
        return None if value is None else value == 1

    def metadata(self):
        return dict(schema=SCHEMA, raw=dict(zip(FIELDS, self.values)),
            observations={FIELDS[slot]: self.value(slot) for slot in range(ENTERED, RETURNED + 1)},
            step_unit=STEP_UNIT, scored_bars=None,
            scoring_status='NUMBA_PORTFOLIO_EXTERNAL_REDUCER_NOT_OBSERVED',
            closed_trade_count=None, native_boundary_calls=None, six_counter_complete=False)


def freeze_numba_portfolio_work(work):
    return NumbaPortfolioOwnerSnapshot(_words(work))
