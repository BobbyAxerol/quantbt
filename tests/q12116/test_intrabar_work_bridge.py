"""Exact public dispatch body and closed fake native protocol, no finance."""
import ast
from contextlib import contextmanager, nullcontext
import importlib.util
from pathlib import Path
import sys
from types import SimpleNamespace as NS

import pytest

from quantbt.optimization.legacy_native_work import ROUTE_UNITS
from quantbt.optimization.work_capture import CaptureCapacityError, capture_actual_work

ROOT = Path(__file__).resolve().parents[2]
REV, REQUEST = 'a'*64, 'c'*64


def protocol(monkeypatch, **options):
    path = ROOT/'tests/q12116/test_package_wrapper_work.py'
    spec = importlib.util.spec_from_file_location('_intrabar_closed_protocol', path)
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    module, calls, Core, _ = helper.native(monkeypatch, **options)
    module.NativeExecutionRequestCore = type('UnusedGeneric', (), {})
    module.NativeIntrabarRequestCore = Core
    original = module.NativeActualWorkBatchCore.as_dict

    def as_dict(owner):
        raw = original(owner)
        for row in raw['rows']:
            row.update(route='INTRABAR', scoring_unit=ROUTE_UNITS['INTRABAR'])
        return raw

    monkeypatch.setattr(module.NativeActualWorkBatchCore, 'as_dict', as_dict)
    return module, calls, Core


def dispatch(core, *, profile=1, failure=None, prepare_error=None, required_only=False,
             overrides=None, signature=REQUEST):
    path = ROOT/'src/quantbt/backends/native_intrabar_rust.py'
    node = next(n for n in ast.parse(path.read_text()).body
                if isinstance(n, ast.FunctionDef) and n.name == 'run_rust_intrabar_kernel')
    request = NS(core=core, signature=signature)
    prepared = NS(request=request, output_profile=profile)

    def prepare(**kwargs):
        if prepare_error is not None:
            raise prepare_error
        prepared.preparation_kwargs = kwargs
        return prepared

    def adapt(**kwargs):
        if failure is not None:
            raise failure
        return kwargs

    from quantbt.backends import native_intrabar_multi_tp
    namespace = dict(__package__='quantbt.backends', IntrabarSizingMode=NS(UNITS='units'),
        prepare_rust_intrabar_request=prepare, _adapt_rust_intrabar_output=adapt,
        retained_intrabar_output=native_intrabar_multi_tp.retained_intrabar_output)
    module = ast.Module(body=[ast.ImportFrom(module='__future__',
        names=[ast.alias(name='annotations')], level=0), node], type_ignores=[])
    exec(compile(ast.fix_missing_locations(module), str(path), 'exec'), namespace)
    arguments = {arg.arg: None for arg, default in zip(node.args.kwonlyargs, node.args.kw_defaults)
                 if not required_only or default is None}
    arguments.update(overrides or {})
    return namespace[node.name], arguments


@pytest.mark.parametrize('enabled', [False, True])
def test_one_original_dictionary_dispatch_and_native_units(monkeypatch, enabled):
    _, calls, Core = protocol(monkeypatch)
    run, args = dispatch(Core())
    with capture_actual_work(run_id='intrabar', producer_revision=REV,
                             lineage=True, legacy=enabled) as capture:
        result = run(**args)
    assert calls == [('dictionary', ('work_capture',) if enabled else ())]
    assert result['payload']['final_equity'] == 998.4375
    assert result['prepared_request'].request.signature == REQUEST
    if enabled:
        row, = capture.legacy_snapshot().records
        assert row.closed and row.execution_crossings == 1 and row.execution_outcome == 'COMPLETE'
        native, = row.native_work.rows
        assert native.route == 'INTRABAR' and native.request_fingerprint == REQUEST
        assert native.account_starts == 1 and native.scored_bars == 3
        assert native.commands == native.fills == 2
    else:
        assert capture.legacy_snapshot() is None


@pytest.mark.parametrize('mode', ['absent', 'source', 'lineage'])
def test_disabled_identity_factory_stays_cold(monkeypatch, mode):
    _, calls, Core = protocol(monkeypatch)
    import quantbt.optimization.legacy_work_capture as bridge
    monkeypatch.setattr(bridge, 'direct_identity', lambda request: pytest.fail('disabled identity dispatched'))
    run, args = dispatch(Core())
    scope = nullcontext() if mode == 'absent' else capture_actual_work(
        run_id='disabled', producer_revision=REV, lineage=mode == 'lineage')
    with scope:
        run(**args)
    assert calls == [('dictionary', ())]


