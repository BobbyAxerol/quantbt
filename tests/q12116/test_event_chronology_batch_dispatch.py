"""Transport orchestration only: fake native owner, no financial execution."""
from __future__ import annotations

from dataclasses import dataclass
import importlib.util
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace as NS

import numpy as np
import pytest


ROOT = Path(__file__).resolve().parents[2]


@dataclass
class Requirements:
    need_terminal_orders: bool = False
    need_context_fills: bool = True
    need_context_events: bool = True
    need_context_active_orders: bool = True
    need_context_positions: bool = True
    need_context_margin: bool = True

    @staticmethod
    def public_reactive_contract(plan):
        return Requirements()


@pytest.fixture
def transport(monkeypatch):
    prefix = "_q12116_batch_dispatch"

    def module(suffix, **values):
        item = ModuleType(prefix + suffix)
        item.__dict__.update(values)
        monkeypatch.setitem(sys.modules, item.__name__, item)
        return item

    for suffix in ("", ".core", ".backends"):
        module(suffix, __path__=[])
    module(".core.orders", OrderAction=NS(PLACE="place", REPLACE="replace"))
    module(".core.close_ingress", CloseIngressOHLCV1=type("CloseIngressOHLCV1", (), {}))
    module(".backends.native_event", NativeEventScoreRequirements=Requirements)
    compiler = module(".backends._native_event_rust")
    compiler._require_r1_extension = lambda: None
    decoder = module(".backends.native_event_chronology_batch")
    # This fixture certifies dispatch orchestration only, not typed ingress.
    module(".backends.native_event_chronological_tape",
           bind_commands=lambda *, chronology, compiled, commands, idx: (tuple(commands), "transport-fixture"),
           validate_native_scopes=lambda commands, **kwargs: None)

    def load(suffix, filename):
        spec = importlib.util.spec_from_file_location(prefix + suffix, ROOT / "src/quantbt/backends" / filename)
        item = importlib.util.module_from_spec(spec)
        monkeypatch.setitem(sys.modules, spec.name, item)
        spec.loader.exec_module(item)
        return item

    compiler.compile_rust_full_reactive_batch = lambda commands, **kwargs: (
        np.zeros((len(commands), 16), dtype=np.int64),
        np.zeros((len(commands), 3), dtype=np.float64),
        np.full(len(commands), -1, dtype=np.int64),
    )
    decoder.decode_chronological_batch_v1 = None
    public = load(".backends.public", "native_event_chronological_public.py")
    runtime = load(".backends.runtime", "native_event_chronological_batch_runtime.py")
    return NS(public=public, runtime=runtime)


def static_run(transport, counts, *, rust=True, batch_capable=True, fail=False):
    calls = []

    class Owner:
        def __init__(self):
            self.scheduled = {}
            self.execution_counters = {}
            if rust:
                self._batch_chronology_capable = batch_capable

        def schedule(self, bar, commands):
            self.scheduled.setdefault(bar, []).extend(commands)

        def process_static_batch(self, first, end):
            assert rust and batch_capable, "batch dispatch requires a capable Rust owner"
            calls.append(("batch", first, end))
            if fail:
                raise RuntimeError("native failure")

        def process_bar(self, bar):
            calls.append(("step", bar))

        def release_bar_payload(self, bar):
            calls.append(("release", bar))

        def finalize_context_observability(self):
            calls.append(("finalize",))

    owner = Owner()
    commands = tuple(NS(action="cancel", order_id=None) for count in counts for _ in range(count))
    bars = tuple(bar for bar, count in enumerate(counts) for _ in range(count))
    compiled = NS(sorted_commands=tuple(enumerate(commands)), command_bar=bars)
    result = NS(metadata={})
    backend = NS(config=NS(account=NS(initial_capital=1000, maintenance_ratio=.005),
                           execution=NS(slippage_rate=0), use_funding=False, chronology=object(),
                           execution_contract=4),
                 _create_reactive_session=lambda **kwargs: owner,
                 _runtime_safe_point=lambda: calls.append(("safe",)),
                 _reactive_session_result=lambda **kwargs: result,
                 _backend_selection_metadata=lambda selection: {})
    kwargs = dict(chronology=NS(validate_expiry=lambda *args: None), compiled=compiled,
                  commands=commands, level="score", plan=NS(keep_command_terminal_state=False,
                  materialize_active_orders=False), selection=NS(resolved="rust" if rust else "python"),
                  quantity_preflight=None, audit_sink="none", audit_sink_path=None,
                  idx=tuple(range(len(counts))), symbols=("x",), market_arrays=None,
                  opens_arr=np.ones((len(counts), 1)), constraints=None,
                  contract_sizes=None, leverages=None, fee_rates=None)
    return lambda: transport.public.run_static(backend, **kwargs), owner, calls, result


