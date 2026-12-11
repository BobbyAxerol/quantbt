"""Shared WFO scorer for explicitly planned original native financial accounts."""
from dataclasses import replace
from time import perf_counter

import numpy as np

from ..core.financial_wfo import FinancialWfoProviderV1
from ..financial_wfo import FinancialWfoWindowV1
from ..metrics.financial_wfo import FinancialWfoScore, FinancialWfoStatus
from ..wfo_execution import execute_window
from .financial_wfo_policy import OOS_POLICY_KEY, preserved_oos_evidence


class FinancialWfoMeasurementError(ValueError):
    def __init__(self, score, *, context=None, fold_id=None):
        self.score = score
        self.context, self.fold_id = context, fold_id
        super().__init__(f"FINANCIAL_WFO_MEASUREMENT_{score.status.value}: {score.reason}")

    def undefined_is_metadata(self):
        score = self.score
        if (self.context != "anti-leakage in-sample search" and not (
                type(self.context) is str and self.context.startswith("is-only robustness subperiod "))):
            return None
        if (type(score) is not FinancialWfoScore or score.status not in {
                FinancialWfoStatus.ZERO_VARIANCE, FinancialWfoStatus.INSUFFICIENT}):
            return None
        score.validate_snapshot()
        if replace(score).identity != score.identity:
            raise ValueError("financial score identity changed")
        if (not score.valid.all() or score.bankruptcy_at_ns is not None
                or any(s is not FinancialWfoStatus.VALID for s in score.sample_status)):
            return None
        # Daily evidence is retained verbatim; the score identity also binds the
        # original physical observations without duplicating their event tape.
        return dict(schema="financial-wfo-undefined-is-v1", status=score.status.value,
            outcome_status="NO_VARIANCE" if score.status is FinancialWfoStatus.ZERO_VARIANCE
                else "INSUFFICIENT_SAMPLE",
            reason=score.reason, metric_identity=score.metric_identity,
            score_identity=score.identity, source_identity=score.source_identity,
            context=self.context, fold_id=self.fold_id, raw_sharpe=None,
            opening_at_ns=score.opening_at_ns, opening_nav=score.opening_nav,
            sample_count=score.sample_count, original_fill_count=score.original_fill_count,
            physical_observation_count=len(score.physical_times_ns),
            end_times_ns=score.end_times_ns.tolist(), nav=score.nav.tolist(),
            unit_nav=score.unit_nav.tolist(), returns=score.returns.tolist(),
            valid=score.valid.tolist(), sample_status=[s.value for s in score.sample_status],
            sample_reasons=list(score.sample_reasons))


