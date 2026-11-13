"""N04 serial worker: python -I night167_worker.py --arm B1 --entry /sealed.json --workload NAME.

Only {"op":"sample"} and {"op":"close"} are accepted on stdin. The
controller owns launch/resource budgets, repetitions, and durable stderr.
"""
from __future__ import annotations

import argparse
import contextlib
import ctypes
import gc
import hashlib
import importlib
import importlib.machinery
import importlib.util
import json
import os
from pathlib import Path
import resource
import stat
import sys
import sysconfig
import time
import traceback
from types import ModuleType

ROOT = Path(__file__).resolve().parents[2]
SCHEMA = "quantbt.night167.worker.v1"
MAX_FRAME_BYTES = 2 * 1024**2
ARMS = ("B0", "B1", "B2")
WORKLOADS = (
    "generic_callback", "numeric_every_bar", "generic_high_churn",
    "numeric_high_churn", "static_commands", "target_units", "pct_transition",
    "shared_portfolio", "intrabar", "bounded_package", "options",
    "wfo_mode1", "wfo_mode2", "wfo_mode3", "wfo_mode4", "wfo_mode5",
    "plot_report",
)
THREAD_ENV = ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS",
              "NUMBA_NUM_THREADS", "NUMEXPR_NUM_THREADS")


def dumps(value):
    return json.dumps(value, sort_keys=True, allow_nan=False, separators=(",", ":"))


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024**2), b""):
            digest.update(chunk)
    return digest.hexdigest()


def identity_hash(value):
    return hashlib.sha256(dumps(value).encode("utf-8")).hexdigest()


def canonical_path(value, *, directory=False):
    if not isinstance(value, str) or not value or "\x00" in value:
        raise ValueError("path must be a canonical absolute string")
    path = Path(value)
    if not path.is_absolute() or str(path) != value or str(path.resolve(strict=True)) != value:
        raise ValueError(f"noncanonical path: {value}")
    if not (path.is_dir() if directory else path.is_file()):
        raise ValueError(f"wrong path kind: {value}")
    return path


def pin_map(value):
    if not isinstance(value, dict) or not value:
        raise ValueError("nonempty absolute-path SHA256 mapping required")
    result = {}
    for name, expected in value.items():
        canonical_path(name)
        if not isinstance(expected, str) or len(expected) != 64 or any(
                char not in "0123456789abcdef" for char in expected):
            raise ValueError(f"invalid SHA256: {name}")
        result[name] = expected
    return result


def required_pins(workload):
    names = ["tools/q121_runtime/night167_worker.py",
             "tools/q121_runtime/public15_worker.py", "tools/q121_runtime/public15_cases.py"]
    if workload in WORKLOADS[:5]:
        names.append("tools/q121_runtime/probe.py")
    elif workload in {"target_units", "pct_transition", "plot_report"}:
        names.append("benchmarks/native_event/benchmark_phase66_rust_target_vectorized.py")
    elif workload.startswith("wfo_mode"):
        names.append("benchmarks/native_event/benchmark_phase77_1_public_matrix.py")
    else:
        names.append({
            "shared_portfolio": "benchmarks/native_event/benchmark_phase67_shared_portfolio.py",
            "intrabar": "benchmarks/native_event/benchmark_phase69_rust_intrabar.py",
            "bounded_package": "benchmarks/native_event/benchmark_phase68_bounded_package.py",
            "options": "benchmarks/run_options_engine.py",
        }[workload])
    return {str(ROOT / name) for name in names}


def package_members(root):
    members = set()
    for path in root.rglob("*"):
        if path.is_symlink():
            raise ValueError(f"symlink package member: {path}")
        if path.is_file():
            # Traverse cache directories too: symlinks and unknown sources still fail.
            if path.suffix in {".pyc", ".pyo"}:
                continue
            if (path.suffix in {".nbc", ".nbi"} and
                    "__pycache__" in path.relative_to(root).parts[:-1]):
                continue
            members.add(str(canonical_path(str(path))))
        elif not path.is_dir():
            raise ValueError(f"nonregular package member: {path}")
    if not members:
        raise ValueError(f"empty package: {root}")
    return members


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def reject_constant(value):
    raise ValueError(f"nonfinite JSON constant: {value}")


