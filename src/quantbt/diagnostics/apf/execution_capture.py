"""Explicit opt-in capture around existing endpoints, never automatic APF replay."""
from dataclasses import asdict, dataclass

from quantbt.mode5.diagnostics.identity import digest

from .errors import EvidenceError


@dataclass(frozen=True, slots=True, init=False)
class FinancialExecutionWitness:
    request: object
    result: object
    request_digest: str
    policy_rerun: bool

    def __new__(cls):
        raise TypeError("use capture_financial_execution; free result/request binding is not accepted")


def capture_financial_execution(endpoint, request, *, strategy=None):
    """Run one explicitly requested existing endpoint and bind its exact request.

    Returned objects cannot be constructed from an arbitrary old result plus a
    new request. The analyzer never calls this function on cache/normalization.
    Caller code is trusted; this is a provenance contract, not a Python sandbox.
    """
    from quantbt import QuantBTEndpoint
    from quantbt.core.financial_replay import FinancialReplayRequest
    from quantbt.core.financial_transport import FinancialExecutionRequestV1
    from quantbt.backends.financial_replay_adapter import NativeFinancialReplayResult
    if not isinstance(endpoint,QuantBTEndpoint) or not (
        isinstance(request,FinancialReplayRequest) or type(request) is FinancialExecutionRequestV1
    ):
        raise TypeError("existing QuantBT endpoint and typed financial request required")
    before = digest(asdict(request))
    options = {} if strategy is None else dict(strategy=strategy)
    result = endpoint.simulate(financial_request=request,**options)
    if not isinstance(result,NativeFinancialReplayResult) or digest(asdict(request)) != before:
        raise EvidenceError("native financial execution or immutable request binding failed")
    witness = object.__new__(FinancialExecutionWitness)
    for name,value in dict(request=request,result=result,request_digest=before,policy_rerun=strategy is not None).items():
        object.__setattr__(witness,name,value)
    return witness
