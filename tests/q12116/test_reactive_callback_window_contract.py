"""Pure window validation and exception custody; no financial execution."""

from dataclasses import FrozenInstanceError
from types import SimpleNamespace as NS

import numpy as np
import pandas as pd
import pytest

from quantbt.backends.native_reactive_window import ReactiveWindowV1, retain_partial_owner
from quantbt.backends import native_event


@pytest.mark.parametrize("total,start,end", [(5, 0, None), (5, 0, 5), (1, 0, 1)])
def test_full_window_defaults_and_coordinates(total, start, end):
    window = ReactiveWindowV1.resolve(total, start, end)
    assert (window.start, window.end, window.size) == (0, total, total)
    assert window.is_full
    assert window.slice == slice(0, total)
    assert [window.local(bar) for bar in range(total)] == list(range(total))


@pytest.mark.parametrize("start,end", [(0, 3), (2, 5), (2, 3), (4, None)])
def test_nonfull_window_uses_absolute_input_and_local_output(start, end):
    window = ReactiveWindowV1.resolve(5, start, end)
    stop = 5 if end is None else end
    idx = pd.date_range("2026-01-01", periods=5, freq="h", tz="UTC", name="source")
    expected = idx[start:stop]
    assert window.result_index(idx).equals(expected)
    assert window.result_index(idx).name == "source"
    assert window.size == stop - start
    assert not window.is_full
    assert [window.local(bar) for bar in range(start, stop)] == list(range(stop - start))


@pytest.mark.parametrize("integer", [int, np.int8, np.int32, np.int64, np.uint64])
def test_integral_inputs_are_accepted_and_canonicalized(integer):
    window = ReactiveWindowV1.resolve(integer(5), integer(2), integer(4))
    assert (window.total_bars, window.start, window.end) == (5, 2, 4)
    assert all(type(value) is int for value in (window.total_bars, window.start, window.end))
    assert type(window.local(integer(3))) is int


@pytest.mark.parametrize("value", [True, False, np.bool_(True), 1.0, np.float64(1), "1", None, object()])
@pytest.mark.parametrize("field", ["total_bars", "start_bar", "end_bar"])
def test_boundaries_require_non_bool_integrals(field, value):
    if field == "end_bar" and value is None:
        assert ReactiveWindowV1.resolve(5, 1, None).end == 5
        return
    kwargs = dict(total_bars=5, start_bar=1, end_bar=4)
    kwargs[field] = value
    with pytest.raises(TypeError, match="non-bool integer"):
        ReactiveWindowV1.resolve(**kwargs)


@pytest.mark.parametrize("total,start,end", [
    (0, 0, None), (-1, 0, None), (5, -1, 4), (5, 2, 2),
    (5, 3, 2), (5, 0, 6), (5, 5, None), (5, 0, 0),
])
def test_empty_reversed_and_out_of_market_windows_reject(total, start, end):
    with pytest.raises(ValueError, match="0 <= start_bar < end_bar <= total_bars"):
        ReactiveWindowV1.resolve(total, start, end)


def test_direct_construction_cannot_bypass_validation_or_freeze():
    with pytest.raises(TypeError, match="non-bool integer"):
        ReactiveWindowV1(5, True, 4)
    with pytest.raises(ValueError):
        ReactiveWindowV1(5, 4, 4)
    window = ReactiveWindowV1.resolve(5, 1, 4)
    with pytest.raises(FrozenInstanceError):
        window.start = 0


@pytest.mark.parametrize("bar", [-1, 0, 1, 4, 5])
def test_local_rejects_preload_and_suffix_including_exclusive_end(bar):
    with pytest.raises(ValueError, match="within the reactive window"):
        ReactiveWindowV1.resolve(5, 2, 4).local(bar)


@pytest.mark.parametrize("bar", [True, False, np.bool_(True), 2.0, np.float64(2), "2", None])
def test_local_never_coerces_non_integral_source_bars(bar):
    with pytest.raises(TypeError, match="non-bool integer"):
        ReactiveWindowV1.resolve(5, 2, 4).local(bar)


@pytest.mark.parametrize("size", [0, 2, 4, 6])
def test_result_index_requires_full_source_clock(size):
    idx = pd.date_range("2026-01-01", periods=size, freq="h", tz="UTC")
    with pytest.raises(ValueError, match="full prepared-market clock"):
        ReactiveWindowV1.resolve(5, 2, 4).result_index(idx)


