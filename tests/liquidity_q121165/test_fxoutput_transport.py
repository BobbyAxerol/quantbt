"""Synthetic cold FX-invalidation contracts; no native or account entry points."""
from dataclasses import FrozenInstanceError, fields, replace
from types import SimpleNamespace

import pytest

from quantbt.contracts._shared import ContractError
from quantbt.contracts.compatibility import BoundaryHandshakeV1, require_native_boundary
from quantbt.core import financial_transport
from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_replay import FinancialCurrency, FinancialPrice, FinancialReplayRequest
from quantbt.core.financial_transport import FinancialExecutionRequestV1, financial_component
from quantbt.core.fx_invalidation import CAPABILITY, validate_fx_invalidation


BASE_CAPS = ("financial_account_v1", "financial_envelope_v1")
CARRY_CAPS = tuple(sorted((*BASE_CAPS, "financial_carry_v1")))
FX_CAPS = tuple(sorted((*CARRY_CAPS, CAPABILITY)))


def _event(**changes):
    values = dict(event_id=3, kind="fx_invalidate", payload=(1, 1),
                  economic_at=4, available_at=5, received_at=6,
                  source_id=7, source_sequence=8, microstep=1, revision=2,
                  causes=(1, 2))
    values.update(changes)
    return CarryEvent(**values)


def _request(events=None, **changes):
    values = dict(accounts=(0,), currencies=(FinancialCurrency("0.01"), FinancialCurrency("0.001")),
                  operations=(), as_of=10, reporting_currency=0,
                  fx=(FinancialPrice(1.0, 0, 0), FinancialPrice(2.0, 0, 0)),
                  carry_bundle=None if events is None else CarryBundle(events=events))
    values.update(changes)
    return FinancialReplayRequest(**values)


def _reader(capabilities):
    handshake = BoundaryHandshakeV1(required_capabilities=capabilities)
    descriptor = {item.name: getattr(handshake, item.name) for item in fields(handshake)}
    return SimpleNamespace(q121_boundary_descriptor=lambda: descriptor)


@pytest.mark.parametrize("reason", [1, 2, 3, 4, 5])
def test_each_reason_derives_the_capability_from_event_content(reason):
    event = _event(payload=(1, reason))
    request = _request((event,))
    assert CAPABILITY == "financial_fx_invalidation_v1"
    assert validate_fx_invalidation(request) is True
    envelope = FinancialExecutionRequestV1(financial=request)
    assert envelope.handshake.required_capabilities == FX_CAPS
    assert envelope.validate_components() is None
    assert envelope.financial is request
    assert envelope.financial.carry_bundle.events[0] is event


def test_invalidation_requirement_is_found_among_positive_observations():
    positive = _event(kind="fx", payload=(1, 100), reference="1.2500e+0")
    request = _request((positive, _event(event_id=4, source_sequence=9)))
    assert validate_fx_invalidation(request) is True
    assert FinancialExecutionRequestV1(financial=request).handshake.required_capabilities == FX_CAPS


def test_explicit_handshake_cannot_omit_the_derived_feature():
    with pytest.raises(ContractError, match="MISSING_REQUIRED_CAPABILITY") as error:
        FinancialExecutionRequestV1(financial=_request((_event(),)),
                                    handshake=BoundaryHandshakeV1(required_capabilities=CARRY_CAPS))
    assert CAPABILITY in str(error.value)


def test_explicit_feature_is_allowed_but_never_synthesizes_an_event():
    request = _request()
    handshake = BoundaryHandshakeV1(required_capabilities=(*BASE_CAPS, CAPABILITY))
    envelope = FinancialExecutionRequestV1(financial=request, handshake=handshake)
    assert envelope.handshake is handshake
    assert validate_fx_invalidation(request) is False
    assert request.carry_bundle is None


@pytest.mark.parametrize("events", [None, (), (_event(kind="fx", payload=(1, 100), reference="1.2500e+0"),)])
def test_default_empty_and_positive_only_requirements_remain_unchanged(events):
    request = _request(events)
    assert validate_fx_invalidation(request) is False
    envelope = FinancialExecutionRequestV1(financial=request)
    assert envelope.handshake.required_capabilities == (BASE_CAPS if events is None else CARRY_CAPS)
    assert financial_component(request) is request
    if events:
        assert request.carry_bundle.events is events
        assert request.carry_bundle.events[0].reference == "1.2500e+0"


