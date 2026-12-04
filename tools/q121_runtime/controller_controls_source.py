"""Fresh approved 30-minute source/cold grant; no financial/native execution."""
from importlib.machinery import ModuleSpec
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
from types import ModuleType

from . import packet_a_source as owner
from .owner import runtime_owner

ROOT = owner.ROOT
LANE = ROOT / ".maturin/q121-16-6/attempt-001/public-controls-source-01"
SCRATCH = LANE / "scratch"
START = "2026-11-14T13:54:56Z"
DEADLINE = 1794666296  # 2026-11-14 14:24:56 UTC, never reset.
TESTS = ("tests/q12116/test_controller_controls.py", "tests/q12116/test_controller_controls_output.py",
         "tests/q12116/test_ta_controller_contract.py", "tests/q12116/test_joint_funding_inputs.py")
PROTECTED = (
    "docs/upgrades/q121-16/PACKET_B_PUBLIC_CONTROLS_SOURCE_REGISTRATION.md",
    "docs/upgrades/q121-16/PACKET_B_PUBLIC_CONTROLS_PREPARATION_PROPOSAL.md",
    "docs/upgrades/q121-16/PACKET_B_PUBLIC_CONTROLS_NATIVE_PROPOSAL.md",
    "upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md",
    "upgrade/QUANTBT_HISTORICAL_DATA_REQUIREMENTS_ARB_EXECUTION_V1_VI.md",
    ".maturin/q121-16-6/attempt-001/controller-native-01/wheels/quantbt_native-0.4.4-cp312-cp312-manylinux_2_34_x86_64.whl",
)


def allocated(root):
    """Count directories and files without following links or racing temp files."""
    seen, total = set(), 0
    for directory, folders, files in os.walk(root, followlinks=False):
        for path in (Path(directory), *(Path(directory) / n for n in (*folders, *files))):
            try:
                info = path.stat(follow_symlinks=False)
            except FileNotFoundError:
                continue
            key = info.st_dev, info.st_ino
            if key not in seen:
                seen.add(key)
                total += info.st_blocks * 512
    return total


def resources():
    fs = os.statvfs(ROOT)
    ram = next(int(r.split()[1]) * 1024 for r in Path("/proc/meminfo").read_text().splitlines()
               if r.startswith("MemAvailable:"))
    free, scratch = fs.f_bavail * fs.f_frsize, allocated(SCRATCH)
    retained = allocated(LANE) - scratch
    if (free < 5 * 1024**3 + 72 * 1024**2 or fs.f_favail < 10_000
            or ram < 512 * 1024**2 or scratch > 64 * 1024**2 or retained > 8 * 1024**2):
        raise RuntimeError("CONTROLS_SOURCE_RESOURCE_GUARD")
    return dict(free_bytes=free, free_inodes=fs.f_favail, ram_available_bytes=ram,
                retained_bytes=retained, scratch_bytes=scratch)


def configure():
    owner.LANE, owner.SCRATCH, owner.DEADLINE = LANE, SCRATCH, DEADLINE
    owner.TESTS, owner.resources = TESTS, resources


def seal():
    if LANE.exists() or time.time() >= DEADLINE:
        raise RuntimeError("create-only seal before hard deadline required")
    subprocess.run(["git", "check-ignore", "-q", str(LANE.relative_to(ROOT))], cwd=ROOT, check=True)
    names = subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z", "--",
        "src", "rust", "tools/q121_runtime", *TESTS, "tools/check_module_architecture.py",
        "contracts/module_ownership.json"], cwd=ROOT).decode().split("\0")
    paths = sorted({p for p in (*names, *PROTECTED) if p and (ROOT / p).is_file()})
    if any(not (ROOT / p).is_file() for p in (*TESTS, *PROTECTED)):
        raise ValueError("required registration/tests/artifact missing")
    owner.save(LANE / "entry.json", dict(schema="quantbt.controller_controls.source.v1",
        started_utc=START, deadline_utc="2026-11-14T14:24:56Z", pins={p: owner.digest(ROOT / p) for p in paths},
        base_commit=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        resources=resources(), tests=TESTS, limits=dict(wall_seconds=1800, command_seconds=300,
            rss_bytes=512 * 1024**2, scratch_bytes=64 * 1024**2, retained_bytes=8 * 1024**2),
        native_import_restore_account_build_network_render_authorized=False))
    return dict(status="SEALED_SOURCE_ONLY", pins=len(paths))


