"""Small composed witnesses for current reset, policy and sink contracts."""

from threading import Event, Thread

import numpy as np
import pandas as pd
import pytest

from quantbt import ExecutionConfig, OrderSide, QuantBTEndpoint, StrategyContextRequirements
from quantbt.core.research_audit import (
    ColumnarResearchTableV1, ResearchAuditWriterV1, ResearchRetentionPlanV1,
)


@pytest.mark.parametrize("schedule", ["dynamic_refit", "namespace_only"])
def test_unexposed_model_triggers_are_not_accepted_as_builtin_wfo_schedules(schedule):
    from quantbt.walkforward import WalkForwardConfig
    with pytest.raises(ValueError, match="optimization_schedule"):
        WalkForwardConfig(optimization_schedule=schedule)


@pytest.mark.parametrize("method", ["step", "step_typed"])
def test_liquidation_reset_then_tiny_run_equals_fresh(method):
    import _quantbt_native as native
    from tests.native_event.test_q12103_legacy_status import _commands

    prices = np.array([[100.], [100.], [1.], [100.]])
    market = native.FullPreparedMarketCore(np.arange(4, dtype=np.int64),
        prices.copy(), prices.copy(), prices.copy(), prices.copy(),
        np.full((4, 1), 100.), np.zeros((4, 1)), np.zeros(4, dtype=np.bool_))

    def new():
        session = native.FullReactiveSessionCore.from_prepared(market,
            np.array([1.]), np.array([5.]), np.array([.001]), 1000., .005, 0., False)
        # The reset witness uses identical open and close prices.
        session.set_event_contract(2)
        return session

    session = new()
    getattr(session, method)(0, *_commands())
    codes, values, expiry = _commands((7, 0, 0.))
    values[0, 0] = 19.
    getattr(session, method)(1, codes, values, expiry)
    loss = getattr(session, method)(2, *_commands())
    value = lambda row, key: row[key] if isinstance(row, dict) else getattr(row, key)
    assert value(loss, "liquidated")
    assert value(loss, "equity") == 0.
    session.reset()
    reset = session.runtime_status()
    assert reset["ready"] and not reset["poisoned"]
    assert reset["pending_orders"] == 0 and reset["positions"] == [0.]
    fresh = new()
    outputs = []
    for core in (session, fresh):
        getattr(core, method)(0, *_commands())
        outputs.append(getattr(core, method)(1, *_commands((9, 0, 0.))))
    for field in ("equity", "fee", "funding", "initial_margin", "maintenance_margin"):
        assert value(outputs[0], field) == pytest.approx(value(outputs[1], field), abs=1e-12)
    assert value(outputs[0], "equity") == pytest.approx(999.9)
    assert value(outputs[0], "initial_margin") == pytest.approx(20.)
    assert not value(outputs[0], "liquidated")
    assert session.runtime_status()["positions"] == [1.]
    assert value(loss, "liquidated") and value(loss, "equity") == 0.


@pytest.mark.parametrize("fail", [False, True])
def test_synchronous_audit_sink_cannot_publish_before_hook_returns(fail):
    entered, release, done = Event(), Event(), Event()
    errors = []

    def hook(*_):
        entered.set()
        if not release.wait(5):
            raise TimeoutError("bounded test sink")
        if fail:
            raise OSError("simulated full sink")

    writer = ResearchAuditWriterV1(plan=ResearchRetentionPlanV1(
        research_retention="full_trial_ledger"), export_hook=hook)
    chunk = ColumnarResearchTableV1.from_records(table_name="trials", chunk_id="one",
                                               records=[dict(trial_id=0)])

    def append_and_finish():
        try:
            writer.append_chunk(chunk)
            writer.close()
        except Exception as error:
            errors.append(error)
        finally:
            done.set()

    worker = Thread(target=append_and_finish)
    worker.start()
    try:
        assert entered.wait(5)
        assert not done.is_set()
        assert not writer.metadata()["memory_result_complete"]
        assert writer.metadata()["table_rows"] == {}
    finally:
        release.set()
        worker.join(5)
    assert not worker.is_alive() and done.is_set()
    assert bool(errors) == fail
    assert writer.metadata()["writer_state"] == ("failed" if fail else "memory_complete")
    assert writer.metadata()["crash_durable"] == "not_provided"
    if fail:
        writer.close()
        assert not writer.metadata()["process_completion_flush"]
        assert writer.metadata()["table_rows"] == {}


@pytest.mark.parametrize("shock", ["fee", "slippage"])
def test_prepared_reactive_policy_is_fresh_and_reacts_to_changed_execution_costs(shock):
    requirements = StrategyContextRequirements(market=("open", "high", "low", "close"),
        account=("equity",), positions=("qty",), fills="new_only", events="new_only",
        active_orders="none", context_mode="numeric")

    class Policy:
        quantbt_reactive_numeric_v1 = True
        quantbt_requirements = requirements

        def __init__(self):
            self.calls, self.exits = [], []

        def on_bar_close(self, context, out):
            bar = int(context.bar_index)
            self.calls.append(bar)
            if bar == 0:
                out.market(0, OrderSide.BUY, 1.)
            elif context.position_qty(0) > 0 and context.equity < 999.5:
                self.exits.append(bar)
                out.market(0, OrderSide.SELL, 1., reduce_only=True)

    index = pd.date_range("2024-01-01", periods=6, freq="h", tz="UTC")
    frame = pd.DataFrame(dict(open=100., high=102., low=98., close=100., volume=1000.), index=index)

    def prepared(fee=0., bps=0.):
        return QuantBTEndpoint.native_event_strategy(initial_capital=1000., leverage=1.,
            fee_rate=fee, use_funding=False, native_backend="rust", report_level="audit",
            reactive_runtime="numeric_every_bar_v1", reactive_kernel_mode="single_pass",
            execution_contract="event_lifecycle_v2_next_bar_close",
            execution=ExecutionConfig(slippage_bps=bps)).prepare_native_event_strategy(data=frame, symbols=["X"])

    base = prepared()
    a, repeat, expensive = Policy(), Policy(), Policy()
    first, second = base.run(a), base.run(repeat)
    changed = prepared(fee=.01 if shock == "fee" else 0., bps=100. if shock == "slippage" else 0.)
    result = changed.run(expensive)
    assert a.calls == repeat.calls == expensive.calls
    assert not a.exits and not repeat.exits and expensive.exits == [1]
    for field in ("equity", "positions", "fees", "funding", "margin"):
        np.testing.assert_allclose(getattr(first, field), getattr(second, field), rtol=0., atol=1e-12)
    assert first.positions.iloc[2, 0] == 1.
    assert result.positions.iloc[2, 0] == 0.
    assert result.equity.iloc[-1] < first.equity.iloc[-1]
