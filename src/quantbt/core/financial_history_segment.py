"""Immutable original-owner facts at an explicit imported lifetime boundary."""
from dataclasses import dataclass,field
import hashlib

from .financial_outcome_source import FinancialOutcomeSourceV1,build_financial_outcome_source
from .financial_funded_outcome_source import FinancialFundedOutcomeSourceV1
from .financial_revision_source import FinancialRevisionSourceV1,require,_lineage
from .financial_funded_revision import FinancialFundedRevisionSourceV1
from .financial_funded_revision_clock import FinancialFundedRevisionSourceV2
from .financial_actual_clock import FinancialClockBindingV2,METADATA_KEY
from .financial_outcome_pages import _encode
from .outcome_source import OutcomeUnavailable

_TYPES=(FinancialOutcomeSourceV1,FinancialFundedOutcomeSourceV1,FinancialRevisionSourceV1,
    FinancialFundedRevisionSourceV1,FinancialFundedRevisionSourceV2)

def source_parts(source):
    require(type(source) in _TYPES,'exact supported native lifetime segment source required')
    source.validate()
    funded=(source if type(source) is FinancialFundedOutcomeSourceV1 else
        source.funded if type(source) in (FinancialFundedRevisionSourceV1,FinancialFundedRevisionSourceV2) else None)
    revision=(source if type(source) is FinancialRevisionSourceV1 else
        source.revision if type(source) in (FinancialFundedRevisionSourceV1,FinancialFundedRevisionSourceV2) else None)
    base=revision.base if revision else funded.base if funded else source
    return base,funded,revision

@dataclass(frozen=True,slots=True,kw_only=True)
class FinancialHistorySegmentV2:
    source:object
    order_identity:str|None=None
    pending_orders:tuple=()
    clock_binding:FinancialClockBindingV2|None=None
    identity:str=field(init=False)

    def __post_init__(self):
        self._fields();object.__setattr__(self,'identity',self._identity())

    def _fields(self):
        require(type(self) is FinancialHistorySegmentV2,'exact native history segment required')
        base,_,_=source_parts(self.source)
        require(type(self.pending_orders) is tuple and all(type(v) is str for v in self.pending_orders),
            'immutable actual order boundary required')
        if base.profile=='order_linear_position_episode_v1':
            require(type(self.order_identity) is str and len(self.order_identity)==64
                and all(v in '0123456789abcdef' for v in self.order_identity),'actual terminal order facts required')
        else:require(self.order_identity is None and not self.pending_orders,'static history cannot invent order facts')
        if self.clock_binding is not None:
            require(type(self.clock_binding) is FinancialClockBindingV2,'exact actual history clock required')
            self.clock_binding.validate()
            require(self.clock_binding.executed==base.binding,'history clock must own original native execution')
            self.clock_binding.clock.bind_pages(base.pages)

    def _identity(self):
        return hashlib.sha256(_encode(['quantbt.financial-history-segment.v2',self.source.result_identity,
            self.order_identity,self.pending_orders,self.clock_binding.identity if self.clock_binding else None])).hexdigest()

    def validate(self):
        self._fields();require(self.identity==self._identity(),'native history segment identity mismatch')

    @property
    def pages(self):
        _,_,revision=source_parts(self.source)
        return revision.revised if revision else self.source.pages
    @property
    def quantum(self):return self.source.quantum

    def __reduce__(self):
        self.validate()
        return _restore,(self.source,self.order_identity,self.pending_orders,self.clock_binding,self.identity)

def _restore(source,order,pending,clock,identity):
    value=FinancialHistorySegmentV2(source=source,order_identity=order,pending_orders=pending,clock_binding=clock)
    require(value.identity==identity,'transported native history segment identity mismatch')
    return value

def capture_segment(result):
    from .financial_action_orders import order_obligations
    source=build_financial_outcome_source(result)
    account=source.pages.rows('account.plan_accounts')
    require(len(account)==1,'single physical owner required for linear lifetime')
    pending,order=order_obligations(result,account[0]['account'])
    clock=result.metadata.get(METADATA_KEY)
    if clock is not None:
        require(type(clock) is FinancialClockBindingV2,'exact original native clock binding required')
        clock.validate_native(result.native)
    elif result.metadata.get('financial_actual_clock_status_v2',{}).get('status')=='INVALID':
        from .outcome_source import OutcomeInvalid
        raise OutcomeInvalid('original history actual clock capture is invalid')
    return FinancialHistorySegmentV2(source=source,order_identity=order,pending_orders=tuple(pending),clock_binding=clock)

def segment_facts(segment,*,imported):
    """Validate domain authority before granting its sections to common counts."""
    from .financial_linear_facts import committed_linear_facts
    from .financial_order_outcome_projection import _context,_ALLOWED_SECTIONS,_FUNDING_SECTIONS
    from .financial_action import _pending
    segment.validate();base,funded,revision=source_parts(segment.source)
    original=base.pages;metadata=original.metadata();extra=frozenset()
    is_order=base.profile=='order_linear_position_episode_v1'
    if metadata['groups']['carry_package']['status']=='COMPLETE':
        _context(original,metadata,funding=funded is not None,execution=is_order)
        extra=frozenset(_ALLOWED_SECTIONS|(_FUNDING_SECTIONS if funded else set()))
    # Inventory is joined explicitly. All other carry obligations must have
    # discharged before importing; their absence cannot be inferred from cash.
    pending=[v for v in _pending(original) if not v.startswith('position:')]
    if pending or segment.pending_orders:
        raise OutcomeUnavailable('imported outcome boundary retains order/carry/funding obligations')
    if revision:
        for name in ('plan_accounts','plan_currencies','plan_instruments','opening_balances','opening_positions',
                'terminal_balances','terminal_positions'):
            require(original.rows('account.'+name)==revision.revised.rows('account.'+name),
                'history revised native '+name+' differs from original owner')
        require(all(metadata[k]==revision.revised.metadata()[k] for k in
            ('requested_as_of','declared_opening_at','profile_revision')),'history revised scope/profile mismatch')
        _lineage(revision,funding=funded is not None)
    roots=[r for r in original.rows('account.operations') if r['parent_row'] is None]
    require(len(roots)==len({r['operation_id'] for r in roots})
        and (1<=metadata['account_generation']<=len(roots) if roots else metadata['account_generation']==0)
        and len(roots)<=original.rows('account.plan_accounts')[0]['maximum_operations'],
        'complete native lifetime root population required')
    require(metadata['original_nonzero_fill_count']==sum(r['kind']=='PositionFill' and r['lots']!=0 for r in roots)
        and metadata['last_committed_operation']==(roots[-1]['operation_id'] if roots else None)
        and metadata['last_available_at']==(roots[-1]['available_at'] if roots else None),
        'native lifetime header/counter/root mismatch')
    return committed_linear_facts(original,segment.pages,reporting_currency=segment.source.currency_id,
        funding=funded is not None,allow_carry_in=imported,extra_sections=extra if not revision else frozenset())
