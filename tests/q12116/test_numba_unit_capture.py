"""Literal raw progress and delegates only; no JIT/account/kernel execution."""
from dataclasses import FrozenInstanceError
from threading import Thread
from types import SimpleNamespace

import numpy as np
import pytest

from quantbt.core import numba_units_work as w
from quantbt.optimization import numba_unit_capture as capture
from quantbt.optimization.work_capture import capture_actual_work, CaptureCapacityError
from quantbt.optimization.work_lineage import task_scope
from quantbt.backends.numba_unit_observation import observe_numba_units_backend, activate_numba_unit


def scope(**options):
    return capture_actual_work(run_id="cold-numba", producer_revision="d"*64, lineage=True, numba_units=True, **options)


def inputs():
    return dict(n_bars=3, n_syms=1, highs=np.full((3, 1), 101.), lows=np.full((3, 1), 99.),
        closes=np.full((3, 1), 100.), target_units=np.zeros((3, 1)), funding_rates=np.zeros((3, 1)),
        is_funding_bar=np.zeros(3, dtype=bool), init_capital=20000., leverages=np.array([3.]),
        maint_ratio=.005, fee_rates=np.array([.0004]), contract_sizes=np.array([1.]), slippage=0.,
        use_funding=True, min_qtys=np.array([0.]), min_notionals=np.array([0.]), tradable=None, attribution=None)


def configure(unit):
    unit.configure(timestamps_ns=np.array([0, 1, 2], dtype="int64"), symbols=("BTC",),
        qty_step=np.array([0.]), output_kind="full_result", trading_days=None, retain_attribution=False, base_currency="USD")


def ready(buffer, *, commands=2, fills=2):
    for slot in (w.WORK_ENTERED, w.WORK_STARTED, w.WORK_OPENING_ENTERED, w.WORK_OPENING_COMPLETED, w.WORK_RETURNED):
        buffer[slot] = 1
    buffer[w.WORK_EXECUTABLE_ENTERED] = buffer[w.WORK_EXECUTABLE_COMPLETED] = 2
    buffer[w.WORK_LAST_ENTERED_BAR_PLUS_ONE] = buffer[w.WORK_LAST_COMPLETED_BAR_PLUS_ONE] = 3
    buffer[w.WORK_STAGE] = w.STAGE_RETURNED
    buffer[w.WORK_SUBMITTED_COMMANDS], buffer[w.WORK_COMMITTED_FILLS] = commands, fills


@observe_numba_units_backend
def literal_backend(delegate, *, adapter_error=None, preparation_error=None):
    unit = activate_numba_unit()
    if preparation_error is not None: raise preparation_error
    if unit is not None: configure(unit)
    kernel = delegate if unit is None else unit.kernel(delegate)
    result = kernel(**inputs())
    if adapter_error is not None: raise adapter_error
    return result


def test_original_delegate_once_and_detached_closed_owner_without_fake_native():
    calls, returned = [], object()
    def delegate(**kwargs):
        calls.append(kwargs)
        ready(kwargs["work"])
        return returned
    with scope() as owner:
        with task_scope("candidate_is"):
            assert literal_backend(delegate) is returned
    row, = owner.numba_unit_snapshot().records
    assert row.dispatches == 1 and row.dispatch_outcome == "COMPLETE" and row.closed
    assert row.task_ids == (1,) and len(row.request_sha256) == 64 and len(calls) == 1
    assert row.owner.value(w.WORK_COMMITTED_FILLS) == row.owner.value(w.WORK_SUBMITTED_COMMANDS) == 2
    assert row.raw_owner_words == row.owner.values and row.owner.scored_bars is None
    assert row.adapter_exception_type is row.preparation_exception_type is None
    with pytest.raises(FrozenInstanceError): row.dispatches = 0
    metadata = owner.numba_unit_snapshot().metadata(); metadata["records"][0]["dispatches"] = 99
    assert owner.numba_unit_snapshot().records[0].dispatches == 1
    assert owner.legacy_snapshot() is None


