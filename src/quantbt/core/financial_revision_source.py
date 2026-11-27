"""Current native correction vintage, captured at commit, not financial replay."""
from dataclasses import dataclass, field
from fractions import Fraction
import hashlib
from types import SimpleNamespace

from .financial_outcome_pages import FinancialAuditPagesV1, collect_financial_audit_pages, _encode, _limit, _metadata
from .financial_outcome_source import FinancialOutcomeSourceV1, validate_financial_result, validate_financial_facts, validate_financial_units
from .financial_outcome_projection import _recorded_context
from .financial_position_episodes import FinancialPositionFillV1, project_financial_position_episodes
from .outcome_source import OutcomeInvalid, OutcomeUnavailable


def require(value, message):
    if not value:
        raise OutcomeInvalid(message)


def _reads(header):
    _metadata(header)
    limits=header['page_limits']
    return sum(max(1,(count+_limit(name,limits['page_rows'],limits['maximum_page_cells'])-1)
        //_limit(name,limits['page_rows'],limits['maximum_page_cells'])) for name,count in header['sections'].items())


def _bounds(base,revised):
    if (2*(_reads(base.pages.metadata())+_reads(revised.metadata()))>base.limits[0]
            or sum(len(rows) for _,rows in base.pages.section_rows+revised.section_rows)>base.limits[1]
            or len(base.pages.metadata_json)+len(revised.metadata_json)+sum(len(row)
                for _,rows in base.pages.section_rows+revised.section_rows for row in rows)>base.limits[2]):
        raise OutcomeUnavailable('combined original/revised two-pass capture exceeds declared page/row/byte limits')


@dataclass(frozen=True, slots=True, kw_only=True)
class FinancialRevisionSourceV1:
    base: FinancialOutcomeSourceV1
    revised: FinancialAuditPagesV1
    producer: str = field(default='native_committed_revised_outcomes_v1', init=False)
    schema: str = field(default='quantbt.financial-revision-source.v1', init=False)
    result_identity: str = field(init=False)

    def __post_init__(self):
        require(type(self.base) is FinancialOutcomeSourceV1 and type(self.revised) is FinancialAuditPagesV1,
                'exact original and revised native audit sources required')
        self.base.validate()
        self.revised.validate()
        _bounds(self.base,self.revised)
        object.__setattr__(self,'result_identity',self._identity())

    def _identity(self):
        return hashlib.sha256(_encode([self.schema,self.base.result_identity,self.revised.identity])).hexdigest()

    def validate(self):
        require(type(self) is FinancialRevisionSourceV1 and self.schema=='quantbt.financial-revision-source.v1'
            and self.producer=='native_committed_revised_outcomes_v1','exact current revised source contract required')
        self.base.validate()
        self.revised.validate()
        _bounds(self.base,self.revised)
        require(self.result_identity==self._identity(),'revised source identity mismatch')

    @property
    def currency(self): return self.base.currency
    @property
    def quantum(self): return self.base.quantum
    @property
    def binding(self): return self.base.binding
    @property
    def pages(self): return self.base.pages
    @property
    def currency_id(self): return self.base.currency_id
    @property
    def profile(self):
        return 'committed_revised_order_linear_v1' if self.base.profile=='order_linear_position_episode_v1' else 'committed_revised_static_linear_v1'

    def to_metadata(self):
        self.validate()
        return dict(schema=self.schema,producer=self.producer,result_identity=self.result_identity,
            original=self.base.to_metadata(),revised=self.revised.to_metadata(),
            lens='CURRENT_ACCOUNTING_VINTAGE_NOT_HISTORICAL_DECISION_REPLAY',
            void_fees='RETAINED_NON_EPISODE_COSTS_SEPARATE_NOT_INVENTED_TRADES')


def build_revision_source(result, base):
    header=getattr(result.native,'financial_revised_audit_metadata_v1',None)
    reader=getattr(result.native,'financial_revised_audit_page_v1',None)
    if not callable(header) or not callable(reader):
        return base  # Older native retains its qualified same-quantity boundary.
    metadata=header()
    if metadata is None:
        raise OutcomeInvalid('committed correction lacks its revised native capture')
    if 2*(_reads(base.pages.metadata())+_reads(metadata))>base.limits[0]:
        raise OutcomeUnavailable('combined original/revised two-pass page budget is insufficient')
    revised=collect_financial_audit_pages(metadata,reader,maximum_pages=base.limits[0]//4,
        maximum_rows=base.limits[1],maximum_bytes=base.limits[2])
    return FinancialRevisionSourceV1(base=base,revised=revised)


def _fees(pages):
    result={}
    for fee in pages.rows('account.fees'):
        require(fee['operation_row']<len(pages.rows('account.operations')),'fee refers to an unknown revised/original operation')
        rows=result.setdefault(fee['operation_row'],[])
        require(fee['ordinal']==len(rows),'revised fee ordinal mismatch')
        rows.append((fee['currency'],fee['count'],fee['source_id']))
    return {key:tuple(value) for key,value in result.items()}


def _lineage(source, *, funding=False):
    original=source.base.pages
    operations=original.rows('account.operations')
    fees=_fees(original)
    effective={}
    order=[]
    corrections=[]
    index=0
    while index<len(operations):
        op=operations[index]
        require(op['row']==index and op['root_row']==index and op['parent_row'] is None,
                'original correction root ordering mismatch')
        if op['kind'] in ('PositionFill','Reserve','Release') or (
                funding and op['kind']=='SettledCashflow' and op['channel']=='Funding'):
            require(op['operation_id'] not in effective and (op['kind']!='PositionFill' or op['lots']!=0),
                    'unique original nonzero fill/bookkeeping root required')
            effective[op['operation_id']]=(op,fees.get(index,()))
            order.append(op['operation_id'])
            index+=1
        elif op['kind']=='Correction':
            require(op['target'] in effective and effective[op['target']][0]['kind']=='PositionFill'
                and op['replacement_row']==index+1<len(operations),
                    'correction must reference its actual earlier original fill')
            replacement=operations[index+1]
            prior,_=effective[op['target']]
            require(replacement['kind']=='PositionFill' and replacement['parent_row']==index
                and replacement['root_row']==index and replacement['row']==index+1,
                'typed replacement lineage mismatch')
            for key in ('operation_id','source_event_id','economic_at','definition_revision','account','instrument'):
                require(replacement[key]==prior[key],'replacement changed original '+key)
            require(replacement['revision']==prior['revision']+1
                and replacement['available_at']==op['available_at'] and not fees.get(index),
                'correction revision/receive-time/root-fee mismatch')
            effective[op['target']]=(replacement,fees.get(index+1,()))
            corrections.append((op['operation_id'],op['target'],replacement['revision'],op['available_at']))
            index+=2
        else:
            raise OutcomeUnavailable('revised episode profile requires static linear fill corrections')
    revised=source.revised.rows('account.operations')
    revised_fees=_fees(source.revised)
    require(len(revised)==len(order) and corrections,'complete current revised population required')
    for i,(actual,identity) in enumerate(zip(revised,order,strict=True)):
        current,current_fees=effective[identity]
        first=next(row for row in operations if row['parent_row'] is None and row['operation_id']==identity)
        expected={**current,'row':i,'root_row':i,'parent_row':None,'causation_id':None,
                  'available_at':first['available_at'],'reservation_use_id':first['reservation_use_id']}
        if current['kind']=='PositionFill' and current['lots']==0:
            expected={key:value for key,value in expected.items() if key not in ('instrument','lots','price')}
            expected['kind']='Fee'
        require(actual==expected and revised_fees.get(i,())==current_fees,
                'revised native facts do not match committed original/replacement lineage')
    return tuple(corrections)


def _terminal_matches_revision(projected, observed, void_keys):
    """A busted root may leave a zero native storage slot, never an episode."""
    keys={row[:2] for row in projected}
    extra=[row for row in observed if row[:2] not in keys]
    return (all(row[:2] in void_keys and row[2:]==(0,0) for row in extra)
        and tuple(row for row in observed if row[:2] in keys)==projected)


def project_revision(source, *, funding=False):
    source.validate()
    original,revised=source.base.pages,source.revised
    for side in ('plan_accounts','plan_currencies','plan_instruments','opening_balances','opening_positions',
                 'terminal_balances','terminal_positions'):
        require(original.rows('account.'+side)==revised.rows('account.'+side),
                'revised capture differs from committed original '+side)
    require(all(original.metadata()[key]==revised.metadata()[key] for key in
        ('requested_as_of','declared_opening_at','profile_revision')),'revised observation horizon/profile mismatch')
    lineage=_lineage(source, funding=funding)
    metadata,account,currency,units,instruments,opening_positions,terminal_positions,opening,terminal = _recorded_context(
        revised,reporting_currency=source.currency_id,allow_bookkeeping=True)
    require(not any(row['count'] for side in ('opening','terminal') for row in
        revised.rows('account.'+side+'_reservation_resources')),'revised episode resources must be discharged')
    operations=revised.rows('account.operations')
    fees=_fees(revised)
    postings={p['operation_id']:p for p in revised.rows('account.position_postings')}
    require(len(postings)==len(revised.rows('account.position_postings')),'duplicate revised position posting')
    cash={}
    cash_balances={'Available':opening,'Reserved':0}
    order={row['operation_id']:i for i,row in enumerate(operations)}
    before_index=-1
    for p in revised.rows('account.cash_postings'):
        require(p['operation_id'] in order,'unknown revised cash operation')
        op=operations[order[p['operation_id']]]
        require(p['bucket'] in cash_balances and p['before_count']==cash_balances[p['bucket']] and p['currency']==currency
            and p['account']==account and order[p['operation_id']]>=before_index,
            'revised cash owner/order/bucket continuity mismatch')
        for key in ('source_event_id','economic_at','available_at','definition_revision'):
            require(p[key]==op[key],'revised cash operation identity/clock mismatch')
        cash[op['operation_id']]=cash.get(op['operation_id'],0)+p['after_count']-p['before_count']
        cash_balances[p['bucket']]=p['after_count']
        before_index=order[p['operation_id']]
    actual=[]
    orphan=0
    funding_count=0
    original_roots={row['operation_id']:row for row in original.rows('account.operations') if row['parent_row'] is None}
    void_keys=set()
    for i,op in enumerate(operations):
        costs=fees.get(i,())
        require(all(f[0]==currency for f in costs),'revised fee currency mismatch')
        cost=sum(f[1] for f in costs)
        if funding and op['kind']=='SettledCashflow':
            require(op['channel']=='Funding' and op['account']==account and op['currency']==currency
                and op['operation_id'] not in postings and not costs
                and cash.get(op['operation_id'],0)==op['count'],
                'revised funding root must retain exact native cash without fill or fees')
            funding_count+=op['count']
            continue
        if op['kind'] in ('Reserve','Release'):
            require(op['operation_id'] not in postings and not costs and cash.get(op['operation_id'],0)==0,
                    'revised reservation/release must conserve cash and carry no position/fee')
            continue
        if op['kind']=='Fee':
            require(op['operation_id'] not in postings and cash.get(op['operation_id'],0)==-cost,
                    'void retained-fee cash mismatch')
            orphan+=cost
            root=original_roots[op['operation_id']]
            require(root['kind']=='PositionFill','retained void fee must own an original position fill')
            void_keys.add((root['account'],root['instrument']))
            continue
        p=postings.pop(op['operation_id'],None)
        require(p is not None and p['after_lots']-p['before_lots']==op['lots'],'revised actual position delta missing')
        for key in ('operation_id','source_event_id','economic_at','available_at','account','instrument'):
            require(p[key]==op[key],'revised position identity mismatch')
        require(cash.get(op['operation_id'],0)==p['after_realized_native_count']-p['before_realized_native_count']-cost,
                'revised per-fill realized/fee cash conservation mismatch')
        actual.append(FinancialPositionFillV1(operation_id=op['operation_id'],source_event_id=op['source_event_id'],
            account=account,instrument=op['instrument'],currency=currency,economic_at=op['economic_at'],
            available_at=op['available_at'],before_lots=p['before_lots'],after_lots=p['after_lots'],
            before_realized_count=p['before_realized_native_count'],after_realized_count=p['after_realized_native_count'],fees=costs))
    require(not postings and cash_balances=={'Available':terminal,'Reserved':0},
            'complete revised position/cash population required')
    projection=project_financial_position_episodes(tuple(actual),currency=currency,
        opening_ns=metadata['declared_opening_at'],closing_ns=metadata['requested_as_of'],opening_positions=opening_positions)
    projected_keys={row[:2] for row in projection.terminal_positions}
    require(all(row['average_entry']==0. for row in revised.rows('account.terminal_positions')
        if (row['account'],row['instrument']) not in projected_keys),'void inventory slot retains nonzero entry basis')
    require(_terminal_matches_revision(projection.terminal_positions,terminal_positions,void_keys)
        and projection.net_count+funding_count-orphan==terminal-opening,
            'revised native lifetime position/cash/void-fee conservation mismatch')
    recorded=SimpleNamespace(quantum=source.quantum,opening_available_count=opening,
        terminal_available_count=terminal,projection=projection)
    return recorded,dict(schema='quantbt.financial-committed-revision-attribution.v1',
        corrections=[list(row) for row in lineage],original_identity=original.identity,revised_identity=revised.identity,
        unallocated_void_fee_count=orphan,void_cost_scope='NON_EPISODE_COST_NOT_A_CLOSED_TRADE',
        report_time_financial_executions=0,lens='CURRENT_ACCOUNTING_VINTAGE')


def validate_revision(result, source):
    validate_financial_result(result,source.binding)
    validate_financial_facts(result,source.base)
    validate_financial_units(result.metadata,source.revised,source.currency_id)
    current=build_revision_source(result,source.base)
    require(type(current) is FinancialRevisionSourceV1 and current.result_identity==source.result_identity,
            'committed revised capture changed between reads')
    return project_revision(source)
