"""Synthetic Packet B surface witnesses; no native imports or runtime instances."""

import json
from pathlib import Path
from types import ModuleType

import pytest

from tools.q121_runtime.controller_native import surface
from tools.q121_runtime.packet_native import surface as packet_surface


CLASS_GETTERS = (
    ("OrderReportFrontierCore", surface.FRONTIER_GETTERS),
    ("OrderExecutionOutputCore", surface.PARENT_GETTERS),
    ("FinancialReplayOutputCore", surface.CONTROLLER_GETTERS),
)


def forbidden(*args, **kwargs):
    raise AssertionError("financial call, construction or getter is forbidden")


def descriptor():
    return {**surface.DESCRIPTOR_FIELDS,
            "required_capabilities": list(surface.CAPABILITIES)}


def fake_modules(origin):
    native = ModuleType("fake_native")
    core = ModuleType("fake_core")
    native.__version__, core.__version__ = "0.4.4", "1.2.1"
    core.__file__ = str(origin)
    native.api_version = lambda: "0.4"
    native.core_abi_version = lambda: "0.5"
    native.q121_boundary_descriptor = descriptor
    for name, getters in CLASS_GETTERS:
        attributes = {getter: property(forbidden) for getter in getters}
        native.__dict__[name] = type(name, (), {**attributes, "__new__": forbidden})
    for owner in (native, core):
        for name in ("execute", "execute_financial", "execute_orders", "session",
                     "FinancialExecutionSessionCore", "execute_q121"):
            setattr(owner, name, forbidden)
        owner.__getattr__ = forbidden
    return native, core


@pytest.fixture
def modules():
    origin = Path(__file__).resolve().with_name("fake_controller_core.py")
    native, core = fake_modules(origin)
    return native, core, origin


def check(modules):
    native, core, origin = modules
    return surface.check_surface(native, core, core_origin=origin)


def test_exact_packet_b_roster_preserves_packet_a_contracts():
    assert len(packet_surface.CAPABILITIES) == 19
    assert surface.CAPABILITIES == (*packet_surface.CAPABILITIES,
                                    "financial_ohlc_controller_v1")
    assert len(surface.CAPABILITIES) == len(set(surface.CAPABILITIES)) == 20
    assert surface.DESCRIPTOR_FIELDS == {
        "request_schema": "quantbt.execution_request.q121.v1",
        "result_schema": "quantbt.execution_result.q121.v1",
        "instrument_schema": "quantbt.instrument_definition.v1",
        "data_schema": "quantbt.data_capability_manifest.v1",
        "numeric_policy": "quantbt.numeric_policy.v1",
        "native_api": "0.4",
        "core_abi": "0.5",
    }
    assert surface.FRONTIER_GETTERS == packet_surface.FRONTIER_GETTERS
    assert surface.PARENT_GETTERS == ("business_responses", "report_frontiers")
    assert surface.CONTROLLER_GETTERS == ("bar_controller",)


def test_versioned_audit_surface_requires_exact_new_capability(modules):
    native, core, origin = modules
    with pytest.raises(ValueError, match="exactly 21"):
        surface.check_surface(native, core, core_origin=origin, audit_budget_v2=True)
    native.q121_boundary_descriptor = lambda: {
        **descriptor(), "required_capabilities": [*surface.CAPABILITIES, surface.AUDIT_CAPABILITY],
    }
    proof = surface.check_surface(native, core, core_origin=origin, audit_budget_v2=True)
    assert proof["descriptor"]["required_capabilities"][-1] == surface.AUDIT_CAPABILITY
    assert proof["financial_calls"] == 0
    with pytest.raises(ValueError, match="exactly 20"):
        check(modules)
    with pytest.raises(TypeError, match="exact bool"):
        surface.check_surface(native, core, core_origin=origin, audit_budget_v2=1)