def test_static_chunks_cover_each_bar_once_with_safe_points(transport):
    run, owner, calls, expected = static_run(transport, [0, 1] + [0] * 31)
    assert run() is expected
    assert [row for row in calls if row[0] == "batch"] == [("batch", 0, 16), ("batch", 16, 32), ("batch", 32, 33)]
    assert calls.count(("safe",)) == 6
    assert not any(row[0] == "step" for row in calls)
    assert expected.metadata["static_python_financial_steps"] == 0
    assert expected.metadata["static_python_strategy_callbacks"] == 0
    assert len(owner.scheduled[1]) == 1


def test_static_row_budget_splits_before_overflow(transport):
    run, _, calls, _ = static_run(transport, [0, 3000, 1096, 1])
    run()
    assert [row for row in calls if row[0] == "batch"] == [("batch", 0, 3), ("batch", 3, 4)]


def test_oversized_single_bar_retains_explicit_native_step_compatibility(transport):
    run, owner, calls, result = static_run(transport, [0, 4097, 1])
    run()
    assert [row for row in calls if row[0] == "batch"] == [("batch", 0, 1), ("batch", 2, 3)]
    assert ("step", 1) in calls and ("release", 1) in calls
    assert owner.execution_counters["static_native_step_compat_bars"] == 1
    assert result.metadata["static_execution_transport"] == "bounded_batch_with_declared_native_step_compat"


def test_native_owner_without_batch_capability_uses_declared_typed_steps(transport):
    run, owner, calls, result = static_run(transport, [0, 1, 0], batch_capable=False)
    assert run() is result
    assert [row[1] for row in calls if row[0] == "step"] == [0, 1, 2]
    assert [row[1] for row in calls if row[0] == "release"] == [0, 1, 2]
    assert not any(row[0] == "batch" for row in calls)
    assert owner.execution_counters["static_native_step_compat_bars"] == 3
    assert result.metadata["static_execution_transport"] == "native_chronology_typed_steps_owned_v1"
    assert result.metadata["native_batch_max_bars"] == 0
    assert result.metadata["static_python_financial_steps"] == 0


