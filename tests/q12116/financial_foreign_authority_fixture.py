"""Independent foreign activity inputs and literal journals, never an account."""
from copy import deepcopy
from dataclasses import replace

from quantbt.core.financial_replay import FinancialCurrency,FinancialOperation,FinancialPrice
from quantbt.core.financial_action import bind_financial_action,prepare_financial_action
from quantbt.core.financial_action_plan import FinancialActionPlanV2,FinancialActionScopeV1
from quantbt.core.financial_execution_binding import prepare_financial_binding
from quantbt.backends.financial_replay_adapter import adapt_native_financial_result
from .financial_outcome_report_fixture import synthetic_request,synthetic_rows,make_case,SyntheticNativeDouble

NAMES=('external-capital-offset','internal-transfer-fee-offset')

def request(name):
    assert name in NAMES
    common=synthetic_request(synthetic_rows('NO_TRADES'))
    def op(identity,kind,payload,at,fees=()):
        return FinancialOperation(identity,identity+8000,kind,payload,at,at,
            definition_revision=7,fees=fees)
    operations=((op(1001,'capital',(-1,7,1,100),10),op(1002,'capital',(7,-1,1,100),20))
        if name==NAMES[0] else (
            op(1001,'borrow',(7,1,100),10),op(1002,'capital',(7,8,1,100),20),
            op(1003,'capital',(8,7,1,100),30),op(1004,'fee',(7,),40,((1,2,7),)),
            op(1005,'fee',(7,),50,((1,-2,7),)),op(1006,'repay',(7,1,100),60)))
    return replace(common,accounts=(7,) if name==NAMES[0] else (7,8),operations=operations,
        currencies=(FinancialCurrency('0.01'),FinancialCurrency('1',principal_limit=1000)),
        fx=(FinancialPrice(1.,0,0,maximum_age_ns=1000),FinancialPrice(2.,0,0,maximum_age_ns=1000)))

def plan(name):
    return FinancialActionPlanV2(actions=(FinancialActionScopeV1(action_id='foreign-activity',
        accounts=(7,) if name==NAMES[0] else (7,8)),),reporting_currency=0)

def literal_result(name,*,segment=None):
    r=request(name);rows=synthetic_rows('NO_TRADES')
    if segment is not None:
        assert name==NAMES[0] and segment in ('prefix','suffix')
        r=replace(r,operations=(r.operations[0 if segment=='prefix' else 1],),
            as_of=15 if segment=='prefix' else 100,
            audit_plan=replace(r.audit_plan,opening_at=0 if segment=='prefix' else 15))
        if segment=='suffix':
            r=replace(r,opening_balances=(*r.opening_balances,(7,1,(100,0,0,0,0,0,0))))
            for side in ('opening','terminal'):
                rows['account.'+side+'_balances'].append(dict(rows['account.'+side+'_balances'][0],row=1,currency=1,available=100))
    rows['account.plan_accounts']=[dict(row=i,account=a,maximum_operations=100) for i,a in enumerate(r.accounts)]
    rows['account.plan_currencies'].append(dict(row=1,currency=1,quantum='1',rounding='HalfEven',principal_limit=1000))
    for side in ('opening','terminal'):
        if name==NAMES[1]:
            rows['account.'+side+'_balances'].append(dict(rows['account.'+side+'_balances'][0],row=1,account=8,available=0))
    def post(operation,account,bucket,before,after):
        rows['account.cash_postings'].append(dict(row=len(rows['account.cash_postings']),
            **{k:operation[k] for k in ('operation_id','source_event_id','economic_at','available_at','definition_revision')},
            account=account,currency=1,bucket=bucket,before_count=before,after_count=after))
        target=next((v for v in rows['account.terminal_balances'] if v['account']==account and v['currency']==1),None)
        if target is None:
            target=dict(rows['account.terminal_balances'][0],row=len(rows['account.terminal_balances']),
                account=account,currency=1,available=0);rows['account.terminal_balances'].append(target)
        target[bucket.lower()]=after
    kinds={'capital':'Capital','borrow':'Borrow','repay':'Repay','fee':'Fee'}
    for i,original in enumerate(r.operations):
        operation=dict(row=i,root_row=i,parent_row=None,operation_id=original.operation_id,
            source_event_id=original.source_event_id,causation_id=None,correlation_id=0,
            economic_at=original.economic_at,available_at=original.available_at,
            definition_revision=7,revision=0,reservation_use_id=None,kind=kinds[original.kind])
        if original.kind=='capital':
            source,destination,currency,count=original.payload
            operation.update({'from':None if source==-1 else source,'to':None if destination==-1 else destination},
                currency=currency,count=count)
            rows['account.capital_flows'].append(dict(row=len(rows['account.capital_flows']),operation_id=original.operation_id,
                economic_at=original.economic_at,**{k:operation[k] for k in ('from','to','currency','count')}))
            if source!=-1:post(operation,source,'Available',100,0)
            if destination!=-1:post(operation,destination,'Available',0,100)
        elif original.kind in ('borrow','repay'):
            operation.update(account=7,currency=1,count=100)
            post(operation,7,'Available',0 if original.kind=='borrow' else 100,100 if original.kind=='borrow' else 0)
            post(operation,7,'Principal',0 if original.kind=='borrow' else 100,100 if original.kind=='borrow' else 0)
        else:
            operation['account']=7
            count=original.fees[0][1]
            rows['account.fees'].append(dict(operation_row=i,ordinal=0,currency=1,count=count,source_id=7))
            post(operation,7,'Available',100 if count==2 else 98,98 if count==2 else 100)
        rows['account.operations'].append(operation)
    template=make_case();header=deepcopy(template.native.header);last=rows['account.operations'][-1]
    header.update(declared_opening_at=r.audit_plan.opening_at,requested_as_of=r.as_of,
        account_generation=len(r.operations),original_nonzero_fill_count=0,
        last_committed_operation=last['operation_id'],last_available_at=last['available_at'],
        sections={n:len(v) for n,v in rows.items()})
    native=SyntheticNativeDouble(header,rows,[])
    result=adapt_native_financial_result(r,native,execution_binding=prepare_financial_binding(r))
    return bind_financial_action(result,prepare_financial_action(plan(name),r))
