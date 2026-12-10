"""Financial WFO delegates one request to the existing native session owner."""
from dataclasses import dataclass, replace
from types import MappingProxyType

from ..core.financial_transport import financial_component
from ..metrics.financial_wfo import FinancialWfoScore, score_financial_wfo
from ..metrics.work_capture import observe_metric_call
from ..optimization.work_capture import current_capture, work_span
from ..optimization.work_lineage import account_scope
from ..optimization.reactive_result_report_work import (
    observe_original_result_report, register_financial_result, transfer_financial_result,
)
from .financial_replay_adapter import NativeFinancialReplayResult
from .financial_wfo_adapter import execute_financial_wfo_account
from ._financial_callback import FinancialCallbackPolicy
from ._financial_wfo_ownership import claim_financial_wfo_actor


class _PermittedFinancialCallbacks(FinancialCallbackPolicy):
    def __init__(self, strategy, periods):
        self.strategy, self.periods = strategy, periods
        if not callable(getattr(strategy, "on_order_event", None)):
            raise TypeError("financial WFO callback must implement on_order_event")

    def on_order_event(self, context):
        return self.dispatch_order_callback(context, None)

    def dispatch_order_callback(self, context, work):
        at = context.received_at
        # Native economics/received facts still advance at closing boundaries.
        # Only new user decisions are suppressed; no pending order is canceled.
        if not any(p.first_action_at_ns <= at < p.closing_at_ns for p in self.periods):
            return ()
        if work is not None:
            work.callback()
            return self.strategy.on_order_event(context)
        if current_capture() is None:
            return self.strategy.on_order_event(context)
        with work_span("user_callback", "FinancialWfo.permitted_user_callback",
                       labels=(("received_at_ns", int(at)),)):
            return self.strategy.on_order_event(context)


@dataclass(frozen=True, slots=True, weakref_slot=True)
class FinancialWfoResultV1(NativeFinancialReplayResult):
    score: FinancialWfoScore | None = None

    @observe_original_result_report
    @observe_metric_call(source="FinancialWfoResultV1.full_report", operation="report_read")
    def full_report(self, trading_days=365, scope="auto", *, reporting=None):
        if trading_days != 365 or scope not in {"auto", "full", "test", "oos"} or reporting is not None:
            raise ValueError("financial WFO uses its explicit UTC daily 365/exact-flow measurement contract")
        score = self.score
        if score is None:
            raise RuntimeError("financial WFO original score is missing")
        score.validate_snapshot()
        return {**super(FinancialWfoResultV1, self).summary(),
            "performance_status": score.status.value, "performance_reason": score.reason,
            "metric_contract": score.metric_identity, "metric_identity": score.identity,
            "raw_sharpe": score.raw_sharpe, "total_return": score.total_return,
            "max_drawdown": score.max_drawdown, "daily_mean_return": score.mean_return,
            "daily_observations": score.sample_count,
            "opening_nav": score.opening_nav, "opening_at_ns": score.opening_at_ns,
            "original_fill_count": score.original_fill_count,
            "activity_status": score.activity_status,
            "terminal_policy": "MARK_AND_RETAIN_OBLIGATIONS_NO_IMPLICIT_FLATTEN"}

    def summary(self):
        return self.full_report()


def _measure_original_daily_nav(result, request, grid_times, opening_at, *, binding=None):
    from ..metrics.work_capture import current_metric_capture, metric_work_scope

    if current_metric_capture() is None:
        return score_financial_wfo(result, request, grid_times, opening_at)
    with metric_work_scope("FinancialWfo.original_daily_nav_measurement", "observation",
                           binding=binding):
        return score_financial_wfo(result, request, grid_times, opening_at)


