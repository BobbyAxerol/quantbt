"""Read-only capacity census; no historical evidence mutation or financial work."""
from datetime import datetime, timezone
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from . import qualify as q
from . import campaign164_store as store
from .controller_native.context import Context as Base
from .controller_controls_source import allocated
from .controller_ingress_native import spent as original_spent
from .legacy167_target_public_lane import retained_allocation, python_dependencies

ROOT = Path(__file__).resolve().parents[2]
ORDER = ("pure", "architecture", "inventory")
TESTS = ("tests/q12116/test_carry167_capacity_inventory.py", "tests/q12116/test_carry167_capacity_lane.py")
ADMISSION = "docs/upgrades/q121-16/CARRY_FULL_QUEUE_PREPARATION_ADMISSION.md"
TARGETS = ("upgrade/local/mode5_upgrade_v1", "upgrade/private/mode5_upgrade_v1")
DEADLINE = datetime(2026, 11, 15, 20, 38, tzinfo=timezone.utc).timestamp()
LIMITS = dict(command_seconds=600, pure_seconds=180, architecture_seconds=120, inventory_seconds=180,
    rss_bytes=512 * 1024**2, retained_bytes=32 * 1024**2, scratch_bytes=64 * 1024**2,
    global_retained_bytes=5 * 1024**3 // 4, inventory_json_bytes=24 * 1024**2,
    inventory_decoded_bytes=64 * 1024**2,
    max_entries=250000, max_read_bytes=32 * 1024**3, min_size=64 * 1024, max_size=64 * 1024**2)


class Context(Base):
    @property
    def lane(self): return self.root / ".maturin/q121-16-7/attempt-001/carry-capacity-inventory-01"
    @property
    def tests(self): return TESTS
    @property
    def order(self): return ORDER

    def command(self, name):
        if name not in ORDER: raise ValueError("registered capacity command required")
        return [self.python, "-B", "tools/check_module_architecture.py"] if name == "architecture" else [
            self.python, "-B", "-m", "tools.q121_runtime.carry167_capacity_lane", "worker", name]

    def environment(self, name, inherited=None):
        if (self.lane / "commands" / name / "entry.json").exists():
            launch_budget(self, name)
        env = super().environment(name, inherited)
        env.update(RAYON_NUM_THREADS="1", OMP_THREAD_LIMIT="1", BLIS_NUM_THREADS="1", VECLIB_MAXIMUM_THREADS="1")
        return env

    def rss_limit(self, name): return LIMITS["rss_bytes"]


def launch_budget(context, name, *, now=None):
    now = time.time() if now is None else now
    entry = json.loads((context.lane / "commands" / name / "entry.json").read_bytes())
    if now >= DEADLINE - 30 or now - entry["started_at"] >= entry["timeout"] - 30:
        raise ValueError("capacity prelaunch/exit budget exhausted")


def spent(context, *, permit_failure=False):
    seconds = original_spent(context, permit_failure=permit_failure)
    for path in (context.lane / "commands").glob("*/custody.json"):
        value = json.loads(path.read_bytes())
        receipt = path.with_name("receipt.json")
        row = json.loads(receipt.read_bytes())
        if value["controller_receipt_sha256"] != q.digest(receipt) or value["wall_seconds"] < row["wall_seconds"]:
            raise ValueError("capacity command custody/debit drift")
        if not permit_failure and value["status"] != "PASS":
            raise ValueError("capacity custody failure retained")
        seconds += value["wall_seconds"] - row["wall_seconds"]
    return seconds


