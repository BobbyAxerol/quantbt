"""Authored native journals/clock observations; no native or account execution."""
from copy import deepcopy
from dataclasses import replace

from quantbt.backends.financial_replay_adapter import adapt_native_financial_result
from quantbt.core.financial_execution_binding import prepare_financial_binding
from quantbt.core.financial_action import prepare_financial_action,bind_financial_action
from quantbt.core.financial_replay import FinancialOperation
from quantbt.core.financial_actual_clock import SCHEMA
from quantbt.core.carry import CarryBundle,CarryEvent
from .financial_foreign_authority_fixture import NAMES,request,literal_result,plan
from .financial_funded_report_fixture import FundedNativeDouble,raw_funded_case
from .financial_outcome_report_fixture import SyntheticNativeDouble
from .test_financial_funding_attribution import _trace

def original_request(name,segment=None):
    r=request(name)
    if segment is None:return r
    assert name==NAMES[0] and segment in ('prefix','suffix')
    r=replace(r,operations=(r.operations[0 if segment=='prefix' else 1],),
        as_of=15 if segment=='prefix' else 100,
        audit_plan=replace(r.audit_plan,opening_at=0 if segment=='prefix' else 15))
    if segment=='suffix':r=replace(r,opening_balances=(*r.opening_balances,(7,1,(100,0,0,0,0,0,0))))
    return r

def dynamic(name,*,quote_first=True,quote_value='3',quote_at=None):
    base=literal_result(name);r=original_request(name)
    at=15 if name==NAMES[0] else 40
    if quote_at is not None:at=quote_at
    fx=CarryEvent(5000,'fx',(1,1000),at,at,77,1,reference=quote_value,revision=1,
        microstep=0 if quote_first else 1)
    r=replace(r,carry_bundle=CarryBundle(events=(fx,)))
    header,rows=deepcopy(base.native.header),deepcopy(base.native.rows)
    _,carry,_=raw_funded_case()
    rows.update({n:deepcopy(v) if n in ('carry.frontier','carry.products','carry.execution') else []
        for n,v in carry.items() if not n.startswith('account.')})
    header['groups']['carry_package']=dict(status='COMPLETE',reason=None)
    header.update(carry_account_owner=header['account_owner'],carry_account_generation=header['account_generation'])
    events=[dict(event_id=o.operation_id,economic_at=o.economic_at,available_at=o.available_at,received_at=o.available_at,
        actor='Exchange',phase='Execution',source_id=0,source_sequence=i,role='raw_financial',at_ns=o.available_at,microstep=0)
        for i,o in enumerate(r.operations)]
    observation=dict(event_id=fx.event_id,economic_at=at,available_at=at,received_at=at,actor='Exchange',phase='Observation',
        source_id=77,source_sequence=1,role='other',at_ns=at,microstep=fx.microstep)
    # Fixture input is an authored actual schedule. The implementation reads
    # these ordinals; it never derives knowledge by sorting timestamps.
    position=next((i for i,e in enumerate(events) if e['at_ns']>=at),len(events))
    if not quote_first and position<len(events) and events[position]['at_ns']==at:position+=1
    events.insert(position,observation)
    for i,e in enumerate(events):e.update(row=i,dispatch_ordinal=i+1)
    last=events[-1]
    rows['carry.frontier'][0].update(account_owner=header['account_owner'],account_generation=header['account_generation'],
        last_committed_operation=header['last_committed_operation'],last_available_at=header['last_available_at'],
        observed_at=100,frontier=100,pending_events=0,dispatched_events=len(events),retained_source_rows=0,
        clock_frontier_at=last['at_ns'],clock_frontier_microstep=last['microstep'],
        exchange_frontier_at=last['at_ns'],exchange_frontier_microstep=last['microstep'],
        native_frontier_at=None,native_frontier_microstep=None,client_frontier_at=None,client_frontier_microstep=None)
    header['sections']={n:len(v) for n,v in rows.items()}
    native=FundedNativeDouble(header,rows,(_trace(5000,at,at,0,0,0,account=-1,currency=1,disposition=1),),[])
    clock=dict(schema=SCHEMA,schema_version=2,financial_status='COMPLETE',capture_status='COMPLETE',reason=None,
        account_owner=header['account_owner'],account_generation=header['account_generation'],
        last_committed_operation=header['last_committed_operation'],last_available_at=header['last_available_at'],
        observed_at=100,registered_events=len(events),pending_events=0,dispatched_events=len(events),financial_roots=0,
        root_mapping_complete=True,maximum_auxiliary_rows=1000,charged_clock_rows=len(events),
        scope='ACTUAL_EXECUTED_PREFIX_NOT_DECISION_REPLAY',phase_policy='BoundaryFirstV1')
    native.clock_header=clock;native.clock_events=events;native.clock_roots=[]
    native.financial_actual_clock_metadata_v2=lambda:deepcopy(native.clock_header)
    def page(section,start,limit,cells):
        values=native.clock_events if section=='events' else native.clock_roots
        end=min(start+limit,len(values))
        return dict(schema=SCHEMA,account_owner=clock['account_owner'],account_generation=clock['account_generation'],
            observed_at=100,section=section,start=start,total_rows=len(values),next_start=end if end<len(values) else None,
            section_complete=end==len(values),rows=deepcopy(values[start:end]))
    native.financial_actual_clock_page_v2=page
    result=adapt_native_financial_result(r,native,execution_binding=prepare_financial_binding(r))
    return bind_financial_action(result,prepare_financial_action(plan(name),r)),r

