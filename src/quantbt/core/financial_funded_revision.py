"""Current fill revision and observed funding rights from committed facts.

This is integer-lot/cost attribution. It neither executes financial operations
nor reconstructs cash, matching, prices or a historical strategy decision.
"""
from dataclasses import dataclass, field
import hashlib

from .financial_funded_outcome_source import FinancialFundedOutcomeSourceV1
from .financial_funding_attribution import FinancialFundingAttributionV1, _cash, _digest, _trace
from .financial_outcome_pages import _encode
from .financial_revision_source import FinancialRevisionSourceV1, build_revision_source, project_revision, require
from .outcome_source import OutcomeUnavailable


@dataclass(frozen=True, slots=True, kw_only=True)
class FinancialFundedRevisionSourceV1:
    funded: FinancialFundedOutcomeSourceV1
    revision: FinancialRevisionSourceV1
    schema: str = field(default='quantbt.financial-funded-revision-source.v1', init=False)
    producer: str = field(default='native_committed_revision_observed_funding_v1', init=False)
    result_identity: str = field(init=False)

    def __post_init__(self):
        self._fields()
        object.__setattr__(self, 'result_identity', self._identity())

    def _fields(self):
        require(type(self) is FinancialFundedRevisionSourceV1
            and type(self.funded) is FinancialFundedOutcomeSourceV1
            and type(self.revision) is FinancialRevisionSourceV1,
            'exact funded and committed-revision source composition required')
        require(self.schema=='quantbt.financial-funded-revision-source.v1'
            and self.producer=='native_committed_revision_observed_funding_v1',
            'funded revision schema/producer mismatch')
        self.funded.validate()
        self.revision.validate()
        if self.funded.base.profile=='order_linear_position_episode_v1':
            raise OutcomeUnavailable('order-generated corrected funding needs exact execution-phase membership')
        require(self.funded.base==self.revision.base, 'funding/revision must own identical original source')
        from .financial_funded_outcome_source import _population
        rows, size = _population(self.funded.pages)
        added_rows, added_size = _population(self.revision.revised)
        if len(self.pages.rows('account.operations'))*len(self.pages.rows('carry.entitlements'))>2_000_000:
            raise OutcomeUnavailable('funded revision lot-membership projection exceeds two million work cells')
        if (rows+added_rows+self.funded.chronology.visited>self.funded.limits[1]
                or size+added_size+len(_encode(self.funded.chronology._payload()))>self.funded.limits[2]):
            raise OutcomeUnavailable('combined original/revised/funding source exceeds declared row/byte budget')

    def _identity(self):
        return hashlib.sha256(_encode([self.schema,self.producer,
            self.funded.result_identity,self.revision.result_identity])).hexdigest()

    def validate(self):
        self._fields()
        require(self.result_identity==self._identity(), 'funded revision content identity mismatch')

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
    def profile(self): return 'observed_funded_'+self.revision.profile

    def to_metadata(self):
        self.validate()
        return dict(schema=self.schema,producer=self.producer,result_identity=self.result_identity,
            funded=self.funded.to_metadata(),revision=self.revision.to_metadata(),
            lens='CURRENT_FILL_ACCOUNTING_WITH_OBSERVED_ENTITLEMENT_RIGHTS',
            allocation='SAME_NATIVE_OPENING_OPERATION_AND_SIDE_OR_UNAVAILABLE',
            maximum_lot_projection_cells=2_000_000,
            report_time_financial_executions=0)

    def __reduce__(self):
        self.validate()
        return _restore, (self.funded,self.revision,self.result_identity)


def _restore(funded,revision,identity):
    value=FinancialFundedRevisionSourceV1(funded=funded,revision=revision)
    require(value.result_identity==identity, 'transported funded revision identity mismatch')
    return value


def _entitled_owner(operations, boundary, account, instrument):
    """Known native lot facts at the entitlement boundary, without PnL operands."""
    effective={}
    sequence={op['operation_id']:op['row'] for op in operations if op['parent_row'] is None}
    for op in operations:
        # Static carry roots are Execution-phase, after FundingBoundary even
        # at the same knowledge clock. Later corrections cannot revise rights.
        if op['parent_row'] is not None or op['available_at']>=boundary['available_at']:
            continue
        if op['kind']=='PositionFill':
            effective[op['operation_id']]=op
        elif op['kind']=='Correction':
            require(op['target'] in effective, 'funding correction lacks its known original fill')
            effective[op['target']]=operations[op['replacement_row']]
    return _lot_owner(effective,sequence,boundary,account,instrument)


def _lot_owner(effective,sequence,boundary,account,instrument,*,include_tick=False):
    """Shared integer lot/episode ownership, without financial valuation."""
    selected=sorted((op for op in effective.values() if op['account']==account
        and op['instrument']==instrument and (op['economic_at']<boundary['economic_at']
            or include_tick and op['economic_at']==boundary['economic_at'])),
        key=lambda op:(op['economic_at'],sequence[op['operation_id']]))
    lots,owner=0,None
    for op in selected:
        after=lots+op['lots']
        require(-(1<<63)<=after<1<<63, 'funding observed lot projection overflow')
        if after==0: owner=None
        elif lots==0 or (lots>0)!=(after>0):
            owner=f"financial:{account}:{instrument}:{op['operation_id']}"
        lots=after
    return lots,owner


