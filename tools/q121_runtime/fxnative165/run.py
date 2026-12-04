"""Serial sealed command roster, additive debits and terminal custody on failure."""
import argparse
import json
import os
import re
import signal
import subprocess
import time
import xml.etree.ElementTree as ET

from ..owner import runtime_owner
from .. import qualify as q
from .context import CONTEXT as C, ENV, PHASE, PYTHON, ROOT, resources, source_pins


def command(name):
    rust = ["cargo", "test", "--offline", "--locked", "--manifest-path", "rust/Cargo.toml"]
    table = {
        "pure": [PYTHON, "-B", "-m", "pytest", "-q", "-o", "addopts=", "-p", "no:cacheprovider",
            "--basetemp", str(C.pytest_root / "pure"), "--junitxml", str(C.lane / "commands/pure/junit.xml"),
            "tests/tools/test_fxnative165_qualification.py", "tests/contracts/test_q121_runtime_owner.py",
            "tests/tools/test_dust164_qualification.py",
            *(["tests/tools/test_fxnative165_n13_oracle.py"] if C.key == "fx-n13-v4" else []),
            *(["tests/tools/test_fxnative165_read_guard.py"] if C.key == "fx-guard-v5" else [])],
        "rust-engine": [*rust, "-p", "quantbt-engine", "--", "--test-threads=1"],
        "rust-dependents": [*rust, *[arg for p in ("domain", "execution", "strategy-ir", "batch", "portfolio", "package")
                                    for arg in ("-p", "quantbt-" + p)], "--", "--test-threads=1"],
        "native-build": [PYTHON, "-m", "maturin", "build", "--offline", "--locked", "--release",
            "--manifest-path", "rust/native_event/Cargo.toml", "--interpreter", PYTHON,
            "--out", str(C.wheels.relative_to(ROOT))],
        "stage": [PYTHON, "-B", "-m", "tools.q121_runtime.fxnative165.candidate"],
        "collect": [PYTHON, "-B", "-m", "tools.q121_runtime.fxnative165.collect"],
        "cold": [PYTHON, "-B", "-m", "tools.q121_runtime.fxnative165.n13_consumer"],
        **{name: [PYTHON, "-B", "-m", "tools.q121_runtime.fxnative165.consumer", name]
           for name in ("identity", "fx", "regression")},
        "architecture": [PYTHON, "-B", "tools/check_module_architecture.py"],
    }
    if name not in table or name not in C.order:
        raise ValueError("unregistered qualification command")
    return table[name]


def spent(lane=None, *, permit_failure=False):
    seconds = 0.0
    for entry in (C.lane if lane is None else lane).glob("commands/*/entry.json"):
        receipt = entry.with_name("receipt.json")
        if not receipt.is_file():
            raise ValueError("nonterminal command; no implicit retry")
        row = json.loads(receipt.read_text())
        seconds += row["wall_seconds"]
        if not permit_failure and row["status"] != "PASS":
            raise ValueError("prior failure retained; successor requires approval")
    return seconds


def environment(name):
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("Q121_", "QUANTBT_", "CARGO_", "RUST", "PYO3_", "PYTEST_"))
           and k not in {"PYTHONPATH", "PYTHONHOME"}}
    env.update(PYTHONPATH=str(ROOT / "src") + os.pathsep + str(ROOT), PYTHONNOUSERSITE="1",
        PYTHONDONTWRITEBYTECODE="1", PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", CARGO_BUILD_JOBS="1",
        CARGO_INCREMENTAL="0", CARGO_NET_OFFLINE="true",
        PYO3_PYTHON=PYTHON, RUST_TEST_THREADS="1", RUSTFLAGS="", CARGO_ENCODED_RUSTFLAGS="",
        RUSTDOCFLAGS="", OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1",
        NUMBA_NUM_THREADS="1", NUMEXPR_NUM_THREADS="1", TMPDIR=str(C.pytest_root),
        NUMBA_CACHE_DIR=str(C.pytest_root / "numba"), MPLCONFIGDIR=str(C.pytest_root / "matplotlib"),
        HYPOTHESIS_STORAGE_DIRECTORY=str(C.pytest_root / "hypothesis"))
    if C.key == "fx-v1":
        env["CARGO_TARGET_DIR"] = str(C.roots[0])
    env[ENV] = C.key
    if name in {"identity", "fx", "regression"}:
        from .candidate import verify
        candidate = verify()
        env.update(PYTHONPATH=str(C.target) + os.pathsep + env["PYTHONPATH"],
            Q121_FX_CAPTURE_ROOT=str(C.lane / "synthetic-calls"),
            Q121_OBSERVATION_V2_NATIVE_ROOT=str(C.target),
            QUANTBT_REPAIR_NATIVE_SHA256=next(v for k, v in candidate["files"].items() if k.endswith(".so")))
    return env


def verify_seal():
    seal = json.loads((C.lane / "seal.json").read_text())
    if seal["pins"] != source_pins():
        raise ValueError("qualification source/roster changed after seal")
    for name, expected in seal.get("predecessor_pins", {}).items():
        if q.digest(ROOT / name) != expected:
            raise ValueError("predecessor evidence/artifact changed: " + name)
    return seal


