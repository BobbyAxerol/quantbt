"""Approved local-boolean source successor; no financial/native execution."""
import ast
from datetime import datetime
import gzip
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
import traceback

from . import controller_controls_source as base
from . import controller_error_source as prior
from . import packet_a_source as owner
from .owner import runtime_owner

ROOT, PARENT = prior.ROOT, prior.PARENT
LANE = PARENT / "controller-helper-scope-07"
SCRATCH = LANE / "scratch"
START = "2026-11-14T16:25:57Z"
END = "2026-11-14T16:55:57Z"
DEADLINE = datetime.fromisoformat(END).timestamp()
PRIOR_ENTRY_SHA = "8e36d2424b0388fbd7e1d08c5633f75ebfee47144c91cba29fb05bbc920f096c"
BASE_COMMIT = "af1763a"
CHANGED = ("tools/q121_runtime/controller_error_routes.py",
           "tests/q12116/test_controller_error_routes.py")
TESTS = ("tests/q12116/test_controller_helper_scope.py",
         "tests/q12116/test_controller_error_routes.py",
         "tests/q12116/test_controller_error_ingress.py")
REGISTRATION = "docs/upgrades/q121-16/PACKET_B_HELPER_SCOPE_REGISTRATION.md"
BASE_RESOURCES = base.resources


def resources():
    row = BASE_RESOURCES()
    combined = row["retained_bytes"] + sum(base.allocated(PARENT / name) for name in (
        "controller-output-proof-02", "controller-output-proof-03", "controller-output-proof-04",
        "controller-output-bound-05", "controller-error-composition-06"))
    if row["retained_bytes"] > 1024**2 or combined > 8*1024**2:
        raise RuntimeError("HELPER_SCOPE_RETAINED_GUARD")
    return row | dict(combined_retained_bytes=combined)


def predecessors():
    earlier = prior.inherited()
    path = prior.LANE / "entry.json"
    if owner.digest(path) != PRIOR_ENTRY_SHA:
        raise ValueError("predecessor06 entry changed")
    return earlier, json.loads(path.read_bytes())


def verify():
    _, previous = predecessors()
    entry = json.loads((LANE / "entry.json").read_bytes())
    expected = dict(previous["pins"])
    expected.update(entry["pins"])
    bad = [name for name, digest in expected.items()
           if not (ROOT/name).is_file() or (ROOT/name).is_symlink() or owner.digest(ROOT/name) != digest]
    if bad:
        raise ValueError("helper scope sealed source/evidence invalidation: " + repr(bad))
    return entry


def configure():
    base.LANE, base.SCRATCH, base.START, base.DEADLINE = LANE, SCRATCH, START, DEADLINE
    base.TESTS, base.resources = TESTS, resources
    base.configure()
    owner.verify = verify


def reuse_evidence(previous):
    originals = {name: subprocess.check_output(["git", "show", BASE_COMMIT+":"+name], cwd=ROOT).decode()
                 for name in CHANGED}
    import hashlib
    if any(hashlib.sha256(raw.encode()).hexdigest() != previous["pins"][name]
           for name, raw in originals.items()):
        raise ValueError("predecessor Git source does not match sealed source")
    old, new = [ast.parse(raw) for raw in (originals[CHANGED[0]], (ROOT/CHANGED[0]).read_text())]
    old_functions = {n.name:n for n in old.body if isinstance(n, ast.FunctionDef)}
    new_functions = {n.name:n for n in new.body if isinstance(n, ast.FunctionDef)}
    changed = {"_audit_sources", "routes_certificate"}
    added = {"_price_policy_boolean", "_helper_scope_audit"}
    if set(new_functions) != set(old_functions) | added:
        raise ValueError("source successor function scope changed")
    if any(ast.dump(node) != ast.dump(new_functions[name]) for name, node in old_functions.items()
           if name not in changed):
        raise ValueError("unapproved source function changed")
    if ast.dump(old_functions["_enum_variants"], include_attributes=True) != ast.dump(
            new_functions["_enum_variants"], include_attributes=True):
        raise ValueError("batch parser enum code/positions dependency changed")
    globals_ = lambda tree:[ast.dump(n) for n in tree.body if not isinstance(n, ast.FunctionDef)]
    if globals_(old) != globals_(new):
        raise ValueError("module initialization/import/global dependency changed")
    rows = json.loads((prior.LANE/"pure-nodes.json").read_bytes())["results"]
    passed = sorted({r["nodeid"] for r in rows if r["when"] == "call" and r["outcome"] == "passed"})
    if len(passed) != 29 or any(not node.startswith("tests/q12116/test_controller_error_shapes.py::")
                              for node in passed):
        raise ValueError("exact29 predecessor shape nodes required")
    for node in passed:
        stages = [r for r in rows if r["nodeid"] == node]
        if len(stages) != 3 or any(r["outcome"] != "passed" for r in stages):
            raise ValueError("incomplete predecessor node")
    receipt = json.loads((prior.LANE/"commands/pure/receipt.json").read_bytes())
    if receipt["log_sha256"] != owner.digest(prior.LANE/"commands/pure/command.log"):
        raise ValueError("predecessor log changed")
    certs = json.loads(gzip.decompress((prior.PRIOR/"full-exact-certificates.json.gz").read_bytes()))
    runtime = certs["B01"]["error_certificate"]["planned_traceback"]
    if runtime["python_version"] != sys.version or runtime["formatter_sha256"] != owner.digest(
            Path(traceback.__file__)):
        raise ValueError("predecessor Python/formatter dependency changed")
    return originals, dict(nodes=passed, count=29, base_verified_count=743, total_reused_count=772,
        enum_ast_and_positions_unchanged=True, module_globals_imports_unchanged=True,
        python_version=sys.version, formatter_sha256=runtime["formatter_sha256"],
        failed_predecessor_command_retained=True, financial_accounts_rerun=0)