@pytest.mark.parametrize('enabled', [False, True])
@pytest.mark.parametrize('cancel', [False, True])
def test_native_exception_is_original_and_not_retried(monkeypatch, enabled, cancel):
    error = KeyboardInterrupt('cancel') if cancel else LookupError('execution')
    _, calls, Core = protocol(monkeypatch, failure=error)
    run, args = dispatch(Core())
    with capture_actual_work(run_id='error', producer_revision=REV, lineage=True, legacy=enabled) as capture:
        with pytest.raises(type(error)) as raised:
            run(**args)
    assert raised.value is error and len(calls) == 1
    if enabled:
        row, = capture.legacy_snapshot().records
        assert row.execution_outcome == ('CANCELLED' if cancel else 'FAILED')
        assert row.native_work.rows[0].account_starts == 1 and row.native_work.rows[0].scored_bars == 2
        assert row.native_work.rows[0].capture_complete
        assert error.quantbt_native_work_capture is not None


@pytest.mark.parametrize('enabled', [False, True])
def test_adaptation_error_keeps_raw_output_and_completed_native_work(monkeypatch, enabled):
    _, calls, Core = protocol(monkeypatch)
    error = ArithmeticError('adapter')
    run, args = dispatch(Core(), failure=error)
    with capture_actual_work(run_id='adapt', producer_revision=REV, lineage=True, legacy=enabled) as capture:
        with pytest.raises(ArithmeticError) as raised:
            run(**args)
    assert raised.value is error and len(calls) == 1
    assert error.quantbt_execution_complete is True
    assert error.quantbt_native_intrabar_output['final_equity'] == 998.4375
    if enabled:
        row, = capture.legacy_snapshot().records
        assert row.execution_outcome == 'COMPLETE' and row.native_work.rows[0].account_starts == 1
        assert row.post_execution_exception_type == 'builtins.ArithmeticError'
        assert error.quantbt_native_output_owner['final_equity'] == 998.4375


@pytest.mark.parametrize('primary', [False, True])
def test_snapshot_failure_preserves_primary_or_returned_raw_owner(monkeypatch, primary):
    first = LookupError('native') if primary else None
    second = ValueError('snapshot')
    _, calls, Core = protocol(monkeypatch, failure=first, read_failure=second)
    run, args = dispatch(Core())
    with capture_actual_work(run_id='snapshot', producer_revision=REV, lineage=True, legacy=True) as capture:
        with pytest.raises(type(first or second)) as raised:
            run(**args)
    assert raised.value is (first or second) and len(calls) == 1
    row, = capture.legacy_snapshot().records
    assert row.native_work_status == 'ERROR' and row.closed
    if not primary:
        assert second.quantbt_native_output_owner['final_equity'] == 998.4375


def test_old_capability_is_unavailable_not_zero_or_retry(monkeypatch):
    module, calls, Core = protocol(monkeypatch)
    monkeypatch.delattr(module, 'EXECUTION_ACTUAL_WORK_CAPTURE_SCHEMA_VERSION')
    run, args = dispatch(Core())
    with capture_actual_work(run_id='old', producer_revision=REV, lineage=True, legacy=True) as capture:
        run(**args)
    row, = capture.legacy_snapshot().records
    assert calls == [('dictionary', ())] and row.native_work is None
    assert row.native_work_status == 'UNAVAILABLE'


def test_bad_handshake_stops_before_native(monkeypatch):
    module, calls, Core = protocol(monkeypatch)
    module.EXECUTION_ACTUAL_WORK_CAPTURE_SCHEMA_VERSION = 2
    run, args = dispatch(Core())
    with capture_actual_work(run_id='bad', producer_revision=REV, lineage=True, legacy=True):
        with pytest.raises(ValueError, match='unsupported native actual-work'):
            run(**args)
    assert calls == []


