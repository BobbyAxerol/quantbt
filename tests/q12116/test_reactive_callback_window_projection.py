"""Pure result projection from synthetic owners; no account execution."""

from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from quantbt.backends.native_event import (
    NativeEventBackend,
    NativeEventScoreRequirements,
    _native_event_artifact_plan,
)
from quantbt.backends.native_reactive_window import ReactiveWindowV1
from quantbt.core.accounting_contracts import build_native_accounting_audit
from quantbt.core.event_chronology_contract import (
    ChronologicalOHLCV1,
    EVENT_LIFECYCLE_V4_CHRONOLOGICAL,
)
from quantbt.core.event_contracts import EVENT_LIFECYCLE_V2_NEXT_BAR_CLOSE
from quantbt.core.orders import OrderAction, OrderCommand
from quantbt.core.reactive import NativeFillEvent, NativeOrderEvent
from quantbt.core.schema import OrderSide, OrderType
from quantbt.core.execution_trace import build_canonical_execution_trace


CASES = [(0, 7, False), (0, 3, False), (2, 6, False), (4, 5, False), (0, 7, True)]
PATHS = (
    "equity_path", "pos_path", "fee_path", "funding_path",
    "initial_margin_path", "maintenance_margin_path",
)


def owner(start, end, *, legacy=False, liquidation_local=-1):
    idx = pd.Timestamp("2024-01-01", tz="UTC") + pd.to_timedelta(
        [0, 24, 96, 97, 98, 744, 1440], unit="h"
    )
    size = end - start
    session = SimpleNamespace(
        idx=idx, initial_capital=1000.0, maintenance_ratio=0.005, processed_bar=end-1,
        event_contract=EVENT_LIFECYCLE_V2_NEXT_BAR_CLOSE,
        equity_path=1000.0 + np.arange(size, dtype=np.float64),
        pos_path=np.zeros((size, 1)), fee_path=np.zeros(size), funding_path=np.zeros(size),
        initial_margin_path=np.zeros(size), maintenance_margin_path=np.zeros(size),
        turnover_path=np.zeros(size), rejected_bar=np.zeros(size, dtype=np.int64),
        canceled_bar=np.zeros(size, dtype=np.int64), current_pos=np.zeros(1),
        fill_count=0, event_count=0, rejected_count=0, canceled_count=0,
        liquidated=liquidation_local >= 0,
        liquidation_bar=start + liquidation_local if liquidation_local >= 0 else -1,
        liquidation_reason=0, fills=(), events=(), fee_rates=np.zeros(1),
        contract_sizes=np.ones(1),
        constraints=SimpleNamespace(as_dict=lambda: {}),
    )
    if not legacy:
        session.window = ReactiveWindowV1(len(idx), start, end)
        session.result_idx = idx[start:end]
    return session


def backend():
    result = object.__new__(NativeEventBackend)
    result.config = SimpleNamespace(
        account=SimpleNamespace(initial_capital=1000.0),
        execution=SimpleNamespace(slippage_bps=0.0),
        audit_sink="memory", audit_sink_path=None,
    )
    return result


def public_result(session, *, commands=()):
    market = SimpleNamespace(closes=np.arange(100.0, 107.0).reshape(-1, 1))
    return backend()._reactive_session_result(
        session=session, symbol_list=["A"], market_arrays=market, leverages=np.array([2.0]),
        report_level="audit", plan=_native_event_artifact_plan("audit"), replay_result=None,
        primary_commands=commands, quantity_preflight=None, audit_sink=None, audit_sink_path=None,
    )


def assert_coordinates(result, session, start, end):
    metadata = result.metadata
    assert metadata["prepared_market_bar_offset"] == start
    assert metadata["bar_coordinate"] == ("absolute_prepared_market" if start else "local_market")
    assert metadata["result_bar_coordinate"] == "window_local"
    assert metadata["ledger_bar_coordinate"] == "absolute_prepared_market"
    assert metadata["liquidation_bar_coordinate"] == "window_local"
    assert metadata["absolute_liquidation_bar"] == session.liquidation_bar
    assert metadata["prepared_market_window"] == {
        "start_bar": start, "end_bar": end, "bar_coordinate": "absolute_prepared_market",
    }
    if hasattr(session, "window"):
        for key, value in session.window.metadata().items():
            if key != "bar_coordinate":
                assert metadata[key] == value


