"""Pure provenance witnesses with synthetic headers, NOT actual account proof.

The sealed source harness supplies cold package namespaces, including
optimization, without eager SDK/Optuna initialization. Every execution delegate
below is mocked; no native module, account, session, JIT or build is used.
"""

import builtins
from contextlib import nullcontext
from copy import copy, deepcopy
from dataclasses import FrozenInstanceError, asdict, fields
import hashlib
import inspect
import json
import pickle
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from quantbt.backends import financial_order_adapter as orders
from quantbt.backends import financial_replay_adapter as replay
from quantbt.contracts._shared import ContractError
from quantbt.contracts.compatibility import BoundaryHandshakeV1
from quantbt.core import financial_execution_binding as binding
from quantbt.core import financial_replay as financial
from quantbt.core import financial_transport as transport
from quantbt.core.financial_audit import (
    FinancialAuditPlanV1,
    FinancialAuditedReplayRequestV2,
)
from quantbt.core.order_execution import (
    OrderExecutionBundle,
    OrderExecutionInstrument,
    OrderExecutionProfile,
)
from quantbt.core.outcome_source import OutcomeInvalid, OutcomeUnavailable


SCHEMA = "quantbt.financial.execution_binding.v1"
BOUND = "BOUND_ACTUAL_EXECUTION_NOT_OUTCOME_POPULATION"
FREE = "UNAVAILABLE_FREE_ADAPTATION_NOT_EXECUTION_BOUND"
RESERVED = (
    "financial_execution_binding_v1",
    "financial_execution_binding_status",
    "financial_execution_binding_reason",
    "financial_execution_binding_v2",
)
ACCOUNT = (
    "account.operations",
    "account.fees",
    "account.resources",
    "account.plan_accounts",
    "account.plan_currencies",
    "account.plan_instruments",
    "account.opening_balances",
    "account.terminal_balances",
    "account.opening_positions",
    "account.terminal_positions",
    "account.opening_reservations",
    "account.terminal_reservations",
    "account.opening_reservation_resources",
    "account.terminal_reservation_resources",
    "account.opening_transfer_claims",
    "account.terminal_transfer_claims",
    "account.cash_postings",
    "account.position_postings",
    "account.capital_flows",
    "account.discrepancies",
)
I64_MIN, I64_MAX, U64_MAX = -(1 << 63), (1 << 63) - 1, (1 << 64) - 1


class Integer(int):
    pass


class Text(str):
    pass


def encode(value):
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode("ascii")


def digest(value):
    return hashlib.sha256(encode(value)).hexdigest()


def legacy(**changes):
    return financial.FinancialReplayRequest(
        **(
            dict(
                accounts=(0,),
                currencies=(financial.FinancialCurrency("0.01"),),
                operations=(),
                as_of=20,
                reporting_currency=0,
                fx=(financial.FinancialPrice(1.0, 0, 0),),
            )
            | changes
        )
    )


def audited(*, with_orders=False, **changes):
    plan = FinancialAuditPlanV1(
        opening_at=-10,
        maximum_operations=20,
        maximum_cash_postings=40,
        maximum_position_postings=40,
        maximum_state_cells=100,
        maximum_auxiliary_rows=100,
    )
    bundle = None
    if with_orders:
        bundle = OrderExecutionBundle(
            profile=OrderExecutionProfile(
                revision=7,
                maximum_orders=8,
                maximum_reports_per_order=8,
                maximum_commands_per_callback=8,
                submit_latency_ns=1,
                cancel_latency_ns=1,
                amend_latency_ns=1,
                feedback_latency_ns=1,
            ),
            instruments=(
                OrderExecutionInstrument(
                    symbol=0,
                    definition_revision=1,
                    kind="position",
                    instrument=0,
                    price_quantum="0.01",
                    quantity_quantum="1",
                    minimum_lots=1,
                    maximum_lots=100,
                    minimum_quote_notional_count=0,
                ),
            ),
        )
    values = dict(
        retention="audit",
        profile_revision=7,
        instruments=(financial.FinancialInstrument(0, "1"),),
        opening_balances=((0, 0, (1000, 0, 0, 0, 0, 0, 0)),),
        opening_positions=((0, 0, 1, 2.0, 0),),
        operations=(
            financial.FinancialOperation(
                1, 101, "position_fill", (0, 0, 1), 0, 0, price="2.00"
            ),
            financial.FinancialOperation(
                2, 102, "position_fill", (0, 0, -1), 30, 40, price="3.00"
            ),
        ),
        order_bundle=bundle,
    )
    values.update(changes)
    return FinancialAuditedReplayRequestV2.from_financial(
        legacy(**values), audit_plan=plan
    )


def wire(component, route):
    if route == "raw":
        return component
    envelope = transport.FinancialExecutionRequestV1(financial=component)
    if route == "envelope":
        return envelope
    return dict(
        schema_version=1, financial=component, handshake=asdict(envelope.handshake)
    )


def before(**changes):
    return binding.FinancialRequestBindingV1(
        **(
            dict(
                request_identity="a" * 64,
                transport_identity=None,
                opening_ns=-10,
                closing_ns=20,
                profile_revision=7,
            )
            | changes
        )
    )