def test_complete_json_proof_without_construction_getters_or_finance(modules):
    native, _, origin = modules
    calls = []

    def capture():
        result = descriptor()
        calls.append(result)
        return result

    native.q121_boundary_descriptor = capture
    proof = check(modules)
    assert len(calls) == 2
    assert proof["versions"] == {
        "native": "0.4.4", "core": "1.2.1", "native_api": "0.4", "core_abi": "0.5",
    }
    assert proof["core_origin"] == str(origin)
    assert proof["descriptor"] == descriptor() == calls[1]
    assert calls[0] != descriptor()
    assert proof["descriptor"] is not calls[0]
    assert proof["descriptor"] is not calls[1]
    assert proof["descriptor"]["required_capabilities"] is not calls[0]["required_capabilities"]
    assert proof["descriptor"]["required_capabilities"] is not calls[1]["required_capabilities"]
    assert proof["financial_calls"] == 0
    assert proof["financial_calls_scope"] == "calls deliberately made by check_surface only"
    assert proof["descriptor_copy_isolated"] is True
    assert proof["getter_values_checked"] is False
    assert proof["nonempty_getter_ownership_checked"] is False
    assert list(proof["classes"]) == [name for name, _ in CLASS_GETTERS]
    for name, getters in CLASS_GETTERS:
        actual = proof["classes"][name]
        assert actual["is_class"] is True
        assert actual["descriptor_count"] == len(getters)
        assert list(actual["descriptors"]) == list(getters)
        assert actual["descriptors"] == {
            getter: {"is_data_descriptor": True, "descriptor_type": "property"}
            for getter in getters
        }
    assert json.loads(json.dumps(proof)) == proof
    calls[1]["request_schema"] = "external mutation"
    calls[1]["required_capabilities"].clear()
    assert proof["descriptor"] == descriptor()
    proof["descriptor"]["required_capabilities"].clear()
    assert native.q121_boundary_descriptor() == descriptor()


def test_old_19_capability_wheel_rejected_before_class_inspection(modules):
    native = modules[0]
    native.q121_boundary_descriptor = lambda: {
        **descriptor(), "required_capabilities": list(packet_surface.CAPABILITIES),
    }
    del native.FinancialReplayOutputCore
    with pytest.raises(ValueError, match="exactly 20"):
        check(modules)


@pytest.mark.parametrize("owner,attribute,value", [
    (0, "__version__", "0.4.3"), (1, "__version__", "1.2.0"),
    (0, "__version__", 0.44), (1, "__version__", None),
    (0, "api_version", lambda: "0.3"),
    (0, "core_abi_version", lambda: "0.4"),
    (0, "api_version", lambda: 0.4), (0, "core_abi_version", lambda: None),
    (0, "api_version", "0.4"), (0, "core_abi_version", "0.5"),
    (0, "q121_boundary_descriptor", {}),
])
def test_invalid_versions_or_noncallable_metadata_rejected(modules, owner, attribute, value):
    setattr(modules[owner], attribute, value)
    if attribute != "q121_boundary_descriptor":
        modules[0].q121_boundary_descriptor = forbidden
    with pytest.raises(ValueError):
        check(modules)


@pytest.mark.parametrize("owner,attribute", [
    (0, "__version__"), (1, "__version__"), (1, "__file__"),
    (0, "api_version"), (0, "core_abi_version"), (0, "q121_boundary_descriptor"),
])
def test_missing_metadata_never_uses_dynamic_fallback(modules, owner, attribute):
    delattr(modules[owner], attribute)
    with pytest.raises(ValueError, match="missing surface attribute"):
        check(modules)


def test_expected_origin_must_be_a_path(modules):
    native, core, origin = modules
    native.q121_boundary_descriptor = forbidden
    with pytest.raises(ValueError, match="origin"):
        surface.check_surface(native, core, core_origin=str(origin))


@pytest.mark.parametrize("kind", ["wrong_string", "wrong_path", "none", "number"])
def test_wrong_or_invalid_origin_rejected_before_descriptor(modules, kind):
    native, core, origin = modules
    values = {"wrong_string": str(origin.with_name("other_core.py")),
              "wrong_path": origin.with_name("other_core.py"), "none": None, "number": 123}
    core.__file__ = values[kind]
    native.q121_boundary_descriptor = forbidden
    with pytest.raises(ValueError, match="origin"):
        check(modules)


@pytest.mark.parametrize("as_path", [False, True])
def test_origin_compares_resolved_paths(modules, as_path):
    _, core, origin = modules
    alternate = origin.parent / "unused" / ".." / origin.name
    core.__file__ = alternate if as_path else str(alternate)
    assert check(modules)["core_origin"] == str(origin)


@pytest.mark.parametrize("field", tuple(surface.DESCRIPTOR_FIELDS))
@pytest.mark.parametrize("value", ["wrong", None, 1])
def test_each_descriptor_version_is_exact(modules, field, value):
    modules[0].q121_boundary_descriptor = lambda: {**descriptor(), field: value}
    with pytest.raises(ValueError, match="descriptor"):
        check(modules)


