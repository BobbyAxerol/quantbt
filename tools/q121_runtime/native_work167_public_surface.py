"""Zero-account exact capability/class surface and staged origin checks."""
from dataclasses import fields
import json
from pathlib import Path
import re
import sys

from . import qualify as q
from .dust164_candidate import verify_candidate


def candidate(context):
    value = verify_candidate(receipt_path=context.candidate, target=context.roots[2],
        wheel_directory=context.wheels, require_output_seal=True, python=context.python)
    actual = {str(p.relative_to(context.roots[2])) for p in context.roots[2].rglob("*") if p.is_file()}
    if actual != set(value["files"]): raise ValueError("unexpected native staging member")
    return value


def identity(context):
    value = candidate(context)
    import _quantbt_native as native
    import _quantbt_native._quantbt_native as implementation
    import quantbt as core
    extension = Path(implementation.__file__).resolve()
    expected = value["files"].get(str(extension.relative_to(context.roots[2])))
    if (q.digest(extension) != expected or Path(core.__file__).resolve() != context.root / "src/quantbt/__init__.py"
            or native.__version__ != "0.4.4" or core.__version__ != "1.2.1"):
        raise ValueError("exact core/native origin/version mismatch")
    return native, core, value, dict(extension=str(extension), extension_sha256=expected,
        wheel_sha256=value["wheel_sha256"], core_origin=str(Path(core.__file__).resolve()),
        core_scope="PINNED_CURRENT_SOURCE_NOT_INSTALLED_CORE_WHEEL")


def surface(context):
    native, core, candidate_value, proof = identity(context)
    from quantbt.contracts.compatibility import BoundaryHandshakeV1, require_native_boundary
    from quantbt.optimization.native_work_snapshot import NativeWorkSnapshotV1
    required = BoundaryHandshakeV1(required_capabilities=("financial_actual_work_v1",))
    require_native_boundary(required, native)
    if native.FINANCIAL_ACTUAL_WORK_SCHEMA_VERSION != 1:
        raise ValueError("native financial work schema1 required")
    expected = {field.name for field in fields(NativeWorkSnapshotV1)}
    actual = {name for name in dir(native.FinancialActualWorkCore) if not name.startswith("_")}
    if actual != expected or not hasattr(native.NativeFeedbackSessionCore, "financial_actual_work_snapshot"):
        raise ValueError("exact frozen work scalar roster and feedback getter required")
    first = native.q121_boundary_descriptor()
    original = json.loads(json.dumps(first))
    first["required_capabilities"].clear()
    if native.q121_boundary_descriptor() != original:
        raise ValueError("native descriptor aliases caller mutation")
    proof.update(schema_version=1, getter_fields=sorted(actual), descriptor=original,
        native_source_sha256=q.digest(context.lane / "commands/native-build/rust-pins.json"),
        python_financial_invocations=0)
    q.save(context.lane / "commands/surface/surface.json", proof)
    return 0
