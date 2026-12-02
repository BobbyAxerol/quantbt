"""Q121-03 direct FFI ownership, staging and incomplete-run boundaries."""

from __future__ import annotations

import gc
import importlib.util
from pathlib import Path
import subprocess
import sys
from threading import Thread
import time

import numpy as np
import pytest


pytestmark = pytest.mark.skipif(
    importlib.util.find_spec("_quantbt_native") is None,
    reason="quantbt-native extension is not installed in this environment",
)

_START_NS = 1_700_000_000_000_000_000
_HOUR_NS = 3_600_000_000_000


def _runner(*, bars=6, candidates=None):
    import _quantbt_native as native

    prices = (100.0 + 10.0 * np.arange(bars)).reshape(bars, 1)
    prepared = native.FullPreparedMarketCore(
        _START_NS + _HOUR_NS * np.arange(bars, dtype=np.int64),
        prices.copy(), prices + 1.0, prices - 1.0, prices.copy(),
        np.full((bars, 1), 100.0), np.zeros((bars, 1)),
        np.zeros(bars, dtype=np.bool_),
    )
    cls = (native.ReactiveNumericRunnerCore if candidates is None
           else native.ReactiveCandidateBatchRunnerCore)
    kwargs = {} if candidates is None else {"candidate_count": candidates}
    runner = cls.from_prepared(
        prepared=prepared,
        contract_sizes=np.array([1.0]), leverages=np.array([5.0]),
        fee_rates=np.array([0.001]), qty_step=np.array([0.25]),
        min_qty=np.array([0.5]), min_notional=np.array([0.0]),
        initial_capital=1000.0, maintenance_ratio=0.005,
        slippage_rate=0.0, use_funding=False, market_mask=31, account_mask=31,
        positions_enabled=True, need_context_fills=True, need_context_events=True,
        need_context_active_orders=True, retain_fills=True, retain_events=True,
        command_initial_capacity=2, command_hard_limit=8, **kwargs,
    )
    runner.set_event_contract(3)
    return runner


class _Plan:
    def __init__(self, *, on_fill=False):
        self.on_fill = on_fill

    def as_native_wire(self):
        return (None, None, self.on_fill, False, False, False, (), (), (), ())


class _Plans:
    def __init__(self, candidate_ids, *, on_fill=False):
        self.candidate_ids = candidate_ids
        self.on_fill = on_fill

    def as_native_wire(self):
        return tuple((int(candidate), _Plan(on_fill=self.on_fill).as_native_wire())
                     for candidate in self.candidate_ids)


class _Idle:
    def on_bar_close(self, context, out):
        pass

    def on_wake(self, context, out):
        return _Plan()

    def on_wake_batch(self, context, out):
        return _Plans(context.candidate_ids)


def _assert_immutable(array):
    assert not array.flags.writeable
    assert not array.flags.owndata
    assert memoryview(array).readonly
    for view in (array, array.view(), np.asarray(memoryview(array))):
        with pytest.raises(ValueError):
            view.setflags(write=True)
        if view.size:
            with pytest.raises(ValueError):
                view.flat[0] = 99


@pytest.mark.parametrize("gil_policy", ["held_for_session", "release_between_callbacks"])
def test_q12103_escaped_batch_arrays_are_owned_immutable_across_reset_and_drop(gil_policy):
    retained = []
    contexts = []

    class Capture:
        def on_wake_batch(self, context, out):
            contexts.append(context)
            arrays = [getattr(context, name) for name in (
                "candidate_ids", "equity", "positions_flat", "fill_counts",
                "event_counts", "wake_reason_masks",
            )]
            retained.extend((array, array.copy()) for array in arrays)
            for candidate in context.candidate_ids:
                if context.bar_index == 0:
                    out.writer(int(candidate)).market(0, 1, float(candidate + 1))
            return _Plans(context.candidate_ids, on_fill=True)

    runner = _runner(candidates=2)
    payload = runner.run(Capture(), gil_policy).consume()
    assert [row["fill_count"] for row in payload["candidate_outputs"]] == [1, 1]
    np.testing.assert_array_equal(retained[2][0], [0.0, 0.0])
    np.testing.assert_array_equal(retained[8][0], [1.0, 2.0])
    runner.reset()
    runner.run(_Idle(), gil_policy)
    del runner
    gc.collect()
    for array, expected in retained:
        np.testing.assert_array_equal(array, expected)
        _assert_immutable(array)
    with pytest.raises(RuntimeError, match="ephemeral"):
        _ = contexts[0].equity


