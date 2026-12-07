"""Observed funding attribution across verified complete imported lifetimes."""
from types import SimpleNamespace
from .financial_funding_dispatch import FundingDispatch
from .financial_history_segment import source_parts
from .financial_funded_revision import _funding,_lot_owner,require
from .outcome_source import OutcomeUnavailable

def _touches_fixing_tick(op, boundary, account, instrument):
    return op['parent_row'] is None and (
        op['kind'] == 'PositionFill' and op['economic_at'] == boundary['economic_at']
        and (op['account'], op['instrument']) == (account, instrument)
        or op['kind'] == 'Correction' and op['available_at'] == boundary['economic_at']
    )

def _owner_selector(segments,current):
    """Prior owners are already known; current roots use actual dispatch."""
    prefix = segments[:current+1]
    operations_by_segment = tuple(source_parts(segment.source)[0].pages.rows('account.operations')
                                  for segment in prefix)
    segment = prefix[-1]
    binding = segment.clock_binding or getattr(segment.source, 'clock_binding', None)
    dispatch = FundingDispatch(binding.clock) if binding is not None else None

    def select(_operations,boundary,account,instrument):
        same_tick = any(_touches_fixing_tick(op, boundary, account, instrument)
                        for operations in operations_by_segment for op in operations)
        fixing = dispatch.fixing(boundary, same_tick=same_tick) if dispatch is not None else None
        effective={};sequence={};ordinal=0
        for index, operations in enumerate(operations_by_segment):
            for op in operations:
                if op['parent_row'] is not None:continue
                sequence[op['operation_id']]=ordinal;ordinal+=1
                if op['kind'] not in ('PositionFill','Correction'):continue
                if index==current:
                    if fixing is not None:
                        actual_ordinal = dispatch.ordinals.get(op['operation_id'])
                        require(actual_ordinal is not None,
                            'history financial root lacks actual dispatch')
                        known = fixing.observed(op['available_at'], actual_ordinal)
                    else:
                        if op['available_at']==boundary['available_at']:
                            raise OutcomeUnavailable('same-availability history funding requires original actual dispatch')
                        known=op['available_at']<boundary['available_at']
                    if not known:continue
                if op['kind']=='PositionFill':effective[op['operation_id']]=op
                else:
                    require(op['target'] in effective,'history funding correction lacks known opening root')
                    effective[op['target']]=operations[op['replacement_row']]
        if fixing is None and same_tick and boundary['available_at'] > boundary['economic_at']:
            raise OutcomeUnavailable('late history funding needs its native same-clock fixing proof')
        return _lot_owner(effective, sequence, boundary, account, instrument,
                          include_tick=fixing is not None and fixing.includes_economic_tick)
    return select

def project_history_funding(segments,projection,facts):
    amounts=dict.fromkeys((r.trade_id for r in projection.episodes),0)
    parts=[];total=0;unallocated=0
    for index,segment in enumerate(segments):
        _,funded,_=source_parts(segment.source)
        if funded is None:
            require(facts[index].funding_count==0,'unidentified native history funding')
            continue
        orphan=[]
        bridge=SimpleNamespace(pages=funded.pages,funded=funded,currency_id=funded.currency_id)
        assigned=_funding(bridge,projection,owner_selector=_owner_selector(segments,index),
            orphan_payments=orphan,_allow_imported=True)
        observed=assigned.funding_count+sum(r[3] for r in orphan)
        require(observed==facts[index].funding_count,'history observed/native revised funding mismatch')
        for owner,count in assigned.episode_amounts:amounts[owner]+=count
        total+=observed;unallocated+=sum(r[3] for r in orphan)
        parts.append(dict(segment_identity=segment.identity,assigned=assigned.to_metadata(),
            unallocated_payments=[list(r) for r in orphan]))
    return dict(episode_amounts=amounts,funding_count=total,unallocated_funding_count=unallocated,
        parts=parts,authority='ORIGINAL_OBSERVED_PAYMENTS_AND_AS_BOOKED_OPENING_OPERATION_RIGHTS')
