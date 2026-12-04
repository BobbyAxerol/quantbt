"""Finite source-only closed-result codec qualification, no native or Figures."""
from datetime import datetime,timezone
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from . import qualify as q
from .controller_native.context import Context as Base
from .controller_ingress_native import spent
from .controller_controls_source import allocated

ROOT = Path(__file__).resolve().parents[2]
ORDER = ("pure","architecture")
TESTS = ("tests/q12116/test_domain166_result_transport.py",)
REUSED_TESTS = ("tests/q12116/test_domain166_result_codec.py",)
PREVIOUS = ROOT/".maturin/q121-16-6/attempt-001/domain166-codec-source-01"
DEADLINE = datetime(2026,11,15,2,22,31,tzinfo=timezone.utc).timestamp()
PREPARATION_RESERVE = 60.


class Context(Base):
    @property
    def lane(self):
        return ROOT/".maturin/q121-16-6/attempt-001/domain166-codec-source-02"

    @property
    def tests(self):
        return TESTS

    def command(self,name):
        if name not in ORDER: raise ValueError("registered codec-source command required")
        prefix = [self.python,"-B","-X","pycache_prefix="+str(self.roots[3]/"bytecode")]
        return prefix+["tools/check_module_architecture.py"] if name == "architecture" else prefix+[
            "-m","tools.q121_runtime.domain166_codec_lane","worker"]

    def rss_limit(self,_):
        return 512*1024**2


def resources(context,*,entry=False):
    fs = os.statvfs(ROOT)
    ram = next(int(r.split()[1])*1024 for r in Path("/proc/meminfo").read_text().splitlines() if r.startswith("MemAvailable:"))
    scratch = allocated(context.lane/"scratch")+allocated(PREVIOUS/"scratch")
    retained = q.retained_bytes(context.lane)+q.retained_bytes(PREVIOUS)
    if (fs.f_bavail*fs.f_frsize < 5*1024**3+(80*1024**2 if entry else 0) or fs.f_favail < 10000
            or ram < 512*1024**2 or scratch > 64*1024**2 or retained > 16*1024**2):
        raise ValueError("DOMAIN166_CODEC_SOURCE_RESOURCE_GUARD")
    return dict(free_bytes=fs.f_bavail*fs.f_frsize,free_inodes=fs.f_favail,ram_available_bytes=ram,
                scratch_bytes=scratch,retained_bytes=retained)


def verify(context):
    value = json.loads((context.lane/"seal.json").read_bytes())
    if value["commands"] != {n:context.command(n) for n in ORDER}:
        raise ValueError("codec-source command identity changed")
    for name,sha in value["pins"].items():
        path = ROOT/name
        if path.is_symlink() or not path.is_file() or q.digest(path) != sha:
            raise ValueError("codec-source pin changed: "+name)
    return value


def previous_source():
    old = json.loads((PREVIOUS/"seal.json").read_bytes())
    for name,sha in old["pins"].items():
        path = PREVIOUS/"lane-before.py" if name == "tools/q121_runtime/domain166_codec_lane.py" else ROOT/name
        if not path.is_file() or q.digest(path) != sha:
            raise ValueError("original codec source/test identity changed: "+name)
    value = json.loads((PREVIOUS/"commands/pure/test-results.json").read_bytes())
    receipt = json.loads((PREVIOUS/"commands/pure/receipt.json").read_bytes())
    boundary = json.loads((PREVIOUS/"commands/pure/boundary.json").read_bytes())
    cleanup = json.loads((PREVIOUS/"cleanup/receipt.json").read_bytes())
    if (receipt["status"] != "PASS" or not receipt["source_unchanged"] or value["exit_code"]
            or len(value["collected"]) != 80 or value["nonpass"] or value["collection_errors"]
            or value["boundary_denials"] or any(v for k,v in boundary.items() if k != "financial_invocations")
            or cleanup["status"] != "PASS_HOST_VERIFIED_CLEANUP"):
        raise ValueError("exact80unchanged codec nodes and cleanup required")
    return dict(passed=80,fresh=False,seconds=spent(type("Prior",(),{"lane":PREVIOUS})())+cleanup["wall_seconds"],
        basis="EXACT_UNCHANGED_CODEC_SOURCE_TEST_HASHES_AND_COMPLETE_NODE_RECEIPT")


