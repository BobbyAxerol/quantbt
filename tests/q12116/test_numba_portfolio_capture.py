"""Literal fake dispatchers only: no account engines, njit helpers or compilation."""
import asyncio
import copy
from dataclasses import FrozenInstanceError, replace
import pickle
import sys
from threading import Thread

import numpy as np
import pytest

from quantbt.optimization import numba_portfolio_capture as c
from quantbt.optimization.work_capture import capture_actual_work, CaptureCapacityError, work_span
from quantbt.optimization.work_lineage import task_scope
from quantbt.backends.numba_portfolio_observation import (
    observe_numba_portfolio_backend, activate_numba_portfolio,
)


def scope(**options):
    return capture_actual_work(run_id="literal-portfolio", producer_revision="d" * 64,
        lineage=True, numba_portfolio=True, **options)


def inputs(kind="fixed"):
    values = dict(n_bars=1, n_syms=1, highs=np.array([[101.]]), lows=np.array([[99.]]),
        closes=np.array([[100.]]), funding_rates=np.zeros((1, 1)), is_funding_bar=np.zeros(1, dtype=bool),
        init_capital=20000., leverages=np.array([3.]), maint_ratio=.005, fee_rate=.0004,
        slippage_rate=0., contract_sizes=np.ones(1), use_funding=True, tradable=np.ones((1, 1), dtype=bool),
        qty_steps=np.zeros(1), min_qtys=np.zeros(1), min_notionals=np.zeros(1),
        funding_paid=np.zeros(1), attribution=np.zeros((1, 1, 4)))
    if kind == "fixed":
        values["target_pos"] = np.zeros((1, 1))
    else:
        values.update(raw_signals=np.zeros((1, 1)), allocs=np.ones(1), sizing_mode_id=0,
            portfolio_mode_id=0, use_pyramiding=False, exposure_scalar=1., beta=np.ones(1), inv_vol=np.ones((1, 1)))
    return values


def config():
    return dict(timestamps_ns=np.array([0], dtype="int64"), symbols=("BTC",), output_kind="full_result",
        trading_days=None, base_currency="USD", report_level="full", asset_type="futures",
        sizing_mode="fixed", portfolio_mode="longshort", caller_contract="native_portfolio_v1")


def ready(work):
    work[:] = [1, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0]


@observe_numba_portfolio_backend
def backend(delegate, *, kind="fixed", preparation=None, adapter=None, values=None, metadata=None):
    handle = activate_numba_portfolio()
    if preparation is not None:
        raise preparation
    if handle is not None:
        handle.configure(**(config() if metadata is None else metadata))
    result = (delegate if handle is None else handle.kernel(delegate, kind=kind))(
        **(inputs(kind) if values is None else values))
    if adapter is not None:
        raise adapter
    return result


@pytest.mark.parametrize("kind", ["fixed", "equity"])
def test_once_fresh_detached_tuple_and_lineage(kind):
    calls, returned = [], (np.array([5.]),)
    def fake(**kwargs):
        calls.append(kwargs); ready(kwargs["work"]); return returned
    values = inputs(kind)
    with scope() as owner:
        with task_scope("candidate_is"), work_span("strategy_evaluation", "literal.portfolio"):
            assert backend(fake, kind=kind, values=values) is returned
            assert backend(fake, kind=kind) is returned
    snapshot = owner.numba_portfolio_snapshot()
    row = snapshot.records[0]
    assert row.task_ids == (1,) and row.parent_span_id == 1 and row.closed
    assert row.dispatches == 1 and row.dispatch_outcome == "COMPLETE" and row.owner.kernel_returned
    assert all(calls[0][key] is value for key, value in values.items())
    assert calls[0]["work"] is not calls[1]["work"] and row.owner.values == row.raw_owner_words
    calls[0]["work"][:] = 0
    assert row.owner.values[0] == 1 and snapshot.capture_closed
    assert copy.deepcopy(snapshot) == pickle.loads(pickle.dumps(snapshot)) == snapshot
    with pytest.raises(FrozenInstanceError): row.dispatches = 0
    metadata = snapshot.metadata(); metadata["records"][0]["raw_owner_words"][0] = 99
    assert row.raw_owner_words[0] == 1 and metadata["native_boundary_calls"] is metadata["scored_bars"] is None
    assert not metadata["six_counter_complete"] and not metadata["full_study_qualified"]


