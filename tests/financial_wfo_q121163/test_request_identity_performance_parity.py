"""Byte-stream parity with the committed v1 encoder; no financial execution."""
from dataclasses import dataclass, fields, is_dataclass, replace
from decimal import Decimal
import hashlib

import pytest

from quantbt.contracts._shared import ContractError
from quantbt.core.financial_observations import (
    FinancialObservationPlan, FinancialObservationPlanV2,
)
from quantbt.core.financial_replay import (
    FinancialCurrency, FinancialInstrument, FinancialOpeningReservation,
    FinancialOpeningTransferClaim, FinancialOperation, FinancialPrice,
    FinancialReplayRequest,
)
from quantbt.metrics import _financial_wfo_identity as identity_module


def fail(field, message):
    # Independent error construction, not the production encoder's helper.
    raise ContractError("FINANCIAL_WFO_EVIDENCE_INVALID", field, message)


def _original_request_identity(request):
    """Original algorithm from 9281c0db92d05915fb6ec83f17b4dede2888cd51."""
    digest = hashlib.sha256(b"quantbt.financial_wfo.request.v1")
    active = set()

    def part(tag, value):
        data = value.encode("utf-8")
        digest.update(tag + str(len(data)).encode("ascii") + b":" + data)

    def walk(value):
        kind = type(value)
        if value is None:
            part(b"n", "")
        elif kind is bool:
            part(b"b", "1" if value else "0")
        elif kind is int:
            part(b"i", str(value))
        elif kind is float:
            part(b"f", value.hex())
        elif kind is str:
            part(b"s", value)
        elif kind is tuple or is_dataclass(value) and not isinstance(value, type):
            if id(value) in active:
                fail("request_identity", "cyclic request evidence")
            active.add(id(value))
            try:
                if kind is tuple:
                    part(b"t", str(len(value)))
                    for item in value:
                        walk(item)
                else:
                    if (not kind.__module__.startswith("quantbt.core.")
                            or not kind.__dataclass_params__.frozen):
                        fail("request_identity", "unsupported financial request record")
                    part(b"d", kind.__module__ + "." + kind.__qualname__)
                    for descriptor in fields(value):
                        part(b"k", descriptor.name)
                        walk(getattr(value, descriptor.name))
            finally:
                active.remove(id(value))
        else:
            fail("request_identity", "only typed immutable financial fields can bind evidence")

    walk(request)
    return digest.hexdigest()


@pytest.fixture
def captured_streams(monkeypatch):
    original_sha256 = hashlib.sha256
    streams = []

    class RecordingHash:
        def __init__(self, initial):
            self.digest = original_sha256(initial)
            self.stream = bytearray(initial)
            streams.append(self.stream)

        def update(self, data):
            self.stream.extend(data)
            self.digest.update(data)

        def hexdigest(self):
            return self.digest.hexdigest()

    monkeypatch.setattr(identity_module.hashlib, "sha256", RecordingHash)
    return streams


def _assert_parity(value, streams):
    start = len(streams)
    expected = _original_request_identity(value)
    actual = identity_module.request_identity(value)
    assert actual == expected
    assert len(streams) == start + 2
    assert streams[start] == streams[start + 1]
    return actual


def _assert_rejection_parity(value, streams):
    start = len(streams)
    with pytest.raises(ContractError) as expected:
        _original_request_identity(value)
    with pytest.raises(ContractError) as actual:
        identity_module.request_identity(value)
    assert actual.value.code == expected.value.code
    assert actual.value.field == expected.value.field == "request_identity"
    assert str(actual.value) == str(expected.value)
    assert len(streams) == start + 2
    assert streams[start] == streams[start + 1]


