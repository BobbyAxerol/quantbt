"""Pure feature-root and getter-only forwarding witnesses; no native execution.

The source harness supplies no-runtime quantbt package namespaces. These tests
never load a native module, create an account or synthesize an audit capture.
"""
import builtins
from copy import deepcopy
from dataclasses import asdict, fields, replace
import inspect
import pickle
from types import SimpleNamespace

import pytest

from quantbt.backends import financial_replay_adapter as adapter
from quantbt.contracts._shared import ContractError
from quantbt.contracts.compatibility import BoundaryHandshakeV1
from quantbt.core import financial_transport as transport
from quantbt.core import fx_invalidation as fx
from quantbt.core import order_bar_controller as controller
from quantbt.core import order_close_all as close_all
from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_audit import (
    CAPABILITY as AUDIT_CAPABILITY, FinancialAuditPlanV1, FinancialAuditedReplayRequestV2,
)
from quantbt.core.financial_replay import FinancialCurrency, FinancialPrice, FinancialReplayRequest
from quantbt.core.financial_replay import native_financial_module
from quantbt.core.product_lifecycle import ProductBundle
from tests.q12116.test_account_close_all_contract import request as close_all_request
from tests.q12116.test_ta_controller_contract import request as controller_request


FEATURES = ("none", "fx", "controller", "controller_audit", "controller_fx",
            "controller_audit_fx", "close_all")
ROOT_FEATURES = ("fx", "controller", "close_all")
LEGACY_FIELDS = (
    "accounts", "currencies", "operations", "as_of", "reporting_currency", "fx",
    "instruments", "opening_balances", "opening_positions", "opening_reservations",
    "opening_transfer_claims", "marks", "haircuts", "locked_collateral",
    "profile_revision", "admission", "retention", "maximum_operations", "carry_bundle",
    "product_bundle", "risk_request", "order_bundle", "observation_plan", "schema_version",
)
PLAN_FIELDS = (
    "opening_at", "maximum_operations", "maximum_cash_postings", "maximum_position_postings",
    "maximum_state_cells", "maximum_auxiliary_rows", "page_rows", "maximum_page_cells",
    "schema_version",
)
RESULT_FIELDS = ("native", "metadata", "observation_history")


class Integer(int):
    pass


class Text(str):
    pass


def test_old_native_result_cannot_be_presented_as_a_complete_empty_audit():
    value = adapter.NativeFinancialReplayResult(native=SimpleNamespace(), metadata={})
    with pytest.raises(RuntimeError, match="native wheel lacks financial_outcome_audit_v1"):
        value.financial_audit_metadata()
    with pytest.raises(RuntimeError, match="native wheel lacks financial_outcome_audit_v1"):
        value.financial_audit_page("account.operations", 0)


@pytest.mark.parametrize("audit_plan", [None, "unknown", object()])
def test_reserved_audit_field_on_legacy_subclass_never_reaches_old_native(audit_plan):
    class Legacy(FinancialReplayRequest):
        pass
    value = Legacy(accounts=(0,), currencies=(FinancialCurrency("0.01"),),
        operations=(), as_of=10, reporting_currency=0, fx=(FinancialPrice(1.0, 0, 0),))
    object.__setattr__(value, "audit_plan", audit_plan)
    with pytest.raises(TypeError, match="reserved audit_plan"):
        native_financial_module(value)


@pytest.fixture(autouse=True)
def no_native_or_replay(monkeypatch):
    original = builtins.__import__

    def guarded(name, *args, **kwargs):
        if name.split(".")[0] in {"_quantbt_native", "quantbt_native", "numba", "optuna"}:
            pytest.fail("source-only test attempted native/JIT import: " + name)
        return original(name, *args, **kwargs)

    def forbidden(*args, **kwargs):
        pytest.fail("getter-only adaptation must not execute financial replay")

    monkeypatch.setattr(builtins, "__import__", guarded)
    monkeypatch.setattr(adapter, "run_financial_replay", forbidden)


def plan(**changes):
    return FinancialAuditPlanV1(**(dict(opening_at=0, maximum_operations=100,
        maximum_cash_postings=200, maximum_position_postings=300,
        maximum_state_cells=400, maximum_auxiliary_rows=500) | changes))