def predecessors(name):
    order = C.order
    if name not in order:
        raise ValueError("unregistered command")
    for prior in order[:order.index(name)]:
        path = C.lane / "commands" / prior / "receipt.json"
        if not path.is_file() or json.loads(path.read_text())["status"] != "PASS":
            raise ValueError("unqualified predecessor: " + prior)


def run(name):
    start = time.monotonic()
    argv = command(name)
    with runtime_owner(ROOT / ".maturin/q121-runtime-owner.lock", phase="q121165-fx-native",
                       command=argv, inherit_to_child=True) as owner:
        seal = verify_seal()
        predecessors(name)
        remaining = 1800 - seal.get("predecessor_charge_seconds", 0) - seal["preparation_charge_seconds"] - spent()
        if remaining <= 30:
            raise ValueError("no execution budget after cleanup reserve")
        before = resources(entry=True)
        if name == "native-build" and C.wheels.exists():
            raise ValueError("build output must be fresh")
        out = C.lane / "commands" / name
        out.mkdir(parents=True, exist_ok=False)
        C.pytest_root.mkdir(parents=True, exist_ok=True)
        q.save(out / "rust-pins.json", q.pins(rust_only=True))
        q.save(out / "entry.json", dict(command=argv, seal_sha256=q.digest(C.lane / "seal.json"),
            remaining_seconds=remaining, resources=before))
        peak, scratch_peak, failure, child, code = 0, 0, None, None, None
        outputs = {}
        try:
            env = environment(name)
            q.save(out / "environment.json", {k: v for k, v in env.items()
                if k.startswith(("Q121_FX_", "CARGO_", "RUST", "PYO3_", "PYTHON", "PYTEST_"))})
            with (out / "command.log").open("xb") as log:
                child = subprocess.Popen(argv, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT,
                    start_new_session=True, pass_fds=(owner["lock_fd"],))
                while child.poll() is None:
                    peak = max(peak, q.owned_rss(os.getpid()))
                    current = resources()
                    scratch_peak = max(scratch_peak, current["scratch_bytes"])
                    if peak > 2 * 1024**3 or time.monotonic() - start > min(900, remaining - 30):
                        raise ValueError("TIME_OR_RSS_GUARD")
                    time.sleep(.2)
                code = child.wait()
            if code:
                raise ValueError("COMMAND_NONZERO")
            if name.startswith("rust-"):
                text = (out / "command.log").read_text()
                totals = re.findall(r"test result: ok\. (\d+) passed; (\d+) failed;", text)
                if not totals or any(int(failed) for _, failed in totals):
                    raise ValueError("Rust test summaries missing or failed")
                if name == "rust-engine":
                    for function in seal["rust_functions"]:
                        if len(re.findall(r"^test .*::" + re.escape(function) + r" \.\.\. ok$", text, re.M)) != 1:
                            raise ValueError("named FX witness missing or duplicated: " + function)
            if name == "pure":
                cases = list(ET.parse(out / "junit.xml").getroot().iter("testcase"))
                if not cases or any(case.find(t) is not None for case in cases for t in ("failure", "error", "skipped")):
                    raise ValueError("pure witnesses failed/skipped/missing")
            verify_seal()
            if name == "native-build":
                wheels = list(C.wheels.glob("*.whl"))
                if len(wheels) != 1 or wheels[0].is_symlink() or wheels[0].stat().st_size > 4 * 1024**2:
                    raise ValueError("new wheel output missing or oversized")
                outputs = {str(wheels[0].relative_to(ROOT)): q.digest(wheels[0])}
            final = resources()
            scratch_peak = max(scratch_peak, final["scratch_bytes"])
        except BaseException as error:
            failure = repr(error)
            if child is not None and child.poll() is None:
                try:
                    os.killpg(child.pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
                try:
                    child.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    try:
                        os.killpg(child.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    child.wait()
            code = child.returncode if child is not None else None
            final = None
        try:
            unchanged = seal["pins"] == source_pins()
        except BaseException as error:
            unchanged = False
            failure = failure or repr(error)
        if not unchanged:
            failure = failure or "TERMINAL_SOURCE_CHANGED"
        receipt = dict(status="PASS" if failure is None else "FAIL_RETAINED", command=argv,
            exit_code=code, stop_reason=failure, wall_seconds=time.monotonic() - start,
            source_unchanged=unchanged, rust_pins_sha256=q.digest(out / "rust-pins.json"),
            log_sha256=q.digest(out / "command.log") if (out / "command.log").is_file() else None,
            output_wheels=outputs, observed_tree_peak_rss_bytes=peak,
            observed_scratch_peak_bytes=scratch_peak, final_resources=final)
        q.save(out / "receipt.json", receipt)
        print(json.dumps(receipt, sort_keys=True))
        return 0 if receipt["status"] == "PASS" else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name")
    raise SystemExit(run(parser.parse_args().name))
