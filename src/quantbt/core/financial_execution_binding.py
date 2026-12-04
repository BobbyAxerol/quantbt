"""Bind a request around its original execution, not a free request/result pair.

This trusted-Python provenance is neither a native financial outcome population
nor authentication of caller-supplied facts, callbacks or venue observations.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import hashlib

from .financial_audit import FinancialAuditedReplayRequestV2, required_capabilities
from .financial_outcome_pages import _decode, _encode, _metadata
from .outcome_source import OutcomeInvalid


_SCHEMA = "quantbt.financial.execution_binding.v1"
_STATUS = "BOUND_ACTUAL_EXECUTION_NOT_OUTCOME_POPULATION"
METADATA_KEYS = frozenset(
    (
        "financial_execution_binding_v1",
        "financial_execution_binding_v2",
        "financial_execution_binding_status",
        "financial_execution_binding_reason",
    )
)


def _request_identity(value):
    from ..metrics._financial_wfo_identity import request_identity

    return request_identity(value)


def _sha(value, label):
    if (
        type(value) is not str
        or len(value) != 64
        or any(c not in "0123456789abcdef" for c in value)
    ):
        raise OutcomeInvalid("exact SHA256 financial binding required: " + label)


def _integer(value, label, minimum=-(1 << 63), maximum=(1 << 63) - 1):
    if type(value) is not int or not minimum <= value <= maximum:
        raise OutcomeInvalid("exact financial binding integer required: " + label)


def _digest(value):
    return hashlib.sha256(_encode(value)).hexdigest()


def _component(request):
    from .financial_transport import FinancialExecutionRequestV1, financial_component

    envelope = (
        FinancialExecutionRequestV1.from_mapping(request)
        if type(request) is dict
        else request
    )
    component = financial_component(envelope)
    if not isinstance(component, FinancialAuditedReplayRequestV2):
        return None, None
    required_capabilities(component)
    transport = (
        envelope.handshake.fingerprint
        if type(envelope) is FinancialExecutionRequestV1
        else None
    )
    return component, transport


@dataclass(frozen=True, slots=True, kw_only=True)
class FinancialRequestBindingV1:
    request_identity: str
    transport_identity: str | None
    opening_ns: int
    closing_ns: int
    profile_revision: int
    identity: str = field(init=False)

    def __post_init__(self):
        self._fields()
        object.__setattr__(self, "identity", _digest(self._payload()))

    def _fields(self):
        if type(self) is not FinancialRequestBindingV1:
            raise OutcomeInvalid("exact financial request binding V1 required")
        _sha(self.request_identity, "request")
        if self.transport_identity is not None:
            _sha(self.transport_identity, "transport")
        _integer(self.opening_ns, "opening")
        _integer(self.closing_ns, "closing")
        _integer(self.profile_revision, "profile revision", 0, (1 << 64) - 1)
        if self.opening_ns > self.closing_ns:
            raise OutcomeInvalid("financial binding opening exceeds closing horizon")

    def _payload(self):
        return dict(
            schema=_SCHEMA,
            role="BEFORE_ORIGINAL_EXECUTION",
            request_identity=self.request_identity,
            transport_identity=self.transport_identity,
            opening_ns=self.opening_ns,
            closing_ns=self.closing_ns,
            profile_revision=self.profile_revision,
        )

    def validate(self):
        self._fields()
        _sha(self.identity, "before witness")
        if _digest(self._payload()) != self.identity:
            raise OutcomeInvalid("financial request binding identity mismatch")

    def validate_request(self, request):
        self.validate()
        component, transport = _component(request)
        if (
            component is None
            or transport != self.transport_identity
            or component.audit_plan.opening_at != self.opening_ns
            or component.as_of != self.closing_ns
            or component.profile_revision != self.profile_revision
            or _request_identity(component) != self.request_identity
        ):
            raise OutcomeInvalid("financial request changed across original execution")

    def to_metadata(self):
        self.validate()
        return dict(
            self._payload(),
            identity=self.identity,
            authority="REQUEST_CONTENT_NOT_ACCOUNT_SUCCESS_OR_CALLBACK_AUTHENTICATION",
        )

    def __reduce__(self):
        self.validate()
        return (
            _restore_request,
            (
                dict(
                    request_identity=self.request_identity,
                    transport_identity=self.transport_identity,
                    opening_ns=self.opening_ns,
                    closing_ns=self.closing_ns,
                    profile_revision=self.profile_revision,
                ),
                self.identity,
            ),
        )


def _restore_request(values, identity):
    result = FinancialRequestBindingV1(**values)
    if type(identity) is not str or result.identity != identity:
        raise OutcomeInvalid("transported financial request binding identity mismatch")
    return result


@dataclass(frozen=True, slots=True, kw_only=True)
class FinancialExecutedBindingV1:
    request: FinancialRequestBindingV1
    audit_header_json: bytes
    result_identity: str = field(init=False)

    def __post_init__(self):
        self._fields()
        object.__setattr__(self, "result_identity", _digest(self._payload()))

    def _fields(self):
        if (
            type(self) is not FinancialExecutedBindingV1
            or type(self.request) is not FinancialRequestBindingV1
        ):
            raise OutcomeInvalid("exact financial executed binding V1 required")
        self.request.validate()
        header = _decode(self.audit_header_json)
        _metadata(header)
        if (
            header["declared_opening_at"] != self.request.opening_ns
            or header["requested_as_of"] != self.request.closing_ns
            or header["profile_revision"] != self.request.profile_revision
        ):
            raise OutcomeInvalid(
                "actual financial audit header differs from executed request scope"
            )
        return header

    def _payload(self):
        return dict(
            schema=_SCHEMA,
            role="AFTER_ORIGINAL_EXECUTION",
            status=_STATUS,
            request_binding_identity=self.request.identity,
            audit_header_identity=hashlib.sha256(self.audit_header_json).hexdigest(),
        )

    def validate(self):
        self._fields()
        _sha(self.result_identity, "executed witness")
        if _digest(self._payload()) != self.result_identity:
            raise OutcomeInvalid("financial executed binding identity mismatch")

    def validate_native(self, native):
        self.validate()
        header = _read_native(native)
        if _encode(header) != self.audit_header_json:
            raise OutcomeInvalid(
                "financial native owner/header differs from executed binding"
            )

    def to_metadata(self):
        self.validate()
        header = self._fields()
        return dict(
            self._payload(),
            result_identity=self.result_identity,
            request=self.request.to_metadata(),
            account_owner=header["account_owner"],
            account_generation=header["account_generation"],
            capture_status=header["capture_status"],
            financial_status=header["financial_status"],
            outcome_population_qualified=False,
        )

    def __reduce__(self):
        self.validate()
        return (
            _restore_executed,
            (self.request, self.audit_header_json, self.result_identity),
        )


def _restore_executed(request, header, identity):
    result = FinancialExecutedBindingV1(request=request, audit_header_json=header)
    if type(identity) is not str or result.result_identity != identity:
        raise OutcomeInvalid("transported financial executed binding identity mismatch")
    return result


def is_executed_financial_binding(value):
    if type(value) is FinancialExecutedBindingV1:
        return True
    from .financial_stream_binding import FinancialExecutedBindingV2
    return type(value) is FinancialExecutedBindingV2


def executed_financial_binding(metadata):
    from collections.abc import Mapping
    if not isinstance(metadata, Mapping):
        return None
    first = metadata.get("financial_execution_binding_v1")
    second = metadata.get("financial_execution_binding_v2")
    if first is not None and second is not None:
        raise OutcomeInvalid("conflicting V1 and V2 financial execution bindings")
    return second if second is not None else first


def prepare_financial_binding(request):
    """Called before execution; legacy V1 does not hash or read a native owner."""
    component, transport = _component(request)
    if component is None:
        return None
    return FinancialRequestBindingV1(
        request_identity=_request_identity(component),
        transport_identity=transport,
        opening_ns=component.audit_plan.opening_at,
        closing_ns=component.as_of,
        profile_revision=component.profile_revision,
    )


def _read_native(native):
    reader = getattr(native, "financial_audit_metadata_v1", None)
    if not callable(reader):
        raise OutcomeInvalid(
            "executed native owner lacks retained financial audit header"
        )
    # Detach before consulting another property; do not trust later mutations.
    header = _decode(_encode(reader()))
    _metadata(header)
    status = getattr(native, "status", None)
    if type(status) is not str or status != header["financial_status"]:
        raise OutcomeInvalid(
            "native financial status and retained audit header disagree"
        )
    return header


def complete_financial_binding(request, native, binding):
    """Validate the original once-only run; preserve its owner on any error."""
    try:
        if type(binding) is not FinancialRequestBindingV1:
            raise OutcomeInvalid("typed before-execution financial binding required")
        binding.validate_request(request)
        header = _read_native(native)
        binding.validate_request(request)
        return FinancialExecutedBindingV1(
            request=binding, audit_header_json=_encode(header)
        )
    except BaseException as error:
        try:
            if getattr(error, "quantbt_financial_partial", None) is None:
                setattr(error, "quantbt_financial_partial", native)
        except BaseException as capture_error:
            try:
                BaseException.add_note(
                    error,
                    "financial binding retained-owner attachment failed: "
                    + type(capture_error).__name__,
                )
            except BaseException:
                pass
        raise
