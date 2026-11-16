"""Current Carry preparation and separately admitted full-study controller."""
import ast
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import time

from . import qualify as q
from .controller_native.context import Context as Base
from .controller_controls_source import allocated
from .controller_ingress_native import spent
from .legacy167_target_public_lane import retained_allocation, python_dependencies as base_dependencies

ROOT = Path(__file__).resolve().parents[2]
BASE = Path(".maturin/q121-16-7/attempt-001")
PRODUCER = BASE / "legacy-target-public-01"
INPUTS = BASE / "carry-current-fixed-01"
ADMISSION = "docs/upgrades/q121-16/CARRY_FULL_RUNTIME_PREPARATION_ADMISSION.md"
SUCCESSOR = "docs/upgrades/q121-16/CARRY_FULL_BOOTSTRAP_SUCCESSOR.md"
RECOVERY = "docs/upgrades/q121-16/CARRY_PREPARATION_RECOVERY_ADMISSION.md"
COMPLETION = "docs/upgrades/q121-16/CARRY_PREPARATION_FOUR_CASE_COMPLETION_ADMISSION.md"
RUNTIME_ADMISSION = "docs/upgrades/q121-16/CARRY_FULL_RUNTIME_ADMISSION.md"
WHEEL_SHA256 = "1913a40caa649dfc866c134e4dad055bf95e3d5007ddc9c2f676d3e3fb43f4f0"
DEADLINE = datetime(2026, 11, 15, 21, 50, 31, tzinfo=timezone.utc).timestamp()
PREPARE_ORDER = ("pure", "architecture", "stage", "surface", "prepare")
RUNTIME_ORDER = ("stage", "surface", "study-carry-mode4", "reconcile")
TESTS = ("tests/q12116/test_carry167_full_lane.py", "tests/q12116/test_carry167_full_preparation.py",
         "tests/q12116/test_carry167_preparation_history.py", "tests/q12116/test_carry167_preparation_recovery.py",
         "tests/q12116/test_carry167_coordinator.py")
