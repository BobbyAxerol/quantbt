"""Native linear segment facts shared by revision and lifetime projections.

These readers validate committed counts and journals. They never execute an
account or compute PnL from prices or average-entry values.
"""
from dataclasses import dataclass
from .financial_outcome_projection import _recorded_context
from .financial_position_episodes import FinancialPositionFillV1
from .outcome_source import OutcomeInvalid

def require(value,message):
    if not value:raise OutcomeInvalid(message)

@dataclass(frozen=True,slots=True)
class FinancialLinearFactsV2:
    context:tuple
    fills:tuple
    funding_count:int
    void_fee_count:int
    void_keys:frozenset

def committed_linear_facts(original,revised,*,reporting_currency,funding=False,
        allow_carry_in=False,extra_sections=frozenset()):
    from .financial_revision_source import _fees,_terminal_matches_revision
    require(type(funding) is bool and type(allow_carry_in) is bool,'exact native linear fact flags required')
    metadata,account,currency,units,instruments,opening_positions,terminal_positions,opening,terminal = _recorded_context(
        revised,reporting_currency=reporting_currency,allow_bookkeeping=True,allow_carry_in=allow_carry_in,
        _extra_sections=extra_sections)
    require(not any(row['count'] for side in ('opening','terminal') for row in
        revised.rows('account.'+side+'_reservation_resources')),'revised episode resources must be discharged')
    operations=revised.rows('account.operations')
    fees=_fees(revised)
    postings={p['operation_id']:p for p in revised.rows('account.position_postings')}
    require(len(postings)==len(revised.rows('account.position_postings')),'duplicate revised position posting')
    cash={}
    cash_balances={'Available':opening,'Reserved':0}
    order={row['operation_id']:i for i,row in enumerate(operations)}
    require(len(order)==len(operations) and all(op['row']==i and op['root_row']==i
        and op['parent_row'] is None for i,op in enumerate(operations)),
        'complete unique native linear root ordering required')
    allowed={'PositionFill','Reserve','Release','Fee'}|({'SettledCashflow'} if funding else set())
    if any(op['kind'] not in allowed for op in operations):
        from .outcome_source import OutcomeUnavailable
        raise OutcomeUnavailable('linear lifetime requires original or committed revised fill/funding roots')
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
        require(op['account']==account and op['instrument'] in instruments and op['lots']!=0,
            'native linear fill owner/instrument/nonzero lots mismatch')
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
    # Segment extraction may start with carried inventory; full episodes are
    # projected only after a verified complete lifetime has supplied its owner.
    positions={(a,i):(lots,realized) for a,i,lots,realized in opening_positions}
    gross=fee_total=0
    for fill in actual:
        fill.validate();key=fill.account,fill.instrument
        require(positions.get(key,(0,0))==(fill.before_lots,fill.before_realized_count),
            'native segment position/realized before-state mismatch')
        positions[key]=(fill.after_lots,fill.after_realized_count)
        gross+=fill.after_realized_count-fill.before_realized_count;fee_total+=fill.fee_count
    expected=tuple((a,i,lots,realized) for (a,i),(lots,realized) in sorted(positions.items()))
    require(all(row['average_entry']==0. for row in revised.rows('account.terminal_positions')
        if (row['account'],row['instrument']) not in positions),'void inventory slot retains nonzero entry basis')
    require(_terminal_matches_revision(expected,terminal_positions,void_keys),
        'native segment terminal inventory/realized mismatch')
    require(gross+funding_count-fee_total-orphan==terminal-opening,
        'native segment realized/funding/fee/void cost does not conserve cash')
    return FinancialLinearFactsV2((metadata,account,currency,units,instruments,opening_positions,
        terminal_positions,opening,terminal),tuple(actual),funding_count,orphan,frozenset(void_keys))
