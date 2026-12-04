"""U09 current-capability conformance; source preparation is not a PASS receipt.

The parent must run serially after source freeze. Q121_FINAL164_ENTRY uses the
parent's sealed final164 probe/staging paths. Outside that grant, supply absolute
QUANTBT_U09_NATIVE_PACKAGE_ORIGIN / QUANTBT_U09_NATIVE_EXTENSION_ORIGIN and the
sealed QUANTBT_U09_NATIVE_EXTENSION_SHA256. Missing candidate pins fail, not skip.

Fixed roster: 14 pytest cases, one child, no retries of financial accounts.
Numeric: two 2-candidate owners, two resets, four batch runs; six single owners,
six incomplete runs, six rejected reuse calls and two rejected nested run calls.
Thus 18 run attempts, 10 entered runs / 14 candidate-or-single lane executions.
Financial: four direct from_financial_request calls, one parent public simulate,
one child public simulate. Direct intents use the parent's audit hook when active.

Supported partial: Python callback BaseException (including literal SIGINT) via
financial_order_adapter, with INCOMPLETE actual financial facts and no staged
commands. Native reentry errors attach financial partials; recorded-command
ingress rejection does not, but explicit financial_result() remains available.
Unavailable: native-advance SIGINT polling/deadline/cancellation-token contract,
financial GIL policy selection, legacy rewind/checkpoint, and numeric-runner
diagnostics on financial partials. No claim of signal-safe mid-native interruption
or a revocable financial Python context.submit() API is made. Old receipts and
the historical aggregate FAIL are not superseded by this module.
"""
from __future__ import annotations

import gc
import hashlib
import importlib
import importlib.util
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
from types import SimpleNamespace

import numpy as np
import pytest


ROOT = Path(__file__).resolve().parents[2]
GIL_POLICIES = ("held_for_session", "release_between_callbacks")
START_NS = 1_700_000_000_000_000_000
HOUR_NS = 3_600_000_000_000
MAX_DECISIONS = 32
PLANNED_NATIVE_CALLS = {
    "financial_direct_factories": 4,
    "financial_public_parent_simulates": 1,
    "financial_public_child_simulates": 1,
    "numeric_single_factories": 6,
    "numeric_batch_factories": 2,
    "numeric_run_attempts": 18,
    "numeric_entered_runs": 10,
    "numeric_lane_executions": 14,
    "interrupt_children": 1,
}


def _sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _verify_candidate(expected=None):
    """Check pre-import pins, then actual loaded module origins, without accounts."""
    assert "PYTEST_XDIST_WORKER" not in os.environ, "U09 requires serial execution"
    if os.environ.get("Q121_FINAL164_ENTRY"):
        from tools.q121_runtime.final164 import control
        probe = json.loads(control.IDENTITY.read_text())
        assert probe["status"] == "PASS_ZERO_ACCOUNT_LOADED_ORIGIN"
        assert probe["extension_sha256"] == control.EXTENSION_SHA
        assert Path(probe["extension"]).resolve().is_relative_to(control.TARGET)
        pins = dict(
            PACKAGE_ORIGIN=str(control.TARGET / "_quantbt_native/__init__.py"),
            EXTENSION_ORIGIN=str(Path(probe["extension"]).resolve()),
            EXTENSION_SHA256=control.EXTENSION_SHA,
        )
    else:
        pins = {}
        for key in ("PACKAGE_ORIGIN", "EXTENSION_ORIGIN", "EXTENSION_SHA256"):
            name = "QUANTBT_U09_NATIVE_" + key
            assert os.environ.get(name), "parent must seal " + name
            pins[key] = os.environ[name]
    package = Path(pins["PACKAGE_ORIGIN"])
    extension = Path(pins["EXTENSION_ORIGIN"])
    for path in (package, extension):
        assert path.is_absolute() and path.is_file() and not path.is_symlink()
        assert str(path.resolve()) == str(path), "candidate origin must be canonical"
    assert package.name == "__init__.py" and extension.parent == package.parent
    assert _sha256(extension) == pins["EXTENSION_SHA256"]
    core = ROOT / "src/quantbt/__init__.py"
    spec = importlib.util.find_spec("quantbt")
    assert spec is not None and Path(spec.origin).resolve() == core
    spec = importlib.util.find_spec("_quantbt_native")
    assert spec is not None and Path(spec.origin).resolve() == package
    identity = dict(
        core_origin=str(core), core_sha256=_sha256(core),
        package_origin=str(package), package_sha256=_sha256(package),
        extension_origin=str(extension), extension_sha256=_sha256(extension),
        adapter_sha256=_sha256(ROOT / "src/quantbt/backends/financial_order_adapter.py"),
    )
    if expected is not None:
        assert identity == expected, "child candidate/source differs from parent"
    native = importlib.import_module("_quantbt_native")
    loaded = sys.modules.get("_quantbt_native._quantbt_native")
    assert loaded is not None and Path(loaded.__file__).resolve() == extension
    assert Path(native.__file__).resolve() == package
    quantbt = importlib.import_module("quantbt")
    assert Path(quantbt.__file__).resolve() == core
    adapter = importlib.import_module("quantbt.backends.financial_order_adapter")
    assert Path(adapter.__file__).resolve() == ROOT / "src/quantbt/backends/financial_order_adapter.py"
    return native, identity