LIMITS = dict(command_seconds=3000, scratch_bytes=512 * 1024**2, retained_bytes=96 * 1024**2,
              global_retained_bytes=5 * 1024**3 // 4)


def read(path):
    def pairs(values):
        result = {}
        for key, value in values:
            if key in result: raise ValueError("duplicate controller field")
            result[key] = value
        return result
    def constant(_): raise ValueError("non-finite controller JSON")
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 4 * 1024**2:
        raise ValueError("bounded regular controller JSON required")
    return json.loads(path.read_bytes(), object_pairs_hook=pairs, parse_constant=constant)


def study_contract(root=ROOT):
    """Read the existing literal contract without importing any execution owner."""
    tree = ast.parse((root / "tools/q121_runtime/carry167_coordinator.py").read_text())
    found = [n.value for n in tree.body if isinstance(n, ast.Assign)
             and any(isinstance(t, ast.Name) and t.id == "CONTRACT" for t in n.targets)]
    if (len(found) != 1 or not isinstance(found[0], ast.Call) or found[0].args
            or not isinstance(found[0].func, ast.Name) or found[0].func.id != "dict"
            or any(k.arg is None for k in found[0].keywords)):
        raise ValueError("existing literal Carry contract required")
    result = {k.arg: ast.literal_eval(k.value) for k in found[0].keywords}
    if len(result) != len(found[0].keywords): raise ValueError("duplicate Carry contract field")
    return result


class Context(Base):
    def __init__(self, mode="prepare", root=ROOT):
        super().__init__(root=root)
        if mode not in {"prepare", "runtime"}: raise ValueError("registered full Carry lane required")
        object.__setattr__(self, "mode", mode)

    @property
    def lane(self): return self.root / BASE / ("carry-full-preparation-04" if self.mode == "prepare" else "carry-full-runtime-01")
    @property
    def preparation_lane(self): return self.root / BASE / "carry-full-preparation-04"
    @property
    def native_receipt(self): return self.root / PRODUCER / "commands/native-build/receipt.json"
    @property
    def native_pins(self): return self.native_receipt.with_name("rust-pins.json")
    @property
    def wheels(self): return self.root / PRODUCER / "wheels"
    @property
    def order(self): return PREPARE_ORDER if self.mode == "prepare" else RUNTIME_ORDER
    @property
    def tests(self): return TESTS

    def command(self, name):
        if name not in self.order: raise ValueError("registered full Carry command required")
        return [self.python, "-B", "tools/check_module_architecture.py"] if name == "architecture" else [
            self.python, "-B", "-m", "tools.q121_runtime.carry167_full_lane", self.mode, "worker", name]

    def environment(self, name, inherited=None):
        env = super().environment(name, inherited)
        env.update(RAYON_NUM_THREADS="1", OMP_THREAD_LIMIT="1", BLIS_NUM_THREADS="1", VECLIB_MAXIMUM_THREADS="1")
        if name not in {"pure", "architecture", "stage"}:
            env["PYTHONPATH"] = os.pathsep.join(map(str, (self.roots[2], self.root / "src", self.root)))
        return env

    def rss_limit(self, name):
        return (2048 if self.mode == "runtime" else 1024 if name == "prepare" else 512) * 1024**2

    def native_binding(self):
        from .carry167_full_run import worker_admission
        if self.mode != "runtime": raise ValueError("preparation cannot bind a financial invocation")
        worker_admission(self, "study-carry-mode4", verify(self))
        from .native_work167_public_surface import identity
        from quantbt.optimization.financial_work_capture import NativeWorkBinding
        _, _, _, origin = identity(self)
        return NativeWorkBinding(origin["extension"], origin["extension_sha256"], q.digest(self.native_pins),
            q.digest(self.lane / "commands/surface/receipt.json"))


def registered(context):
    if type(context) is not Context or type(context.mode) is not str or context.mode not in {"prepare", "runtime"}:
        raise ValueError("exact registered full Carry context required")


def python_dependencies():
    """Seal the actual optimizer and its active installed dependency closure."""
    from importlib.metadata import distribution
    from packaging.requirements import Requirement
    value, queue, seen = base_dependencies(), ["optuna"], set()
    while queue:
        name = queue.pop()
        dist = distribution(name)
        key = dist.metadata["Name"].lower().replace("_", "-")
        if key in seen: continue
        seen.add(key)
        if not dist.files: raise ValueError("runtime dependency file manifest required: " + key)
        value["versions"][key] = dist.version
        for member in dist.files:
            if "__pycache__" in member.parts or member.suffix == ".pyc": continue
            path = dist.locate_file(member).resolve(strict=True)
            if path.is_file(): value["pins"][str(path)] = q.digest(path)
        for text in dist.requires or ():
            requirement = Requirement(text)
            if requirement.marker is None or requirement.marker.evaluate({"extra": ""}):
                queue.append(requirement.name)
    value["optimizer_dependency_closure"] = sorted(seen)
    return value


def native_identity(context):
    row, pins = read(context.native_receipt), read(context.native_pins)
    wheels = list(context.wheels.glob("*.whl"))
    if (row["status"] != "PASS" or row["source_unchanged"] is not True or row["exit_code"] != 0
            or q.digest(context.native_receipt.with_name("command.log")) != row["log_sha256"]
            or q.digest(context.native_pins) != row["rust_pins_sha256"] or pins != q.pins(rust_only=True)
            or len(wheels) != 1 or wheels[0].is_symlink() or q.digest(wheels[0]) != WHEEL_SHA256
            or row["output_wheels"] != {str(wheels[0].relative_to(context.root)): WHEEL_SHA256}):
        raise ValueError("exact unchanged current native source/producer/wheel required")


def runtime_grant(context, *, now=None):
    """A prepared controller alone cannot authorize a financial study."""
    registered(context)
    grant = read(context.preparation_lane / "runtime-admission.json")
    expected = {"schema", "status", "deadline", "limits", "study_archive_limits", "run_binding",
                "preparation_seal_sha256", "preparation_result_sha256", "admission_sha256", "evidence_pins",
                "preparation_requalification"}
    now = time.time() if now is None else now
    if (type(grant) is not dict or set(grant) != expected or grant["schema"] != "quantbt.q121167.full_runtime_admission.v2"
            or grant["status"] != "ADMITTED_CURRENT_CARRY_AFTER_ALL_GATES"
            or type(grant["deadline"]) not in (int, float) or not math.isfinite(grant["deadline"])
            or not now + 60 < grant["deadline"] <= now + 7 * 86400
            or q.digest(context.root / RUNTIME_ADMISSION) != grant["admission_sha256"]
            or q.digest(context.preparation_lane / "seal.json") != grant["preparation_seal_sha256"]
            or q.digest(context.preparation_lane / "preparation/result.json") != grant["preparation_result_sha256"]):
        raise ValueError("fresh separate whole-queue capacity/time admission required")
    limits = grant["limits"]
    fields = {*LIMITS, "study_seconds"}
    if (type(limits) is not dict or set(limits) != fields
            or any(type(v) is not int or v <= 0 for v in limits.values())
            or limits["scratch_bytes"] > 512 * 1024**2 or limits["command_seconds"] > 7 * 86400
            or limits["study_seconds"] + 60 >= limits["command_seconds"]):
        raise ValueError("finite prospective full-study resource/time envelope required")
    archive = grant["study_archive_limits"]
    maxima = dict(max_bytes=32 * 1024**3, max_object_bytes=192 * 1024**2, max_records=1000000, max_accounts=100000)
    if (type(archive) is not dict or set(archive) != set(maxima)
            or any(type(v) is not int or not 0 < v <= maxima[k] for k, v in archive.items())
            or archive["max_accounts"] < 4121 or archive["max_records"] <= 47726
            or archive["max_bytes"] > limits["retained_bytes"]
            or type(grant["run_binding"]) is not dict or not grant["run_binding"]
            or type(grant["run_binding"].get("run_id")) is not str or not grant["run_binding"]["run_id"]
            or type(grant["run_binding"].get("python_producer_revision")) is not str
            or len(grant["run_binding"]["python_producer_revision"]) != 64
            or any(c not in "0123456789abcdef" for c in grant["run_binding"]["python_producer_revision"])
            or type(grant["evidence_pins"]) is not dict or not grant["evidence_pins"]):
        raise ValueError("explicit complete study record/object/account capacities required")
    for name, sha in grant["evidence_pins"].items():
        path = context.root / name
        if (not path.is_relative_to(context.root) or path.is_symlink() or path.resolve() != path
                or not path.is_file() or q.digest(path) != sha):
            raise ValueError("whole-queue forecast evidence drift")
    prepare = Context("prepare", root=context.root)
    for name in prepare.order:
        row = read(prepare.lane / "commands" / name / "receipt.json")
        if row["status"] != "PASS" or row["source_unchanged"] is not True:
            raise ValueError("all source/preparation gates required before full study")
    result = read(prepare.lane / "preparation/result.json")
    expected_result = dict(status="PASS_CURRENT_CARRY_REQUEST_SHARING_ZERO_ACCOUNTS", financial_invocations=0,
        optimizer_proposals=0, IS_preparations=56, forward_preparations=56, continuous_preparations=2,
        reused_preparations=110, fresh_preparations=4)
    if (read(prepare.lane / "cleanup/receipt.json")["status"] != "PASS_HOST_VERIFIED_CLEANUP"
            or any(result.get(k) != v or type(result.get(k)) is not type(v) for k, v in expected_result.items())):
        raise ValueError("qualified zero-account preparation and host cleanup required")
    from .carry167_requalification_receipt import validate_current_preparation
    validate_current_preparation(context.root, grant["preparation_requalification"],
        current_source_pins=source_inventory(context), historical_seal_sha256=grant["preparation_seal_sha256"],
        historical_result_sha256=grant["preparation_result_sha256"])
    return grant


def resources(context, *, entry=False):
    registered(context)
    limits = LIMITS if context.mode == "prepare" else (read(context.lane / "seal.json")["limits"]
        if (context.lane / "seal.json").exists() else runtime_grant(context)["limits"])
    fs = os.statvfs(context.root)
    ram = next(int(r.split()[1]) * 1024 for r in Path("/proc/meminfo").read_text().splitlines() if r.startswith("MemAvailable:"))
    folders = tuple(context.root / BASE / ("carry-full-preparation-0" + n) for n in ("1", "2", "3", "4")) \
        if context.mode == "prepare" else (context.lane,)
    scratch, retained = sum(allocated(p / "scratch") for p in folders), retained_allocation(folders)
    roots = tuple(context.root / ".maturin" / n for n in ("q121-16-6", "q121-16-7", "q121-16-8"))
    global_bytes = retained_allocation(roots) if entry or not (context.lane / "seal.json").exists() else (
        read(context.lane / "seal.json")["global_other_retained_bytes"] + retained)
    forecast = max(0, limits["scratch_bytes"] - scratch) + max(0, limits["retained_bytes"] - retained)
    if (fs.f_bavail * fs.f_frsize < 5 * 1024**3 + forecast or fs.f_favail < 10000 or ram < 512 * 1024**2
            or scratch > limits["scratch_bytes"] or retained > limits["retained_bytes"]
            or global_bytes + max(0, limits["retained_bytes"] - retained) > limits["global_retained_bytes"]):
        raise ValueError("FULL_CARRY_CAPACITY_OR_RESOURCE_GUARD")
    return dict(free_bytes=fs.f_bavail * fs.f_frsize, free_inodes=fs.f_favail, ram_available_bytes=ram,
                scratch_bytes=scratch, retained_bytes=retained, global_retained_bytes=global_bytes)


def source_inventory(context):
    names = subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z", "--",
        "src", "rust", "tools", "examples", *TESTS, ADMISSION, SUCCESSOR, RECOVERY, COMPLETION, "contracts/module_ownership.json",
        "pyproject.toml", "uv.lock"], cwd=context.root).decode().split("\0")
    return {n: q.digest(context.root / n) for n in sorted(set(names)) if n and (context.root / n).is_file()}


