"""Exact wrapper source plus fake closed native protocol; no financial execution."""
import ast
from copy import deepcopy
from dataclasses import replace
import inspect
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace as NS

import numpy as np
import pytest

from quantbt.backends._native_market_work import execute_market_request
from quantbt.optimization.legacy_native_bridge import prepare_native_work, scenario_request_fingerprints
from quantbt.optimization.legacy_native_work import ROUTE_UNITS
from quantbt.optimization.legacy_work_capture import LegacyRequestIdentity, scenario_identity
from quantbt.optimization.work_capture import CaptureCapacityError, capture_actual_work

ROOT = Path(__file__).resolve().parents[2]
REV, REQUEST = 'a'*64, 'b'*64
FINGERPRINTS = ('c'*64, 'd'*64)
WRAPPERS = ('run_portfolio_target_market', 'run_shared_portfolio_target_market',
            'run_atomic_package_market', 'run_bounded_package_market', 'run_bounded_package_market_scenarios')


def native(monkeypatch, *, old=False, failure=None, read_failure=None, duplicate=False):
    calls = []
    fingerprints = (FINGERPRINTS[0],)*2 if duplicate else FINGERPRINTS
    module = ModuleType('_quantbt_native')
    module.EXECUTION_ACTUAL_WORK_CAPTURE_SCHEMA_VERSION = 1
    module.EXECUTION_ACTUAL_WORK_ROUTE_UNITS_V1 = tuple(ROUTE_UNITS.items())
    if not old:
        module.PACKAGE_SCENARIO_ACTUAL_WORK_SCHEMA_VERSION = 1

    class Batch:
        def __init__(self, value): self.value = value
        def as_dict(self):
            if read_failure is not None: raise read_failure
            return deepcopy(self.value)

    class Capsule:
        def __init__(self, max_rows): self.max_rows, self.value = max_rows, None
        def snapshot(self): return Batch(self.value)

    def observe(capsule, values, *, scenarios=False):
        rows = []
        for i, fingerprint in enumerate(values):
            rows.append(dict(input_ordinal=i, output_ordinal=None if failure else i,
                request_fingerprint=fingerprint, route='GENERIC_EXECUTION', runtime_id=None,
                runtime_generation=None, candidate_id=None, fold_id=None, scenario_id=i if scenarios else None,
                received=True, outcome='NATIVE_ERROR' if failure else 'NATIVE_SUCCESS',
                native_status='FAILED' if failure else 'COMPLETE', native_capture_complete=True,
                progress_valid=True, scoring_unit=ROUTE_UNITS['GENERIC_EXECUTION'],
                capture_status='COMPLETE', capture_complete=True, unavailable_reason=None,
                account_starts=1, entered_scoring_bars=3, scored_bars=2 if failure else 3,
                opening_baseline_observations=1, commands=2, fills=2,
                last_entered_bar=2, last_completed_bar=1 if failure else 2))
        capsule.value = dict(schema='quantbt.execution.actual_work_capture.v1',
            probe_schema='quantbt.execution.actual_work.v1', call_id=11,
            call_status='FAILED' if failure else 'COMPLETE', capture_status='COMPLETE',
            capture_complete=True, invalid_reason=None, expected_rows=len(rows), received_rows=len(rows), rows=rows)

    class Generic:
        fingerprint = FINGERPRINTS[0]
        def execute(self, **kwargs):
            calls.append(('dictionary', tuple(kwargs)))
            if kwargs: observe(kwargs['work_capture'], (self.fingerprint,))
            if failure is not None: raise failure
            return dict(final_equity=998.4375, fees=np.array([1.5625]))
        def execute_typed(self, **kwargs):
            raise AssertionError('wrapper must retain its original dictionary execution')

    class Scenario:
        scenario_count = 2
        request_fingerprints = list(fingerprints)
        def execute(self, **kwargs):
            calls.append(('dictionary', tuple(kwargs)))
            if kwargs: observe(kwargs['work_capture'], fingerprints, scenarios=True)
            if failure is not None: raise failure
            return dict(scenario_id=np.arange(2, dtype=np.uint64), fingerprint_width=32,
                request_fingerprint_bytes=np.frombuffer(bytes.fromhex(''.join(fingerprints)), dtype=np.uint8).copy(),
                final_equity=np.array([998.4375, 998.4375]))

    module.NativeExecutionRequestCore = Generic
    module.NativePackageScenarioBatchCore = Scenario
    for name in ('NativeTargetExecutionRequestCore', 'NativeSharedPortfolioTargetRequestCore', 'NativeIntrabarRequestCore'):
        setattr(module, name, type(name, (), {}))
    module.NativeActualWorkCaptureCore, module.NativeActualWorkBatchCore = Capsule, Batch
    monkeypatch.setitem(sys.modules, '_quantbt_native', module)
    return module, calls, Generic, Scenario


