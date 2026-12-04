"""Bounded metadata-only Packet A checks; never construct or execute accounts."""

import inspect
from pathlib import Path


DESCRIPTOR_FIELDS = {
    "request_schema": "quantbt.execution_request.q121.v1",
    "result_schema": "quantbt.execution_result.q121.v1",
    "instrument_schema": "quantbt.instrument_definition.v1",
    "data_schema": "quantbt.data_capability_manifest.v1",
    "numeric_policy": "quantbt.numeric_policy.v1",
    "native_api": "0.4",
    "core_abi": "0.5",
}
CAPABILITIES = (
    "financial_envelope_v1", "financial_account_v1", "financial_carry_v1",
    "financial_products_v1", "financial_risk_v1", "order_execution_v1",
    "order_recorded_reports_v1", "financial_observations_v1",
    "order_effective_rules_v1", "liquidity_execution_v1", "order_algorithms_v1",
    "package_execution_v1", "historical_funding_entitlement_v1",
    "order_risk_observations_v1", "financial_observation_budget_v2",
    "financial_fx_invalidation_v1", "order_business_responses_v1",
    "order_report_frontiers_v1", "order_protective_expiry_v1",
)
FRONTIER_GETTERS = (
    "schema_version", "event_id", "report_id", "at", "microstep", "phase",
    "actor", "clocks", "dispatch_clocks", "committed_operation_id",
    "balances", "known_balances", "positions", "known_positions", "orders",
    "policies", "children", "order_requests", "order_terminals",
)
PARENT_GETTERS = ("business_responses", "report_frontiers")


def _attribute(owner, name):
    try:
        return inspect.getattr_static(owner, name)
    except AttributeError as exc:
        raise ValueError(f"missing surface attribute: {name}") from exc


def _version(value, expected, label):
    if type(value) is not str or value != expected:
        raise ValueError(f"unsupported {label}; expected {expected}")
    return value


def _metadata_call(native, name):
    function = _attribute(native, name)
    if not callable(function):
        raise ValueError(f"metadata function is not callable: {name}")
    return function()


def _descriptor(value):
    expected_keys = {*DESCRIPTOR_FIELDS, "required_capabilities"}
    if type(value) is not dict or len(value) != len(expected_keys):
        raise ValueError("descriptor field count/type mismatch")
    if any(type(key) is not str for key in value) or set(value) != expected_keys:
        raise ValueError("descriptor schema fields mismatch")
    for field, expected in DESCRIPTOR_FIELDS.items():
        _version(value[field], expected, f"descriptor {field}")
    capabilities = value["required_capabilities"]
    if type(capabilities) is not list or len(capabilities) != len(CAPABILITIES):
        raise ValueError("capabilities must be a list of exactly 19 strings")
    if any(type(item) is not str for item in capabilities):
        raise ValueError("capabilities must contain only strings")
    if len(set(capabilities)) != len(capabilities) or set(capabilities) != set(CAPABILITIES):
        raise ValueError("capabilities roster mismatch or duplicate")
    return {**value, "required_capabilities": capabilities.copy()}


def _descriptor_proof(native):
    first = _metadata_call(native, "q121_boundary_descriptor")
    original = _descriptor(first)
    capabilities = first["required_capabilities"]
    first["request_schema"] = "packet_a_mutation_probe"
    first["packet_a_mutation_probe"] = True
    capabilities[0] = "packet_a_mutation_probe"
    capabilities.append("packet_a_mutation_probe")
    second = _metadata_call(native, "q121_boundary_descriptor")
    if second is first or (type(second) is dict and
                          second.get("required_capabilities") is capabilities):
        raise ValueError("descriptor aliasing across calls")
    if _descriptor(second) != original:
        raise ValueError("descriptor changed after mutation")
    return original


def _class_proof(native, name, getters):
    cls = _attribute(native, name)
    if not inspect.isclass(cls):
        raise ValueError(f"surface is not a class: {name}")
    descriptors = {}
    for getter in getters:
        descriptor = _attribute(cls, getter)
        if not inspect.isdatadescriptor(descriptor):
            raise ValueError(f"not a data descriptor: {name}.{getter}")
        descriptors[getter] = {
            "is_data_descriptor": True,
            "descriptor_type": type(descriptor).__name__,
        }
    return {"is_class": True, "descriptor_count": len(descriptors),
            "descriptors": descriptors}


def check_surface(native, core, *, core_origin: Path) -> dict:
    """Return metadata/class evidence, not getter values or engine-wide counters.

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
    descriptor = _descriptor_proof(native)
    classes = {
        "OrderReportFrontierCore": _class_proof(native, "OrderReportFrontierCore", FRONTIER_GETTERS),
        "OrderExecutionOutputCore": _class_proof(native, "OrderExecutionOutputCore", PARENT_GETTERS),
    }
    return {
        "versions": versions, "core_origin": str(resolved),
        "descriptor": descriptor, "descriptor_copy_isolated": True,
        "classes": classes, "financial_calls": 0,
        "financial_calls_scope": "calls deliberately made by check_surface only",
        "getter_values_checked": False,
        "nonempty_getter_ownership_checked": False,
    }
