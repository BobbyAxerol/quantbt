"""Independent boundary schemas; a version label alone grants no native capability."""

from __future__ import annotations

from dataclasses import dataclass

from ._shared import ContractError, content_digest, require_identifier


@dataclass(frozen=True)
class BoundaryHandshakeV1:
    request_schema: str = "quantbt.execution_request.q121.v1"
    result_schema: str = "quantbt.execution_result.q121.v1"
    instrument_schema: str = "quantbt.instrument_definition.v1"
    data_schema: str = "quantbt.data_capability_manifest.v1"
    numeric_policy: str = "quantbt.numeric_policy.v1"
    native_api: str = "0.4"
    core_abi: str = "0.5"
    required_capabilities: tuple[str, ...] = ()

    def __post_init__(self):
        for name in ("request_schema", "result_schema", "instrument_schema", "data_schema",
                     "numeric_policy", "native_api", "core_abi"):
            require_identifier(getattr(self, name), name)
        caps = tuple(sorted(self.required_capabilities))
        for cap in caps:
            require_identifier(cap, "required_capabilities")
        if len(caps) != len(set(caps)):
            raise ContractError("DUPLICATE_CAPABILITY", "required_capabilities", "capabilities must be unique")
        object.__setattr__(self, "required_capabilities", caps)

    @property
    def fingerprint(self):
        return content_digest(self)

    def require_reader(self, reader):
        if not isinstance(reader, BoundaryHandshakeV1):
            raise ContractError("SCHEMA_HANDSHAKE_REQUIRED", "native_reader",
                                "legacy native has no Q121 handshake; do not infer support from package version")
        for field in ("request_schema", "result_schema", "instrument_schema", "data_schema",
                      "numeric_policy", "native_api", "core_abi"):
            if getattr(self, field) != getattr(reader, field):
                raise ContractError("SCHEMA_VERSION_MISMATCH", field, "reader and request versions differ",
                                    details={"requested": getattr(self, field), "reader": getattr(reader, field)})
        missing = sorted(set(self.required_capabilities) - set(reader.required_capabilities))
        if missing:
            raise ContractError("MISSING_NATIVE_CAPABILITY", "required_capabilities", ", ".join(missing))
        return self.fingerprint


def require_native_boundary(request, native_module):
    """Read only the module's explicit descriptor; do not fabricate one for 0.4.3."""
    method = getattr(native_module, "q121_boundary_descriptor", None)
    if not callable(method):
        return request.require_reader(None)
    value = method()
    if not isinstance(value, dict):
        raise ContractError("INVALID_NATIVE_DESCRIPTOR", "native_reader", "expected a strict handshake object")
    if set(value) != set(BoundaryHandshakeV1.__dataclass_fields__):
        raise ContractError("INVALID_NATIVE_DESCRIPTOR", "native_reader", "descriptor must explicitly declare every schema/API/ABI/capability field")
    try:
        reader = BoundaryHandshakeV1(**value)
    except (TypeError, ValueError) as error:
        raise ContractError("INVALID_NATIVE_DESCRIPTOR", "native_reader", str(error)) from error
    return request.require_reader(reader)


def read_known_request_schema(schema: str, *, required_capabilities=()):
    """Known legacy readers remain explicit; downgrade cannot erase new semantics."""
    if schema not in ("prepared-execution-v2", "quantbt.execution_request.q121.v1"):
        raise ContractError("SCHEMA_VERSION_MISMATCH", "request_schema", f"unsupported schema {schema!r}")
    if schema == "prepared-execution-v2" and required_capabilities:
        raise ContractError("SEMANTIC_DOWNGRADE", "required_capabilities", "legacy plan cannot retain Q121 requirements")
    return schema


@dataclass(frozen=True)
class ChartFieldContractV1:
    name: str
    unit: str
    numeraire: str
    account_id: str
    instrument_id: str
    value_role: str
    clock: str
    validity: str

    def __post_init__(self):
        for name in ("name", "unit", "numeraire", "account_id", "instrument_id"):
            require_identifier(getattr(self, name), name)
        if self.value_role not in ("native_risk", "reporting_view", "execution"):
            raise ContractError("CHART_VALUE_ROLE", "value_role", "native risk and reporting views are distinct")
        if self.clock not in ("event_time", "available_at", "effective_at"):
            raise ContractError("CHART_CLOCK", "clock", "declare the field's clock")
        if self.validity not in ("valid", "missing", "modeled", "stale"):
            raise ContractError("CHART_VALIDITY", "validity", "explicit validity required")