def feature_request(feature="none", *, audited=True):
    if feature.startswith("controller"):
        value = controller_request()
        if "audit" in feature:
            events = tuple(replace(event, kind=controller.CONFIGURE_V2,
                payload=event.payload + (100,)) if event.kind == controller.CONFIGURE else event
                for event in value.carry_bundle.events)
            value = replace(value, carry_bundle=replace(value.carry_bundle, events=events))
    elif feature == "close_all":
        value = close_all_request()
    else:
        value = FinancialReplayRequest(accounts=(0,), currencies=(FinancialCurrency("0.01"),) * 2,
            operations=(), as_of=10, reporting_currency=0, fx=(FinancialPrice(1.0, 0, 0),) * 2)
    if "fx" in feature:
        asset = 1 if value.reporting_currency == 0 else 0
        invalidation = CarryEvent(901, "fx_invalidate", (asset, 1), 1, 1, 992, 901,
            received_at=1)
        events = () if value.carry_bundle is None else value.carry_bundle.events
        value = replace(value, carry_bundle=CarryBundle((invalidation, *events)))
    if not audited:
        return value
    return FinancialAuditedReplayRequestV2.from_financial(replace(value, retention="audit"),
        audit_plan=plan())


def check_feature(feature, value):
    if feature == "fx":
        return fx.validate_fx_invalidation(value)
    if feature == "close_all":
        return close_all.required_capabilities(value)
    return controller.required_capabilities(value)


def wire(value, route):
    envelope = transport.FinancialExecutionRequestV1(financial=value)
    if route == "envelope":
        return envelope
    return dict(schema_version=1, financial=value, handshake=asdict(envelope.handshake))


@pytest.mark.parametrize("feature", FEATURES)
@pytest.mark.parametrize("audited", [False, True])
@pytest.mark.parametrize("route", ["envelope", "mapping"])
def test_feature_combinations_keep_exact_roots_and_components(feature, audited, route):
    value = feature_request(feature, audited=audited)
    original = tuple(getattr(value, item.name) for item in fields(value))
    wrapped = wire(value, route)
    restored = transport.financial_component(wrapped)
    assert restored is value
    envelope = (wrapped if route == "envelope"
                else transport.FinancialExecutionRequestV1.from_mapping(wrapped))
    envelope.validate_components()
    assert envelope.schema_version == 1
    assert type(value) is (FinancialAuditedReplayRequestV2 if audited else FinancialReplayRequest)
    assert value.schema_version == (2 if audited else 1)
    assert all(getattr(value, item.name) is expected for item, expected in zip(fields(value), original))
    caps = set(envelope.handshake.required_capabilities)
    assert (AUDIT_CAPABILITY in caps) is audited
    assert (fx.CAPABILITY in caps) is ("fx" in feature)
    assert (controller.CAPABILITY in caps) is feature.startswith("controller")
    assert (controller.AUDIT_CAPABILITY in caps) is ("controller_audit" in feature)
    assert (close_all.CAPABILITY in caps) is (feature == "close_all")


@pytest.mark.parametrize("feature", FEATURES)
def test_audit_only_adds_its_requirement_and_preserves_existing_feature_caps(feature):
    old = feature_request(feature, audited=False)
    new = FinancialAuditedReplayRequestV2.from_financial(replace(old, retention="audit"),
        audit_plan=plan())
    old_caps = set(transport.FinancialExecutionRequestV1(financial=old).handshake.required_capabilities)
    new_caps = set(transport.FinancialExecutionRequestV1(financial=new).handshake.required_capabilities)
    assert new_caps == old_caps | {AUDIT_CAPABILITY}
    for item in fields(old):
        if item.init and item.name != "retention":
            assert getattr(new, item.name) is getattr(old, item.name)


@pytest.mark.parametrize("feature", FEATURES)
def test_each_required_capability_remains_mandatory_after_audited_integration(feature):
    value = feature_request(feature)
    caps = transport.FinancialExecutionRequestV1(financial=value).handshake.required_capabilities
    for missing in caps:
        handshake = BoundaryHandshakeV1(required_capabilities=tuple(cap for cap in caps if cap != missing))
        with pytest.raises(ContractError, match="MISSING_REQUIRED_CAPABILITY") as caught:
            transport.FinancialExecutionRequestV1(financial=value, handshake=handshake)
        assert missing in str(caught.value)