@pytest.fixture(scope="module")
def candidate():
    return _verify_candidate()


def _immutable(array):
    assert not array.flags.writeable and not array.flags.owndata
    assert array.base is not None and memoryview(array).readonly
    for alias in (array, array.view(), np.asarray(memoryview(array))):
        with pytest.raises(ValueError):
            alias.setflags(write=True)
        if alias.size:
            with pytest.raises(ValueError):
                alias.flat[0] = 1


def _hold(view):
    held = {}
    for name, dtype, width, _ in view.array_schema:
        array = getattr(view, name)
        assert str(array.dtype) == dtype and array.size % width == 0
        _immutable(array)
        held[name] = (array, array.copy())
    return held


def _unchanged(held):
    for array, expected in held.values():
        np.testing.assert_array_equal(array, expected)
        _immutable(array)


def _runner(native, *, candidates=None):
    bars = 6
    prices = (100.0 + 10.0 * np.arange(bars)).reshape(bars, 1)
    prepared = native.FullPreparedMarketCore(
        START_NS + HOUR_NS * np.arange(bars, dtype=np.int64),
        prices.copy(), prices + 1.0, prices - 1.0, prices.copy(),
        np.full((bars, 1), 100.0), np.zeros((bars, 1)),
        np.zeros(bars, dtype=np.bool_),
    )
    cls = native.ReactiveNumericRunnerCore if candidates is None else native.ReactiveCandidateBatchRunnerCore
    kwargs = {} if candidates is None else {"candidate_count": candidates}
    runner = cls.from_prepared(
        prepared=prepared, contract_sizes=np.array([1.0]), leverages=np.array([5.0]),
        fee_rates=np.array([0.001]), qty_step=np.array([0.25]), min_qty=np.array([0.5]),
        min_notional=np.array([0.0]), initial_capital=1000.0, maintenance_ratio=0.005,
        slippage_rate=0.0, use_funding=False, market_mask=31, account_mask=31,
        positions_enabled=True, need_context_fills=True, need_context_events=True,
        need_context_active_orders=True, retain_fills=True, retain_events=True,
        command_initial_capacity=2, command_hard_limit=8, **kwargs,
    )
    runner.set_event_contract(3)
    return runner


class _Plans:
    def __init__(self, candidates, *, on_fill=False):
        self.candidates, self.on_fill = tuple(map(int, candidates)), on_fill

    def as_native_wire(self):
        plan = (None, None, self.on_fill, False, False, False, (), (), (), ())
        return tuple((candidate, plan) for candidate in self.candidates)


class _Idle:
    def on_bar_close(self, context, out):
        pass

    def on_wake_batch(self, context, out):
        return _Plans(context.candidate_ids)