def test_disabled_capture_allocates_no_owner_buffer_or_digest(monkeypatch):
    import quantbt.optimization.numba_unit_identity as identity
    def forbidden(*args, **kwargs): raise AssertionError("disabled producer executed")
    monkeypatch.setattr(capture, "new_numba_units_work", forbidden)
    monkeypatch.setattr(identity, "numba_unit_request_digest", forbidden)
    seen = []
    def delegate(**kwargs): seen.append(kwargs); return 7
    assert literal_backend(delegate) == 7
    with capture_actual_work(run_id="disabled", producer_revision="d"*64, lineage=True, legacy=True) as owner:
        with task_scope("candidate_is"): assert literal_backend(delegate) == 7
    assert owner.numba_unit_snapshot() is None and owner.numba_unit_ledger_snapshot() is None
    assert len(seen) == 2 and all("work" not in item for item in seen)


@pytest.mark.parametrize("flag", [0, 1, None, np.bool_(True), "true"])
def test_exact_boolean_is_required_before_collector_creation(flag):
    with pytest.raises(TypeError, match="numba_units"):
        with capture_actual_work(run_id="bad-flag", producer_revision="d"*64, lineage=True, numba_units=flag):
            pytest.fail("bad flag entered")


def test_enabled_numba_requires_lineage_and_reserves_before_preparation():
    with pytest.raises(TypeError, match="lineage"):
        with capture_actual_work(run_id="missing", producer_revision="d"*64, numba_units=True): pytest.fail("no lineage")
    calls = []
    def delegate(**kwargs): calls.append(True); ready(kwargs["work"]); return 1
    with scope(maximum_records=1) as owner:
        # Standalone is retained unbound; the later ledger cannot certify it.
        assert literal_backend(delegate) == 1
        with pytest.raises(CaptureCapacityError): literal_backend(delegate)
    assert calls == [True] and len(owner.numba_unit_snapshot().records) == 1


def test_preparation_failure_retains_intent_without_dispatch_or_fabricated_hash():
    error, calls = ValueError("quantization failed"), []
    with scope() as owner:
        with pytest.raises(ValueError) as caught:
            with task_scope("candidate_is"):
                literal_backend(lambda **kwargs: calls.append(True), preparation_error=error)
    row, = owner.numba_unit_snapshot().records
    assert caught.value is error and calls == [] and row.closed and row.dispatches == 0
    assert row.request_sha256 is row.owner is None
    assert row.preparation_exception_type == "builtins.ValueError"


@pytest.mark.parametrize("error", [RuntimeError("dispatch failure"), KeyboardInterrupt("dispatch cancelled")])
def test_dispatch_error_preserves_terminal_raw_prefix_and_original_exception(error):
    def delegate(**kwargs):
        buffer = kwargs["work"]
        buffer[w.WORK_ENTERED] = buffer[w.WORK_STARTED] = 1
        buffer[w.WORK_OPENING_ENTERED] = buffer[w.WORK_OPENING_COMPLETED] = 1
        buffer[w.WORK_EXECUTABLE_ENTERED] = 1
        buffer[w.WORK_LAST_ENTERED_BAR_PLUS_ONE] = 2
        buffer[w.WORK_STAGE] = w.STAGE_EXECUTABLE
        raise error
    with scope() as owner:
        with pytest.raises(type(error)) as caught:
            with task_scope("candidate_is"): literal_backend(delegate)
    row, = owner.numba_unit_snapshot().records
    assert caught.value is error and row.closed and row.dispatches == 1
    assert row.dispatch_outcome == ("FAILED" if isinstance(error, Exception) else "CANCELLED")
    assert row.owner.value(w.WORK_EXECUTABLE_ENTERED) == 1 and row.owner.value(w.WORK_EXECUTABLE_COMPLETED) == 0