@pytest.mark.parametrize("feature", ROOT_FEATURES)
@pytest.mark.parametrize("audited", [False, True])
@pytest.mark.parametrize("version", [True, False, 0, 3, "1", 1.0, None, "opposite"])
def test_feature_bearing_roots_reject_wrong_or_inexact_schema(feature, audited, version):
    value = feature_request(feature, audited=audited)
    object.__setattr__(value, "schema_version", (1 if audited else 2) if version == "opposite" else version)
    with pytest.raises(ContractError, match="SCHEMA_VERSION_MISMATCH"):
        check_feature(feature, value)


@pytest.mark.parametrize("feature", ROOT_FEATURES)
@pytest.mark.parametrize("audited", [False, True])
def test_feature_bearing_subclasses_and_hidden_fields_are_not_supported_roots(feature, audited):
    value = feature_request(feature, audited=audited)

    class Foreign(type(value)):
        pass

    forged = object.__new__(Foreign)
    for item in fields(value):
        object.__setattr__(forged, item.name, getattr(value, item.name))
    forged.__dict__["hidden_audit"] = object()
    with pytest.raises(ContractError, match="expected exact"):
        check_feature(feature, forged)
    with pytest.raises(ContractError, match="expected exact"):
        transport._financial_root(SimpleNamespace(**{item.name: getattr(value, item.name)
            for item in fields(value)}))
    assert not hasattr(value, "__dict__")
    with pytest.raises(AttributeError):
        object.__setattr__(value, "hidden_audit", object())


def test_shared_root_check_is_narrow_not_a_copy_or_an_eager_component_walk(monkeypatch):
    value = feature_request("controller_fx")
    legacy = feature_request("controller_fx", audited=False)

    def forbidden(*args, **kwargs):
        pytest.fail("root validation cannot copy, downcast or walk component contents")

    monkeypatch.setattr(transport, "_validate_tree", forbidden)
    monkeypatch.setattr(FinancialReplayRequest, "__init__", forbidden)
    transport._financial_root(value)
    transport._financial_root(legacy)
    assert value.schema_version == 2 and value.audit_plan.page_rows == 64
    assert legacy.schema_version == 1 and not hasattr(legacy, "audit_plan")


@pytest.mark.parametrize("feature", FEATURES)
@pytest.mark.parametrize("route", ["envelope", "mapping"])
@pytest.mark.parametrize("target,name,bad", [
    ("request", "retention", "score"), ("request", "audit_plan", None),
    ("request", "as_of", True), ("request", "operations", []),
    ("plan", "schema_version", True), ("plan", "opening_at", 1 << 63),
    ("plan", "maximum_operations", 0), ("plan", "maximum_cash_postings", False),
    ("plan", "maximum_position_postings", 1.0), ("plan", "maximum_state_cells", -1),
    ("plan", "maximum_auxiliary_rows", 0), ("plan", "page_rows", 65),
    ("plan", "maximum_page_cells", 4097),
])
def test_audited_feature_ingress_rechecks_tampering(feature, route, target, name, bad):
    value = feature_request(feature)
    wrapped = wire(value, route)
    object.__setattr__(value if target == "request" else value.audit_plan, name, bad)
    with pytest.raises((ContractError, TypeError, ValueError)):
        transport.financial_component(wrapped)


@pytest.mark.parametrize("feature", ROOT_FEATURES)
@pytest.mark.parametrize("route", ["envelope", "mapping"])
def test_post_construction_capability_stripping_is_not_silent_fallback(feature, route):
    value = feature_request(feature)
    wrapped = wire(value, route)
    if route == "envelope":
        caps = wrapped.handshake.required_capabilities
        object.__setattr__(wrapped.handshake, "required_capabilities",
            tuple(cap for cap in caps if cap != AUDIT_CAPABILITY))
    else:
        caps = wrapped["handshake"]["required_capabilities"]
        wrapped["handshake"]["required_capabilities"] = tuple(cap for cap in caps if cap != AUDIT_CAPABILITY)
    with pytest.raises(ContractError, match="MISSING_REQUIRED_CAPABILITY.*financial_outcome_audit_v1"):
        transport.financial_component(wrapped)


