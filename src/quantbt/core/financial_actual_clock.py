"""Immutable actual dispatch evidence, not a scheduler or financial reducer."""
from dataclasses import dataclass,field
import hashlib
from .financial_outcome_pages import _encode,_decode,_cell
from .outcome_source import OutcomeInvalid,OutcomeUnavailable
CAPABILITY='financial_actual_clock_v2'
METADATA_KEY='financial_actual_clock_binding_v2'
SCHEMA='quantbt.financial-actual-clock.v2'
_HEAD={'schema','schema_version','financial_status','capture_status','reason','account_owner','account_generation','last_committed_operation','last_available_at','observed_at','registered_events','pending_events','dispatched_events','financial_roots','root_mapping_complete','maximum_auxiliary_rows','charged_clock_rows','scope','phase_policy'}
_EVENT={'event_id':'u','dispatch_ordinal':'u','at_ns':'s','microstep':'u','economic_at':'s','available_at':'s','received_at':'s','actor':'t','phase':'t','source_id':'u','source_sequence':'u','role':'t','row':'u'}
_ROOT={'operation_id':'u','kind':'t','event_id':'u?','dispatch_ordinal':'u?','binding':'t'}
_PHASES={'Observation','Scheduled','FundingBoundary','ExpiryBoundary','CancelEffective','CommandArrival','Execution','Feedback','Decision','Auction'}
_RECEIPT_ROLES = {'imported_product_receipts', 'imported_cash_receipts', 'imported_terminal_order_receipts', 'imported_working_orders'}
_ROLES = _RECEIPT_ROLES | {'raw_financial', 'funding_entitlement', 'imported_funding',
                           'imported_product_lifecycle', 'recorded_report', 'order', 'other'}


def generated_spot_dispatch(root, order_id, events):
    """Find the actual exchange match for an original modeled spot fill."""
    if (root['revision'] != 0 or root['source_event_id'] != root['operation_id']
            or root['correlation_id'] != order_id):
        return None
    cause = events.get(root['causation_id'])
    if (cause is not None and cause['role'] == 'order' and cause['actor'] == 'Exchange'
            and cause['phase'] == 'Execution'
            and all(cause[name] == root[name] for name in ('economic_at', 'available_at'))):
        return cause
def require(value,message):
    if not value:raise OutcomeInvalid(message)
def expected_descriptor():
    return dict(schema=SCHEMA,schema_version=2,authority='CausalClock+FinancialAccountV1',actual_dispatch_order=True,
        original_financial_root_binding=True,timestamp_sort_inference=False,checkpoint_state_fields_added=False,
        matcher_rules_changed=False,optional_audit_budgeted_sidecar=True)
def validate_native_descriptor(native):
    reader=getattr(native,'financial_actual_clock_descriptor_v2',None)
    if not callable(reader):raise RuntimeError('native wheel lacks actual financial clock descriptor')
    got,want=reader(),expected_descriptor()
    if (type(got)is not dict or got.keys()!=want.keys() or any(type(got[k])is not type(v) or got[k]!=v for k,v in want.items())):
        raise RuntimeError('native actual financial clock descriptor differs from required v2 contract')
def _schema(header):
    require(type(header)is dict,'exact actual clock metadata required')
    require(type(header.get('schema'))is str and header['schema']==SCHEMA and type(header.get('schema_version'))is int and header['schema_version']==2,'actual clock schema mismatch')
    require(type(header.get('capture_status'))is str and type(header.get('financial_status'))is str,'exact clock status strings required')
    if header.get('capture_status')=='UNAVAILABLE':
        require(header.keys()=={'schema','schema_version','financial_status','capture_status','reason'} and type(header['reason'])is str and type(header['financial_status'])is str,'invalid unavailable clock metadata')
        raise OutcomeUnavailable(header['reason'])
    state_only = header.get('expiry_state_only') is True
    require(header.keys()==(_HEAD | {'expiry_state_only'} if state_only else _HEAD),'actual clock metadata roster mismatch')
    require(type(header['scope'])is str and type(header['phase_policy'])is str,'exact clock scope/policy strings required')
    require(header['capture_status']in ('COMPLETE','PARTIAL')
            and header['financial_status']==('UNPRICEABLE' if state_only else 'COMPLETE'),'complete native financial clock required')
    require(header['capture_status']=='COMPLETE' and header['reason']is None,'partial actual clock cannot certify funding')
    for k in ('account_owner','account_generation','registered_events','pending_events','dispatched_events','financial_roots','maximum_auxiliary_rows','charged_clock_rows'):_cell(header[k],'u',k)
    for k,t in (('last_committed_operation','u?'),('last_available_at','s?'),('observed_at','s'),('root_mapping_complete','b')):_cell(header[k],t,k)
    require(header['scope']=='ACTUAL_EXECUTED_PREFIX_NOT_DECISION_REPLAY' and header['phase_policy']=='BoundaryFirstV1','actual clock scope/policy mismatch')
    require(header['pending_events']+header['dispatched_events']==header['registered_events'] and header['charged_clock_rows']==header['registered_events']+header['financial_roots']<=header['maximum_auxiliary_rows'],'actual clock population/budget mismatch')