@pytest.mark.parametrize("start,end,legacy", CASES)
@pytest.mark.parametrize("liquidation_local", [-1, 0])
def test_dense_score_uses_result_calendar_and_local_liquidation(
    monkeypatch, start, end, legacy, liquidation_local
):
    session = owner(start, end, legacy=legacy, liquidation_local=liquidation_local)
    captured = {}

    def reduce_metrics(**kwargs):
        captured.update(kwargs)
        return {"projected": True}

    monkeypatch.setattr("quantbt.metrics.performance.compute_performance_metrics", reduce_metrics)
    incoming = {"prepared_market_bar_offset": -100, "source_fact": "preserved"}
    result = NativeEventBackend._reactive_session_score_result(
        session=session, symbol_list=["A"], leverages=np.array([2.0]),
        requirements=NativeEventScoreRequirements(), trading_days=252, metadata=incoming,
    )
    expected_idx = session.idx[start:end]
    pd.testing.assert_index_equal(captured["timestamps"], expected_idx)
    np.testing.assert_array_equal(result.accounting.timestamps, expected_idx.asi8)
    assert result.accounting.timestamps.flags.c_contiguous
    assert result.accounting.equity is session.equity_path
    assert result.accounting.positions is session.pos_path
    assert captured["trading_days"] == 252
    assert result.liquidation_bar == result.accounting.liquidation_bar == liquidation_local
    assert session.liquidation_bar == (start if liquidation_local == 0 else -1)
    assert len(session.idx) == 7
    assert result.metadata["source_fact"] == "preserved"
    assert incoming == {"prepared_market_bar_offset": -100, "source_fact": "preserved"}
    assert_coordinates(result, session, start, end)


@pytest.mark.parametrize("start,end,legacy", CASES)
@pytest.mark.parametrize("liquidation_local", [-1, 0])
def test_scalar_finish_receives_only_requested_calendar(start, end, legacy, liquidation_local):
    session = owner(start, end, legacy=legacy, liquidation_local=liquidation_local)
    seen = []

    def finish(idx):
        seen.append(idx)
        return {"projected": True}

    for path in PATHS:
        setattr(session, path, None)
    session.online_score = SimpleNamespace(
        finish=finish, last_equity=1005.0, max_initial_margin=25.0, max_maintenance_margin=0.5,
    )
    session.total_fee, session.total_funding, session.total_turnover = 1.0, 2.0, 3.0
    result = NativeEventBackend._reactive_session_score_result(
        session=session, symbol_list=["A"], leverages=np.array([2.0]),
        requirements=NativeEventScoreRequirements(), trading_days=252, metadata={},
    )
    assert len(seen) == 1
    pd.testing.assert_index_equal(seen[0], session.idx[start:end])
    assert result.liquidation_bar == liquidation_local
    assert result.final_equity == 1005.0
    assert result.metrics["total_fee"] == 1.0
    assert result.metrics["total_funding"] == 2.0
    assert result.metrics["total_turnover"] == 3.0
    assert not any(result.metadata["score_retained_paths"].values())
    assert not np.shares_memory(result.final_positions, session.current_pos)
    assert_coordinates(result, session, start, end)


@pytest.mark.parametrize("start,end,legacy", CASES)
@pytest.mark.parametrize("liquidation_local", [-1, 0])
def test_public_frames_slice_market_not_window_sized_owner_paths(
    start, end, legacy, liquidation_local
):
    session = owner(start, end, legacy=legacy, liquidation_local=liquidation_local)
    result = public_result(session)
    for frame in (result.equity, result.returns, result.positions, result.closes,
                  result.fees, result.funding, result.margin, result.diagnostics):
        pd.testing.assert_index_equal(frame.index, session.idx[start:end])
    np.testing.assert_array_equal(result.closes["Close_A"], np.arange(100.0, 107.0)[start:end])
    np.testing.assert_array_equal(result.equity, session.equity_path)
    assert result.liquidation_bar == liquidation_local
    assert result.returns.iloc[0] == 0.0
    assert len(session.idx) == 7
    for frame, path in ((result.equity, session.equity_path),
                        (result.positions, session.pos_path), (result.fees, session.fee_path),
                        (result.margin, session.initial_margin_path)):
        assert not np.shares_memory(frame.to_numpy(), path)
    assert_coordinates(result, session, start, end)


