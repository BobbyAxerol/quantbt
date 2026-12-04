"""Bounded metadata-only Packet B checks; never construct or execute accounts."""

from pathlib import Path

from ..packet_native.surface import (
    CAPABILITIES as PACKET_A_CAPABILITIES,
    DESCRIPTOR_FIELDS,
    FRONTIER_GETTERS,
    PARENT_GETTERS,
    _attribute,
    _class_proof,
    _metadata_call,
    _version,
)


CAPABILITIES = (*PACKET_A_CAPABILITIES, "financial_ohlc_controller_v1")
AUDIT_CAPABILITY = "financial_ohlc_controller_audit_v2"
CONTROLLER_GETTERS = ("bar_controller",)


def _descriptor(value, *, audit_budget_v2=False):
    if type(audit_budget_v2) is not bool:
        raise TypeError("audit budget capability choice must be an exact bool")
    expected_capabilities = (*CAPABILITIES, AUDIT_CAPABILITY) if audit_budget_v2 else CAPABILITIES
    expected_keys = {*DESCRIPTOR_FIELDS, "required_capabilities"}
    if type(value) is not dict or len(value) != len(expected_keys):
        raise ValueError("descriptor field count/type mismatch")
    if any(type(key) is not str for key in value) or set(value) != expected_keys:
        raise ValueError("descriptor schema fields mismatch")
    for field, expected in DESCRIPTOR_FIELDS.items():
        _version(value[field], expected, f"descriptor {field}")
    capabilities = value["required_capabilities"]
    if type(capabilities) is not list or len(capabilities) != len(expected_capabilities):
        raise ValueError(f"capabilities must be a list of exactly {len(expected_capabilities)} strings")
    if any(type(item) is not str for item in capabilities):
        raise ValueError("capabilities must contain only strings")
    if len(set(capabilities)) != len(capabilities) or set(capabilities) != set(expected_capabilities):
        raise ValueError("capabilities roster mismatch or duplicate")
    return {**value, "required_capabilities": capabilities.copy()}


def _descriptor_proof(native, *, audit_budget_v2=False):
    first = _metadata_call(native, "q121_boundary_descriptor")
    original = _descriptor(first, audit_budget_v2=audit_budget_v2)
    capabilities = first["required_capabilities"]
    first["request_schema"] = "packet_b_mutation_probe"
    first["packet_b_mutation_probe"] = True
    capabilities[0] = "packet_b_mutation_probe"
    capabilities.append("packet_b_mutation_probe")
    second = _metadata_call(native, "q121_boundary_descriptor")
    if second is first or (type(second) is dict and
                          second.get("required_capabilities") is capabilities):
        raise ValueError("descriptor aliasing across calls")
    if _descriptor(second, audit_budget_v2=audit_budget_v2) != original:
        raise ValueError("descriptor changed after mutation")
    return original


def check_surface(native, core, *, core_origin: Path, audit_budget_v2=False) -> dict:
    """Return metadata/class evidence without constructing objects or reading getters.

    Only API/ABI metadata and the boundary descriptor are called. The caller
    owns import/artifact custody; this function neither imports native nor seals.
    """
    versions = {
        "native": _version(_attribute(native, "__version__"), "0.4.4", "native version"),
        "core": _version(_attribute(core, "__version__"), "1.2.1", "core version"),
        "native_api": _version(_metadata_call(native, "api_version"), "0.4", "native API"),
        "core_abi": _version(_metadata_call(native, "core_abi_version"), "0.5", "core ABI"),
    }
    origin = _attribute(core, "__file__")
    if not isinstance(core_origin, Path) or not isinstance(origin, (str, Path)):
        raise ValueError("core origin must be a filesystem path")
    resolved = Path(origin).resolve()
    if resolved != core_origin.resolve():
        raise ValueError("core origin mismatch")
    descriptor = _descriptor_proof(native, audit_budget_v2=audit_budget_v2)
    classes = {
        "OrderReportFrontierCore": _class_proof(native, "OrderReportFrontierCore", FRONTIER_GETTERS),
        "OrderExecutionOutputCore": _class_proof(native, "OrderExecutionOutputCore", PARENT_GETTERS),
        "FinancialReplayOutputCore": _class_proof(native, "FinancialReplayOutputCore", CONTROLLER_GETTERS),
    }
    return {
        "versions": versions, "core_origin": str(resolved),
        "descriptor": descriptor, "descriptor_copy_isolated": True,
        "classes": classes, "financial_calls": 0,
        "financial_calls_scope": "calls deliberately made by check_surface only",
        "getter_values_checked": False,
        "nonempty_getter_ownership_checked": False,
    }
