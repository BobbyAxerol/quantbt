"""Actual prepared contract/cache controls; sentinel metrics are not finances."""
from dataclasses import replace

import numpy as np
import pandas as pd
import pytest

from quantbt import QuantBTEndpoint
from quantbt.backends.financial_wfo_scorer import FinancialWfoEndpointScorerV1
from quantbt.backends.native_wfo_public import NativePreparedPublicWfoScorerV1
from quantbt.core.wfo_evaluation import WfoExecutionReuseRuntimeV1
from quantbt.walkforward import (
    PreparedWalkForwardContext, WalkForwardConfig, WalkForwardEngine,
    WalkForwardFold, _strategy_candidate_id,
)

RECORDER = None
TRACE = []
SENTINEL = dict(sharpe=0.731, turnover=2., trade_count=2.)


def record(name, **values):
    row = dict(name=name, **values)
    TRACE.append(row)
    if RECORDER is not None:
        RECORDER(row)


def specifications():
    index = pd.date_range('2025-01-01', periods=8, freq='D', tz='UTC')
    close = np.array([100.,101.,99.,103.,102.,104.,101.,105.])
    data = pd.DataFrame(dict(open=close,high=close+1,low=close-1,close=close,
        volume=np.full(8,100.)),index=index)
    funding = pd.Series(np.full(8,0.0001),index=index)
    changed = funding.copy();changed.iloc[2] = 0.0003
    wf = WalkForwardConfig(split_mode='2025-01-05',split_frequency='monthly',
        window_mode='rolling',train_window='4D',min_train_bars=2,min_test_bars=2,
        target_mode='signal_notional',optimization_mode='mode_1_decay',
        optimization_schedule='global',optuna_trials=1,random_seed=731,
        scoring_backend='endpoint',scoring_trading_days=365,is_subperiods=1,
        min_trades_per_year=None,trade_penalty_factor=None,
        metadata=dict(native_prepared_wfo='require',native_prepared_wfo_workers=1,
            wfo_execution_reuse='require',wfo_execution_reuse_max_entries=16,
            wfo_execution_reuse_trace_limit=128))
    fold = WalkForwardFold(fold_id=0,train_start=index[0],train_end=index[3],
        test_start=index[4],test_end=index[-1],train_index=index[:4],test_index=index[4:])
    rows = []
    for name,fee,rates in (('base',0.0004,funding),('fee-only',0.0008,funding),
            ('funding-only',0.0004,changed)):
        endpoint = QuantBTEndpoint.signal_notional(target_runtime='rust',symbols=['T'],
            initial_capital=1000.,leverage=1.,alloc_per_trade=100.,fee=0.0008,
            fee_rate=fee,slippage=0.,use_funding=True,funding_rate={'T':rates},use_pyramiding=True)
        rows.append(dict(name=name,data=data.copy(deep=True),wf=wf,fold=fold,config=endpoint.config))
    return rows


def test_prospective_real_contract_fixture():
    rows = specifications()
    assert [row['name'] for row in rows] == ['base','fee-only','funding-only']
    for row in rows:
        assert row['config'].target_runtime == 'rust' and row['config'].use_funding
        assert row['wf'].metadata['wfo_execution_reuse'] == 'require'
        pd.testing.assert_frame_equal(row['data'],rows[0]['data'],check_exact=True)
    assert rows[0]['config'].v2_fee_rate == rows[2]['config'].v2_fee_rate == 0.0004
    assert rows[1]['config'].v2_fee_rate == 0.0008
    difference = rows[0]['config'].funding_rate['T'] != rows[2]['config'].funding_rate['T']
    assert difference.tolist() == [False,False,True,False,False,False,False,False]


class DispatchTripwire(RuntimeError):
    pass