@pytest.mark.parametrize("audited", [False, True])
@pytest.mark.parametrize("name,bad", [
    ("payload", (0, 1)), ("payload", (1, 0)), ("payload", (1, 6)),
    ("payload", (2, 1)), ("payload", (True, 1)), ("payload", (1, 1, 0)),
    ("payload", [1, 1]), ("rate", "0.0"), ("reference", "1"), ("law", "nominal_apr"),
    ("fees", ((0, 1, 1),)), ("kind", Text("fx_invalidate")),
])
def test_fx_financial_and_exact_payload_guards_are_preserved(audited, name, bad):
    value = feature_request("fx", audited=audited)
    object.__setattr__(value.carry_bundle.events[0], name, bad)
    with pytest.raises(ContractError):
        fx.validate_fx_invalidation(value)


@pytest.mark.parametrize("audited", [False, True])
@pytest.mark.parametrize("target,name,bad", [
    ("request", "reporting_currency", True), ("request", "reporting_currency", 2),
    ("request", "currencies", []), ("carry", "events", []), ("carry", "schema_version", 2),
])
def test_fx_currency_and_immutable_bundle_checks_remain(audited, target, name, bad):
    value = feature_request("fx", audited=audited)
    if target == "carry" and name == "events":
        bad = list(value.carry_bundle.events)
    object.__setattr__(value if target == "request" else value.carry_bundle, name, bad)
    with pytest.raises(ContractError):
        fx.validate_fx_invalidation(value)


@pytest.mark.parametrize("audited", [False, True])
@pytest.mark.parametrize("target,name,bad", [
    ("request", "admission", "recorded_fact"), ("request", "accounts", (1,)),
    ("request", "as_of", 0), ("request", "product_bundle", ProductBundle(())),
    ("request", "opening_positions", ((0, 1, 1, 2000.0, 0),)),
    ("request", "opening_balances", ((0, 2, (100, 0, 0, 1, 0, 0, 0)),)),
    ("currency", "quantum", "0.01"), ("currency", "principal_limit", 1),
    ("instrument", "settlement", 0), ("instrument", "quantity_quantum", "0.01"),
    ("instrument", "multiplier", "2"), ("instrument", "product", "inverse"),
    ("instrument", "price_domain", "signed"), ("binding", "symbol", 3),
    ("binding", "price_quantum", "0.001"), ("profile", "submit_latency_ns", 1),
    ("profile", "cancel_latency_ns", 1), ("profile", "amend_latency_ns", 1),
    ("profile", "feedback_latency_ns", 1), ("orders", "recorded_reports", (object(),)),
    ("orders", "liquidity_bundle", object()), ("orders", "algorithm_bundle", object()),
    ("orders", "package_bundle", object()), ("orders", "business_response_plan", object()),
    ("orders", "initial_risk", None), ("orders", "risk_observation_plan", None),
    ("carry", "schema_version", True), ("carry", "maximum_events", 1),
])
def test_controller_financial_and_incompatibility_guards_remain(audited, target, name, bad):
    value = feature_request("controller", audited=audited)
    targets = dict(request=value, currency=value.currencies[2], instrument=value.instruments[1],
        binding=value.order_bundle.instruments[0], profile=value.order_bundle.profile,
        orders=value.order_bundle, carry=value.carry_bundle)
    object.__setattr__(targets[target], name, bad)
    with pytest.raises((ValueError, TypeError)):
        controller.validate_request(value)