def parse_json(value):
    return json.loads(value, object_pairs_hook=unique_object, parse_constant=reject_constant)


def load_entry(path, arm, workload):
    if arm not in ARMS or workload not in WORKLOADS:
        raise ValueError("unregistered arm/workload")
    path = canonical_path(path)
    if path.stat().st_mode & (stat.S_IWUSR | stat.S_IWGRP | stat.S_IWOTH):
        raise ValueError("entry must be sealed read-only")
    raw = path.read_bytes()
    entry = parse_json(raw)
    if not isinstance(entry, dict) or not {"arms", "pins"} <= entry.keys():
        raise ValueError("entry requires arms and pins")
    arms = entry["arms"]
    if not isinstance(arms, dict) or arm not in arms or not set(arms) <= set(ARMS):
        raise ValueError("entry does not register the selected arm")
    pins = pin_map(entry["pins"])
    if not required_pins(workload) <= pins.keys():
        raise ValueError("entry omits required harness/input-source pins")
    for name, selected in arms.items():
        if not isinstance(selected, dict) or not {
                "core_root", "native_root", "core_version", "native_version", "files"} <= selected.keys():
            raise ValueError(f"invalid arm record: {name}")
        for field in ("core_version", "native_version"):
            if not isinstance(selected[field], str) or not selected[field].strip():
                raise ValueError(f"missing exact {field}: {name}")
        for field, package in (("core_root", "quantbt"), ("native_root", "_quantbt_native")):
            root = canonical_path(selected[field], directory=True)
            canonical_path(str(root / package), directory=True)
        files = pin_map(selected["files"])
        for member, expected in files.items():
            if member in pins and pins[member] != expected:
                raise ValueError(f"conflicting member pins: {member}")
            pins[member] = expected
    session = {"entry_path": str(path), "entry_sha256": hashlib.sha256(raw).hexdigest(),
               "entry": entry, "pins": pins, "arm": arm, "workload": workload}
    verify_entry(session)
    return session


def verify_entry(session):
    path = canonical_path(session["entry_path"])
    if sha256(path) != session["entry_sha256"] or path.stat().st_mode & 0o222:
        raise ValueError("sealed entry changed")
    for name, expected in session["pins"].items():
        if sha256(canonical_path(name)) != expected:
            raise ValueError(f"pinned member changed: {name}")
    for arm, selected in session["entry"]["arms"].items():
        for field, package in (("core_root", "quantbt"), ("native_root", "_quantbt_native")):
            root = canonical_path(selected[field], directory=True) / package
            canonical_path(str(root), directory=True)
            if not package_members(root) <= selected["files"].keys():
                raise ValueError(f"unlisted {arm} {package} member")


def interpreter_dependency_roots(paths):
    configured = sysconfig.get_paths()
    roots = []
    for key in ("purelib", "platlib"):
        value = configured.get(key)
        if not isinstance(value, str) or value not in paths or value in roots:
            continue
        path = Path(value)
        if (path.is_absolute() and str(path) == value and
                str(path.resolve()) == value and path.is_dir()):
            roots.append(value)
    return roots


def clean_sys_path(paths, checkout, dependency_roots=()):
    admitted = (set(dependency_roots) & set(interpreter_dependency_roots(paths))
                if dependency_roots else set())
    return [path for path in paths if path and (
        not Path(path).resolve().is_relative_to(checkout) or path in admitted)]