def test_off_is_cold_even_when_optimizer_module_is_absent(monkeypatch):
    def forbidden(*args, **kwargs): raise AssertionError("disabled capture executed")
    monkeypatch.setattr(c, "_request_digest", forbidden)
    monkeypatch.setattr(c, "new_numba_portfolio_work", forbidden)
    calls = []
    def fake(**kwargs): calls.append(kwargs); return 7
    with monkeypatch.context() as patch:
        patch.delitem(sys.modules, "quantbt.optimization.work_capture")
        assert backend(fake) == 7
        assert "quantbt.optimization.work_capture" not in sys.modules
    with capture_actual_work(run_id="off", producer_revision="d" * 64, lineage=True) as owner:
        assert backend(fake) == 7
    assert owner.numba_portfolio_snapshot() is None and all("work" not in call for call in calls)


def test_preparation_capacity_and_nested_reject_before_mutation():
    events = []
    @observe_numba_portfolio_backend
    def prepare():
        events.append(True)
        backend(lambda **kwargs: None)
    with scope(maximum_records=1) as owner:
        with pytest.raises(RuntimeError, match="nested"): prepare()
        with pytest.raises(CaptureCapacityError): prepare()
    row, = owner.numba_portfolio_snapshot().records
    assert events == [True] and row.dispatches == 0 and row.request_sha256 is row.owner is None
    assert row.preparation_exception_type == "builtins.RuntimeError" and row.owner_status == "UNKNOWN"


@pytest.mark.parametrize("error", [ValueError("dispatch"), KeyboardInterrupt("interrupt")])
def test_original_error_prefix_frozen_before_later_success(error):
    def fake(**kwargs):
        kwargs["work"][:] = [1, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]
        raise error
    with scope() as owner:
        with pytest.raises(type(error)) as caught: backend(fake)
        assert backend(lambda **kw: (ready(kw["work"]), "later"))[-1] == "later"
    row = owner.numba_portfolio_snapshot().records[0]
    assert caught.value is error and row.owner.values[2:4] == (1, 0)
    assert row.dispatch_outcome == ("FAILED" if isinstance(error, Exception) else "CANCELLED")


def test_adapter_failure_has_original_tuple_then_releases():
    returned, error, handles = (np.ones(1),), LookupError("adaptation"), []
    def fake(**kwargs):
        handles.append(activate_numba_portfolio()); ready(kwargs["work"]); return returned
    with scope() as owner:
        with pytest.raises(LookupError) as caught: backend(fake, adapter=error)
    row, = owner.numba_portfolio_snapshot().records
    assert caught.value is error and error.quantbt_numba_portfolio_original_return is returned
    assert row.owner.kernel_returned and row.adapter_exception_type == "builtins.LookupError"
    assert handles[0]._work is handles[0]._configuration is handles[0]._return_owner is None


@pytest.mark.parametrize("dispatch_error", [None, RuntimeError("original")])
def test_unknown_owner_preserves_raw_error_and_original_return(dispatch_error):
    returned = (np.zeros(1),)
    def fake(**kwargs):
        ready(kwargs["work"]); kwargs["work"][15] = 1
        if dispatch_error is not None: raise dispatch_error
        return returned
    with scope() as owner:
        with pytest.raises(ValueError if dispatch_error is None else RuntimeError) as caught: backend(fake)
    row, = owner.numba_portfolio_snapshot().records
    assert row.owner is None and row.raw_owner_words[15] == 1 and row.owner_status == "UNKNOWN"
    assert row.owner_error_type == "builtins.ValueError" and row.closed
    if dispatch_error is None:
        assert caught.value.quantbt_numba_portfolio_original_return is returned
    else:
        assert caught.value is dispatch_error and any("finalize failed" in n for n in dispatch_error.__notes__)


@pytest.mark.parametrize("kind", ["fixed", "equity"])
def test_identity_every_supplied_field_and_output_profile(kind):
    values, metadata = inputs(kind), config()
    baseline = c._request_digest(kind, values, metadata)
    for name, value in values.items():
        changed = dict(values)
        if name in ("n_bars", "n_syms"):
            changed[name] = 2
            with pytest.raises(ValueError): c._request_digest(kind, changed, metadata)
            continue
        changed[name] = not value if type(value) is bool else value + 1
        assert c._request_digest(kind, changed, metadata) != baseline, name
    for name, value in metadata.items():
        changed = dict(metadata)
        changed[name] = (value + 1 if type(value) is np.ndarray else ("ETH",) if name == "symbols"
            else "standard" if name == "report_level" else "EUR" if name == "base_currency"
            else "changed")
        if name in ("output_kind", "trading_days"):
            changed.update(output_kind="scalar_score", trading_days=252)
        assert c._request_digest(kind, values, changed) != baseline, name
    assert c._request_digest(kind, dict(reversed(list(values.items()))), metadata) == baseline
    for name in ("attribution", "funding_paid"):
        omitted = dict(values); omitted.pop(name)
        explicit = dict(omitted, **{name: None})
        assert len({baseline, c._request_digest(kind, omitted, metadata), c._request_digest(kind, explicit, metadata)}) == 3
    assert c._request_digest(kind, values, dict(metadata, base_currency=None)) != baseline