@pytest.mark.parametrize('scenario', [False, True])
@pytest.mark.parametrize('enabled', [False, True])
def test_original_dictionary_once_and_complete_detached_work(monkeypatch, scenario, enabled):
    _, calls, Generic, Scenario = native(monkeypatch)
    request = NS(core=Scenario() if scenario else Generic(), signature=REQUEST, workload='literal')
    with capture_actual_work(run_id='wrapper', producer_revision=REV, legacy=enabled, lineage=True) as capture:
        result = execute_market_request(request, ['A', 'B'], NS, scenarios=scenario)
    assert calls == [('dictionary', ('work_capture',) if enabled else ())]
    assert result.request_signature == REQUEST and result.symbols == ('A', 'B')
    snapshot = capture.legacy_snapshot()
    if not enabled:
        assert snapshot is None
    else:
        row = snapshot.records[0]
        assert row.closed and row.execution_crossings == 1 and row.native_work.capture_complete
        assert len(row.native_work.rows) == (2 if scenario else 1)
        assert row.raw_rows is None
        assert all(r.account_starts == 1 and r.commands == r.fills == 2 for r in row.native_work.rows)
        saved = deepcopy(snapshot.metadata())
        result.payload['final_equity'] = 0
        assert snapshot.metadata() == saved


def test_old_scenario_wheel_is_explicitly_unavailable_not_a_fake_single_account(monkeypatch):
    _, calls, _, Scenario = native(monkeypatch, old=True)
    with capture_actual_work(run_id='old', producer_revision=REV, legacy=True, lineage=True) as capture:
        execute_market_request(NS(core=Scenario(), signature=REQUEST, workload='literal'), ['A'], NS, scenarios=True)
    row = capture.legacy_snapshot().records[0]
    assert calls == [('dictionary', ())] and row.native_work is None
    assert row.native_work_status == 'UNAVAILABLE'
    assert row.native_work_unavailable_reason == 'PACKAGE_SCENARIO_NATIVE_CAPABILITY_UNAVAILABLE'
    assert capture.legacy_snapshot().metadata()['records'][0]['native_account_starts'] is None


def test_older_generic_owner_executes_once_with_explicit_missing_route_capability(monkeypatch):
    module, calls, Generic, _ = native(monkeypatch)
    del module.EXECUTION_ACTUAL_WORK_ROUTE_UNITS_V1
    with capture_actual_work(run_id='old-generic', producer_revision=REV, legacy=True, lineage=True) as capture:
        execute_market_request(NS(core=Generic(), signature=REQUEST, workload='literal'), ['A'], NS)
    assert calls == [('dictionary', ())]
    row = capture.legacy_snapshot().records[0]
    assert row.native_work is None and row.native_work_status == 'UNAVAILABLE'
    assert row.native_work_unavailable_reason == 'NATIVE_CAPABILITY_UNAVAILABLE'


