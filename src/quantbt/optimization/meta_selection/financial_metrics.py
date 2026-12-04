"""Meta observations from an already measured original financial account."""
from dataclasses import replace
import math
from types import MappingProxyType

import numpy as np
import pandas as pd

from ...contracts._shared import require_digest
from ...core.financial_wfo import DAY_NS, FinancialWfoPeriodV1
from ...metrics.financial_wfo import METRIC_IDENTITY, FinancialWfoScore, FinancialWfoStatus
from ...metrics.work_capture import observe_metric_call
from .common import MetaRecordError, digest
from .records import MetricContract, MetricObservation, OutcomeStatus


HOUR_NS = DAY_NS // 24
FINANCIAL_METRIC_CONTRACT_V1 = MetricContract(
    definition_id=METRIC_IDENTITY,
    activity_definition_id="native_original_fill_count_v1",
    trading_days=365,
    risk_free=0.0,
    sample_policy="utc_daily_365_ddof1_authoritative_opening_first_interval_exact_twr_v1",
)
_STATUSES = {
    FinancialWfoStatus.VALID: OutcomeStatus.VALID,
    FinancialWfoStatus.INVALID: OutcomeStatus.OUTCOME_FAILED,
    FinancialWfoStatus.INSUFFICIENT: OutcomeStatus.INSUFFICIENT_SAMPLE,
    FinancialWfoStatus.ZERO_VARIANCE: OutcomeStatus.NO_VARIANCE,
    FinancialWfoStatus.BANKRUPT: OutcomeStatus.CENSORED,
    FinancialWfoStatus.CENSORED: OutcomeStatus.CENSORED,
    FinancialWfoStatus.UNSUPPORTED_WITH_ATTACHED_FLOW_FEES: OutcomeStatus.OUTCOME_FAILED,
}


def financial_period_for_index(index):
    """Validate, never round or drop, the hourly close-boundary calendar."""
    if (not isinstance(index, pd.DatetimeIndex) or not len(index)
            or str(index.tz) != "UTC" or index.hasnans
            or not index.is_unique or not index.is_monotonic_increasing):
        raise MetaRecordError("META_FINANCIAL_CALENDAR_INVALID: exact UTC hourly index required")
    times = index.as_unit("ns").asi8
    if (int(times[0]) % DAY_NS != HOUR_NS or int(times[-1]) % DAY_NS
            or np.any(np.diff(times) != HOUR_NS)):
        raise MetaRecordError("META_FINANCIAL_CALENDAR_INVALID: complete days must run 01:00 through 00:00")
    return FinancialWfoPeriodV1(opening_at_ns=int(times[0])-HOUR_NS,
        closing_at_ns=int(times[-1]), interval_ns=HOUR_NS,
        first_action_at_ns=int(times[0]))