def test_adaptation_error_keeps_completed_owner_and_exact_original_return():
    returned, error = (np.array([1.]),), RuntimeError("pandas/report failed")
    def delegate(**kwargs): ready(kwargs["work"]); return returned
    with scope() as owner:
        with pytest.raises(RuntimeError) as caught:
            with task_scope("candidate_is"): literal_backend(delegate, adapter_error=error)
    row, = owner.numba_unit_snapshot().records
    assert caught.value is error and row.dispatch_outcome == "COMPLETE"
    assert row.adapter_exception_type == "builtins.RuntimeError" and row.owner.value(w.WORK_RETURNED) == 1
    assert error.quantbt_numba_unit_original_return is returned


def test_invalid_owner_is_retained_as_raw_words_without_certified_snapshot():
    def delegate(**kwargs):
        ready(kwargs["work"])
        kwargs["work"][w.WORK_RESERVED[0]] = 1
        return "original-return"
    with scope() as owner:
        with pytest.raises(ValueError):
            with task_scope("candidate_is"): literal_backend(delegate)
    row, = owner.numba_unit_snapshot().records
    assert row.closed and row.dispatch_outcome == "COMPLETE" and row.owner is None
    assert row.owner_error_type == "builtins.ValueError" and row.raw_owner_words[w.WORK_RESERVED[0]] == 1


def test_snapshot_failure_does_not_replace_dispatch_exception(monkeypatch):
    error = LookupError("original dispatch failure")
    def fail_freeze(buffer): raise TypeError("snapshot failed")
    monkeypatch.setattr(capture, "freeze_numba_units_work", fail_freeze)
    def delegate(**kwargs): ready(kwargs["work"]); raise error
    with scope() as owner:
        with pytest.raises(LookupError) as caught:
            with task_scope("candidate_is"): literal_backend(delegate)
    row, = owner.numba_unit_snapshot().records
    assert caught.value is error and row.owner is None and row.raw_owner_words is not None
    assert row.owner_error_type == "builtins.TypeError"
    assert any("telemetry finalize failed" in note for note in error.__notes__)


def test_stale_foreign_and_live_reads_cannot_dispatch_or_expose_buffer():
    errors, handles = [], []
    @observe_numba_units_backend
    def backend():
        unit = activate_numba_unit(); configure(unit); handles.append(unit)
        def other():
            try: unit.kernel(lambda **kwargs: 0)(**inputs())
            except BaseException as error: errors.append(error)
        thread = Thread(target=other); thread.start(); thread.join()
        def delegate(**kwargs):
            with pytest.raises(RuntimeError, match="live Numba"): owner.numba_unit_snapshot()
            ready(kwargs["work"])
            return 1
        result = unit.kernel(delegate)(**inputs())
        with pytest.raises(RuntimeError, match="once-only"): unit.kernel(delegate)(**inputs())
        return result
    with scope() as owner:
        with task_scope("candidate_is"): assert backend() == 1
    assert len(errors) == 1 and isinstance(errors[0], RuntimeError)
    with pytest.raises(RuntimeError): handles[0].kernel(lambda **kwargs: 0)
    assert handles[0]._work is handles[0]._configuration is handles[0]._return_owner is None


def test_buffer_allocation_failure_keeps_bound_digest_and_no_dispatch(monkeypatch):
    error, calls = MemoryError("probe allocation"), []
    monkeypatch.setattr(capture, "new_numba_units_work", lambda: (_ for _ in ()).throw(error))
    with scope() as owner:
        with pytest.raises(MemoryError) as caught:
            with task_scope("candidate_is"): literal_backend(lambda **kwargs: calls.append(True))
    row, = owner.numba_unit_snapshot().records
    assert caught.value is error and calls == [] and row.dispatches == 0
    assert row.request_sha256 is not None and row.preparation_exception_type == "builtins.MemoryError"


def test_owner_scope_rejects_pid_task_and_task_id_changes(monkeypatch):
    with scope() as owner:
        with task_scope("candidate_is"):
            unit = owner._numba_units.begin()
            pid = owner._pid; owner._pid = -1
            with pytest.raises(RuntimeError, match="PID/thread"): unit.row()
            owner._pid = pid
            with task_scope("candidate_is"), pytest.raises(RuntimeError, match="task context"): unit.row()
            unit.finish(ValueError("known preflight"))
    assert owner.numba_unit_snapshot().records[0].closed
