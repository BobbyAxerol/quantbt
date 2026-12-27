"""Carry lifetime attribution from exact committed native-count source segments.

This joins immutable facts, never recreates an account or guesses opening costs.
Importing a floating opening basis is the existing explicit request convention;
this is not a durable restore or a claim of exact rational-basis checkpointing.
"""
from dataclasses import dataclass, field, replace
from fractions import Fraction
import hashlib
import json
from types import MappingProxyType, SimpleNamespace

from .financial_outcome_source import FinancialOutcomeSourceV1, build_financial_outcome_source
from .outcome_source import OutcomeInvalid, OutcomeUnavailable


@dataclass(frozen=True, slots=True, kw_only=True)
class FinancialOutcomeHistoryV1:
    segments: tuple
    producer: str = field(default="native_financial_history_v1", init=False)
    schema: str = field(default="quantbt.financial-outcome-history.v1", init=False)
    result_identity: str = field(init=False)

    def __post_init__(self):
        if (type(self.segments) is not tuple or not 1 <= len(self.segments) <= 64
                or any(type(s) is not FinancialOutcomeSourceV1 for s in self.segments)):
            raise OutcomeInvalid("one to64 immutable actual native financial source segments required")
        for source in self.segments:
            source.validate()
            if source.profile != "static_linear_position_episode_v1":
                raise OutcomeUnavailable("history requires plain native linear fills; funded/corrected/order lineage needs its own joined authority")
        if len({s.result_identity for s in self.segments}) != len(self.segments):
            raise OutcomeInvalid("duplicate financial outcome history source")
        if sum(len(row) for s in self.segments for _, rows in s.pages.section_rows for row in rows) > 4*1024**2:
            raise OutcomeUnavailable("complete financial history exceeds its4MiB source cap")
        object.__setattr__(self, "result_identity", hashlib.sha256(json.dumps(
            [self.schema, [s.result_identity for s in self.segments]], separators=(',', ':')).encode()).hexdigest())

    @property
    def currency(self):
        return self.segments[-1].currency

    def to_metadata(self):
        return dict(schema=self.schema, producer=self.producer, result_identity=self.result_identity,
            segments=[s.result_identity for s in self.segments], currency=self.currency,
            scope="CLOSED_IN_CURRENT_SCOPE_WITH_COMPLETE_NATIVE_LIFETIME_HISTORY",
            restore="EXPLICIT_IMPORTED_OPENING_STATE_NOT_DURABLE_RESTORE")

    def append(self, source):
        return FinancialOutcomeHistoryV1(segments=(*self.segments, source))


def with_financial_outcome_history(result, previous):
    from .financial_outcome_history_v2 import FinancialOutcomeHistoryV2,project_history
    from .financial_history_segment import capture_segment,FinancialHistorySegmentV2
    if not previous:
        raise ValueError('actual prior financial result required for carry-in history')
    all_results=(*previous,result)
    if all(r.metadata.get('financial_outcome_history_v2') is None
        and type(build_financial_outcome_source(r)) is FinancialOutcomeSourceV1
        and build_financial_outcome_source(r).profile=='static_linear_position_episode_v1' for r in all_results):
        return _with_v1(result,previous)
    segments=[]
    for prior in previous:
        old=prior.metadata.get('financial_outcome_history_v1');new=prior.metadata.get('financial_outcome_history_v2')
        if old is not None and new is not None:raise OutcomeInvalid('conflicting native outcome histories')
        prefix=new if new is not None else old
        if prefix is not None:
            if segments:raise OutcomeInvalid('one complete ordered native outcome history prefix required')
            if type(prefix) is FinancialOutcomeHistoryV2:
                prefix.validate();segments.extend(prefix.segments)
            elif type(prefix) is FinancialOutcomeHistoryV1:
                segments.extend(FinancialHistorySegmentV2(source=s) for s in prefix.segments)
            else:raise OutcomeInvalid('exact typed native outcome history prefix required')
        segments.append(capture_segment(prior))
    prefix=FinancialOutcomeHistoryV2(segments=tuple(segments))
    project_history(prefix.append(capture_segment(result)))
    metadata={k:v for k,v in result.metadata.items() if k!='financial_outcome_history_v1'}
    return replace(result,metadata=MappingProxyType({**metadata,'financial_outcome_history_v2':prefix}))


def bound_history_source(result,source=None):
    """Use the same history selection for summaries and explicit scope views."""
    from .financial_outcome_history_v2 import FinancialOutcomeHistoryV2
    from .financial_history_segment import capture_segment
    old=result.metadata.get('financial_outcome_history_v1');new=result.metadata.get('financial_outcome_history_v2')
    if old is not None and new is not None:raise OutcomeInvalid('conflicting native outcome histories')
    if new is not None:
        if type(new) is not FinancialOutcomeHistoryV2:raise OutcomeInvalid('exact typed native outcome history v2 required')
        return new.append(capture_segment(result))
    source=build_financial_outcome_source(result) if source is None else source
    if old is not None:
        if type(old) is not FinancialOutcomeHistoryV1:raise OutcomeInvalid('typed complete financial outcome history required')
        source=old.append(source)
    return source


def _with_v1(result, previous):
    """Bind actual prior results to a completed imported-state result view."""
    if not previous:
        raise ValueError("actual prior financial result required for carry-in history")
    sources = []
    for prior in previous:
        prefix = prior.metadata.get("financial_outcome_history_v1")
        if prefix is not None:
            if sources or type(prefix) is not FinancialOutcomeHistoryV1:
                raise OutcomeInvalid("one complete ordered financial history prefix required")
            sources.extend(prefix.segments)
        sources.append(build_financial_outcome_source(prior))
    prefix = FinancialOutcomeHistoryV1(segments=tuple(sources))
    joined = prefix.append(build_financial_outcome_source(result))
    # Prove continuity before returning a view; no delayed optimistic certificate.
    _projection(joined)
    return replace(result, metadata=MappingProxyType({**result.metadata, "financial_outcome_history_v1": prefix}))