@pytest.mark.parametrize("kind", ["missing", "extra", "renamed", "nonstring_key", "not_dict"])
def test_descriptor_schema_and_field_counts_rejected(modules, kind):
    value = descriptor()
    if kind in ("missing", "renamed", "nonstring_key"):
        value.pop("request_schema")
    if kind in ("extra", "renamed"):
        value["unknown"] = "unexpected"
    if kind == "nonstring_key":
        value[1] = "unexpected"
    if kind == "not_dict":
        value = list(value.items())
    modules[0].q121_boundary_descriptor = lambda: value
    with pytest.raises(ValueError, match="descriptor"):
        check(modules)


@pytest.mark.parametrize("kind", ["short", "long", "duplicate", "unknown", "tuple", "nonstring"])
def test_capability_type_count_uniqueness_and_exact_roster(modules, kind):
    caps = list(surface.CAPABILITIES)
    if kind == "short":
        caps.pop(0)
    elif kind == "long":
        caps.append("extra")
    elif kind == "duplicate":
        caps[-1] = caps[0]
    elif kind == "unknown":
        caps[-1] = "unknown"
    elif kind == "tuple":
        caps = tuple(caps)
    else:
        caps[-1] = 1
    modules[0].q121_boundary_descriptor = lambda: {**descriptor(), "required_capabilities": caps}
    with pytest.raises(ValueError, match="capabilities"):
        check(modules)


@pytest.mark.parametrize("name,getter", [
    (name, getter) for name, getters in CLASS_GETTERS for getter in getters
])
@pytest.mark.parametrize("kind", ["missing", "method", "nondata", "plain"])
def test_every_required_descriptor_rejects_missing_or_nondata(modules, name, getter, kind):
    cls = getattr(modules[0], name)
    if kind == "missing":
        delattr(cls, getter)
    elif kind == "method":
        setattr(cls, getter, forbidden)
    elif kind == "plain":
        setattr(cls, getter, None)
    else:
        nondata = type("NonData", (), {"__get__": forbidden})
        setattr(cls, getter, nondata())
    with pytest.raises(ValueError, match="attribute|data descriptor"):
        check(modules)


@pytest.mark.parametrize("name", [name for name, _ in CLASS_GETTERS])
@pytest.mark.parametrize("kind", ["missing", "not_class"])
def test_missing_or_nonclass_surface_rejected(modules, name, kind):
    if kind == "missing":
        delattr(modules[0], name)
    else:
        setattr(modules[0], name, forbidden)
    with pytest.raises(ValueError, match="attribute|not a class"):
        check(modules)


@pytest.mark.parametrize("kind", ["dict", "list", "restored_dict", "restored_list"])
def test_descriptor_or_capability_aliasing_rejected(modules, kind):
    shared = descriptor()
    capabilities = shared["required_capabilities"]

    def aliased():
        if kind.startswith("restored"):
            capabilities[:] = surface.CAPABILITIES
            shared.clear()
            shared.update(descriptor(), required_capabilities=capabilities)
        if kind.endswith("list"):
            return {**descriptor(), "required_capabilities": capabilities}
        return shared

    modules[0].q121_boundary_descriptor = aliased
    with pytest.raises(ValueError, match="aliasing"):
        check(modules)


def test_second_descriptor_must_preserve_original_order_and_values(modules):
    calls = []

    def changing():
        value = descriptor()
        if calls:
            value["required_capabilities"].reverse()
        calls.append(True)
        return value

    modules[0].q121_boundary_descriptor = changing
    with pytest.raises(ValueError, match="changed after mutation"):
        check(modules)


@pytest.mark.parametrize("kind", ["schema", "capabilities", "extra"])
def test_mutation_propagation_without_identity_alias_is_rejected(modules, kind):
    first = None

    def leaking():
        nonlocal first
        if first is None:
            first = descriptor()
            return first
        value = descriptor()
        if kind == "schema":
            value["request_schema"] = first["request_schema"]
        elif kind == "capabilities":
            value["required_capabilities"] = first["required_capabilities"].copy()
        else:
            value.update(first)
            value["required_capabilities"] = first["required_capabilities"].copy()
        return value

    modules[0].q121_boundary_descriptor = leaking
    with pytest.raises(ValueError, match="descriptor|capabilities"):
        check(modules)
