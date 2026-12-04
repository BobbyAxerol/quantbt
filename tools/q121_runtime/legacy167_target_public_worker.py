"""Exact-artifact metadata, eight bounded controls and cold reconciliation."""
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np

from . import qualify as q
from .campaign164_store import require


def identity(context):
    from .native_work167_public_surface import identity as exact_identity
    native, core, candidate, origin = exact_identity(context)
    require(type(native.EXECUTION_ACTUAL_WORK_CAPTURE_SCHEMA_VERSION) is int
        and native.EXECUTION_ACTUAL_WORK_CAPTURE_SCHEMA_VERSION == 1, "exact target capture version")
    origin["native_source_sha256"] = q.digest(context.lane / "commands/native-build/rust-pins.json")
    return native, core, candidate, origin


def surface(context):
    native, core, candidate, origin = identity(context)
    classes = ("NativeActualWorkCaptureCore", "NativeActualWorkBatchCore", "NativeTargetExecutionRequestCore",
        "NativeSharedPortfolioTargetRequestCore", "NativePreparedEvaluationRuntimeCore", "NativePreparedEvaluationBindingCore")
    for name in classes: require(isinstance(getattr(native, name, None), type), "capture class surface " + name)
    required = {"NativeActualWorkCaptureCore": ("snapshot",), "NativeActualWorkBatchCore": ("as_dict",),
        "NativeTargetExecutionRequestCore": ("execute_typed",),
        "NativePreparedEvaluationRuntimeCore": ("execute_score",)}
    for cls, methods in required.items():
        for method in methods: require(callable(getattr(getattr(native, cls), method, None)), "terminal method surface")
    q.save(context.lane / "commands/surface/surface.json", dict(status="PASS_EXACT_TARGET_NATIVE_SURFACE_NO_ACCOUNTS",
        artifact=origin, classes=classes, methods=required, native_accounts=0, core_installed_wheel=False))
    return 0


def same_tree(left, right):
    """Exact field/dtype/shape/bit parity, not rounded report equality."""
    if isinstance(left, SimpleNamespace): left = vars(left)
    if isinstance(right, SimpleNamespace): right = vars(right)
    if isinstance(left, np.ndarray):
        return isinstance(right, np.ndarray) and left.dtype == right.dtype and left.shape == right.shape and left.tobytes() == right.tobytes()
    if type(left) is dict:
        return type(right) is dict and left.keys() == right.keys() and all(same_tree(left[k], right[k]) for k in left)
    if type(left) in (tuple, list):
        return type(left) is type(right) and len(left) == len(right) and all(same_tree(a, b) for a, b in zip(left, right, strict=True))
    if type(left) is float:
        return type(right) is float and np.float64(left).tobytes() == np.float64(right).tobytes()
    return type(left) is type(right) and left == right


def reconcile(context):
    from .legacy167_target_public_controls import CASES, SLOTS
    from .limited165.packets import read_packet
    records = {name: json.loads((context.lane / "cases" / name / "result.json").read_bytes()) for name in CASES}
    require(all(row["status"] == "PASS_EXACT_NATIVE_TARGET_CONTROL" for row in records.values()), "all registered controls")
    enabled, disabled = [read_packet(context.lane / "cases" / name / "native",
        manifest_sha256=records[name]["native"]["manifest_sha256"]).result.native for name in ("direct-audit", "direct-default")]
    require(same_tree(enabled, disabled), "full native audit enabled/default parity")
    identities = [record["artifact"]["wheel_sha256"] for record in records.values()]
    require(len(set(identities)) == 1, "one exact native artifact across controls")
    q.save(context.lane / "reconciliation.json", dict(status="PASS_EIGHT_TARGET_CONTROLS_EXACT_NATIVE_AND_FULL_DEFAULT_PARITY",
        attempted_account_slots=sum(SLOTS.values()), controls=len(CASES), optimizer_proposals=0,
        mixed_prepared_unqualified_rows=2, missing_counter_values_promoted_to_zero=0,
        full_native_default_audit_parity=True, artifact_sha256=identities[0],
        result_sha256={name: q.digest(context.lane / "cases" / name / "result.json") for name in CASES},
        whole_legacy_counter_qualified=False, core_installed_wheel=False, whole_phase_qualified=False))
    return 0


def main(context, name):
    if name == "pure":
        from .lineage167_source import worker
        return worker(context, "pure")
    if name == "stage":
        from .dust164_candidate import stage
        stage(context.lane / "commands/native-build/receipt.json", receipt_path=context.candidate,
            target=context.roots[2], wheel_directory=context.wheels, require_output_seal=True,
            python=context.python, scope="LEGACY_TARGET_CAPTURE_LOCAL_NOT_RELEASE_OR_INSTALLED_CORE")
        return 0
    if name == "surface": return surface(context)
    if name == "reconcile": return reconcile(context)
    if name.startswith("control-"):
        from .legacy167_target_public_controls import execute
        return execute(context, name.removeprefix("control-"))
    raise ValueError("registered target-public worker required")