def test_positive_only_feature_derivation_does_not_add_a_full_component_walk(monkeypatch):
    def unexpected(*args, **kwargs):
        raise AssertionError("nonfeature capability derivation must not walk the typed tree")

    monkeypatch.setattr(financial_transport, "_validate_tree", unexpected)
    request = _request((_event(kind="fx", payload=(1, 100), reference="2.000"),))
    assert validate_fx_invalidation(request) is False
    assert FinancialExecutionRequestV1(financial=request).handshake.required_capabilities == CARRY_CAPS


@pytest.mark.parametrize("events", [
    None, (),
    (_event(kind="fx", payload=(1, 100), reference="2.000"),),
    [_event(kind="fx", payload=(1, 100), reference="2.000")],
    (_event(kind="mark", payload=[True], available_at="legacy", causes=[False]),),
    [_event(kind="mark", payload=[True], available_at="legacy", causes=[False])],
])
def test_legacy_nonfeature_subclass_and_event_tapes_skip_strict_validation(monkeypatch, events):
    class LegacyRequest(FinancialReplayRequest):
        pass

    original = _request(events)
    values = {item.name: getattr(original, item.name) for item in fields(original) if item.init}
    legacy = LegacyRequest(**values)

    def unexpected(*args, **kwargs):
        raise AssertionError("feature absence must precede strict legacy-path validation")

    with monkeypatch.context() as guard:
        for name in ("_root", "_tuple", "_validate_tree", "_component_contracts"):
            guard.setattr(financial_transport, name, unexpected)
        assert validate_fx_invalidation(original) is False
        assert validate_fx_invalidation(legacy) is False
        assert financial_component(legacy) is legacy
    assert legacy.carry_bundle is original.carry_bundle
    if events is not None:
        assert legacy.carry_bundle.events is events
    with pytest.raises(ContractError, match="exact FinancialReplayRequest"):
        FinancialExecutionRequestV1(financial=legacy)


def test_unrelated_malformed_event_does_not_add_a_feature_or_envelope_requirement():
    request = _request((_event(kind="mark", payload=[True], available_at="legacy", causes=[False]),))
    assert validate_fx_invalidation(request) is False
    envelope = FinancialExecutionRequestV1(financial=request)
    assert envelope.handshake.required_capabilities == CARRY_CAPS
    with pytest.raises(ContractError):
        envelope.validate_components()


def test_positive_only_legacy_list_does_not_weaken_the_existing_envelope_contract():
    request = _request([_event(kind="fx", payload=(1, 100), reference="2.000")])
    assert validate_fx_invalidation(request) is False
    assert financial_component(request) is request
    with pytest.raises(ContractError, match="immutable tuple"):
        FinancialExecutionRequestV1(financial=request)


@pytest.mark.parametrize("payload", [
    (), (1,), (1, 1, 1), [1, 1], (True, 1), (1, True), (1, False),
    (1.0, 1), (1, 1.0), ("1", 1), (1, "1"), (1, None),
    (-1, 1), (2, 1), (0, 1), (1, -1), (1, 0), (1, 6), (1, 100),
])
def test_malformed_payload_unknown_reason_or_currency_rejects_cold(payload):
    request = _request((_event(payload=payload),))
    with pytest.raises(ContractError):
        validate_fx_invalidation(request)
    with pytest.raises(ContractError):
        FinancialExecutionRequestV1(financial=request)


@pytest.mark.parametrize("changes", [
    dict(rate="0.0"), dict(rate="-0"), dict(rate="0e0"), dict(rate="1"), dict(rate=0),
    dict(reference="0.0"), dict(reference="-0"), dict(reference="1"), dict(reference=False),
    dict(law="nominal_apr"), dict(law="PER_PERIOD"), dict(law=None),
    dict(fees=((0, 0, 1),)), dict(fees=((0, 1, 1),)), dict(fees=[]),
])
def test_unused_fields_must_be_exact_literals_and_fees_empty(changes):
    with pytest.raises(ContractError):
        validate_fx_invalidation(_request((_event(**changes),)))


