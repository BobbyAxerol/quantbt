"""Exact adapter error boundary; fake owners, no financial simulation or native."""
import ast
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

from quantbt.backends.financial_order_adapter import RequestBoundOrders,require_feedback_delivery

SOURCE=Path(__file__).resolve().parents[2]/'src/quantbt/backends/financial_order_adapter.py'


def method():
    node=next(n for n in ast.parse(SOURCE.read_bytes()).body if isinstance(n,ast.FunctionDef) and n.name=='_feedback_execution')
    namespace=dict(FinancialOrderContext=lambda observation,maximum,**information:NS(received_at=observation.received_at,
        _finished_commands=lambda returned:tuple(returned or ())),
        dispatch_callback=lambda strategy,callback,context,work:callback(context),
        require_feedback_delivery=require_feedback_delivery,RequestBoundOrders=RequestBoundOrders,
        _safe_note=lambda error,note:error.add_note(note))
    exec(compile(ast.Module(body=[node],type_ignores=[]),str(SOURCE),'exec'),namespace)
    return namespace['_feedback_execution']


class Owner:
    def __init__(self,fail='submit',*,attached=False):
        self.fail=fail;self.original=ValueError('literal '+fail+' failure');self.partial=NS(authority='detached original native snapshot')
        if attached:self.original.quantbt_financial_partial=self.partial
        self.trace=[];self.result_reads=0;self.closed=False;self.advanced=False
    def advance_orders(self):
        self.trace.append('advance')
        if self.fail=='advance':raise self.original
        if self.advanced:return None
        self.advanced=True;return NS(received_at=15)
    def submit_orders(self,commands):
        self.trace.append('submit')
        if self.fail in {'submit','partial'}:raise self.original
    def financial_result(self):
        self.trace.append('result');self.result_reads+=1
        if self.fail=='result':raise self.original
        if self.fail=='partial':raise LookupError('secondary partial unavailable')
        return self.partial
    def fail_order_callback(self):self.trace.append('fail_callback')
    def close(self):
        self.trace.append('close');self.closed=True
        if self.fail=='close':raise self.original


class Work:
    def __init__(self):self.calls=[];self.recovered=None;self.cleanup_error=None
    def call(self,name,delegate,*args):self.calls.append(name);return delegate(*args)
    def recover(self,owner,error):self.recovered=error
    def result(self,value):pass
    def cleanup_failed(self,error):self.cleanup_error=error


def invoke(owner,work=None,callback=lambda context:()):
    module=NS(NativeFeedbackSessionCore=NS(from_financial_request=lambda request:owner))
    component=NS(order_bundle=NS(profile=NS(maximum_commands_per_callback=8)))
    return method()(NS(),module,NS(),callback,component,None,work)


def test_submission_rejection_keeps_available_partial():
    owner=Owner()
    with pytest.raises(ValueError) as raised:invoke(owner)
    assert raised.value is owner.original
    assert raised.value.quantbt_financial_partial is owner.partial
    assert owner.result_reads==1 and owner.trace.index('result')<owner.trace.index('close') and owner.closed


@pytest.mark.parametrize('fail',['submit','advance'])
@pytest.mark.parametrize('capture',[False,True])
def test_plain_native_preflight_error_retains_result_before_close(fail,capture):
    owner=Owner(fail);work=Work() if capture else None
    with pytest.raises(ValueError) as raised:invoke(owner,work)
    assert raised.value is owner.original and raised.value.quantbt_financial_partial is owner.partial
    assert owner.result_reads==1 and owner.trace[-1]=='close'
    if capture:assert work.recovered is owner.original and work.calls.index('result')<work.calls.index('close')


@pytest.mark.parametrize('fail',['submit','advance'])
def test_existing_native_partial_is_preserved_without_reading_again(fail):
    owner=Owner(fail,attached=True)
    with pytest.raises(ValueError) as raised:invoke(owner)
    assert raised.value is owner.original and raised.value.quantbt_financial_partial is owner.partial
    assert owner.result_reads==0 and owner.closed


def test_failed_result_getter_is_not_retried():
    owner=Owner('result')
    with pytest.raises(ValueError) as raised:invoke(owner)
    assert raised.value is owner.original and owner.result_reads==1 and owner.closed


def test_secondary_partial_failure_does_not_replace_original():
    owner=Owner('partial')
    with pytest.raises(ValueError) as raised:invoke(owner)
    assert raised.value is owner.original and owner.result_reads==1 and owner.closed
    assert not hasattr(raised.value,'quantbt_financial_partial')
    assert any('LookupError' in note for note in raised.value.__notes__)


def test_callback_failure_preserves_existing_single_read_path():
    owner=Owner('none');original=RuntimeError('literal user callback failure')
    def callback(context):raise original
    with pytest.raises(RuntimeError) as raised:invoke(owner,callback=callback)
    assert raised.value is original and raised.value.quantbt_financial_partial is owner.partial
    assert owner.result_reads==1 and owner.trace==['advance','fail_callback','result','close']


def test_close_failure_keeps_already_obtained_native_result():
    owner=Owner('close')
    with pytest.raises(ValueError) as raised:invoke(owner)
    assert raised.value is owner.original and raised.value.quantbt_financial_partial is owner.partial
    assert owner.result_reads==1 and owner.closed


def test_successful_path_does_not_add_result_reads():
    owner=Owner('none');native,calls=invoke(owner)
    assert native is owner.partial and calls==1 and owner.result_reads==1
    assert owner.trace==['advance','submit','advance','result','close']


def test_constructor_failure_has_no_invented_owner_or_recovery():
    original=ValueError('literal constructor failure');owner=Owner('none')
    def construct(request):raise original
    module=NS(NativeFeedbackSessionCore=NS(from_financial_request=construct))
    with pytest.raises(ValueError) as raised:method()(NS(),module,NS(),lambda context:(),NS(),None,None)
    assert raised.value is original and not hasattr(original,'quantbt_financial_partial') and not owner.trace