def fake_header(**changes):
    """Schema-valid synthetic raw header; not evidence of native execution."""
    return (
        dict(
            schema="quantbt.financial-audit.v1",
            schema_version=1,
            capture_status="COMPLETE",
            financial_status="COMPLETE",
            scope="retained_committed_facts_only_not_action_completion",
            declared_opening_at=-10,
            requested_as_of=20,
            profile_revision=7,
            page_limits=dict(page_rows=64, maximum_page_cells=4096),
            groups=dict(
                account=dict(status="COMPLETE", reason=None),
                carry_package=dict(status="NOT_APPLICABLE", reason=None),
            ),
            sections={name: 0 for name in ACCOUNT},
            account_owner=U64_MAX,
            account_generation=2**53 + 1,
            last_committed_operation=None,
            last_available_at=None,
            original_nonzero_fill_count=0,
        )
        | changes
    )


class FakeNative:
    """Only a getter/status double; never an actual native financial owner."""

    def __init__(
        self, header=None, *, status=None, on_header=None, on_status=None, error=None
    ):
        self.header = fake_header() if header is None else header
        self.status_value = (
            self.header["financial_status"] if status is None else status
        )
        self.on_header, self.on_status, self.error = on_header, on_status, error
        self.calls = []

    def financial_audit_metadata_v1(self):
        self.calls.append("header")
        if self.error is not None:
            raise self.error
        if self.on_header is not None:
            self.on_header()
        return self.header

    @property
    def status(self):
        self.calls.append("status")
        if self.on_status is not None:
            self.on_status()
        return self.status_value


@pytest.fixture(autouse=True)
def no_runtime(monkeypatch):
    original = builtins.__import__

    def guarded(name, *args, **kwargs):
        if name.split(".")[0] in {
            "_quantbt_native",
            "quantbt_native",
            "numba",
            "optuna",
        }:
            pytest.fail(
                "source-only binding witness attempted native/JIT import: " + name
            )
        return original(name, *args, **kwargs)

    def forbidden(*args, **kwargs):
        pytest.fail("execution must be mocked, never an actual financial run")

    monkeypatch.setattr(builtins, "__import__", guarded)
    for module in (financial, replay, orders):
        monkeypatch.setattr(module, "run_financial_replay", forbidden)
    monkeypatch.setattr(financial, "native_financial_module", forbidden)
    monkeypatch.setattr(orders, "native_financial_module", forbidden)
    monkeypatch.setattr(orders, "_feedback_execution", forbidden)


def test_witness_fields_are_keyword_only_frozen_slotted_and_computed():
    first = before()
    last = binding.FinancialExecutedBindingV1(
        request=first, audit_header_json=encode(fake_header())
    )
    for value, names, computed in (
        (
            first,
            (
                "request_identity",
                "transport_identity",
                "opening_ns",
                "closing_ns",
                "profile_revision",
                "identity",
            ),
            "identity",
        ),
        (last, ("request", "audit_header_json", "result_identity"), "result_identity"),
    ):
        assert tuple(item.name for item in fields(value)) == names
        assert not hasattr(value, "__dict__")
        assert all(
            item.kind is inspect.Parameter.KEYWORD_ONLY
            for item in inspect.signature(type(value)).parameters.values()
        )
        assert computed not in inspect.signature(type(value)).parameters
        assert not next(item for item in fields(value) if item.name == computed).init
        with pytest.raises(TypeError):
            type(value)(first)
        for name in names:
            with pytest.raises(FrozenInstanceError):
                setattr(value, name, None)
    assert binding.METADATA_KEYS == frozenset(RESERVED)


def test_exact_versioned_metadata_and_independent_full_content_digests():
    first = before(transport_identity="b" * 64)
    payload = dict(
        schema=SCHEMA,
        role="BEFORE_ORIGINAL_EXECUTION",
        request_identity="a" * 64,
        transport_identity="b" * 64,
        opening_ns=-10,
        closing_ns=20,
        profile_revision=7,
    )
    assert first.identity == digest(payload)
    assert first.to_metadata() == payload | dict(
        identity=first.identity,
        authority="REQUEST_CONTENT_NOT_ACCOUNT_SUCCESS_OR_CALLBACK_AUTHENTICATION",
    )
    header = encode(fake_header())
    last = binding.FinancialExecutedBindingV1(request=first, audit_header_json=header)
    result_payload = dict(
        schema=SCHEMA,
        role="AFTER_ORIGINAL_EXECUTION",
        status=BOUND,
        request_binding_identity=first.identity,
        audit_header_identity=hashlib.sha256(header).hexdigest(),
    )
    assert last.result_identity == digest(result_payload)
    assert last.to_metadata() == result_payload | dict(
        result_identity=last.result_identity,
        request=first.to_metadata(),
        account_owner=U64_MAX,
        account_generation=2**53 + 1,
        capture_status="COMPLETE",
        financial_status="COMPLETE",
        outcome_population_qualified=False,
    )
    metadata = last.to_metadata()
    metadata["request"]["request_identity"] = "c" * 64
    assert last.to_metadata()["request"]["request_identity"] == "a" * 64


