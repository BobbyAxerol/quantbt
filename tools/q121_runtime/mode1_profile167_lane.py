"""Sealed fixed Mode1 profile admission, serial resource guards and custody."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

from . import qualify as q
from .controller_native.context import Context as Base
from .controller_controls_source import allocated
from .lineage167_public_lane import native_identity
from .mode1_helpers167 import FACTORY

ROOT = Path(__file__).resolve().parents[2]
ORDER = ("pure", "architecture", "stage", "surface-B0", "surface-CURRENT", "profile-B0", "profile-CURRENT", "reconcile")
TESTS = ("tests/tools/test_mode1_profile167.py",)
DEADLINE = datetime(2026, 11, 15, 10, 52, 54, tzinfo=timezone.utc).timestamp()
BUILD = ROOT / ".maturin/q121-16-7/attempt-001/native-work-public-01"
NATIVE = BUILD / "wheels/quantbt_native-0.4.4-cp312-cp312-manylinux_2_34_x86_64.whl"
NATIVE_SHA = "e18239bc0f8637ba60c0805f7254e8cc9b73f4c94570ca2149a44807e4145903"
ADMISSION = "docs/upgrades/q121-16/MODE1_SCORER_PROFILE_ADMISSION.md"
SUCCESSOR = "docs/upgrades/q121-16/MODE1_SCORER_INVENTORY_SUCCESSOR.md"
PRIOR = ROOT / ".maturin/q121-16-7/attempt-001/mode1-scorer-profile-01"


class Context(Base):
    @property
    def lane(self): return ROOT / ".maturin/q121-16-7/attempt-001/mode1-scorer-profile-02"
    @property
    def order(self): return ORDER
    @property
    def tests(self): return TESTS
    @property
    def native_receipt(self): return BUILD / "commands/native-build/receipt.json"
    @property
    def native_pins(self): return self.native_receipt.with_name("rust-pins.json")
    @property
    def wheels(self): return BUILD / "wheels"

    def command(self, name):
        if name not in ORDER: raise ValueError("registered fixed Mode1 command required")
        return [self.python, "-B", "tools/check_module_architecture.py"] if name == "architecture" else [
            self.python, "-B", "-m", "tools.q121_runtime.mode1_profile167_lane", "worker", name]

    def rss_limit(self, name): return (2048 if name.startswith("profile-") else 512) * 1024**2


def verify(context):
    row = json.loads((context.lane / "seal.json").read_bytes())
    if row["commands"] != {n: context.command(n) for n in ORDER} or row["deadline"] != DEADLINE:
        raise ValueError("Mode1 profile command/deadline drift")
    for name, sha in row["pins"].items():
        path = ROOT / name
        if path.is_symlink() or not path.is_file() or q.digest(path) != sha:
            raise ValueError("Mode1 profile source/input drift: " + name)
    stage = context.lane / "commands/stage/receipt.json"
    if stage.is_file() and json.loads(stage.read_bytes())["status"] == "PASS":
        proof = json.loads((context.lane / "stage.json").read_bytes())
        receipt = json.loads(stage.read_bytes())
        if (receipt["status"] != "PASS" or q.digest(stage.with_name("command.log")) != receipt["log_sha256"]
                or "MODE1_STAGE_PROOF " + json.dumps(proof, sort_keys=True) not in stage.with_name("command.log").read_text()
                or proof != dict(arms_sha256=q.digest(context.lane / "arms.json"))):
            raise ValueError("Mode1 derived arm custody drift")
    return row


def resources(context, *, entry=False):
    fs = os.statvfs(ROOT)
    ram = next(int(r.split()[1]) * 1024 for r in Path("/proc/meminfo").read_text().splitlines() if r.startswith("MemAvailable:"))
    scratch = allocated(context.lane / "scratch") + allocated(PRIOR / "scratch")
    retained = q.retained_bytes(context.lane) + q.retained_bytes(PRIOR)
    forecast = max(0, 192 * 1024**2 - scratch) + max(0, 32 * 1024**2 - retained)
    if (fs.f_bavail * fs.f_frsize < 5 * 1024**3 + forecast or fs.f_favail < 10000 or ram < 512 * 1024**2
            or scratch > 192 * 1024**2 or retained > 32 * 1024**2):
        raise ValueError("MODE1_PROFILE_RESOURCE_GUARD")
    return dict(free_bytes=fs.f_bavail * fs.f_frsize, free_inodes=fs.f_favail, ram_available_bytes=ram,
        scratch_bytes=scratch, retained_bytes=retained)


def spent(context, *, permit_failure=False):
    total = 0.
    for entry in (p for folder in (PRIOR, context.lane) for p in (folder / "commands").glob("*/entry.json")):
        receipt = entry.with_name("receipt.json")
        if not receipt.is_file(): raise ValueError("nonterminal Mode1 command; no retry")
        row = json.loads(receipt.read_bytes())
        known = (entry == PRIOR / "commands/stage/entry.json" and row["status"] == "FAIL_RETAINED"
            and row["source_unchanged"] is True and row["account_attempt_intents"] == 0
            and q.digest(entry.with_name("command.log")) == row["log_sha256"]
            and "source inventory additions/deletions after seal" in entry.with_name("command.log").read_text())
        if not permit_failure and row["status"] != "PASS" and not known: raise ValueError("Mode1 failure retained; stop")
        total += row["wall_seconds"]
    old_cleanup = PRIOR / "cleanup/receipt.json"
    if old_cleanup.is_file(): total += json.loads(old_cleanup.read_bytes())["wall_seconds"]
    return total


def seal(context):
    from .night167 import B0
    if context.lane.exists() or time.time() + 60 >= DEADLINE: raise ValueError("fresh unexpired Mode1 lane required")
    native_identity(context)
    names = subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z", "--",
        "src", "rust", "tools", *TESTS, ADMISSION, SUCCESSOR, "contracts/module_ownership.json", "pyproject.toml", "uv.lock"], cwd=ROOT).decode().split("\0")
    pins = {n: q.digest(ROOT / n) for n in names if n and (ROOT / n).is_file()}
    pins[str(FACTORY.relative_to(ROOT))] = q.digest(FACTORY)
    for name, sha in (*B0, (str(NATIVE.relative_to(ROOT)), NATIVE_SHA)):
        if q.digest(ROOT / name) != sha: raise ValueError("exact Mode1 artifact required")
        pins[name] = sha
    for path in context.native_receipt.parent.glob("*"):
        if path.is_file(): pins[str(path.relative_to(ROOT))] = q.digest(path)
    for path in PRIOR.rglob("*"):
        if path.is_file() and not path.is_relative_to(PRIOR / "scratch"): pins[str(path.relative_to(ROOT))] = q.digest(path)
    pins[str(Path(context.python).resolve())] = q.digest(Path(context.python).resolve())
    before = resources(context, entry=True)
    subprocess.run(["git", "check-ignore", "-q", str(context.lane.relative_to(ROOT))], cwd=ROOT, check=True)
    context.lane.mkdir()
    q.save(context.lane / "seal.json", dict(schema="quantbt.q121167.mode1_fixed_profiles.v1", pins=pins,
        start=time.time(), deadline=DEADLINE, first_main_read="2026-11-15T09:52:54Z", all_writers_done=True,
        commands={n: context.command(n) for n in ORDER}, tests=TESTS, resources=before,
        cleanup_inventory=[str(p.relative_to(ROOT)) for p in context.roots],
        limits=dict(commands_seconds=900, per_command_seconds=180, retained_bytes=32 * 1024**2,
            scratch_bytes=192 * 1024**2), maximum_account_invocations=6, optimizer_proposals=0))
    return dict(status="SEALED_FIXED_SCORER_PROFILE_DIAGNOSIS", pins=len(pins), resources=before)


def package_source(pins, actual):
    expected = {str(ROOT / p): sha for p, sha in pins.items() if p.startswith("src/quantbt/")}
    if actual != expected: raise ValueError("source inventory additions/deletions after seal")
    return expected


def stage(context):
    from .night167 import B0, extract, files
    old, current = context.roots[2] / "B0", context.roots[2] / "CURRENT"
    old_files = {}
    for name, sha in B0: old_files.update(extract(ROOT / name, sha, old))
    current_files = extract(NATIVE, NATIVE_SHA, current)
    sealed_source = package_source(verify(context)["pins"], files(ROOT / "src/quantbt"))
    arms = dict(B0=dict(core_root=str(old), native_root=str(old), core_version="1.2.0", native_version="0.4.3", files=old_files),
        CURRENT=dict(core_root=str(ROOT / "src"), native_root=str(current), core_version="1.2.1", native_version="0.4.4",
            files={**sealed_source, **current_files}))
    q.save(context.lane / "arms.json", arms)
    proof = dict(arms_sha256=q.digest(context.lane / "arms.json"))
    q.save(context.lane / "stage.json", proof)
    print("MODE1_STAGE_PROOF " + json.dumps(proof, sort_keys=True), flush=True)
    return 0


def worker_admission(context, name):
    import stat
    entry = context.lane / "commands" / name / "entry.json"
    if name not in ORDER or not entry.is_file() or entry.with_name("receipt.json").exists():
        raise ValueError("live Mode1 worker admission required")
    row, sealed = json.loads(entry.read_bytes()), verify(context)
    fd = int(os.environ.get("Q121_MODE1_OWNER_FD", "-1"))
    opened, lock = os.fstat(fd), (ROOT / ".maturin/q121-runtime-owner.lock").lstat()
    owner = json.loads((ROOT / ".maturin/q121-runtime-owner.lock").read_bytes())
    if (not stat.S_ISREG(opened.st_mode) or opened.st_nlink != 1
            or (opened.st_dev, opened.st_ino) != (lock.st_dev, lock.st_ino)
            or owner != dict(pid=os.getppid(), phase="Mode1-fixed-profile", command=context.command(name))
            or row["command"] != context.command(name) or row["retry"] is not False
            or time.time() >= min(sealed["deadline"], row["started_at"] + row["timeout"])):
        raise ValueError("inherited live owner, command and deadline required")
    for previous in ORDER[:ORDER.index(name)]:
        if json.loads((context.lane / "commands" / previous / "receipt.json").read_bytes())["status"] != "PASS":
            raise ValueError("unqualified Mode1 worker predecessor")
    resources(context)


def worker(context, name):
    worker_admission(context, name)
    verify(context)
    if name == "pure":
        from .packet_native.worker import pure
        return pure(context)
    if name == "stage": return stage(context)
    if name.startswith("surface-"):
        from .mode1_profile167 import isolate, fixture, loaded_members
        from .mode1_profile167_guard import runtime_guard
        from .packet_a_source import no_runtime_io
        selected, origin = isolate(context, name.removeprefix("surface-"))
        sys.addaudithook(no_runtime_io)
        with runtime_guard(context.lane / "commands" / name):
            endpoint, data, contract = fixture()
        q.save(context.lane / "commands" / name / "result.json", dict(origin=origin, contract=contract,
            rows=len(data), python_financial_invocations=0, optimizer_proposals=0, loaded=loaded_members(selected)))
        return 0
    if name.startswith("profile-"):
        from .mode1_profile167 import profile
        return profile(context, name.removeprefix("profile-"))
    if name == "reconcile":
        from .mode1_profile167 import reconcile
        return reconcile(context)
    raise ValueError("unregistered Mode1 worker")


def run(context, name):
    from .owner import runtime_owner
    argv, sealed, debit = context.command(name), verify(context), spent(context)
    for previous in ORDER[:ORDER.index(name)]:
        if json.loads((context.lane / "commands" / previous / "receipt.json").read_bytes())["status"] != "PASS":
            raise ValueError("Mode1 predecessor not qualified")
    timeout = min(180, 900 - debit - 30, sealed["deadline"] - time.time() - 30)
    if timeout < 5: raise ValueError("Mode1 command/exit budget exhausted")
    out = context.lane / "commands" / name
    out.mkdir(parents=True)
    q.save(out / "entry.json", dict(command=argv, timeout=timeout, started_at=time.time(),
        prior_debit_seconds=debit, account_slots_debited=3 if name.startswith("profile-") else 0, retry=False))
    start, child, peak, scratch_peak, failure, code = time.monotonic(), None, 0, 0, None, None
    try:
        resources(context, entry=True)
        with runtime_owner(ROOT / ".maturin/q121-runtime-owner.lock", phase="Mode1-fixed-profile", command=argv, inherit_to_child=True) as owner:
            context.roots[3].mkdir(parents=True, exist_ok=True)
            with (out / "command.log").open("xb") as log:
                env = context.environment(name)
                env["Q121_MODE1_OWNER_FD"] = str(owner["lock_fd"])
                child = subprocess.Popen(argv, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT,
                    start_new_session=True, pass_fds=(owner["lock_fd"],))
                while child.poll() is None:
                    state = resources(context)
                    peak, scratch_peak = max(peak, q.owned_rss(os.getpid())), max(scratch_peak, state["scratch_bytes"])
                    if peak > context.rss_limit(name) or time.monotonic() - start >= timeout: raise ValueError("MODE1_PROFILE_TIME_OR_RSS_GUARD")
                    time.sleep(.1)
                code = child.wait()
            if code: raise ValueError("Mode1 command nonzero")
            verify(context)
    except BaseException as error:
        failure = f"{type(error).__name__}: {error}"
        if child is not None and child.poll() is None:
            os.killpg(child.pid, signal.SIGTERM)
            try: child.wait(timeout=5)
            except subprocess.TimeoutExpired:
                os.killpg(child.pid, signal.SIGKILL)
                child.wait()
        code = None if child is None else child.returncode
    try: verify(context); unchanged = True
    except BaseException as error: unchanged = False; failure = failure or str(error)
    value = dict(status="PASS" if failure is None else "FAIL_RETAINED", command=argv, exit_code=code,
        source_unchanged=unchanged, stop_reason=failure, wall_seconds=time.monotonic() - start,
        observed_tree_peak_rss_bytes=peak, observed_scratch_peak_bytes=scratch_peak,
        log_sha256=q.digest(out / "command.log") if (out / "command.log").exists() else None,
        account_attempt_intents=len(list(out.glob("*-intent.json"))), optimizer_proposals=0)
    q.save(out / "receipt.json", value)
    return value


if __name__ == "__main__":
    context, name = Context(), sys.argv[1]
    if name == "worker": raise SystemExit(worker(context, sys.argv[2]))
    if name == "seal": value = seal(context)
    elif name == "cleanup":
        from .controller_native.cleanup import cleanup
        value = cleanup(context, verify_seal=verify, resource_state=resources, debit=spent)
    else: value = run(context, name)
    print(json.dumps(value, sort_keys=True), flush=True)
    raise SystemExit(value["status"].startswith("FAIL"))