def test_q12103_callback_raise_discards_only_unsubmitted_rows_and_preserves_fills():
    class CallbackError(RuntimeError):
        pass

    sentinel = CallbackError("after a committed fill")

    class Fails:
        calls = 0
        writer = None
        context = None

        def on_bar_close(self, context, out):
            self.calls += 1
            self.writer, self.context = out, context
            assert out.length == 0
            if context.bar_index == 0:
                out.market(0, 1, 1.0)
                out.limit(0, 1, 1.0, 50.0)
            if context.bar_index == 2:
                out.market(0, 1, 2.0)
                raise sentinel

    runner, strategy = _runner(), Fails()
    with pytest.raises(CallbackError) as caught:
        runner.run(strategy)
    assert caught.value is sentinel
    status = caught.value.quantbt_session_diagnostics
    assert status["committed_bar"] == 2
    assert status["committed_timestamp_ns"] == _START_NS + 2 * _HOUR_NS
    assert status["next_bar"] == 3
    assert status["equity"] == pytest.approx(1009.89)
    np.testing.assert_array_equal(status["positions"], [1.0])
    assert status["pending_orders"] == 1
    assert status["poisoned"] and not status["run_completed"]
    assert status["last_failure_kind"] == "callback"
    assert status["last_callback_staged_rows_discarded"] == 1
    assert status["scheduled_command_rows"] == 0
    assert strategy.writer.length == 0
    with pytest.raises(RuntimeError, match="active strategy callback"):
        strategy.writer.market(0, 1, 1.0)
    with pytest.raises(RuntimeError, match="ephemeral"):
        strategy.context.position_qty(0)
    with pytest.raises(RuntimeError, match="reset"):
        runner.run(strategy)
    assert strategy.calls == 3
    runner.reset()
    reused = runner.run(_Idle()).consume()
    fresh = _runner().run(_Idle()).consume()
    for key in ("equity", "positions", "fees", "fill_order_id", "terminal_active_order_id"):
        np.testing.assert_array_equal(reused[key], fresh[key])
    np.testing.assert_array_equal(status["positions"], [1.0])
    _assert_immutable(status["positions"])


@pytest.mark.parametrize("method", ["run_sparse", "run_block"])
def test_q12103_sparse_and_block_callback_raise_discard_rows(method):
    class Fails:
        writer = None

        def fail(self, out):
            self.writer = out
            out.market(0, 1, 1.0)
            raise RuntimeError("discard this callback")

        def on_wake(self, context, out):
            self.fail(out)

        def next_block(self, context, start_bar, max_stop_bar, out):
            self.fail(out)

    runner, strategy = _runner(), Fails()
    with pytest.raises(RuntimeError, match="discard this callback"):
        getattr(runner, method)(strategy)
    status = runner.session_diagnostics()
    assert status["committed_bar"] == 0
    assert status["poisoned"] and status["last_callback_state_dirty"]
    assert status["last_callback_staged_rows_discarded"] == 1
    assert strategy.writer.length == status["scheduled_command_rows"] == 0


def test_q12103_quantity_business_rejection_is_not_batch_atomicity():
    class Mixed:
        def on_bar_close(self, context, out):
            if context.bar_index == 0:
                out.market(0, 1, 0.1)
                out.market(0, 1, 1.0)

    runner = _runner()
    payload = runner.run(Mixed()).consume()
    assert payload["command_rows_dropped"] == 1
    np.testing.assert_array_equal(payload["command_accepted"], [False, True])
    assert payload["fill_count"] == 1
    assert payload["total_fee"] == pytest.approx(0.11)
    assert payload["final_equity"] == pytest.approx(1039.89)
    assert not runner.poisoned and runner.session_diagnostics()["run_completed"]


