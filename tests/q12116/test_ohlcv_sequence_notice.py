"""Confirmed legacy TP sequencing risk must be visible before execution."""
import pytest
import warnings


@pytest.mark.parametrize('contract', ['event_lifecycle_v2_next_bar_close', 'event_lifecycle_v3_next_open'])
def test_legacy_event_config_warns_before_any_financial_execution(contract):
    from quantbt.backends.native_event import NativeEventConfig
    from quantbt.core.schema import AccountConfig

    with pytest.warns(UserWarning, match='same-bar limit'):
        NativeEventConfig(account=AccountConfig(initial_capital=10000.), execution_contract=contract, native_backend='python')


@pytest.mark.parametrize('contract', ['event_lifecycle_v2_next_bar_close', 'event_lifecycle_v3_next_open'])
def test_caller_can_refuse_legacy_before_account_creation(contract):
    from quantbt import UnorderedOHLCVWarning
    from quantbt.backends.native_event import NativeEventConfig
    from quantbt.core.schema import AccountConfig

    with warnings.catch_warnings():
        warnings.simplefilter('error', UnorderedOHLCVWarning)
        with pytest.raises(UnorderedOHLCVWarning, match='same-bar limit'):
            NativeEventConfig(account=AccountConfig(initial_capital=10000.), execution_contract=contract)


@pytest.mark.parametrize('backend', ['python', 'rust'])
def test_explicit_v4_does_not_emit_legacy_warning(backend):
    from quantbt import ChronologicalOHLCV1, UnorderedOHLCVWarning
    from quantbt.backends.native_event import NativeEventConfig
    from quantbt.core.schema import AccountConfig

    with warnings.catch_warnings():
        warnings.simplefilter('error', UnorderedOHLCVWarning)
        NativeEventConfig(account=AccountConfig(initial_capital=10000.), native_backend=backend,
            execution_contract=ChronologicalOHLCV1((0, 10), 'OHLC'))


@pytest.mark.parametrize('contract', ['event_v1', 'event_lifecycle_v2_next_bar_close', 'event_lifecycle_v3_next_open'])
def test_legacy_notice_cannot_claim_observed_or_joint_sequence(contract):
    from quantbt.core.ohlcv_sequence_notice import sequence_assumptions
    row = sequence_assumptions(contract)
    assert row['sequence_basis'] == 'UNORDERED_BAR_RANGE'
    assert row['joint_sequence_certified'] is False
    assert row['observed_intrabar_order'] is False
    assert row['individual_fill_ambiguity_is_joint_sequence_proof'] is False
    assert ('matching order can select the winner' in row['summary']) == (contract != 'event_v1')
    if contract == 'event_lifecycle_v3_next_open':
        assert 'Full-bar liquidation can preempt a market exit priced at the open' in row['summary']


@pytest.mark.parametrize('path', ['OHLC', 'OLHC'])
def test_v4_notice_binds_actual_profile_without_claiming_observed_history(path):
    from types import SimpleNamespace
    from quantbt.core.ohlcv_sequence_notice import assumptions_from_result
    metadata = dict(execution_contract_id='event_lifecycle_v4_chronological', chronological_profile_v1=dict(path=path))
    row = assumptions_from_result(SimpleNamespace(metadata=metadata))
    assert row['path'] == path and row['joint_sequence_certified'] is True
    assert row['certification_scope'] == 'DECLARED_MODEL_ONLY'
    assert row['observed_intrabar_order'] is False
    assert 'ohlcv_execution_assumptions_v1' not in metadata


@pytest.mark.parametrize('contract', ['intrabar_bracket_v1', 'intrabar_bracket_chronological_v1'])
def test_bracket_notice_uses_actual_nested_contract_and_refuses_limit_claim(contract):
    from types import SimpleNamespace
    from quantbt.core.ohlcv_sequence_notice import assumptions_from_result
    row = assumptions_from_result(SimpleNamespace(metadata=dict(engine_id='kernel_implementation',
        execution_contract=dict(engine_id=contract, same_bar_policy='ohlc_path'))))
    assert row['contract_id'] == contract and row['path'] == 'ohlc_path'
    assert row['supports_limit_entry'] is False and row['observed_intrabar_order'] is False


@pytest.mark.parametrize('metadata', [None, {}, {'execution_contract_id': 'other'}, {'execution_contract': None},
                                     {'execution_contract_id': []}])
def test_unrelated_results_do_not_acquire_ohlcv_claims(metadata):
    from types import SimpleNamespace
    from quantbt.core.ohlcv_sequence_notice import assumptions_from_result
    assert assumptions_from_result(SimpleNamespace(metadata=metadata)) is None


def test_official_report_and_default_display_expose_assumptions_without_changing_money():
    from types import SimpleNamespace
    import pandas as pd
    from quantbt.endpoint import format_metrics_report
    from quantbt.metrics.performance import full_report
    index = pd.date_range('2026-01-01', periods=4, freq='h', tz='UTC')
    base = SimpleNamespace(equity=pd.Series([10000., 10001., 10000., 10002.], index=index),
        returns=pd.Series([0., .0001, -1/10001, .0002], index=index),
        positions=pd.DataFrame({'Position_SYNTH': [0., 1., 1., 0.]}, index=index),
        symbols=['SYNTH'], initial_capital=10000., liquidated=False, metadata={})
    original = full_report(base)
    base.metadata['execution_contract_id'] = 'event_lifecycle_v3_next_open'
    report = full_report(base)
    for key in ('initial_capital', 'final_equity', 'total_return_pct', 'num_trades'):
        assert report[key] == original[key]
    assert report['ohlcv_execution_assumptions_v1']['joint_sequence_certified'] is False
    assert 'same-bar limit' in format_metrics_report(report)
    assert format_metrics_report(report, display_version='legacy_v1') == format_metrics_report(original, display_version='legacy_v1')
