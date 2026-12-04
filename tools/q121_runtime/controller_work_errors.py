"""Finite expected callback error graph; no arbitrary exception normalization."""
import traceback

from .controller_work_controls import ExpectedCallbackStop


def expected_error(error,native):
    if (type(error) is not ExpectedCallbackStop
            or error.args!=('CONTROLLER_PUBLIC_EXPECTED_CALLBACK_STOP_V1',)
            or set(vars(error))!={'quantbt_financial_partial'}
            or error.quantbt_financial_partial is not native
            or error.__cause__ is not None or error.__context__ is not None):
        raise ValueError('only the registered complete callback-stop error graph is supported')
    trace=''.join(traceback.format_exception(error,chain=False))
    if len(trace.encode())>16384:raise ValueError('expected callback traceback exceeds its finite cap')
    return dict(schema='quantbt.controller_public.expected_error.v1',
        module=type(error).__module__,type=type(error).__qualname__,args=list(error.args),message=str(error),
        traceback=trace,cause=None,context=None,
        attributes={'quantbt_financial_partial':{'alias_of':'native',
            'native_class':type(native).__module__+'.'+type(native).__qualname__}})


def validate_expected_error(value):
    fields={'schema','module','type','args','message','traceback','cause','context','attributes'}
    if (type(value) is not dict or set(value)!=fields
            or value['schema']!='quantbt.controller_public.expected_error.v1'
            or value['module']!=ExpectedCallbackStop.__module__ or value['type']!=ExpectedCallbackStop.__qualname__
            or value['args']!=['CONTROLLER_PUBLIC_EXPECTED_CALLBACK_STOP_V1']
            or value['message']!=value['args'][0]
            or type(value['traceback']) is not str or len(value['traceback'].encode())>16384
            or value['cause'] is not None or value['context'] is not None
            or value['attributes']!={'quantbt_financial_partial':{
                'alias_of':'native','native_class':'_quantbt_native.FinancialReplayOutputCore'}}):
        raise ValueError('expected callback graph/reference does not match the captured native root')
    return value