@pytest.mark.parametrize("failure", ["return", "timing"])
def test_q12103_writer_envelope_failure_discards_the_whole_unsubmitted_batch(failure):
    class Invalid:
        writer = None

        def on_bar_close(self, context, out):
            self.writer = out
            out.market(0, 1, 1.0)
            if failure == "return":
                return "not-none"
            out.market(0, 1, 1.0, effective_bar=0)

    runner, strategy = _runner(), Invalid()
    with pytest.raises((TypeError, ValueError)):
        runner.run(strategy)
    status = runner.session_diagnostics()
    assert status["scheduled_command_rows"] == 0
    assert status["pending_orders"] == 0
    assert status["committed_bar"] == 0
    assert status["last_callback_staged_rows_discarded"] == (1 if failure == "return" else 2)
    assert strategy.writer.length == 0


@pytest.mark.parametrize("failure", ["raise", "duplicate", "late_lookup"])
def test_q12103_global_batch_failure_cannot_submit_an_earlier_writer(failure):
    writers = []

    class LateKey:
        def __hash__(self):
            return hash(1)

        def __eq__(self, other):
            raise RuntimeError("late payload lookup failure")

    class Legacy:
        def as_native_payload(self):
            wire = _Plan().as_native_wire()
            keys = ("next_bar", "next_timestamp_ns", "on_fill", "on_order_event",
                    "on_liquidation", "on_funding", "price_crosses", "position_thresholds",
                    "equity_thresholds", "margin_thresholds")
            plan = dict(zip(keys, wire), schema="quantbt-wake-plan-v1")
            return {0: plan, LateKey(): plan}

    class Fails:
        def on_wake_batch(self, context, out):
            for candidate in context.candidate_ids:
                writer = out.writer(int(candidate))
                writer.market(0, 1, 1.0)
                writers.append(writer)
            if failure == "raise":
                raise RuntimeError("batch callback failure")
            if failure == "duplicate":
                return _Plans([0, 1, 1])
            return Legacy()

    runner = _runner(candidates=2)
    with pytest.raises((RuntimeError, ValueError)) as caught:
        runner.run(Fails())
    assert runner.poisoned
    for status in caught.value.quantbt_session_diagnostics:
        assert status["committed_bar"] == 0
        assert status["scheduled_command_rows"] == 0
        assert status["pending_orders"] == 0
        assert status["last_callback_staged_rows_discarded"] == 1
        assert status["poisoned"] and not status["run_completed"]
    assert [writer.length for writer in writers] == [0, 0]
    runner.reset()
    payload = runner.run(_Idle()).consume()
    assert [row["fill_count"] for row in payload["candidate_outputs"]] == [0, 0]


def test_q12103_invalid_candidate_envelope_is_declared_local_rejection():
    class Mixed:
        def on_wake_batch(self, context, out):
            for candidate in context.candidate_ids:
                writer = out.writer(int(candidate))
                writer.market(0, 1, 1.0, effective_bar=0 if candidate == 1 else None)
            return _Plans(context.candidate_ids)

    runner = _runner(candidates=2)
    payload = runner.run(Mixed()).consume()
    np.testing.assert_array_equal(payload["candidate_error_codes"], [0, 2])
    assert [row["fill_count"] for row in payload["candidate_outputs"]] == [1, 0]
    assert not runner.poisoned
    good, rejected = runner.session_diagnostics()
    assert good["run_completed"] and not good["poisoned"]
    assert rejected["poisoned"] and rejected["last_callback_staged_rows_discarded"] == 1
    assert rejected["scheduled_command_rows"] == 0


