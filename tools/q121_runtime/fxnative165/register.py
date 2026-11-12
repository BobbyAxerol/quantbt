"""Seal source, concrete test files and command argv without importing native."""
import ast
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
        if C.lane.exists() or C.wheels.exists() or C.candidate.exists():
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
        C.lane.mkdir()
        seal = dict(schema="quantbt.q121165.fx_native_execution_seal.v1", pins=source_pins(),
            baseline="bde7438", baseline_unchanged_pins=len(original), commands={n: command(n) for n in
                ("pure", "rust-engine", "rust-dependents", "native-build", "stage", "identity", "fx", "regression", "architecture")},
            test_functions=tests, rust_functions=witnesses, toolchain_launchers=compilers,
            historical_stat_identities=historical_stats(),
            new_synthetic_call_cap=64, market_pilots_authorized=0, retained_decode_authorized=0,
            scratch_inventory=[str(p.relative_to(ROOT)) for p in C.roots], resources=before,
            preparation_charge_seconds=time.monotonic() - start)
        q.save(C.lane / "seal.json", seal)
        print(json.dumps(dict(status="SEALED_NOT_EXECUTED", source_pins=len(seal["pins"]),
            synthetic_functions=sum(map(len, tests.values())), preparation_charge_seconds=seal["preparation_charge_seconds"])))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
