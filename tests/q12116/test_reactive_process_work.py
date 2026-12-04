"""Injected IPC/pool source witnesses; no fork, native, account or optimizer."""
from __future__ import annotations

from copy import deepcopy
import os
from types import SimpleNamespace as NS

import pytest

from .test_reactive_native_work import F1, F2, cold, fixture, adapter


def packet(cold, *, failed=False):
    owner, capture, _, _ = fixture(cold, failure=LookupError("original") if failed else None)
    try:
        cold.bridge.consume_reactive_output(owner, "run", work_capture=capture)
    except LookupError:
        pass
    return cold.process.process_work_packet(capture.binding, capture.metadata(), session_id="session",
                                           generation=2, request_id=3)


@pytest.mark.parametrize("failed", [False, True])
def test_transport_detached_and_original_failure(cold, failed):
    value = packet(cold, failed=failed)
    binding = cold.codec.ReactiveWorkBindingV1((F1,))
    result = cold.process.validate_process_work(value, binding, session_id="session", generation=2,
        request_id=3, worker_pid=os.getpid())
    assert result["capture"]["execution_crossings"] == 1
    assert result["capture"]["execution_outcome"] == ("FAILED" if failed else "COMPLETE")
    assert result["capture"]["six_counter_complete"] is False
    value["capture"]["native_work"]["physical"]["commands"] = 999
    assert result["capture"]["native_work"]["physical"]["commands"] == 2


@pytest.mark.parametrize("change", [
    lambda p: p.update(session_id="foreign"), lambda p: p.update(generation=True),
    lambda p: p.update(request_id=4), lambda p: p.update(worker_pid=-1),
    lambda p: p.update(extra=1), lambda p: p["binding"].update(request_fingerprints=[F2]),
    lambda p: p["capture"].update(producer_pid=-1),
    lambda p: p["capture"].update(six_counter_complete=True),
    lambda p: p["capture"].update(execution_crossings=False),
    lambda p: p["capture"].update(native_work=None),
])
def test_process_rejects_stale_foreign_or_invented_packet(cold, change):
    value = packet(cold)
    change(value)
    with pytest.raises(ValueError):
        cold.process.validate_process_work(value, cold.codec.ReactiveWorkBindingV1((F1,)),
            session_id="session", generation=2, request_id=3, worker_pid=os.getpid())


def pool_fixture(cold, *, fail=None):
    owner, _, events, _ = fixture(cold, failure=fail)
    runner = adapter(cold, owner)
    runner.reset = lambda: events.append("reset")
    runner.poisoned = False
    requirements = NS(context_mode="numeric")
    strategy_adapter = NS(build_strategy=lambda **kw: NS())
    prepared = NS(prepare_reactive_scalar_score=lambda *a, **kw: (runner, requirements))
    pool = cold.workers.ReactiveScalarSessionPoolV1(adapter=strategy_adapter, prepared_runner=prepared, trading_days=365)
    marker = NS(params={"p": 1}, task=NS(start_bar=0, end_bar=6))
    return pool, marker, strategy_adapter, prepared, events


@pytest.mark.parametrize("requested", [False, True])
def test_scalar_pool_opt_in_keeps_score_and_logical_counts(cold, requested):
    pool, marker, _, _, events = pool_fixture(cold)
    binding = cold.codec.ReactiveWorkBindingV1((F1,))
    row, fingerprint = pool.score(marker, **({"physical_work": binding} if requested else {}))
    assert row == dict(sharpe=1.5, turnover=2, trade_count=2, mean_return=.03,
                       volatility=0, max_drawdown_pct=.5, profit_factor=2)
    assert fingerprint is None and pool.metadata()["python_callback_calls"] == 6
    assert (pool.physical_work_snapshot() is not None) == requested
    if requested:
        assert events[0] == "reset" and events[1][0] == "begin"
    else:
        assert not any(isinstance(e, tuple) and e[0] == "begin" for e in events)


def test_pool_retains_execution_before_score_adaptation_failure(cold, monkeypatch):
    pool, marker, _, _, _ = pool_fixture(cold)
    original = ArithmeticError("cold score adaptation")

    def fail(_):
        raise original

    monkeypatch.setattr(cold.workers, "_score_row_from_scalar_payload", fail)
    with pytest.raises(ArithmeticError) as caught:
        pool.score(marker, physical_work=cold.codec.ReactiveWorkBindingV1((F1,)))
    assert caught.value is original
    assert pool.physical_work_snapshot()["native_work"]["status"] == "COMPLETE"


def test_pool_retains_native_failure_prefix(cold):
    original = LookupError("original")
    pool, marker, _, _, _ = pool_fixture(cold, fail=original)
    with pytest.raises(LookupError) as caught:
        pool.score(marker, physical_work=cold.codec.ReactiveWorkBindingV1((F1,)))
    assert caught.value is original
    assert pool.physical_work_snapshot()["native_work"]["status"] == "FAILED"