class FinancialMetricAdapterV1:
    """Read the bound score only; no execution, legacy report or re-reduction."""

    contract = FINANCIAL_METRIC_CONTRACT_V1

    @observe_metric_call(source="FinancialMetricAdapterV1.observe", operation="observation")
    def observe(self, result, *, expected_index, economics_id, input_signature,
                report=None, execution_config=None, prepared_witness=None):
        from ...backends.financial_wfo_runtime import FinancialWfoResultV1

        period = financial_period_for_index(expected_index)
        if type(result) is not FinancialWfoResultV1 or prepared_witness is not None:
            raise MetaRecordError("META_METRIC_SUPPORT_MISSING: original financial WFO result required")
        metadata, score = result.metadata, result.score
        if type(metadata) is not MappingProxyType or type(score) is not FinancialWfoScore:
            raise MetaRecordError("META_DOMAIN_RESULT_UNBOUND: frozen financial result and typed score required")
        try:
            require_digest(economics_id, "economics_id")
            require_digest(metadata.get("financial_wfo_request_identity"), "request identity")
            require_digest(metadata.get("financial_wfo_source_signature"), "source signature")
            score.validate_snapshot()
            if (score.schema_version != 1 or score.metric_identity != METRIC_IDENTITY
                    or replace(score).identity != score.identity):
                raise ValueError("financial score identity changed")
        except (ValueError, TypeError, AttributeError) as error:
            raise MetaRecordError("META_DOMAIN_RESULT_UNBOUND: financial score/signature invalid") from error
        if (metadata.get("financial_contract") != "native_currency_v1"
                or metadata.get("backend") != "rust"
                or metadata.get("financial_wfo_economics_id") != economics_id
                or metadata.get("valuation_asof_ns") != period.closing_at_ns):
            raise MetaRecordError("META_DOMAIN_RESULT_UNBOUND: actual financial economics/horizon differ")
        window = metadata.get("wfo_execution_window", {})
        if (window.get("schema") != "financial-wfo-window-v1"
                or window.get("route") != "event_driven"
                or window.get("account_role") != "independent_diagnostic"
                or window.get("opening_at_ns") != period.opening_at_ns
                or window.get("closing_at_ns") != period.closing_at_ns
                or window.get("first_permitted_action_at_ns") != period.first_action_at_ns
                or score.opening_at_ns != period.opening_at_ns
                or not np.array_equal(score.end_times_ns, period.daily_grid)):
            raise MetaRecordError("META_DOMAIN_RESULT_UNBOUND: exact financial diagnostic window differs")
        opening = score.opening_nav
        if opening is None or not math.isfinite(opening) or opening <= 0:
            raise MetaRecordError("META_METRIC_SUPPORT_MISSING: positive authoritative opening NAV required")
        native_fills = getattr(getattr(result.native, "order_execution", None), "original_fill_count", None)
        if score.original_fill_count != native_fills:
            raise MetaRecordError("META_DOMAIN_RESULT_UNBOUND: original native fill count differs")
        if len(score.physical_times_ns):
            buffers = getattr(result.observation_history, "buffers", {})
            clocks = buffers.get("clocks")
            if clocks is None or not np.array_equal(score.physical_times_ns, clocks[:, 0]):
                raise MetaRecordError("META_DOMAIN_RESULT_UNBOUND: original financial clocks differ")
            for values, name in ((score.physical_nav, "nav"),
                                 (score.physical_kinds, "kinds"), (score.physical_valid, "valid")):
                if not np.array_equal(values, buffers.get(name), equal_nan=True):
                    raise MetaRecordError("META_DOMAIN_RESULT_UNBOUND: original financial observations differ")
        raw, std = None, None
        if score.status is FinancialWfoStatus.VALID:
            if (score.sample_count < 2 or not score.valid.all()
                    or any(s is not FinancialWfoStatus.VALID for s in score.sample_status)
                    or score.reporting is None):
                raise MetaRecordError("META_METRIC_SUPPORT_MISSING: invalid daily Sharpe support")
            raw = score.raw_sharpe
            std = float(np.std(score.returns, ddof=1))
            metric = score.reporting.metric("period.sharpe")
            if (raw is None or not math.isfinite(raw) or not math.isfinite(std) or std <= 0
                    or metric.sample_count != score.sample_count
                    or metric.coverage.result_identity != score.source_identity
                    or metric.coverage.producer != METRIC_IDENTITY):
                raise MetaRecordError("META_METRIC_SUPPORT_MISSING: unbound daily Sharpe support")
        output = digest(dict(metric=self.contract.metric_id, score=score.identity,
            source=metadata["financial_wfo_source_signature"],
            request=metadata["financial_wfo_request_identity"], economics=economics_id,
            input=input_signature, opening_at_ns=period.opening_at_ns))
        return MetricObservation(status=_STATUSES[score.status], raw_sharpe=raw,
            activity_count=score.original_fill_count, sample_count=score.sample_count,
            sample_std=std, metric_contract_id=self.contract.metric_id, economics_id=economics_id,
            window_start=expected_index[0], window_end=expected_index[-1],
            input_frontier=expected_index[-1], initial_capital=float(opening),
            initial_mark_equity=float(opening), output_ref=output,
            input_signature=input_signature, verification="original_result")