def test_q12103_cancel_after_committed_fill_preserves_finances_and_requires_reset():
    runner = _runner()
    token = runner.cancellation_token()

    class Cancel:
        def on_bar_close(self, context, out):
            if context.bar_index == 0:
                out.market(0, 1, 1.0)
            if context.bar_index == 2:
                token.cancel()

    with pytest.raises(RuntimeError, match="canceled at a certified bar boundary") as caught:
        runner.run(Cancel(), "release_between_callbacks")
    status = caught.value.quantbt_session_diagnostics
    assert status["committed_bar"] == 2 and status["next_bar"] == 3
    assert status["equity"] == pytest.approx(1009.89)
    np.testing.assert_array_equal(status["positions"], [1.0])
    assert status["last_failure_kind"] == "canceled"
    assert status["poisoned"] and not status["run_completed"]
    token.clear()
    with pytest.raises(RuntimeError, match="reset"):
        runner.run(_Idle())


@pytest.mark.parametrize("method", ["run", "run_sparse", "run_block"])
def test_q12103_final_callback_cancellation_cannot_publish_success(method):
    runner = _runner(bars=1)
    token = runner.cancellation_token()

    class LastCallback(_Idle):
        def finalize(self, context, out):
            token.cancel()

    with pytest.raises(RuntimeError, match="canceled"):
        getattr(runner, method)(LastCallback())
    status = runner.session_diagnostics()
    assert status["committed_bar"] == 0
    assert not status["run_completed"] and status["poisoned"]


@pytest.mark.parametrize("candidates", [None, 2])
def test_q12103_reset_rotates_tokens_and_escaped_tokens_cannot_cancel_reuse(candidates):
    runner = _runner(candidates=candidates)
    old_tokens = ([runner.cancellation_token()] if candidates is None
                  else runner.cancellation_tokens())
    runner.reset()
    for token in old_tokens:
        token.cancel()
    new_tokens = ([runner.cancellation_token()] if candidates is None
                  else runner.cancellation_tokens())
    assert all(token.canceled for token in old_tokens)
    assert not any(token.canceled for token in new_tokens)
    runner.run(_Idle())
    runner.reset()
    runner.request_cancel()
    for token in old_tokens + new_tokens:
        token.clear()
    with pytest.raises(RuntimeError, match="canceled"):
        runner.run(_Idle())


def test_q12103_pre_cancel_nonzero_window_has_no_phantom_committed_prefix():
    runner = _runner()
    runner.request_cancel()
    with pytest.raises(RuntimeError, match="canceled"):
        runner.run_window(_Idle(), start_bar=3)
    status = runner.session_diagnostics()
    assert status["committed_bar"] is None
    assert status["committed_timestamp_ns"] is None
    assert status["next_bar"] == 3
    assert status["equity"] == 1000.0
    assert not status["last_callback_state_dirty"]


def test_q12103_capacity_release_does_not_erase_scheduled_obligations():
    runner = _runner()
    token = runner.cancellation_token()

    class Block:
        def next_block(self, context, start_bar, max_stop_bar, out):
            out.market(0, 1, 1.0, effective_bar=start_bar)
            out.limit(0, 1, 1.0, 50.0, effective_bar=max_stop_bar - 1)
            token.cancel()

            class Plan:
                def as_native_payload(self):
                    return dict(schema="quantbt-block-plan-v1", stop_bar=max_stop_bar,
                                invalidate_on_fill=False, invalidate_on_reject=False,
                                invalidate_on_margin_change=False)

            return Plan()

    with pytest.raises(RuntimeError, match="canceled"):
        runner.run_block(Block())
    assert runner.session_diagnostics()["scheduled_command_rows"] == 2
    runner.release_excess_capacity(0)
    assert runner.session_diagnostics()["scheduled_command_rows"] == 2
    runner.reset()
    assert runner.session_diagnostics()["scheduled_command_rows"] == 0


