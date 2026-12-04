"""Literal bounded bracket trace: five commands with one cancel-budget slot."""
from types import SimpleNamespace as NS

from .combined_goldens import (ALGORITHM_SCHEMA, ORDER_SCHEMA, HISTORY_LAYOUT,
                               _frozen, _soa, d04_result, _OP, _EVENT)


def result():
    value = d04_result()
    n, old = value.native, value.native.order_execution
    rows = {name: [] for name, *_ in ORDER_SCHEMA}
    commands = [(10000,10000,77,0,1,10,100), (10001,10001,77,1,-1,4,110),
                (10002,10002,77,4,-1,10,94), (10003,10003,77,4,-1,10,94),
                (10004,10001,0,4,0,0,0)]
    for cid,oid,task,at,side,lots,price in commands:
        place = side != 0
        data = dict(command_ids=(cid,oid,task,1 if place else 0), command_keys=(0,0),
            command_times=(at,100 if place and oid != 10000 else 0), command_counts=(lots,price),
            command_codes=(0 if place else 1,0,1 if place else 0,3 if place and oid!=10000 else 0),
            command_sides=side, command_flags=(place and oid!=10000,False))
        masks = dict(command_ids=(True,True,place,place),command_keys=(place,place),
            command_times=(True,place and oid!=10000),command_counts=(place,place),
            command_codes=(True,place,place,place),command_sides=place,command_flags=(place,place))
        for name,x in data.items(): rows[name].append(x); rows[name+'_valid'].append(masks[name])
    for i,(side,lots,price,accepted,filled,at,reason) in enumerate(
            [(1,10,100,10,10,1,0),(-1,4,110,4,0,6,2),(-1,10,94,0,0,4,1),(-1,10,94,0,0,4,1)]):
        data=dict(order_ids=(10000+i,77,1,0,0,0),order_keys=(0,0),order_sides=side,
            order_flags=(i>0,False),order_terms=(lots,price),
            order_quantities=(lots,accepted,filled,accepted-filled,0,0,lots-filled,filled),
            order_times=(100 if i else 0,at,at,at),order_codes=(0,1,3 if i else 0,4,0,reason))
        masks=dict(order_ids=(True,True,True,False,False,False),order_terms=(True,True),
            order_quantities=(True,)*8,order_times=(bool(i),True,True,True),order_codes=(True,)*6)
        for name,x in data.items():
            rows[name].append(x)
            if name in masks: rows[name+'_valid'].append(masks[name])
    reports=[(1,10000,10000,0,1,(10,0,10,0,0),0,0,None),
        (2,10000,10000,1,3,(10,10,0,0,10),10,100,None),
        (3,10001,10001,1,1,(4,0,4,0,0),0,0,None),
        (4,10002,10002,4,2,(0,0,0,10,0),0,0,'PRICE_BAND'),
        (5,10003,10003,4,2,(0,0,0,10,0),0,0,'PRICE_BAND'),
        (6,10001,10004,6,7,(4,0,0,4,0),0,0,None)]
    for rid,oid,cid,at,kind,q,delta,price,reason in reports:
        data=dict(report_ids=(rid,oid,77,cid,1,rid if delta else 0),report_keys=(0,0),
            report_times=(at,at,at),report_quantities=q,report_fill_delta_lots=delta,
            report_fill_price_ticks=price,report_fill_price_valid=bool(delta),
            report_codes=(kind,1 if delta else 0),report_sides=1 if oid==10000 else -1)
        masks=dict(report_ids=(True,)*5+(bool(delta),),report_keys=(True,True),
            report_quantities=(True,)*5,report_codes=(True,bool(delta)),report_sides=True)
        for name,x in data.items():
            rows[name].append(x)
            if name in masks: rows[name+'_valid'].append(masks[name])
        rows['report_definitions'].append((rid,1))
    for name in ('instrument_revisions','instrument_keys','instrument_keys_valid','instrument_kinds',
                 'instrument_counts','instrument_counts_valid','instrument_quantum_coefficients',
                 'instrument_quantum_valid','instrument_quantum_scales','definition_keys','definition_ids',
                 'definition_times','definition_tick_multiples'):
        width=next(x[2] for x in ORDER_SCHEMA if x[0]==name)
        rows[name]=getattr(old,name).reshape(-1,width).tolist()
    rows['instrument_counts']=[(1,10000000,0,100,1000)]
    rows['instrument_quantum_scales']=[(0,0)]
    rows['account_operation_ptr']=[0]
    numeric={x[0] for x in ORDER_SCHEMA}
    meta={k:x for k,x in vars(old).items() if k not in numeric and k!='array_schema'}
    meta.update(command_count=5,order_count=4,report_count=6,original_fill_count=1,rejected_count=2,
        command_early_rejections=[None]*5,report_reasons=[x[-1] for x in reports],
        instrument_quantum_exact=['1','1'],packages=None)
    arows=dict(task_ids=[(1,1,77,10000,10000,1)],task_times=[(0,0,100,6,100)],task_time_valid=[(True,)*5],
        task_values=[(10,10,10,0,0,0,0,0,0,0,0,0,10,10,0,0,0,0,0,5)],
        child_ids=[(1,10000+i) for i in range(4)],
        child_values=[(10,10,10,0,0),(4,0,0,0,0),(0,0,0,0,0),(0,0,0,0,0)])
    trace=[('command',at,oid,cid,0) for cid,oid,_,at,*_ in commands]
    trace += [('report',at,oid,0,rid) for rid,oid,_,at,*_ in reports]
    trace.sort(key=lambda x:x[1])
    arows.update(trace_ids=[(1,oid,cid,rid) for _,_,oid,cid,rid in trace],
        trace_id_valid=[(True,True,bool(cid),bool(rid)) for _,_,_,cid,rid in trace],
        trace_values=[(at,0,0,0,0,0) for _,at,*_ in trace],trace_valid=[(True,False,False,False,False,False)]*len(trace))
    anumeric={x[0] for x in ALGORITHM_SCHEMA}
    ameta={k:x for k,x in vars(old.algorithms).items() if k not in anumeric and k!='array_schema'}
    ameta.update(locus=['native_modeled'],policy_kind=['bracket'],child_roles=['Entry','TakeProfit','Stop','Stop'],
        reasons=['MAXIMUM_ACTIONS'],actual_status=['STOPPED'],known_status=['Stopped'],
        trace_kinds=[x[0] for x in trace],trace_descriptions=['MAXIMUM_ACTIONS']*len(trace))
    meta['algorithms']=_soa(ALGORITHM_SCHEMA,arows,**ameta)
    n.order_execution=_soa(ORDER_SCHEMA,rows,**meta)
    postings=[(0,0,0,0,2000,1000),(0,0,0,1,0,1000),(1,1,0,0,1000,2000),(1,1,0,1,1000,0),
        (2,1,0,0,2000,1000),(2,1,1,0,0,10),(3,1,1,0,10,6),(3,1,1,1,0,4),
        (4,6,1,0,6,10),(4,6,1,1,4,0)]
    n.posting_metadata=_frozen([(_OP+i,_OP+i,t,t,0,c,b) for i,t,c,b,_,_ in postings],'int64')
    n.posting_counts=_frozen([(x,y) for *_,x,y in postings],'int64')
    n.accepted_operations=5; n.posting_count=n.audit_posting_rows=10; n.last_committed_operation=_OP+4
    n.nav=n.collateral_adjusted_value=2000.0
    n.balance_counts=_frozen([(1000,0,0,0,0,0,0),(10,0,0,0,0,0,0)],'int64')
    n.account_nav=_frozen([2000.0],'float64')
    _history(value)
    return value


