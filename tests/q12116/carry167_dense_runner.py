"""Two admitted dense original-engine accounts, no search or native build."""
from datetime import datetime, timezone
import ast
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import time

from tools.q121_runtime import qualify as q
from tools.q121_runtime import carry167_full_lane as full
from tools.q121_runtime import carry167_role_lane as role_lane
from tools.q121_runtime import carry167_capacity_lane as source_lane
from tools.q121_runtime.controller_ingress_native import spent as terminal_spent
from tools.q121_runtime.final166_visual_lane import verify
from . import carry167_dense_roles as roles

ROOT = full.ROOT
ADMISSION = "docs/upgrades/q121-16/CARRY_DENSE_HARNESS_CUSTODY_SUCCESSOR.md"
HELPERS = ("tests/q12116/carry167_dense_roles.py", "tests/q12116/carry167_dense_runner.py",
    "tests/q12116/test_carry167_dense_roles.py", "docs/upgrades/q121-16/CARRY_DENSE_ROLE_ADMISSION.md")
TEST_FILE = "tests/q12116/test_carry167_dense_roles.py"
TESTS = tuple(TEST_FILE + "::" + name for name in (
    "test_resource_guard_does_not_subtract_separate_scratch_scan", "test_global_resource_snapshot_avoids_unrelated_lane_rescan",
    "test_complete_command_verdict_never_promotes_inner_failure_or_excess_time"))
PREVIOUS = ROOT / full.BASE / "carry-dense-role-01"
GRANTS = {"control-" + name:1 for name in roles.CASES}
ORDER = ("pure", "architecture", "stage", "surface", "prepare", *GRANTS, "reconcile")
DEADLINE = datetime(2026, 11, 16, 8, 13, tzinfo=timezone.utc).timestamp()


class Context(role_lane.Context):
    @property
    def lane(self): return self.root / full.BASE / "carry-dense-role-02"
    @property
    def native_receipt(self): return self.root / full.PRODUCER / "commands/native-build/receipt.json"
    @property
    def native_pins(self): return self.native_receipt.with_name("rust-pins.json")
    @property
    def wheels(self): return self.root / full.PRODUCER / "wheels"
    @property
    def order(self): return ORDER
    @property
    def tests(self): return TESTS
    def command(self, name):
        if name not in ORDER: raise ValueError("exact dense-pair command required")
        return [self.python, "-B", "tools/check_module_architecture.py"] if name == "architecture" else [
            self.python, "-B", "-m", "tests.q12116.carry167_dense_runner", "worker", name]


def read(path):
    return full.read(path)


def spent(context, *, permit_failure=False):
    previous = read(PREVIOUS / "cleanup/receipt.json")
    total = 245 + previous["wall_seconds"]
    for entry in (context.lane / "custody").glob("*/entry.json"):
        result = read(entry.with_name("result.json"))
        if (not permit_failure and result["status"] != "PASS") or result["entry_sha256"] != q.digest(entry):
            raise ValueError("complete-command failure/custody retained")
        inner = entry.parent.parent.parent / "commands" / entry.parent.name / "receipt.json"
        if result["inner_receipt_sha256"] is not None and q.digest(inner) != result["inner_receipt_sha256"]:
            raise ValueError("inner command receipt drift")
        total += result["wall_seconds"]
    return total


def complete_verdict(inner, seconds, maximum, *, now):
    if type(inner) is not dict or inner.get("source_unchanged") is not True or inner.get("status") != "PASS":
        return "FAIL_RETAINED", "INNER_COMMAND_NOT_CURRENT_PASS"
    if (any(type(v) not in (int, float) or not math.isfinite(v) for v in (seconds, maximum, now))
            or not 0 <= seconds < maximum or now >= DEADLINE):
        return "FAIL_RETAINED", "COMPLETE_COMMAND_TIME_GUARD"
    return "PASS", None