def test_legacy_profile_retains_exact_declaration_and_unknown_numeraire():
    metadata = dict(config(), report_level="legacy_full", base_currency=None,
        caller_contract="legacy_portfolio_v1")
    def fake(**kwargs): ready(kwargs["work"]); return ()
    with scope() as owner:
        assert backend(fake, metadata=metadata) == ()
    row, = owner.numba_portfolio_snapshot().records
    assert row.request_sha256 == c._request_digest("fixed", inputs(), metadata)
    assert row.request_sha256 != c._request_digest("fixed", inputs(), dict(metadata, report_level="full"))
    assert row.request_sha256 != c._request_digest("fixed", inputs(), dict(metadata, base_currency="USD"))


@pytest.mark.parametrize("changes", [dict(timestamps_ns=np.array([0.0])), dict(symbols="BTC"),
    dict(symbols=()), dict(symbols=("BTC", "BTC")), dict(timestamps_ns=np.array([[0]], dtype="int64"))])
def test_configuration_rejects_bad_clock_or_symbols_before_dispatch(changes):
    with scope() as owner:
        with pytest.raises((TypeError, ValueError)):
            backend(lambda **kw: pytest.fail("invalid preparation dispatched"), metadata=dict(config(), **changes))
    assert owner.numba_portfolio_snapshot().records[0].dispatches == 0


@pytest.mark.parametrize("words", [np.zeros(16), np.zeros(15, dtype="uint64"),
    np.array([1, 1] + [0] * 14, dtype="uint64")])
def test_nonfresh_or_wrong_buffer_never_reaches_original(monkeypatch, words):
    monkeypatch.setattr(c, "new_numba_portfolio_work", lambda: words)
    with scope() as owner:
        with pytest.raises(ValueError): backend(lambda **kw: pytest.fail("invalid buffer dispatched"))
    row, = owner.numba_portfolio_snapshot().records
    assert row.request_sha256 is not None and row.dispatches == 0 and row.owner is None


@pytest.mark.parametrize("bad", [np.zeros((1, 1), dtype=object), np.zeros((1, 1), dtype=complex), np.zeros((2, 1)),
    np.zeros((1, 1), dtype=np.dtype("float64").newbyteorder("S")), np.zeros((2, 2))[:, ::2]])
def test_bad_arrays_and_unknown_keywords_never_dispatch(bad):
    calls = []
    with scope() as owner:
        with pytest.raises((ValueError, TypeError)): backend(lambda **kw: calls.append(kw), values=dict(inputs(), highs=bad))
        with pytest.raises(ValueError): backend(lambda **kw: calls.append(kw), values=dict(inputs(), surprise=np.zeros(1)))
    assert not calls and all(row.dispatches == 0 for row in owner.numba_portfolio_snapshot().records)


def test_owner_scope_once_only_live_reads_and_stale_handle():
    errors, handles = [], []
    @observe_numba_portfolio_backend
    def exercise():
        h = activate_numba_portfolio(); handles.append(h); h.configure(**config())
        assert activate_numba_portfolio() is h
        with pytest.raises(RuntimeError): h.configure(**config())
        def foreign():
            try: h.row()
            except RuntimeError as error: errors.append(error)
        thread = Thread(target=foreign); thread.start(); thread.join()
        with task_scope("candidate_is"), pytest.raises(RuntimeError): h.row()
        pid = owner._pid; owner._pid = -1
        try:
            with pytest.raises(RuntimeError): h.row()
        finally: owner._pid = pid
        async def other_task():
            with pytest.raises(RuntimeError): h.row()
        asyncio.run(other_task())
        def fake(**kwargs):
            with pytest.raises(RuntimeError): owner.numba_portfolio_snapshot()
            with pytest.raises(RuntimeError): h.collector.close()
            ready(kwargs["work"]); return ()
        assert h.kernel(fake, kind="fixed")(**inputs()) == ()
        with pytest.raises(RuntimeError): h.kernel(fake, kind="equity")(**inputs("equity"))
    with scope() as owner:
        with task_scope("candidate_is"): exercise()
    assert len(errors) == 1
    with pytest.raises(RuntimeError): handles[0].row()


def test_record_guard_does_not_turn_missing_owner_into_zero():
    row = c.NumbaPortfolioRecord(1, (), None)
    with pytest.raises(ValueError): replace(row, owner=object())
    with pytest.raises(ValueError): replace(row, dispatches=1, dispatch_outcome="COMPLETE", request_sha256="0" * 64, closed=True)
    with pytest.raises(ValueError): c.NumbaPortfolioCaptureSnapshot("r", "d" * 64, (object(),), True)
    assert row.owner is None and row.owner_status == "UNKNOWN" and row.raw_owner_words is None
