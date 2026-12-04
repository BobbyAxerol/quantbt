"""Immutable entry seals and bounded serial commands for the approved cold stage."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

from ..owner import runtime_owner
from ..observed_slice import _directory, _json_bytes, _write_new
from ..qualify import digest, owned_rss, scratch_bytes

ROOT = Path(__file__).resolve().parents[3]
LANE = ROOT / ".maturin/q121-16-5/attempt-001/cold-catalog-01"
SCRATCH = ROOT / ".maturin/q121-16-5/attempt-001/scratch/cold-catalog-01"
DOC = ROOT / "docs/upgrades/q121-16-5"
PLAN = DOC / "test_execution_plan.json"
SOURCE_ENTRY = ROOT / ".maturin/q121-16-4/attempt-001/final-acceptance-01/entry-13.json"
LIMIT = 512 * 1024**2
RESERVE = 5 * 1024**3
RETAINED = 8 * 1024**2


def execution_inventory():
    folders = (ROOT / "src", ROOT / "rust", ROOT / "tools/q121_runtime",
               ROOT / "tests/liquidity_q121165")
    names = subprocess.check_output(["git", "ls-files", "--cached", "--others",
        "--exclude-standard", "-z", "--", *(str(p.relative_to(ROOT)) for p in folders)],
        cwd=ROOT).decode().split("\0")
    names.extend(str(p.relative_to(ROOT)) for p in (
        ROOT / "conftest.py", ROOT / "pytest.ini", ROOT / "setup.cfg", ROOT / "tox.ini",
        ROOT / "tests/conftest.py") if p.is_file())
    known = {name for name in names if name and (ROOT / name).is_file()}
    for folder in (ROOT / "src/quantbt", ROOT / "tools/q121_runtime",
                   ROOT / "tests/liquidity_q121165"):
        for path in folder.rglob("*"):
            if path.is_symlink():
                raise RuntimeError("symlink in protected executable tree")
            if not path.is_file():
                continue
            relative = str(path.relative_to(ROOT))
            if path.suffix in {".so", ".pyd", ".dll"}:
                raise RuntimeError("importable binary inside source tree is not admitted")
            if path.suffix == ".pyc" and "__pycache__" not in path.parts:
                raise RuntimeError("sourceless bytecode inside source tree is not admitted")
            if path.suffix in {".py", ".pyw"} and relative not in known:
                raise RuntimeError("ignored/unpinned importable source inside execution tree")
    return sorted(known)


def save(path, value):
    _write_new(path, _json_bytes(value))


def resources():
    info = os.statvfs(ROOT)
    memory = next(int(row.split()[1]) * 1024
                  for row in Path("/proc/meminfo").read_text().splitlines()
                  if row.startswith("MemAvailable:"))
    if (info.f_bavail * info.f_frsize < RESERVE + 64 * 1024**2
            or info.f_favail < 10_000 or memory < 512 * 1024**2):
        raise RuntimeError("Q121165 resource admission unavailable")
    if (scratch_bytes(SCRATCH) > 32 * 1024**2
            or scratch_bytes(LANE) + scratch_bytes(DOC) > RETAINED):
        raise RuntimeError("Q121165 scratch/retention cap exceeded")
    return {"disk_free_bytes": info.f_bavail * info.f_frsize,
            "free_inodes": info.f_favail, "ram_available_bytes": memory}


def source_files():
    prior = json.loads(SOURCE_ENTRY.read_bytes())
    history = ROOT / prior["historical_pins"]
    pins = {**json.loads(history.read_bytes()), **prior["source_pins"],
            **prior["original_intents"]}
    pins[str(SOURCE_ENTRY.relative_to(ROOT))] = digest(SOURCE_ENTRY)
    pins[str(history.relative_to(ROOT))] = digest(history)
    for folder in (DOC, ROOT / "tools/q121_runtime/cold165",
                   ROOT / "tests/liquidity_q121165"):
        for path in folder.rglob("*"):
            if path.is_file() and "__pycache__" not in path.parts:
                pins[str(path.relative_to(ROOT))] = digest(path)
    for path in (ROOT / "docs/upgrades/q121-16-5/COLD_CATALOG_ADMISSION.md",):
        pins[str(path.relative_to(ROOT))] = digest(path)
    for name in execution_inventory():
        actual = digest(ROOT / name)
        if name in pins and pins[name] != actual:
            raise RuntimeError("historical executable source changed before seal: " + name)
        pins[name] = actual
    return pins


def verify(entry):
    if execution_inventory() != entry["execution_inventory"]:
        raise RuntimeError("Q121165 executable inventory changed after seal")
    errors = [name for name, expected in entry["pins"].items()
              if not (ROOT / name).is_file() or digest(ROOT / name) != expected]
    if errors:
        raise RuntimeError("Q121165 sealed inputs changed: " + repr(errors[:8]))


def seal():
    _directory(ROOT, LANE.relative_to(ROOT), exclusive=True)
    _directory(ROOT, SCRATCH.relative_to(ROOT), exclusive=True)
    pins = source_files()
    spec = json.loads(PLAN.read_bytes())["proposed_next"]
    expected = [row["prospective_selector"] for row in spec["case_contracts"]]
    entry = {"schema": "quantbt.q121165.cold_entry.v1", "pins": pins,
             "execution_inventory": execution_inventory(),
             "selectors": expected, "case_ids": spec["cold_case_ids"],
             "catalog_plan": "docs/upgrades/q121-16-5/catalog_probe_plan.json",
             "base_sha": subprocess.check_output(["git", "rev-parse", "HEAD"],
                                               cwd=ROOT, text=True).strip(),
             "resources": resources(), "financial_allowance": 0,
             "native_import_allowance": 0, "owner_approved": True}
    verify(entry)
    save(LANE / "entry.json", entry)
    return {"status": "SEALED_NOT_EXECUTED", "pins": len(pins), "cases": len(expected)}


def execute(name, mode):
    if name not in {"import-01", "cold-01", "catalog-01", "harness-01"}:
        raise ValueError("only the exact admitted command roster is allowed")
    modes = {"import-01": "imports", "cold-01": "tests",
             "catalog-01": "catalog", "harness-01": "harness"}
    if modes[name] != mode:
        raise ValueError("command/mode mismatch")
    started = time.monotonic()
    entry = json.loads((LANE / "entry.json").read_bytes())
    verify(entry)
    resources()
    previous = [json.loads(p.read_bytes()) for p in LANE.glob("*/receipt.json")]
    # Every incomplete command reservation blocks continuation, not a free retry.
    for p in LANE.glob("*/intent.json"):
        if not p.with_name("receipt.json").is_file():
            raise RuntimeError("unreconciled prior command intent")
    for p in previous:
        if p["returncode"] != 0 or p["guard_failure"] is not None:
            raise RuntimeError("prior failed command held; no automatic retry")
    if mode == "tests":
        imported = json.loads((LANE / "import-01/receipt.json").read_bytes())
        if imported["returncode"] != 0:
            raise RuntimeError("import gate not PASS")
    if mode == "catalog":
        cold = json.loads((LANE / "cold-01/receipt.json").read_bytes())
        harness = json.loads((LANE / "harness-01/receipt.json").read_bytes())
        if cold["returncode"] != 0 or harness["returncode"] != 0:
            raise RuntimeError("cold/harness gate not PASS")
    debit = sum(x["elapsed_seconds"] for x in previous if x["mode"] != "catalog")
    if mode != "catalog" and debit >= 600:
        raise RuntimeError("cumulative cold command budget exhausted")
    directory = _directory(ROOT, (LANE / name).relative_to(ROOT), exclusive=True)
    timeout = 300 if mode == "catalog" else min(120, 600 - debit)
    command = [sys.executable, "-B", "-m", "tools.q121_runtime.cold165.worker", mode]
    save(directory / "intent.json", {"mode": mode, "command": command,
         "timeout_seconds": timeout, "entry_sha256": digest(LANE / "entry.json")})
    env = dict(os.environ, Q121165_OUTPUT=str(directory), PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",
               PYTEST_ADDOPTS="", PYTEST_PLUGINS="", PYTHONNOUSERSITE="1", PYTHONPATH=str(ROOT),
               PYTHONPYCACHEPREFIX=str(SCRATCH / "bytecode"),
               PYTHONDONTWRITEBYTECODE="1", NUMBA_CACHE_DIR=str(SCRATCH / "numba"),
               MPLCONFIGDIR=str(SCRATCH / "mpl"), XDG_CACHE_HOME=str(SCRATCH / "xdg"),
               OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1",
               NUMBA_NUM_THREADS="1", BLIS_NUM_THREADS="1", VECLIB_MAXIMUM_THREADS="1")
    peak, failure, code = 0, None, None
    with runtime_owner(ROOT / ".maturin/q121-runtime-owner.lock",
                       phase="Q121-16.5-cold", command=command,
                       inherit_to_child=True) as owner:
        with (directory / "command.log").open("xb") as log:
            child = subprocess.Popen(command, cwd=ROOT, env=env, stdout=log,
                                     stderr=subprocess.STDOUT, start_new_session=True,
                                     pass_fds=(owner["lock_fd"],))
            while child.poll() is None:
                peak = max(peak, owned_rss(os.getpid()))
                try:
                    resources()
                    if peak > LIMIT:
                        raise RuntimeError("owned RSS cap exceeded")
                    if time.monotonic() - started > timeout:
                        raise RuntimeError("wall time cap exceeded")
                except BaseException as error:
                    failure = type(error).__name__ + ": " + str(error)
                    os.killpg(child.pid, signal.SIGKILL)
                    break
                time.sleep(0.05)
            code = child.wait()
    try:
        verify(entry)
        resources()
        if time.monotonic() - started > timeout:
            raise RuntimeError("wall time cap exceeded during final verification")
    except BaseException as error:
        failure = type(error).__name__ + ": " + str(error)
    receipt = {"schema": "quantbt.q121165.command.v1", "mode": mode,
               "returncode": code, "guard_failure": failure,
               "elapsed_seconds": time.monotonic() - started,
               "peak_owned_rss_bytes": peak, "prior_cold_debit_seconds": debit,
               "financial_requests": 0, "log_sha256": digest(directory / "command.log")}
    save(directory / "receipt.json", receipt)
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("seal", "imports", "tests", "catalog", "harness"))
    args = parser.parse_args()
    if args.action == "seal":
        value = seal()
    else:
        name = {"imports": "import-01", "tests": "cold-01",
                "catalog": "catalog-01", "harness": "harness-01"}[args.action]
        value = execute(name, args.action)
    print(json.dumps(value, sort_keys=True))
    return 0 if value.get("returncode", 0) == 0 and value.get("guard_failure") is None else 1


if __name__ == "__main__":
    raise SystemExit(main())