@pytest.mark.parametrize("gil_policy", GIL_POLICIES)
def test_native_owned_decision_arrays_survive_later_callback_reset_and_drop(candidate, gil_policy):
    native, _ = candidate
    held, contexts, positions = [], [], []

    class Capture:
        def on_wake_batch(self, context, out):
            contexts.append(context)
            arrays = {name: getattr(context, name) for name in (
                "candidate_ids", "equity", "positions_flat", "fill_counts",
                "event_counts", "wake_reason_masks",
            )}
            held.append({name: (array, array.copy()) for name, array in arrays.items()})
            for previous in held:
                _unchanged(previous)
            positions.append(arrays["positions_flat"].copy())
            if context.bar_index == 0:
                for cid in context.candidate_ids:
                    out.writer(int(cid)).market(0, 1, float(cid + 1))
            return _Plans(context.candidate_ids, on_fill=True)

    runner = _runner(native, candidates=2)
    output = runner.run(Capture(), gil_policy).consume()
    assert [row["fill_count"] for row in output["candidate_outputs"]] == [1, 1]
    np.testing.assert_array_equal(positions[0], [0.0, 0.0])
    assert any(np.array_equal(row, [1.0, 2.0]) for row in positions[1:])
    runner.reset()
    idle = runner.run(_Idle(), gil_policy).consume()
    assert [row["fill_count"] for row in idle["candidate_outputs"]] == [0, 0]
    del runner, output, idle
    gc.collect()
    for snapshot in held:
        _unchanged(snapshot)
    with pytest.raises(RuntimeError, match="ephemeral"):
        _ = contexts[0].equity


@pytest.mark.parametrize("gil_policy", GIL_POLICIES)
@pytest.mark.parametrize("failure", ("reentry", "staged_return", "cancel"))
def test_native_incomplete_boundary_preserves_committed_facts_without_replay(candidate, gil_policy, failure):
    native, _ = candidate
    runner = _runner(native)
    token = runner.cancellation_token()
    calls, escaped = [], []

    class Fails:
        def on_bar_close(self, context, out):
            calls.append(context.bar_index)
            if context.bar_index == 0:
                out.market(0, 1, 1.0)
                out.limit(0, 1, 1.0, 50.0)
            if context.bar_index == 2:
                escaped.append((context, out))
                if failure == "cancel":
                    token.cancel()
                    return
                out.market(0, 1, 2.0)
                if failure == "reentry":
                    with pytest.raises(RuntimeError, match="borrow"):
                        runner.reset()
                    runner.run(_Idle(), gil_policy)
                return "invalid callback envelope"

    error_type = TypeError if failure == "staged_return" else RuntimeError
    with pytest.raises(error_type) as raised:
        runner.run(Fails(), gil_policy)
    status = raised.value.quantbt_session_diagnostics
    assert calls == [0, 1, 2]
    assert status["committed_bar"] == 2 and status["next_bar"] == 3
    assert status["committed_timestamp_ns"] == START_NS + 2 * HOUR_NS
    assert status["equity"] == pytest.approx(1009.89)
    np.testing.assert_array_equal(status["positions"], [1.0])
    assert status["pending_orders"] == 1 and status["scheduled_command_rows"] == 0
    assert status["poisoned"] and not status["run_completed"]
    assert status["last_failure_kind"] == ("canceled" if failure == "cancel" else "callback")
    assert status["last_callback_staged_rows_discarded"] == (0 if failure == "cancel" else 1)
    context, writer = escaped[0]
    assert writer.length == 0
    with pytest.raises(RuntimeError, match="active strategy callback"):
        writer.market(0, 1, 1.0)
    with pytest.raises(RuntimeError, match="ephemeral"):
        context.position_qty(0)
    token.clear()
    with pytest.raises(RuntimeError, match="reset"):
        runner.run(_Idle(), gil_policy)
    assert calls == [0, 1, 2]
    after = runner.session_diagnostics()
    for name in ("committed_bar", "next_bar", "equity", "pending_orders", "scheduled_command_rows"):
        assert after[name] == status[name]
    del runner
    gc.collect()
    _immutable(status["positions"])
    np.testing.assert_array_equal(status["positions"], [1.0])


def _place(identity=10, lots=3):
    from quantbt.core.order_execution import OrderExecutionCommand
    return OrderExecutionCommand(
        command_id=identity, action="place", order_id=identity, task_id=identity,
        revision_id=1, account=0, symbol=0, side=1, style="limit", price_ticks=1000,
        tif="gtc", demand_unit="lots", demand_count=lots, reduce_only=False, post_only=False,
    )