@pytest.mark.parametrize("start,end", [(0, 5), (0, 3), (2, 5), (2, 3)])
def test_metadata_declares_source_coordinates_and_fresh_account(start, end):
    window = ReactiveWindowV1.resolve(5, start, end)
    assert window.metadata() == {
        "reactive_window_contract": "reactive_callback_window_v1",
        "bar_coordinate": "absolute_prepared_market",
        "prepared_market_bar_offset": start,
        "prepared_market_total_bars": 5,
        "window_start_bar": start,
        "window_end_bar": end,
        "window_size": end - start,
        "window_is_full": start == 0 and end == 5,
        "window_account_policy": "fresh_reset_flat",
    }
    metadata = window.metadata()
    metadata["window_start_bar"] = -1
    assert window.metadata()["window_start_bar"] == start


@pytest.mark.parametrize("error_type", [RuntimeError, ValueError, KeyboardInterrupt, SystemExit])
def test_partial_owner_preserves_original_exception_identity(error_type):
    owner = object()
    original = error_type("original failure")
    with pytest.raises(error_type) as caught:
        with retain_partial_owner(owner):
            raise original
    assert caught.value is original
    assert caught.value.quantbt_partial_owner is owner
    assert caught.value.__cause__ is None


def test_partial_owners_remain_distinct_without_global_state():
    owners = [object(), object()]
    errors = [RuntimeError("first"), RuntimeError("second")]
    for owner, original in zip(owners, errors):
        with pytest.raises(RuntimeError) as caught:
            with retain_partial_owner(owner):
                raise original
        assert caught.value is original
    assert errors[0].quantbt_partial_owner is owners[0]
    assert errors[1].quantbt_partial_owner is owners[1]


def test_partial_owner_success_does_not_create_exception_or_return_an_owner():
    with retain_partial_owner(object()) as value:
        assert value is None


def test_stub_driver_only_processes_requested_absolute_bars():
    observed = []
    owner = NS(window=ReactiveWindowV1.resolve(8, 3, 6), processed_bar=2, poisoned=False,
        execution_counters={"bars_processed": 0}, _process_single_bar=observed.append)
    native_event._NativeEventReactiveSession.process_bar(owner, 5)
    native_event._NativeEventReactiveSession.process_bar(owner, 5)
    assert observed == [3, 4, 5]
    assert owner.processed_bar == 5
    assert owner.execution_counters["bars_processed"] == 3
    for bar in (2, 6, 7):
        with pytest.raises(ValueError, match="within the reactive window"):
            native_event._NativeEventReactiveSession.process_bar(owner, bar)
    assert observed == [3, 4, 5]


def test_stub_driver_preserves_committed_prefix_and_original_failure():
    original = RuntimeError("stub step failed")
    observed = []

    def step(bar):
        if bar == 4:
            raise original
        observed.append(bar)

    owner = NS(window=ReactiveWindowV1.resolve(8, 3, 6), processed_bar=2, poisoned=False,
        execution_counters={"bars_processed": 0}, _process_single_bar=step)
    with pytest.raises(RuntimeError) as caught:
        native_event._NativeEventReactiveSession.process_bar(owner, 5)
    assert caught.value is original
    assert observed == [3]
    assert owner.processed_bar == 3
    assert owner.execution_counters["bars_processed"] == 1
    assert owner.poisoned


def test_stub_schedule_drops_preload_and_suffix_without_touching_commands():
    command = NS(close_group_on_flat_fill=False, actual_fill_group=None, strategy_id=None)
    owner = NS(window=ReactiveWindowV1.resolve(8, 3, 6), chronology=None, scheduled={}, poisoned=False)
    for bar in (0, 2, 4, 6, 7, 8):
        native_event._NativeEventReactiveSession.schedule(owner, bar, [command])
    assert owner.scheduled == {4: [command]}


def test_stub_chronology_schedule_uses_full_expiry_clock_after_opening():
    idx = pd.date_range("2026-01-01", periods=8, freq="h", tz="UTC")
    validations = []
    command = NS(close_group_on_flat_fill=False, actual_fill_group=None, strategy_id=None)
    owner = NS(window=ReactiveWindowV1.resolve(8, 3, 6), processed_bar=2, idx=idx,
        chronology=NS(validate_expiry=lambda clock, item: validations.append((clock, item))),
        scheduled={}, poisoned=False)
    with pytest.raises(ValueError, match="after opening observation"):
        native_event._NativeEventReactiveSession.schedule(owner, 3, [command])
    native_event._NativeEventReactiveSession.schedule(owner, 4, [command])
    assert owner.scheduled == {4: [command]}
    assert len(validations) == 1
    assert validations[0][0] is idx
    assert validations[0][1] is command