def _funding(source, projection, *, owner_selector=_entitled_owner, orphan_payments=None,
             _allow_imported=False):
    require(type(_allow_imported) is bool,'exact internal imported funding flag required')
    pages=source.pages
    chronology=source.funded.chronology
    trace={r['event_id']:r for r in chronology.rows()}
    accounts=pages.rows('account.plan_accounts')
    require(len(accounts)==1, 'funded revision requires one physical account')
    account,currency=accounts[0]['account'],source.currency_id
    if not _allow_imported and any(r['lots'] for r in pages.rows('account.opening_positions')):
        raise OutcomeUnavailable('imported funded revision requires complete prior opening-operation history')
    operations=pages.rows('account.operations')
    roots={r['operation_id']:r for r in operations if r['parent_row'] is None}
    require(len(roots)==sum(r['parent_row'] is None for r in operations), 'duplicate funded revision root')
    episodes={r.trade_id:r for r in projection.episodes}
    amounts=dict.fromkeys(episodes,0)
    owners={}
    for entitlement in pages.rows('carry.entitlements'):
        event=entitlement['entitlement_id']
        require(event not in owners and entitlement['account']==account, 'duplicate/foreign funding entitlement')
        if not entitlement['paid']:
            raise OutcomeUnavailable('unpaid funding remains an outstanding obligation')
        row=_trace(trace,event,account,currency,entitlement['lots'],entitlement['requested_lots'])
        require(row['amount_count']==0 and row['economic_at']>=pages.metadata()['declared_opening_at'],
            'funding entitlement boundary amount/scope mismatch')
        lots,owner=owner_selector(operations,row,account,entitlement['instrument'])
        require(lots==entitlement['lots'], 'observed funding lots differ from known original/correction lineage')
        orphan=bool(lots and (owner not in episodes or episodes[owner].instrument!=entitlement['instrument']
                or (episodes[owner].side=='long')!=(lots>0)))
        if orphan and orphan_payments is None:
            raise OutcomeUnavailable('observed funding opening-operation episode is absent or changed side in revised vintage')
        owners[event]=(entitlement,row,owner,orphan)
    payments=pages.rows('carry.funding_payments')
    selected=[];seen=set();ids=set()
    for payment in payments:
        event,entitlement_id=payment['payment_id'],payment['entitlement']
        require(entitlement_id in owners and entitlement_id not in seen and event not in ids and event not in owners,
            'duplicate/unmatched funded revision payment')
        entitlement,boundary,owner,orphan=owners[entitlement_id]
        row=_trace(trace,event,account,currency,entitlement['lots'],entitlement['requested_lots'])
        require(row['available_at']>=boundary['available_at'] and row['economic_at']>=boundary['economic_at'],
            'funding payment precedes observed entitlement')
        require(payment['revision']!=0 or row['amount_count']==payment['amount'], 'original funding payment amount mismatch')
        unallocated=orphan or owner is None and payment['amount']!=0
        require(not unallocated or orphan_payments is not None, 'nonzero funding lacks entitled inventory')
        membership=(event,entitlement_id,owner,payment['amount'],payment['revision'])
        if unallocated:
            orphan_payments.append(membership)
        else:
            if owner is not None: amounts[owner]+=payment['amount']
            selected.append(membership)
        seen.add(entitlement_id);ids.add(event)
    require(seen==set(owners), 'paid entitlement lacks its unique payment')
    _cash(pages,roots,trace,payments,account,currency)
    return FinancialFundingAttributionV1(pages_identity=pages.identity,
        projection_identity=_digest(projection.to_metadata()),chronology_identity=chronology.identity,
        account=account,currency=currency,episode_amounts=tuple(amounts.items()),payments=tuple(selected))


def validate_funded_revision(result, source):
    require(type(source) is FinancialFundedRevisionSourceV1, 'exact composed funded revision source required')
    source.validate()
    from .financial_funded_outcome_source import validate_funded_native_facts
    validate_funded_native_facts(result,source.funded)
    current=build_revision_source(result,source.funded.base)
    require(type(current) is FinancialRevisionSourceV1 and current==source.revision,
        'committed funded revision capture changed between reads')
    recorded,correction=project_revision(source.revision,funding=True)
    funding=_funding(source,recorded.projection)
    require(recorded.projection.net_count+funding.funding_count-correction['unallocated_void_fee_count']
        ==recorded.terminal_available_count-recorded.opening_available_count,
        'revised episodes/observed funding/void fees do not conserve terminal cash')
    recorded.funding=funding
    correction['funding_membership']='OBSERVED_OPENING_OPERATION_RIGHTS_NOT_REVISED_QUANTITY_OR_RATE'
    return recorded,correction