def isolation_guard():
    if not sys.flags.isolated:
        raise RuntimeError("worker requires Python -I")
    if any(name == "quantbt" or name.startswith("quantbt.") or
           name.startswith("_quantbt_native") or name in {"public15_worker", "public15_cases"}
           for name in sys.modules):
        raise RuntimeError("library/harness imported before explicit isolation")


def load_harness(name):
    path = ROOT / "tools/q121_runtime" / (name + ".py")
    module = ModuleType(name)
    module.__file__ = str(path)
    sys.modules[name] = module
    # Read the pinned source itself, not an unpinned cached bytecode file.
    exec(compile(path.read_bytes(), str(path), "exec"), vars(module))
    return module


def assert_selected(session, evidence):
    selected = session["entry"]["arms"][session["arm"]]
    core = Path(selected["core_root"]) / "quantbt"
    native = Path(selected["native_root"]) / "_quantbt_native"
    evidence.assert_origins(core, native)
    modules = {}
    for name, module in list(sys.modules.items()):
        if not (name == "quantbt" or name.startswith("quantbt.") or
                name == "_quantbt_native" or name.startswith("_quantbt_native.")):
            continue
        filename = getattr(module, "__file__", None)
        if filename is None:
            raise RuntimeError(f"unattested library module: {name}")
        filename = str(canonical_path(filename))
        if filename not in selected["files"]:
            raise RuntimeError(f"unpinned library import: {name}: {filename}")
        modules[name] = filename
    return modules


def require_selected_spec(name, selected, field):
    spec = importlib.util.find_spec(name)
    expected = Path(selected[field]) / name
    if spec is None or spec.origin is None or not spec.submodule_search_locations:
        raise RuntimeError(f"selected package is not importable: {name}")
    origin = canonical_path(spec.origin)
    locations = [canonical_path(str(path), directory=True) for path in spec.submodule_search_locations]
    if not origin.is_relative_to(expected) or locations != [expected] or str(origin) not in selected["files"]:
        raise RuntimeError(f"foreign/unpinned import resolution: {name}: {origin}")


class PinnedSourceLoader(importlib.machinery.SourceFileLoader):
    def __init__(self, name, path, expected):
        super().__init__(name, path)
        self.expected = expected

    def get_code(self, fullname):
        if fullname != self.name:
            raise ImportError(f"pinned loader name mismatch: {fullname}")
        path = canonical_path(self.path)
        source = path.read_bytes()
        if hashlib.sha256(source).hexdigest() != self.expected:
            raise ValueError(f"pinned member changed: {path}")
        # Never delegate to SourceFileLoader's bytecode cache lookup.
        return compile(source, str(path), "exec", dont_inherit=True)


class PinnedExtensionLoader(importlib.machinery.ExtensionFileLoader):
    def __init__(self, name, path, expected):
        super().__init__(name, path)
        self.expected = expected

    def verify(self):
        if sha256(canonical_path(self.path)) != self.expected:
            raise ValueError(f"pinned member changed: {self.path}")

    def create_module(self, spec):
        self.verify()
        return super().create_module(spec)

    def exec_module(self, module):
        self.verify()
        return super().exec_module(module)