def resources(context, *, entry=False):
    fs = os.statvfs(context.root)
    ram = next(int(r.split()[1]) * 1024 for r in Path("/proc/meminfo").read_text().splitlines()
               if r.startswith("MemAvailable:"))
    scratch = allocated(context.lane / "scratch")
    retained = retained_allocation((context.lane,))
    roots = tuple(context.root / ".maturin" / name for name in ("q121-16-6", "q121-16-7", "q121-16-8"))
    global_retained = retained_allocation(roots)
    forecast = max(0, LIMITS["scratch_bytes"] - scratch) + max(0, LIMITS["retained_bytes"] - retained)
    if (fs.f_bavail * fs.f_frsize < 5 * 1024**3 + forecast or fs.f_favail < 10000
            or ram < 512 * 1024**2 or scratch > LIMITS["scratch_bytes"]
            or retained > LIMITS["retained_bytes"] or global_retained > LIMITS["global_retained_bytes"]):
        raise ValueError("CARRY_CAPACITY_RESOURCE_GUARD")
    return dict(free_bytes=fs.f_bavail * fs.f_frsize, free_inodes=fs.f_favail, ram_available_bytes=ram,
        scratch_bytes=scratch, retained_bytes=retained, global_retained_bytes=global_retained)


def source_inventory(context):
    names = subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z", "--",
        "src", "rust", "tools", *TESTS, ADMISSION, "AGENTS.md", "docs/BUILD_TEST_CLEANUP.md",
        "contracts/module_ownership.json", "pyproject.toml", "uv.lock"], cwd=context.root).decode().split("\0")
    pins = {}
    for name in sorted(set(names)):
        if not name: continue
        path = context.root / name
        if path.is_symlink() or not path.is_file(): raise ValueError("regular capacity source pin required")
        pins[name] = q.digest(path)
    return pins


def verify(context):
    value = json.loads((context.lane / "seal.json").read_bytes())
    if (value["commands"] != {n: context.command(n) for n in ORDER} or value["tests"] != list(TESTS)
            or value["targets"] != list(TARGETS) or value["limits"] != LIMITS
            or value["deadline"] != DEADLINE or not value["all_writers_done"]
            or value["mutation_authorized"] is not False):
        raise ValueError("capacity registration drift")
    if (value["runtime"]["interpreter"] != str(Path(context.python).resolve())
            or value["runtime"]["python_version"] != sys.version or source_inventory(context) != value["source_pins"]):
        raise ValueError("capacity source/interpreter drift")
    for name, sha in value["pins"].items():
        path = context.root / name
        if path.is_symlink() or not path.is_file() or q.digest(path) != sha:
            raise ValueError("capacity dependency drift: " + name)
    return value


def seal(context, *, writers_done=False):
    if not writers_done or context.lane.exists() or time.time() + 60 >= DEADLINE:
        raise ValueError("finished writers and fresh unexpired capacity lane required")
    if Path(sys.prefix) != context.root / ".venv": raise ValueError("current offline interpreter required")
    source = source_inventory(context)
    if not all(name in source for name in (*TESTS, ADMISSION)):
        raise ValueError("complete capacity source/test roster required")
    for name in TARGETS:
        path = context.root / name
        if path.is_symlink() or path.resolve(strict=True) != path or not path.is_dir():
            raise ValueError("canonical historical capacity root required")
        subprocess.run(["git", "check-ignore", "-q", name], cwd=context.root, check=True)
    dependencies = python_dependencies()
    pins = {**source, **dependencies["pins"]}
    for path in (Path(context.python).resolve(), context.root / ".venv/pyvenv.cfg"):
        pins[str(path)] = q.digest(path)
    before = resources(context, entry=True)
    subprocess.run(["git", "check-ignore", "-q", str(context.lane.relative_to(context.root))], cwd=context.root, check=True)
    context.lane.mkdir()
    q.save(context.lane / "seal.json", dict(schema="quantbt.q121167.capacity_inventory_lane.v1", pins=pins,
        source_pins=source, commands={n: context.command(n) for n in ORDER}, tests=TESTS, targets=TARGETS,
        start=time.time(), first_main_read="2026-11-15T19:08:00Z", deadline=DEADLINE, all_writers_done=True,
        runtime=dict(interpreter=str(Path(context.python).resolve()), python_version=sys.version),
        dependencies=dependencies["versions"], limits=LIMITS, resources=before, mutation_authorized=False,
        cleanup_inventory=[str(p.relative_to(context.root)) for p in context.roots],
        native_accounts=0, optimizer_proposals=0, model_fits=0, builds=0, whole_study_qualified=False))
    return dict(status="SEALED_READ_ONLY_CAPACITY_INVENTORY", pins=len(pins), resources=before)


