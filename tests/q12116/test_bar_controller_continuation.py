"""Pure transport controls: the native stub never creates a financial account."""
from dataclasses import replace
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from quantbt.backends import native_bar_controller as c
from quantbt.backends._native_event_rust import RustReactiveSessionAdapter
from quantbt.backends.native_reactive_window import ReactiveWindowV1
from quantbt.core.bar_input_stream import BarInputPolicyV1
from quantbt.core.close_ingress import CloseIngressOHLCV1
from quantbt.core.constraints import QuantityConstraints
from quantbt.core.event_chronology_contract import ChronologicalOHLCV1
from quantbt.core.event_contracts import get_event_clock_contract
from quantbt.preparation.models import PreparedMarket


def market(n):
    stamps = np.arange(1, n + 1, dtype=np.int64) * 60_000_000_000
    values = np.full((n, 1), 100.)
    return PreparedMarket(stamps, ("X",), *(values.copy() for _ in range(5)),
        np.zeros((n, 1)), np.zeros(n, dtype=np.bool_), "synthetic")


def profile(n, kind=ChronologicalOHLCV1):
    return kind(tuple(int(v - 30_000_000_000) for v in market(n).timestamps_ns), "OHLC")


class InputOnlyNative:
    """Models receipts only. No positions, matching, fees or account arithmetic."""
    def __init__(self, inputs):
        self.inputs = inputs
        self.generation = 0
        self.at = None
        self.finalized = False
        self.fail = False
        self.bad_projection = False
        self.admission = None
        self.calls = []

    def begin_bar_inputs_v1(self, bars, cells):
        self.calls.append("begin")
        self.policy = BarInputPolicyV1(bars, cells)

    def append_bar_inputs_v1(self, prepared, opening, path, notional, bundle, end, capacity, expected):
        self.calls.append("append")
        if self.fail or expected != self.generation or self.finalized:
            raise ValueError("native pre-admission refusal")
        old = self.inputs.market.n_bars
        self.inputs = SimpleNamespace(market=prepared, chronology=profile(end, type(self.inputs.chronology)))
        self.generation += 1
        self.admission = dict(generation=self.generation, previous_range=(0, old), market_range=(0, end),
            source_bars_added=end - old, admitted_bars_added=end - old,
            committed_through=self.at, input_identity="b" * 64)

    def bar_input_status_v1(self):
        work = dict(committed_bars=0 if self.at is None else self.at + 1,
            scored_bars=0 if self.at is None else self.at, original_nonzero_fills=0,
            committed_batch_submitted_commands=0)
        return dict(schema="quantbt.native_event.bar_input_status.v1", root_identity="a" * 64,
            input_identity="b" * 64, generation=self.generation,
            market_range=(0, self.inputs.market.n_bars), source_bars=self.inputs.market.n_bars,
            source_symbols=1, committed_through=self.at, finalized=self.finalized,
            cumulative_work=work, physical_suffix_work=work, inherited_work=None,
            last_admission=self.admission)

    def bar_input_columns_v1(self):
        m = self.inputs.market
        out = dict(schema="quantbt.native_event.bar_input_columns.v1", market_range=(0, m.n_bars),
            source_bars=m.n_bars, source_symbols=1, maximum_bars=self.policy.maximum_bars,
            maximum_market_cells=self.policy.maximum_market_cells, path="OHLC",
            contract_code=c.wire_binding(self.inputs.chronology)[1], capacity=None,
            timestamps_ns=m.timestamps_ns, funding=m.funding_rates, funding_mask=m.funding_event_mask,
            opening_ns=np.asarray(self.inputs.chronology.opening_ns, dtype=np.int64))
        out.update({n: getattr(m, n).ravel() for n in c._PRICES if n != "funding_rates"})
        if self.bad_projection:
            out["closes"] = np.full(m.n_bars, 99.)
        return out

    def finalize_bar_inputs_v1(self):
        if self.at != self.inputs.market.n_bars - 1:
            raise ValueError("unprocessed inputs")
        self.finalized = True