def _history(value):
    states=[(2000,0,0,0),(1000,1000,0,0),(1000,0,10,0),(1000,0,6,4)]
    timeline=[(0,0,0,0),(0,1,1,1),(1,1,500001,2),(1,1,2,3),
        (1,4,0,3),(2,1,500002,3),(2,4,0,3),(4,1,500003,3),(4,4,0,3),
        (5,4,0,3),(6,1,3,2),(99,4,0,2),(100,5,0,2)]
    rows={name:[] for name,*_ in HISTORY_LAYOUT}
    for key in ('account_offsets','wallet_offsets','position_offsets','price_offsets'): rows[key]=[0]
    for at,kind,event,index in timeline:
        rows['clocks'].append((at,)*4)
        rows['identities'].append((event,501 if event==500001 else 502,0 if event!=500003 else 1)
            if event>=500000 else (_EVENT+event,(1<<63)|(_EVENT+event),0) if kind==1 else (0,0,0))
        for key,x in [('kinds',kind),('nav',2000.0),('valid',True),('account_ids',0),
                      ('account_nav',2000.0),('account_valid',True),('flow_counts',0)]: rows[key].append(x)
        rows['account_offsets'].append(len(rows['account_ids']))
        q,qr,b,br=states[index]
        rows['wallet_keys'].extend([(0,0),(0,1)]); rows['wallet_counts'].extend([(q,qr,0,0,0,0,0),(b,br,0,0,0,0,0)])
        rows['wallet_offsets'].append(len(rows['wallet_keys'])); rows['position_offsets'].append(0)
        rows['price_keys'].extend([(0,0),(0,1)]); rows['price_clocks'].extend([(0,0,1000)]*2)
        rows['price_revisions'].extend([0,0]); rows['price_values'].extend([1.0,100.0]); rows['price_offsets'].append(len(rows['price_keys']))
    buffers={name:_frozen(rows[name],dtype,width,matrix=width>1) for name,dtype,width in HISTORY_LAYOUT}
    issues=[[] for _ in timeline]
    value.observation_history=NS(header=dict(schema_version=1,complete=True,issues=issues),buffers=buffers)
    value.native.observation_history=NS(schema_version=1,complete=True,issues=issues,**{k:v.reshape(-1) for k,v in buffers.items()})