def seal():
    if LANE.exists() or time.time() + 180 >= DEADLINE:
        raise ValueError("fresh helper-scope seal and sufficient wall required")
    earlier, previous = predecessors()
    before = resources()
    if before["combined_retained_bytes"] + 1024**2 > 8*1024**2:
        raise ValueError("full1MiB forecast does not fit combined cap")
    bad = [n for n,h in previous["pins"].items() if n not in CHANGED
           and owner.digest(ROOT/n) != h]
    if bad:
        raise ValueError("unapproved predecessor source delta: " + repr(bad))
    originals, reuse = reuse_evidence(previous)
    subprocess.run(["git", "check-ignore", "-q", str(LANE.relative_to(ROOT))], cwd=ROOT, check=True)
    names = subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z", "--",
        "tools/q121_runtime", *TESTS, REGISTRATION,
        "docs/upgrades/q121-16/PACKET_B_HELPER_SCOPE_SUCCESSOR_PROPOSAL.md"], cwd=ROOT).decode().split("\0")
    inherited = set(earlier["pins"]) | set(previous["pins"])
    fresh = {n for n in names if n and n not in inherited and (ROOT/n).is_file()} | set(CHANGED)
    fresh.update(str(p.relative_to(ROOT)) for p in prior.LANE.rglob("*") if p.is_file())
    owner.save(LANE/"predecessor-sources.json", originals)
    fresh.add(str((LANE/"predecessor-sources.json").relative_to(ROOT)))
    owner.save(LANE/"entry.json", dict(schema="quantbt.controller_helper_scope.source.v1",
        started_utc=START, deadline_utc=END, base_commit=BASE_COMMIT,
        pins={n:owner.digest(ROOT/n) for n in sorted(fresh)},
        inherited_entry_sha256=prior.BASE_ENTRY_SHA256, inherited_pins=len(earlier["pins"]),
        predecessor_entry_sha256=PRIOR_ENTRY_SHA, authorized_source_delta=CHANGED, reuse=reuse,
        tests=TESTS, expected_fresh_nodes=30, forecast_new_retained_bytes=1024**2, resources=before,
        limits=dict(command_seconds=180, metadata_seconds=20, rss_bytes=512*1024**2,
            combined_retained_bytes=8*1024**2, scratch_bytes=64*1024**2),
        native_execution_authorized=False))
    verify()
    return dict(status="SEALED_HELPER_SCOPE_SOURCE_ONLY", reused_nodes=772, expected_fresh_nodes=30)


def bootstrap():
    from importlib.machinery import ModuleSpec
    from types import ModuleType
    for suffix in ("", "core", "contracts", "backends", "viz", "diagnostics", "diagnostics.apf",
                   "mode5", "mode5.diagnostics", "mode5.dossier", "optimization", "metrics"):
        name = "quantbt" + ("." + suffix if suffix else "")
        module = ModuleType(name)
        module.__path__ = [str(ROOT/"src/quantbt"/suffix.replace(".", "/"))]
        module.__package__, module.__spec__ = name, ModuleSpec(name, loader=None, is_package=True)
        sys.modules[name] = module


def export():
    from .controller_bound_errors import source_error_domain
    from .controller_controls import pilot_roster
    from .controller_error_routes import routes_certificate
    from .controller_error_ingress import ingress_certificate
    from .controller_error_shapes import supported_certificate
    roster = pilot_roster()
    domain = source_error_domain("B01", roster["B01"])
    routes, ingress = routes_certificate(domain), ingress_certificate(domain)
    value = dict(schema="quantbt.controller_error_composition.v1",
        cases={name:supported_certificate(name, request, domain) for name,request in roster.items()},
        routes=routes, ingress=ingress,
        reused_authored_packets=dict(path=str((prior.LANE/"authored-failure-test-packets.tar.gz").relative_to(ROOT)),
            sha256=owner.digest(prior.LANE/"authored-failure-test-packets.tar.gz"), rerun=False),
        complete_output_bound=False, native_execution_authorized=False)
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+"\n").encode()
    with (LANE/"error-certificates.json.gz").open("xb") as stream:
        stream.write(gzip.compress(raw, mtime=0))
    owner.save(LANE/"certificate-summary.json", dict(status="SUPPORTED_SOURCE_FIELDS_QUALIFIED_FULL_ENVELOPE_HELD",
        routes=routes, ingress=ingress, cases=len(roster), raw_bytes=len(raw),
        full_certificates_sha256=owner.digest(LANE/"error-certificates.json.gz"),
        complete_output_bound=False, native_execution_authorized=False))


