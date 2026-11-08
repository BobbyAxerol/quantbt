"""Pure typed financial meta controls; no native account execution."""
from dataclasses import replace
from types import MappingProxyType, SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from quantbt.backends.financial_wfo_runtime import FinancialWfoResultV1
from quantbt.core.financial_wfo import FinancialWfoProviderV1
from quantbt.financial_wfo import FinancialWfoWindowV1
from quantbt.metrics.financial_wfo import METRIC_IDENTITY, FinancialWfoScore, FinancialWfoStatus
from quantbt.metrics.report_contracts import ReportingCoverageV1, ReportingMetricV1
from quantbt.metrics.reporting.results import ReportingResult
from quantbt.optimization.meta_selection.common import MetaRecordError
from quantbt.optimization.meta_selection.domains.contracts import EvaluationStage, InputKind
from quantbt.optimization.meta_selection.domains.financial import FinancialDomainAdapter
from quantbt.optimization.meta_selection.domains.registry import adapter_for, capability, route_metadata
from quantbt.optimization.meta_selection.financial_metrics import (
    FinancialMetricAdapterV1, HOUR_NS, financial_period_for_index,
)
from quantbt.optimization.meta_selection.observer import canonical_metric_contract
from quantbt.optimization.meta_selection.records import OutcomeStatus


ECONOMICS, SOURCE = "e" * 64, "c" * 64


def _index(days=3):
    return pd.date_range("2022-01-01 01:00", periods=24 * days, freq="h", tz="UTC")


def _result(values=(-0.1, 0.2, 0.0), *, status=FinancialWfoStatus.VALID, fills=7, opening=100.0):
    index = _index(len(values))
    period = financial_period_for_index(index)
    values = np.asarray(values, dtype=np.float64)
    nav = 100.0 * np.cumprod(1.0 + values)
    source_identity = "a" * 64
    reporting = None
    if status is FinancialWfoStatus.VALID:
        coverage = ReportingCoverageV1(result_identity=source_identity, producer=METRIC_IDENTITY,
            profile="financial_daily_nav", ledger="unsupported", retained_rows=0,
            dropped_rows=0, reason="daily NAV is not a closed-trade ledger")
        raw = float(np.sqrt(365.0) * np.mean(values) / np.std(values, ddof=1))
        metric = ReportingMetricV1(metric_id="reporting.period.sharpe", contract_identity="b" * 64,
            unit="ratio", status="valid", value=raw, sample_count=len(values), coverage=coverage)
        reporting = ReportingResult(contract_identity="b" * 64, input_identity="f" * 64,
            metrics=(metric,), provenance_json="{}")
    valid = np.isfinite(values)
    samples = tuple(FinancialWfoStatus.VALID if ok else status for ok in valid)
    clocks = np.asarray((period.opening_at_ns, *period.daily_grid), dtype=np.int64)
    physical_nav = np.concatenate(([100.0], nav)).astype(np.float64)
    kinds = np.asarray((0, *(4 for _ in values)), dtype=np.uint8)
    score = FinancialWfoScore(end_times_ns=np.asarray(period.daily_grid, dtype=np.int64),
        nav=nav, unit_nav=nav, returns=values, valid=valid,
        sample_status=samples, sample_reasons=tuple(None if ok else "missing" for ok in valid),
        opening_at_ns=period.opening_at_ns, opening_nav=opening, status=status,
        reason=None if status is FinancialWfoStatus.VALID else status.value,
        original_fill_count=fills, reporting=reporting, source_identity=source_identity,
        physical_times_ns=clocks, physical_nav=physical_nav, physical_kinds=kinds,
        physical_valid=np.isfinite(physical_nav))
    metadata = MappingProxyType(dict(financial_contract="native_currency_v1", backend="rust",
        financial_wfo_request_identity="d" * 64, financial_wfo_source_signature=SOURCE,
        financial_wfo_economics_id=ECONOMICS, valuation_asof_ns=period.closing_at_ns,
        wfo_execution_window=dict(schema="financial-wfo-window-v1", route="event_driven",
            account_role="independent_diagnostic", opening_at_ns=period.opening_at_ns,
            closing_at_ns=period.closing_at_ns, first_permitted_action_at_ns=period.first_action_at_ns)))
    buffers = dict(clocks=np.repeat(clocks[:, None], 4, axis=1), nav=physical_nav,
        kinds=kinds, valid=np.isfinite(physical_nav))
    result = FinancialWfoResultV1(SimpleNamespace(schema_version=1,
        order_execution=SimpleNamespace(original_fill_count=fills)), metadata,
        SimpleNamespace(buffers=buffers), score)
    return index, result


