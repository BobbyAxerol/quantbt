"""Causal input lowering only; the existing native owner executes every fill."""
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_EVEN, localcontext
from fractions import Fraction
import math
from numbers import Real

import numpy as np
import pandas as pd

from quantbt.core import order_bar_controller as bar
from quantbt.core.financial_wfo import FinancialWfoPolicyV1
from .apf166_ta_grid import TAGrid

SOURCE_ID, EVENT_BASE, POLICY_ID = 121168, 800_000_000, 121166
DISTANCE_GRID = Decimal("1e-16")


@dataclass(frozen=True, slots=True)
class DistanceWitness:
    event_id: int
    signal_at_ns: int
    signal_available_at_ns: int
    policy_index: int
    original: float
    numerator: int
    denominator: int
    decimal_error: str


@dataclass(frozen=True, slots=True)
class ControllerTape:
    events: tuple
    distances: tuple[DistanceWitness, ...]
    neutral_transition_opens: tuple[int, ...]
    opening_bars: int
    completed_ranges: int
    excluded_terminal_range_available_at: int
    audit_rows_upper: int


def distance_fraction(value):
    """Declared half-even transport grid, not price clipping or a fitted rule."""
    if type(value) is not float or not math.isfinite(value) or value <= 0:
        raise ValueError("positive finite original binary distance required")
    with localcontext() as context:
        context.prec = 80
        original = Decimal(repr(value))
        projected = original.quantize(DISTANCE_GRID, rounding=ROUND_HALF_EVEN)
        error = projected-original
        if abs(error) > DISTANCE_GRID/2:
            raise ValueError("distance transport exceeded its declared rounding error")
        result = Fraction(projected)
    if (not 0 < result.numerator <= 2**63-1 or not 0 < result.denominator <= 2**63-1):
        raise ValueError("distance transport is nonpositive or outside int64")
    return result.numerator, result.denominator, str(error)


def _policies(policies, opening, closing):
    if (type(policies) is not tuple or not policies
            or any(type(p) is not FinancialWfoPolicyV1 for p in policies)
            or policies[0].period.opening_at_ns != opening
            or policies[-1].period.closing_at_ns != closing):
        raise ValueError("typed clipped policies must cover the complete account horizon")
    if any(a.period.closing_at_ns != b.period.opening_at_ns for a,b in zip(policies, policies[1:])):
        raise ValueError("policy intervals must be consecutive; no implicit account reset")
    if any(p.period.interval_ns != bar.HOUR_NS for p in policies):
        raise ValueError("controller requires the declared hourly policy calendar")


def _signals(frame, policies, first, closing, generate):
    if (not isinstance(frame, pd.DataFrame) or not isinstance(frame.index, pd.DatetimeIndex)
            or frame.index.tz is None or str(frame.index.tz) != "UTC" or frame.index.hasnans
            or not frame.index.is_unique or not frame.index.is_monotonic_increasing):
        raise ValueError("exact increasing UTC close-labelled source frame required")
    if not callable(generate):
        raise TypeError("the original public signal generator is required")
    wanted = ("entry_signal", "entry_size", "stop_value", "take_profit_value", "exit_long", "exit_short")
    signals = {}
    for number, policy in enumerate(policies):
        start = max(first, policy.period.first_action_at_ns)
        stop = min(closing, policy.period.closing_at_ns)
        if start >= stop:
            continue
        index = pd.to_datetime(np.arange(start, stop, bar.HOUR_NS, dtype=np.int64), unit="ns", utc=True)
        if len(index.difference(frame.index)):
            raise ValueError("missing source signal close; no imputed candle")
        # Even an injected generator receives no rows beyond this policy window.
        intent = generate(frame.loc[:index[-1]], policy.params, index)
        if (not isinstance(intent, pd.DataFrame) or not intent.index.equals(index)
                or not set(wanted).issubset(intent.columns)):
            raise ValueError("original generator must return the exact intent calendar/schema")
        values = intent.loc[:, wanted]
        for stamp, row in zip(index, values.itertuples(index=False, name=None), strict=True):
            side, size, distance, take, exit_long, exit_short = row
            if (any(not isinstance(v, Real) or isinstance(v, (bool, np.bool_))
                    for v in (side, size, distance, take))
                    or not math.isfinite(float(side)) or side not in (-1, 0, 1)
                    or size != abs(side) or exit_long != False or exit_short != False
                    or not math.isfinite(float(distance)) or not math.isfinite(float(take))
                    or take != 2*distance):
                raise ValueError("unsupported original TA sizing/protection/exit intent")
            signals[stamp.value] = (int(side), float(distance), number)
    return signals


