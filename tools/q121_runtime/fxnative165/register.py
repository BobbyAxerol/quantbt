"""Seal source, concrete test files and command argv without importing native."""
import ast
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import time

from ..owner import runtime_owner
from .. import qualify as q
from .context import CONTEXT as C, PHASE, ROOT, resources, source_pins
from .run import command
from .cleanup import historical_stats


def main():
    start = time.monotonic()
    with runtime_owner(ROOT / ".maturin/q121-runtime-owner.lock", phase="q121165-fx-registration",
                       command=[__file__]):
        successor = C.key != "fx-v1"
        if C.lane.exists() or (C.wheels.exists() and not successor) or C.candidate.exists():
            raise ValueError("registration requires fresh retained outputs")
        for root in C.roots:
            if root.exists() or root.is_symlink() or root.resolve() != root:
                raise ValueError("fresh canonical scratch required")
            subprocess.run(["git", "check-ignore", "--quiet", str(root.relative_to(ROOT))], check=True, cwd=ROOT)
        before = resources(entry=True)
        original = json.loads((PHASE / "fx-output-source-01/03/entry.json").read_text())["pins"]
        changed = [n for n, h in original.items() if q.digest(ROOT / n) != h]
        if changed:
            raise ValueError("unapproved baseline runtime delta: " + repr(changed))
        tests = {}
        for name in ("test_fxnative165_public.py", "test_fxnative165_packages.py"):
            path = ROOT / "tests/liquidity_q121165" / name
            tests[str(path.relative_to(ROOT))] = [n.name for n in ast.parse(path.read_text()).body
                if isinstance(n, ast.FunctionDef) and n.name.startswith("test_")]
            if not tests[str(path.relative_to(ROOT))]:
                raise ValueError("concrete synthetic test file required")
        rust = ROOT / "rust/crates/quantbt-engine/src/account/carry/fx_invalidation_tests.rs"
        witnesses = re.findall(r"#\[test\]\s*fn\s+(\w+)\s*\(", rust.read_text())
        if len(witnesses) != 16:
            raise ValueError("frozen sixteen Rust functions required")
        compilers = {}
        for name in ("cargo", "rustc"):
            path = shutil.which(name)
            if path is None:
                raise ValueError("offline toolchain unavailable")
            compilers[name] = dict(path=path, resolved=str(Path(path).resolve()), sha256=q.digest(Path(path)))
        predecessor_pins, approved_deltas, previous_charge = {}, {}, 0.0
        reuse = None
        if C.key == "fx-guard-v5":
            from .regression_reuse import reconcile
            recovered = reconcile()
            predecessor_pins = recovered["pins"]
            approved_deltas = recovered["approved_deltas"]
            previous_charge = recovered["previous_charge"]
            reuse = recovered["reuse"]
        if C.key == "fx-n13-v4":
            from .n13_reuse import reconcile
            recovered = reconcile()
            predecessor_pins = recovered["pins"]
            approved_deltas = recovered["approved_deltas"]
            previous_charge = recovered["previous_charge"]
            reuse = recovered["reuse"]
        if C.key == "fx-owner-v3":
            from .owner_reuse import reconcile
            recovered = reconcile()
            predecessor_pins = recovered["pins"]
            approved_deltas = recovered["approved_deltas"]
            previous_charge = recovered["previous_charge"]
            reuse = recovered["reuse"]
        if C.key == "fx-public-v2":
            prior = PHASE / "fx-native-qualification-01"
            old = json.loads((prior / "seal.json").read_text())["pins"]
            current = source_pins()
            production = lambda values: {n: h for n, h in values.items() if n.startswith(("src/", "rust/"))}
            if production(old) != production(current):
                raise ValueError("production/Rust file inventory or content changed")
            allowed = {"tests/liquidity_q121165/test_fxnative165_packages.py",
                       "tests/tools/test_fxnative165_qualification.py",
                       *("tools/q121_runtime/fxnative165/" + n + ".py" for n in
                         ("context", "run", "candidate", "consumer", "register", "cleanup"))}
            delta = {n for n, h in old.items() if q.digest(ROOT / n) != h}
            if not delta <= allowed:
                raise ValueError("unapproved predecessor delta: " + repr(delta - allowed))
            for name in delta:
                blob = subprocess.check_output(["git", "show", "d6ef516:" + name], cwd=ROOT)
                if hashlib.sha256(blob).hexdigest() != old[name]:
                    raise ValueError("historical source reconstruction mismatch")
                if name == "tests/liquidity_q121165/test_fxnative165_packages.py":
                    fixed = blob.replace(b"from .fxnative165_package_fixtures import (",
                                         b"from fxnative165_package_fixtures import (")
                    if (ROOT / name).read_bytes() != fixed:
                        raise ValueError("test repair must change only the fixture import")
                approved_deltas[name] = dict(previous=old[name], current=q.digest(ROOT / name),
                    previous_git_commit="d6ef516")
            facts = ROOT / "docs/upgrades/q121-16-5/fx_native_qualification_result.json"
            committed = subprocess.check_output(["git", "show", "d6ef516:" + str(facts.relative_to(ROOT))], cwd=ROOT)
            if hashlib.sha256(committed).hexdigest() != q.digest(facts):
                raise ValueError("published predecessor facts changed")
            data = json.loads(facts.read_text())
            if q.digest(prior / "seal.json") != data["seal_sha256"]:
                raise ValueError("published predecessor seal changed")
            for name, sha in data["evidence_pins"].items():
                if q.digest(ROOT / name) != sha:
                    raise ValueError("published predecessor evidence changed: " + name)
                predecessor_pins[name] = sha
            static = data["terminal_static_verification"]
            if q.digest(ROOT / static["receipt_path"]) != static["receipt_sha256"]:
                raise ValueError("published predecessor terminal receipt changed")
            predecessor_pins[static["receipt_path"]] = static["receipt_sha256"]
            cleanup = prior / "cleanup/receipt.json"
            if json.loads(cleanup.read_text()) != data["cleanup"]:
                raise ValueError("published predecessor cleanup changed")
            predecessor_pins[str(cleanup.relative_to(ROOT))] = q.digest(cleanup)
            previous_charge = data["terminal_static_verification"]["aggregate_charged_seconds"]
            if data["fx_public"]["account_calls"] != 0 or data["status"] != "FAIL_RETAINED_PUBLIC_COLLECTION":
                raise ValueError("successor cannot reset a used account or time budget")
            for path in (prior / "seal.json", prior / "commands/fx/receipt.json", facts,
                         prior / "commands/native-build/receipt.json", prior / "commands/native-build/rust-pins.json"):
                predecessor_pins[str(path.relative_to(ROOT))] = q.digest(path)
            build = json.loads(C.build_receipt.read_text())
            expected = build["output_wheels"]
            if (build["status"] != "PASS" or len(expected) != 1
                    or list(expected.values()) != ["e54cdfb1a48be6706f91890d3afc1c1eea70111a2a15faeacbe3ac596a0c16fa"]):
                raise ValueError("exact successful wheel output seal required")
            for name, sha in expected.items():
                if q.digest(ROOT / name) != sha:
                    raise ValueError("predecessor wheel changed")
                predecessor_pins[name] = sha
            if json.loads((prior / "commands/native-build/rust-pins.json").read_text()) != q.pins(rust_only=True):
                raise ValueError("cannot reuse a changed Rust build")
        C.lane.mkdir()
        seal = dict(schema="quantbt.q121165.fx_native_execution_seal.v1", pins=source_pins(),
            baseline="bde7438", baseline_unchanged_pins=len(original), commands={n: command(n) for n in C.order},
            test_functions=tests, rust_functions=witnesses, toolchain_launchers=compilers,
            historical_stat_identities=historical_stats(),
            predecessor_pins=predecessor_pins, predecessor_charge_seconds=previous_charge,
            approved_predecessor_deltas=approved_deltas,
            reused_public_evidence=reuse, inherited_synthetic_attempts=C.previous_calls,
            new_control_accounts_authorized=0 if C.key in {"fx-n13-v4", "fx-guard-v5"} else None,
            new_synthetic_call_cap=64, market_pilots_authorized=0, retained_decode_authorized=0,
            scratch_inventory=[str(p.relative_to(ROOT)) for p in C.roots], resources=before,
            preparation_charge_seconds=time.monotonic() - start)
        q.save(C.lane / "seal.json", seal)
        print(json.dumps(dict(status="SEALED_NOT_EXECUTED", source_pins=len(seal["pins"]),
            synthetic_functions=sum(map(len, tests.values())), preparation_charge_seconds=seal["preparation_charge_seconds"])))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