def worker(context, name):
    from .joint166_full_inputs import isolated_packages
    from .joint166_source_boundary import SourceExecutionBoundary
    from .packet_a_source import NoNative, no_runtime_io, IO_DENIALS
    value = verify(context)
    out = context.lane / "commands" / name
    entry = json.loads((out / "entry.json").read_bytes())
    owner = json.loads((context.root / ".maturin/q121-runtime-owner.lock").read_bytes())
    if (name not in {"pure", "inventory"} or (out / "receipt.json").exists()
            or time.time() >= DEADLINE or entry["command"] != context.command(name)
            or entry["python_financial_calls_authorized"] != 0
            or owner != dict(pid=os.getppid(), phase="Q121-controller-native", command=context.command(name))):
        raise ValueError("live admitted read-only capacity worker required")
    isolated_packages(context.root)
    native, execution = NoNative(), SourceExecutionBoundary()
    sys.meta_path[:0] = [native, execution]
    sys.addaudithook(no_runtime_io)
    try:
        if name == "pure":
            from .packet_native.worker import pure
            return pure(context)
        from .cleanup import host_owners
        roots = tuple(context.root / name for name in TARGETS)
        checked, busy = host_owners(roots)
        q.save(out / "host-owners.json", dict(host_pids_checked=checked, busy_pids=busy, roots=list(map(str, roots))))
        if busy: raise ValueError("historical evidence has active host owners")
        from .carry167_capacity_inventory import inventory
        remaining = min(110, entry["timeout"] - (time.time() - entry["started_at"]) - 30,
                        value["deadline"] - time.time() - 30)
        if remaining < 5: raise ValueError("capacity scan/exit budget exhausted before reads")
        result = inventory(roots, deadline=time.monotonic() + remaining,
            **{key: LIMITS[key] for key in ("max_entries", "max_read_bytes", "min_size", "max_size")})
        save_inventory(context, result)
        if result["status"] != "PASS_READ_ONLY_DUPLICATE_INVENTORY":
            raise ValueError("capacity census incomplete; original result retained")
        return 0
    finally:
        execution.verify_loaded()
        q.save(out / "boundary.json", dict(native=native.denied, execution=execution.denied, io=IO_DENIALS))
        if native.denied or execution.denied or IO_DENIALS:
            raise ValueError("capacity read-only boundary violated")


