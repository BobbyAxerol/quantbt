"""Cold budget/handshake/report contracts, never native-account evidence."""
from copy import deepcopy
from dataclasses import asdict, replace, FrozenInstanceError
from types import SimpleNamespace
import json
import sys

import pytest

from quantbt.core import order_bar_controller as bar
from quantbt.core.order_bar_audit import BarControllerAuditBudgetV2, summary
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from tools.q121_runtime.controller_controls import build_request, request_sha256
from tools.q121_runtime.controller_output_golden import result as authored_result


def extended(rows=131_072):
    value = build_request("paid_open")
    events = tuple(replace(e, kind=bar.CONFIGURE_V2, payload=e.payload + (rows,))
                   if e.kind == bar.CONFIGURE else e for e in value.financial.carry_bundle.events)
    return FinancialExecutionRequestV1(financial=replace(value.financial,
        carry_bundle=replace(value.financial.carry_bundle, events=events)))


def test_v1_request_identity_payload_and_required_capabilities_do_not_change():
    value = build_request("paid_open")
    assert request_sha256(value) == "a6028ad332709bc8fa09a80eac646a32a9c86b0999f5f6876a69715b600f3378"
    assert bar.required_capabilities(value.financial) == (bar.CAPABILITY,)
    assert bar.AUDIT_CAPABILITY not in value.handshake.required_capabilities
    assert all(len(e.payload) == 6 for e in value.financial.carry_bundle.events if e.kind == bar.CONFIGURE)


@pytest.mark.parametrize("rows", [1, 16_384, 131_072, 200_000])
def test_v2_budget_is_explicit_frozen_and_requires_its_new_capability(rows):
    budget = BarControllerAuditBudgetV2(rows)
    with pytest.raises(FrozenInstanceError):
        budget.maximum_rows = 200_001
    request = extended(rows)
    assert bar.validate_request(request.financial)
    assert set(bar.required_capabilities(request.financial)) == {bar.CAPABILITY, bar.AUDIT_CAPABILITY}
    assert bar.AUDIT_CAPABILITY in request.handshake.required_capabilities
    config = next(e for e in request.financial.carry_bundle.events if e.kind == bar.CONFIGURE_V2)
    assert config.payload[-1] == rows


@pytest.mark.parametrize("rows", [0, -1, True, 1., "131072", 200_001, 2**63])
def test_invalid_budget_is_never_coerced_or_silently_capped(rows):
    with pytest.raises((ValueError, TypeError)):
        BarControllerAuditBudgetV2(rows)
    with pytest.raises((ValueError, TypeError)):
        extended(rows)


def test_configure_helper_keeps_v1_default_and_lowers_only_exact_v2_budget():
    identity = dict(event_id=101, source_id=991, source_sequence=101,
                    economic_at=5_000_000, available_at=5_000_000, received_at=5_000_000)
    values = dict(controller_id=1, budget_count=100*10**8, idbase=2_000_000, **identity)
    ordinary = bar.configure_event(**values)
    newer = bar.configure_event(**values, audit_budget=BarControllerAuditBudgetV2())
    assert ordinary.kind == bar.CONFIGURE and len(ordinary.payload) == 6
    assert newer.kind == bar.CONFIGURE_V2 and newer.payload[:-1] == ordinary.payload
    with pytest.raises(TypeError, match="exact"):
        bar.configure_event(**values, audit_budget=dict(maximum_rows=131_072))
    corrupted = BarControllerAuditBudgetV2()
    object.__setattr__(corrupted, "schema_version", 1)
    with pytest.raises(TypeError, match="exact"):
        bar.configure_event(**values, audit_budget=corrupted)


def test_old_wheel_descriptor_denies_v2_before_any_account_call(monkeypatch):
    from quantbt.core.financial_replay import native_financial_module
    from quantbt.contracts.compatibility import BoundaryHandshakeV1
    value = extended()
    old = BoundaryHandshakeV1(required_capabilities=tuple(
        cap for cap in value.handshake.required_capabilities if cap != bar.AUDIT_CAPABILITY))
    calls = []
    fake = SimpleNamespace(q121_boundary_descriptor=lambda:asdict(old),
        run_financial_account_v1=lambda *a:calls.append(a))
    monkeypatch.setitem(sys.modules, "_quantbt_native", fake)
    with pytest.raises(ValueError, match="MISSING_NATIVE_CAPABILITY"):
        native_financial_module(value)
    assert calls == []


def snapshot():
    value = deepcopy(authored_result("paid_open").native.bar_controller)
    value.update(schema_version=2, audit_budget=dict(schema_version=2, maximum_rows=131_072))
    return value


def test_v2_summary_is_explicit_bounded_and_leaves_complete_native_audit_intact():
    value = snapshot()
    value["audit"] *= 10_000
    before = deepcopy(value)
    reported = summary(value)
    assert reported["view_schema"] == "quantbt.controller.summary.v2"
    assert reported["audit"]["rows"] == 30_000
    assert reported["audit"]["archive_reference_status"] == "NOT_SUPPLIED"
    assert reported["audit"]["source"] == "result.native.bar_controller.audit"
    assert len(json.dumps(reported)) < 4096
    assert value == before and len(value["audit"]) == 30_000
    linked = summary(value, archive=dict(manifest_sha256="a"*64))
    assert linked["audit"]["archive_reference_status"] == "CALLER_BOUND_NOT_VALIDATED_BY_SUMMARY"


def test_v2_omitted_retention_is_not_described_as_full_audit():
    value = snapshot()
    value.update(audit=[], audit_detail_status="OMITTED_BY_RETENTION", audit_dropped=3)
    reported = summary(value)
    assert reported["audit"]["detail_status"] == "OMITTED_BY_RETENTION"
    assert reported["audit_dropped"] == 3 and reported["audit"]["rows"] == 0


@pytest.mark.parametrize("changes", [dict(schema_version=True), dict(audit_dropped=1),
    dict(audit_budget=dict(schema_version=1, maximum_rows=131_072)), dict(audit=None)])
def test_bad_v2_summary_never_suppresses_audit_loss(changes):
    value = snapshot()
    value.update(changes)
    with pytest.raises(ValueError):
        summary(value)


def test_public_result_v1_view_stays_full_and_v2_view_is_explicitly_summarized():
    original = authored_result("paid_open")
    v1 = original.summary()["bar_controller"]
    assert type(v1["audit"]) is list and v1["schema_version"] == 1
    original.native.bar_controller = snapshot()
    v2 = replace(original, metadata=dict(original.metadata, bar_controller_schema=2)).summary()["bar_controller"]
    assert v2["schema_version"] == 2 and type(v2["audit"]) is dict
    assert original.native.bar_controller["audit"] == v1["audit"]