def test_q12103_deadline_after_last_callback_is_incomplete():
    runner = _runner(bars=1)
    runner.set_deadline_ms(100)

    class Slow(_Idle):
        finalized = False

        def finalize(self, context, out):
            self.finalized = True
            time.sleep(0.12)

    strategy = Slow()
    with pytest.raises(RuntimeError, match="deadline"):
        runner.run(strategy)
    assert strategy.finalized
    status = runner.session_diagnostics()
    assert status["last_failure_kind"] == "deadline"
    assert status["poisoned"] and not status["run_completed"]


def _bounded_callback_thread_check():
    for gil_policy in ("held_for_session", "release_between_callbacks"):
        for _ in range(4):
            runner = _runner()
            token = runner.cancellation_token()
            failures = []

            class Callback:
                def on_wake(self, context, out):
                    def worker():
                        try:
                            assert context.close(0) == 100.0
                            with pytest.raises(RuntimeError, match="borrow"):
                                runner.reset()
                            token.cancel()
                        except BaseException as error:
                            failures.append(error)

                    thread = Thread(target=worker, daemon=True)
                    thread.start()
                    thread.join(timeout=1.0)
                    assert not thread.is_alive(), "callback worker blocked on runner/GIL"
                    assert not failures, failures
                    return _Plan()

            with pytest.raises(RuntimeError, match="canceled"):
                runner.run_sparse(Callback(), gil_policy)
            assert runner.session_diagnostics()["committed_bar"] == 0


def test_q12103_callback_thread_reentry_and_cancellation_are_process_bounded():
    completed = subprocess.run(
        [sys.executable, str(Path(__file__).resolve()), "--ffi-thread-check"],
        capture_output=True, text=True, timeout=20, check=False,
    )
    assert completed.returncode == 0, completed.stdout + completed.stderr


if __name__ == "__main__" and sys.argv[1:] == ["--ffi-thread-check"]:
    _bounded_callback_thread_check()


def test_q12103_business_rejection_then_later_callback_fault_preserves_fill():
    class CallbackError(RuntimeError):
        pass

    sentinel = CallbackError("fault after the accepted sibling filled")

    class Mixed:
        def __init__(self, failure=None):
            self.failure = failure
            self.prefix = []

        def on_bar_close(self, context, out):
            bar = context.bar_index
            if bar <= 2:
                fills = tuple((context.fill_qty(index), context.fill_price(index), context.fill_fee(index))
                              for index in range(context.new_fill_count))
                self.prefix.append((bar, context.position_qty(0), fills))
            if bar == 0:
                out.market(0, 1, 0.1)
                out.market(0, 1, 1.0)
            if bar == 2 and self.failure is not None:
                out.market(0, 1, 2.0)
                raise self.failure

    runner = _runner()
    normal = Mixed()
    payload = runner.run(normal).consume()
    np.testing.assert_array_equal(payload["command_accepted"], [False, True])
    assert payload["command_rows_dropped"] == payload["fill_count"] == 1
    assert payload["total_fee"] == pytest.approx(0.11)
    assert payload["final_equity"] == pytest.approx(1039.89)
    assert runner.session_diagnostics()["run_completed"]

    runner.reset()
    fault = Mixed(sentinel)
    with pytest.raises(CallbackError) as caught:
        runner.run(fault)
    assert caught.value is sentinel
    assert fault.prefix == normal.prefix
    assert [(bar, position) for bar, position, _ in normal.prefix] == [(0, 0.0), (1, 1.0), (2, 1.0)]
    fills = [fill for _, _, rows in normal.prefix for fill in rows]
    assert fills == [pytest.approx((1.0, 110.0, 0.11))]

    status = caught.value.quantbt_session_diagnostics
    assert status["last_failure_kind"] == "callback"
    assert status["poisoned"] and not status["run_completed"]
    assert status["committed_bar"] == 2 and status["next_bar"] == 3
    assert status["committed_timestamp_ns"] == _START_NS + 2 * _HOUR_NS
    np.testing.assert_array_equal(status["positions"], [1.0])
    assert status["equity"] == pytest.approx(1009.89)
    assert status["pending_orders"] == status["scheduled_command_rows"] == 0
    assert status["last_callback_staged_rows_discarded"] == 1