def worker(kind):
    verify()
    bootstrap()
    if kind in ("pure", "architecture"):
        return owner.worker(kind)
    boundary = owner.NoNative()
    sys.meta_path.insert(0, boundary)
    sys.addaudithook(owner.no_runtime_io)
    if kind == "collect":
        import pytest
        class Collection:
            def pytest_collection_finish(self, session):
                self.nodes = [item.nodeid for item in session.items]
        collection = Collection()
        code = pytest.main(["-q", "--collect-only", "--noconftest", "-p", "no:cacheprovider", *TESTS],
                           plugins=[collection])
        nodes = getattr(collection, "nodes", [])
        owner.save(LANE/"collection.json", dict(exitstatus=int(code), nodes=nodes))
        if code or len(nodes) != 30 or len(set(nodes)) != len(nodes):
            raise ValueError("exact30 unique nodes required before pure launch")
    else:
        export()
        code = 0
    if boundary.denied or owner.IO_DENIALS:
        raise RuntimeError("HELPER_SCOPE_BOUNDARY_DENIAL")
    verify()
    return int(code)


def command(kind):
    verify()
    past = {p.parent.name:json.loads(p.read_bytes()) for p in LANE.glob("commands/*/receipt.json")}
    if any(r["returncode"] or r["guard_failure"] for r in past.values()):
        raise RuntimeError("FAIL_RETAINED_NO_AUTOMATIC_SUCCESSOR")
    prerequisite = {"pure":"collect", "export":"pure", "architecture":"export"}.get(kind)
    if prerequisite and prerequisite not in past:
        raise ValueError("helper-scope prerequisite missing: " + prerequisite)
    timeout = {"collect":10, "pure":90, "export":60, "architecture":20}[kind]
    debit = 20 + sum(r["elapsed_seconds"] for r in past.values())
    if debit + timeout + 15 > 180 or time.time() + timeout + 15 >= DEADLINE:
        raise RuntimeError("HELPER_SCOPE_TIME_BUDGET")
    out = LANE/"commands"/kind
    out.mkdir(parents=True, exist_ok=False)
    SCRATCH.mkdir(parents=True, exist_ok=True)
    argv = [sys.executable, "-B", "-m", __spec__.name, "worker", kind]
    owner.save(out/"intent.json", dict(argv=argv, timeout_seconds=timeout, prior_debit_seconds=debit))
    env = dict(os.environ, PYTHONNOUSERSITE="1", PYTHONDONTWRITEBYTECODE="1", PYTHONPATH=str(ROOT),
        PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", TMPDIR=str(SCRATCH), OMP_NUM_THREADS="1",
        OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", NUMBA_NUM_THREADS="1")
    for name in ("PYTEST_ADDOPTS", "PYTEST_PLUGINS"):
        env.pop(name, None)
    start, peak, child, code, failure = time.monotonic(), 0, None, -1, None
    try:
        with runtime_owner(ROOT/".maturin/q121-runtime-owner.lock", phase="Q121-16.6-helper-scope",
                           command=argv, inherit_to_child=True) as lock:
            resources()
            with (out/"command.log").open("xb") as stream:
                child = subprocess.Popen(argv, cwd=ROOT, env=env, stdout=stream, stderr=subprocess.STDOUT,
                    start_new_session=True, pass_fds=(lock["lock_fd"],))
                while child.poll() is None:
                    peak = max(peak, owner.owned_rss(os.getpid()))
                    resources()
                    if peak > 512*1024**2 or time.monotonic()-start >= timeout or time.time() >= DEADLINE:
                        raise RuntimeError("HELPER_SCOPE_RSS_OR_TIME_GUARD")
                    time.sleep(.05)
                code = child.wait()
            verify()
    except BaseException as error:
        failure = f"{type(error).__name__}: {error}"
        if child is not None:
            if child.poll() is None:
                os.killpg(child.pid, signal.SIGKILL)
            code = child.wait()
    row = dict(returncode=code, guard_failure=failure, elapsed_seconds=time.monotonic()-start,
        peak_owned_rss_bytes=peak, prior_debit_seconds=debit, native_imports=0, financial_accounts=0,
        log_sha256=owner.digest(out/"command.log") if (out/"command.log").is_file() else None)
    owner.save(out/"receipt.json", row)
    return row


def main():
    configure()
    action = sys.argv[1]
    if action == "worker":
        return worker(sys.argv[2])
    if action == "cleanup":
        from . import apf166_grid_cleanup as cleanup
        cleanup.lane.configure = lambda number:configure()
        cleanup.allocated = base.allocated
        row = cleanup.cleanup(7)
        verify()
    else:
        row = seal() if action == "seal" else command(action)
    print(json.dumps(row, sort_keys=True))
    return int(bool(row.get("returncode") or row.get("guard_failure")))


if __name__ == "__main__":
    raise SystemExit(main())