def resources(context, *, entry=False):
    fs = os.statvfs(ROOT)
    scratch = source_lane.retained_allocation((context.lane / "scratch",))
    retained = source_lane.retained_allocation((context.lane,))
    roots = tuple(ROOT / ".maturin" / name for name in ("q121-16-6", "q121-16-7", "q121-16-8"))
    if (context.lane / "seal.json").exists():
        sealed = read(context.lane / "seal.json")
        other, prior = sealed["global_other_retained_bytes"], sealed["prior_lane_retained_bytes"]
    else:
        other = source_lane.retained_allocation(roots, exclude=context.lane)
        prior = source_lane.retained_allocation((PREVIOUS,))
    global_bytes, combined = other + retained, prior + retained
    ram = next(int(row.split()[1])*1024 for row in Path("/proc/meminfo").read_text().splitlines()
        if row.startswith("MemAvailable:"))
    forecast = max(0, 128*1024**2-scratch) + max(0, 48*1024**2-combined)
    if (fs.f_bavail*fs.f_frsize < 5*1024**3+forecast or fs.f_favail < 10000 or ram < 512*1024**2
            or scratch > 128*1024**2 or combined > 48*1024**2
            or global_bytes + max(0, 48*1024**2-combined) > 5*1024**3//4):
        raise ValueError("DENSE_ROLE_RESOURCE_GUARD")
    return dict(free_bytes=fs.f_bavail*fs.f_frsize, free_inodes=fs.f_favail, ram_available_bytes=ram,
        scratch_bytes=scratch, retained_bytes=retained, combined_retained_bytes=combined,
        global_retained_bytes=global_bytes, global_other_retained_bytes=other, prior_lane_retained_bytes=prior)


def allowance(context, name, sealed, debit):
    outer = read(context.lane / "custody" / name / "entry.json")
    maximum = 120 if name in GRANTS else 180
    remaining = min(1800-debit-30, DEADLINE-time.time()-30,
        maximum-(time.monotonic()-outer["started_monotonic"])-20)
    used = sum(read(path).get("financial_attempt_slots_debited", 0)
        for path in (context.lane / "commands").glob("*/entry.json"))
    already = (context.lane / "commands" / name / "entry.json").exists()
    if used + (0 if already else GRANTS.get(name, 0)) > 2:
        raise ValueError("two dense account-attempt slots exhausted")
    if remaining < (45 if name in GRANTS else 5):
        raise ValueError("whole dense command and exit allowance required")
    return remaining


def seal(context, *, writers_done):
    if not writers_done or context.lane.exists() or time.time()+120 >= DEADLINE:
        raise ValueError("finished writers and fresh dense-pair lane required")
    full.native_identity(context)
    source = full.source_inventory(full.Context("prepare"))
    if not all(node.startswith(TEST_FILE + "::") for node in TESTS) or TEST_FILE not in HELPERS:
        raise ValueError("exact test file and separate registered node roster required")
    for name in (*HELPERS, ADMISSION): source[name] = q.digest(ROOT / name)
    deps = full.python_dependencies()
    pins = {**source, **deps["pins"]}
    old = read(PREVIOUS / "seal.json")
    images = read(PREVIOUS / "prelaunch-successor-source.json")["images"]
    for name, sha in old["pins"].items():
        if name in images:
            image = images[name]
            if image["sha256"] != sha or hashlib.sha256(image["source"].encode()).hexdigest() != sha:
                raise ValueError("exact dense predecessor preimage required")
        elif q.digest(ROOT / name) != sha:
            raise ValueError("unrelated dense source/dependency changed")
    previous_tests = read(PREVIOUS / "commands/pure/test-results.json")
    reused = [node for node in previous_tests["collected"] if "test_resource_guard_" not in node]
    if (len(reused) != 11 or previous_tests["exit_code"] or previous_tests["nonpass"]
            or previous_tests["collection_errors"] or previous_tests["boundary_denials"]):
        raise ValueError("exact11 unchanged predecessor role nodes required")
    old_tree = ast.parse(images[TEST_FILE]["source"])
    current_tree = ast.parse((ROOT / TEST_FILE).read_text())
    current_nodes = {node.name:node for node in current_tree.body if isinstance(node, ast.FunctionDef)}
    for node in old_tree.body:
        if isinstance(node, ast.FunctionDef) and not node.name.startswith("test_resource_guard_"):
            if ast.dump(node, include_attributes=False) != ast.dump(current_nodes[node.name], include_attributes=False):
                raise ValueError("reused dense role test body/decorators changed")
    for path in PREVIOUS.rglob("*"):
        if path.is_file() and not path.is_relative_to(PREVIOUS / "scratch"):
            pins[str(path.relative_to(ROOT))] = q.digest(path)
    old = role_lane.old.OLD
    for folder in (old / "inputs", old / "commands/prepare", context.native_receipt.parent, context.wheels):
        for path in folder.rglob("*"):
            if path.is_symlink(): raise ValueError("source/input/native links not allowed")
            if path.is_file(): pins[str(path.relative_to(ROOT))] = q.digest(path)
    for path in (old / "prepared.json", old / "input-roundtrip.json", context.native_pins,
            Path(context.python).resolve(), ROOT / ".venv/pyvenv.cfg"):
        pins[str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path)] = q.digest(path)
    state = resources(context, entry=True)
    subprocess.run(["git", "check-ignore", "-q", str(context.lane.relative_to(ROOT))], cwd=ROOT, check=True)
    context.lane.mkdir()
    revision = hashlib.sha256(json.dumps({n:h for n,h in source.items() if n.startswith("src/")}, sort_keys=True).encode()).hexdigest()
    q.save(context.lane / "seal.json", dict(schema="quantbt.q121167.dense_original_writer_pair.v1",
        pins=pins, source_pins=source, commands={n:context.command(n) for n in ORDER}, tests=TESTS,
        deadline=DEADLINE, all_writers_done=True, resources=state, params=roles.PARAMS, cases=roles.CASES,
        runtime=dict(interpreter=str(Path(context.python).resolve()), python_version=sys.version),
        python_producer_revision=revision, financial_attempt_grants=GRANTS, financial_attempt_slots=2,
        previous_actual_native_invocations=0, administrative_booking_seconds=60,
        global_other_retained_bytes=state["global_other_retained_bytes"],
        prior_lane_retained_bytes=state["prior_lane_retained_bytes"], reused_source_nodes=reused,
        cleanup_inventory=[str(path.relative_to(ROOT)) for path in context.roots]))
    return dict(status="SEALED_DENSE_PAIR_TWO_ACCOUNTS_AFTER_PREDECESSORS", resources=state)