def save_inventory(context, result):
    summary = {key: result[key] for key in ("schema", "status", "complete", "roots", "limits", "debits",
                                          "skipped_counts", "error", "summary", "mutation_authorized")}
    summary["custody_status"] = "DEBIT_ONLY_FULL_OUTPUT_NOT_IMPLIED"
    q.save(context.lane / "inventory-debit.json", summary)
    try:
        raw = json.dumps(result, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
        encoded = gzip.compress(raw, mtime=0)
        store.write_file(context.lane, "inventory.json.gz", encoded)
        within = len(encoded) <= LIMITS["inventory_json_bytes"] and len(raw) <= LIMITS["inventory_decoded_bytes"]
        q.save(context.lane / "inventory-output.json", dict(schema="quantbt.q121167.capacity_inventory_file.v1",
            encoding="gzip+json", sha256=hashlib.sha256(encoded).hexdigest(), bytes=len(encoded),
            raw_sha256=hashlib.sha256(raw).hexdigest(), raw_bytes=len(raw), within_cap=within))
        if not within:
            raise ValueError("capacity inventory output overflow retained; no truncation")
    except BaseException as error:
        q.save(context.lane / "inventory-custody-failure.json", dict(status="FAIL_RETAINED_INVENTORY_WRITE",
            exception_type=type(error).__module__ + "." + type(error).__qualname__,
            complete_debit_saved=True, full_output_not_implied=True))
        raise


def load_inventory(context):
    value = json.loads(store.read_file(context.lane, "inventory-output.json", 256 * 1024))
    if (set(value) != {"schema", "encoding", "sha256", "bytes", "raw_sha256", "raw_bytes", "within_cap"}
            or value["schema"] != "quantbt.q121167.capacity_inventory_file.v1" or value["encoding"] != "gzip+json"
            or value["within_cap"] is not True or type(value["bytes"]) is not int
            or not 0 < value["bytes"] <= LIMITS["inventory_json_bytes"] or type(value["raw_bytes"]) is not int
            or not 0 < value["raw_bytes"] <= LIMITS["inventory_decoded_bytes"]):
        raise ValueError("bounded complete inventory metadata required")
    encoded = store.read_file(context.lane, "inventory.json.gz", LIMITS["inventory_json_bytes"])
    if len(encoded) != value["bytes"] or hashlib.sha256(encoded).hexdigest() != value["sha256"]:
        raise ValueError("inventory encoded hash/bytes differ")
    with gzip.GzipFile(fileobj=io.BytesIO(encoded)) as stream:
        raw = stream.read(LIMITS["inventory_decoded_bytes"] + 1)
    if len(raw) != value["raw_bytes"] or hashlib.sha256(raw).hexdigest() != value["raw_sha256"]:
        raise ValueError("inventory decoded hash/bytes differ")
    result = json.loads(raw)
    if json.dumps(result, sort_keys=True, separators=(",", ":"), allow_nan=False).encode() != raw:
        raise ValueError("canonical complete inventory required")
    return result


def cleanup(context):
    if any(path.exists() or path.is_symlink() for path in context.roots[:3]):
        raise ValueError("unused capacity scratch roots must remain absent; only pytest deletion admitted")
    from .controller_native.cleanup import cleanup as host_cleanup
    return host_cleanup(context, verify_seal=verify, resource_state=resources, debit=spent)


def run(context, name):
    from .controller_native import run as controller
    from .domains166_signal import run_guarded
    start = time.monotonic()
    def allowance(c):
        return min(LIMITS[name + "_seconds"], LIMITS["command_seconds"] - spent(c) - 30, DEADLINE - time.time() - 30)
    controller.ORDER, controller.WITNESSES = ORDER, ()
    controller.verify, controller.resources, controller.spent = verify, resources, spent
    controller.available_seconds = allowance
    row = run_guarded(lambda: controller.run(name, context))
    out = context.lane / "commands" / name
    if not (out / "receipt.json").is_file(): return row
    failure, pins, state = None, {}, None
    try:
        verify(context)
        state = resources(context, entry=True)
        files = [p for p in out.rglob("*") if p.is_file() and p.name not in {"receipt.json", "custody.json"}]
        if name == "inventory":
            files += [context.lane / f"inventory{suffix}.json" for suffix in ("-debit", "-output")]
            files.append(context.lane / "inventory.json.gz")
            result = load_inventory(context)
            if result["status"] != "PASS_READ_ONLY_DUPLICATE_INVENTORY" or not result["complete"]:
                raise ValueError("complete capacity inventory and authenticated full output required")
        pins = {str(p.relative_to(context.root)): q.digest(p) for p in files}
        entry = json.loads((out / "entry.json").read_bytes())
        if time.monotonic() - start >= entry["timeout"] or time.time() >= DEADLINE:
            raise ValueError("capacity complete-command/exit time guard")
    except BaseException as error:
        failure = type(error).__module__ + "." + type(error).__qualname__ + ": " + str(error)
    custody = dict(status="PASS" if row["status"] == "PASS" and failure is None else "FAIL_RETAINED",
        stop_reason=failure or row.get("stop_reason"), controller_receipt_sha256=q.digest(out / "receipt.json"),
        wall_seconds=max(row["wall_seconds"], time.monotonic() - start), evidence_pins=pins, resources_after=state)
    q.save(out / "custody.json", custody)
    return {**row, **custody}


if __name__ == "__main__":
    context, name = Context(), sys.argv[1]
    if name == "worker": raise SystemExit(worker(context, sys.argv[2]))
    if name == "seal": value = seal(context, writers_done=sys.argv[2:] == ["--writers-done"])
    elif name == "cleanup":
        value = cleanup(context)
    else: value = run(context, name)
    print(json.dumps({k: v for k, v in value.items() if k not in {"pins", "source_pins", "evidence_pins"}}, sort_keys=True), flush=True)
    raise SystemExit(value["status"].startswith("FAIL"))