def exercise():
    TRACE.clear()
    scorers,runtimes,contexts = [],[],[]
    try:
        for row in specifications():
            context = PreparedWalkForwardContext.prepare(data=row['data'],datetime_index=row['data'].index,
                folds=(row['fold'],),config=row['wf'])
            scorer = NativePreparedPublicWfoScorerV1(config=row['config'],target_mode='signal_notional',wf_config=row['wf'])
            scorer.bind_walkforward_context(context)
            scorers.append(scorer);contexts.append(context)
            runtime = WfoExecutionReuseRuntimeV1(config=row['wf'],prepared_context=context,
                strategy_fingerprint='counting-isolated-terminal-control-v1',scorer=scorer)
            runtimes.append(runtime)
            record('prepared-'+row['name'],contract=scorer.wfo_execution_reuse_contract(),
                context_signature=context.signature,config_signature=context.config_signature,
                data_signature=context.data_signature,scorer_metadata=scorer.metadata())
        contracts = [scorer.wfo_execution_reuse_contract() for scorer in scorers]
        assert len({context.signature for context in contexts}) == 1
        assert contracts[0]['market_identity'] == contracts[1]['market_identity']
        assert contracts[0]['template_identity'] != contracts[1]['template_identity']
        assert contracts[0]['market_identity'] != contracts[2]['market_identity']
        assert contracts[0]['metric_identity'] == contracts[1]['metric_identity'] == contracts[2]['metric_identity']
        assert all(contract['retention'] == 'completed_terminal_metric_mapping_only' for contract in contracts)
        row = specifications()[0]
        params = dict(direction=1.)
        scope = dict(trial_id=3,study_id=1,rng_seed=731,stage='post_selection',
            adaptive_optimizer=False,candidate_id=_strategy_candidate_id(params))
        state = dict(direction=1.,calls=0,dispatches=0)

        def strategy(data,params,train_index,test_index,fold):
            del data,params,train_index,fold
            state['calls'] += 1
            return pd.Series(state['direction']*np.array([1.,-1.,1.,-1.]),index=test_index)

        def tripwire(tasks):
            state['dispatches'] += 1
            record('dispatch-tripwire',outputs=[task['output'].copy() for task in tasks],
                dispatch_number=state['dispatches'])
            raise DispatchTripwire('EXPECTED_ZERO_ACCOUNT_CACHE_MISS')

        engine = WalkForwardEngine(strategy=strategy,config=row['wf'],scorer=scorers[0])
        engine._prepared_context = contexts[0]
        engine._wfo_execution_runtime = runtimes[0]
        scorers[0].score_batch = tripwire

        def generate():
            output = engine._call_strategy_for_indices(row['data'],params,row['fold'].train_index,
                row['fold'].test_index,row['fold'],context='terminal cache control')
            record('generated',calls=state['calls'],output=output.copy())
            return (output,row['fold'].test_index,row['fold'],params,'terminal cache control')

        def score(task,adaptive=False):
            return engine._score_strategy_outputs_with_scope(row['data'],(task,),trial_id=3,params=params,
                stage='post_selection',adaptive_optimizer=adaptive,study_id=1,execution_seed=731)

        task = generate()
        miss = runtimes[0].lookup((task,),scope=scope)
        record('initial-miss',keys=miss.keys,attempts=miss.attempt_rows)
        assert miss.miss_positions == (0,)
        runtimes[0].commit(miss,metrics_by_position={0:SENTINEL})
        record('sentinel-commit',label='TEST_SENTINEL_NOT_NATIVE_ECONOMICS',metrics=SENTINEL,
            source_attempt=miss.attempt_rows[0]['execution_attempt_id'])
        first = score(generate())
        record('exact-hit',metrics=first)
        assert first == [SENTINEL] and state['calls'] == 2 and state['dispatches'] == 0
        first[0]['sharpe'] = 123.
        again = score(generate())
        record('detached-hit',metrics=again)
        assert again == [SENTINEL] and state['calls'] == 3
        state['direction'] = -1.
        changed_task = generate()
        with pytest.raises(DispatchTripwire,match='EXPECTED_ZERO_ACCOUNT_CACHE_MISS'):
            score(changed_task)
        assert state['calls'] == 4 and state['dispatches'] == 1
        failed_repeat = runtimes[0].lookup((changed_task,),scope=scope)
        record('failed-dispatch-uncached',keys=failed_repeat.keys,attempts=failed_repeat.attempt_rows,
            cached=failed_repeat.cached_metrics)
        assert failed_repeat.cached_metrics == (None,) and failed_repeat.miss_positions == (0,)
        task[0].iloc[0] = -1.
        changed = runtimes[0].lookup((task,),scope=scope)
        record('same-object-intent-miss',keys=changed.keys,attempts=changed.attempt_rows)
        assert changed.miss_positions == (0,) and changed.keys != miss.keys
        state['direction'] = 1.
        with pytest.raises(DispatchTripwire,match='EXPECTED_ZERO_ACCOUNT_CACHE_MISS'):
            score(generate(),adaptive=True)
        assert state['calls'] == 5 and state['dispatches'] == 2
        fresh_task = generate()
        keys = [runtime.lookup((fresh_task,),scope=scope) for runtime in runtimes]
        record('independent-fee-funding-owners',keys=[item.keys for item in keys],
            misses=[item.miss_positions for item in keys],attempts=[item.attempt_rows for item in keys])
        assert keys[0].miss_positions == () and keys[1].miss_positions == keys[2].miss_positions == (0,)
        assert len({item.keys[0] for item in keys}) == 3
        assert keys[0].attempt_rows[0]['reused_from_execution_attempt_id'] == miss.attempt_rows[0]['execution_attempt_id']
        invalids = (None,dict(sharpe=0.731,turnover=2.),
            dict(sharpe=float('nan'),turnover=2.,trade_count=2.),dict(**SENTINEL,audit=dict(fills=[])))
        for trial,payload in enumerate(invalids,10):
            invalid_scope = dict(scope,trial_id=trial)
            lookup = runtimes[0].lookup((fresh_task,),scope=invalid_scope)
            inputs = {} if payload is None else {0:payload}
            record('invalid-input',label='TEST_SENTINEL_NOT_NATIVE_ECONOMICS',scope=invalid_scope,
                keys=lookup.keys,attempts=lookup.attempt_rows,metrics_by_position=inputs)
            runtimes[0].commit(lookup,metrics_by_position=inputs)
            after = runtimes[0].lookup((fresh_task,),scope=invalid_scope)
            record('invalid-commit',trial=trial,commit_status=lookup.attempt_rows[0]['status'],after=after.attempt_rows)
            assert after.miss_positions == (0,) and after.cached_metrics == (None,)
        from tests.financial_wfo_q121163.test_public_runtime import provider
        financial_endpoint = QuantBTEndpoint.walk_forward(strategy,target_mode='event_driven',
            execution_endpoint=QuantBTEndpoint.event_driven(input_mode='orders',profile='optimize',backend='rust',
                accounting_backend='native_currency_v1'),financial_wfo_provider=provider(),
            optimization_mode='mode_1_decay',optuna_trials=1,
            optimization_config=dict(wfo_execution_reuse='require',is_subperiods=1))
        financial = FinancialWfoEndpointScorerV1(config=financial_endpoint.config,
            wf_config=financial_endpoint.config.walkforward_config)
        assert financial.wfo_execution_reuse_contract() is None
        with pytest.raises(ValueError,match='scorer_has_no_pure_terminal_reuse_contract'):
            WfoExecutionReuseRuntimeV1(config=financial.wf_config,prepared_context=contexts[0],
                strategy_fingerprint='financial-control-v1',scorer=financial)
        record('financial-profile-rejected',contract=None,reason='scorer_has_no_pure_terminal_reuse_contract')
        return dict(trace=TRACE.copy(),generation_calls=state['calls'],expected_dispatch_tripwires=state['dispatches'],
            sentinel_is_financial_result=False,financial_accounts=0,optimizer_proposals=0,fits=0)
    finally:
        for i,runtime in enumerate(runtimes):
            record('terminal-close-'+str(i),metadata=runtime.close())
        for i,scorer in enumerate(scorers):
            metadata = scorer.metadata()
            record('prepared-before-close-'+str(i),metadata=metadata)
            idle = metadata['runtime']
            assert idle['score_batches'] == idle['native_request_executions'] == idle['active_batches'] == 0
            assert not idle['poisoned']
            scorer.close()
            record('prepared-after-close-'+str(i),metadata=scorer.metadata())


def test_actual_prepared_terminal_cache_control():
    result = exercise()
    assert result['generation_calls'] == 6 and result['expected_dispatch_tripwires'] == 2
    assert result['financial_accounts'] == result['optimizer_proposals'] == result['fits'] == 0