def command(kind):
    owner.verify()
    previous = [json.loads(p.read_bytes()) for p in LANE.glob("commands/*/receipt.json")]
    if any(r["returncode"] or r["guard_failure"] for r in previous):
        raise RuntimeError("FAIL_RETAINED_NO_AUTOMATIC_RETRY")
    if kind == "architecture" and not (LANE / "commands/pure/receipt.json").exists():
        raise RuntimeError("pure receipt required")
    timeout = {"pure": 120, "architecture": 45}[kind]
    debit = 30 + sum(r["elapsed_seconds"] for r in previous)
    if debit + timeout + 45 > 300 or time.time() + timeout + 30 >= DEADLINE:
        raise RuntimeError("CONTROLS_SOURCE_TIME_BUDGET")
    out = LANE / "commands" / kind
    out.mkdir(parents=True, exist_ok=False)
    SCRATCH.mkdir(parents=True, exist_ok=True)
    argv = [sys.executable, "-B", "-m", __spec__.name, "worker", kind]
    owner.save(out / "intent.json", dict(argv=argv, timeout_seconds=timeout, prior_debit_seconds=debit))
    env = dict(os.environ, PYTHONNOUSERSITE="1", PYTHONDONTWRITEBYTECODE="1",
        PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", PYTHONPATH=str(ROOT), TMPDIR=str(SCRATCH),
        OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", NUMBA_NUM_THREADS="1")
    for key in ("PYTEST_ADDOPTS", "PYTEST_PLUGINS"):
        env.pop(key, None)
    start, peak, failure, child, code = time.monotonic(), 0, None, None, -1
    try:
        with runtime_owner(ROOT / ".maturin/q121-runtime-owner.lock", phase="Q121-16.6-controls-source",
                           command=argv, inherit_to_child=True) as lock:
            resources()
            with (out / "command.log").open("xb") as stream:
                child = subprocess.Popen(argv, cwd=ROOT, env=env, stdout=stream, stderr=subprocess.STDOUT,
                    start_new_session=True, pass_fds=(lock["lock_fd"],))
                while child.poll() is None:
                    peak = max(peak, owner.owned_rss(os.getpid()))
                    resources()
                    if peak > 512 * 1024**2 or time.monotonic() - start >= timeout:
                        raise RuntimeError("SOURCE_RSS_OR_TIME_GUARD")
                    time.sleep(.05)
                code = child.wait()
            owner.verify()
    except BaseException as error:
        failure = f"{type(error).__name__}: {error}"
        if child is not None:
            if child.poll() is None:
                os.killpg(child.pid, signal.SIGKILL)
            code = child.wait()
    receipt = dict(returncode=code, guard_failure=failure, elapsed_seconds=time.monotonic() - start,
        peak_owned_rss_bytes=peak, prior_debit_seconds=debit, native_imports=0, financial_accounts=0,
        log_sha256=owner.digest(out / "command.log") if (out / "command.log").exists() else None)
    owner.save(out / "receipt.json", receipt)
    return receipt


def main():
    configure()
    action = sys.argv[1]
    if action == "worker":
        for suffix in ("viz", "diagnostics", "diagnostics.apf", "mode5", "mode5.diagnostics",
                       "mode5.dossier", "optimization", "metrics"):
            name = "quantbt." + suffix
            module = ModuleType(name)
            module.__path__ = [str(ROOT / "src/quantbt" / suffix.replace(".", "/"))]
            module.__package__, module.__spec__ = name, ModuleSpec(name, loader=None, is_package=True)
            sys.modules[name] = module
        code = owner.worker(sys.argv[2])
        if code == 0 and sys.argv[2] == "pure":
            from dataclasses import asdict
            from .controller_controls import pilot_roster, request_sha256
            from .controller_controls_oracle import GOLDENS
            from .controller_controls_output import static_bounds
            rows = {}
            for name, envelope in pilot_roster().items():
                events = envelope.financial.carry_bundle.events
                opens = sum(e.kind == "ta_bar_open_v1" for e in events)
                ranges = sum(e.kind == "ta_bar_range_v1" for e in events)
                rows[name] = dict(request=asdict(envelope), request_sha256=request_sha256(envelope),
                    controller_config_admission_rows=5 * opens + 2 * ranges,
                    full_output_bound="HELD_NOT_IMPLIED_BY_CONTROLLER_COUNT")
            owner.save(LANE / "fixed-controls.json", dict(schema="quantbt.controller_controls.roster.v1",
                native_execution_authorized=False, requests=rows,
                literal_money_goldens={name: asdict(value) for name, value in GOLDENS.items()},
                output=static_bounds(),
                audit_count_source="rust/crates/quantbt-engine/src/account/carry/orders/ta_bar_controller/mod.rs"))
            owner.verify()
        return code
    if action == "cleanup":
        from . import apf166_grid_cleanup as cleanup
        cleanup.lane.configure = lambda number: configure()
        cleanup.lane.ROOT = ROOT
        cleanup.allocated = allocated
        result = cleanup.cleanup(1)
    else:
        result = seal() if action == "seal" else command(action)
    print(json.dumps(result, sort_keys=True))
    return int(bool(result.get("returncode") or result.get("guard_failure")))


if __name__ == "__main__":
    raise SystemExit(main())
