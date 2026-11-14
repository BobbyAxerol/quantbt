"""Synthetic causal lowering witnesses; no financial execution or data download."""
from dataclasses import replace
from decimal import Decimal

import numpy as np
import pandas as pd
import pytest

from quantbt.core import order_bar_controller as bar
from quantbt.core.financial_wfo import FinancialWfoPeriodV1, FinancialWfoPolicyV1
from tools.q121_runtime.joint166_tape import build_tape, distance_fraction

HOUR, DAY, MS = bar.HOUR_NS, 24*bar.HOUR_NS, 1_000_000


def inputs():
    index = pd.to_datetime(np.arange(-2*DAY, 2*DAY+HOUR, HOUR, dtype=np.int64), unit="ns", utc=True)
    frame = pd.DataFrame({name:100. for name in ("open", "high", "low", "close")}, index=index)
    rows = tuple((at, "100.00", "101.00", "99.00", "100.00")
                 for at in range(-3*DAY, 2*DAY, HOUR))
    policies = tuple(FinancialWfoPolicyV1(period=FinancialWfoPeriodV1(opening_at_ns=at,
        closing_at_ns=at+DAY, interval_ns=HOUR, first_action_at_ns=at+HOUR),
        params=dict(channel_bars=24, stop_atr_mult=1.)) for at in (0, DAY))
    return frame, rows, policies


def generate(frame, params, index):
    assert frame.index[-1] == index[-1]
    return pd.DataFrame(dict(entry_signal=1., entry_size=1., stop_value=.03,
        take_profit_value=.06, exit_long=False, exit_short=False), index=index)


def build(*, frame=None, rows=None, policies=None, generator=generate):
    f, r, p = inputs()
    return build_tape(f if frame is None else frame, r if rows is None else rows,
        p if policies is None else policies, opening_at_ns=0, closing_at_ns=2*DAY,
        budget_count=200*10**8, generate=generator)


def test_close_label_is_not_shifted_again_and_range_is_separate():
    tape = build()
    config, opening, completed, second = tape.events[:4]
    assert config.kind == bar.CONFIGURE_V2 and config.available_at == 5*MS
    assert opening.kind == bar.OPEN and opening.payload[1] == HOUR
    assert opening.economic_at == HOUR and opening.available_at == HOUR+2*MS
    assert completed.kind == bar.RANGE and completed.payload[1] == HOUR
    assert completed.economic_at == 2*HOUR and completed.available_at == 2*HOUR+MS
    assert second.economic_at == 2*HOUR and second.available_at == 2*HOUR+2*MS
    assert tape.distances[0].signal_at_ns == HOUR
    assert tape.distances[0].signal_available_at_ns < opening.available_at
    assert opening.payload[2] == 10000 and completed.payload[3:6] == (10100, 9900, 10000)


def test_month_boundary_has_no_new_entry_before_first_action_without_reset():
    tape = build()
    openings = {event.economic_at:event for event in tape.events if event.kind == bar.OPEN}
    assert openings[DAY-HOUR].payload[3] == 1
    assert openings[DAY].payload[3:6] == (0, 0, 1)
    assert openings[DAY+HOUR].payload[3] == 1
    assert tape.neutral_transition_opens == (DAY,)
    assert len([event for event in tape.events if event.kind in bar.CONFIGURE_KINDS]) == 1
    assert sorted(openings) == list(range(HOUR, 2*DAY, HOUR))


def test_terminal_range_stays_outside_midnight_horizon():
    tape = build()
    assert tape.opening_bars == 47 and tape.completed_ranges == 46
    assert tape.events[-1].kind == bar.OPEN and tape.events[-1].economic_at == 2*DAY-HOUR
    assert max(event.available_at for event in tape.events) < 2*DAY
    assert tape.excluded_terminal_range_available_at == 2*DAY+MS
    assert tape.audit_rows_upper == 5*47+2*46
    assert len({e.event_id for e in tape.events}) == len(tape.events)
    assert [e.source_sequence for e in tape.events] == list(range(1, len(tape.events)+1))


def test_future_valid_ohlc_and_parameters_do_not_change_earlier_tape():
    frame, rows, policies = inputs()
    baseline = build()
    changed_frame = frame.copy()
    changed_frame.loc[pd.Timestamp(DAY, unit="ns", tz="UTC"):] *= 2
    changed_rows = tuple((at, "200.00", "201.00", "199.00", "200.00") if at >= DAY else row
                        for row in rows for at in (row[0],))
    changed_policies = (policies[0], replace(policies[1], params=dict(channel_bars=240, stop_atr_mult=4.)))
    alternate = build(frame=changed_frame, rows=changed_rows, policies=changed_policies)
    assert tuple(e for e in baseline.events if e.available_at < DAY) == tuple(
        e for e in alternate.events if e.available_at < DAY)
    assert tuple(w for w in baseline.distances if w.signal_at_ns < DAY) == tuple(
        w for w in alternate.distances if w.signal_at_ns < DAY)


@pytest.mark.parametrize("value", [.03, .0011046192139822349, .01000000000000005, .01000000000000015])
def test_explicit_distance_grid_is_int64_and_has_declared_decimal_error(value):
    numerator, denominator, error = distance_fraction(value)
    assert 0 < numerator <= 2**63-1 and 0 < denominator <= 2**63-1
    assert Decimal(numerator)/Decimal(denominator)-Decimal(repr(value)) == Decimal(error)
    assert abs(Decimal(error)) <= Decimal(".5e-16")


@pytest.mark.parametrize("value", [True, 1, "0.03", 0., -1., float("nan"), float("inf"), 1e-18])
def test_invalid_or_quantized_zero_distance_is_never_clipped(value):
    with pytest.raises(ValueError):
        distance_fraction(value)


@pytest.mark.parametrize("which", ("off_grid", "gap", "bad_high", "duplicate", "mutable"))
def test_invalid_original_ohlc_is_not_repaired(which):
    _, rows, _ = inputs()
    at = next(i for i,row in enumerate(rows) if row[0] == HOUR)
    changed = list(rows)
    if which == "off_grid": changed[at] = (HOUR, "100.001", "101.00", "99.00", "100.00")
    if which == "gap": changed.pop(at)
    if which == "bad_high": changed[at] = (HOUR, "100.00", "99.00", "98.00", "100.00")
    if which == "duplicate": changed.insert(at, rows[at])
    with pytest.raises((TypeError, ValueError)):
        build(rows=changed if which == "mutable" else tuple(changed))


def test_generator_receives_only_policy_prefix_and_exact_params():
    seen = []
    def spy(frame, params, index):
        seen.append((frame.index[-1].value, index[0].value, dict(params)))
        return generate(frame, params, index)
    build(generator=spy)
    assert seen == [(DAY-HOUR, HOUR, dict(channel_bars=24, stop_atr_mult=1.)),
                    (2*DAY-HOUR, DAY+HOUR, dict(channel_bars=24, stop_atr_mult=1.))]


@pytest.mark.parametrize("change", ("exit", "size", "distance", "calendar", "side"))
def test_unsupported_intents_are_rejected_not_reinterpreted(change):
    def invalid(frame, params, index):
        value = generate(frame, params, index)
        if change == "exit": value.loc[:, "exit_long"] = True
        if change == "size": value.loc[:, "entry_size"] = 2.
        if change == "distance": value.loc[:, "stop_value"] = float("nan")
        if change == "side": value.loc[:, "entry_signal"] = 2.
        if change == "calendar": value = value.iloc[:-1]
        return value
    with pytest.raises(ValueError):
        build(generator=invalid)
