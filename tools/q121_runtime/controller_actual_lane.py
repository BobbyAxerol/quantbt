"""Create-only, serial admission for the eleven Packet B fixed accounts."""
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

from . import qualify as q
from .controller_controls_source import allocated
from .controller_output_inventory import MANIFEST, MANIFEST_SHA256
from .owner import runtime_owner

ROOT = Path(__file__).resolve().parents[2]
PREVIOUS = tuple(ROOT / f".maturin/q121-16-6/attempt-001/completion-controls-{i:02d}" for i in (1, 2, 3, 4))
LANE = ROOT / ".maturin/q121-16-6/attempt-001/completion-controls-05"
SCRATCH = LANE / "scratch"
TARGET = SCRATCH / "native"
OLD = ROOT / ".maturin/q121-16-6/attempt-001/controller-ingress-native-01"
WHEEL = str((OLD/"wheels/quantbt_native-0.4.4-cp312-cp312-manylinux_2_34_x86_64.whl").relative_to(ROOT))
WHEEL_SHA = "c08dfe172fc6be3d0bebac4fa83b0cb3b4a4e32229f5fea236fe017afe0eea71"
TESTS = tuple("tests/q12116/test_controller_actual_"+name+".py" for name in (
    "output", "money", "ownership", "history")) + (
    "tests/q12116/test_work_telemetry.py", "tests/liquidity_q121165/test_limited_packets.py")
ORDER = ("pure", "architecture", "stage", "surface", *(f"B{i:02d}" for i in range(1, 12)), "reconcile")


def save(path, value):
    from .campaign164_store import json_bytes
    from .limited165.packets import _publish
    path.parent.mkdir(parents=True, exist_ok=True)
    _publish(path.parent, path.name, json_bytes(value))


def resources():
    fs = os.statvfs(ROOT)
    available = next(int(r.split()[1])*1024 for r in Path("/proc/meminfo").read_text().splitlines()
                     if r.startswith("MemAvailable:"))
    roots = (*PREVIOUS, LANE)
    scratch = sum(allocated(p/"scratch") for p in roots)
    retained = sum(allocated(p) - allocated(p/"scratch") for p in roots)
    if (fs.f_bavail*fs.f_frsize < 5*1024**3 + 160*1024**2 or fs.f_favail < 10000
            or available < 512*1024**2 or scratch > 128*1024**2 or retained > 32*1024**2):
        raise RuntimeError("ACTUAL_CONTROL_RESOURCE_GUARD")
    return dict(free_bytes=fs.f_bavail*fs.f_frsize, free_inodes=fs.f_favail,
                ram_available_bytes=available, scratch_bytes=scratch, retained_bytes=retained)


def verify():
    entry = json.loads((LANE / "seal.json").read_bytes())
    for name, sha in entry["pins"].items():
        path = ROOT / name
        if path.is_symlink() or not path.is_file() or q.digest(path) != sha:
            raise ValueError("actual-control source/input drift: " + name)
    return entry


def seal():
    if LANE.exists():
        raise ValueError("fresh immutable lane required")
    subprocess.run(["git", "check-ignore", "-q", str(LANE.relative_to(ROOT))], cwd=ROOT, check=True)
    binary_source = json.loads((OLD/"seal.json").read_bytes())
    pins = {n:h for n,h in binary_source["pins"].items() if n.startswith(("rust/", "src/"))}
    if any(q.digest(ROOT/n) != h for n,h in pins.items()):
        raise ValueError("native/core source drift after ingress qualification")
    if q.digest(ROOT/WHEEL) != WHEEL_SHA or q.digest(ROOT/MANIFEST) != MANIFEST_SHA256:
        raise ValueError("exact successor wheel/request manifest required")
    names = subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z", "--",
        "tools/q121_runtime", *TESTS, "tools/check_module_architecture.py",
        "contracts/module_ownership.json", "docs/upgrades/q121-16/COMPLETION_CONTROLS_ADMISSION.md",
        "docs/upgrades/q121-16/COMPLETION_EXECUTION_CONTRACT.md",
        "docs/upgrades/q121-16/COMPLETION_CONTROLS_RECOVERY_01.md",
        "docs/upgrades/q121-16/COMPLETION_CONTROLS_REVIEW.md",
        "docs/upgrades/q121-16/CONTROLLER_ACTUAL_SUCCESSOR_ADMISSION.md",
        "src/quantbt/optimization/work_telemetry.py"], cwd=ROOT).decode().split("\0")
    names += [WHEEL, MANIFEST, str((OLD / "commands/native-build/receipt.json").relative_to(ROOT)),
              str((OLD / "commands/native-build/rust-pins.json").relative_to(ROOT))]
    pins.update({n:q.digest(ROOT / n) for n in names if n and (ROOT / n).is_file()})
    before = resources()
    predecessor = json.loads((PREVIOUS[0] / "seal.json").read_bytes())
    start = predecessor["start"]
    prior_cost = sum(json.loads(p.read_bytes())["wall_seconds"]
                     for root in PREVIOUS for p in (root/"commands").glob("*/receipt.json"))
    library = ROOT / ".venv/lib/python3.12/site-packages/llvmlite/binding/libllvmlite.so"
    save(LANE / "seal.json", dict(schema="quantbt.controller_actual_lane.v2", start=start,
        deadline=start+3600, commands=list(ORDER), tests=TESTS, pins=pins, resources=before,
        bootstrap_library=dict(path=str(library), sha256=q.digest(library)),
        prior_command_seconds=prior_cost, predecessors=[str(p.relative_to(ROOT)) for p in PREVIOUS],
        recovery="EXACT_INGRESS_WHEEL_REPLACEMENT_B01_PLUS_TEN_UNUSED_CONTROLS",
        limits=dict(commands_seconds=1800, account_seconds=120, rss_bytes=2*1024**3,
                    scratch_bytes=128*1024**2, retained_bytes=32*1024**2),
        cleanup_inventory=[str((SCRATCH/n).relative_to(ROOT)) for n in ("native", "pytest")]))
    return dict(status="SEALED_MEASURED_ADMISSION", pins=len(pins), financial_accounts=0)