@pytest.fixture
def owner(monkeypatch):
    obj = RustReactiveSessionAdapter.__new__(RustReactiveSessionAdapter)
    obj.closed = obj.poisoned = False
    obj.symbols = ["X"]
    obj.chronology = profile(2)
    obj.event_contract = get_event_clock_contract(obj.chronology)
    obj.contract_sizes = obj.leverages = np.ones(1)
    obj.fee_rates = np.zeros(1)
    obj.constraints = QuantityConstraints(("X",), np.zeros(1), np.zeros(1), np.zeros(1))
    obj.initial_capital = 1000.
    obj.maintenance_ratio = obj.slippage = 0.
    obj.use_funding = True
    obj.liquidation_execution = None
    for name in ("retain_terminal_orders", "retain_fill_ledger", "retain_event_ledger",
                 "emit_context_fills", "emit_context_events", "emit_context_active_orders",
                 "emit_context_positions", "emit_context_margin"):
        setattr(obj, name, True)
    obj.scalar_score = False
    obj.native_order_ambiguity_capture_limit = None
    obj.processed_bar = -1
    obj.window = ReactiveWindowV1.resolve(2)
    obj._chronology_projection = SimpleNamespace(capacity_policy=False)
    obj._module = SimpleNamespace(FullPreparedMarketCore=lambda *args: PreparedMarket(
        args[0], ("X",), *args[1:], "synthetic"))
    obj._core = InputOnlyNative(SimpleNamespace(market=market(2), chronology=obj.chronology))
    obj.prepared_market_core = object()
    for name in c._PATHS:
        setattr(obj, name, np.zeros((2, 1) if name == "pos_path" else 2))
    prepared = market(2)
    inputs = c._prepare(obj, prepared, obj.chronology, BarInputPolicyV1(8, 8))
    c._publish(obj, inputs, obj.prepared_market_core)
    obj._bar_input_configuration_identity = c.configuration_identity(obj)
    monkeypatch.setattr(c, "require_support", lambda native: None)
    return obj


def test_begin_freezes_reporting_input_without_financial_step(owner):
    status = owner.begin_bar_inputs(BarInputPolicyV1(8, 8))
    assert status.committed_through is None and owner._core.calls == ["begin"]
    for name in c._PRICES:
        array = getattr(owner._bar_input_controller.inputs.market, name)
        with pytest.raises(ValueError):
            array.setflags(write=True)


def test_append_preserves_retained_prefix_and_pending_python_identities(owner):
    owner.begin_bar_inputs(BarInputPolicyV1(8, 8))
    owner.equity_path[:] = [1000., 999.]
    owner.processed_bar = owner._core.at = 1
    pending = object()
    owner.scheduled = {2: [pending]}
    state = object()
    owner._chronology_projection.states = {7: state}
    old_inputs = owner.market_arrays
    result = owner.append_bar_inputs(market(4), profile(4), expected_generation=0)
    assert result.generation == 1 and result.committed_through == 1
    assert owner.equity_path.tolist() == [1000., 999., 0., 0.]
    assert owner.scheduled[2][0] is pending and owner._chronology_projection.states[7] is state
    assert owner.market_arrays is not old_inputs and owner._core.calls == ["begin", "append"]
    assert len(owner.idx) == owner.window.end == len(owner.result_idx) == 4
    assert len(owner._bar_input_controller.receipts) == 1