@pytest.mark.parametrize("audited", [False, True])
@pytest.mark.parametrize("target,name,bad", [
    ("request", "admission", "recorded_fact"), ("request", "accounts", (1,)),
    ("request", "as_of", 1), ("request", "carry_bundle", CarryBundle(())),
    ("request", "product_bundle", ProductBundle(())), ("request", "operations", (object(),)),
    ("instrument", "product", "inverse"), ("instrument", "price_domain", "signed"),
    ("instrument", "quantity_quantum", "0.1"), ("orders", "recorded_reports", (object(),)),
    ("orders", "package_bundle", object()), ("orders", "business_response_plan", object()),
    ("orders", "definition_events", (object(),)), ("orders", "fee_profiles", (object(),)),
    ("mandate", "whole_position_authorized", False), ("mandate", "account", 1),
])
def test_close_all_financial_mandate_and_incompatibility_guards_remain(audited, target, name, bad):
    value = feature_request("close_all", audited=audited)
    targets = dict(request=value, instrument=value.instruments[0], orders=value.order_bundle,
        mandate=value.order_bundle.algorithm_bundle.close_all_tasks[0].mandate)
    object.__setattr__(targets[target], name, bad)
    with pytest.raises((ValueError, TypeError, NotImplementedError)):
        close_all.required_capabilities(value)


@pytest.mark.parametrize("audited", [False, True])
def test_close_all_still_cannot_mix_with_controller_or_fx_mutation(audited):
    close = feature_request("close_all", audited=audited)
    for feature in ("fx", "controller", "controller_fx"):
        other = feature_request(feature, audited=audited)
        object.__setattr__(close, "carry_bundle", other.carry_bundle)
        with pytest.raises(NotImplementedError, match="external carry/product"):
            close_all.required_capabilities(close)
    controlled = feature_request("controller", audited=audited)
    object.__setattr__(controlled.order_bundle, "algorithm_bundle", close.order_bundle.algorithm_bundle)
    with pytest.raises(ValueError, match="^order-risk observations v1 require ordinary modeled orders$"):
        controller.validate_request(controlled)


def test_non_feature_legacy_discovery_does_not_gain_strict_root_validation():
    for value in (object(), SimpleNamespace(carry_bundle=None, order_bundle=None, schema_version=True),
                  SimpleNamespace(carry_bundle=CarryBundle(()), order_bundle=None)):
        assert fx.validate_fx_invalidation(value) is False
        assert controller.required_capabilities(value) == ()
        assert close_all.required_capabilities(value) == ()
    value = feature_request(audited=False)
    object.__setattr__(value, "schema_version", True)
    assert transport.financial_component(value) is value


@pytest.mark.parametrize("feature", FEATURES)
@pytest.mark.parametrize("audited", [False, True])
@pytest.mark.parametrize("protocol", [0, pickle.HIGHEST_PROTOCOL])
def test_feature_roundtrips_keep_legacy_fields_defaults_and_separate_v2(feature, audited, protocol):
    value = feature_request(feature, audited=audited)
    expected_fields = (*LEGACY_FIELDS, "audit_plan") if audited else LEGACY_FIELDS
    assert tuple(item.name for item in fields(value)) == expected_fields
    assert tuple(asdict(value)) == expected_fields
    restored = pickle.loads(pickle.dumps(value, protocol=protocol))
    assert type(restored) is type(value) and restored == value
    assert restored.__getstate__() == value.__getstate__()
    transport.FinancialExecutionRequestV1(financial=restored).validate_components()
    if not audited:
        assert restored.retention == "score" and not hasattr(restored, "audit_plan")
    assert tuple(item.name for item in fields(FinancialAuditPlanV1)) == PLAN_FIELDS
    assert FinancialReplayRequest.__slots__ == LEGACY_FIELDS
    assert plan().page_rows == 64 and plan().maximum_page_cells == 4096


def audit_metadata(**changes):
    return dict(schema_version=1, owner_id=2**64 - 1, account_generation=7,
        carry_generation=11, observed_cutoff=10, complete=False,
        groups={"account": {"status": "COMPLETE"}, "carry": {"status": "FAILED", "reason": "budget"}},
        page_limits={"page_rows": 7, "maximum_page_cells": 137}) | changes