def _financial_request():
    """Recorded-report fixture law, with fills spaced to isolate the first commit.

    1000 quote units, .01 currency quanta, three one-unit fills at price10.
    At first received fill (12): available/reserved quote97000/2000 counts,
    base100 counts. At completion: quote97000/0, base300, NAV1000.
    """
    from quantbt.core.financial_replay import FinancialCurrency, FinancialOperation, FinancialPrice, FinancialReplayRequest
    from quantbt.core.financial_transport import FinancialExecutionRequestV1
    from quantbt.core.order_execution import (
        OrderExecutionBundle, OrderExecutionInstrument, OrderExecutionProfile, OrderExecutionScheduledCommand,
    )
    from quantbt.core.order_recorded import OrderExecutionRecordedReport
    reports = tuple(OrderExecutionRecordedReport(
        event_id=10 + i, source_id=200 + i, source_sequence=0,
        economic_at=at, available_at=at, received_at=at + 2, order_id=10,
        report_id=100 + i, order_revision_id=1, mode="cumulative",
        quantity_lots=i + 1, cumulative_sequence=100 + i,
        operation=FinancialOperation(
            operation_id=1000 + i, source_event_id=1000 + i, kind="spot_fill",
            payload=(0, 1, 0, 100), price="10", economic_at=at, available_at=at,
            correlation_id=10, definition_revision=1,
        ),
    ) for i, at in enumerate((10, 20, 30)))
    bundle = OrderExecutionBundle(
        profile=OrderExecutionProfile(
            revision=1, maximum_orders=16, maximum_reports_per_order=64,
            maximum_commands_per_callback=8, submit_latency_ns=0, cancel_latency_ns=4,
            amend_latency_ns=0, feedback_latency_ns=2, report_mode="cumulative",
        ),
        instruments=(OrderExecutionInstrument(
            symbol=0, definition_revision=1, kind="spot", base=1, quote=0,
            price_quantum="0.01", quantity_quantum="1", minimum_lots=1,
            maximum_lots=100, minimum_quote_notional_count=0,
        ),),
        scheduled_commands=(OrderExecutionScheduledCommand(
            command=_place(), event_id=1, source_id=101, source_sequence=0,
            economic_at=1, available_at=1, received_at=1,
        ),),
        recorded_reports=reports, decision_times=(2, 16, 18),
    )
    return FinancialExecutionRequestV1(financial=FinancialReplayRequest(
        accounts=(0,), currencies=(FinancialCurrency("0.01"),) * 2, operations=(),
        as_of=50, reporting_currency=0,
        fx=(FinancialPrice(1, 0, 0, maximum_age_ns=100), FinancialPrice(10, 0, 0, maximum_age_ns=100)),
        opening_balances=((0, 0, (100000, 0, 0, 0, 0, 0, 0)),),
        retention="audit", admission="model_proposal", order_bundle=bundle,
    ))


def _direct_owner(native, label):
    request = _financial_request()
    ticket = None
    if os.environ.get("Q121_FINAL164_ENTRY"):
        from tools.q121_runtime.final164.capture import record_direct_intent
        ticket = record_direct_intent(request, label)
    return native.NativeFeedbackSessionCore.from_financial_request(request), ticket


def _retain_direct(output, ticket):
    if ticket is not None:
        from tools.q121_runtime.final164.capture import save_result
        save_result(SimpleNamespace(native=output, metadata={"direct_U09": True,
                    "partial": output.status == "INCOMPLETE"}, observation_history=None), *ticket)


def _close_direct(owner, ticket):
    try:
        if ticket is not None and not (ticket[0]/"full-output.json").exists():
            try:
                output=owner.financial_result()
            except RuntimeError:
                owner.fail_order_callback()
                output=owner.financial_result()
            _retain_direct(output,ticket)
    finally:
        owner.close()


def _first_fill(owner):
    for _ in range(MAX_DECISIONS):
        view = owner.advance_orders()
        assert view is not None, "first received financial fill was not exercised"
        if view.known_balance_count(0, 1, 0) > 0:
            assert view.received_at == 12 and view.known_balance_count(0, 1, 0) == 100
            return view
        owner.submit_orders(())
    pytest.fail("financial callback budget exceeded")


def _balances(output):
    return dict(zip(map(tuple, output.balance_keys.reshape(-1, 2)),
                    map(tuple, output.balance_counts.reshape(-1, 7)), strict=True))


