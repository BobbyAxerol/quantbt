"""Cold explicit capability contract; never imports a native financial owner."""
from dataclasses import asdict
from types import SimpleNamespace

import pytest

from quantbt.contracts._shared import ContractError
from quantbt.contracts.compatibility import BoundaryHandshakeV1, require_native_boundary
from quantbt.core.financial_replay import FinancialCurrency, FinancialPrice, FinancialReplayRequest
from quantbt.core.financial_transport import FinancialExecutionRequestV1

CAPABILITY = "financial_actual_work_v1"
BASE = ("financial_account_v1", "financial_envelope_v1")


def request(*, work=False):
    return FinancialExecutionRequestV1(financial=FinancialReplayRequest(accounts=(0,),
        currencies=(FinancialCurrency("1"),), operations=(), as_of=0, reporting_currency=0,
        fx=(FinancialPrice(1.0, 0, 0),)),
        handshake=BoundaryHandshakeV1(required_capabilities=(*BASE, CAPABILITY) if work else BASE))


def test_counter_capability_is_opt_in_without_changing_legacy_request_defaults():
    ordinary, instrumented = request(), request(work=True)
    assert CAPABILITY not in ordinary.handshake.required_capabilities
    assert CAPABILITY in instrumented.handshake.required_capabilities
    assert instrumented.financial == ordinary.financial
    instrumented.validate_components()


@pytest.mark.parametrize("version", ["0.4.3", "0.4.4", "future"])
def test_package_version_never_replaces_native_work_capability_negotiation(version):
    value = request(work=True)
    descriptor = asdict(BoundaryHandshakeV1(required_capabilities=BASE))
    reader = SimpleNamespace(__version__=version, q121_boundary_descriptor=lambda: descriptor)
    with pytest.raises(ContractError, match="MISSING_NATIVE_CAPABILITY"):
        require_native_boundary(value.handshake, reader)


def test_exact_work_capability_reader_is_checked_without_an_execution_call():
    value = request(work=True)
    calls = []
    def descriptor():
        calls.append("descriptor")
        return asdict(value.handshake)
    reader = SimpleNamespace(q121_boundary_descriptor=descriptor,
        run_financial_account_v1=lambda *args: pytest.fail("cold contract must not execute finance"))
    assert require_native_boundary(value.handshake, reader) == value.handshake.fingerprint
    assert calls == ["descriptor"]


def test_missing_descriptor_and_unknown_work_revision_remain_fail_closed():
    with pytest.raises(ContractError, match="SCHEMA_HANDSHAKE_REQUIRED"):
        require_native_boundary(request(work=True).handshake, SimpleNamespace())
    with pytest.raises(ContractError, match="UNSUPPORTED_CAPABILITY"):
        FinancialExecutionRequestV1(financial=request().financial,
            handshake=BoundaryHandshakeV1(required_capabilities=(*BASE, "financial_actual_work_v2")))