def seal(context):
    if context.lane.exists() or time.time()+60 >= DEADLINE:
        raise ValueError("fresh codec-source admission required before deadline")
    names = subprocess.check_output(["git","ls-files","--cached","--others","--exclude-standard","-z","--",
        "src","rust","tools/q121_runtime",*TESTS,*REUSED_TESTS,"pyproject.toml","uv.lock","tools/check_module_architecture.py",
        "contracts/module_ownership.json","docs/upgrades/q121-16/DOMAIN_RESULT_CODEC_SOURCE_ADMISSION.md",
        "docs/upgrades/q121-16/DOMAIN_RESULT_CODEC_CAPTURE_CONTRACT.md",
        "docs/upgrades/q121-16/DOMAIN_TWO_PRODUCER_CODEC_AUDIT.md",
        "docs/upgrades/q121-16/DOMAIN_RESULT_WRITER_SOURCE_ADMISSION.md"],cwd=ROOT).decode().split("\0")
    pins = {n:q.digest(ROOT/n) for n in names if n and (ROOT/n).is_file()}
    python = Path(context.python).resolve(); pins[str(python)] = q.digest(python)
    reuse = previous_source()
    for path in PREVIOUS.rglob("*"):
        if path.is_file() and not path.is_relative_to(PREVIOUS/"scratch"):
            pins[str(path.relative_to(ROOT))] = q.digest(path)
    subprocess.run(["git","check-ignore","-q",str(context.lane.relative_to(ROOT))],cwd=ROOT,check=True)
    before = resources(context,entry=True)
    context.lane.mkdir()
    q.save(context.lane/"seal.json",dict(schema="quantbt.q121166.codec_source.v1",start=time.time(),deadline=DEADLINE,
        first_main_review="2026-11-15T01:52:31Z",pins=pins,commands={n:context.command(n) for n in ORDER},tests=TESTS,
        reused_source=reuse,
        preparation_reserve_seconds=PREPARATION_RESERVE,preparation_reserve_is_not_measured_cost=True,
        limits=dict(command_seconds=600,per_command_seconds=180,rss_bytes=512*1024**2,scratch_bytes=64*1024**2,
            retained_bytes=16*1024**2),resources=before,financial_invocations=0,figure_allocations=0,
        cleanup_inventory=[str(p.relative_to(ROOT)) for p in context.roots]))
    return dict(status="SEALED_CLOSED_RESULT_CODEC_SOURCE_ZERO_FINANCE",pins=len(pins))


def worker(context):
    from .joint166_full_inputs import isolated_packages
    from .joint166_source_boundary import SourceExecutionBoundary
    from .packet_a_source import NoNative,no_runtime_io
    isolated_packages(ROOT)
    native,execution = NoNative(),SourceExecutionBoundary()
    sys.meta_path[:0] = [native,execution]
    sys.addaudithook(no_runtime_io)
    denied = []
    def no_execution(frame,event,arg):
        if event == "call" and frame.f_globals.get("__name__","").startswith("quantbt.") and frame.f_code.co_name in {
            "simulate","backtest","optimize_params","full_report","normalize","reduce_account","path_metrics",
            "scan_drawdown","render_domain_view"}:
            denied.append(frame.f_code.co_name)
            raise ValueError("codec pure tests cannot execute, render or reduce finance")
    sys.setprofile(no_execution)
    try:
        from .packet_native.worker import pure
        return pure(context)
    finally:
        sys.setprofile(None)
        from .packet_a_source import IO_DENIALS
        matplotlib = [n for n in sys.modules if n == "matplotlib" or n.startswith("matplotlib.")]
        q.save(context.lane/"commands/pure/boundary.json",dict(native=native.denied,execution=execution.denied,
            io=IO_DENIALS,execution_calls=denied,matplotlib=matplotlib,financial_invocations=0))
        execution.verify_loaded()
        if native.denied or execution.denied or IO_DENIALS or denied or matplotlib:
            raise ValueError("codec source boundary violated")


if __name__ == "__main__":
    context = Context()
    if sys.argv[1] == "seal": value = seal(context)
    elif sys.argv[1] == "worker":
        verify(context)
        raise SystemExit(worker(context))
    else:
        from .controller_native import run
        from .domains166_signal import run_guarded
        run.ORDER,run.WITNESSES,run.verify,run.resources,run.spent = ORDER,(),verify,resources,spent
        run.available_seconds = lambda c:min(180,600-spent(c)-PREPARATION_RESERVE-verify(c)["reused_source"]["seconds"]-30,
            verify(c)["deadline"]-time.time()-30)
        value = run_guarded(lambda:run.run(sys.argv[1],context))
    print(json.dumps(value,sort_keys=True),flush=True)
    raise SystemExit(value["status"].startswith("FAIL"))
