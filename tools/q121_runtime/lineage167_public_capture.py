"""Harness-only durable debits and full native custody, without extra execution."""
from contextlib import contextmanager
from types import SimpleNamespace as NS

from . import qualify as q


@contextmanager
def retain_invocations(output, *, maximum, request_by_span, publish,
                       retain_request=None, validate=None):
    from quantbt.optimization.financial_work_capture import _FinancialInvocation
    call,result=_FinancialInvocation.call,_FinancialInvocation.result
    (output/"attempts").mkdir(parents=True,exist_ok=False)
    (output/"accounts").mkdir()
    attempted=[]
    saved=[]
    blocked=[]
    def dispatch(self,name,delegate,*args):
        if name in {"batch","construct"}:
            if blocked:
                raise RuntimeError("previous account failed cold gates; further dispatch forbidden")
            if len(attempted)>=maximum:
                raise RuntimeError("registered native invocation budget exhausted before dispatch")
            row=dict(invocation=self.invocation,source_span_id=self.parent,route=self.route,
                request_contract=self.request,execution_call=name)
            q.save(output/"attempts"/f"{len(attempted)+1:03d}.json",row)
            attempted.append(row)
            if not args:raise ValueError("registered request argument required before native dispatch")
            request_by_span[self.parent]=args[0]
            try:
                if retain_request is not None:retain_request(row,args[0])
            except BaseException:
                blocked.append(self.invocation)
                raise
        return call(self,name,delegate,*args)
    def retain(self,native):
        try:
            answer=result(self,native)
        except BaseException as original:
            blocked.append(self.invocation)
            try:
                saved.append(publish(output/"accounts"/f"{self.invocation:03d}",
                    NS(native=native,metadata=dict(invocation=self.invocation,
                        source_span_id=self.parent,request_contract=self.request),observation_history=None)))
            except BaseException as auxiliary:
                from quantbt.optimization.work_capture import _safe_note
                _safe_note(original,"lineage harness failure custody: "+type(auxiliary).__name__)
            raise
        # Full original native output is persisted before downstream assertions.
        try:
            row=publish(output/"accounts"/f"{self.invocation:03d}",
                NS(native=native,metadata=dict(invocation=self.invocation,source_span_id=self.parent,
                    request_contract=self.request),observation_history=None))
            saved.append(row)
            if validate is not None:
                validate(row,request_by_span[self.parent],attempted[-1])
        except BaseException:
            blocked.append(self.invocation)
            raise
        return answer
    _FinancialInvocation.call,_FinancialInvocation.result=dispatch,retain
    try:
        yield NS(attempted=attempted,saved=saved)
    finally:
        _FinancialInvocation.call,_FinancialInvocation.result=call,result