@pytest.mark.parametrize("value", [
    None, False, True, 0, 1, -1, 2**130, -(2**130), 10**300,
    "", "ascii:n0:k1:x", "\0\n:\x7f", "caf\u00e9", "e\u0301",
    "\u4e2d\U0001f680", 0.0, -0.0, 1.0, -1.25,
    float.fromhex("0x0.0000000000001p-1022"),
    -float.fromhex("0x0.0000000000001p-1022"),
    float.fromhex("0x1.fffffffffffffp+1023"),
    float("inf"), float("-inf"), float("nan"), -float("nan"), (),
])
def test_primitive_and_utf8_float_edge_streams(value, captured_streams):
    _assert_parity(value, captured_streams)


@pytest.mark.parametrize("zeros", [
    (0.0, -0.0), (-0.0, 0.0), (0.0, -0.0, 0.0, -0.0),
])
def test_float_atom_keys_preserve_signed_zero(zeros, captured_streams):
    _assert_parity(zeros, captured_streams)
    assert identity_module.request_identity(0.0) != identity_module.request_identity(-0.0)
    assert identity_module.request_identity(zeros) != identity_module.request_identity(
        tuple(-value for value in zeros))


def test_mixed_tuple_aliases_reemit_all_fields(captured_streams):
    price = FinancialPrice(-0.0, -1, 0, revision=2, maximum_age_ns=3)
    shared = (None, False, True, 0, 1, 1.0, "1", price, ("\u00e9",))
    aliased = (shared, (shared, price), shared, (), float("nan"), float("inf"))
    copied = tuple(list(shared))
    detached = (shared, (copied, replace(price)), copied, (), float("nan"), float("inf"))
    assert _assert_parity(aliased, captured_streams) == _assert_parity(detached, captured_streams)


def test_primitive_type_tags_and_tuple_boundaries_do_not_alias(captured_streams):
    values = (None, False, True, 0, 1, 0.0, -0.0, 1.0, "0", "1", (),
              (1, 2), ((1,), 2), (1, (2,)), ((1, 2),))
    hashes = [_assert_parity(value, captured_streams) for value in values]
    assert len(set(hashes)) == len(values)


def test_atom_cache_saturation_and_encoded_length_boundaries(captured_streams):
    unique = tuple(f"atom-{index}" for index in range(4100))
    lengths = tuple("x" * size for size in (250, 251, 252, 256, 257, 1024))
    utf8 = tuple("\u20ac" * size for size in (83, 84, 256))
    _assert_parity((lengths, utf8, lengths, utf8), captured_streams)
    _assert_parity((unique, lengths, utf8, unique[:8], lengths, utf8,
                    0.0, -0.0, float("nan")), captured_streams)


def _tiny_request(plan_type=FinancialObservationPlan):
    price = FinancialPrice(1.25, -2, -1, revision=3, maximum_age_ns=4)
    original = FinancialOperation(1, 2, "fee", (0, 1), -2, -1,
        price="1.250", fees=((0, 0, -1),), resources=((0, 2),),
        reservation_id=7, causation_id=8, correlation_id=9,
        definition_revision=10, revision=11)
    correction = FinancialOperation(3, 4, "correction", (), 0, 0,
                                    replacement=original)
    return FinancialReplayRequest(
        accounts=(0, 1), currencies=(FinancialCurrency("0.01", principal_limit=100),),
        operations=(original, correction, original), as_of=2, reporting_currency=0,
        fx=(price,), instruments=(FinancialInstrument(0, "0.001", "2"),),
        opening_balances=((0, 0, (100, 0, 0, 0, 0, 0, 0)),),
        opening_positions=((0, 0, 1, -0.0, 0),),
        opening_reservations=(FinancialOpeningReservation(7, 0, 8, 9, ((0, 2),)),),
        opening_transfer_claims=(FinancialOpeningTransferClaim(1, 0, 1, 0, 2),),
        marks=(price, None), haircuts=(0.0, -0.0), locked_collateral=(False, True),
        profile_revision=12, observation_plan=plan_type(opening_at=0,
            grid_times=(1, 2), capture_events=False, maximum_snapshots=4),
    )