def corrected_fee_zero():
    base,r=dynamic(NAMES[1],quote_at=45)
    native=base.native;rows=native.rows;header=native.header
    canonical=deepcopy(rows);current_header=deepcopy(header);inputs=list(r.operations)
    for target,identity,at,before,after in ((3,2000,70,0,2),(4,2001,80,2,0)):
        index=len(rows['account.operations']);old=rows['account.operations'][target]
        correction=dict(old,row=index,root_row=index,operation_id=identity,source_event_id=identity,
            economic_at=at,available_at=at,kind='Correction',target=old['operation_id'],replacement_row=index+1,revision=1)
        correction.pop('account')
        replacement=dict(old,row=index+1,root_row=index,parent_row=index,available_at=at,revision=1)
        rows['account.operations'].extend((correction,replacement))
        rows['account.fees'].append(dict(operation_row=index+1,ordinal=0,currency=1,count=0,source_id=7))
        rows['account.cash_postings'].append(dict(row=len(rows['account.cash_postings']),
            **{k:correction[k] for k in ('operation_id','source_event_id','economic_at','available_at','definition_revision')},
            account=7,currency=1,bucket='Available',before_count=before,after_count=after))
        original=next(op for op in r.operations if op.operation_id==old['operation_id'])
        inputs.append(FinancialOperation(identity,identity,'correction',(old['operation_id'],),at,at,
            definition_revision=7,revision=1,replacement=replace(original,available_at=at,revision=1,fees=((1,0,7),))))
        native.clock_events.append(dict(row=len(native.clock_events),event_id=identity,
            dispatch_ordinal=len(native.clock_events)+1,economic_at=at,available_at=at,received_at=at,
            actor='Exchange',phase='Execution',source_id=0,source_sequence=len(inputs)-1,
            role='raw_financial',at_ns=at,microstep=0))
        native.clock_roots.append(dict(operation_id=identity,kind='Correction',event_id=identity,
            dispatch_ordinal=native.clock_events[-1]['dispatch_ordinal'],binding='RAW_INPUT'))
    header.update(account_generation=8,carry_account_generation=8,last_committed_operation=2001,last_available_at=80,
        sections={n:len(v) for n,v in rows.items()})
    rows['carry.frontier'][0].update(account_generation=8,last_committed_operation=2001,last_available_at=80,
        dispatched_events=len(native.clock_events),clock_frontier_at=80,exchange_frontier_at=80)
    native.clock_header.update(account_generation=8,last_committed_operation=2001,last_available_at=80,
        registered_events=len(native.clock_events),dispatched_events=len(native.clock_events),financial_roots=2,
        charged_clock_rows=len(native.clock_events)+2)
    # Canonical committed native replay has zero current fees and no original
    # debit/rebate postings; borrow/internal transfers/repay remain exact.
    canonical={n:v for n,v in canonical.items() if n.startswith('account.')}
    for fee in canonical['account.fees']:fee['count']=0
    canonical['account.cash_postings']=[v for v in canonical['account.cash_postings'] if v['operation_id'] not in (1004,1005)]
    for i,posting in enumerate(canonical['account.cash_postings']):posting['row']=i
    for i in (3,4):canonical['account.operations'][i]['revision']=1
    current_header['groups']['carry_package']=dict(status='NOT_APPLICABLE',reason=None)
    current_header.pop('carry_account_owner');current_header.pop('carry_account_generation')
    current_header['sections']={n:len(v) for n,v in canonical.items()}
    revised=SyntheticNativeDouble(current_header,canonical,[])
    native.financial_revised_audit_metadata_v1=revised.financial_audit_metadata_v1
    native.financial_revised_audit_page_v1=revised.financial_audit_page_v1
    r=replace(r,operations=tuple(inputs))
    result=adapt_native_financial_result(r,native,execution_binding=prepare_financial_binding(r))
    return bind_financial_action(result,prepare_financial_action(plan(NAMES[1]),r)),r,revised