def _row(value,spec):
    require(type(value)is dict and value.keys()==spec.keys(),'actual clock row roster mismatch')
    for key,kind in spec.items():_cell(value[key],kind,key)

@dataclass(frozen=True,slots=True,kw_only=True)
class FinancialActualClockV2:
    header_json:bytes
    event_rows:tuple[bytes,...]
    root_rows:tuple[bytes,...]
    funding_anchors: tuple[tuple[int, int], ...] | None = None
    identity:str=field(init=False)
    def __post_init__(self):
        self._fields();object.__setattr__(self,'identity',self._identity())
    def _identity(self):
        payload = [SCHEMA, self.header_json.decode(), [r.decode() for r in self.event_rows],
                   [r.decode() for r in self.root_rows]]
        if self.funding_anchors is not None:
            payload.append(['funding_fixing_anchors_v1', self.funding_anchors])
        return hashlib.sha256(_encode(payload)).hexdigest()
    def _fields(self):
        require(type(self)is FinancialActualClockV2 and type(self.header_json)is bytes and type(self.event_rows)is tuple and type(self.root_rows)is tuple and all(type(r)is bytes for r in self.event_rows+self.root_rows),'exact immutable actual clock source required')
        h=self.metadata();_schema(h)
        require(len(self.event_rows)==h['dispatched_events'] and len(self.root_rows)==h['financial_roots'],'complete actual clock populations required')
        events={};previous=None
        for index,event in enumerate(self.events()):
            _row(event,_EVENT);require(event['row']==index and event['dispatch_ordinal']==index+1 and event['event_id']not in events,'actual dispatch row/ordinal/identity mismatch')
            require(event['microstep']<2**32 and event['actor']in ('Exchange','Native','Client') and event['phase']in _PHASES and event['role']in _ROLES,'unknown actual clock actor/phase/role')
            require(event['economic_at']<=event['available_at']<=event['received_at'] and event['at_ns']>=event['received_at' if event['actor']=='Client' else 'available_at'] and event['at_ns']<=h['observed_at'],'actual clock knowledge boundary mismatch')
            at=event['at_ns'],event['microstep'];require(previous is None or previous<=at,'actual dispatch frontier regressed');previous=at
            if event['role']=='funding_entitlement':require(event['actor']=='Exchange' and event['phase']=='FundingBoundary','funding dispatch role mismatch')
            if event['role']=='imported_funding':
                require(event['actor']=='Exchange' and event['phase']=='Observation','imported funding seed role mismatch')
            if event['role']=='imported_product_lifecycle':
                require(event['actor']=='Exchange' and event['phase']=='Observation','imported product lifecycle seed role mismatch')
            if event['role'] in _RECEIPT_ROLES:
                require(event['actor']=='Exchange' and event['phase']=='Observation','imported receipt seed role mismatch')
            events[event['event_id']]=event
        ids=set();ordinal=0;mapped=True
        for root in self.roots():
            _row(root,_ROOT);require(root['operation_id']not in ids and root['kind']in ('PositionFill','PositionFillBySide','Correction'),'actual financial root population mismatch');ids.add(root['operation_id'])
            if root['binding']=='UNMAPPED':
                require(root['event_id']is None and root['dispatch_ordinal']is None,'unmapped root has fabricated dispatch');mapped=False;continue
            require(root['binding']in ('RAW_INPUT','RECORDED_REPORT','GENERATED_CAUSE') and root['event_id']in events,'unqualified financial root clock binding')
            event=events[root['event_id']];require(event['actor']=='Exchange' and event['dispatch_ordinal']==root['dispatch_ordinal']>=ordinal,'financial root dispatch order mismatch');ordinal=root['dispatch_ordinal']
            roles={'RAW_INPUT':{'raw_financial'},'RECORDED_REPORT':{'recorded_report'},'GENERATED_CAUSE':{'order','recorded_report'}}
            require(event['role']in roles[root['binding']],'financial root source role mismatch')
            if root['binding']=='RAW_INPUT':require(root['event_id']==root['operation_id'],'raw financial input node mismatch')
        require(mapped==h['root_mapping_complete'],'financial root mapping completeness mismatch')
        if self.funding_anchors is None:
            return
        require(type(self.funding_anchors) is tuple and len(self.funding_anchors) <= 4096
                and h['charged_clock_rows'] + len(self.funding_anchors) <= h['maximum_auxiliary_rows'],
                'funding fixing anchors exceed the native clock budget')
        prior = -1
        for row in self.funding_anchors:
            require(type(row) is tuple and len(row) == 2 and all(type(value) is int for value in row),
                    'exact funding fixing and anchor IDs required')
            fixing_id, anchor_id = row
            fixing, anchor = events.get(fixing_id), events.get(anchor_id)
            require(fixing_id > prior and fixing is not None and anchor is not None
                    and fixing['role'] == 'funding_entitlement'
                    and anchor['economic_at'] == anchor['at_ns'] == fixing['economic_at'] < fixing['available_at']
                    and anchor['dispatch_ordinal'] < fixing['dispatch_ordinal'],
                    'funding fixing anchor differs from native dispatch')
            prior = fixing_id
    def metadata(self):return _decode(self.header_json)
    def events(self):return tuple(_decode(r)for r in self.event_rows)
    def roots(self):return tuple(_decode(r)for r in self.root_rows)
    def validate(self):self._fields();require(self.identity==self._identity(),'actual clock source changed')
    def validate_header(self,header):
        self.validate();h=self.metadata()
        for key in ('account_owner','account_generation','last_committed_operation','last_available_at','financial_status'):require(h[key]==header[key],'actual clock/native audit '+key+' mismatch')
        require(h['observed_at']==header['requested_as_of'],'actual clock observation differs from original audit')
    def bind_pages(self,pages):
        self.validate_header(pages.metadata())
        if not self.metadata()['root_mapping_complete']:raise OutcomeUnavailable('original financial roots lack complete actual dispatch authority')
        expected={r['operation_id']:r for r in pages.rows('account.operations') if r['parent_row']is None and r['kind']in ('PositionFill','PositionFillBySide','Correction')}
        require(set(expected)=={r['operation_id']for r in self.roots()},'actual clock financial root roster differs from native journal')
        events={r['event_id']:r for r in self.events()}
        for root in self.roots():
            fact=expected[root['operation_id']];event=events[root['event_id']]
            require(root['kind']==fact['kind'] and event['available_at']==fact['available_at'],'actual financial root kind/availability mismatch')
    def to_metadata(self):
        self.validate();return dict(schema=SCHEMA,identity=self.identity,events=len(self.event_rows),financial_roots=len(self.root_rows),authority='ACTUAL_NATIVE_DISPATCH_NOT_TIMESTAMP_SORT')
    def __reduce__(self):
        self.validate()
        return _restore_clock, (self.header_json, self.event_rows, self.root_rows, self.identity, self.funding_anchors)