def test_python_route_does_not_call_native_batch(transport, monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("Python static routing cannot enter native scope validation")

    monkeypatch.setattr(transport.public, "validate_native_scopes", forbidden)
    run, owner, calls, result = static_run(transport, [0, 1, 0], rust=False)
    assert not hasattr(owner, "_batch_chronology_capable")
    assert run() is result
    assert [row for row in calls if row[0] == "step"] == [("step", 0), ("step", 1), ("step", 2)]
    assert not any(row[0] == "batch" for row in calls)
    assert result.metadata["state_owner"] == "python"


def test_static_failure_retains_owner_and_never_retries(transport):
    run, owner, calls, _ = static_run(transport, [0, 1, 0], fail=True)
    with pytest.raises(RuntimeError, match="native failure") as caught:
        run()
    assert caught.value.quantbt_partial_owner is owner
    assert [row for row in calls if row[0] == "batch"] == [("batch", 0, 3)]
    assert not any(row[0] == "step" for row in calls)


def runtime_owner():
    calls = []
    payload = {"steps": tuple(dict(step=bar, orders=bar, journal=bar) for bar in range(3))}
    projection = NS(native_cursor=0, defer_compaction=False,
                    prepare=lambda *args: calls.append(("prepare",)),
                    _consume_decoded=lambda bar, *args: calls.append(("project", bar)),
                    _compact=lambda: calls.append(("compact",)))

    def advance(*args):
        calls.append(("native", args))
        return payload

    owner = NS(chronology=object(), _chronology_projection=projection, closed=False, poisoned=False,
               processed_bar=-1, idx=(10, 20, 30), symbols=("x",),
               emit_context_fills=False, emit_context_events=False, emit_context_active_orders=False,
               emit_context_positions=False, emit_context_margin=False, _batch_chronology_capable=True,
               scheduled={1: ("entry",)}, _scheduled_primitive={}, _core=NS(advance_chronological_v1=advance),
               _quantize_r2_commands=lambda bar, commands: commands, _require_r2_for_commands=lambda commands: None,
               _intern_id=lambda value: value, _full_command_buffer=NS(growth_count=0),
               release_bar_payload=lambda bar: calls.append(("release", bar)),
               execution_counters=dict(pyo3_calls=0, gil_reacquisitions=0, bars_processed=0,
                                       bars_with_commands=0, commands_compiled=0, bytes_copied_to_rust=0))
    return owner, payload, calls


def test_batch_captures_entire_native_output_before_decoder_error_without_replay(transport, monkeypatch):
    owner, payload, calls = runtime_owner()

    def invalid(actual, **kwargs):
        assert owner._chronology_last_batch is actual is payload
        raise ValueError("bad complete packet")

    monkeypatch.setattr(transport.runtime, "decode_chronological_batch_v1", invalid)
    with pytest.raises(ValueError, match="bad complete packet") as caught:
        transport.runtime.process_static_batch(owner, 0, 3)
    assert owner.poisoned and caught.value.quantbt_partial_owner is owner
    assert sum(row[0] == "native" for row in calls) == 1
    assert not any(row[0] == "project" for row in calls)


def test_batch_projects_each_committed_row_then_compacts_once(transport, monkeypatch):
    owner, payload, calls = runtime_owner()
    rows = tuple(NS(step=bar, orders=bar, journal=bar) for bar in range(3))
    monkeypatch.setattr(transport.runtime, "decode_chronological_batch_v1",
                        lambda actual, **kwargs: NS(steps=rows, tuple_cells=200))
    transport.runtime.process_static_batch(owner, 0, 3)
    assert [row for row in calls if row[0] == "project"] == [("project", 0), ("project", 1), ("project", 2)]
    assert calls[-1] == ("compact",)
    assert not owner._chronology_projection.defer_compaction
    assert owner.processed_bar == 2 and owner._chronology_last_batch is payload
    assert owner.execution_counters["bars_processed"] == 3
    assert owner.execution_counters["native_batch_invocations"] == 1
    assert owner.execution_counters["pyo3_calls"] == 1
    assert owner.execution_counters["commands_compiled"] == 1


@pytest.mark.parametrize("field", ("emit_context_fills", "emit_context_events", "emit_context_active_orders",
                                   "emit_context_positions", "emit_context_margin"))
def test_batch_rejects_future_context_before_native(transport, field):
    owner, _, calls = runtime_owner()
    setattr(owner, field, True)
    with pytest.raises(ValueError, match="future account state"):
        transport.runtime.process_static_batch(owner, 0, 3)
    assert not calls


def test_missing_capability_rejects_before_consuming_scheduled_commands(transport):
    owner, _, calls = runtime_owner()
    owner._batch_chronology_capable = False
    with pytest.raises(NotImplementedError, match="native_event_chronological_batch_v1"):
        transport.runtime.process_static_batch(owner, 0, 3)
    assert owner.scheduled == {1: ("entry",)} and not calls