def _observe(index, result):
    return FinancialMetricAdapterV1().observe(result, expected_index=index,
        economics_id=ECONOMICS, input_signature="caller-frame")


def _runtime(*, shards=1, mode="mode_4_is_only_robust"):
    def build(_):
        raise AssertionError("meta validation must not build or execute a financial request")

    provider = FinancialWfoProviderV1(provider_id="public-v1", economics_id=ECONOMICS, build=build)
    execution = SimpleNamespace(mode="native_event_strategy", funding_rate=0.0,
        metadata=dict(financial_contract="native_currency_v1", event_accounting_backend="native_currency_v1",
            financial_order_input_mode="strategy", event_driven_facade=dict(profile="optimize")))
    scorer = SimpleNamespace(meta_route_id="native-financial-window-v1", provider=provider,
        score_config=execution, symbols=["ETH"], _meta_economics_id=ECONOMICS,
        _meta_adapter=FinancialMetricAdapterV1(), _meta_witness=None)
    config = SimpleNamespace(target_mode="event_driven", scoring_backend="endpoint",
        calendar_contract="exact_v2", strategy_lifecycle_policy="isolated_v1",
        fold_account_policy="carry_position", optimization_mode=mode,
        optimization_schedule="per_fold_causal", is_subperiods=shards)
    return SimpleNamespace(engine=SimpleNamespace(scorer=scorer, config=config),
        config=SimpleNamespace(max_folds=4), context=SimpleNamespace(run_id="run-v1"))


def test_financial_metric_family_is_not_the_legacy_report_family():
    contract = FinancialMetricAdapterV1().contract
    assert contract.metric_id != canonical_metric_contract().metric_id
    assert contract.activity_definition_id == "native_original_fill_count_v1"
    assert contract.trading_days == 365 and contract.risk_free == 0.0
    assert "ddof1" in contract.sample_policy and "first_interval_exact_twr" in contract.sample_policy


@pytest.mark.parametrize("fills", [None, 0, 7])
def test_daily_support_keeps_first_loss_and_flat_day_without_position_activity(fills):
    index, result = _result(fills=fills)
    observation = _observe(index, result)
    assert observation.status is OutcomeStatus.VALID
    assert observation.raw_sharpe == result.score.raw_sharpe
    assert observation.sample_count == 3
    assert observation.sample_std == pytest.approx(np.std([-0.1, 0.2, 0.0], ddof=1))
    assert observation.activity_count == fills
    assert observation.window_start == index[0] and observation.window_end == index[-1]
    assert observation.initial_capital == observation.initial_mark_equity == 100.0
    assert observation.verification == "original_result"
    assert result.score.returns[0] == -0.1 and result.score.returns[-1] == 0.0


@pytest.mark.parametrize("status,outcome", [
    (FinancialWfoStatus.INVALID, OutcomeStatus.OUTCOME_FAILED),
    (FinancialWfoStatus.INSUFFICIENT, OutcomeStatus.INSUFFICIENT_SAMPLE),
    (FinancialWfoStatus.ZERO_VARIANCE, OutcomeStatus.NO_VARIANCE),
    (FinancialWfoStatus.BANKRUPT, OutcomeStatus.CENSORED),
    (FinancialWfoStatus.CENSORED, OutcomeStatus.CENSORED),
    (FinancialWfoStatus.UNSUPPORTED_WITH_ATTACHED_FLOW_FEES, OutcomeStatus.OUTCOME_FAILED),
])
def test_nonvalid_financial_outcomes_never_become_zero_labels(status, outcome):
    index, result = _result(status=status)
    observation = _observe(index, result)
    assert observation.status is outcome
    assert observation.raw_sharpe is None and observation.sample_std is None
    assert observation.sample_count == 3 and observation.activity_count == 7


def test_missing_returns_are_not_filtered_to_an_artificial_valid_sample():
    index, result = _result((0.1, np.nan, np.nan), status=FinancialWfoStatus.INVALID)
    observation = _observe(index, result)
    assert observation.status is OutcomeStatus.OUTCOME_FAILED and observation.sample_count == 3
    assert observation.sample_std is None and np.isnan(result.score.returns[1:]).all()


