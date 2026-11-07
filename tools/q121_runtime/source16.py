"""Verify the narrow package-version successor without rewriting old receipts."""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
from pathlib import Path
import subprocess
import tomllib

ROOT = Path(__file__).resolve().parents[2]
BASE = "0128b04"
ALLOWED = frozenset({
    "src/quantbt/__init__.py", "src/quantbt/core/generated_product_contracts.py",
    "rust/Cargo.lock", "rust/native_event/Cargo.toml", "rust/native_event/pyproject.toml",
    "rust/crates/quantbt-domain/src/generated_product_contracts.rs",
    "src/quantbt/metrics/reporting/flow_units.py",
})
REPORTING_CORRECTION_SHA256 = "8acdab73a3c4f800e3f99c217bd804802f0c9357092af7013bb65a90f2e8dc2f"


def old_bytes(name):
    return subprocess.check_output(["git", "show", BASE + ":" + name], cwd=ROOT)


def changed_production():
    changed = subprocess.check_output(["git", "diff", "--name-only", BASE, "--", "src", "rust"], cwd=ROOT, text=True).splitlines()
    changed += subprocess.check_output(["git", "ls-files", "--others", "--exclude-standard", "--", "src", "rust"], cwd=ROOT, text=True).splitlines()
    return set(changed)


def verify_metadata():
    from packaging.requirements import Requirement
    before = json.loads(old_bytes("contracts/native_event_product_registry.json"))
    after = json.loads((ROOT / "contracts/native_event_product_registry.json").read_text())
    before["versions"]["core_package"]["version"] = "1.2.1"
    before["versions"]["native_package"]["version"] = "0.4.4"
    before["compatibility"][0].update(core_version="1.2.1", native_version="0.4.4")
    if before != after:
        raise ValueError("non-version product registry change")
    before, after = tomllib.loads(old_bytes("pyproject.toml").decode()), tomllib.loads((ROOT / "pyproject.toml").read_text())
    before["project"]["version"] = "1.2.1"
    for i, value in enumerate(before["project"]["dependencies"]):
        req = Requirement(value)
        if req.name == "quantbt-native":
            candidate = after["project"]["dependencies"][i]
            new = Requirement(candidate)
            if str(new.specifier) != "==0.4.4" or req.marker != new.marker or req.extras != new.extras or req.url != new.url:
                raise ValueError("native dependency contract changed")
            before["project"]["dependencies"][i] = candidate
    if before != after:
        raise ValueError("unreviewed core packaging change")
    before, after = tomllib.loads(old_bytes("uv.lock").decode()), tomllib.loads((ROOT / "uv.lock").read_text())
    for name, version in (("quantbt-engine", "1.2.1"), ("quantbt-native", "0.4.4")):
        next(p for p in before["package"] if p["name"] == name)["version"] = version
    if before != after:
        raise ValueError("Python dependency resolution changed")


def verify(changed=None):
    changed = changed_production() if changed is None else set(changed)
    if changed != ALLOWED:
        raise ValueError("unreviewed production source outside version envelope")
    correction = ROOT / "src/quantbt/metrics/reporting/flow_units.py"
    if hashlib.sha256(correction.read_bytes()).hexdigest() != REPORTING_CORRECTION_SHA256:
        raise ValueError("reporting source differs from reviewed underflow correction")
    historical = json.loads((ROOT / "docs/upgrades/q121-15/source_authority_changes_v4.json").read_text())
    for name, row in historical["members"].items():
        if hashlib.sha256(old_bytes(name)).hexdigest() != row["current_sha256"]:
            raise ValueError("Q121-15 entry does not match historical source authority")
    # The package initializer may change only its literal package version.
    old = ast.parse(old_bytes("src/quantbt/__init__.py"))
    current = ast.parse((ROOT / "src/quantbt/__init__.py").read_text())
    nodes = [n for n in old.body if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "__version__" for t in n.targets)]
    if len(nodes) != 1 or ast.literal_eval(nodes[0].value) != "1.2.0":
        raise ValueError("unexpected baseline initializer version")
    nodes[0].value = ast.Constant(value="1.2.1")
    if ast.dump(old) != ast.dump(current):
        raise ValueError("non-version initializer change")
    for name, section in (("rust/native_event/Cargo.toml", "package"), ("rust/native_event/pyproject.toml", "project")):
        before, after = tomllib.loads(old_bytes(name).decode()), tomllib.loads((ROOT / name).read_text())
        if before[section]["version"] != "0.4.3":
            raise ValueError("unexpected native baseline version")
        before[section]["version"] = "0.4.4"
        if before != after:
            raise ValueError("unreviewed native metadata change")
    before, after = tomllib.loads(old_bytes("rust/Cargo.lock").decode()), tomllib.loads((ROOT / "rust/Cargo.lock").read_text())
    package = next(p for p in before["package"] if p["name"] == "quantbt-native")
    package["version"] = "0.4.4"
    if before != after:
        raise ValueError("dependency resolution changed")
    verify_metadata()
    subprocess.run(["/root/bobby/pool_alpha/.venv/bin/python", "tools/generate_product_contracts.py", "--check"], cwd=ROOT, check=True)
    return dict(schema="quantbt.q12116.source_successor.v1", baseline=BASE, status="PASS_NARROW_REPORTING_AND_VERSION_ENVELOPE",
        pair={"core": "1.2.1", "native": "0.4.4"},
        historical_source_members_verified=len(historical["members"]),
        changed_members={n: dict(before=hashlib.sha256(old_bytes(n)).hexdigest(), after=hashlib.sha256((ROOT / n).read_bytes()).hexdigest()) for n in sorted(ALLOWED)},
        financial_execution_source="RAW_ACCOUNTING_BYTE_UNCHANGED; REPORTING_POSITIVE_QUOTIENT_UNDERFLOW_CORRECTION",
        historical_receipts="RETAINED_NOT_RELABELED", publication="NOT_AUTHORIZED")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = verify()
    with args.output.open("x") as stream:
        json.dump(result, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({"status": result["status"], "members": len(result["changed_members"])}))


if __name__ == "__main__":
    main()
