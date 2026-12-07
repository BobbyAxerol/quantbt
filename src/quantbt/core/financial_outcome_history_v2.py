"""Complete native linear lifetimes with imported funding/order/revision facts."""
from dataclasses import dataclass,field
from fractions import Fraction
import hashlib

from .financial_actual_clock import actual_clock_population
from .financial_history_segment import FinancialHistorySegmentV2,source_parts,segment_facts,capture_segment
from .financial_outcome_pages import _encode
from .financial_revision_source import require,_terminal_matches_revision
from .outcome_source import OutcomeUnavailable

_MAXIMUM_HISTORY_BYTES = 16 * 1024**2

@dataclass(frozen=True,slots=True,kw_only=True)
class FinancialOutcomeHistoryV2:
    segments:tuple
    schema:str=field(default='quantbt.financial-outcome-history.v2',init=False)
    producer:str=field(default='native_funded_order_revision_history_v2',init=False)
    result_identity:str=field(init=False)

    def __post_init__(self):
        self._fields();object.__setattr__(self,'result_identity',self._identity())

    def _fields(self):
        require(type(self) is FinancialOutcomeHistoryV2 and type(self.segments) is tuple
            and 1<=len(self.segments)<=64 and all(type(s) is FinancialHistorySegmentV2 for s in self.segments),
            'one to64 exact immutable funded/order history segments required')
        require(self.schema=='quantbt.financial-outcome-history.v2'
            and self.producer=='native_funded_order_revision_history_v2','history v2 schema/producer mismatch')
        size=0;cells=0
        for segment in self.segments:
            segment.validate();base,funded,revision=source_parts(segment.source)
            for pages in (base.pages,)+((revision.revised,) if revision else ()):
                size+=len(pages.metadata_json)+sum(len(r) for _,rows in pages.section_rows for r in rows)
            if funded:
                size+=len(_encode(funded.chronology._payload()))
                cells+=len(base.pages.rows('account.operations'))*len(base.pages.rows('carry.entitlements'))
            bindings = (segment.clock_binding, getattr(segment.source, 'clock_binding', None))
            distinct_clocks = {binding.clock.identity: binding.clock for binding in bindings if binding is not None}
            for clock in distinct_clocks.values():
                _, _, clock_bytes = actual_clock_population(clock, base.pages.metadata()['page_limits'])
                size += clock_bytes
        require(len({s.source.result_identity for s in self.segments})==len(self.segments),
            'duplicate native outcome history source')
        # Funding ownership may inspect the complete prefix for each boundary.
        total_roots=sum(len(s.source.pages.rows('account.operations')) for s in self.segments)
        boundaries=sum(s.source.pages.metadata()['sections'].get('carry.entitlements',0) for s in self.segments)
        if size>_MAXIMUM_HISTORY_BYTES or max(cells,total_roots*boundaries)>2_000_000:
            raise OutcomeUnavailable('complete outcome history exceeds16MiB or two million membership work cells')

    def _identity(self):
        return hashlib.sha256(_encode([self.schema,self.producer,[s.identity for s in self.segments]])).hexdigest()
    def validate(self):
        self._fields();require(self.result_identity==self._identity(),'native outcome history v2 identity mismatch')
    @property
    def currency(self):return self.segments[-1].source.currency
    def append(self,segment):return FinancialOutcomeHistoryV2(segments=(*self.segments,segment))
    def to_metadata(self):
        self.validate()
        return dict(schema=self.schema,producer=self.producer,result_identity=self.result_identity,
            segments=[dict(identity=s.identity,source_identity=s.source.result_identity,
                order_identity=s.order_identity,actual_clock_identity=s.clock_binding.identity if s.clock_binding else None)
                for s in self.segments],currency=self.currency,
            scope='CLOSED_IN_CURRENT_SCOPE_WITH_COMPLETE_NATIVE_LIFETIME_HISTORY',
            restore='EXPLICIT_IMPORTED_OPENING_STATE_NOT_DURABLE_RESTORE',
            report_time_financial_executions=0)
    def __reduce__(self):
        self.validate();return _restore,(self.segments,self.result_identity)

def _restore(segments,identity):
    value=FinancialOutcomeHistoryV2(segments=segments)
    require(value.result_identity==identity,'transported native history v2 identity mismatch')
    return value