@pytest.mark.parametrize("name", ["request_identity", "transport_identity"])
@pytest.mark.parametrize(
    "bad",
    [True, 1, b"a" * 64, "", "a" * 63, "a" * 65, "A" * 64, "g" * 64, Text("a" * 64)],
)
def test_witness_hashes_are_exact_lowercase_sha256(name, bad):
    with pytest.raises(OutcomeInvalid):
        before(**{name: bad})


@pytest.mark.parametrize("name", ["opening_ns", "closing_ns", "profile_revision"])
@pytest.mark.parametrize("bad", [True, False, 1.0, "1", None, Integer(1)])
def test_witness_integers_do_not_coerce(name, bad):
    with pytest.raises(OutcomeInvalid):
        before(**{name: bad})


@pytest.mark.parametrize(
    "changes",
    [
        dict(request_identity=None),
        dict(opening_ns=I64_MIN - 1),
        dict(closing_ns=I64_MAX + 1),
        dict(opening_ns=21),
        dict(profile_revision=-1),
        dict(profile_revision=U64_MAX + 1),
    ],
)
def test_witness_bounds_and_horizon_are_not_repaired(changes):
    with pytest.raises(OutcomeInvalid):
        before(**changes)


@pytest.mark.parametrize(
    "opening,closing", [(I64_MIN, I64_MIN), (I64_MIN, I64_MAX), (I64_MAX, I64_MAX)]
)
def test_witness_preserves_exact_signed_clocks_and_uint64_revision(opening, closing):
    value = before(opening_ns=opening, closing_ns=closing, profile_revision=U64_MAX)
    value.validate()
    assert (value.opening_ns, value.closing_ns, value.profile_revision) == (
        opening,
        closing,
        U64_MAX,
    )


@pytest.mark.parametrize("route", ["raw", "envelope", "mapping"])
def test_legacy_literal_defaults_skip_fingerprints_and_getters(route, monkeypatch):
    request = legacy()
    owner = FakeNative(error=AssertionError("legacy must not read audit"))
    no_hash = Mock(side_effect=AssertionError("legacy must not hash"))
    monkeypatch.setattr(binding, "_request_identity", no_hash)
    assert binding.prepare_financial_binding(wire(request, route)) is None
    value = replay.adapt_native_financial_result(wire(request, route), owner)
    expected = dict(
        funding_entitlement_policy="declared_timely_snapshot_phase_v1",
        engine_id="native_currency_financial_events_v1",
        financial_contract="native_currency_v1",
        backend="rust",
        matching_certified=False,
        bar_clock="NOT_APPLICABLE_EXPLICIT_ECONOMIC_EVENTS",
        retention="score",
        valuation_asof_ns=20,
        reporting_numeraire="currency:0",
        currency_units=((0, "0.01", "half_even"),),
        carry_schema=None,
        product_schema=None,
        risk_schema=None,
        risk_execution_status="NOT_REQUESTED",
        risk_configuration_json=None,
        instrument_units=(),
        correction_policy=None,
        performance_status="UNAVAILABLE_WITHOUT_CANONICAL_ACCOUNT_RETURN_PANEL",
    )
    if route != "raw":
        handshake = transport.FinancialExecutionRequestV1(financial=request).handshake
        expected.update(
            financial_transport_schema=1,
            financial_transport_request_schema=handshake.request_schema,
            financial_transport_capabilities=handshake.required_capabilities,
            financial_transport_fingerprint=handshake.fingerprint,
        )
    assert dict(value.metadata) == expected
    assert value.native is owner and value.observation_history is None
    assert request.schema_version == 1 and request.retention == "score"
    assert not hasattr(request, "audit_plan") and owner.calls == []
    no_hash.assert_not_called()


@pytest.mark.parametrize("route", ["raw", "envelope", "mapping"])
def test_prepare_hashes_exact_component_and_keeps_handshake_separate(
    route, monkeypatch
):
    from quantbt.metrics._financial_wfo_identity import request_identity

    component = audited()
    request = wire(component, route)
    spy = Mock(wraps=binding._request_identity)
    monkeypatch.setattr(binding, "_request_identity", spy)
    value = binding.prepare_financial_binding(request)
    spy.assert_called_once_with(component)
    assert type(value) is binding.FinancialRequestBindingV1
    assert value.request_identity == request_identity(component)
    assert (value.opening_ns, value.closing_ns, value.profile_revision) == (-10, 20, 7)
    expected = (
        None
        if route == "raw"
        else transport.FinancialExecutionRequestV1(
            financial=component
        ).handshake.fingerprint
    )
    assert value.transport_identity == expected
    assert value.request_identity != expected
    value.validate_request(request)


def test_same_capabilities_are_not_same_request_identity():
    first = transport.FinancialExecutionRequestV1(financial=audited())
    other = transport.FinancialExecutionRequestV1(financial=audited(as_of=21))
    a, b = (binding.prepare_financial_binding(value) for value in (first, other))
    assert a.transport_identity == b.transport_identity
    assert a.request_identity != b.request_identity and a.identity != b.identity
    raw = binding.prepare_financial_binding(first.financial)
    assert raw.request_identity == a.request_identity and raw.identity != a.identity
    with pytest.raises(OutcomeInvalid):
        a.validate_request(first.financial)


