"""Bind original immutable FX inputs to the actual native financial owner."""
from dataclasses import dataclass,field,fields,is_dataclass

from .financial_action_cash import require
from .financial_action_history import FinancialActionSegmentV1,capture_action_segment
from .financial_actual_clock import FinancialClockBindingV2,METADATA_KEY
from .financial_funding_attribution import FinancialCarryChronologyV1,_digest
from .financial_outcome_pages import FinancialAuditPagesV1,_encode,collect_financial_audit_pages
from .financial_fx_fixing import FinancialActionFxPolicyV1
from .outcome_source import OutcomeUnavailable

def _request_budget(value):
    """Bound traversal before retaining an immutable complete input reference."""
    stack=[value];cells=size=0
    while stack:
        current=stack.pop();cells+=1
        if cells>2_000_000 or size>16*1024**2:
            raise OutcomeUnavailable('original FX input exceeds two million cells/16MiB payload')
        if type(current) is tuple:stack.extend(current)
        elif is_dataclass(current) and not isinstance(current,type):
            stack.extend(getattr(current,f.name) for f in fields(current))
        elif type(current) is str:size+=len(current.encode('utf-8'))
        elif current is None or type(current) in (bool,int,float):size+=16
        else:
            from .outcome_source import OutcomeInvalid
            raise OutcomeInvalid('only original immutable typed FX inputs are supported')
    if size>16*1024**2:
        raise OutcomeUnavailable('original FX input exceeds16MiB payload')

def _original_fx_component(executed, request):
    from .financial_audit import FinancialAuditedReplayRequestV2
    from .financial_execution_binding import FinancialExecutedBindingV1, _component
    from .financial_stream_binding import FinancialExecutedBindingV2
    from .financial_transport import FinancialExecutionRequestV1

    exact_types = FinancialAuditedReplayRequestV2, FinancialExecutionRequestV1
    if type(executed) is FinancialExecutedBindingV2:
        require(type(request) is tuple and request and all(type(row) in exact_types for row in request),
                'the complete immutable original stream request chain is required for action FX')
        _request_budget(request)
        executed.request.validate_request_chain(request)
        return _component(request[-1])[0]
    require(type(executed) is FinancialExecutedBindingV1 and type(request) in exact_types,
            'the exact original typed audited request is required for FX authority')
    _request_budget(request)
    executed.request.validate_request(request)
    return _component(request)[0]


