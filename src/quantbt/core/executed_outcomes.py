"""Cold executed-outcome producer over an admitted native account witness."""
from __future__ import annotations
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .event_outcome_source import EventOutcomeSourceV1
    from .intrabar_outcome_source import IntrabarOutcomeSourceV1
    from .financial_outcome_source import FinancialOutcomeSourceV1
    from .financial_funded_outcome_source import FinancialFundedOutcomeSourceV1
    from .financial_funded_revision import FinancialFundedRevisionSourceV1
    from .financial_funded_revision_clock import FinancialFundedRevisionSourceV2
    from .financial_revision_source import FinancialRevisionSourceV1

from ..metrics.report_contracts import ReportingContractV1, ReportingCoverageV1
from ..metrics.reporting.ledger_inputs import LedgerObservations
from .outcome_episodes import collect_position_episodes, near
from .outcome_source import (
    ExecutedOutcomeSourceV1, OutcomeInvalid as OutcomeInvalid, OutcomeUnavailable as OutcomeUnavailable,
    completed_paths_identity, exact_trace_identity,
)


@dataclass(frozen=True, slots=True)
class ProducedOutcomesV1:
    ledger: LedgerObservations
    contract: ReportingContractV1
    source: ExecutedOutcomeSourceV1 | IntrabarOutcomeSourceV1 | EventOutcomeSourceV1 | FinancialOutcomeSourceV1 | FinancialFundedOutcomeSourceV1 | FinancialRevisionSourceV1 | FinancialFundedRevisionSourceV1 | FinancialFundedRevisionSourceV2
    reconciliation: tuple = ()


def produce_completed_actions(result, produced):
    """Use native membership after episode validation, not an inferred action ID."""
    from .intrabar_actions import produce_intrabar_actions

    return produce_intrabar_actions(result, produced)


def produce_completed_outcomes(result, *, history_scope=None):
    metadata = getattr(result, "metadata", {}) or {}
    source = metadata.get("executed_outcome_source_v1")
    if source is None:
        raise OutcomeUnavailable(metadata.get("executed_outcome_unavailable_reason",
            "complete admitted executed-outcome source is not retained"))
    if type(source) is not ExecutedOutcomeSourceV1:
        from .financial_revision_source import FinancialRevisionSourceV1
        from .financial_funded_revision import FinancialFundedRevisionSourceV1
        from .financial_funded_revision_clock import FinancialFundedRevisionSourceV2
        if type(source) in (FinancialRevisionSourceV1,FinancialFundedRevisionSourceV1,FinancialFundedRevisionSourceV2):
            from .financial_outcomes import produce_financial_outcomes
            return produce_financial_outcomes(result, source)
        from .financial_outcome_history import FinancialOutcomeHistoryV1
        from .financial_outcome_history_v2 import FinancialOutcomeHistoryV2,produce_history_outcomes
        if type(source) is FinancialOutcomeHistoryV2:
            return produce_history_outcomes(result, source, scope=history_scope)
        if type(source) is FinancialOutcomeHistoryV1:
            from .financial_outcome_history import produce_financial_history_outcomes
            return produce_financial_history_outcomes(result, source, scope=history_scope)
        from .bar_outcome_source import BarOutcomeSourceV1
        if type(source) is BarOutcomeSourceV1:
            from .bar_outcomes import produce_bar_outcomes
            return produce_bar_outcomes(result, source)
        from .event_outcome_source import EventOutcomeSourceV1, EventOutcomeSourceV2, EventOutcomeSourceV3
        if type(source) in (EventOutcomeSourceV1, EventOutcomeSourceV2, EventOutcomeSourceV3):
            from .event_outcomes import produce_event_outcomes
            return produce_event_outcomes(result, source)
        from .intrabar_outcome_source import IntrabarOutcomeSourceV1
        if type(source) is IntrabarOutcomeSourceV1:
            from .intrabar_outcomes import produce_intrabar_outcomes
            return produce_intrabar_outcomes(result, source)
        from .financial_outcome_source import FinancialOutcomeSourceV1
        if type(source) is FinancialOutcomeSourceV1:
            from .financial_outcomes import produce_financial_outcomes
            return produce_financial_outcomes(result, source)
        from .financial_funded_outcome_source import FinancialFundedOutcomeSourceV1
        if type(source) is FinancialFundedOutcomeSourceV1:
            from .financial_outcomes import produce_financial_outcomes
            return produce_financial_outcomes(result, source)
    if type(source) is not ExecutedOutcomeSourceV1:
        raise OutcomeInvalid("typed executed-outcome source required")
    if metadata.get("engine_id") != "fill_replay_v2_rust" or metadata.get("accounting_authority") != "linear_gross_cross_v1":
        raise OutcomeInvalid("completed result has a different native accounting authority")
    index = result.equity.index
    if (len(index) != source.bar_count or int(index[0].value) != source.opening_ns
            or int(index[-1].value) != source.closing_ns):
        raise OutcomeUnavailable("automatic closed outcomes require the exact full executed scope")
    if tuple(result.symbols) != source.symbols or metadata.get("data_signature") != source.market_signature:
        raise OutcomeInvalid("executed-outcome symbols or market identity mismatch")
    near(float(result.initial_capital), source.initial_cash, "completed opening cash")
    if completed_paths_identity(result, source.symbols) != source.paths_identity:
        raise OutcomeInvalid("completed account paths differ from admitted executed outcome source")
    trace = metadata.get("canonical_trace_v2")
    if (len(getattr(trace, "rows", ())) != source.trace_rows or exact_trace_identity(trace) != source.trace_exact_identity
            or trace.fingerprint() != source.trace_fingerprint):
        raise OutcomeInvalid("executed-outcome trace content or completeness mismatch")
    records = collect_position_episodes(source, trace, timestamps_ns=index.as_unit("ns").asi8)
    coverage = ReportingCoverageV1(result_identity=source.result_identity, producer=source.producer,
        profile="executed-position-episodes-v1", ledger="complete", retained_rows=len(records), dropped_rows=0)
    ledger = LedgerObservations(records=records, coverage=coverage, matching="position_episode",
        valuation_time_ns=source.closing_ns)
    contract = ReportingContractV1(scope="full", unit="closed_trade", currency=source.currency,
        baseline_equity=source.initial_cash, baseline_time_ns=source.opening_ns, scope_end_ns=source.closing_ns,
        sampling="observed_bar", annual_periods=365., equity_clock="bar_close", matching="position_episode",
        ledger_scope="closed_in_scope_lifetime")
    return ProducedOutcomesV1(ledger, contract, source)