def test_advertised_malformed_generic_route_is_not_a_missing_capability(monkeypatch):
    module, calls, Generic, _ = native(monkeypatch)
    module.EXECUTION_ACTUAL_WORK_ROUTE_UNITS_V1 = (('GENERIC_EXECUTION', 'WRONG_UNIT'),)
    with capture_actual_work(run_id='bad-generic', producer_revision=REV, legacy=True, lineage=True):
        with pytest.raises(ValueError, match='route/unit'):
            execute_market_request(NS(core=Generic(), signature=REQUEST, workload='literal'), ['A'], NS)
    assert calls == []


def test_duplicate_requests_keep_two_original_scenario_identities(monkeypatch):
    _, _, _, Scenario = native(monkeypatch, duplicate=True)
    request = NS(core=Scenario(), signature=REQUEST, workload='literal')
    with capture_actual_work(run_id='duplicates', producer_revision=REV, legacy=True, lineage=True) as capture:
        execute_market_request(request, ['A'], NS, scenarios=True)
    rows = capture.legacy_snapshot().records[0].native_work.rows
    assert [r.scenario_id for r in rows] == [0, 1]
    assert rows[0].request_fingerprint == rows[1].request_fingerprint


@pytest.mark.parametrize('field,value', [('scenario_count', True), ('scenario_count', 65_537),
    ('scenario_count', 1), ('request_fingerprints', ['BAD', FINGERPRINTS[1]]), ('request_fingerprints', iter(FINGERPRINTS))])
def test_invalid_native_scenario_roster_fails_before_execution(monkeypatch, field, value):
    _, calls, _, Scenario = native(monkeypatch)
    receiver = Scenario()
    setattr(receiver, field, value)
    with capture_actual_work(run_id='bad-roster', producer_revision=REV, legacy=True, lineage=True):
        with pytest.raises(ValueError):
            execute_market_request(NS(core=receiver, signature=REQUEST, workload='literal'), ['A'], NS, scenarios=True)
    assert calls == []


@pytest.mark.parametrize('marker', [True, 0, 2, '1'])
def test_unknown_scenario_capability_is_rejected_before_finance(monkeypatch, marker):
    module, calls, _, Scenario = native(monkeypatch)
    module.PACKAGE_SCENARIO_ACTUAL_WORK_SCHEMA_VERSION = marker
    with pytest.raises(ValueError, match='schema version'):
        scenario_request_fingerprints(Scenario())
    assert not calls


def test_inconsistent_shared_capability_cannot_be_silently_downgraded(monkeypatch):
    module, calls, _, Scenario = native(monkeypatch)
    del module.EXECUTION_ACTUAL_WORK_ROUTE_UNITS_V1
    with pytest.raises(ValueError, match='shared route/unit'):
        scenario_request_fingerprints(Scenario())
    assert calls == []


@pytest.mark.parametrize('scenario', [False, True])
def test_native_error_and_failing_work_getter_keep_original_exception(monkeypatch, scenario):
    failure = LookupError('original native error')
    _, calls, Generic, Scenario = native(monkeypatch, failure=failure, read_failure=ArithmeticError('cold getter'))
    with capture_actual_work(run_id='native-error', producer_revision=REV, legacy=True, lineage=True) as capture:
        with pytest.raises(LookupError) as caught:
            execute_market_request(NS(core=Scenario() if scenario else Generic(), signature=REQUEST,
                workload='literal'), ['A'], NS, scenarios=scenario)
    assert caught.value is failure and len(calls) == 1
    row = capture.legacy_snapshot().records[0]
    assert row.closed and row.execution_exception_type == 'builtins.LookupError'
    assert row.native_work_error_type == 'builtins.ArithmeticError'