@pytest.mark.parametrize("route", ["raw", "envelope", "mapping"])
@pytest.mark.parametrize(
    "target,name,bad",
    [
        ("request", "schema_version", True),
        ("request", "schema_version", 1),
        ("request", "accounts", [0]),
        ("request", "operations", [object()]),
        ("request", "retention", "score"),
        ("request", "as_of", True),
        ("request", "as_of", -11),
        ("request", "opening_positions", ((0, 0, 1, 2.0),)),
        ("plan", "schema_version", 2),
        ("plan", "page_rows", 65),
        ("plan", "maximum_cash_postings", 0),
        ("currency", "quantum", 0.01),
        ("operation", "payload", [0, 0, 1]),
        ("future", "revision", False),
    ],
)
def test_full_v2_tree_is_validated_before_hashing(
    route, target, name, bad, monkeypatch
):
    component = audited()
    request = wire(component, route)
    targets = dict(
        request=component,
        plan=component.audit_plan,
        currency=component.currencies[0],
        operation=component.operations[0],
        future=component.operations[1],
    )
    object.__setattr__(targets[target], name, bad)
    no_hash = Mock(side_effect=AssertionError("invalid tree must fail before hashing"))
    monkeypatch.setattr(binding, "_request_identity", no_hash)
    with pytest.raises((ContractError, TypeError, ValueError)):
        binding.prepare_financial_binding(request)
    no_hash.assert_not_called()


@pytest.mark.parametrize("version", [True, 0, 2, "1"])
def test_outer_mapping_version_is_not_the_audited_component_version(version):
    request = wire(audited(), "mapping")
    with pytest.raises(ContractError):
        binding.prepare_financial_binding(request | dict(schema_version=version))


@pytest.mark.parametrize("route", ["envelope", "mapping"])
def test_stripped_audit_capability_is_not_accepted_as_transport_identity(route):
    request = wire(audited(), route)
    if route == "envelope":
        object.__setattr__(
            request.handshake,
            "required_capabilities",
            ("financial_account_v1", "financial_envelope_v1"),
        )
    else:
        request["handshake"] = asdict(
            BoundaryHandshakeV1(
                required_capabilities=("financial_account_v1", "financial_envelope_v1")
            )
        )
    with pytest.raises(ContractError, match="MISSING_REQUIRED_CAPABILITY"):
        binding.prepare_financial_binding(request)


MUTATIONS = (
    ("request", "as_of", 21),
    ("request", "profile_revision", 8),
    ("request", "opening_balances", ((0, 0, (1001, 0, 0, 0, 0, 0, 0)),)),
    ("request", "opening_positions", ((0, 0, 2, 2.0, 0),)),
    ("plan", "opening_at", -9),
    ("plan", "maximum_operations", 21),
    ("plan", "page_rows", 32),
    ("currency", "quantum", "0.001"),
    ("currency", "rounding", "floor"),
    ("instrument", "quantity_quantum", "0.5"),
    ("instrument", "multiplier", "2"),
    ("operation", "price", "2.01"),
    ("operation", "revision", 1),
    ("future", "price", "999.00"),
    ("future", "available_at", 41),
)


@pytest.mark.parametrize("route", ["raw", "envelope", "mapping"])
@pytest.mark.parametrize("during_getter", [False, True])
@pytest.mark.parametrize("target,name,changed", MUTATIONS)
def test_request_initial_future_horizon_units_and_plan_changes_retain_owner(
    route, during_getter, target, name, changed
):
    component = audited()
    request = wire(component, route)
    first = binding.prepare_financial_binding(request)
    targets = dict(
        request=component,
        plan=component.audit_plan,
        currency=component.currencies[0],
        instrument=component.instruments[0],
        operation=component.operations[0],
        future=component.operations[1],
    )

    def mutate():
        object.__setattr__(targets[target], name, changed)

    owner = FakeNative(on_header=mutate if during_getter else None)
    if not during_getter:
        mutate()
    with pytest.raises(OutcomeInvalid, match="request changed") as caught:
        binding.complete_financial_binding(request, owner, first)
    assert caught.value.quantbt_financial_partial is owner
    assert owner.calls == (["header", "status"] if during_getter else [])


def test_complete_rehashes_before_and_after_exactly_one_header_getter(monkeypatch):
    request = audited()
    trace = []
    original = binding._request_identity

    def identity(component):
        assert component is request
        trace.append("hash")
        return original(component)

    monkeypatch.setattr(binding, "_request_identity", identity)
    first = binding.prepare_financial_binding(request)
    owner = FakeNative(
        on_header=lambda: trace.append("header"),
        on_status=lambda: trace.append("status"),
    )
    last = binding.complete_financial_binding(request, owner, first)
    assert trace == ["hash", "hash", "header", "status", "hash"]
    assert owner.calls == ["header", "status"] and last.request is first
    assert type(last) is binding.FinancialExecutedBindingV1
    last.validate()
    assert owner.calls == ["header", "status"]