class GetterOnlyOwner:
    nav = 17.25
    collateral_adjusted_value = 16.5
    status = "PARTIAL"
    lifecycle_status = "NONE"
    carry_visited = 3
    carry_shortfalls = 1
    carry_rejected = 0
    carry_outstanding = ("claim",)

    def __init__(self, metadata, page=None):
        self.metadata_value = metadata
        self.page_value = page if page is not None else dict(section="operations", start=0,
            next_start=1, section_complete=False, owner_id=2**64 - 1,
            account_generation=7, carry_generation=11, observed_cutoff=10,
            rows=[{"operation_id": 2**53 + 1, "price": "123.000000000000000001",
                   "parent": None, "resources": [{"count": 2**63 + 1}]}])
        self.calls = []
        self.returned_metadata = []
        self.returned_pages = []
        self.metadata_error = None
        self.page_error = None

    def financial_audit_metadata_v1(self):
        self.calls.append(("metadata",))
        if self.metadata_error is not None:
            raise self.metadata_error
        result = deepcopy(self.metadata_value)
        self.returned_metadata.append(result)
        return result

    def financial_audit_page_v1(self, section, start, limit, maximum_cells):
        self.calls.append(("page", section, start, limit, maximum_cells))
        if self.page_error is not None:
            raise self.page_error
        result = deepcopy(self.page_value)
        self.returned_pages.append(result)
        return result

    def __deepcopy__(self, memo):
        return self


def result(metadata=None, *, requested=True, page=None):
    owner = GetterOnlyOwner(audit_metadata() if requested else None, page)
    return adapter.NativeFinancialReplayResult(owner, {} if metadata is None else metadata), owner


def test_public_audit_surface_is_explicit_methods_not_fields_or_properties():
    assert tuple(item.name for item in fields(adapter.NativeFinancialReplayResult)) == RESULT_FIELDS
    assert adapter.NativeFinancialReplayResult.__slots__ == RESULT_FIELDS
    for name in ("financial_audit_metadata", "financial_audit_page"):
        assert inspect.isfunction(inspect.getattr_static(adapter.NativeFinancialReplayResult, name))
    parameters = inspect.signature(adapter.NativeFinancialReplayResult.financial_audit_page).parameters
    assert tuple(parameters) == ("self", "section", "start", "limit", "maximum_cells")
    assert parameters["limit"].default is None and parameters["maximum_cells"].default is None


@pytest.mark.parametrize("requested", [False, True])
def test_result_construction_summary_metadata_and_asdict_do_not_read_audit(requested):
    public_metadata = {"legacy": "unchanged"}
    value, owner = result(public_metadata, requested=requested)
    assert value.native is owner and value.metadata is public_metadata
    assert value.observation_history is None and value.nav == 17.25
    assert value.summary() == dict(financial_contract="native_currency_v1", nav=17.25,
        collateral_adjusted_value=16.5, financial_status="PARTIAL", lifecycle_status="NONE",
        carry_events=3, carry_shortfalls=1, carry_rejected=0, outstanding=["claim"],
        performance_status="UNAVAILABLE_WITHOUT_CANONICAL_ACCOUNT_RETURN_PANEL")
    assert asdict(value) == dict(native=owner, metadata={"legacy": "unchanged"}, observation_history=None)
    assert owner.calls == [] and public_metadata == {"legacy": "unchanged"}


@pytest.mark.parametrize("audited", [False, True])
def test_cold_adapter_preserves_raw_owner_without_eager_capture_or_new_metadata(audited):
    request = feature_request(audited=audited)
    owner = GetterOnlyOwner(audit_metadata() if audited else None)
    value = adapter.adapt_native_financial_result(request, owner)
    assert value.native is owner and value.observation_history is None
    assert value.metadata["retention"] == ("audit" if audited else "score")
    assert not any("audit" in key for key in value.metadata)
    assert owner.calls == []


@pytest.mark.parametrize("protocol", [0, pickle.HIGHEST_PROTOCOL])
def test_result_pickle_keeps_three_legacy_fields_without_getter_calls(protocol):
    value, owner = result()
    restored = pickle.loads(pickle.dumps(value, protocol=protocol))
    assert tuple(item.name for item in fields(restored)) == RESULT_FIELDS
    assert restored.__getstate__()[1:] == [{}, None]
    assert restored.native.calls == owner.calls == []


