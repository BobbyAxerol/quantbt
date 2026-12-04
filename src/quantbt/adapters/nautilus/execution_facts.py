"""Actual optional-engine callback observations and error-prefix capture."""
from ...core.nautilus_execution_facts import NautilusExecutionFactV1,NautilusExecutionFactsV1

class NautilusExecutionRecorder:
    def __init__(self,limit=16384,*,retain_details=True):
        self.rows=[];self.identities=set();self.limit=limit;self.overflow=None
        self.total_count=0;self.retain_details=retain_details;self.last_timestamp_ns=None
    def append(self,fact):
        if type(fact) is not NautilusExecutionFactV1:raise TypeError('typed actual execution required')
        key=(fact.instrument_id,fact.trade_id)
        if key in self.identities:raise ValueError('duplicate committed execution callback')
        if self.last_timestamp_ns is not None and self.last_timestamp_ns>fact.timestamp_ns:raise ValueError('execution time regressed')
        if self.total_count>=self.limit:
            self.overflow=fact;self.total_count+=1
            raise ValueError('execution tape capacity exceeded; actual overflow fact retained')
        self.total_count+=1;self.last_timestamp_ns=fact.timestamp_ns
        if self.retain_details:self.rows.append(fact)
        self.identities.add(key);return fact
    def capture(self,event,*,source=None,cash_change=None):
        source=source or {}
        def number(x):return float(x.as_double() if hasattr(x,'as_double') else x)
        def name(x):return str(getattr(x,'name',x)).upper()
        side=name(event.order_side)
        if side not in ('BUY','SELL'):raise ValueError('unknown actual execution side')
        fee=event.commission
        fact=NautilusExecutionFactV1(timestamp_ns=int(event.ts_event),instrument_id=str(event.instrument_id),
            signed_quantity=number(event.last_qty)*(1. if side=='BUY' else -1.),price=number(event.last_px),
            commission=number(fee),commission_currency=str(fee.currency),
            client_order_id=str(event.client_order_id),trade_id=str(event.trade_id),liquidity=name(event.liquidity_side),
            strategy_id=source.get('strategy_id'),group_id=source.get('group_id'),requested_order_id=source.get('order_id'),cash_change=cash_change)
        return self.append(fact)
    def freeze(self):return NautilusExecutionFactsV1(tuple(self.rows),self.overflow,self.total_count,self.retain_details)

def attach_error_prefix(error,engine,strategy,venue):
    """Take real native reports before reset/dispose; never repeat the account."""
    recorder=getattr(strategy,'execution_recorder',None)
    prefix={'execution_facts':None,
        'reports':{},'report_errors':{},'source':'actual_nautilus_owner_before_reset'}
    if recorder is not None:
        try:prefix['execution_facts']=recorder.freeze()
        except Exception as capture_error:prefix['report_errors']['execution_facts']=repr(capture_error)
    for name,method,args in [('account','generate_account_report',(venue,)),('orders','generate_orders_report',()),
                             ('positions','generate_positions_report',()),('fills','generate_order_fills_report',())]:
        try:prefix['reports'][name]=getattr(engine.trader,method)(*args)
        except Exception as exc:prefix['report_errors'][name]=repr(exc)
    error.quantbt_nautilus_partial=prefix

def finish_native_engine(engine,*,primary_error=None,completed_result=None):
    """Always attempt disposal and preserve the financial error/result."""
    import traceback
    failures=[]
    for method in ('reset','dispose'):
        try:getattr(engine,method)()
        except BaseException as error:failures.append(dict(method=method,error=repr(error),traceback=traceback.format_exc()))
    if not failures:return
    if primary_error is not None:
        prefix=getattr(primary_error,'quantbt_nautilus_partial',{})
        prefix['cleanup_errors']=failures;primary_error.quantbt_nautilus_partial=prefix
        return
    error=RuntimeError('native owner cleanup failed after execution')
    error.quantbt_nautilus_partial=dict(cleanup_errors=failures,source='actual_owner_cleanup_failure')
    if completed_result is not None:error.quantbt_completed_result_v1=completed_result
    raise error