@pytest.mark.parametrize("bad", [None, {}, object(), "a" * 64])
def test_completion_requires_exact_typed_before_witness_before_getter(bad):
    owner = FakeNative()
    with pytest.raises(OutcomeInvalid, match="typed before-execution") as caught:
        binding.complete_financial_binding(audited(), owner, bad)
    assert caught.value.quantbt_financial_partial is owner and owner.calls == []


@pytest.mark.parametrize("kind", ["request", "executed"])
def test_witness_subclasses_are_not_versioned_contracts(kind):
    if kind == "request":

        class Other(binding.FinancialRequestBindingV1):
            pass

        values = dict(
            request_identity="a" * 64,
            transport_identity=None,
            opening_ns=-10,
            closing_ns=20,
            profile_revision=7,
        )
    else:

        class Other(binding.FinancialExecutedBindingV1):
            pass

        values = dict(request=before(), audit_header_json=encode(fake_header()))
    with pytest.raises(OutcomeInvalid, match="exact financial"):
        Other(**values)


@pytest.mark.parametrize("bad", [None, {}, object(), "a" * 64])
def test_executed_witness_requires_exact_typed_request_binding(bad):
    with pytest.raises(OutcomeInvalid, match="exact financial executed binding"):
        binding.FinancialExecutedBindingV1(
            request=bad, audit_header_json=encode(fake_header())
        )


def test_recursive_request_cycle_is_rejected_before_fingerprinting(monkeypatch):
    request = audited()
    operation = request.operations[0]
    object.__setattr__(operation, "replacement", operation)
    no_hash = Mock(side_effect=AssertionError("cycle must fail before hashing"))
    monkeypatch.setattr(binding, "_request_identity", no_hash)
    with pytest.raises(ContractError, match="cyclic"):
        binding.prepare_financial_binding(request)
    no_hash.assert_not_called()


@pytest.mark.parametrize("status", ["COMPLETE", "INCOMPLETE", "UNPRICEABLE"])
def test_complete_raw_capture_does_not_assert_financial_success(status):
    request = audited()
    owner = FakeNative(fake_header(financial_status=status))
    value = binding.complete_financial_binding(
        request, owner, binding.prepare_financial_binding(request)
    )
    assert value.to_metadata()["capture_status"] == "COMPLETE"
    assert value.to_metadata()["financial_status"] == status
    assert value.to_metadata()["outcome_population_qualified"] is False
    value.validate_native(owner)
    assert owner.calls == ["header", "status", "header", "status"]


@pytest.mark.parametrize(
    "changes,error",
    [
        (dict(schema="quantbt.financial-audit.v2"), OutcomeInvalid),
        (dict(schema_version=True), OutcomeInvalid),
        (dict(schema_version=2), OutcomeInvalid),
        (dict(scope="action_completion"), OutcomeInvalid),
        (dict(capture_status="PARTIAL"), OutcomeUnavailable),
        (dict(financial_status="PARTIAL"), OutcomeInvalid),
        (dict(account_owner=True), OutcomeInvalid),
        (dict(account_generation=-1), OutcomeInvalid),
        (dict(declared_opening_at=-9), OutcomeInvalid),
        (dict(requested_as_of=21), OutcomeInvalid),
        (dict(profile_revision=8), OutcomeInvalid),
        (
            dict(
                groups=dict(
                    account=dict(status="FAILED", reason="budget"),
                    carry_package=dict(status="NOT_APPLICABLE", reason=None),
                )
            ),
            OutcomeUnavailable,
        ),
        (dict(sections={}), OutcomeUnavailable),
    ],
)
def test_header_schema_capture_owner_and_request_scope_are_revalidated(changes, error):
    header = fake_header(**changes)
    with pytest.raises(error):
        binding.FinancialExecutedBindingV1(
            request=before(), audit_header_json=encode(header)
        )
    request = audited()
    owner = FakeNative(header)
    with pytest.raises(error) as caught:
        binding.complete_financial_binding(
            request, owner, binding.prepare_financial_binding(request)
        )
    assert caught.value.quantbt_financial_partial is owner
    assert owner.calls.count("header") == 1


@pytest.mark.parametrize(
    "status", ["INCOMPLETE", "UNPRICEABLE", None, True, Text("COMPLETE")]
)
def test_native_status_must_exactly_match_header_on_complete_and_validation(status):
    request = audited()
    first = binding.prepare_financial_binding(request)
    owner = FakeNative()
    owner.status_value = status
    value = binding.FinancialExecutedBindingV1(
        request=first, audit_header_json=encode(owner.header)
    )
    value.validate()
    with pytest.raises(OutcomeInvalid, match="status"):
        value.validate_native(owner)
    with pytest.raises(OutcomeInvalid, match="status") as caught:
        binding.complete_financial_binding(request, owner, first)
    assert caught.value.quantbt_financial_partial is owner
    assert owner.calls == ["header", "status", "header", "status"]