class PinnedPackageFinder:
    def __init__(self, selected):
        self.roots = {
            package: canonical_path(str(Path(selected[field]) / package), directory=True)
            for package, field in (("quantbt", "core_root"), ("_quantbt_native", "native_root"))
        }
        self.files = dict(selected["files"])

    def find_spec(self, fullname, path=None, target=None):
        package, _, tail = fullname.partition(".")
        if package not in self.roots:
            return None
        expected = self.roots[package].joinpath(*tail.split(".")) if tail else self.roots[package]
        if tail and (path is None or list(path) != [str(expected.parent)]):
            raise RuntimeError(f"foreign/unpinned import resolution: {fullname}")
        spec = importlib.machinery.PathFinder.find_spec(fullname, path)
        if spec is None or spec.origin is None:
            raise RuntimeError(f"selected module is not importable: {fullname}")
        origin = canonical_path(spec.origin)
        is_package = spec.submodule_search_locations is not None
        if (not tail and not is_package) or (is_package and list(
                spec.submodule_search_locations) != [str(expected)]):
            raise RuntimeError(f"foreign/unpinned import resolution: {fullname}: {origin}")
        base = expected / "__init__" if is_package else expected
        if str(origin) not in self.files:
            raise RuntimeError(f"foreign/unpinned import resolution: {fullname}: {origin}")
        if origin == Path(str(base) + ".py") and isinstance(
                spec.loader, importlib.machinery.SourceFileLoader):
            loader = PinnedSourceLoader(fullname, str(origin), self.files[str(origin)])
        elif origin in {Path(str(base) + suffix) for suffix in
                        importlib.machinery.EXTENSION_SUFFIXES} and isinstance(
                            spec.loader, importlib.machinery.ExtensionFileLoader):
            loader = PinnedExtensionLoader(fullname, str(origin), self.files[str(origin)])
        else:
            raise RuntimeError(f"sourceless/foreign import resolution: {fullname}: {origin}")
        return importlib.util.spec_from_file_location(
            fullname, str(origin), loader=loader,
            submodule_search_locations=[str(expected)] if is_package else None)


def isolate(session):
    isolation_guard()
    verify_entry(session)
    selected = session["entry"]["arms"][session["arm"]]
    sys.dont_write_bytecode = True
    dependency_roots = interpreter_dependency_roots(sys.path)
    sys.path[:] = clean_sys_path(sys.path, ROOT, dependency_roots=dependency_roots)
    sys.path[:0] = list(dict.fromkeys((selected["native_root"], selected["core_root"])))
    sys.meta_path.insert(0, PinnedPackageFinder(selected))
    require_selected_spec("quantbt", selected, "core_root")
    require_selected_spec("_quantbt_native", selected, "native_root")
    evidence = load_harness("public15_worker")
    core = importlib.import_module("quantbt")
    native = importlib.import_module("_quantbt_native")
    for module, field in ((core, "core_version"), (native, "native_version")):
        if getattr(module, "__version__", None) != selected[field]:
            raise ValueError(f"exact {field} mismatch; no same-version artifact fallback")
    modules = assert_selected(session, evidence)
    binaries = {name: sha256(path) for name, path in modules.items()
                if name.startswith("_quantbt_native") and
                any(path.endswith(suffix) for suffix in importlib.machinery.EXTENSION_SUFFIXES)}
    if not binaries:
        raise ValueError("selected native package did not expose a pinned extension")
    cases = load_harness("public15_cases")
    placeholders = {"diagnostics_mode5", "apf", "new_finance_sparse"}
    if set(cases.ROSTER) - placeholders != set(WORKLOADS):
        raise ValueError("public15 exact17 workload roster changed")
    identity = {"arm": session["arm"], "python": sys.executable,
                "python_isolated": bool(sys.flags.isolated),
                "entry_path": session["entry_path"], "entry_sha256": session["entry_sha256"],
                "artifact_sha256": identity_hash(selected),
                "pins_sha256": identity_hash(session["entry"]["pins"]),
                "core_import": str(canonical_path(core.__file__)),
                "native_import": str(canonical_path(native.__file__)),
                "core_root": str(Path(selected["core_root"]) / "quantbt"),
                "native_root": str(Path(selected["native_root"]) / "_quantbt_native"),
                "core_version": core.__version__, "native_version": native.__version__,
                "native_modules": {key: value for key, value in modules.items()
                                   if key.startswith("_quantbt_native")},
                "native_binary_sha256": binaries, "isolated_sys_path": list(sys.path),
                "dependency_roots": dependency_roots,
                "numeric_threads": {name: os.environ.get(name) for name in THREAD_ENV}}
    return evidence, cases, identity