def _financial_facts(output):
    names = ("balance_keys", "balance_counts", "posting_metadata", "posting_counts")
    facts = {name: (getattr(output, name), getattr(output, name).copy()) for name in names}
    facts.update({"orders." + name: (getattr(output.order_execution, name),
                                    getattr(output.order_execution, name).copy())
                  for name, _, _, _ in output.order_execution.array_schema
                  if getattr(output.order_execution, name) is not None})
    return facts


def _partial(output, *, canceled=False):
    assert output.status == "INCOMPLETE" and output.nav is None
    assert _balances(output) == {
        (0, 0): (99000 if canceled else 97000, 0 if canceled else 2000, 0, 0, 0, 0, 0),
        (0, 1): (100, 0, 0, 0, 0, 0, 0),
    }
    orders = output.order_execution
    assert orders.original_fill_count == 1
    np.testing.assert_array_equal(orders.command_ids.reshape(-1, 4)[:, 0], [10, 20] if canceled else [10])
    np.testing.assert_array_equal(orders.order_ids.reshape(-1, 6)[:, 0], [10])
    assert int(orders.order_quantities.reshape(-1, 8)[0, 2]) == 1
    for unavailable in ("committed_bar", "run_completed", "last_failure_kind", "scheduled_command_rows"):
        assert not hasattr(output, unavailable), "do not borrow numeric diagnostics"


def _no_financial_replay(owner, output):
    expected = _financial_facts(output)
    for action in (owner.advance_orders, lambda: owner.submit_orders(()), owner.fail_order_callback):
        with pytest.raises(RuntimeError, match="complete or failed|cannot retry"):
            action()
    again = owner.financial_result()
    for name in ("status", "nav", "accepted_operations", "posting_count", "last_committed_operation"):
        assert getattr(again, name) == getattr(output, name)
    assert again.order_execution.original_fill_count == output.order_execution.original_fill_count
    actual = _financial_facts(again)
    assert actual.keys() == expected.keys()
    for name, (_, values) in expected.items():
        np.testing.assert_array_equal(actual[name][0], values)
    _unchanged(expected)


def test_financial_decision_is_owned_across_callbacks_completion_close_and_drop(candidate):
    native, _ = candidate
    owner, ticket = _direct_owner(native, "u09-financial-owned-view")
    held, views = [], []
    try:
        for action in (owner.reset, owner.abort, lambda: owner.begin(0),
                       lambda: owner.checkpoint("u09", b"state")):
            with pytest.raises(RuntimeError, match="legacy.*financial"):
                action()
        for unavailable in ("cancellation_token", "request_cancel", "set_deadline_ms"):
            assert not hasattr(owner, unavailable)
        with pytest.raises(TypeError):
            owner.advance_orders(gil_policy="held_for_session")
        for _ in range(MAX_DECISIONS):
            view = owner.advance_orders()
            if view is None:
                break
            held.append(_hold(view))
            views.append(view)
            for previous in held:
                _unchanged(previous)
            with pytest.raises(RuntimeError, match="unavailable to an active client callback"):
                owner.financial_result()
            owner.submit_orders(())
        else:
            pytest.fail("financial callback budget exceeded")
        complete = owner.financial_result()
        _retain_direct(complete, ticket)
        assert views[0].known_balance_count(0, 1, 0) == 0
        assert views[-1].known_balance_count(0, 1, 0) == 300
        assert not np.shares_memory(held[0]["known_balance_counts"][0], held[-1]["known_balance_counts"][0])
        with pytest.raises(AttributeError):
            views[0].received_at = 999
        assert complete.status == "COMPLETE" and complete.nav == 1000
        assert _balances(complete) == {(0, 0): (97000, 0, 0, 0, 0, 0, 0), (0, 1): (300, 0, 0, 0, 0, 0, 0)}
        assert complete.order_execution.original_fill_count == 3
        _no_financial_replay(owner, complete)
    finally:
        _close_direct(owner,ticket)
    with pytest.raises(RuntimeError, match="closed"):
        owner.advance_orders()
    del owner, complete
    gc.collect()
    for view, snapshot in zip(views, held, strict=True):
        _unchanged(snapshot)
        for name, (_, expected) in snapshot.items():
            np.testing.assert_array_equal(getattr(view, name), expected)
    assert views[0].known_balance_count(0, 1, 0) == 0