def test_capacity_stops_second_dispatch(monkeypatch):
    _, calls, Core = protocol(monkeypatch)
    run, args = dispatch(Core())
    with capture_actual_work(run_id='capacity', producer_revision=REV, lineage=True, legacy=True,
                             maximum_records=1):
        run(**args)
        with pytest.raises(CaptureCapacityError, match='before dispatch'):
            run(**args)
    assert len(calls) == 1


@pytest.mark.parametrize('prepare', [False, True])
def test_preparation_or_score_profile_rejects_before_execution(monkeypatch, prepare):
    _, calls, Core = protocol(monkeypatch)
    error = ValueError('prepare') if prepare else None
    run, args = dispatch(Core(), profile=0, prepare_error=error)
    with capture_actual_work(run_id='preflight', producer_revision=REV, lineage=True, legacy=True) as capture:
        with pytest.raises(ValueError) as raised:
            run(**args)
    if prepare:
        assert raised.value is error
    assert calls == [] and capture.legacy_snapshot().records == ()


@pytest.mark.parametrize('enabled', [False, True])
@pytest.mark.parametrize('explicit', [False, True])
def test_optional_defaults_forwarding_and_original_buffer_custody(monkeypatch, enabled, explicit):
    _, calls, Core = protocol(monkeypatch)
    core = Core()
    original = core.execute

    def execute(**kwargs):
        core.raw = original(**kwargs)
        return core.raw

    core.execute = execute
    overrides = dict(fee_rate=0.0125, fixed_notional=123.0, reuse_request=False,
                     report_level='audit', qty_step=0.5) if explicit else {}
    run, args = dispatch(core, required_only=True, overrides=overrides)
    with capture_actual_work(run_id='defaults', producer_revision=REV, lineage=True, legacy=enabled):
        result = run(**args)
    preparation = result['prepared_request'].preparation_kwargs
    expected = dict(fee_rate=0.0, fixed_notional=0.0, reuse_request=True,
                    report_level='standard', qty_step=0.0, contract_size=1.0,
                    slippage_rate=0.0, sizing_mode='units', min_qty=0.0,
                    min_notional=0.0, tick_size=0.0, equity_fraction=0.0,
                    risk_fraction=0.0, session_tape=None, prepared_market=None)
    expected.update(overrides)
    assert all(preparation[key] == value for key, value in expected.items())
    for key in expected.keys() & result.keys():
        assert result[key] == expected[key]
    assert len(calls) == 1 and result['payload'] == core.raw
    assert result['payload']['fees'] is core.raw['fees']


def test_missing_extended_route_marker_is_unavailable(monkeypatch):
    module, calls, Core = protocol(monkeypatch)
    monkeypatch.delattr(module, 'EXECUTION_ACTUAL_WORK_ROUTE_UNITS_V1')
    run, args = dispatch(Core())
    with capture_actual_work(run_id='route-missing', producer_revision=REV, lineage=True, legacy=True) as capture:
        run(**args)
    row, = capture.legacy_snapshot().records
    assert calls == [('dictionary', ())] and row.closed
    assert row.native_work is None and row.native_work_status == 'UNAVAILABLE'


@pytest.mark.parametrize('marker', [(), [], (('GENERIC_EXECUTION', ROUTE_UNITS['GENERIC_EXECUTION']),)])
def test_invalid_extended_route_marker_stops_before_native(monkeypatch, marker):
    module, calls, Core = protocol(monkeypatch)
    module.EXECUTION_ACTUAL_WORK_ROUTE_UNITS_V1 = marker
    run, args = dispatch(Core())
    with capture_actual_work(run_id='route-invalid', producer_revision=REV, lineage=True, legacy=True) as capture:
        with pytest.raises(ValueError, match='route/unit handshake'):
            run(**args)
    row, = capture.legacy_snapshot().records
    assert calls == [] and row.closed and row.execution_crossings == 0
    assert row.native_work_status == 'ERROR'


def test_mismatched_wrapper_identity_stops_before_native(monkeypatch):
    _, calls, Core = protocol(monkeypatch)
    run, args = dispatch(Core(), signature='f'*64)
    with capture_actual_work(run_id='identity', producer_revision=REV, lineage=True, legacy=True) as capture:
        with pytest.raises(ValueError, match='request fingerprint mismatch'):
            run(**args)
    assert calls == [] and capture.legacy_snapshot().records == ()