@pytest.mark.parametrize("chronological", [False, True])
def test_absolute_fill_and_lifecycle_facts_reconcile_at_window_timestamps(chronological):
    session = owner(2, 5, liquidation_local=2)
    stamp = session.idx[3]
    session.equity_path[:] = [1000.0, 999.0, 0.0]
    session.pos_path[:, 0] = [0.0, 1.0, 0.0]
    session.fee_path[:] = [0.0, 1.0, 0.0]
    session.initial_margin_path[:] = [0.0, 51.5, 0.0]
    session.maintenance_margin_path[:] = [0.0, 0.515, 0.0]
    session.fills = (NativeFillEvent(
        timestamp=stamp, symbol="A", side=OrderSide.BUY, qty=1.0, price=103.0, fee=1.0,
        order_id="entry", metadata={"bar": 3, "close_timestamp_ns": stamp.value},
    ),)
    session.events = (
        NativeOrderEvent(stamp, 3, "fill", 1, order_id="entry"),
        NativeOrderEvent(session.idx[4], 4, "liquidate", 1),
    )
    session.fill_count, session.event_count = 1, 2
    command = OrderCommand(
        timestamp=stamp, action=OrderAction.PLACE, symbol="A", side=OrderSide.BUY,
        order_type=OrderType.MARKET, qty=1.0, order_id="entry",
    )
    if chronological:
        session.event_contract = EVENT_LIFECYCLE_V4_CHRONOLOGICAL
        session.chronology = ChronologicalOHLCV1(tuple(session.idx.asi8 - 1), "OHLC")
        session.retain_event_ledger, session.retain_terminal_orders = True, False
        session._chronology_liquidation = {
            "bar": 4, "prices": (104.0,), "positions": (1.0,),
            "pre_liquidation_equity": 1000.0, "close_timestamp_ns": session.idx[4].value,
        }
    result = public_result(session, commands=(command,))
    assert result.liquidation_bar == 2 and session.liquidation_bar == 4
    assert result.fills[0].timestamp == stamp
    assert result.fills[0].metadata["bar"] == 3
    assert result.metadata["compact_fill_ledger"].bar.tolist() == [3]
    assert result.metadata["command_report"].fill_bar.tolist() == [3]
    assert result.metadata["order_events"].bar.tolist() == [3, 4]
    assert result.metadata["order_events"].timestamp.tolist() == [stamp, session.idx[4]]
    assert result.margin.loc[stamp, "initial_margin"] == 51.5
    if chronological:
        assert result.metadata["chronological_liquidation_v1"] is session._chronology_liquidation
        assert result.metadata["chronology_lifecycle_v1"].bar.tolist() == [3, 4]
    audit = build_native_accounting_audit(result)
    assert audit.invariants["passed"]
    pd.testing.assert_index_equal(audit.ledger.index, result.equity.index.rename("timestamp"))
    assert audit.liquidation_report.bar.tolist() == [2]
    assert audit.liquidation_report.timestamp.tolist() == [session.idx[4]]
    assert_coordinates(result, session, 2, 5)


def test_canonical_trace_localizes_absolute_lifecycle_without_mutating_ledger():
    session = owner(2, 5)
    result = public_result(session)
    source = pd.DataFrame([
        {"bar": 3, "timestamp": session.idx[3], "order_id": "a", "lifecycle_order_status": "ACTIVE"},
        {"bar": 4, "timestamp": session.idx[4], "order_id": "a", "lifecycle_order_status": "CANCELED"},
    ])
    result.metadata["lifecycle_event_report_v1"] = source
    absolute = build_canonical_execution_trace(result)
    rows = absolute.trace[absolute.trace.event_kind == "LIFECYCLE"]
    assert rows.bar.tolist() == [1, 2]
    assert rows.timestamp_ns.tolist() == [session.idx[3].value, session.idx[4].value]
    assert source.bar.tolist() == [3, 4]
    result.metadata["lifecycle_event_report_v1"] = source.assign(bar=[1, 2])
    result.metadata["ledger_bar_coordinate"] = "window_local"
    local = build_canonical_execution_trace(result)
    assert local.fingerprint == absolute.fingerprint