def prepare(context):
    from tools.q121_runtime.carry167_pilot_worker import _zero_account
    from tools.q121_runtime.carry167_pilot_inputs import request_projection
    from quantbt.contracts._shared import canonical_json
    def action():
        cases, start = {}, time.monotonic()
        for name in roles.CASES:
            frame, facts, endpoint, window = roles.inputs(name)
            spec = roles.specification(name)
            request = window.prepare(spec["retention"]).request
            projection = request_projection(request)
            roles.check_projection(name, projection)
            raw = canonical_json(request).encode()
            cases[name] = dict(params=spec["params"], projection=projection,
                request_raw_sha256=hashlib.sha256(raw).hexdigest(), request_raw_bytes=len(raw),
                source_identity=facts.source_identity, rows=len(frame))
        q.save(context.lane / "prepared.json", dict(status="PREPARED_DENSE_PAIR_ZERO_ACCOUNTS", cases=cases,
            seconds=time.monotonic()-start, financial_invocations=0))
    _zero_account(action)


def worker(context, name):
    sealed = verify(context)
    entry = read(context.lane / "commands" / name / "entry.json")
    outer = read(context.lane / "custody" / name / "entry.json")
    owner = read(ROOT / ".maturin/q121-runtime-owner.lock")
    if (time.time() >= DEADLINE or name not in set(ORDER)-{"architecture"}
            or entry["command"] != context.command(name) or outer["command"] != context.command(name)
            or time.monotonic()-outer["started_monotonic"] >= outer["maximum_seconds"]
            or entry["financial_attempt_slots_debited"] != GRANTS.get(name, 0)
            or sealed["params"] != roles.PARAMS or sealed["cases"] != list(roles.CASES)
            or owner != dict(pid=os.getppid(), phase="Q121-16.7-public-lineage", command=context.command(name))):
        raise ValueError("live exact dense engineering command required")
    if name == "pure":
        from tools.q121_runtime.joint166_full_inputs import isolated_packages
        from tools.q121_runtime.carry167_live_capture_lane import CaptureSourceBoundary
        from tools.q121_runtime.packet_a_source import NoNative
        isolated_packages(ROOT)
        native, execution = NoNative(), CaptureSourceBoundary()
        sys.meta_path[:0] = [native, execution]
        try:
            from tools.q121_runtime.packet_native.worker import pure
            return pure(context)
        finally:
            execution.verify_loaded()
            q.save(context.lane / "commands/pure/boundary.json", dict(native=native.denied,
                execution=execution.denied, financial_calls=0))
            if native.denied or execution.denied: raise ValueError("dense pure boundary violation")
    if name == "stage":
        from tools.q121_runtime.dust164_candidate import stage
        stage(context.native_receipt, receipt_path=context.candidate, target=context.roots[2],
            wheel_directory=context.wheels, require_output_seal=True, python=context.python,
            scope="DENSE_WRITER_ENGINEERING_PAIR_NOT_FULL_STUDY")
    elif name == "surface":
        from tools.q121_runtime.lineage167_public_worker import surface
        return surface(context)
    elif name == "prepare": prepare(context)
    elif name in GRANTS:
        with roles.bound_executor() as executor:
            return executor.execute(context, name.removeprefix("control-"))
    elif name == "reconcile":
        values = {case:read(context.lane / "cases" / case / "result.json") for case in roles.CASES}
        for case, value in values.items():
            if (value["status"] != "PASS_CURRENT_REFERENCE_ROLE_CONTROL" or value["params"] != roles.PARAMS
                    or value["native_invocations"] != 1 or value["optimizer_proposals"] != 0):
                raise ValueError("complete current dense account evidence required")
            roles.check_projection(case, value["projection"])
        if (values["dense-score"]["parity_sha256"] != values["dense-audit"]["parity_sha256"]
                or not values["dense-audit"]["independent_fill_oracle_passed"]):
            raise ValueError("dense score/audit whole-account parity and independent oracle required")
        q.save(context.lane / "reconciliation.json", dict(status="PASS_DENSE_ORIGINAL_WRITER_PAIR_NOT_STUDY",
            native_invocations=2, optimizer_proposals=0, params=roles.PARAMS,
            score=q.digest(context.lane / "cases/dense-score/result.json"),
            audit=q.digest(context.lane / "cases/dense-audit/result.json")))
    return 0


