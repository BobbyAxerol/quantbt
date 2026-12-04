"""Pure surface witnesses: no QuantBT/native imports or runtime instances."""

from hashlib import sha256
import json
import re
from pathlib import Path
from types import ModuleType

import pytest

from tools.q121_runtime.packet_native import surface


ROOT = Path(__file__).resolve().parents[2]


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
    for name, getters in (
        ("OrderReportFrontierCore", surface.FRONTIER_GETTERS),
        ("OrderExecutionOutputCore", surface.PARENT_GETTERS),
    ):
        attributes = {getter: property(forbidden) for getter in getters}
        native.__dict__[name] = type(name, (), {**attributes, "__new__": forbidden})
    for owner in (native, core):
        for name in ("execute", "execute_financial", "execute_orders", "session",
                     "FinancialExecutionSessionCore", "execute_q121"):
            setattr(owner, name, forbidden)
    return native, core


@pytest.fixture
def modules(tmp_path):
    origin = tmp_path / "core.py"
    native, core = fake_modules(origin)
    return native, core, origin


def check(modules):
    native, core, origin = modules
    return surface.check_surface(native, core, core_origin=origin)


def test_complete_json_proof_without_construction_getters_or_finance(modules):
    native, _, _ = modules
    calls = []
    def capture():
        result = descriptor()
        calls.append(result)
        return result
    native.q121_boundary_descriptor = capture
    proof = check(modules)
    assert len(calls) == 2
    assert proof["descriptor"] == descriptor() == calls[1]
    assert calls[0] != descriptor()
    assert proof["descriptor"]["required_capabilities"] is not calls[1]["required_capabilities"]
    assert proof["financial_calls"] == 0
    assert proof["financial_calls_scope"] == "calls deliberately made by check_surface only"
    assert proof["descriptor_copy_isolated"] is True
    assert proof["getter_values_checked"] is False
    assert proof["nonempty_getter_ownership_checked"] is False
    for name, getters in (("OrderReportFrontierCore", surface.FRONTIER_GETTERS),
                          ("OrderExecutionOutputCore", surface.PARENT_GETTERS)):
        actual = proof["classes"][name]
        assert actual["is_class"] is True
        assert actual["descriptor_count"] == len(getters)
        assert actual["descriptors"] == {
            getter: {"is_data_descriptor": True, "descriptor_type": "property"}
            for getter in getters
        }
    assert json.loads(json.dumps(proof)) == proof


def rust_descriptor(source):
    version_block = source.split("const VERSIONS:", 1)[1].split("];", 1)[0]
    fields = re.findall(r'\("([^"]+)", "([^"]+)"\)', version_block)
    cap_block = source.split("const CAPABILITIES:", 1)[1].split("];", 1)[0]
    return dict(fields, native_api="0.4", core_abi="0.5",
                required_capabilities=re.findall(r'"([^"]+)"', cap_block))


def test_constants_match_rust_and_admission_rosters(modules):
    path = "rust/native_event/src/financial_transport.rs"
    digest = "017cdcf6e6f42d19d620bf3db6dda9bab88031ac982f0e1d18ef9f78e5c49656"
    source = (ROOT / path).read_bytes()
    current = rust_descriptor(source.decode("utf-8"))
    if current != descriptor():
        modules[0].q121_boundary_descriptor = lambda: rust_descriptor(source.decode("utf-8"))
        with pytest.raises(ValueError, match="capabilities must be a list of exactly 19 strings"):
            check(modules)
    if sha256(source).hexdigest() != digest:
        from tests.metrics.source_guard import committed_blob

        source = committed_blob("ecf57d1d4901c1048a8badc3dfa0ffb8fecaabff", path, digest)
    assert rust_descriptor(source.decode("utf-8")) == descriptor()
    admission_raw = (ROOT / "docs/upgrades/q121-16-5/packet_a_native_admission.json").read_bytes()
    assert sha256(admission_raw).hexdigest() == (
        "4538eddb426ca9dbfc0c130da7668cc7d2358222aefa6dc73b36724f6c7338b8")
    admission = json.loads(admission_raw)
    compiled = admission["compiled_surface"]
    assert len(surface.DESCRIPTOR_FIELDS) == compiled["expected_descriptor_version_fields"] == 7
    assert len(surface.CAPABILITIES) == compiled["expected_capabilities"] == 19
    assert list(surface.FRONTIER_GETTERS) == compiled["frontier_getters"]
    assert list(surface.PARENT_GETTERS) == compiled["parent_getters"]


@pytest.mark.parametrize("owner,attribute,value", [
    (0, "__version__", "0.4.3"), (1, "__version__", "1.2.0"),
    (0, "__version__", 0.44), (1, "__version__", None),
    (0, "api_version", lambda: "0.3"),
    (0, "core_abi_version", lambda: "0.4"),
    (0, "api_version", lambda: 0.4), (0, "core_abi_version", lambda: None),
    (0, "api_version", "0.4"), (0, "q121_boundary_descriptor", {}),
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
    modules[owner].__getattr__ = forbidden
    with pytest.raises(ValueError, match="missing surface attribute"):
        check(modules)


def test_expected_origin_must_be_a_path(modules):
    native, core, origin = modules
    native.q121_boundary_descriptor = forbidden
    with pytest.raises(ValueError, match="origin"):
        surface.check_surface(native, core, core_origin=str(origin))


@pytest.mark.parametrize("value", ["other.py", None, 123])
def test_wrong_or_invalid_origin_rejected_before_descriptor(modules, value):
    modules[1].__file__ = value
    modules[0].q121_boundary_descriptor = forbidden
    with pytest.raises(ValueError, match="origin"):
        check(modules)


def test_origin_compares_resolved_paths(modules):
    _, core, origin = modules
    core.__file__ = str(origin.parent / "unused" / ".." / origin.name)
    assert check(modules)["core_origin"] == str(origin.resolve())


@pytest.mark.parametrize("field", tuple(surface.DESCRIPTOR_FIELDS))
@pytest.mark.parametrize("value", ["wrong", None, 1])
def test_each_descriptor_version_is_exact(modules, field, value):
    modules[0].q121_boundary_descriptor = lambda: {**descriptor(), field: value}
    with pytest.raises(ValueError, match="descriptor"):
        check(modules)


@pytest.mark.parametrize("kind", ["missing", "extra", "renamed", "not_dict"])
def test_descriptor_schema_and_field_counts_rejected(modules, kind):
    value = descriptor()
    if kind in ("missing", "renamed"):
        value.pop("request_schema")
    if kind in ("extra", "renamed"):
        value["unknown"] = "unexpected"
    if kind == "not_dict":
        value = list(value.items())
    modules[0].q121_boundary_descriptor = lambda: value
    with pytest.raises(ValueError, match="descriptor"):
        check(modules)


@pytest.mark.parametrize("kind", ["short", "long", "duplicate", "unknown", "tuple", "nonstring"])
def test_capability_type_count_uniqueness_and_exact_roster(modules, kind):
    caps = list(surface.CAPABILITIES)
    if kind == "short":
        caps.pop()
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
    ("OrderReportFrontierCore", getter) for getter in surface.FRONTIER_GETTERS
] + [("OrderExecutionOutputCore", getter) for getter in surface.PARENT_GETTERS])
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


@pytest.mark.parametrize("name", ["OrderReportFrontierCore", "OrderExecutionOutputCore"])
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