def test_stub_recording_is_local_but_score_observation_clock_is_absolute():
    idx = pd.date_range("2026-01-01", periods=8, freq="h", tz="UTC")
    observed = []
    owner = NS(window=ReactiveWindowV1.resolve(8, 3, 6), idx=idx,
        equity=100.0, current_pos=np.array([2.0]),
        strategy_inventory=None,
        equity_path=np.zeros(3), pos_path=np.zeros((3, 1)),
        initial_margin_path=np.zeros(3), maintenance_margin_path=np.zeros(3),
        _refresh_close_margin=lambda bar: (3.0, 4.0),
        online_score=NS(last_observed_bar=-1, observe=lambda *args: observed.append(args)))
    for bar in (3, 5, 5):
        native_event._NativeEventReactiveSession._record_bar(owner, bar)
    np.testing.assert_array_equal(owner.equity_path, [100.0, 0.0, 100.0])
    np.testing.assert_array_equal(owner.pos_path[:, 0], [2.0, 0.0, 2.0])
    np.testing.assert_array_equal(owner.initial_margin_path, [3.0, 0.0, 3.0])
    np.testing.assert_array_equal(owner.maintenance_margin_path, [4.0, 0.0, 4.0])
    assert [item[0] for item in observed] == [idx.asi8[3], idx.asi8[5]]
    assert owner.online_score.last_observed_bar == 5


@pytest.mark.parametrize("fail", [False, True])
def test_stub_chronological_walker_keeps_owned_buffer_and_original_exception(monkeypatch, fail):
    funding = np.zeros(3)
    original = RuntimeError("stub walker failed after funding observation")
    owner = NS(window=ReactiveWindowV1.resolve(8, 3, 6), chronology=object(),
        funding_path=funding,
        emit_context_events=False, retain_event_ledger=False, event_count=0)

    def walker(stub, bar):
        assert bar == 4
        assert stub.funding_path is funding
        stub.funding_path[stub.window.local(bar)] += 0.125
        native_event._NativeEventReactiveSession._chronology_account_event(
            stub, bar, "funding_settlement", {"amount": 0.125})
        if fail:
            raise original

    monkeypatch.setattr(native_event, "process_chronological_bar", walker)
    if fail:
        with pytest.raises(RuntimeError) as caught:
            native_event._NativeEventReactiveSession._process_single_bar(owner, 4)
        assert caught.value is original
    else:
        native_event._NativeEventReactiveSession._process_single_bar(owner, 4)
    assert owner.funding_path is funding
    np.testing.assert_array_equal(funding, [0.0, 0.125, 0.0])
    assert owner.event_count == 1


def test_shared_chronological_funding_uses_local_buffer_not_absolute_source_bar(monkeypatch):
    from quantbt.backends import native_event_chronological as shared
    idx = pd.date_range("2026-01-01", periods=8, freq="h", tz="UTC")
    prices = np.full((8, 1), 100.0)
    records = []
    match_calls = []

    def match_orders(bar, *, replacements=()):
        match_calls.append((bar, tuple(replacements)))

    owner = NS(window=ReactiveWindowV1.resolve(8, 3, 6), idx=idx,
        liquidated=False, chronology=NS(opening_ns=tuple(idx.asi8 - 1), path="OHLC", fill_capacity=None),
        _chronology_policy_fingerprint="test", opens_arr=prices,
        market_arrays=NS(highs=prices, lows=prices, closes=prices,
            funding=np.full((8, 1), 0.001), is_funding_bar=np.ones(8, dtype=bool)),
        current_pos=np.array([2.0]), contract_sizes=np.ones(1), _chronology_prices=prices[4],
        constraints=NS(qty_step=np.zeros(1)),
        equity=1000.0, _equity_residual=0.0, total_funding=0.0, funding_path=np.zeros(3), use_funding=True,
        scheduled={}, _match_orders=match_orders, _compact_pending=lambda: None,
        _record_bar=lambda bar: None, _chronology_account_event=lambda *row: records.append(row))
    monkeypatch.setattr(shared, "_mark", lambda *args: None)
    monkeypatch.setattr(shared, "_expire", lambda *args: None)
    monkeypatch.setattr(shared, "_walk_segment", lambda *args, **kwargs: None)
    monkeypatch.setattr(shared, "check_risk", lambda *args: False)
    shared.process_bar(owner, 4)
    np.testing.assert_array_equal(owner.funding_path, [0.0, 0.2, 0.0])
    assert owner.equity == 999.8 and owner.total_funding == 0.2
    assert records[0][0:2] == (4, "funding_settlement")
    assert match_calls == [(4, ()), (4, ())]


def test_stub_chronological_opening_observation_does_not_invoke_walker(monkeypatch):
    observed = []
    owner = NS(window=ReactiveWindowV1.resolve(8, 3, 4), chronology=object(),
        _record_bar=observed.append)

    def forbidden(*args):
        raise AssertionError("opening observation must not walk financial phases")

    monkeypatch.setattr(native_event, "process_chronological_bar", forbidden)
    native_event._NativeEventReactiveSession._process_single_bar(owner, 3)
    assert observed == [3]