def _restore_clock(header,events,roots,identity,anchors=None):
    value=FinancialActualClockV2(header_json=header,event_rows=events,root_rows=roots,funding_anchors=anchors)
    require(value.identity==identity,'transported actual clock identity mismatch');return value

def actual_clock_population(clock, page_limits):
    """Return one-pass reads, retained rows and bytes for a bound sidecar."""
    rows = len(clock.event_rows) + len(clock.root_rows)
    size = len(clock.header_json) + sum(map(len, clock.event_rows + clock.root_rows))
    reads = 0
    for population, width in ((clock.event_rows, 13), (clock.root_rows, 5)):
        capacity = min(page_limits['page_rows'], (page_limits['maximum_page_cells'] - 3) // width)
        if capacity <= 0:
            raise OutcomeUnavailable('actual clock page budget cannot retain one row')
        reads += max(1, (len(population) + capacity - 1) // capacity)
    if clock.funding_anchors is not None:
        reads += 1
        rows += len(clock.funding_anchors)
        size += len(_encode(clock.funding_anchors))
    return reads, rows, size

def collect_actual_clock(native,binding,*,maximum_pages=1024,maximum_rows=200000,maximum_bytes=4*1024**2):
    require(all(type(v)is int and v>0 for v in (maximum_pages,maximum_rows,maximum_bytes)),'exact positive actual clock capture limits required')
    header_reader=getattr(native,'financial_actual_clock_metadata_v2',None);page_reader=getattr(native,'financial_actual_clock_page_v2',None)
    funding_reader = getattr(native, 'financial_funding_fixing_anchors_v1', None)
    if not callable(header_reader)or not callable(page_reader):return None
    binding.validate_native(native);original=_decode(binding.audit_header_json)
    def read(reader,*args):
        try:return reader(*args)
        except (TypeError,ValueError,OverflowError) as error:
            raise OutcomeInvalid('native actual clock reader refused capture: '+str(error)) from error
    def capture():
        h=read(header_reader)
        if h is None:return None
        _schema(h)
        if h['charged_clock_rows']>maximum_rows:raise OutcomeUnavailable('actual clock exceeds bounded source rows')
        encoded=_encode(h);size=len(encoded);reads=0;sections=[]
        if size>maximum_bytes:raise OutcomeUnavailable('actual clock exceeds bounded source bytes')
        limits=original['page_limits']
        for section,total in (('events',h['dispatched_events']),('financial_roots',h['financial_roots'])):
            start=0;rows=[]
            while True:
                reads+=1
                if reads>maximum_pages//2:raise OutcomeUnavailable('actual clock exceeds two-pass page budget')
                p=read(page_reader,section,start,limits['page_rows'],limits['maximum_page_cells'])
                require(type(p)is dict and p.keys()=={'schema','account_owner','account_generation','observed_at','section','start','total_rows','next_start','section_complete','rows'},'actual clock page roster mismatch')
                require(type(p['schema'])is str and p['schema']==SCHEMA and type(p['section'])is str and p['section']==section and type(p['start'])is int and p['start']==start and type(p['total_rows'])is int and p['total_rows']==total and type(p['section_complete'])is bool and type(p['rows'])is list,'actual clock page population mismatch')
                for key in ('account_owner','account_generation','observed_at'):require(type(p[key])is int and p[key]==h[key],'actual clock page identity mismatch')
                require(len(p['rows'])<=limits['page_rows'],'actual clock page exceeds configured rows')
                require(3+len(p['rows'])*(13 if section=='events' else 5)<=limits['maximum_page_cells'],'actual clock page exceeds configured cells')
                for row in p['rows']:
                    raw=_encode(row);rows.append(raw);size+=len(raw)
                    if size>maximum_bytes:raise OutcomeUnavailable('actual clock exceeds bounded source bytes')
                end=start+len(p['rows']);require(end<=total and p['section_complete']==(end==total),'actual clock page boundary mismatch')
                if p['next_start']is None:require(end==total,'actual clock page stopped early');break
                require(type(p['next_start'])is int and start<p['next_start']==end<total,'actual clock page cursor mismatch');start=end
            sections.append(tuple(rows))
        anchors = None
        funding = read(funding_reader) if callable(funding_reader) else None
        if funding is not None:
            require(type(funding) is tuple and len(funding) == 4
                    and all(type(funding[i]) is int and funding[i] == h[key] for i, key in enumerate(
                        ('account_owner', 'account_generation', 'observed_at')))
                    and type(funding[3]) is list and len(funding[3]) <= 4096,
                    'funding fixing anchor source identity mismatch')
            if (reads + 1 > maximum_pages // 2 or h['charged_clock_rows'] + len(funding[3]) > maximum_rows
                    or size + len(_encode(funding[3])) > maximum_bytes):
                raise OutcomeUnavailable('funding fixing anchors exceed the actual clock source budget')
            anchors = tuple(funding[3])
        value=FinancialActualClockV2(header_json=encoded,event_rows=sections[0],root_rows=sections[1],funding_anchors=anchors)
        value.validate_header(original)
        return value
    first=capture();second=capture();require(first==second,'actual clock changed between capture passes');binding.validate_native(native);return first

@dataclass(frozen=True,slots=True,kw_only=True)
class FinancialClockBindingV2:
    executed:object
    clock:FinancialActualClockV2
    identity:str=field(init=False)
    def __post_init__(self):
        from .financial_execution_binding import is_executed_financial_binding
        require(type(self)is FinancialClockBindingV2 and is_executed_financial_binding(self.executed) and type(self.clock)is FinancialActualClockV2,'actual executed binding and immutable clock required')
        self.executed.validate();self.clock.validate_header(_decode(self.executed.audit_header_json));object.__setattr__(self,'identity',hashlib.sha256(_encode([SCHEMA,self.executed.result_identity,self.clock.identity])).hexdigest())
    def validate(self):
        rebuilt=FinancialClockBindingV2(executed=self.executed,clock=self.clock);require(rebuilt.identity==self.identity,'actual clock binding changed')
    def validate_native(self,native):
        self.validate();require(collect_actual_clock(native,self.executed)==self.clock,'actual clock differs from original result capture')
    def __reduce__(self):
        self.validate();return _restore_binding,(self.executed,self.clock,self.identity)

def _restore_binding(executed,clock,identity):
    value=FinancialClockBindingV2(executed=executed,clock=clock)
    require(value.identity==identity,'transported actual clock binding identity mismatch');return value