@pytest.mark.parametrize(
    "field,changed",
    [
        ("account_owner", U64_MAX - 1),
        ("account_generation", 2**53 + 2),
        ("declared_opening_at", -9),
        ("requested_as_of", 21),
        ("profile_revision", 8),
        ("last_committed_operation", 17),
        ("last_available_at", 19),
        ("original_nonzero_fill_count", 1),
        ("page_limits", dict(page_rows=32, maximum_page_cells=4096)),
        ("sections", {name: int(name == "account.operations") for name in ACCOUNT}),
        ("financial_status", "UNPRICEABLE"),
    ],
)
def test_validate_native_checks_full_header_not_only_owner_generation(field, changed):
    value = binding.FinancialExecutedBindingV1(
        request=before(), audit_header_json=encode(fake_header())
    )
    other = FakeNative(fake_header(**{field: changed}))
    with pytest.raises(OutcomeInvalid, match="owner/header"):
        value.validate_native(other)
    assert other.calls == ["header", "status"]


def test_header_is_detached_before_status_property_can_mutate_returned_mapping():
    request = audited()
    owner = FakeNative()
    expected = encode(owner.header)

    def mutate():
        owner.header["account_generation"] += 1
        owner.header["sections"]["account.operations"] = 99

    owner.on_status = mutate
    value = binding.complete_financial_binding(
        request, owner, binding.prepare_financial_binding(request)
    )
    assert value.audit_header_json == expected
    assert value.to_metadata()["account_generation"] == 2**53 + 1
    with pytest.raises(OutcomeInvalid):
        value.validate_native(owner)


@pytest.mark.parametrize(
    "bad",
    [
        None,
        {},
        object(),
        bytearray(encode(fake_header())),
        memoryview(encode(fake_header())),
        b"{}",
        b"[]",
        b'{"schema":1,"schema":2}',
        b" " + encode(fake_header()),
        encode(fake_header()) + b"\n",
    ],
)
def test_executed_header_requires_exact_canonical_immutable_schema_bytes(bad):
    with pytest.raises((OutcomeInvalid, OutcomeUnavailable)):
        binding.FinancialExecutedBindingV1(request=before(), audit_header_json=bad)


@pytest.mark.parametrize(
    "owner", [object(), SimpleNamespace(financial_audit_metadata_v1=None)]
)
def test_missing_getter_retains_owner_without_reconstruction(owner):
    request = audited()
    with pytest.raises(OutcomeInvalid, match="lacks retained") as caught:
        binding.complete_financial_binding(
            request, owner, binding.prepare_financial_binding(request)
        )
    assert caught.value.quantbt_financial_partial is owner


@pytest.mark.parametrize("error_type", [ValueError, RuntimeError, KeyboardInterrupt])
@pytest.mark.parametrize("existing_partial", [False, True])
def test_original_getter_error_and_existing_partial_owner_are_never_masked(
    error_type, existing_partial
):
    request = audited()
    error = error_type("literal original getter failure")
    prior = object()
    if existing_partial:
        error.quantbt_financial_partial = prior
    owner = FakeNative(error=error)
    with pytest.raises(error_type) as caught:
        binding.complete_financial_binding(
            request, owner, binding.prepare_financial_binding(request)
        )
    assert caught.value is error
    assert error.quantbt_financial_partial is (prior if existing_partial else owner)
    assert owner.calls == ["header"]


def test_partial_attachment_failure_does_not_replace_original_exception():
    class RefusesAttachment(RuntimeError):
        def __setattr__(self, name, value):
            if name == "quantbt_financial_partial":
                raise LookupError("literal attachment refusal")
            return super().__setattr__(name, value)

        def add_note(self, note):
            raise AssertionError("overridden note method must not mask original")

    request = audited()
    error = RefusesAttachment("literal getter failure")
    owner = FakeNative(error=error)
    with pytest.raises(RefusesAttachment) as caught:
        binding.complete_financial_binding(
            request, owner, binding.prepare_financial_binding(request)
        )
    assert caught.value is error and owner.calls == ["header"]
    assert any("LookupError" in note for note in error.__notes__)


def test_hash_failure_after_execution_retains_original_exception_and_native(
    monkeypatch,
):
    request = audited()
    first = binding.prepare_financial_binding(request)
    error = RuntimeError("literal identity failure")
    owner = FakeNative()
    monkeypatch.setattr(binding, "_request_identity", Mock(side_effect=error))
    with pytest.raises(RuntimeError) as caught:
        binding.complete_financial_binding(request, owner, first)
    assert (
        caught.value is error
        and error.quantbt_financial_partial is owner
        and owner.calls == []
    )


def test_original_status_property_error_retains_owner_after_single_header_read():
    request = audited()
    error = LookupError("literal original status failure")

    def fail():
        raise error

    owner = FakeNative(on_status=fail)
    with pytest.raises(LookupError) as caught:
        binding.complete_financial_binding(
            request, owner, binding.prepare_financial_binding(request)
        )
    assert caught.value is error and error.quantbt_financial_partial is owner
    assert owner.calls == ["header", "status"]


@pytest.mark.parametrize("copier", [copy, deepcopy])
def test_validated_copy_preserves_typed_immutable_witnesses(copier):
    original = binding.FinancialExecutedBindingV1(
        request=before(), audit_header_json=encode(fake_header())
    )
    for value in (original.request, original):
        restored = copier(value)
        assert type(restored) is type(value) and restored == value
        restored.validate()


