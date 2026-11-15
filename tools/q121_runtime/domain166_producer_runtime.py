"""Two serial public producers on the exact retained native, never a study."""
import json
import os
from pathlib import Path
import sys
import time

from . import qualify as q
from .controller_controls_source import allocated
from . import domain166_producer_source as source
from .runtime_installed import save

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT/".maturin/q121-16-6/attempt-001"
LANE = BASE/"domain166-producer-runtime-01"
NATIVE = BASE/"joint-audit-native-06"
WHEEL = NATIVE/"wheels/quantbt_native-0.4.4-cp312-cp312-manylinux_2_34_x86_64.whl"
WHEEL_SHA = "03ea0ad1afd47c4306cf06b4bcec0d69afed259d02f75d833984c097e23935d3"
BUILD_SHA = "bd6cf6a7516cbed2e3aa447774c044ee46bde108a1edeb85c5001ff397108512"
ORDER = ("stage","surface","B01","B02","reconcile")
CASES = {"B01":"intrabar","B02":"options"}
MODULE = "tools.q121_runtime.domain166_producer_runtime"
WORKER_MODULE = "tools.q121_runtime.domain166_producer_worker"


def argv(action):
    if action not in ORDER: raise ValueError("registered two-producer command required")
    return [str(ROOT/".venv/bin/python"),"-B","-m",WORKER_MODULE,action]


def resources():
    fs = os.statvfs(ROOT)
    ram = next(int(r.split()[1])*1024 for r in Path("/proc/meminfo").read_text().splitlines() if r.startswith("MemAvailable:"))
    scratch,retained = allocated(LANE/"scratch"),q.retained_bytes(LANE)
    if (fs.f_bavail*fs.f_frsize < 5*1024**3+96*1024**2 or fs.f_favail < 10000 or ram < 512*1024**2
            or scratch > 64*1024**2 or retained > 32*1024**2):
        raise ValueError("DOMAIN166_TWO_PRODUCER_RUNTIME_RESOURCE_GUARD")
    return dict(free_bytes=fs.f_bavail*fs.f_frsize,free_inodes=fs.f_favail,ram_available_bytes=ram,
                scratch_bytes=scratch,retained_bytes=retained)


def verify():
    value = json.loads((LANE/"seal.json").read_bytes())
    if value["commands"] != {n:argv(n) for n in ORDER}:
        raise ValueError("two-producer runtime command drift")
    for name,sha in value["pins"].items():
        path = ROOT/name
        if path.is_symlink() or not path.is_file() or q.digest(path) != sha:
            raise ValueError("two-producer runtime pin changed: "+name)
    return value


def source_gate():
    context = source.Context(); sealed = source.verify(context)
    for name in source.ORDER:
        receipt = json.loads((context.lane/"commands"/name/"receipt.json").read_bytes())
        if receipt["status"] != "PASS" or not receipt["source_unchanged"]:
            raise ValueError("all producer source/architecture gates must pass first")
    cleanup = json.loads((context.lane/"cleanup/receipt.json").read_bytes())
    if cleanup["status"] != "PASS_HOST_VERIFIED_CLEANUP": raise ValueError("producer source host cleanup required")
    return context,sealed


def seal():
    if LANE.exists(): raise ValueError("fresh immutable two-producer runtime required")
    context,qualified = source_gate()
    pins = dict(qualified["pins"])
    build = NATIVE/"commands/native-build/receipt.json"
    if q.digest(WHEEL) != WHEEL_SHA or q.digest(build) != BUILD_SHA:
        raise ValueError("exact retained native wheel/build receipt required")
    for path in (*context.lane.rglob("*"),WHEEL,build,NATIVE/"commands/native-build/rust-pins.json"):
        if path.is_file() and not path.is_relative_to(context.lane/"scratch"):
            pins[str(path.relative_to(ROOT))] = q.digest(path)
    library = ROOT/".venv/lib/python3.12/site-packages/llvmlite/binding/libllvmlite.so"
    before = resources()
    LANE.mkdir()
    now = time.time()
    save(LANE/"seal.json",dict(schema="quantbt.q121166.public_producer_runtime.v1",start=now,deadline=now+2700,
        pins=pins,commands={n:argv(n) for n in ORDER},
        bootstrap_library=dict(path=str(library),sha256=q.digest(library)),prior_command_seconds=0.,
        limits=dict(command_seconds=1800,financial_case_seconds=120,other_command_seconds=180,
            public_financial_invocations=2,rss_bytes=2*1024**3,scratch_bytes=64*1024**2,retained_bytes=32*1024**2),
        resources=before,cleanup_inventory=[str((LANE/"scratch"/n).relative_to(ROOT))
                                            for n in ("unused-cargo","unused-ffi","native","pytest")]))
    return dict(status="SEALED_TWO_PUBLIC_PRODUCERS_AFTER_SOURCE_AND_CLEANUP",public_financial_invocations=0)


def configure():
    from . import controller_actual_lane as lane
    lane.ROOT,lane.LANE,lane.SCRATCH,lane.TARGET,lane.OLD = ROOT,LANE,LANE/"scratch",LANE/"scratch/native",NATIVE
    lane.ORDER,lane.verify,lane.resources = ORDER,verify,resources
    return lane


def stage():
    from .dust164_candidate import stage as install
    return install(NATIVE/"commands/native-build/receipt.json",receipt_path=LANE/"candidate.json",
        target=LANE/"scratch/native",wheel_directory=NATIVE/"wheels",require_output_seal=True,
        python=str(ROOT/".venv/bin/python"),scope="TWO_PUBLIC_RESULT_PRODUCERS_NOT_INSTALLED_CORE_OR_VENUE_PROOF")


def worker(action):
    configure(); verify()
    if action not in ORDER: raise ValueError("registered two-producer worker action required")
    if action == "stage": value = stage()
    elif action == "reconcile":
        rows = {name:json.loads((LANE/"cases"/name/"result.json").read_bytes()) for name in CASES.values()}
        intents = sorted((LANE/"cases").glob("*/financial-intent.json"))
        if len(intents) != 2 or any(r["public_financial_invocations"] != 1 for r in rows.values()):
            raise ValueError("exactly two unique public invocation debits/results required")
        value = dict(status="PASS_TWO_PUBLIC_PRODUCERS_ACCOUNTING_AND_FULL_COLD_RESULT",cases=rows,
            public_financial_invocations=2,native_session_count=None,figures=0,optimizer_trials=0,
            installed_core=False,phase_complete=False)
        save(LANE/"result.json",value)
    else:
        from .controller_actual_worker import load
        _,identity = load(audit_budget_v2=True)
        if action == "surface": value = identity
        else:
            from .domain166_producer_inputs import prepare_case
            from .domain166_producer_oracle import check_result
            from .domain166_producer_capture import produce
            case = prepare_case(CASES[action])
            value = produce(case,LANE/"cases"/CASES[action],identity=identity,oracle=check_result)
    save(LANE/"commands"/action/"result.json",value)
    return value


def command(action):
    lane = configure()
    return lane.command(action,worker_module=WORKER_MODULE)


if __name__ == "__main__":
    if sys.argv[1] == "worker": result = worker(sys.argv[2])
    elif sys.argv[1] == "seal": result = seal()
    else:
        from .domains166_signal import run_guarded
        result = run_guarded(lambda:command(sys.argv[1]))
    print(json.dumps(result,sort_keys=True),flush=True)
    raise SystemExit(result["status"].startswith("FAIL"))