@pytest.mark.parametrize("opening", [None, 0.0, -1.0])
def test_meta_requires_positive_authoritative_opening_capital(opening):
    index, result = _result(opening=opening)
    with pytest.raises(MetaRecordError, match="opening NAV"):
        _observe(index, result)


def test_nonfinite_opening_rejected_before_a_score_can_be_sealed():
    with pytest.raises(ValueError, match="JSON compliant"):
        _result(opening=float("nan"))


@pytest.mark.parametrize("key,value", [
    ("financial_wfo_economics_id", "a" * 64), ("backend", "legacy"),
    ("valuation_asof_ns", 0), ("financial_wfo_request_identity", "missing"),
])
def test_actual_financial_result_bindings_cannot_be_borrowed(key, value):
    index, result = _result()
    result = replace(result, metadata=MappingProxyType({**result.metadata, key: value}))
    with pytest.raises(MetaRecordError):
        _observe(index, result)


def test_score_identity_and_native_activity_are_checked():
    index, result = _result()
    with pytest.raises(MetaRecordError, match="fill count"):
        _observe(index, replace(result, native=SimpleNamespace(order_execution=SimpleNamespace(original_fill_count=99))))
    object.__setattr__(result.score, "identity", "0" * 64)
    with pytest.raises(MetaRecordError, match="score/signature"):
        _observe(index, result)


@pytest.mark.parametrize("change", [lambda idx: idx[1:], lambda idx: idx[:-1],
    lambda idx: idx.delete(5), lambda idx: idx.tz_localize(None)])
def test_financial_calendar_never_rounds_drops_or_fills(change):
    index, result = _result()
    with pytest.raises(MetaRecordError, match="CALENDAR"):
        _observe(change(index), result)


def test_explicit_financial_domain_is_pending_and_keeps_nonscalar_mode1_blocked():
    runtime = _runtime()
    adapter = adapter_for(runtime)
    assert type(adapter) is FinancialDomainAdapter and adapter.input_kind is InputKind.FINANCIAL_REQUEST
    assert adapter.compatibility().metric_id == FinancialMetricAdapterV1().contract.metric_id
    assert adapter.compatibility().diagnostic_account != "reset_flat"
    assert not capability("financial_event_driven").activated
    assert not route_metadata("financial_event_driven")["meta_route_activated"]
    assert capability("event_driven").domain == "callback"
    for mode in ("mode_1_decay", "mode_2_sbb"):
        with pytest.raises(MetaRecordError, match="Mode 4"):
            adapter_for(_runtime(mode=mode))


def test_market_preflight_accepts_finite_features_not_only_positive_ohlc():
    runtime = _runtime()
    adapter = FinancialDomainAdapter(runtime)
    index = _index(4)
    fold = SimpleNamespace(train_index=index[:48], test_index=index[48:])
    adapter.validate_market(pd.DataFrame({"feature": -1.0}, index=index), index, (fold,))
    assert adapter.stats["market_validations"] == 1
    assert adapter.market_binding.compatibility.domain == "financial"
    with pytest.raises(MetaRecordError, match="CALENDAR"):
        FinancialDomainAdapter(_runtime(shards=3)).validate_market(
            pd.DataFrame({"feature": 0.0}, index=index), index, (fold,))


def test_payload_provider_and_original_source_are_bound_without_execution():
    runtime = _runtime()
    adapter = FinancialDomainAdapter(runtime)
    index, result = _result()
    window = FinancialWfoWindowV1(route="event_driven", index=index,
        provider=runtime.engine.scorer.provider, params={"x": 1}, source_signature=SOURCE,
        interval_ns=HOUR_NS)
    binding = adapter.bind_input(payload=window, index=index, params={"x": 1},
        stage=EvaluationStage.CURRENT_IS, input_signature="caller-frame", information_as_of=index[-1])
    evidence = adapter.observe(binding, result, metric_adapter=runtime.engine.scorer._meta_adapter,
        economics_id=ECONOMICS)
    assert evidence.original_result is result and evidence.observation.window_start == index[0]
    with pytest.raises(MetaRecordError, match="provider/params/source"):
        adapter.observe(binding, replace(result, metadata=MappingProxyType({**result.metadata,
            "financial_wfo_source_signature": "a" * 64})),
            metric_adapter=runtime.engine.scorer._meta_adapter, economics_id=ECONOMICS)
    with pytest.raises(MetaRecordError, match="typed financial"):
        adapter.validate_payload(replace(window, provider=_runtime().engine.scorer.provider), index)