@pytest.mark.parametrize("protocol", range(pickle.HIGHEST_PROTOCOL + 1))
def test_validated_pickle_roundtrip_has_no_native_owner_reference(protocol):
    original = binding.FinancialExecutedBindingV1(
        request=before(), audit_header_json=encode(fake_header())
    )
    for value in (original.request, original):
        restored = pickle.loads(pickle.dumps(value, protocol=protocol))
        assert type(restored) is type(value) and restored == value
        assert restored.to_metadata() == value.to_metadata()
        restored.validate()
    assert not hasattr(original, "native") and not hasattr(original.request, "native")


@pytest.mark.parametrize("copier", [copy, deepcopy, pickle.dumps])
@pytest.mark.parametrize(
    "target,name,bad",
    [
        ("before", "identity", "b" * 64),
        ("before", "request_identity", "c" * 64),
        ("before", "closing_ns", 21),
        ("after", "result_identity", "d" * 64),
        ("after", "audit_header_json", encode(fake_header(account_generation=1))),
        ("nested", "identity", "e" * 64),
    ],
)
def test_copy_and_pickle_reject_tampering_instead_of_repairing(
    copier, target, name, bad
):
    first = before()
    last = binding.FinancialExecutedBindingV1(
        request=first, audit_header_json=encode(fake_header())
    )
    original = first if target == "before" else last
    object.__setattr__(first if target == "nested" else original, name, bad)
    with pytest.raises(OutcomeInvalid):
        original.validate()
    with pytest.raises(OutcomeInvalid):
        copier(original)


def test_restore_functions_reject_forged_transport_identities():
    first = before()
    values = {
        item.name: getattr(first, item.name) for item in fields(first) if item.init
    }
    with pytest.raises(OutcomeInvalid, match="transported"):
        binding._restore_request(values, "b" * 64)
    with pytest.raises(OutcomeInvalid, match="transported"):
        binding._restore_executed(first, encode(fake_header()), "c" * 64)


def test_free_audited_adaptation_never_mints_execution_witness(monkeypatch):
    request = audited()
    owner = FakeNative(error=AssertionError("free adaptation must not read header"))
    no_hash = Mock(side_effect=AssertionError("free adaptation must not hash"))
    monkeypatch.setattr(binding, "_request_identity", no_hash)
    result = replay.adapt_native_financial_result(request, owner)
    assert result.native is owner and result.metadata[RESERVED[1]] == FREE
    assert RESERVED[0] not in result.metadata and RESERVED[2] not in result.metadata
    assert owner.calls == []
    no_hash.assert_not_called()


@pytest.mark.parametrize("key", RESERVED)
@pytest.mark.parametrize("value", [None, "forged", {}])
@pytest.mark.parametrize("audited_request", [False, True])
def test_extra_metadata_cannot_inject_reserved_binding_fields(
    key, value, audited_request
):
    request = audited() if audited_request else legacy()
    owner = FakeNative()
    with pytest.raises(
        ValueError, match="reserved financial execution binding"
    ) as caught:
        replay.adapt_native_financial_result(
            request, owner, extra_metadata={key: value}
        )
    assert caught.value.quantbt_financial_partial is owner and owner.calls == []


def test_bound_adapter_retains_typed_witness_and_unrelated_metadata():
    request = audited()
    first = binding.prepare_financial_binding(request)
    owner = FakeNative()
    result = replay.adapt_native_financial_result(
        request,
        owner,
        execution_binding=first,
        extra_metadata={"unrelated": "retained"},
    )
    assert result.native is owner and result.metadata[RESERVED[1]] == BOUND
    assert type(result.metadata[RESERVED[0]]) is binding.FinancialExecutedBindingV1
    assert result.metadata[RESERVED[0]].request is first
    assert result.metadata["unrelated"] == "retained" and owner.calls == [
        "header",
        "status",
    ]
    with pytest.raises(TypeError):
        result.metadata[RESERVED[1]] = FREE