def rss_bytes():
    for row in Path("/proc/self/status").read_text().splitlines():
        if row.startswith("VmRSS:"):
            return int(row.split()[1]) * 1024
    raise RuntimeError("VmRSS unavailable")


def resources():
    return {"rss_bytes": rss_bytes(),
            "peak_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024}


@contextlib.contextmanager
def side_effects_to_stderr():
    stdout = sys.stdout
    stdout.flush()
    libc = ctypes.CDLL(None)
    libc.fflush.argtypes = [ctypes.c_void_p]
    libc.fflush.restype = ctypes.c_int
    saved = os.dup(1)
    try:
        os.dup2(2, 1)
        with contextlib.redirect_stdout(sys.stderr):
            try:
                yield
            finally:
                stdout.flush()
                sys.stdout.flush()
                if libc.fflush(None) != 0:
                    raise OSError("native stdout/stderr flush failed")
    finally:
        os.dup2(saved, 1)
        os.close(saved)


def prepare_case(session, evidence, cases):
    before = rss_bytes()
    started = time.perf_counter_ns()
    case = cases.make_case(session["workload"])
    elapsed = time.perf_counter_ns() - started
    contract = evidence.canonical(case.contract)
    provenance = evidence.canonical(case.provenance)
    for item in provenance:
        path = str(canonical_path(str(ROOT / item["path"])))
        if session["pins"].get(path) != item["file_sha256"]:
            raise ValueError(f"unsealed input factory: {path}")
    assert_selected(session, evidence)
    return case, contract, provenance, {
        "fixture_setup_wall_ns": elapsed, "fixture_setup_rss_before_bytes": before,
        "fixture_setup_rss_after_bytes": rss_bytes(),
        "fixture_setup_peak_rss_bytes": resources()["peak_rss_bytes"],
    }


def request_op(line):
    request = parse_json(line)
    if not isinstance(request, dict) or set(request) != {"op"} or request["op"] not in ("sample", "close"):
        raise ValueError("request must be exactly {op: sample|close}")
    return request["op"]


def encode_frame(row):
    frame = dumps(row) + "\n"
    if len(frame.encode("utf-8")) >= MAX_FRAME_BYTES:
        raise ValueError("worker JSON frame must be strictly below 2MiB")
    return frame


def emit(row):
    try:
        frame = encode_frame(row)
    except ValueError:
        # Preserve full oversized evidence in the controller's durable stderr.
        sys.stderr.write(dumps(row) + "\n")
        sys.stderr.flush()
        raise
    sys.stdout.write(frame)
    sys.stdout.flush()


def emit_failure(failure):
    try:
        emit(failure)
    except ValueError:
        # emit already preserved the complete packet; the protocol gets its identity.
        payload = dumps(failure).encode("utf-8")
        emit({"schema": SCHEMA, "type": "error", "status": "ERROR",
              "arm": failure["arm"], "workload": failure["workload"],
              "stage": failure["stage"], "sample_index": failure["sample_index"],
              "error_type": "OversizedFailurePacket",
              "error": "complete failure packet retained on stderr, not truncated",
              "stderr_packet_sha256": hashlib.sha256(payload).hexdigest(),
              "stderr_packet_bytes": len(payload)})


def run(args):
    base = {"schema": SCHEMA, "arm": args.arm, "workload": args.workload}
    stage, sample_index, row = "entry", 0, {}
    session = None
    evidence = None
    try:
        with side_effects_to_stderr():
            isolation_guard()
            session = load_entry(args.entry, args.arm, args.workload)
            stage = "isolation"
            evidence, cases, identity = isolate(session)
            stage = "fixture"
            case, contract, provenance, setup = prepare_case(session, evidence, cases)
            contract_sha = identity_hash(contract)
            pools = evidence.observed_pools()
        emit({**base, "type": "ready", "status": "READY", "identity": identity,
              "contract": contract, "contract_sha256": contract_sha,
              "input_factories": provenance, "observed_numeric_pools": pools, **setup})
        for line in sys.stdin:
            stage = "protocol"
            op = request_op(line)
            if op == "close":
                with side_effects_to_stderr():
                    stage = "close_verification"
                    verify_entry(session)
                    assert_selected(session, evidence)
                emit({**base, "type": "closed", "status": "CLOSED",
                      "source_unchanged": True, "entry_sha256": session["entry_sha256"],
                      "samples": sample_index})
                return 0
            sample_index += 1
            row = {**base, "type": "sample", "sample_index": sample_index,
                   "contract_sha256": contract_sha, "entry_sha256": session["entry_sha256"],
                   "artifact_sha256": identity["artifact_sha256"],
                   "core_import": identity["core_import"], "native_import": identity["native_import"],
                   "timing_scope": "case.call only; fixture setup/imports and result evidence excluded",
                   "fixture_setup_reused_from_ready": True,
                   "public_call_completed": False}
            with side_effects_to_stderr():
                row.update(setup)
                row["rss_before_bytes"] = rss_bytes()
                stage = "public_call"
                started = time.perf_counter_ns()
                try:
                    result = case.call()
                finally:
                    row["wall_ns"] = time.perf_counter_ns() - started
                row["public_call_completed"] = True
                row["rss_after_call_bytes"] = rss_bytes()
                stage = "result_evidence"
                evidence_started = time.perf_counter_ns()
                try:
                    row.update(evidence.result_evidence(result, case))
                finally:
                    row["result_evidence_wall_ns"] = time.perf_counter_ns() - evidence_started
                stage = "origin_verification"
                assert_selected(session, evidence)
                row.update(status=row.get("status", "MEASURED"),
                           rss_after_bytes=rss_bytes(), peak_rss_bytes=resources()["peak_rss_bytes"],
                           observed_numeric_pools=evidence.observed_pools(),
                           timing_partitions={"public_call_ns": row["wall_ns"],
                                              "other_partitions": "UNINSTRUMENTED_NOT_INFERRED"})
                del result
                gc.collect()
                if row["status"] != "MEASURED":
                    stage = "close_verification"
                    verify_entry(session)
                    row["pins_unchanged"] = True
            emit(row)
            if row["status"] != "MEASURED":
                return 1
            row = {}
        raise EOFError("stdin ended without explicit close")
    except Exception as error:
        failure = {**base, **row, "type": "error", "status": "ERROR", "stage": stage,
                   "sample_index": sample_index, "error_type": type(error).__name__,
                   "error": str(error), "traceback": traceback.format_exc()}
        with side_effects_to_stderr():
            traceback.print_exc(file=sys.stderr)
            try:
                failure.update(resources())
            except Exception as resource_error:
                failure.update(rss_bytes=None, peak_rss_bytes=None,
                               resource_error=str(resource_error),
                               resource_error_type=type(resource_error).__name__,
                               resource_traceback=traceback.format_exc())
            failure["observed_numeric_pools"] = None
            if evidence is not None:
                try:
                    failure["observed_numeric_pools"] = evidence.observed_pools()
                except Exception as pool_error:
                    failure.update(pool_error=str(pool_error),
                                   pool_error_type=type(pool_error).__name__,
                                   pool_traceback=traceback.format_exc())
            else:
                failure["numeric_pools_unavailable"] = "ISOLATION_NOT_COMPLETED"
            if session is not None:
                try:
                    verify_entry(session)
                    failure["pins_unchanged"] = True
                except Exception as pin_error:
                    failure.update(pins_unchanged=False, pin_error=str(pin_error),
                                   pin_error_type=type(pin_error).__name__)
        emit_failure(failure)
        return 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--arm", choices=ARMS, required=True)
    parser.add_argument("--entry", required=True)
    parser.add_argument("--workload", choices=WORKLOADS, required=True)
    return run(parser.parse_args())


if __name__ == "__main__":
    raise SystemExit(main())