@pytest.mark.parametrize("reason", ["native", "stale", "path", "contract", "symbols", "bounds", "generation_bool"])
def test_refused_append_leaves_old_callback_projection_usable(owner, reason):
    owner.begin_bar_inputs(BarInputPolicyV1(4, 4))
    before = (owner.idx, owner.market_arrays, owner.equity_path, owner.prepared_market_core)
    m, p, generation = market(3), profile(3), 0
    if reason == "native": owner._core.fail = True
    if reason == "stale": generation = 1
    if reason == "path": p = replace(p, path="OLHC")
    if reason == "contract": p = profile(3, CloseIngressOHLCV1)
    if reason == "symbols": m = replace(m, symbols=("OTHER",))
    if reason == "bounds": m, p = market(5), profile(5)
    if reason == "generation_bool": generation = True
    with pytest.raises((ValueError, TypeError)):
        owner.append_bar_inputs(m, p, expected_generation=generation)
    assert all(a is b for a, b in zip(before,
        (owner.idx, owner.market_arrays, owner.equity_path, owner.prepared_market_core), strict=True))
    assert not owner.poisoned and owner.bar_input_status().generation == 0


def test_committed_native_projection_mismatch_poisoned_and_retained(owner):
    owner.begin_bar_inputs(BarInputPolicyV1(8, 8))
    owner._core.bad_projection = True
    old = owner.market_arrays
    with pytest.raises(RuntimeError, match="bits differ") as caught:
        owner.append_bar_inputs(market(3), profile(3), expected_generation=0)
    assert owner.poisoned and owner.market_arrays is old
    assert caught.value.quantbt_partial_owner is owner
    assert caught.value.quantbt_committed_input_receipt["generation"] == 1


@pytest.mark.parametrize("mutation", ["fee", "lot", "retention"])
def test_changed_constructor_configuration_refused_before_arm(owner, mutation):
    if mutation == "fee": owner.fee_rates = np.array([.01])
    if mutation == "lot": owner.constraints.qty_step[0] = .01
    if mutation == "retention": owner.retain_fill_ledger = False
    with pytest.raises(ValueError, match="economics/retention"):
        owner.begin_bar_inputs(BarInputPolicyV1(8, 8))
    assert owner._core.calls == []


@pytest.mark.parametrize("capture", ["_executed_outcome_capture", "native_order_ambiguity_capture_limit"])
def test_fixed_input_capture_cannot_be_relabelled_as_stream(owner, capture):
    setattr(owner, capture, True if capture.startswith("_") else 64)
    with pytest.raises(NotImplementedError, match="provenance"):
        owner.begin_bar_inputs(BarInputPolicyV1(8, 8))
    assert owner._core.calls == []


def test_unprocessed_stream_cannot_reduce_zero_nav_or_finalize(owner):
    owner.begin_bar_inputs(BarInputPolicyV1(8, 8))
    with pytest.raises(ValueError, match="process all"):
        c.prepare_result(owner)
    with pytest.raises(ValueError, match="unprocessed"):
        owner.finalize_bar_inputs()
    assert not owner.poisoned
    owner.processed_bar = owner._core.at = 1
    status = owner.finalize_bar_inputs()
    metadata = c.prepare_result(owner)
    assert status.finalized and metadata["input_finalized"]
    assert metadata["financial_or_action_completion_inferred"] is False
    assert metadata["durable_callback_restore"] is False
    assert metadata["automatic_closed_outcomes_certified"] is False


@pytest.mark.parametrize("bar", [True, -1, 2, 2.0])
def test_invalid_stream_step_refused_before_native_work(owner, bar):
    owner.begin_bar_inputs(BarInputPolicyV1(8, 8))
    with pytest.raises((ValueError, TypeError)):
        owner.process_bar(bar)
    assert owner._core.calls == ["begin"] and not owner.poisoned


@pytest.mark.parametrize("first,end", [(0, 3), (True, 2), (1, 1), (-1, 1)])
def test_invalid_stream_batch_refused_before_native_work(owner, first, end):
    owner.begin_bar_inputs(BarInputPolicyV1(8, 8))
    with pytest.raises((ValueError, TypeError)):
        owner.process_static_batch(first, end)
    assert owner._core.calls == ["begin"] and not owner.poisoned