def execute_financial_window(config, window):
    from ..endpoint import QuantBTEndpoint
    from ..core.financial_wfo_economics import financial_wfo_economics_identity

    labels = ()
    if current_capture() is not None:
        first = (window.parts[0] if window.parts else window).period
        last = (window.parts[-1] if window.parts else window).period
        labels = (("closing_at_ns", last.closing_at_ns), ("continuous_deployment", bool(window.parts)),
                  ("first_action_at_ns", first.first_action_at_ns),
                  ("opening_at_ns", first.opening_at_ns), ("retention", config.report_level),
                  ("route", window.route), ("source_signature", window.source_signature))
    with work_span("financial_window", "execute_financial_window", labels=labels) as work, \
            account_scope(None if work is None else work.id) as invocation:
        execution = window.prepare(config.report_level)
        request = financial_component(execution.request)
        identity = None
        if work is not None:
            from ..metrics.financial_wfo import financial_wfo_request_identity
            identity = financial_wfo_request_identity(request)
            work.bind_request(identity)
            if invocation is not None:
                invocation.bind_request(identity)
        strategy = None if execution.strategy_factory is None else execution.strategy_factory()
        periods = tuple(child.period for child in window.parts) if window.parts else (window.period,)
        if strategy is not None:
            claim_financial_wfo_actor(strategy)
            strategy = _PermittedFinancialCallbacks(strategy, periods)
        if work is not None:
            work.set_phase("execution")
        if execution.portfolio is None:
            result = execute_financial_wfo_account(QuantBTEndpoint(config), execution.request, strategy=strategy)
        else:
            result = execute_financial_wfo_account(
                QuantBTEndpoint(config), execution.request, portfolio=execution.portfolio, periods=periods, work=work,
            )
        plan = request.observation_plan
        if work is not None:
            work.set_phase("measurement")
        score = _measure_original_daily_nav(result, request, plan.grid_times, plan.opening_at,
                                           binding=identity)
        meta = {**result.metadata, "financial_wfo_economics_id": financial_wfo_economics_identity(request),
            "financial_wfo_source_signature": window.source_signature,
            "wfo_execution_window": dict(schema=window.schema, route=window.route,
                diagnostic_account="DECLARED_INDEPENDENT_OPENING_STATE",
                account_role="continuous_deployment" if window.parts else "independent_diagnostic",
                final_stitch="ONE_NATIVE_ACCOUNT_FROM_SEALED_POLICIES",
                opening_at_ns=plan.opening_at, closing_at_ns=request.as_of,
                first_permitted_action_at_ns=(window.parts[0] if window.parts else window).period.first_action_at_ns,
                closing_decision_policy="VALUATION_AND_PASSIVE_ECONOMICS_ONLY", financial_replays=0)}
        result = FinancialWfoResultV1(result.native, MappingProxyType(meta), result.observation_history, score)
        register_financial_result(result, identity)
        return result


def attach_financial_wfo_result(result, wf_result, scorer):
    audit = wf_result.metadata.get("research_audit")
    if audit is not None:
        audit.finalize_financial(result)
        wf_result.metadata["research_audit_summary"] = audit.metadata()
    metadata = dict(wf_result.metadata)
    capture = current_capture()
    if capture is not None:
        lineage = capture.lineage_snapshot()
        if lineage is not None:
            metadata["actual_work_lineage"] = {**lineage.metadata(),
                "scope": "THROUGH_PUBLIC_DEPLOYMENT_NOT_EXTERNAL_REPLAYS"}
    metadata.update(params=wf_result.params, fold_table=wf_result.fold_table,
        trial_table=wf_result.trial_table, candidate_table=wf_result.candidate_table,
        best_trial=wf_result.best_trial, report_scope="oos",
        prepared_scoring_cache=scorer.prepared_cache_metadata())
    original = result
    result = replace(result, metadata=MappingProxyType({**result.metadata,
        "walk_forward": MappingProxyType(metadata), "walk_forward_result": wf_result}))
    transfer_financial_result(original, result)
    wf_result.backtest_result = result
    scorer.release_prepared_state()
    return result