def test_metadata_forwarding_preserves_all_native_fields_and_detached_state():
    value, owner = result()
    first = value.financial_audit_metadata()
    assert first is owner.returned_metadata[-1]
    assert first == owner.metadata_value
    assert type(first["owner_id"]) is int and first["owner_id"] == 2**64 - 1
    first["groups"]["carry"]["status"] = "COMPLETE"
    first["page_limits"]["page_rows"] = 999
    second = value.financial_audit_metadata()
    assert second == owner.metadata_value and second is not first
    assert value.metadata == {} and owner.calls == [("metadata",), ("metadata",)]


def test_forwarding_preserves_existing_metadata_and_observation_owner_identity():
    owner = GetterOnlyOwner(audit_metadata())
    metadata = {"financial_observation_schema": 1, "unrelated": {"retained": True}}
    history = object()
    value = adapter.NativeFinancialReplayResult(owner, metadata, history)
    value.financial_audit_metadata()
    value.financial_audit_page("operations", 0)
    assert value.native is owner and value.metadata is metadata and value.observation_history is history
    assert metadata == {"financial_observation_schema": 1, "unrelated": {"retained": True}}


@pytest.mark.parametrize("limit,cells,expected", [
    (None, None, (7, 137)), (3, None, (3, 137)), (None, 29, (7, 29)), (1, 1, (1, 1)),
    (7, 137, (7, 137)),
])
def test_page_defaults_come_from_current_native_metadata_without_clipping(limit, cells, expected):
    value, owner = result()
    page = value.financial_audit_page("operations", 0, limit, cells)
    assert owner.calls == [("metadata",), ("page", "operations", 0, *expected)]
    assert page is owner.returned_pages[-1] and page == owner.page_value
    assert page["rows"][0]["operation_id"] == 2**53 + 1
    assert type(page["rows"][0]["operation_id"]) is int
    assert page["rows"][0]["price"] == "123.000000000000000001"
    assert page["rows"][0]["resources"][0]["count"] == 2**63 + 1
    assert (page["account_generation"], page["carry_generation"]) == (7, 11)
    assert value.native is owner and value.metadata == {}


def test_pages_are_not_cached_and_caller_mutation_cannot_affect_next_read():
    value, owner = result()
    first = value.financial_audit_page("operations", 0)
    first["rows"][0]["resources"][0]["count"] = 0
    owner.metadata_value["page_limits"] = {"page_rows": 2, "maximum_page_cells": 80}
    second = value.financial_audit_page("operations", 0)
    assert second == owner.page_value and second is not first
    assert owner.calls[-2:] == [("metadata",), ("page", "operations", 0, 2, 80)]


def test_not_requested_metadata_is_none_and_page_is_a_clear_error():
    value, owner = result(requested=False)
    assert value.financial_audit_metadata() is None
    with pytest.raises(RuntimeError, match="financial audit was not requested"):
        value.financial_audit_page("operations", 0)
    assert owner.calls == [("metadata",), ("metadata",)]
    assert value.native is owner


@pytest.mark.parametrize("name,bad", [
    ("section", Text("operations")), ("section", b"operations"), ("section", None),
    ("section", 1), ("start", True), ("start", False), ("start", 0.0),
    ("start", "0"), ("start", None), ("start", Integer(0)),
    ("limit", True), ("limit", 1.0), ("limit", "1"), ("limit", Integer(1)),
    ("maximum_cells", False), ("maximum_cells", 1.0), ("maximum_cells", "1"),
    ("maximum_cells", Integer(1)),
])
def test_page_arguments_require_exact_python_scalar_types_before_getters(name, bad):
    value, owner = result()
    arguments = dict(section="operations", start=0, limit=None, maximum_cells=None)
    arguments[name] = bad
    with pytest.raises(TypeError, match=name):
        value.financial_audit_page(**arguments)
    assert owner.calls == []


@pytest.mark.parametrize("name,bad", [("start", -1), ("limit", 0), ("limit", -1),
    ("maximum_cells", 0), ("maximum_cells", -1)])
def test_negative_cursor_and_nonpositive_limits_fail_before_getters(name, bad):
    value, owner = result()
    arguments = dict(section="operations", start=0, limit=None, maximum_cells=None)
    arguments[name] = bad
    with pytest.raises(ValueError, match=name):
        value.financial_audit_page(**arguments)
    assert owner.calls == []