@pytest.mark.parametrize("name", [
    "event_id", "source_id", "source_sequence", "economic_at", "available_at",
    "received_at", "microstep", "revision",
])
@pytest.mark.parametrize("value", [True, 1.0, "1"])
def test_common_clocks_and_identities_require_exact_python_ints(name, value):
    with pytest.raises(ContractError):
        validate_fx_invalidation(_request((_event(**{name: value}),)))


def test_optional_receive_clock_preserves_none_without_filling_it_in():
    event = _event(received_at=None)
    assert validate_fx_invalidation(_request((event,))) is True
    assert event.received_at is None


def test_capability_discovery_cannot_consume_a_one_shot_event_generator():
    events = iter((_event(),))
    request = _request(carry_bundle=CarryBundle(events=events))
    with pytest.raises(ContractError, match="reiterable"):
        validate_fx_invalidation(request)
    assert next(events).kind == "fx_invalidate"


@pytest.mark.parametrize("causes", [[1], (True,), (1.0,), ("1",), None])
def test_causes_are_an_immutable_tuple_of_exact_ints(causes):
    with pytest.raises(ContractError):
        validate_fx_invalidation(_request((_event(causes=causes),)))


def test_scalar_and_tuple_subclasses_are_not_exact_wire_values():
    class IntegerSubclass(int):
        pass

    class StringSubclass(str):
        pass

    class TupleSubclass(tuple):
        pass

    for changes in (
        dict(payload=(IntegerSubclass(1), 1)), dict(payload=(1, IntegerSubclass(1))),
        dict(event_id=IntegerSubclass(3)), dict(rate=StringSubclass("0")),
        dict(kind=StringSubclass("fx_invalidate")), dict(payload=TupleSubclass((1, 1))),
        dict(causes=TupleSubclass((1, 2))), dict(fees=TupleSubclass()),
    ):
        with pytest.raises(ContractError):
            validate_fx_invalidation(_request((_event(**changes),)))


@pytest.mark.parametrize("kind", [True, None, 1, b"fx_invalidate"])
def test_malformed_event_kind_cannot_hide_an_invalidation(kind):
    with pytest.raises(ContractError):
        validate_fx_invalidation(_request((_event(kind=kind),)))


@pytest.mark.parametrize("name", ["payload", "available_at", "source_id", "causes"])
def test_incomplete_event_state_rejects_as_a_contract_error(name):
    event = _event()
    object.__delattr__(event, name)
    with pytest.raises(ContractError):
        validate_fx_invalidation(_request((event,)))


@pytest.mark.parametrize("changes", [
    dict(reporting_currency=True), dict(reporting_currency=0.0), dict(reporting_currency=-1),
    dict(reporting_currency=2), dict(currencies=()), dict(currencies=[FinancialCurrency("1")]),
    dict(currencies=(FinancialCurrency("1"), object())),
])
def test_currency_context_is_typed_and_reporting_currency_is_declared(changes):
    with pytest.raises(ContractError):
        validate_fx_invalidation(_request((_event(),), **changes))


def test_reporting_currency_exclusion_uses_the_requests_actual_numeraire():
    assert validate_fx_invalidation(_request((_event(payload=(0, 1)),), reporting_currency=1)) is True
    with pytest.raises(ContractError):
        validate_fx_invalidation(_request((_event(),), reporting_currency=1))


def test_subclasses_lookalikes_and_mutable_event_tapes_are_not_records():
    class EventSubclass(CarryEvent):
        pass

    class BundleSubclass(CarryBundle):
        pass

    class RequestSubclass(FinancialReplayRequest):
        pass

    class CurrencySubclass(FinancialCurrency):
        pass

    event = _event()
    event_fields = {item.name: getattr(event, item.name) for item in fields(event)}
    request = _request((event,))
    request_fields = {item.name: getattr(request, item.name) for item in fields(request) if item.init}
    invalid = (
        _request((EventSubclass(**event_fields),)),
        _request((SimpleNamespace(**event_fields),)),
        _request([event]),
        _request(carry_bundle=BundleSubclass(events=(event,))),
        RequestSubclass(**request_fields),
        _request((event,), currencies=(FinancialCurrency("1"), CurrencySubclass("1"))),
    )
    for candidate in invalid:
        with pytest.raises(ContractError):
            validate_fx_invalidation(candidate)


