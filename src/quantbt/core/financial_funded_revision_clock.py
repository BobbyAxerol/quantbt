"""Observed funding membership from actual dispatch and native revised facts.

The original payment is never recalculated. Missing canonical episodes retain
their observed costs outside the trade population. No account runs here.
"""
from dataclasses import dataclass, field
import hashlib

from .financial_actual_clock import FinancialClockBindingV2
from .financial_funded_outcome_source import FinancialFundedOutcomeSourceV1, _population
from .financial_funded_revision import _funding
from .financial_funding_attribution import FinancialFundingAttributionV1, _digest, _sha
from .financial_outcome_pages import _encode
from .financial_position_episodes import _unsigned, _signed
from .financial_revision_source import FinancialRevisionSourceV1, build_revision_source, project_revision, require, _reads
from .outcome_source import OutcomeUnavailable


@dataclass(frozen=True, slots=True, kw_only=True)
class FinancialFundedRevisionSourceV2:
    funded: FinancialFundedOutcomeSourceV1
    revision: FinancialRevisionSourceV1
    clock_binding: FinancialClockBindingV2
    schema: str = field(default='quantbt.financial-funded-revision-source.v2', init=False)
    producer: str = field(default='native_committed_revision_actual_dispatch_funding_v2', init=False)
    result_identity: str = field(init=False)

    def __post_init__(self):
        self._fields()
        object.__setattr__(self,'result_identity',self._identity())

    def _fields(self):
        require(type(self) is FinancialFundedRevisionSourceV2
            and type(self.funded) is FinancialFundedOutcomeSourceV1
            and type(self.revision) is FinancialRevisionSourceV1
            and type(self.clock_binding) is FinancialClockBindingV2,
            'exact funded/revision/actual-clock composition required')
        require(self.schema=='quantbt.financial-funded-revision-source.v2'
            and self.producer=='native_committed_revision_actual_dispatch_funding_v2',
            'funded revision v2 schema/producer mismatch')
        self.funded.validate(); self.revision.validate(); self.clock_binding.validate()
        require(self.funded.base==self.revision.base
            and self.clock_binding.executed==self.funded.binding,
            'actual clock and both financial vintages must own the same execution')
        self.clock_binding.clock.bind_pages(self.pages)
        rows,size=_population(self.pages)
        added_rows,added_size=_population(self.revision.revised)
        clock=self.clock_binding.clock
        limits=self.pages.metadata()['page_limits'];clock_reads=0
        for total,width in ((len(clock.event_rows),13),(len(clock.root_rows),5)):
            capacity=min(limits['page_rows'],(limits['maximum_page_cells']-3)//width)
            if capacity<=0:raise OutcomeUnavailable('actual clock page budget cannot retain one row')
            clock_reads+=max(1,(total+capacity-1)//capacity)
        if 2*(_reads(self.pages.metadata())+_reads(self.revision.revised.metadata())+clock_reads)>self.funded.limits[0]:
            raise OutcomeUnavailable('combined financial/actual-clock two-pass page budget is insufficient')
        if len(self.pages.rows('account.operations'))*len(self.pages.rows('carry.entitlements'))>2_000_000:
            raise OutcomeUnavailable('funded revision lot-membership projection exceeds two million work cells')
        if (rows+added_rows+self.funded.chronology.visited+len(clock.event_rows)+len(clock.root_rows)>self.funded.limits[1]
                or size+added_size+len(_encode(self.funded.chronology._payload()))
                    +len(clock.header_json)+sum(map(len,clock.event_rows+clock.root_rows))>self.funded.limits[2]):
            raise OutcomeUnavailable('combined funded revision/actual clock exceeds declared row/byte budget')

    def _identity(self):
        return hashlib.sha256(_encode([self.schema,self.producer,self.funded.result_identity,
            self.revision.result_identity,self.clock_binding.identity])).hexdigest()

    def validate(self):
        self._fields(); require(self.result_identity==self._identity(),'funded revision v2 identity mismatch')

    @property
    def binding(self): return self.funded.binding
    @property
    def pages(self): return self.funded.pages
    @property
    def currency_id(self): return self.funded.currency_id
    @property
    def currency(self): return self.funded.currency
    @property
    def quantum(self): return self.funded.quantum
    @property
    def profile(self): return 'actual_dispatch_observed_funded_'+self.revision.profile

    def to_metadata(self):
        self.validate()
        return dict(schema=self.schema,producer=self.producer,result_identity=self.result_identity,
            funded=self.funded.to_metadata(),revision=self.revision.to_metadata(),
            actual_clock=self.clock_binding.clock.to_metadata(),
            lens='CURRENT_FILL_ACCOUNTING_WITH_OBSERVED_ENTITLEMENT_RIGHTS',
            allocation='ACTUAL_DISPATCH_OPENING_OPERATION_OR_EXPLICIT_NON_EPISODE_COST',
            entitlement_model='AS_BOOKED_INVENTORY_NOT_VENUE_ECONOMIC_COMPLETENESS',
            maximum_lot_projection_cells=2_000_000,report_time_financial_executions=0)

    def __reduce__(self):
        self.validate()
        return _restore_source,(self.funded,self.revision,self.clock_binding,self.result_identity)


def _restore_source(funded,revision,clock,identity):
    value=FinancialFundedRevisionSourceV2(funded=funded,revision=revision,clock_binding=clock)
    require(value.result_identity==identity,'transported funded revision v2 identity mismatch')
    return value


def _actual_owner_selector(clock):
    """Only integer lot membership; gross/fees remain native committed facts."""
    events={row['event_id']:row for row in clock.events()}
    roots={row['operation_id']:row for row in clock.roots()}
    def select(operations,boundary,account,instrument):
        node=events.get(boundary['event_id'])
        require(node is not None and node['role']=='funding_entitlement'
            and node['actor']=='Exchange' and node['phase']=='FundingBoundary'
            and node['economic_at']==boundary['economic_at']
            and node['available_at']==boundary['available_at'],
            'funding boundary lacks its actual native dispatch')
        effective={}
        sequence={op['operation_id']:op['row'] for op in operations if op['parent_row'] is None}
        for op in operations:
            if op['parent_row'] is not None or op['kind'] not in ('PositionFill','Correction'): continue
            fact=roots.get(op['operation_id'])
            require(fact is not None and fact['dispatch_ordinal'] is not None,
                'original financial root lacks actual funding membership')
            if fact['dispatch_ordinal']>=node['dispatch_ordinal']: continue
            if op['kind']=='PositionFill': effective[op['operation_id']]=op
            else:
                require(op['target'] in effective,'funding correction precedes its actual original root')
                effective[op['target']]=operations[op['replacement_row']]
        selected=sorted((op for op in effective.values() if op['account']==account
            and op['instrument']==instrument and op['economic_at']<boundary['economic_at']),
            key=lambda op:(op['economic_at'],sequence[op['operation_id']]))
        lots,owner=0,None
        for op in selected:
            after=lots+op['lots']
            require(-(1<<63)<=after<1<<63,'actual funding lot projection overflow')
            if after==0: owner=None
            elif lots==0 or (lots>0)!=(after>0): owner=f"financial:{account}:{instrument}:{op['operation_id']}"
            lots=after
        return lots,owner
    return select


@dataclass(frozen=True, slots=True, kw_only=True)
class FinancialFundingAttributionV2:
    assigned: FinancialFundingAttributionV1
    actual_clock_identity: str
    unallocated_payments: tuple[tuple[int,int,str|None,int,int],...]
    identity: str = field(init=False)

    def __post_init__(self):
        self._fields(); object.__setattr__(self,'identity',_digest(self._payload()))

    def _fields(self):
        require(type(self) is FinancialFundingAttributionV2
            and type(self.assigned) is FinancialFundingAttributionV1
            and type(self.unallocated_payments) is tuple,'exact immutable actual funding attribution required')
        self.assigned.validate(); _sha(self.actual_clock_identity)
        ids={r[0] for r in self.assigned.payments}; entitlements={r[1] for r in self.assigned.payments}
        for row in self.unallocated_payments:
            require(type(row) is tuple and len(row)==5,'exact unallocated funding membership required')
            payment,entitlement,owner,amount,revision=row
            _unsigned(payment,'funding payment'); _unsigned(entitlement,'funding entitlement')
            _signed(amount,'native funding amount'); _unsigned(revision,'funding revision',32)
            require(payment not in ids and entitlement not in entitlements
                and (owner is None or type(owner) is str and bool(owner)),
                'duplicate/foreign unallocated funding payment')
            ids.add(payment); entitlements.add(entitlement)

    def _payload(self):
        return dict(schema='quantbt.financial.funding_attribution.v2',assigned=self.assigned.to_metadata(),
            actual_clock_identity=self.actual_clock_identity,unallocated_payments=self.unallocated_payments)

    def validate(self):
        self._fields(); require(self.identity==_digest(self._payload()),'actual funding attribution identity mismatch')

    @property
    def episode_amounts(self): return self.assigned.episode_amounts
    @property
    def payments(self): return self.assigned.payments+self.unallocated_payments
    @property
    def unallocated_count(self): return sum(r[3] for r in self.unallocated_payments)
    @property
    def funding_count(self):
        self.validate(); return self.assigned.funding_count+self.unallocated_count

    def to_metadata(self):
        self.validate()
        return dict(self._payload(),identity=self.identity,episode_amounts=self.episode_amounts,
            payments=self.payments,funding_count=self.funding_count,unallocated_count=self.unallocated_count,
            authority='OBSERVED_NATIVE_PAYMENTS_WITH_ACTUAL_DISPATCH_MEMBERSHIP',
            correction_membership='ORIGINAL_OBSERVED_RIGHTS_NOT_REPRICED_OR_REALLOCATED')


def validate_funded_revision_v2(result,source):
    require(type(source) is FinancialFundedRevisionSourceV2,'exact actual-clock funded revision source required')
    source.validate()
    from .financial_funded_outcome_source import validate_funded_native_facts
    validate_funded_native_facts(result,source.funded)
    source.clock_binding.validate_native(result.native)
    current=build_revision_source(result,source.funded.base)
    require(type(current) is FinancialRevisionSourceV1 and current==source.revision,
        'committed actual-clock funded revision changed between reads')
    recorded,correction=project_revision(source.revision,funding=True)
    orphan=[]
    assigned=_funding(source,recorded.projection,
        owner_selector=_actual_owner_selector(source.clock_binding.clock),orphan_payments=orphan)
    funding=FinancialFundingAttributionV2(assigned=assigned,
        actual_clock_identity=source.clock_binding.clock.identity,unallocated_payments=tuple(orphan))
    require(recorded.projection.net_count+funding.funding_count-correction['unallocated_void_fee_count']
        ==recorded.terminal_available_count-recorded.opening_available_count,
        'revised episodes/observed funding/non-episode costs do not conserve terminal cash')
    recorded.funding=funding
    correction.update(funding_membership='ACTUAL_DISPATCH_OBSERVED_OPENING_OPERATION_RIGHTS',
        unallocated_observed_funding_count=funding.unallocated_count,
        actual_clock_identity=source.clock_binding.clock.identity)
    return recorded,correction
