"""Financial request bindings; execution remains with the existing native owner."""
from types import SimpleNamespace

import numpy as np
import pandas as pd

from ....core.financial_wfo import FinancialWfoProviderV1
from ....core.wfo_preparation import split_datetime_index_into_subperiods_v1
from ....financial_wfo import FinancialWfoWindowV1
from ..common import MetaRecordError, digest
from ..financial_metrics import FinancialMetricAdapterV1, financial_period_for_index
from ..observer import market_signature
from ..witness import PreparedMetricWitness
from .base import DomainAdapter
from .contracts import DomainCompatibility, InputKind, MarketBinding
from .execution import ExecutionDomainAdapter


class FinancialDomainAdapter(ExecutionDomainAdapter):
    def __init__(self, runtime):
        DomainAdapter.__init__(self, runtime)
        scorer, config = runtime.engine.scorer, runtime.engine.config
        execution = scorer.score_config
        if (getattr(scorer, "meta_route_id", None) != "native-financial-window-v1"
                or type(scorer.provider) is not FinancialWfoProviderV1
                or scorer._meta_economics_id != scorer.provider.economics_id
                or type(scorer._meta_adapter) is not FinancialMetricAdapterV1
                or scorer._meta_witness is not None
                or execution.mode not in {"orders", "native_event_strategy"}
                or execution.metadata.get("financial_contract") != "native_currency_v1"
                or execution.metadata.get("event_accounting_backend") != "native_currency_v1"
                or config.target_mode != "event_driven"
                or config.scoring_backend != "endpoint"
                or config.calendar_contract != "exact_v2"
                or config.strategy_lifecycle_policy != "isolated_v1"
                or config.fold_account_policy != "carry_position"
                or config.optimization_mode != "mode_4_is_only_robust"
                or config.optimization_schedule != "per_fold_causal"):
            raise MetaRecordError("META_ROUTE_UNSUPPORTED: explicit financial Mode 4 causal contract required")
        self.domain, self.input_kind = "financial", InputKind.FINANCIAL_REQUEST
        self.execution_contract = SimpleNamespace(legacy_family=False)

    def compatibility(self):
        scorer, config = self.runtime.engine.scorer, self.runtime.engine.config
        provider, execution = scorer.provider, scorer.score_config
        profile = {key: execution.metadata.get(key) for key in (
            "financial_contract", "event_accounting_backend", "financial_order_input_mode",
            "event_driven_facade")}
        nominal = dict(provider=provider.provider_id, schema=provider.schema_version,
            economics=provider.economics_id, profile=profile)
        return DomainCompatibility(self.domain, self.input_kind, tuple(scorer.symbols),
            config.calendar_contract, digest(nominal),
            digest(dict(authority="original_native_financial_request", economics=provider.economics_id)),
            provider.economics_id, scorer._meta_adapter.contract.metric_id,
            digest(dict(schema="financial-wfo-window-v1", clock="hourly_close_boundaries_v1",
                opening="separate_midnight", closing="passive_economics_no_new_decision",
                event_order="existing_native_causal_clock")),
            "declared_independent_opening_state_v1", "one_native_continuous_carry_account_v1",
            "original_financial_daily_nav_exact_twr_v1")

    @property
    def metadata(self):
        return {**DomainAdapter.metadata.fget(self), "legacy_family_identity_preserved": False,
            "metric_authority": "original_native_financial_daily_nav_v1",
            "market_frame_authority": "CALLER_STRATEGY_INPUT_NOT_FINANCIAL_VALUATION",
            "software_status": "SOFTWARE_QUALIFICATION_PENDING", "empirical_promotion": False,
            "economic_evidence": "FINANCIAL_QUALIFICATION_PENDING"}

    def validate_payload(self, payload, index):
        if (type(payload) is not FinancialWfoWindowV1
                or payload.provider is not self.runtime.engine.scorer.provider or payload.parts):
            raise MetaRecordError("META_DOMAIN_INPUT_MISMATCH: independent typed financial window required")
        period = financial_period_for_index(index)
        if payload.slice(index).period != period:
            raise MetaRecordError("META_DOMAIN_INPUT_MISMATCH: financial calendar differs")

    def validate_market(self, data, index, folds):
        self._check()
        if (not isinstance(data, pd.DataFrame) or not data.index.equals(index)
                or not len(data.columns) or not data.columns.is_unique):
            raise MetaRecordError("META_DOMAIN_INPUT_MISMATCH: exact caller frame calendar required")
        try:
            finite = np.isfinite(data.to_numpy(dtype=np.float64)).all()
        except (TypeError, ValueError) as error:
            raise MetaRecordError("META_DOMAIN_INPUT_MISMATCH: finite caller frame required") from error
        if not finite:
            raise MetaRecordError("META_DOMAIN_INPUT_MISMATCH: finite caller frame required")
        financial_period_for_index(index)
        folds = tuple(folds)
        if not folds or len(folds) > self.runtime.config.max_folds:
            raise MetaRecordError("META_ROUTE_UNSUPPORTED: financial fold capacity exceeded")
        scorer, config = self.runtime.engine.scorer, self.runtime.engine.config
        for fold in folds:
            for window in (fold.train_index, fold.test_index):
                financial_period_for_index(window)
                if np.any(index.get_indexer(window) < 0):
                    raise MetaRecordError("META_DOMAIN_INPUT_MISMATCH: financial fold outside caller calendar")
            for shard in split_datetime_index_into_subperiods_v1(fold.train_index, config.is_subperiods):
                financial_period_for_index(shard)
        validator = getattr(scorer, "validate_walkforward_plan", None)
        if callable(validator):
            validator(index, folds)
        source = market_signature(data, index, config=scorer.score_config)
        self.market_binding = MarketBinding(self.runtime.context.run_id, source,
            digest(PreparedMetricWitness.calendar_key(index)), scorer.provider.economics_id,
            digest(dict(authority="native_financial_request", economics=scorer.provider.economics_id)),
            self.compatibility())
        self.stats["market_validations"] += 1

    def observe(self, binding, result, *, metric_adapter, economics_id, prepared_witness=None):
        self._validate_binding(binding)
        scorer = self.runtime.engine.scorer
        if (type(metric_adapter) is not FinancialMetricAdapterV1
                or economics_id != scorer.provider.economics_id
                or dict(binding.params) != dict(binding.payload.params)
                or result.metadata.get("financial_wfo_source_signature") != binding.payload.source_signature):
            raise MetaRecordError("META_DOMAIN_RESULT_UNBOUND: financial provider/params/source differ")
        return super().observe(binding, result, metric_adapter=metric_adapter,
            economics_id=economics_id, prepared_witness=prepared_witness)