def build_tape(frame, ohlc_rows, policies, *, opening_at_ns, closing_at_ns,
               budget_count, generate, audit_budget=bar.BarControllerAuditBudgetV2()):
    """Lower close-labelled intents into separately available open/range facts.

    `ohlc_rows` are original `(physical_open_ns, open, high, low, close)` decimal
    strings. No account, position, fill, equity, optimizer or provider is called.
    """
    if (type(opening_at_ns) is not int or type(closing_at_ns) is not int
            or opening_at_ns % (24*bar.HOUR_NS) or closing_at_ns % (24*bar.HOUR_NS)
            or not 1 < (closing_at_ns-opening_at_ns)//bar.HOUR_NS <= 40_000):
        raise ValueError("explicit complete-day horizon and later first action required")
    if type(ohlc_rows) is not tuple:
        raise TypeError("immutable original decimal OHLC rows required")
    _policies(policies, opening_at_ns, closing_at_ns)
    first = opening_at_ns+bar.HOUR_NS
    signals = _signals(frame, policies, first, closing_at_ns, generate)
    rows, previous, grid = {}, None, TAGrid()
    for row in ohlc_rows:
        if (type(row) is not tuple or len(row) != 5 or type(row[0]) is not int
                or row[0] % bar.HOUR_NS or previous is not None and row[0] <= previous
                or any(type(v) is not str for v in row[1:])):
            raise ValueError("ordered original decimal source OHLC required")
        previous = row[0]
        if first <= row[0] < closing_at_ns:
            ticks = tuple(grid.price_ticks(v) for v in row[1:])
            opening, high, low, close = ticks
            if not low <= min(opening, close) <= max(opening, close) <= high:
                raise ValueError("source OHLC bounds inconsistent")
            rows[row[0]] = ticks
    instants = range(first, closing_at_ns, bar.HOUR_NS)
    if set(rows) != set(instants):
        raise ValueError("every physical controller bar must have its actual source row")
    events, witnesses, neutral = [], [], []

    def identity(at, available):
        sequence = len(events)+1
        return dict(event_id=EVENT_BASE+sequence, source_id=SOURCE_ID, source_sequence=sequence,
                    economic_at=at, available_at=available, received_at=available)

    config_at = opening_at_ns+5_000_000
    events.append(bar.configure_event(controller_id=POLICY_ID, budget_count=budget_count,
        idbase=2_000_000, audit_budget=audit_budget, **identity(config_at, config_at)))
    opens = ranges = 0
    for at in instants:
        side, distance, number = signals.get(at, (0, 0., -1))
        numerator, denominator = 0, 1
        if side:
            numerator, denominator, error = distance_fraction(distance)
        o,h,l,c = rows[at]
        event = bar.open_event(controller_id=POLICY_ID, bar_id=at, open_ticks=o,
            signal_side=side, dist_num=numerator, dist_den=denominator, finite_capacity_lots=1_000_000,
            **identity(at, at+bar.OPEN_DELAY_NS))
        events.append(event)
        opens += 1
        if side:
            witnesses.append(DistanceWitness(event.event_id, at, at+bar.RANGE_DELAY_NS,
                                              number, distance, numerator, denominator, error))
        if number == -1:
            neutral.append(at)
        range_at = at+bar.HOUR_NS
        available = range_at+bar.RANGE_DELAY_NS
        if available <= closing_at_ns:
            events.append(bar.range_event(controller_id=POLICY_ID, bar_id=at, open_ticks=o,
                high_ticks=h, low_ticks=l, close_ticks=c, finite_capacity_lots=1_000_000,
                **identity(range_at, available)))
            ranges += 1
    return ControllerTape(tuple(events), tuple(witnesses), tuple(neutral), opens, ranges,
                          closing_at_ns+bar.RANGE_DELAY_NS, 5*opens+2*ranges)