def run_complete(context, name):
    from tools.q121_runtime import lineage167_public_run as run
    from tools.q121_runtime.domains166_signal import run_guarded
    start, debit = time.monotonic(), spent(context)
    out = context.lane / "custody" / name
    out.mkdir(parents=True, exist_ok=False)
    maximum = 120 if name in GRANTS else 180
    q.save(out / "entry.json", dict(started_monotonic=start, command=context.command(name),
        maximum_seconds=maximum, prior_complete_debit_seconds=debit))
    run.GRANTS, run.ORDER, run.lanes, run.resources, run.spent, run.verify, run.allowance = (
        GRANTS, ORDER, lambda c:(c.lane,), resources, lambda _:debit, verify, allowance)
    try:
        inner = run_guarded(lambda:run.run(context, name))
    except BaseException as error:
        import traceback
        q.save(out / "exception.json", dict(type=type(error).__qualname__, traceback=traceback.format_exc()))
        inner = dict(status="FAIL_RETAINED", source_unchanged=False, stop_reason=str(error))
    elapsed = time.monotonic()-start
    status, reason = complete_verdict(inner, elapsed, maximum, now=time.time())
    receipt = context.lane / "commands" / name / "receipt.json"
    custody = dict(status=status, stop_reason=reason or inner.get("stop_reason"), wall_seconds=elapsed,
        entry_sha256=q.digest(out / "entry.json"),
        inner_receipt_sha256=q.digest(receipt) if receipt.exists() else None,
        financial_attempt_slots_debited=inner.get("financial_attempt_slots_debited"),
        financial_census_authority="ORIGINAL_SAVED_BRIDGE_NOT_OUTER_SLOT_COUNT")
    q.save(out / "result.json", custody)
    return custody


def final_resources(context):
    roots = tuple(ROOT / ".maturin" / name for name in ("q121-16-6", "q121-16-7", "q121-16-8"))
    actual = source_lane.retained_allocation(roots, exclude=context.lane)
    if actual != read(context.lane / "seal.json")["global_other_retained_bytes"]:
        raise ValueError("other Q121retained tree changed under exclusive dense owner")
    return resources(context)


def main():
    context, name = Context(), sys.argv[1]
    if name == "worker": return worker(context, sys.argv[2])
    if name == "seal": value = seal(context, writers_done=sys.argv[2:] == ["--writers-done"])
    elif name == "cleanup":
        from tools.q121_runtime.controller_native.cleanup import cleanup
        value = cleanup(context, verify_seal=verify, resource_state=final_resources, debit=spent)
    else:
        value = run_complete(context, name)
    print(json.dumps({k:v for k,v in value.items() if k not in {"pins", "source_pins"}}, sort_keys=True), flush=True)
    return int(value["status"].startswith("FAIL"))


if __name__ == "__main__": raise SystemExit(main())
