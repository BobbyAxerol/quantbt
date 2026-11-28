"""Maintenance authority binds before entering the native account owner."""
from dataclasses import asdict, replace
from types import SimpleNamespace
import sys

import pytest

from quantbt.contracts._shared import ContractError
from quantbt.core.carry import CarryBundle
from quantbt.core.financial_replay import FinancialInstrument, native_financial_module
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_maintenance import CAPABILITY, LATENCY_CAPABILITY, maintenance_check
from .test_live_order_risk_v2 import request


def check(identity=1, *, at=20, lots=2):
    return maintenance_check(event_id=identity, source_id=100+identity, source_sequence=0, at=at,
        account=0, symbol=0, order_id=identity, task_id=identity, command_id=identity,
        maximum_lots=lots, limit_ticks=80)


def root(*events):
    raw = request()
    orders = raw.order_bundle
    binding = replace(orders.instruments[0], kind="position", base=None, quote=None, instrument=0)
    return replace(raw, instruments=(FinancialInstrument(0,"1"),),
        order_bundle=replace(orders, instruments=(binding,)), carry_bundle=CarryBundle(events))


def test_sealed_capability_and_identical_retries():
    authored = check()
    value = FinancialExecutionRequestV1(financial=root(authored, authored, check(2,at=21)))
    assert CAPABILITY in value.handshake.required_capabilities
    assert "order_risk_observations_v2" in value.handshake.required_capabilities
    value.validate_components()


def test_conflicting_id_or_overlapping_risk_frontier_refuses():
    with pytest.raises(ValueError, match="risk-group frontiers"):
        FinancialExecutionRequestV1(financial=root(check(),check(2)))
    with pytest.raises(ValueError, match="conflicting maintenance"):
        FinancialExecutionRequestV1(financial=root(check(),check(lots=3)))


def test_causes_leave_space_for_the_two_native_setup_dependencies():
    authored = check()
    FinancialExecutionRequestV1(financial=root(replace(authored,causes=tuple(range(10,24)))))
    with pytest.raises(ValueError,match="causal source bound"):
        FinancialExecutionRequestV1(financial=root(replace(authored,causes=tuple(range(10,25)))))


@pytest.mark.parametrize("route", ["component","envelope"])
def test_old_provider_fails_before_financial_owner(route, monkeypatch):
    direct = root(check())
    envelope = FinancialExecutionRequestV1(financial=direct)
    caps = tuple(c for c in envelope.handshake.required_capabilities if c != CAPABILITY)
    calls = []
    old = SimpleNamespace(q121_boundary_descriptor=lambda: asdict(replace(envelope.handshake, required_capabilities=caps)),
        run_financial_account_v1=lambda *args: calls.append(args))
    monkeypatch.setitem(sys.modules,"_quantbt_native",old)
    with pytest.raises(ContractError,match=f"MISSING_NATIVE_CAPABILITY.*{CAPABILITY}"):
        native_financial_module(direct if route=="component" else envelope)
    assert calls == []


def test_configured_delay_requests_a_distinct_native_capability(monkeypatch):
    direct = root(check())
    orders = direct.order_bundle
    delayed = replace(direct, order_bundle=replace(orders,profile=replace(orders.profile,submit_latency_ns=2)))
    assert LATENCY_CAPABILITY not in FinancialExecutionRequestV1(financial=direct).handshake.required_capabilities
    envelope = FinancialExecutionRequestV1(financial=delayed)
    assert LATENCY_CAPABILITY in envelope.handshake.required_capabilities
    caps = tuple(c for c in envelope.handshake.required_capabilities if c != LATENCY_CAPABILITY)
    monkeypatch.setitem(sys.modules,"_quantbt_native",SimpleNamespace(
        q121_boundary_descriptor=lambda: asdict(replace(envelope.handshake,required_capabilities=caps))))
    with pytest.raises(ContractError,match=f"MISSING_NATIVE_CAPABILITY.*{LATENCY_CAPABILITY}"):
        native_financial_module(envelope)


@pytest.mark.parametrize("kind", ["recorded","premium","noncausal"])
def test_refuse_unqualified_producer_and_clocks(kind):
    row = check()
    base = root(row)
    if kind == "recorded":
        base = replace(base, admission="recorded_fact")
    elif kind == "premium":
        base = replace(base, instruments=(FinancialInstrument(0,"1",product="premium"),))
    else:
        base = root(replace(row, received_at=row.available_at+1))
    with pytest.raises(ValueError,match="maintenance"):
        FinancialExecutionRequestV1(financial=base)