class FinancialWfoEndpointScorerV1:
    meta_route_id = "native-financial-window-v1"
    meta_account_authority = "ORIGINAL_NATIVE_FINANCIAL_SESSION"
    meta_diagnostic_account_policy = "declared_independent_opening_state_v1"
    mode5_metric_policy = None
    _meta_witness = None

    def __init__(self, *, config, wf_config, symbols=None, meta_metric_support=False, **market):
        self.config, self.wf_config = config, wf_config
        self.provider = config.wfo_financial_provider
        if type(self.provider) is not FinancialWfoProviderV1:
            raise TypeError("financial WFO requires an explicit typed provider")
        self.score_config = replace(config.wfo_execution_config, report_level=self.provider.trial_retention)
        self.symbols = list(symbols or config.symbols or [self.provider.provider_id])
        self.meta_metric_support = bool(meta_metric_support)
        self._meta_economics_id = self.provider.economics_id
        if self.meta_metric_support:
            from ..optimization.meta_selection.financial_metrics import FinancialMetricAdapterV1
            self._meta_adapter = FinancialMetricAdapterV1()
        self.market_data = market.get("market_data")
        from ..core.financial_wfo_clock import FinancialCausalDeadlineV1
        self._deadline = FinancialCausalDeadlineV1()
        self._stats = dict(schema="financial-wfo-scorer-v1", financial_delegate_calls=0,
            prepare_and_execute_seconds=0., metric_report_seconds=0., financial_replays=0,
            market_cache_entries=0, scalar_placeholders=0, released_after_run=False)

    def bind_walkforward_context(self, context):
        self.market_data = context.data
        self._stats["walkforward_context_signature"] = context.signature

    def begin_causal_fold(self,fold):
        self._deadline.begin(fold)

    def seal_causal_fold(self,fold):
        self._deadline.seal(fold)

    def validate_walkforward_plan(self, index, folds):
        from ..core.financial_wfo import FinancialWfoPeriodV1
        from ..walkforward import _split_index_into_subperiods
        if self.wf_config.scoring_trading_days != 365 or self.wf_config.min_trades_per_year is not None:
            raise ValueError("financial WFO requires daily365 and no legacy trade-frequency penalty")
        if self.wf_config.mode5_calibration is not None:
            raise NotImplementedError("financial WFO has no certified diagnostics-first Mode5 metric projection")
        for fold in folds:
            calendars = [fold.train_index, fold.test_index]
            if self.wf_config.optimization_mode == "mode_4_is_only_robust":
                calendars.extend(_split_index_into_subperiods(fold.train_index, self.wf_config.is_subperiods))
            for calendar in calendars:
                if len(calendar) < 2 or str(calendar.tz) != "UTC":
                    raise ValueError("financial WFO requires exact UTC calendars")
                values = calendar.as_unit("ns").asi8
                interval = int(values[1]-values[0])
                if np.any(np.diff(values) != interval):
                    raise ValueError("financial WFO calendar contains missing execution intervals")
                FinancialWfoPeriodV1(opening_at_ns=int(values[0])-interval,
                    closing_at_ns=int(values[-1]), first_action_at_ns=int(values[0]), interval_ns=interval)

    def __call__(self, *, data, output, index, fold, params, context, trading_days,
                 _quantbt_prepared_window=None):
        if (type(output) is not FinancialWfoWindowV1 or output.provider is not self.provider
                or not output.params == params):
            raise ValueError("financial WFO payload must bind the configured provider and applied params")
        if trading_days != 365:
            raise ValueError("financial WFO scorer is versioned to UTC daily annualization 365")
        start = perf_counter()
        result = execute_window(self.score_config, data, output.slice(index), symbols=self.symbols)
        self._stats["prepare_and_execute_seconds"] += perf_counter()-start
        self._stats["financial_delegate_calls"] += 1
        score = result.score
        unavailable = preserved_oos_evidence(score,
            policy=self.wf_config.metadata.get(OOS_POLICY_KEY, "raise"),
            context=context, fold_id=fold.fold_id)
        if score.status is not FinancialWfoStatus.VALID:
            if unavailable is None:
                raise FinancialWfoMeasurementError(score, context=context, fold_id=fold.fold_id)
            # Validate original account/window provenance even with meta disabled.
            from ..optimization.meta_selection.common import MetaRecordError
            from ..optimization.meta_selection.financial_metrics import FinancialMetricAdapterV1
            from ..optimization.meta_selection.observer import market_signature
            if result.metadata.get("financial_wfo_source_signature") != output.source_signature:
                raise MetaRecordError("META_DOMAIN_RESULT_UNBOUND: financial window source differs")
            FinancialMetricAdapterV1().observe(result, expected_index=index,
                economics_id=self._meta_economics_id, input_signature=market_signature(data, index))
        if self.wf_config.min_trades_per_year is not None:
            raise NotImplementedError("financial WFO activity is native fills, not the legacy closed-trade penalty")
        row = dict(sharpe=score.raw_sharpe if unavailable is None else float("nan"),
            trade_count=float("nan"), turnover=float("nan"),
            mean_return=score.mean_return,
            volatility=float(np.std(score.returns, ddof=1)) if score.sample_count > 1 else float("nan"),
            max_drawdown_pct=100.*score.max_drawdown if score.max_drawdown is not None else float("nan"),
            profit_factor=float("nan"),
            financial_metric_status=score.status.value, financial_metric_identity=score.identity,
            original_fill_count=score.original_fill_count, activity_definition="native_original_fill_count_v1")
        if self.wf_config.metadata.get(OOS_POLICY_KEY, "raise") != "raise":
            row.update(financial_metric_reason=score.reason,
                financial_undefined_oos_measurement=unavailable)
        if self.meta_metric_support:
            from ..optimization.meta_selection.common import wire
            from ..optimization.meta_selection.observer import market_signature
            row["meta_observation"] = wire(self._meta_adapter.observe(result, expected_index=index,
                economics_id=self._meta_economics_id, input_signature=market_signature(data, index)))
        return row

    def score_batch(self, tasks):
        from ..optimization.work_lineage import physical_task
        rows = []
        for ordinal, task in enumerate(tasks):
            with physical_task(ordinal):
                rows.append(self(**task))
        return rows

    def wfo_execution_reuse_contract(self):
        return None

    def deterministic_is_shard_reuse_contract(self):
        if self.wf_config.metadata.get("deterministic_is_shard_reuse") != "no_rng_v1":
            return None
        return {"schema":"deterministic-is-shard-reuse-v1", "no_rng":True}

    def prepared_cache_metadata(self):
        return dict(self._stats,financial_selection_clocks=tuple(self._deadline.records))

    def release_prepared_state(self):
        self.market_data = None
        self._stats["released_after_run"] = True