@pytest.mark.parametrize("failed", [False, True])
def test_exact_child_loop_sends_opt_in_sidecar_before_teardown(cold, failed, monkeypatch):
    _, marker, strategy_adapter, prepared, _ = pool_fixture(cold, fail=LookupError("original") if failed else None)
    binding = cold.codec.ReactiveWorkBindingV1((F1,))
    requests = iter([dict(kind="score", request_id=3, marker=marker, physical_work=binding.to_payload()), None])
    responses = []
    monkeypatch.setattr(cold.workers, "_memory_snapshot", lambda _: {})
    cold.workers._fork_score_worker_main(strategy_adapter, prepared, NS(recv=lambda: next(requests)),
        NS(send=lambda value: responses.append(deepcopy(value))), trading_days=365, max_wall_time_ms=None,
        environment={}, generation=2, session_id="session")
    response = responses[0]
    assert response["kind"] == ("error" if failed else "score")
    result = cold.process.validate_process_work(response["physical_work"], binding,
        session_id="session", generation=2, request_id=3, worker_pid=os.getpid())
    assert result["capture"]["execution_crossings"] == 1
    assert result["capture"]["execution_outcome"] == ("FAILED" if failed else "COMPLETE")


def parent_fixture(cold, response, *, requested=True):
    cls = cold.workers.ForkReactiveWfoWorkerV1
    parent = cls.__new__(cls)
    sent, discarded = [], []
    parent._start = lambda: None
    parent._metric_executor = None
    parent._next_request_id = 3
    parent._identity = NS(session_id="session", generation=2)
    parent._process = NS(pid=os.getpid(), is_alive=lambda: True)
    parent._request_connection = NS(send=lambda value: sent.append(deepcopy(value)))
    parent._response_connection = NS(poll=lambda timeout: True, recv=lambda: deepcopy(response))
    parent._discard = lambda **kw: discarded.append(kw)
    parent._task_count = parent._poison_recoveries = 0
    return parent, sent, discarded


@pytest.mark.parametrize("failed,malformed", [(False, False), (True, False), (True, True), (False, True)])
def test_exact_parent_validates_before_adaptation_and_keeps_error(cold, failed, malformed):
    binding = cold.codec.ReactiveWorkBindingV1((F1,))
    response = dict(kind="error" if failed else "score", request_id=3, generation=2,
        row={"sharpe": 1.5}, physical_work=packet(cold, failed=failed), error_type="LookupError", message="original")
    if malformed:
        response["physical_work"]["worker_pid"] = -1
    parent, sent, discarded = parent_fixture(cold, response)
    if failed:
        with pytest.raises(cold.workers.ReactiveWfoWorkerError, match="LookupError: original"):
            parent.score(NS(), canceled=lambda: False, physical_work=binding)
        assert discarded
    elif malformed:
        with pytest.raises(ValueError, match="worker_pid"):
            parent.score(NS(), canceled=lambda: False, physical_work=binding)
        assert discarded
    else:
        assert parent.score(NS(), canceled=lambda: False, physical_work=binding) == {"sharpe": 1.5}
    assert sent[0]["physical_work"] == binding.to_payload()
    custody = parent.physical_work_transport_snapshot()
    assert custody["response"] == {key: response[key] for key in ("kind", "request_id", "generation", "physical_work")}
    assert (custody["validation_error_type"] is not None) == malformed
    assert (parent.physical_work_snapshot() is None) == malformed


def test_off_process_payload_shape_is_unchanged(cold):
    parent, sent, _ = parent_fixture(cold, dict(kind="score", request_id=3, generation=2, row={"sharpe": 2.0}))
    assert parent.score(NS(), canceled=lambda: False) == {"sharpe": 2.0}
    assert "physical_work" not in sent[0] and parent.physical_work_snapshot() is None
    assert cold.workers._worker_work_sidecar({}, NS(), None, 0) == {}


def test_unsupported_metric_executor_rejected_before_start(cold):
    parent, sent, _ = parent_fixture(cold, {})
    parent._metric_executor = object()
    parent._start = lambda: pytest.fail("must reject before worker creation")
    with pytest.raises(cold.workers.ReactiveWfoWorkerError, match="metric-witness"):
        parent.score(NS(), canceled=lambda: False, physical_work=cold.codec.ReactiveWorkBindingV1((F1,)))
    assert sent == []


@pytest.mark.parametrize("failed,hostile_work", [(False, False), (True, False), (False, True), (True, True)])
def test_custody_never_copies_user_objects_or_masks_remote_error(cold, failed, hostile_work):
    calls = []

    class Hostile:
        def __deepcopy__(self, memo):
            calls.append("deepcopy")
            raise ArithmeticError("must not touch user copy protocol")

    response = dict(kind="error" if failed else "score", request_id=3, generation=2,
        row={"sharpe": 1.5}, physical_work=packet(cold, failed=failed), error_type="LookupError", message="original",
        state_fingerprint=Hostile(), error_code=Hostile())
    if hostile_work:
        response["physical_work"]["unrecognized"] = Hostile()
    parent, _, discarded = parent_fixture(cold, response)
    parent._response_connection.recv = lambda: response
    binding = cold.codec.ReactiveWorkBindingV1((F1,))
    if failed:
        with pytest.raises(cold.workers.ReactiveWfoWorkerError, match="LookupError: original"):
            parent.score(NS(), canceled=lambda: False, physical_work=binding)
    elif hostile_work:
        with pytest.raises(ValueError, match="exact JSON scalars"):
            parent.score(NS(), canceled=lambda: False, physical_work=binding)
    else:
        assert parent.score(NS(), canceled=lambda: False, physical_work=binding) == {"sharpe": 1.5}
    assert not calls
    assert parent._last_physical_work_owner is response["physical_work"]
    assert (parent.physical_work_transport_snapshot()["validation_error_type"] is not None) == hostile_work
    assert bool(discarded) == (failed or hostile_work)