def previous_cost(context):
    if context.mode != "prepare": return 0.
    from .carry167_preparation_history import validate
    return validate(context, read=read)["prior_command_seconds"]


def verify(context):
    registered(context)
    value = read(context.lane / "seal.json")
    if (value["mode"] != context.mode or value["commands"] != {n: context.command(n) for n in context.order}
            or value["tests"] != list(TESTS) or value["current_carry_contract"] != study_contract(context.root)
            or not value["all_writers_done"] or value["source_pins"] != source_inventory(context)
            or value["runtime"] != dict(interpreter=str(Path(context.python).resolve()), python_version=sys.version)):
        raise ValueError("full Carry source/command/contract/interpreter drift")
    for name, sha in value["pins"].items():
        path = context.root / name
        if path.is_symlink() or not path.is_file() or q.digest(path) != sha:
            raise ValueError("full Carry sealed dependency drift: " + name)
    if context.mode == "prepare":
        from .carry167_preparation_history import expected_debit
        if value["deadline"] != DEADLINE or value["limits"] != LIMITS or value["runtime_admission"] != "PREPARATION_ONLY_NO_FINANCE":
            raise ValueError("preparation-only registration drift")
        if (type(value.get("prior_command_seconds")) not in (int, float)
                or value["prior_command_seconds"] != expected_debit(context, read=read)):
            raise ValueError("historical preparation debit cannot be reset")
    else:
        grant = runtime_grant(context)
        if any(value[k] != grant[k] for k in ("deadline", "limits", "study_archive_limits", "run_binding")):
            raise ValueError("whole-runtime admission drift")
    return value