def test_invalidation_records_are_immutable_and_validation_preserves_all_fields():
    event = _event()
    request = _request((event,))
    original = tuple(getattr(event, item.name) for item in fields(event))
    envelope = FinancialExecutionRequestV1(financial=request)
    assert validate_fx_invalidation(request) is True
    assert envelope.validate() is None
    assert envelope.validate_components() is None
    assert tuple(getattr(event, item.name) for item in fields(event)) == original
    assert request.carry_bundle.events == (event,)
    assert request.fx[1].value == 2.0
    for record, name, value in ((event, "payload", (1, 5)),
                                (request.carry_bundle, "events", ()),
                                (request, "reporting_currency", 1)):
        assert not hasattr(record, "__dict__")
        with pytest.raises(FrozenInstanceError):
            setattr(record, name, value)


def test_tampering_cannot_hide_a_new_requirement_or_a_malformed_event():
    bundle = CarryBundle(events=())
    envelope = FinancialExecutionRequestV1(financial=_request(carry_bundle=bundle))
    event = _event()
    object.__setattr__(bundle, "events", (event,))
    with pytest.raises(ContractError, match="MISSING_REQUIRED_CAPABILITY"):
        envelope.validate()
    object.__setattr__(event, "payload", (1, True))
    with pytest.raises(ContractError):
        validate_fx_invalidation(envelope.financial)
    with pytest.raises(ContractError):
        envelope.validate()


@pytest.mark.parametrize("record_name", ["request", "bundle"])
def test_schema_tampering_is_not_a_valid_integer_version(record_name):
    request = _request((_event(),))
    record = request if record_name == "request" else request.carry_bundle
    object.__setattr__(record, "schema_version", True)
    with pytest.raises(ContractError, match="SCHEMA_VERSION_MISMATCH"):
        validate_fx_invalidation(request)


def test_mapping_envelope_retains_typed_records_and_the_feature_requirement():
    request = _request((_event(),))
    envelope = FinancialExecutionRequestV1(financial=request)
    mapping = dict(schema_version=1, financial=request, handshake=envelope.handshake)
    assert financial_component(mapping) is request
    incomplete = replace(envelope.handshake, required_capabilities=CARRY_CAPS)
    with pytest.raises(ContractError, match="MISSING_REQUIRED_CAPABILITY"):
        FinancialExecutionRequestV1.from_mapping({**mapping, "handshake": incomplete})


@pytest.mark.parametrize("bare", [False, True])
def test_old_descriptor_rejects_feature_requirement_without_any_native_import(bare):
    request = _request((_event(),))
    if bare:
        assert validate_fx_invalidation(request) is True
        handshake = BoundaryHandshakeV1(required_capabilities=(CAPABILITY,))
    else:
        handshake = FinancialExecutionRequestV1(financial=request).handshake
    with pytest.raises(ContractError, match="MISSING_NATIVE_CAPABILITY") as error:
        require_native_boundary(handshake, _reader(CARRY_CAPS))
    assert CAPABILITY in str(error.value)
    with pytest.raises(ContractError, match="SCHEMA_HANDSHAKE_REQUIRED"):
        require_native_boundary(handshake, SimpleNamespace())
    assert require_native_boundary(handshake, _reader(FX_CAPS)) == handshake.fingerprint


def test_positive_only_envelope_still_accepts_the_previous_descriptor():
    request = _request((_event(kind="fx", payload=(1, 100), reference="2.000"),))
    handshake = FinancialExecutionRequestV1(financial=request).handshake
    assert require_native_boundary(handshake, _reader(CARRY_CAPS)) == handshake.fingerprint