@pytest.mark.parametrize("failure", ("reentry", "staged_ingress"))
def test_financial_failure_keeps_commit_and_rejects_retry_without_fabricated_partials(candidate, failure):
    from dataclasses import replace
    native, _ = candidate
    owner, ticket = _direct_owner(native, "u09-financial-" + failure)
    try:
        view = _first_fill(owner)
        held = _hold(view)
        if failure == "reentry":
            try:
                owner.advance_orders()
            except BaseException as error:
                partial = getattr(error, "quantbt_financial_partial", None)
                if partial is not None:
                    _retain_direct(partial, ticket)
                assert isinstance(error, ValueError)
                assert "resolve current order callback before advance" in str(error)
                assert partial is not None
            else:
                pytest.fail("financial reentry unexpectedly succeeded")
        else:
            invalid = replace(_place(100, 1), demand_unit="quote_notional", demand_count=1000)
            try:
                owner.submit_orders((_place(99, 1), invalid))
            except BaseException as error:
                partial = owner.financial_result()
                _retain_direct(partial, ticket)
                assert isinstance(error, ValueError)
                assert "lots-based callback commands; no funds reserved" in str(error)
                assert not hasattr(error, "quantbt_financial_partial")
                assert not hasattr(error, "quantbt_session_diagnostics")
            else:
                pytest.fail("invalid recorded-report command envelope unexpectedly succeeded")
        _partial(partial)
        facts = _financial_facts(partial)
        _no_financial_replay(owner, partial)
    finally:
        _close_direct(owner,ticket)
    del owner, partial
    gc.collect()
    _unchanged(held)
    _unchanged(facts)
    assert view.known_balance_count(0, 1, 0) == 100


def test_financial_order_cancel_releases_only_remainder_without_replaying_fill(candidate):
    from quantbt.core.order_execution import OrderExecutionCommand
    native, _ = candidate
    owner, ticket = _direct_owner(native, "u09-financial-order-cancel")
    try:
        view = _first_fill(owner)
        held = _hold(view)
        owner.submit_orders((OrderExecutionCommand(command_id=20, action="cancel", order_id=10),))
        for _ in range(MAX_DECISIONS):
            later = owner.advance_orders()
            assert later is not None
            if later.received_at >= 18:
                assert later.received_at == 18 and later.known_balance_count(0, 1, 0) == 100
                owner.fail_order_callback()
                break
            owner.submit_orders(())
        else:
            pytest.fail("cancel acknowledgement was not exercised")
        partial = owner.financial_result()
        _retain_direct(partial, ticket)
        _partial(partial, canceled=True)
        _cancel_clocks(partial)
        _no_financial_replay(owner, partial)
    finally:
        _close_direct(owner,ticket)
    del owner
    gc.collect()
    _unchanged(held)
    assert view.known_balance_count(0, 1, 0) == 100


def _cancel_clocks(partial):
    orders=partial.order_execution
    # Lifecycle records the exchange dispatch event; report emission adds
    # feedback latency. Do not backdate the client's received observation.
    np.testing.assert_array_equal(orders.order_times.reshape(-1,4)[0,1:],[16,16,16])
    kinds=orders.report_codes.reshape(-1,2)[:,0]
    index,=np.flatnonzero(kinds == 7)
    np.testing.assert_array_equal(orders.report_times.reshape(-1,3)[index],[16,16,18])


def _public_callback_failure(*, barrier=None):
    """One public account. The child uses the same route with a real SIGINT."""
    from quantbt import QuantBTEndpoint
    calls, snapshots = [], []
    sentinel = RuntimeError("u09 staged callback failure")

    class Fails:
        def on_order_event(self, context):
            calls.append(context.decision_id)
            if context.known_balance_count(0, 1) == 0:
                return
            assert context.received_at == 12 and context.known_balance_count(0, 1) == 100
            snapshots.append((context.observations, _hold(context.observations)))
            context.submit(_place(99, 1))
            if barrier is not None:
                barrier(context)
                raise AssertionError("SIGINT barrier returned without an interrupt")
            raise sentinel

    endpoint = QuantBTEndpoint.event_driven(
        input_mode="strategy", profile="audit", backend="rust", accounting_backend="native_currency_v1",
    )
    exception = KeyboardInterrupt if barrier is not None else RuntimeError
    with pytest.raises(exception) as raised:
        endpoint.simulate(financial_request=_financial_request(), strategy=Fails())
    if barrier is None:
        assert raised.value is sentinel
    assert len(snapshots) == 1 and len(calls) == len(set(calls)) <= MAX_DECISIONS
    partial = raised.value.quantbt_financial_partial
    _partial(partial)
    facts = _financial_facts(partial)
    del endpoint
    gc.collect()
    view, held = snapshots[0]
    _unchanged(held)
    _unchanged(facts)
    assert view.known_balance_count(0, 1, 0) == 100
    return dict(
        exception=type(raised.value).__name__, status=partial.status, nav=partial.nav,
        original_fill_count=partial.order_execution.original_fill_count,
        command_ids=partial.order_execution.command_ids.reshape(-1, 4)[:, 0].tolist(),
        quote_counts=list(map(int, _balances(partial)[(0, 0)])),
        base_counts=list(map(int, _balances(partial)[(0, 1)])),
        callback_decision_ids=calls, held_snapshot_unchanged=True,
    )


