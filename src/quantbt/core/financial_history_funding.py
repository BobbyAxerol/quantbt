"""Observed funding attribution across verified complete imported lifetimes."""
from types import SimpleNamespace
from .financial_history_segment import source_parts
from .financial_funded_revision import _funding,_lot_owner,require
from .outcome_source import OutcomeUnavailable

def _owner_selector(segments,current):
    """Prior owners are already known; current roots use actual dispatch."""
    def select(_operations,boundary,account,instrument):
        effective={};sequence={};ordinal=0
        for index,segment in enumerate(segments[:current+1]):
            base,_,_=source_parts(segment.source)
            operations=base.pages.rows('account.operations')
            events=roots={}
            node=None
            if index==current and segment.clock_binding:
                clock=segment.clock_binding.clock
                events={r['event_id']:r for r in clock.events()}
                roots={r['operation_id']:r for r in clock.roots()}
                node=events.get(boundary['event_id'])
                require(node is not None and node['role']=='funding_entitlement'
                    and node['actor']=='Exchange' and node['phase']=='FundingBoundary'
                    and node['economic_at']==boundary['economic_at']
                    and node['available_at']==boundary['available_at'],
                    'history funding boundary lacks actual original dispatch')
            for op in operations:
                if op['parent_row'] is not None:continue
                sequence[op['operation_id']]=ordinal;ordinal+=1
                if op['kind'] not in ('PositionFill','Correction'):continue
                if index==current:
                    if node is not None:
                        fact=roots.get(op['operation_id'])
                        require(fact is not None and fact['dispatch_ordinal'] is not None,
                            'history financial root lacks actual dispatch')
                        known=fact['dispatch_ordinal']<node['dispatch_ordinal']
                    else:
                        if op['available_at']==boundary['available_at']:
                            raise OutcomeUnavailable('same-availability history funding requires original actual dispatch')
                        known=op['available_at']<boundary['available_at']
                    if not known:continue
                if op['kind']=='PositionFill':effective[op['operation_id']]=op
                else:
                    require(op['target'] in effective,'history funding correction lacks known opening root')
                    effective[op['target']]=operations[op['replacement_row']]
        return _lot_owner(effective,sequence,boundary,account,instrument)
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