def test_post_commit_adaptation_error_keeps_original_output_owner(monkeypatch):
    _, calls, Generic, _ = native(monkeypatch)
    error = ArithmeticError('public adaptation')
    def broken(**kwargs): raise error
    with capture_actual_work(run_id='adapt', producer_revision=REV, legacy=True, lineage=True) as capture:
        with pytest.raises(ArithmeticError) as caught:
            execute_market_request(NS(core=Generic(), signature=REQUEST, workload='literal'), ['A'], broken)
    assert caught.value is error and len(calls) == 1
    assert error.quantbt_native_output_owner['final_equity'] == 998.4375
    row = capture.legacy_snapshot().records[0]
    assert row.execution_outcome == 'COMPLETE' and row.post_execution_exception_type == 'builtins.ArithmeticError'
    assert row.native_work.capture_complete


def test_scenario_identity_has_no_fabricated_prepared_binding(monkeypatch):
    _, _, _, Scenario = native(monkeypatch)
    identity = scenario_identity(NS(core=Scenario(), signature=REQUEST))
    assert identity.route == 'rust_package_scenario_batch' and identity.request_signatures == FINGERPRINTS
    assert identity.binding_rows == ()
    with pytest.raises(ValueError, match='not prepared'):
        LegacyRequestIdentity(identity.route, FINGERPRINTS, ((REV, 1, 2, 3),)*2)
    with capture_actual_work(run_id='capacity', producer_revision=REV, maximum_records=1, legacy=True, lineage=True):
        with pytest.raises(CaptureCapacityError, match='capacity'):
            execute_market_request(NS(core=Scenario(), signature=REQUEST, workload='literal'), ['A'], NS, scenarios=True)


@pytest.mark.parametrize('change', ['order', 'dtype', 'fingerprint', 'width', 'shape'])
def test_actual_scenario_output_mismatch_retains_completed_owner(monkeypatch, change):
    _, calls, _, Scenario = native(monkeypatch)
    original = Scenario.execute
    def changed(self, **kwargs):
        result = original(self, **kwargs)
        if change == 'order': result['scenario_id'] = result['scenario_id'][::-1].copy()
        elif change == 'dtype': result['scenario_id'] = result['scenario_id'].astype(float)
        elif change == 'fingerprint': result['request_fingerprint_bytes'][0] ^= 1
        elif change == 'width': result['fingerprint_width'] = True
        else: result['request_fingerprint_bytes'] = result['request_fingerprint_bytes'][:-1]
        return result
    monkeypatch.setattr(Scenario, 'execute', changed)
    with capture_actual_work(run_id='bad-output', producer_revision=REV, legacy=True, lineage=True) as capture:
        with pytest.raises(ValueError) as caught:
            execute_market_request(NS(core=Scenario(), signature=REQUEST, workload='literal'), ['A'], NS, scenarios=True)
    assert len(calls) == 1 and hasattr(caught.value, 'quantbt_native_output_owner')
    row = capture.legacy_snapshot().records[0]
    assert row.execution_outcome == 'COMPLETE' and row.capture_error_type == 'builtins.ValueError'
    assert row.native_work.capture_complete


def test_scenario_roster_cannot_change_between_binding_and_dispatch(monkeypatch):
    _, calls, _, Scenario = native(monkeypatch)
    reads = []
    def fingerprints(self):
        reads.append(1)
        return list(FINGERPRINTS if len(reads) == 1 else reversed(FINGERPRINTS))
    monkeypatch.setattr(Scenario, 'request_fingerprints', property(fingerprints))
    with capture_actual_work(run_id='changed-ingress', producer_revision=REV, legacy=True, lineage=True) as capture:
        with pytest.raises(ValueError, match='changed before'):
            execute_market_request(NS(core=Scenario(), signature=REQUEST, workload='literal'), ['A'], NS, scenarios=True)
    assert calls == [] and len(reads) == 2
    row = capture.legacy_snapshot().records[0]
    assert row.execution_crossings == 0 and row.native_work_status == 'ERROR'