def seal(context, *, writers_done=False):
    registered(context)
    if not writers_done or context.lane.exists(): raise ValueError("finished writers and fresh full Carry lane required")
    grant = None if context.mode == "prepare" else runtime_grant(context)
    deadline = DEADLINE if grant is None else grant["deadline"]
    if time.time() + 60 >= deadline: raise ValueError("full Carry admission expired")
    if Path(sys.prefix) != context.root / ".venv": raise ValueError("current offline interpreter required")
    source = source_inventory(context)
    if not all(n in source for n in (*TESTS, ADMISSION, SUCCESSOR, RECOVERY, COMPLETION)): raise ValueError("complete full Carry source/test roster required")
    dependencies = python_dependencies()
    pins = {**source, **dependencies["pins"]}
    for folder in (context.root / INPUTS / "inputs", context.root / INPUTS / "commands/prepare",
                   context.native_receipt.parent, context.wheels):
        for path in folder.rglob("*"):
            if path.is_symlink(): raise ValueError("original input/artifact link refused")
            if path.is_file(): pins[str(path.relative_to(context.root))] = q.digest(path)
    for path in (context.root / INPUTS / "prepared.json", context.root / INPUTS / "input-roundtrip.json",
                 Path(context.python).resolve(), context.native_pins):
        pins[str(path.relative_to(context.root)) if path.is_relative_to(context.root) else str(path)] = q.digest(path)
    if grant is not None:
        for path in (context.preparation_lane / "runtime-admission.json", context.root / RUNTIME_ADMISSION):
            pins[str(path.relative_to(context.root))] = q.digest(path)
    history = None
    if context.mode == "prepare":
        from .carry167_preparation_history import validate
        history = validate(context, read=read)
        pins.update(history["pins"])
    prior_cost = 0. if history is None else history["prior_command_seconds"]
    native_identity(context)
    before = resources(context, entry=True)
    subprocess.run(["git", "check-ignore", "-q", str(context.lane.relative_to(context.root))], cwd=context.root, check=True)
    revision = hashlib.sha256(json.dumps({n: h for n, h in source.items() if n.startswith("src/")}, sort_keys=True).encode()).hexdigest()
    if grant is not None and grant["run_binding"]["python_producer_revision"] != revision:
        raise ValueError("full-study producer revision must equal the sealed current source")
    context.lane.mkdir()
    value = dict(schema="quantbt.q121167.full_carry_lane.v1", mode=context.mode, source_pins=source, pins=pins,
        commands={n: context.command(n) for n in context.order}, tests=TESTS, all_writers_done=True, start=time.time(),
        deadline=deadline, limits=LIMITS if grant is None else grant["limits"], resources=before,
        global_other_retained_bytes=before["global_retained_bytes"] - before["retained_bytes"],
        prior_command_seconds=prior_cost,
        runtime=dict(interpreter=str(Path(context.python).resolve()), python_version=sys.version),
        dependencies=dependencies["versions"], optimizer_dependency_closure=dependencies["optimizer_dependency_closure"],
        current_carry_contract=study_contract(context.root), python_producer_revision=revision,
        runtime_admission="PREPARATION_ONLY_NO_FINANCE" if grant is None else grant["status"],
        financial_attempt_slots=0 if grant is None else 4121,
        study_supplement_encoding="native_refs_v1", cleanup_inventory=[str(p.relative_to(context.root)) for p in context.roots])
    if grant is not None: value.update({k: grant[k] for k in ("study_archive_limits", "run_binding")})
    if history is not None: value["prefix_recovery"] = {k: v for k, v in history.items() if k != "pins"}
    q.save(context.lane / "seal.json", value)
    return dict(status="SEALED_FULL_CARRY_" + context.mode.upper(), pins=len(pins), resources=before)


if __name__ == "__main__":
    from . import carry167_full_lane as canonical
    context, action = canonical.Context(sys.argv[1]), sys.argv[2]
    if action == "seal": value = canonical.seal(context, writers_done=sys.argv[3:] == ["--writers-done"])
    elif action == "worker":
        from .carry167_full_worker import worker
        raise SystemExit(worker(context, sys.argv[3]))
    elif action == "cleanup":
        from .controller_native.cleanup import cleanup
        value = cleanup(context, verify_seal=canonical.verify, resource_state=canonical.resources, debit=canonical.spent)
    else:
        from .carry167_full_run import run
        from .domains166_signal import run_guarded
        value = run_guarded(lambda: run(context, action))
    print(json.dumps(value, sort_keys=True), flush=True)
    raise SystemExit(value["status"].startswith("FAIL"))