@dataclass(frozen=True,slots=True,kw_only=True)
class FinancialActionFxSourceV1:
    segment:FinancialActionSegmentV1
    request:object
    clock_binding:FinancialClockBindingV2|None
    chronology:FinancialCarryChronologyV1|None=None
    revised:FinancialAuditPagesV1|None=None
    policy:FinancialActionFxPolicyV1=field(default_factory=FinancialActionFxPolicyV1)
    identity:str=field(init=False)

    def __post_init__(self):
        self._fields();object.__setattr__(self,'identity',_digest(self._payload()))

    def _fields(self):
        require(type(self) is FinancialActionFxSourceV1 and type(self.segment) is FinancialActionSegmentV1
            and (self.clock_binding is None or type(self.clock_binding) is FinancialClockBindingV2)
            and type(self.policy) is FinancialActionFxPolicyV1,
            'exact executed action/clock/FX policy composition required')
        self.segment.validate();self.policy.validate()
        executed=self.segment.binding.executed
        component = _original_fx_component(executed, self.request)
        if self.clock_binding is not None:
            self.clock_binding.validate()
            require(self.clock_binding.executed==executed,'FX clock differs from the actual before-bound execution')
            self.clock_binding.clock.bind_pages(self.segment.pages)
        elif any(getattr(component,name) is not None for name in ('carry_bundle','product_bundle','order_bundle')):
            raise OutcomeUnavailable('dynamic FX owner requires its actual native dispatch clock')
        if self.chronology is not None:
            require(type(self.chronology) is FinancialCarryChronologyV1,'exact observed carry chronology required')
            self.chronology.validate()
            require(self.chronology.closing_ns==executed.request.closing_ns,'FX chronology horizon mismatch')
        if self.revised is not None:
            require(type(self.revised) is FinancialAuditPagesV1,'exact committed revised FX monetary facts required')
            self.revised.validate()
            original=self.segment.pages
            names = ['plan_accounts', 'plan_currencies', 'plan_instruments', 'terminal_balances', 'terminal_positions']
            if self.has_detached_correction or self.imports_correction_journal:
                identity = getattr(executed.request, 'action_import_identity', None)
                require(callable(identity) and identity() is not None,
                        'expanded revised native book requires its sealed predecessor')
            else:
                names.extend(('opening_balances', 'opening_positions'))
            for name in names:
                require(original.rows('account.'+name)==self.revised.rows('account.'+name),
                    'FX current-vintage native '+name+' differs from its committed owner')
            require(all(original.metadata()[k]==self.revised.metadata()[k] for k in
                ('declared_opening_at','requested_as_of','profile_revision')),'FX revised scope/profile mismatch')
        size=0;rows=0
        for pages in (self.segment.pages,)+((self.revised,) if self.revised else ()):
            size+=len(pages.metadata_json)+sum(len(r) for _,values in pages.section_rows for r in values)
            rows+=sum(len(values) for _,values in pages.section_rows)
        if self.clock_binding:
            clock=self.clock_binding.clock
            size+=len(clock.header_json)+sum(map(len,clock.event_rows+clock.root_rows))
            rows+=len(clock.event_rows)+len(clock.root_rows)
        if self.chronology:
            size+=len(_encode(self.chronology._payload()));rows+=self.chronology.visited
        if size>16*1024**2 or rows>200_000:
            raise OutcomeUnavailable('combined FX original/revised/clock/trace exceeds16MiB/200000rows')

    @property
    def component(self):
        from .financial_execution_binding import _component
        request = self.request[-1] if type(self.request) is tuple else self.request
        return _component(request)[0]
    @property
    def pages(self):return self.segment.pages
    @property
    def imports_correction_journal(self):
        # Native revisions replay the entire imported book, even if this
        # particular correction targets a fill from the current segment.
        from .financial_imported_order_receipts import CORRECTION_SEED_EVENT

        return self.clock_binding is not None and any(
            event['event_id'] == CORRECTION_SEED_EVENT
            for event in self.clock_binding.clock.events()
        )

    @property
    def has_detached_correction(self):
        roots = {row['operation_id']: row for row in self.pages.rows('account.operations') if row['parent_row'] is None}
        return any(row['kind'] == 'Correction' and row['target'] not in roots for row in roots.values())
    @property
    def current_pages(self):return self.revised if self.revised is not None else self.pages
    def _payload(self):
        return dict(schema='quantbt.financial-action-fx-source.v1',segment=self.segment.identity,
            request=self.segment.binding.executed.request.identity,
            clock=self.clock_binding.identity if self.clock_binding else None,
            chronology=self.chronology.identity if self.chronology else None,
            revised=self.revised.identity if self.revised else None,policy=self.policy.to_metadata())
    def validate(self):
        self._fields();require(self.identity==_digest(self._payload()),'actual FX source content identity mismatch')
    def to_metadata(self):
        self.validate()
        role = ('BEFORE_ORIGINAL_EXECUTION_AND_SUFFIX_ADMISSION' if type(self.request) is tuple
                else 'BEFORE_ORIGINAL_EXECUTION')
        return dict(**self._payload(),identity=self.identity,request_binding_role=role,
            fixing_authority='ACTUAL_NATIVE_CLOCK' if self.clock_binding else 'STATIC_NATIVE_JOURNAL_WITH_BOUND_CONSTANT_FX_INPUT',
            lens='EXPLICIT_REPORTING_BASIS_SAME_PREDECLARED_ACTION_MEMBERSHIP',
            native_cash_or_matching_changed=False,report_time_financial_executions=0)
    def __reduce__(self):
        self.validate()
        return _restore,(self.segment,self.request,self.clock_binding,self.chronology,self.revised,self.policy,self.identity)

def _restore(segment,request,clock,chronology,revised,policy,identity):
    value=FinancialActionFxSourceV1(segment=segment,request=request,clock_binding=clock,
        chronology=chronology,revised=revised,policy=policy)
    require(value.identity==identity,'transported actual FX source identity mismatch')
    return value

def capture_action_fx_source(result,request,*,policy=None):
    from .financial_funded_outcome_source import _chronology
    from .financial_revision_source import _reads
    segment=capture_action_segment(result)
    component=_original_fx_component(segment.binding.executed,request)
    clock=result.metadata.get(METADATA_KEY)
    if clock is None:
        if any(getattr(component,name) is not None for name in ('carry_bundle','product_bundle','order_bundle')):
            raise OutcomeUnavailable('actual native clock was not retained for dynamic FX attribution')
        status=result.metadata.get('financial_actual_clock_status_v2')
        require(type(status) is not dict or status.get('status')!='INVALID','original actual FX clock capture was invalid')
    else:
        require(type(clock) is FinancialClockBindingV2,'originally captured actual FX clock binding required')
        clock.validate_native(result.native)
    limits=(2048,200_000,16*1024**2)
    chronology=(_chronology(result.native,segment.binding.executed,segment.pages,limits)
        if component.carry_bundle is not None else None)
    revised=None
    if any(r['kind']=='Correction' for r in segment.pages.rows('account.operations')):
        metadata=getattr(result.native,'financial_revised_audit_metadata_v1',None)
        reader=getattr(result.native,'financial_revised_audit_page_v1',None)
        if not callable(metadata) or not callable(reader):
            raise OutcomeUnavailable('FX current monetary vintage requires committed revised native facts')
        header=metadata()
        if header is None:raise OutcomeUnavailable('committed FX revised snapshot was not retained')
        if 2*(_reads(segment.pages.metadata())+_reads(header))>limits[0]:
            raise OutcomeUnavailable('combined FX original/revised page budget exceeded')
        revised=collect_financial_audit_pages(header,reader,maximum_pages=limits[0]//4,
            maximum_rows=limits[1],maximum_bytes=limits[2])
    return FinancialActionFxSourceV1(segment=segment,request=request,clock_binding=clock,
        chronology=chronology,revised=revised,policy=FinancialActionFxPolicyV1() if policy is None else policy)