@pytest.mark.parametrize("name,bad", [("limit", 8), ("limit", 65), ("limit", 2**100),
    ("maximum_cells", 138), ("maximum_cells", 4097), ("maximum_cells", 2**100)])
def test_positive_limits_must_fit_the_configured_plan_not_only_global_caps(name, bad):
    value, owner = result()
    with pytest.raises(ValueError, match=name):
        value.financial_audit_page("operations", 0, **{name: bad})
    assert owner.calls == [("metadata",)]


@pytest.mark.parametrize("limits", [None, {}, [], {"page_rows": True, "maximum_page_cells": 137},
    {"page_rows": 0, "maximum_page_cells": 137}, {"page_rows": 65, "maximum_page_cells": 137},
    {"page_rows": 7, "maximum_page_cells": Integer(137)},
    {"page_rows": 7, "maximum_page_cells": 0}, {"page_rows": 7, "maximum_page_cells": 4097}])
def test_invalid_native_page_limits_do_not_become_complete_empty_pages(limits):
    value, owner = result()
    owner.metadata_value["page_limits"] = limits
    with pytest.raises(RuntimeError, match="invalid page_limits"):
        value.financial_audit_page("operations", 0)
    assert owner.calls == [("metadata",)] and value.native is owner


@pytest.mark.parametrize("source", ["metadata", "page"])
def test_original_native_getter_exception_and_raw_owner_are_preserved(source):
    value, owner = result()
    error = RuntimeError("required capture failed; committed prefix retained")
    error.financial_result = owner
    setattr(owner, source + "_error", error)
    with pytest.raises(RuntimeError) as caught:
        value.financial_audit_page("operations", 0)
    assert caught.value is error and caught.value.financial_result is owner
    assert value.native is owner and value.nav == 17.25
    assert value.summary()["financial_status"] == "PARTIAL"
    assert len(owner.calls) == (1 if source == "metadata" else 2)


def test_direct_metadata_failure_is_not_suppressed_or_replaced_by_none():
    value, owner = result()
    error = ValueError("metadata unavailable")
    owner.metadata_error = error
    with pytest.raises(ValueError) as caught:
        value.financial_audit_metadata()
    assert caught.value is error and value.native is owner


@pytest.mark.parametrize("section,start,error", [
    ("unknown", 0, ValueError("unknown section")), ("", 0, ValueError("empty section")),
    ("operations", 99, ValueError("cursor outside captured rows")),
    ("operations", 2**100, OverflowError("native cursor overflow")),
    ("carry", 0, RuntimeError("carry capture failed")),
])
def test_native_section_cursor_overflow_and_group_errors_pass_through(section, start, error):
    value, owner = result()
    owner.page_error = error
    with pytest.raises(type(error)) as caught:
        value.financial_audit_page(section, start)
    assert caught.value is error
    assert owner.calls == [("metadata",), ("page", section, start, 7, 137)]
    assert value.native is owner


def test_independently_available_account_facts_survive_failed_auxiliary_group():
    value, owner = result()
    owner.page_value["section"] = "account"
    metadata = value.financial_audit_metadata()
    assert metadata["groups"]["carry"] == {"status": "FAILED", "reason": "budget"}
    page = value.financial_audit_page("account", 0)
    assert page == owner.page_value and page["section_complete"] is False
    assert value.summary()["financial_status"] == "PARTIAL"
    assert value.metadata == {} and value.native is owner


def test_explicit_empty_native_page_is_distinct_from_not_requested():
    empty = dict(section="fees", start=0, next_start=None, section_complete=True, rows=[])
    value, owner = result(page=empty)
    assert value.financial_audit_page("fees", 0) == empty
    assert owner.calls == [("metadata",), ("page", "fees", 0, 7, 137)]


def test_missing_native_audit_method_fails_explicitly_without_an_empty_substitute():
    owner = SimpleNamespace(nav=17.25)
    value = adapter.NativeFinancialReplayResult(owner, {})
    with pytest.raises(RuntimeError, match="native wheel lacks financial_outcome_audit_v1"):
        value.financial_audit_metadata()
    with pytest.raises(RuntimeError, match="native wheel lacks financial_outcome_audit_v1"):
        value.financial_audit_page("operations", 0)
    assert value.native is owner and value.nav == 17.25