def environment():
    env = {k:v for k,v in os.environ.items() if not k.startswith(("PYTEST_", "Q121_", "QUANTBT_"))
           and k not in {"PYTHONPATH", "PYTHONHOME", "LD_PRELOAD", "LD_LIBRARY_PATH"}}
    env.update(PYTHONPATH=os.pathsep.join(map(str, (TARGET, ROOT/"src", ROOT))),
        PYTHONNOUSERSITE="1", PYTHONDONTWRITEBYTECODE="1", PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",
        OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", NUMBA_NUM_THREADS="1",
        NUMEXPR_NUM_THREADS="1", TMPDIR=str(SCRATCH), MPLCONFIGDIR=str(SCRATCH/"pytest/mpl"))
    return env


def command(kind, *, worker_module="tools.q121_runtime.controller_actual_worker"):
    if (type(worker_module) is not str or not worker_module.startswith("tools.q121_runtime.")
            or any(not part.isidentifier() for part in worker_module.split("."))):
        raise ValueError("registered runtime worker module required")
    entry = verify()
    if kind not in ORDER:
        raise ValueError("registered actual-control command required")
    argv = [sys.executable, "-B", "-m", worker_module, kind]
    commands = entry.get("commands")
    if isinstance(commands, dict):
        if commands.get(kind) != argv:
            raise ValueError("runtime launch differs from sealed command")
    elif worker_module != "tools.q121_runtime.controller_actual_worker":
        raise ValueError("successor runtime requires an exact sealed command mapping")
    previous = []
    for name in ORDER[:ORDER.index(kind)]:
        receipt = json.loads((LANE / "commands" / name / "receipt.json").read_bytes())
        if receipt["status"] != "PASS":
            raise ValueError("failed predecessor requires diagnosed successor; no blind retry")
        previous.append(receipt)
    debit = entry["prior_command_seconds"] + sum(r["wall_seconds"] for r in previous)
    timeout = 120 if kind.startswith("B") else 180
    if debit+timeout > 1800 or time.time()+timeout >= entry["deadline"]:
        raise RuntimeError("actual-control time admission exhausted")
    out = LANE / "commands" / kind
    out.mkdir(parents=True, exist_ok=False)
    SCRATCH.mkdir(exist_ok=True)
    save(out / "intent.json", dict(command=argv, timeout_seconds=timeout,
         prior_seconds=debit, financial_case=kind if kind.startswith("B") else None))
    start, child, peak, failure, code = time.monotonic(), None, 0, None, -1
    try:
        with runtime_owner(ROOT/".maturin/q121-runtime-owner.lock", phase="Q121-16.6-actual-controls",
                           command=argv, inherit_to_child=True) as owner:
            resources()
            with (out / "command.log").open("xb") as log:
                child = subprocess.Popen(argv, cwd=ROOT, env=environment(), stdout=log, stderr=subprocess.STDOUT,
                    start_new_session=True, pass_fds=(owner["lock_fd"],))
                while child.poll() is None:
                    peak = max(peak, q.owned_rss(os.getpid()))
                    resources()
                    if peak > (512*1024**2 if kind in {"pure", "architecture"} else 2*1024**3):
                        raise RuntimeError("actual-control RSS guard")
                    if time.monotonic()-start >= timeout:
                        raise RuntimeError("actual-control command timeout")
                    time.sleep(.1)
                code = child.wait()
            verify()
    except BaseException as error:
        failure = f"{type(error).__name__}: {error}"
        if child is not None:
            if child.poll() is None:
                os.killpg(child.pid, signal.SIGKILL)
            code = child.wait()
    result = dict(status="PASS" if code == 0 and failure is None else "FAIL_RETAINED",
        returncode=code, guard_failure=failure, wall_seconds=time.monotonic()-start,
        peak_owned_rss_bytes=peak, prior_command_seconds=debit,
        log_sha256=q.digest(out/"command.log") if (out/"command.log").exists() else None)
    save(out / "receipt.json", result)
    return result


if __name__ == "__main__":
    value = seal() if sys.argv[1] == "seal" else command(sys.argv[1])
    print(json.dumps(value, sort_keys=True))
    raise SystemExit(value["status"] == "FAIL_RETAINED")
