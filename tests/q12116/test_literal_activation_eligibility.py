"""CAU-09 distinguishes legacy calendar dispatch from typed ready admission.

Main owns execution after admission. The runnable node calls the actual WFO
callback scheduler with typed contexts, not an account or a local scheduler.
The unbound declared-window result cannot qualify late-ready eligibility.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import fields, is_dataclass
from datetime import datetime
from enum import Enum
from functools import partial
from hashlib import sha256
import json
import os
from pathlib import Path
import traceback


ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / "tests/q12116/fixtures/activation_eligibility.json"
SOURCE_DEPENDENCIES = (
    "src/quantbt/__init__.py",
    "src/quantbt/wfo_execution.py",
    "src/quantbt/core/reactive.py",
    "src/quantbt/core/context_snapshot.py",
    "src/quantbt/core/orders.py",
    "src/quantbt/core/schema.py",
    "src/quantbt/core/wfo_intrabar_plan.py",
    "src/quantbt/financial_wfo.py",
    "src/quantbt/core/financial_wfo.py",
    "src/quantbt/core/financial_wfo_clock.py",
    "src/quantbt/optimization/meta_selection/records.py",
    "src/quantbt/optimization/meta_selection/selection.py",
    "src/quantbt/optimization/meta_selection/handoff.py",
    "src/quantbt/optimization/meta_selection/runtime.py",
)
GAP = (
    "Legacy unbound calendars alone do not prove fit readiness. Use explicit "
    "callback_activation with DecisionHandoff for initial-incumbent admission."
)


def _wire(value):
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, datetime):
        return value.isoformat()
    if value is None or type(value) in (str, bool, int, float):
        return value
    if is_dataclass(value) and not isinstance(value, type):
        return {item.name: _wire(getattr(value, item.name)) for item in fields(value)}
    if isinstance(value, Mapping):
        return {key: _wire(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [_wire(item) for item in value]
    raise TypeError("unregistered activation evidence type: " + type(value).__qualname__)


def _save(directory, node, label, payload):
    directory.mkdir(parents=True, exist_ok=True)
    raw = (json.dumps(_wire(payload), sort_keys=True, allow_nan=False) + "\n").encode("ascii")
    with (directory / ("activation_" + node + "_" + label + ".json")).open("xb") as stream:
        stream.write(raw)
    if len(raw) > 2 * 1024**2:
        raise AssertionError("whole activation record retained; 2MiB cap exceeded")


class _ParameterCommand:
    """A fixed command emitter; it does not select parameters or read clocks."""

    def __init__(self, label, params, tape):
        self.label, self.params, self.tape = label, dict(params), tape

    def on_bar_close(self, context):
        from quantbt.core.orders import OrderCommand
        from quantbt.core.schema import OrderSide, OrderType

        commands = ()
        if context.bar_index == 0:
            commands = (OrderCommand(context.timestamp, symbol="X", side=OrderSide.BUY,
                order_type=OrderType.MARKET, qty=self.params["qty"], order_id=self.label),)
        self.tape.append(dict(timestamp=context.timestamp, local_bar=context.bar_index,
            label=self.label, active_params=self.params, commands=commands))
        return commands


def test_actual_calendar_scheduler_keeps_declared_incumbent_window(tmp_path):
    """Supporting dispatch control only; no fit-readiness enforcement claim."""
    node = "calendar_dispatch"
    directory = Path(os.environ.get("Q121_EVIDENCE_DIR") or tmp_path)
    spec = json.loads(FIXTURE.read_text())
    paths = (*SOURCE_DEPENDENCIES, str(Path(__file__).relative_to(ROOT)),
             str(FIXTURE.relative_to(ROOT)))
    _save(directory, node, "registration", dict(
        node=__name__ + "::test_actual_calendar_scheduler_keeps_declared_incumbent_window",
        scope="DECLARED_CALENDAR_DISPATCH_ONLY_NOT_CAU09_ELIGIBILITY",
        request=spec, accounts=0, endpoint_constructors=0, fits=0,
        constructors=dict(WfoExecutionWindow_direct=2, WfoExecutionWindow_via_stitch=1,
            FoldCallbacks=1, NativeStrategyContext_direct=5,
            NativeStrategyContext_via_scheduler_replace=5, ParameterCommand=2, OrderCommand=2),
        callback_invocations=5,
        sources={path: sha256((ROOT / path).read_bytes()).hexdigest() for path in paths}))

    tape, returned, windows = [], [], []
    try:
        import numpy as np
        import pandas as pd

        from quantbt.core.reactive import NativeStrategyContext
        from quantbt.wfo_execution import (
            WfoExecutionWindow, _FoldCallbacks, stitch_execution_windows,
        )

        index = pd.DatetimeIndex(spec["bar_close_times"])
        for item in spec["declared_windows"]:
            windows.append(WfoExecutionWindow("event_driven", index[item["start"]:item["stop"]],
                strategy_factory=partial(_ParameterCommand, item["label"],
                    spec["policies"][item["label"]]["params"], tape)))
        combined = stitch_execution_windows(windows, index)
        actual_windows = [dict(start=part.index[0], end=part.index[-1],
                               bars=len(part.index)) for part in combined.parts]
        _save(directory, node, "actual_schedule", dict(
            windows=actual_windows, calendar=tuple(combined.index),
            eligibility_bound_by_request=False, gap=GAP))
        scheduler = _FoldCallbacks(combined)
        context_spec = spec["synthetic_context"]
        for bar, timestamp in enumerate(index):
            market = {name: np.asarray([context_spec[name]], dtype=float)
                      for name in ("open", "high", "low", "close", "volume")}
            context = NativeStrategyContext(bar_index=bar, timestamp=timestamp,
                **market, equity=1000., available_equity=1000., initial_margin=0.,
                maintenance_margin=0., positions={"X": 0.}, fills_this_bar=(),
                order_events_this_bar=(), active_orders=(), liquidated=False, symbols=("X",))
            returned.extend(scheduler.on_bar_close(context))
        _save(directory, node, "output", dict(status="RETURNED", schedule=tape,
            returned_commands=returned, actual_windows=actual_windows,
            financial_state_scope="SYNTHETIC_TYPED_CONTEXT_NOT_AN_ACCOUNT",
            cau09_status="OPEN_MISSING_TYPED_READINESS_BINDING"))
    except BaseException as error:
        _save(directory, node, "error", dict(status="RAISED", schedule=tape,
            returned_commands=returned, error_type=type(error).__name__,
            message=str(error), traceback=traceback.format_exc()))
        raise

    actual = [dict(timestamp=row["timestamp"].isoformat(), label=row["label"],
                   active_params=row["active_params"], local_bar=row["local_bar"])
              for row in tape]
    assert actual == spec["expected_active_schedule"]
    assert tape[0]["active_params"] == spec["policies"]["incumbent"]["params"]
    assert tape[0]["active_params"] != spec["policies"]["pending"]["params"]
    assert [dict(timestamp=c.timestamp.isoformat(), order_id=c.order_id, qty=c.qty)
            for c in returned] == spec["expected_commands"]
    assert tuple(returned) == tuple(c for row in tape for c in row["commands"])


def test_late_ready_initial_incumbent_activation_contract(tmp_path):
    """The typed plan, not a caller-split calendar, controls actual dispatch."""
    from quantbt.optimization.meta_selection.handoff import dumps_handoff
    from tests.q12116.activation_handoff_fixtures import exercise_schedule
    directory = Path(os.environ.get("Q121_EVIDENCE_DIR") or tmp_path)
    window,scheduler,tape,created,commands=exercise_schedule()
    plan=window.callback_activation
    _save(directory,"late_ready_contract","typed_output",dict(status="ACTUAL_TYPED_CALLBACK_SCHEDULER_RETURNED",
        initial=dumps_handoff(plan.initial),pending=dumps_handoff(plan.pending[0]),
        request=json.loads(FIXTURE.read_text()),schedule=tape,created=created,
        commands=commands,activation_trace=scheduler.activation_trace,accounts=0,
        scheduler_executed=True,not_a_financial_fill_witness=True))
    assert [row['params']['qty'] for row in tape]==[1,1,3,3,3]
    assert [row['local_bar'] for row in tape]==[0,1,0,1,2]
    assert created==[{'qty':1},{'qty':3}]
    assert [c.qty for c in commands]==[1.,3.]
    assert [r['activated_at'] for r in scheduler.activation_trace]==[window.index[0].isoformat(),window.index[2].isoformat()]