@pytest.mark.parametrize("route", ["raw", "envelope", "mapping"])
@pytest.mark.parametrize("mode", ["replay", "orders", "strategy"])
def test_mocked_wrappers_bind_before_one_original_delegate_and_propagate_keyword(
    route, mode, monkeypatch
):
    component = audited(with_orders=mode != "replay")
    request = wire(component, route)
    owner = FakeNative()
    trace, before_values = [], []
    real_prepare = binding.prepare_financial_binding
    real_adapt = replay.adapt_native_financial_result

    def prepare(value):
        result = real_prepare(value)
        before_values.append(result)
        trace.append("before")
        return result

    def execute(value):
        assert transport.financial_component(value) is component
        assert len(before_values) == 1 and owner.calls == []
        before_values[0].validate_request(value)
        trace.append("delegate")
        return owner

    def adapt(value, native, *, execution_binding, **kwargs):
        assert execution_binding is before_values[0] and native is owner
        trace.append("adapt")
        return real_adapt(value, native, execution_binding=execution_binding, **kwargs)

    monkeypatch.setattr(binding, "prepare_financial_binding", prepare)
    adapter = replay if mode == "replay" else orders
    monkeypatch.setattr(adapter, "adapt_native_financial_result", adapt)
    if mode == "strategy":
        from quantbt.optimization import financial_work_capture

        module, work = object(), object()
        strategy = SimpleNamespace(
            on_order_event=Mock(side_effect=AssertionError("callback not executed"))
        )
        validator = Mock(side_effect=AssertionError("validator not executed"))
        module_mock = Mock(return_value=module)
        work_mock = Mock(side_effect=lambda *args: nullcontext(work))

        def feedback(
            value,
            actual_module,
            actual_strategy,
            callback,
            actual_component,
            command_validator,
            actual_work,
            *,
            information_view,
            feedback_policy,
            committed_stream,
        ):
            assert actual_module is module and actual_strategy is strategy
            assert callback is strategy.on_order_event and actual_component is component
            assert command_validator is validator and actual_work is work
            assert information_view is None and feedback_policy is None
            assert committed_stream is False
            return execute(value), 3

        delegate = Mock(side_effect=feedback)
        monkeypatch.setattr(orders, "native_financial_module", module_mock)
        monkeypatch.setattr(
            financial_work_capture, "financial_execution_work", work_mock
        )
        monkeypatch.setattr(orders, "_feedback_execution", delegate)
        result = orders.run_native_financial_orders(
            request,
            strategy=strategy,
            input_mode="strategy",
            report_level="audit",
            command_validator=validator,
        )
        module_mock.assert_called_once()
        work_mock.assert_called_once_with(
            module_mock.call_args.args[0], module, "feedback"
        )
        strategy.on_order_event.assert_not_called()
        validator.assert_not_called()
        assert result.metadata["callback_invocations"] == 3
    else:
        delegate = Mock(side_effect=execute)
        monkeypatch.setattr(adapter, "run_financial_replay", delegate)
        if mode == "replay":
            result = replay.run_native_financial_replay(request, report_level="audit")
        else:
            result = orders.run_native_financial_orders(
                request, strategy=None, input_mode="orders", report_level="audit"
            )
            assert result.metadata["callback_invocations"] == 0
    delegate.assert_called_once()
    assert trace == ["before", "delegate", "adapt"]
    assert result.native is owner and result.metadata[RESERVED[1]] == BOUND
    assert result.metadata[RESERVED[0]].request is before_values[0]
    assert owner.calls == ["header", "status"]


@pytest.mark.parametrize("mode", ["replay", "orders"])
def test_mocked_wrapper_post_execution_mutation_never_retries_delegate(
    mode, monkeypatch
):
    request = audited(with_orders=mode == "orders")
    owner = FakeNative()

    def execute(value):
        object.__setattr__(value.currencies[0], "quantum", "0.001")
        return owner

    delegate = Mock(side_effect=execute)
    adapter = replay if mode == "replay" else orders
    monkeypatch.setattr(adapter, "run_financial_replay", delegate)
    with pytest.raises(OutcomeInvalid, match="request changed") as caught:
        if mode == "replay":
            replay.run_native_financial_replay(request, report_level="audit")
        else:
            orders.run_native_financial_orders(
                request, strategy=None, input_mode="orders", report_level="audit"
            )
    assert caught.value.quantbt_financial_partial is owner and owner.calls == []
    delegate.assert_called_once_with(request)


@pytest.mark.parametrize("mode", ["replay", "orders"])
def test_mocked_legacy_wrappers_keep_default_nohash_nogetter_path(mode, monkeypatch):
    request = (
        legacy()
        if mode == "replay"
        else legacy(
            order_bundle=audited(with_orders=True).order_bundle,
            instruments=(financial.FinancialInstrument(0, "1"),),
        )
    )
    owner = FakeNative(error=AssertionError("legacy wrapper must not read audit"))
    no_hash = Mock(side_effect=AssertionError("legacy wrapper must not hash"))
    delegate = Mock(return_value=owner)
    monkeypatch.setattr(binding, "_request_identity", no_hash)
    adapter = replay if mode == "replay" else orders
    monkeypatch.setattr(adapter, "run_financial_replay", delegate)
    if mode == "replay":
        result = replay.run_native_financial_replay(request, report_level="score")
    else:
        result = orders.run_native_financial_orders(
            request, strategy=None, input_mode="orders", report_level="score"
        )
    assert result.native is owner and owner.calls == []
    assert not any(key in result.metadata for key in RESERVED)
    delegate.assert_called_once_with(request)
    no_hash.assert_not_called()


@pytest.mark.parametrize("mode", ["replay", "orders"])
def test_mocked_wrapper_original_getter_error_preserves_owner_without_retry(
    mode, monkeypatch
):
    request = audited(with_orders=mode == "orders")
    error = RuntimeError("literal retained-header failure")
    owner = FakeNative(error=error)
    delegate = Mock(return_value=owner)
    adapter = replay if mode == "replay" else orders
    monkeypatch.setattr(adapter, "run_financial_replay", delegate)
    with pytest.raises(RuntimeError) as caught:
        if mode == "replay":
            replay.run_native_financial_replay(request, report_level="audit")
        else:
            orders.run_native_financial_orders(
                request, strategy=None, input_mode="orders", report_level="audit"
            )
    assert caught.value is error and error.quantbt_financial_partial is owner
    assert owner.calls == ["header"]
    delegate.assert_called_once_with(request)
