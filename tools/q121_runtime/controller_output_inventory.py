"""Current emitter inventory authenticated against the retained native build."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2]
NATIVE = ".maturin/q121-16-6/attempt-001/controller-native-01"
WHEEL = NATIVE + "/wheels/quantbt_native-0.4.4-cp312-cp312-manylinux_2_34_x86_64.whl"
WHEEL_SHA256 = "6516330464a11e4921e35fd6136f9b6656b37dabcfd2a6404f70bf700d301cd0"
MANIFEST = ".maturin/q121-16-6/attempt-001/public-controls-source-02/fixed-controls.json"
MANIFEST_SHA256 = "a5ccfad2a5b7a754ecf63bf490e2d4b5d6112e555abe5173b5add805d939544c"
FILES = {
    "FinancialReplayOutputCore": ("rust/native_event/src/financial_output.rs",),
    "OrderExecutionOutputCore": ("rust/native_event/src/order_output/execution.rs",
                                 "rust/native_event/src/order_output/execution_api.rs"),
    "FinancialObservationOutputCore": ("rust/native_event/src/financial_observations.rs",),
}


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def verify_build_sources(root=ROOT):
    root = Path(root)
    seal = json.loads((root / NATIVE / "seal.json").read_bytes())
    pins = {p: h for p, h in seal["pins"].items() if p.startswith(("rust/", "src/"))}
    changed = [p for p, h in pins.items() if not (root / p).is_file() or (root / p).is_symlink()
               or digest(root / p) != h]
    if changed or digest(root / WHEEL) != WHEEL_SHA256:
        raise ValueError("controller build/source invalidation: " + repr(changed))
    if digest(root / MANIFEST) != MANIFEST_SHA256:
        raise ValueError("fixed request manifest identity changed")
    return pins


def _names(source):
    fields = set(re.findall(r"#\[\s*pyo3\s*\(\s*get\s*\)\s*\]\s*pub\s+([a-z_][a-z0-9_]*)\s*:", source))
    getters = set(re.findall(r"#\[\s*getter\s*\](?:\s|///[^\n]*\n)*fn\s+([a-z_][a-z0-9_]*)", source))
    for body in re.findall(r"getters!\((.*?)\);", source, re.S):
        getters.update(re.findall(r"\b([a-z_][a-z0-9_]*)\s*:", body))
    return fields | getters


def inventory(root=ROOT):
    pins = verify_build_sources(root)
    from .limited165.wire_schema import roster
    old = roster()
    classes = {name: deepcopy(old["classes"][name]) for name in FILES}
    classes["FinancialReplayOutputCore"]["getters"]["bar_controller"] = dict(
        rust_type="Option<PyDict>", dtype=None, optional=True)
    order = classes["OrderExecutionOutputCore"]["getters"]
    for name in ("business_responses", "report_frontiers"):
        order[name] = dict(rust_type="Option<Vec<source-typed-row>>", dtype=None, optional=True)
    for name, files in FILES.items():
        actual = set().union(*(_names((Path(root) / p).read_text()) for p in files))
        expected = set(classes[name]["getters"])
        if actual != expected:
            raise ValueError("complete current emitter roster differs: " + name + ": " + repr(actual ^ expected))
    return dict(schema="quantbt.controller_output.inventory.v1", wheel_sha256=WHEEL_SHA256,
        source_pins=pins, classes=classes, source_files=FILES,
        optional_absent_for_fixed_requests=["product_bundle", "risk_request", "liquidity_bundle",
            "algorithm_bundle", "package_bundle", "business_response_plan", "recorded_reports"],
        scope="EXACT_ELEVEN_REQUESTS_NOT_GENERAL_FINANCIAL_OUTPUT")


def authenticate_request(case_id, envelope):
    from .controller_controls import request_sha256
    rows = json.loads((ROOT / MANIFEST).read_bytes())["requests"]
    if case_id not in rows or request_sha256(envelope) != rows[case_id]["request_sha256"]:
        raise ValueError("request is not the exact registered fixed control")
    return rows[case_id]["request_sha256"]