def _states(pages, side):
    return tuple(sorted((row['account'], row['instrument'], row['lots'], float(row['average_entry']).hex(),
                         row['realized_native_count']) for row in pages.rows('account.' + side + '_positions')))


def _projection(source):
    from .financial_outcome_projection import _recorded_context, _fills, _cash
    from .financial_position_episodes import project_financial_position_episodes
    fills, contexts, ids, events = [], [], set(), set()
    previous = None
    for segment in source.segments:
        segment.validate()
        context = _recorded_context(segment.pages, reporting_currency=segment.currency_id, allow_carry_in=bool(contexts))
        metadata, account, currency, units, instruments, opening_positions, terminal_positions, opening, terminal = context
        if previous is not None:
            old, old_context = previous
            if (old.currency != segment.currency or Fraction(old.quantum) != Fraction(segment.quantum)
                    or old.pages.rows('account.plan_currencies')[0]['rounding']
                    != segment.pages.rows('account.plan_currencies')[0]['rounding']):
                raise OutcomeInvalid("financial carry history currency quantum/rounding continuity mismatch")
            if (old_context[1:4] != context[1:4] or old_context[-1] != opening
                    or old_context[0]['requested_as_of'] > metadata['declared_opening_at']
                    or _states(old.pages, 'terminal') != _states(segment.pages, 'opening')):
                raise OutcomeInvalid("financial carry history cash/units/position/basis/calendar continuity mismatch")
        operations, actual = _fills(segment.pages, metadata, account, currency, instruments)
        if any(row.operation_id in ids for row in actual):
            raise OutcomeInvalid("stable unique operation identities required across linked economic history")
        if any(row.source_event_id in events for row in actual):
            raise OutcomeInvalid("stable unique source event identities required across linked economic history")
        ids.update(row.operation_id for row in actual)
        events.update(row.source_event_id for row in actual)
        net = sum((Fraction(row.after_realized_count-row.before_realized_count)-row.fee_count for row in actual), Fraction())
        _cash(segment.pages, operations, actual, opening, terminal, SimpleNamespace(currency=currency, net_count=net))
        fills.extend(actual)
        contexts.append(context)
        previous = segment, context
    first, last = contexts[0], contexts[-1]
    projection = project_financial_position_episodes(tuple(fills), currency=last[2],
        opening_ns=first[0]['declared_opening_at'], closing_ns=last[0]['requested_as_of'], opening_positions=first[5])
    if projection.terminal_positions != last[6] or projection.net_count != last[-1]-first[-2]:
        raise OutcomeInvalid("whole-history native inventory/cash/fee conservation mismatch")
    return projection, first, last


def produce_financial_history_outcomes(result, source, *, scope=None):
    from .financial_outcome_scope import available_before_scope
    from .financial_outcome_source import validate_financial_result, validate_financial_facts, validate_financial_units
    from ..metrics.report_contracts import ReportingContractV1, ReportingCoverageV1
    from ..metrics.reporting.ledger_inputs import RecordedOutcome, LedgerObservations
    from .financial_outcomes import _amount
    current = source.segments[-1]
    metadata = validate_financial_result(result, current.binding)
    validate_financial_facts(result, current)
    validate_financial_units(metadata, current.pages, current.currency_id)
    projection, first, last = _projection(source)
    quantum = Fraction(current.quantum)
    rows = tuple(RecordedOutcome(trade_id=row.trade_id, symbol=f'instrument:{row.instrument}', side=row.side,
        currency=source.currency, closed_at_ns=row.closed_at_ns, close_sequence=row.close_sequence,
        opened_at_ns=row.opened_at_ns, gross_pnl=_amount(row.gross_count, quantum),
        allocated_fee=_amount(row.fee_count, quantum), allocated_funding_cost=0.,
        net_pnl=_amount(row.net_count, quantum), close_reason=row.close_transition) for row in projection.episodes)
    coverage = ReportingCoverageV1(result_identity=source.result_identity, producer=source.producer,
        profile='native-count-carry-history-v1', ledger='complete', retained_rows=len(rows), dropped_rows=0)
    ledger = LedgerObservations(records=rows, coverage=coverage, matching='position_episode',
        valuation_time_ns=last[0]['requested_as_of'])
    start, end = (last[0]['declared_opening_at'], last[0]['requested_as_of']) if scope is None else scope
    baseline = available_before_scope(tuple(segment.pages for segment in source.segments), start)
    contract = ReportingContractV1(scope='full' if scope is None else 'scoped',
        unit='closed_trade', currency=source.currency,
        baseline_equity=_amount(baseline, quantum), baseline_time_ns=start,
        scope_end_ns=end, sampling='explicit_period_returns', annual_periods=365.,
        equity_clock='recorded_event', matching='position_episode', ledger_scope='closed_in_scope_lifetime',
        cost_basis='authoritative_net', slippage_basis='included_in_fill_price')
    from .executed_outcomes import ProducedOutcomesV1
    return ProducedOutcomesV1(ledger, contract, source, tuple(dict(native_count_history=projection.to_metadata(),
        current_opening_available_count=last[-2], scope_opening_available_count=baseline, terminal_available_count=last[-1],
        history_opening_available_count=first[-2], history_net_count=str(projection.net_count),
        actual_segments=len(source.segments), cost_scope='COMPLETE_LIFETIME_CLOSED_IN_CURRENT_SCOPE').items()))