@pytest.mark.parametrize('name', WRAPPERS)
def test_all_five_v1_builders_have_the_exact_shared_final_invocation(name):
    after = next(node for node in ast.parse((ROOT/'src/quantbt/backends/native_portfolio_package.py').read_bytes()).body
                 if isinstance(node, ast.FunctionDef) and node.name == name)
    extra = ', scenarios=True' if name.endswith('_scenarios') else ''
    expected = ast.parse('return execute_market_request(request, symbols, RustNativeMarketExecution'+extra+')').body[0]
    assert ast.dump(after.body[-1]) == ast.dump(expected)


@pytest.mark.parametrize('name', WRAPPERS)
@pytest.mark.parametrize('v2', [False, True])
@pytest.mark.parametrize('enabled', [False, True])
def test_exact_v1_v2_wrapper_bodies_delegate_same_original_request_and_symbols(monkeypatch, name, v2, enabled):
    _, calls, Generic, Scenario = native(monkeypatch)
    scenario = name.endswith('_scenarios')
    request = NS(core=Scenario() if scenario else Generic(), signature=REQUEST, workload='literal')
    class Cache:
        def prepare_market(self, **kwargs): return NS(literal=True)
        def prepare_template(self, market, **kwargs): return NS(core=NS(bars=5))
        def __getattr__(self, key):
            assert key.endswith('_request') or key == 'package_market_v2_scenario_batch'
            return lambda *args, **kwargs: request
    cache = Cache()
    tree = ast.parse((ROOT/'src/quantbt/backends/native_portfolio_package.py').read_bytes())
    names = {*WRAPPERS, *(n+'_v2' for n in WRAPPERS), '_output_profile', '_prepare_template', '_v2_market_registry_inputs'}
    nodes = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in names]
    namespace = dict(np=np, NativeExecutionPreparationCache=Cache, RustNativeMarketExecution=NS,
        execute_market_request=execute_market_request, _OUTPUT_PROFILES={'audit': 2},
        __package__='quantbt.backends', __name__='_exact_market_wrapper_fixture')
    exec(compile(ast.Module(body=nodes, type_ignores=[]), '<exact-wrapper>', 'exec',
         flags=__import__('__future__').annotations.compiler_flag), namespace)
    values = dict(timestamps_ns=np.arange(5, dtype=np.int64), opens=np.ones((5,2))*100,
        highs=np.ones((5,2))*100, lows=np.ones((5,2))*100, closes=np.ones((5,2))*100,
        volumes=np.ones((5,2)), funding=np.zeros((5,2)), funding_mask=np.zeros(5,dtype=bool), symbols=('A','B'),
        contract_sizes=np.ones(2), leverages=np.ones(2)*5, fee_rates=np.ones(2)/128,
        initial_capital=1000., maintenance_ratio=.005, slippage_rate=0., use_funding=False,
        target_units=np.zeros((5,2)), targets=np.zeros((5,2)), command_bar=1, package_id=7,
        order_ids=[10,11], symbol_ids=[0,1], signed_qty=[1.,-.5], source_age_ns=[0,0],
        venue_codes=[0,0], venue_sequence=[0,1], command_bars=[1], package_ids=[7],
        package_leg_offsets=[0,2], execution_policies=[0], residual_policies=[0], max_staleness_ns=[0],
        quantity_sources=[0,0], source_legs=[-1,-1], quantity_ratios=[1.,1.], fill_fractions=[1.,1.],
        qty_step=[0.,0.], min_qty=[0.,0.], min_notional=[0.,0.], scenario_package_offsets=[0,1,2], cache=cache)
    if name == 'run_atomic_package_market': values['max_staleness_ns'] = 0
    if scenario:
        values.update(command_bars=[1,1], package_ids=[7,8], package_leg_offsets=[0,2,4],
            execution_policies=[0,0], residual_policies=[0,0], max_staleness_ns=[0,0],
            order_ids=[10,11,12,13], symbol_ids=[0,1,0,1], signed_qty=[1.,-.5,1.,-.5],
            source_age_ns=[0]*4, venue_codes=[0]*4, venue_sequence=[0,1,0,1],
            quantity_sources=[0]*4, source_legs=[-1]*4, quantity_ratios=[1.]*4,
            fill_fractions=[1.]*4, qty_step=[0.]*4, min_qty=[0.]*4, min_notional=[0.]*4)
    if v2:
        class Instruments:
            symbols = ('A','B')
            def validate_execution(self, market, *, use_funding): assert not use_funding
            def arrays(self):
                return dict(contract_size=values['contract_sizes'], leverage=values['leverages'],
                    fee_rate=values['fee_rates'], min_qty=np.zeros(2), min_notional=np.zeros(2), qty_step=np.zeros(2))
        view = NS(**{k:values[k] for k in ('timestamps_ns','opens','highs','lows','closes','volumes','symbols')},
            funding_rates=values['funding'], funding_event_mask=values['funding_mask'],
            tradable=np.ones((5,2),dtype=bool), stale=np.zeros((5,2),dtype=bool))
        values.update(market=NS(symbols=('A','B'), execution_view=lambda:view), instruments=Instruments())
    function = namespace[name+('_v2' if v2 else '')]
    parameters = inspect.signature(function).parameters
    kwargs = {key: values[key] for key, parameter in parameters.items()
              if key in values and parameter.kind != inspect.Parameter.VAR_KEYWORD}
    if any(p.kind == inspect.Parameter.VAR_KEYWORD for p in parameters.values()):
        original = inspect.signature(namespace[name]).parameters
        kwargs.update({key:values[key] for key in original if key not in kwargs and key in values
                       and key not in {'timestamps_ns','opens','highs','lows','closes','volumes','funding','funding_mask',
                           'symbols','contract_sizes','leverages','fee_rates'}})
    with capture_actual_work(run_id='exact-wrapper', producer_revision=REV, legacy=enabled, lineage=True) as capture:
        result = function(**kwargs)
    assert calls == [('dictionary', ('work_capture',) if enabled else ())]
    assert type(result) is NS and result.symbols == ('A','B') and result.request_signature == REQUEST
    if enabled:
        assert len(capture.legacy_snapshot().records[0].native_work.rows) == (2 if scenario else 1)