def test_public_callback_failure_discards_staged_command_not_committed_fact(candidate):
    _public_callback_failure()


def test_literal_sigint_one_owned_child_at_committed_callback_boundary(candidate, tmp_path):
    _, identity = candidate
    assert os.name == "posix", "this sealed literal-SIGINT case requires POSIX"
    child_source = Path(__file__).with_name("interrupt_child.py")
    config = dict(
        test_source=str(Path(__file__).resolve()), test_sha256=_sha256(__file__),
        child_source=str(child_source), child_sha256=_sha256(child_source),
        identity=identity, sys_path=[str(Path(path or os.getcwd()).resolve()) for path in sys.path],
        ready=str(tmp_path / "ready.json"), result=str(tmp_path / "result.json"),
    )
    started = time.monotonic()
    owner_fd = os.environ.get("Q121_FINAL164_OWNER_FD")
    pass_fds = () if owner_fd is None else (int(owner_fd),)
    child = subprocess.Popen(
        [sys.executable, "-I", "-B", str(child_source), json.dumps(config)],
        cwd=ROOT, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        text=True, env=os.environ.copy(), pass_fds=pass_fds,
    )
    recorded_pid = child.pid
    join_started = None
    try:
        (tmp_path / "child-pid.json").write_text(json.dumps({"pid": recorded_pid, "parent_pid": os.getpid()}))
        ready_path = Path(config["ready"])
        while not ready_path.exists():
            if child.poll() is not None:
                stdout, stderr = child.communicate(timeout=2)
                pytest.fail("child exited before callback-ready barrier: " + stdout + stderr)
            assert time.monotonic() - started < 15, "child ready deadline exceeded"
            time.sleep(0.02)
        ready = json.loads(ready_path.read_text())
        assert ready == dict(
            pid=recorded_pid, parent_pid=os.getpid(), identity=identity,
            boundary="first_received_fill_callback", received_at=12, known_base_count=100,
            staged_command_id=99, default_sigint_handler=True,
        )
        assert child.poll() is None and time.monotonic() - started < 15
        join_started = time.monotonic()
        os.kill(recorded_pid, signal.SIGINT)
        stdout, stderr = child.communicate(timeout=8)
        assert child.returncode == 0, stdout + stderr
        result = json.loads(Path(config["result"]).read_text())
        assert result["pid"] == recorded_pid and result["identity"] == identity
        assert result["public_simulate_attempts"] == 1
        assert result["partial"]["exception"] == "KeyboardInterrupt"
        assert result["partial"]["status"] == "INCOMPLETE" and result["partial"]["nav"] is None
        assert result["partial"]["original_fill_count"] == 1
        assert result["partial"]["command_ids"] == [10]
        assert result["partial"]["quote_counts"] == [97000, 2000, 0, 0, 0, 0, 0]
        assert result["partial"]["base_counts"] == [100, 0, 0, 0, 0, 0, 0]
        assert result["partial"]["held_snapshot_unchanged"] is True
        assert result["unsupported_clause"] == "SIGINT_DURING_NATIVE_ADVANCE_NOT_QUALIFIED"
    finally:
        if child.poll() is None:
            child.kill()
        child.communicate(timeout=2)
        assert child.returncode is not None, "owned child was not reaped"
        if join_started is not None:
            assert time.monotonic() - join_started <= 10, "child join budget exceeded"
        assert time.monotonic() - started < 30, "child lifetime budget exceeded"