def project_history(source):
    from .financial_outcome_history import _states
    from .financial_position_episodes import project_financial_position_episodes
    from .financial_history_funding import project_history_funding
    source.validate();facts=[];ids=set();events=set();fills=[];void_keys=set()
    for index,segment in enumerate(source.segments):
        current=segment_facts(segment,imported=bool(index));context=current.context
        header=context[0];base,_,_=source_parts(segment.source)
        operations=base.pages.rows('account.operations')
        roots=[r for r in operations if r['parent_row'] is None]
        root_ids={r['operation_id'] for r in roots};source_events={r['source_event_id'] for r in roots}
        require(not ids.intersection(root_ids) and not events.intersection(source_events),
            'stable unique native root/event identities required across imported history')
        ids.update(root_ids);events.update(source_events)
        require(all(header['declared_opening_at']<=r['economic_at']<=r['available_at']<=header['requested_as_of']
            for r in roots),'backdated or future imported financial root is ambiguous')
        if index:
            prior=source.segments[index-1];old=facts[-1].context
            require(prior.source.currency==segment.source.currency
                and Fraction(prior.quantum)==Fraction(segment.quantum)
                and prior.pages.rows('account.plan_currencies')==segment.pages.rows('account.plan_currencies'),
                'history currency quantum/rounding continuity mismatch')
            require(old[1:4]==context[1:4] and old[-1]==context[-2]
                and old[0]['requested_as_of']<=header['declared_opening_at']
                and _states(prior.pages,'terminal')==_states(segment.pages,'opening'),
                'history cash/units/position/basis/calendar continuity mismatch')
        facts.append(current);fills.extend(current.fills);void_keys.update(current.void_keys)
    first,last=facts[0].context,facts[-1].context
    projection=project_financial_position_episodes(tuple(fills),currency=last[2],
        opening_ns=first[0]['declared_opening_at'],closing_ns=last[0]['requested_as_of'],opening_positions=first[5])
    funding=project_history_funding(source.segments,projection,facts)
    void_cost=sum(f.void_fee_count for f in facts)
    require(_terminal_matches_revision(projection.terminal_positions,last[6],void_keys)
        and projection.net_count+funding['funding_count']-void_cost==last[-1]-first[-2],
        'whole-history native inventory/cash/funding/void cost conservation mismatch')
    return projection,first,last,funding,void_cost

def produce_history_outcomes(result, source, *, scope=None):
    from .financial_outcome_scope import available_before_scope
    from .financial_outcomes import _amount
    from ..metrics.report_contracts import ReportingContractV1,ReportingCoverageV1
    from ..metrics.reporting.ledger_inputs import RecordedOutcome,LedgerObservations
    from .executed_outcomes import ProducedOutcomesV1
    # Original current owner is re-read, including order/clock facts. Historical
    # sources remain immutable snapshots; reporting never re-executes them.
    require(capture_segment(result)==source.segments[-1],'current native history source changed between reads')
    projection,first,last,funding,void_cost=project_history(source)
    quantum=Fraction(source.segments[-1].quantum)
    records=tuple(RecordedOutcome(trade_id=r.trade_id,symbol=f'instrument:{r.instrument}',side=r.side,
        currency=source.currency,closed_at_ns=r.closed_at_ns,close_sequence=r.close_sequence,
        opened_at_ns=r.opened_at_ns,gross_pnl=_amount(r.gross_count,quantum),
        allocated_fee=_amount(r.fee_count,quantum),allocated_funding_cost=_amount(-funding['episode_amounts'][r.trade_id],quantum),
        net_pnl=_amount(r.net_count+funding['episode_amounts'][r.trade_id],quantum),close_reason=r.close_transition)
        for r in projection.episodes)
    coverage=ReportingCoverageV1(result_identity=source.result_identity,producer=source.producer,
        profile='native-count-funded-order-history-v2',ledger='complete',retained_rows=len(records),dropped_rows=0)
    ledger=LedgerObservations(records=records,coverage=coverage,matching='position_episode',valuation_time_ns=last[0]['requested_as_of'])
    start, end = (last[0]['declared_opening_at'], last[0]['requested_as_of']) if scope is None else scope
    baseline = available_before_scope(tuple(segment.pages for segment in source.segments), start)
    contract=ReportingContractV1(scope='full' if scope is None else 'scoped',
        unit='closed_trade',currency=source.currency,
        baseline_equity=_amount(baseline,quantum),baseline_time_ns=start,
        scope_end_ns=end,sampling='explicit_period_returns',annual_periods=365.,
        equity_clock='recorded_event',matching='position_episode',ledger_scope='closed_in_scope_lifetime',
        cost_basis='authoritative_net',slippage_basis='included_in_fill_price')
    return ProducedOutcomesV1(ledger,contract,source,tuple(dict(native_count_history=projection.to_metadata(),
        funding_attribution=funding,unallocated_void_fee_count=void_cost,
        history_opening_available_count=first[-2],current_opening_available_count=last[-2],
        scope_opening_available_count=baseline,
        terminal_available_count=last[-1],history_net_count=str(projection.net_count+funding['funding_count']-void_cost),
        actual_segments=len(source.segments),cost_scope='COMPLETE_LIFETIME_CLOSED_IN_CURRENT_SCOPE').items()))