@pytest.mark.parametrize("plan_type", [FinancialObservationPlan, FinancialObservationPlanV2])
def test_real_tiny_core_requests(plan_type, captured_streams):
    request = _tiny_request(plan_type)
    _assert_parity(request, captured_streams)
    _assert_parity((request, request.operations, request.fx, request), captured_streams)


@pytest.mark.parametrize("name", [field.name for field in fields(FinancialReplayRequest)])
def test_every_request_field_is_read_on_every_call(name, captured_streams):
    request = _tiny_request()
    before = _assert_parity(request, captured_streams)
    value = getattr(request, name)
    if type(value) is int:
        changed = value + 1
    elif type(value) is str:
        changed = value + "!"
    elif type(value) is tuple:
        changed = value + (None,)
    elif value is None:
        changed = 1
    else:
        changed = None
    # Deliberately corrupt even init=False fields to expose any digest shortcut.
    object.__setattr__(request, name, changed)
    assert _assert_parity(request, captured_streams) != before


def test_layout_is_discovered_once_per_kind_per_call(monkeypatch, captured_streams):
    calls = []

    def counted_fields(value):
        calls.append(type(value))
        return fields(value)

    monkeypatch.setattr(identity_module, "fields", counted_fields)
    price = FinancialPrice(1.0, 0, 0)
    values = (price, replace(price, value=-0.0), price,
              FinancialCurrency("1"), FinancialCurrency("0.01"))
    _assert_parity(values, captured_streams)
    assert calls == [FinancialPrice, FinancialCurrency]
    _assert_parity(values, captured_streams)
    assert calls == [FinancialPrice, FinancialCurrency] * 2


@dataclass(frozen=True)
class ForeignFrozen:
    value: object = 1


@dataclass
class MutableCore:
    __module__ = "quantbt.core.identity_parity"
    value: object = 1


class IntSubclass(int):
    pass


class FloatSubclass(float):
    pass


class StrSubclass(str):
    pass


class TupleSubclass(tuple):
    pass


@pytest.mark.parametrize("value", [
    [], {}, set(), frozenset(), b"bytes", bytearray(b"bytes"), Decimal("1"),
    object(), ForeignFrozen(), MutableCore(), ForeignFrozen, FinancialPrice,
    IntSubclass(1), FloatSubclass(1.0), StrSubclass("x"), TupleSubclass((1,)),
])
def test_unsupported_or_mutable_values_reject_identically(value, captured_streams):
    _assert_rejection_parity(value, captured_streams)
    _assert_rejection_parity((FinancialPrice(1.0, 0, 0), value), captured_streams)


def test_cached_record_layout_does_not_skip_mutable_child(captured_streams):
    good = FinancialOperation(1, 2, "fee", (0,), 0, 0)
    bad = replace(good, payload=[0])
    _assert_rejection_parity((good, bad), captured_streams)
    _assert_parity(good, captured_streams)


@pytest.mark.parametrize("shape", ["self", "mutual", "tuple"])
def test_active_path_cycles_reject_identically(shape, captured_streams):
    operation = FinancialOperation(1, 2, "fee", (0,), 0, 0)
    if shape == "self":
        replacement = operation
    elif shape == "tuple":
        replacement = (operation,)
    else:
        replacement = replace(operation, operation_id=3, replacement=operation)
    object.__setattr__(operation, "replacement", replacement)
    _assert_rejection_parity(operation, captured_streams)
    _assert_parity(replace(operation, replacement=None), captured_streams)


def test_invalid_utf8_rejects_without_changing_prior_stream(captured_streams):
    value = ("valid", "\ud800")
    start = len(captured_streams)
    with pytest.raises(UnicodeEncodeError) as expected:
        _original_request_identity(value)
    with pytest.raises(UnicodeEncodeError) as actual:
        identity_module.request_identity(value)
    assert actual.value.args == expected.value.args
    assert captured_streams[start] == captured_streams[start + 1]