@pytest.mark.parametrize('labels,valid', [((0,1), True), ((1,0), False), ((True,1), False), (('0',1), False)])
def test_scenario_ledger_rejects_swapped_or_contradictory_task_labels(monkeypatch, labels, valid):
    from quantbt.optimization.legacy_work_ledger import build_legacy_work_ledger
    from quantbt.optimization.legacy_work_capture import LegacyCaptureSnapshot
    from quantbt.optimization.source_work_plan import WorkPlanSnapshotV1
    from quantbt.optimization.work_capture import CapturedSpan
    from quantbt.optimization.work_lineage import LogicalTask
    _, _, _, Scenario = native(monkeypatch)
    with capture_actual_work(run_id='labels', producer_revision=REV, legacy=True, lineage=True) as capture:
        execute_market_request(NS(core=Scenario(), signature=REQUEST, workload='literal'), ['A'], NS, scenarios=True)
    row = replace(capture.legacy_snapshot().records[0], task_ids=(1,2))
    tasks = tuple(LogicalTask(i+1, 'candidate_is', (('native_scenario_id', labels[i]),), (1,),
        outcome='COMPLETE', generations_bound=True) for i in range(2))
    plan = WorkPlanSnapshotV1('labels', REV, tasks,
        (CapturedSpan(1, None, 'strategy_evaluation', 'literal', (), outcome='COMPLETE'),), True)
    result = build_legacy_work_ledger(plan, LegacyCaptureSnapshot('labels', REV, (row,), True)).metadata()
    assert result['coverage_complete'] is valid
    if not valid:
        assert result['counters']['fills']['value'] is None
        assert any('task_native_identity_mismatch' in reason for reason in result['reasons'])
