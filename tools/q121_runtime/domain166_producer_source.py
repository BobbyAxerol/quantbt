"""Finite no-native preparation gates for the two missing public result producers."""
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
TESTS = ("tests/q12116/test_domain166_producer_inputs.py","tests/q12116/test_domain166_producer_capture.py",
         "tests/q12116/test_domain166_producer_oracle.py","tests/q12116/test_domain166_producer_runtime.py")
FIRST_READ = "2026-11-15T02:17:58Z"
DEADLINE = datetime(2026,11,15,2,47,58,tzinfo=timezone.utc).timestamp()
PREVIOUS = ROOT/".maturin/q121-16-6/attempt-001/domain166-producer-source-01"


class Context(Base):
    @property
    def lane(self): return ROOT/".maturin/q121-16-6/attempt-001/domain166-producer-source-02"

    @property
    def tests(self): return TESTS

    def command(self,name):
        if name not in ORDER: raise ValueError("registered producer-source command required")
        prefix = [self.python,"-B"]
        return prefix+["tools/check_module_architecture.py"] if name == "architecture" else prefix+[
            "-m","tools.q121_runtime.domain166_producer_source","worker"]

    def rss_limit(self,_): return 512*1024**2


def resources(context,*,entry=False):
    fs = os.statvfs(ROOT)
    ram = next(int(r.split()[1])*1024 for r in Path("/proc/meminfo").read_text().splitlines() if r.startswith("MemAvailable:"))
    scratch = allocated(context.lane/"scratch")+allocated(PREVIOUS/"scratch")
    retained = q.retained_bytes(context.lane)+q.retained_bytes(PREVIOUS)
    if (fs.f_bavail*fs.f_frsize < 5*1024**3+(72*1024**2 if entry else 0) or fs.f_favail < 10000
            or ram < 512*1024**2 or scratch > 64*1024**2 or retained > 8*1024**2):
        raise ValueError("DOMAIN166_PRODUCER_SOURCE_RESOURCE_GUARD")
    return dict(free_bytes=fs.f_bavail*fs.f_frsize,free_inodes=fs.f_favail,ram_available_bytes=ram,
                scratch_bytes=scratch,retained_bytes=retained)


def verify(context):
    value = json.loads((context.lane/"seal.json").read_bytes())
    if value["commands"] != {n:context.command(n) for n in ORDER}: raise ValueError("producer-source command drift")
    for name,sha in value["pins"].items():
        path = ROOT/name
        if path.is_symlink() or not path.is_file() or q.digest(path) != sha:
            raise ValueError("producer-source pin changed: "+name)
    return value


def seal(context):
    if context.lane.exists() or time.time()+60 >= DEADLINE: raise ValueError("fresh producer-source admission required")
    from .domain166_producer_inputs import SOURCES
    names = subprocess.check_output(["git","ls-files","--cached","--others","--exclude-standard","-z","--",
        "src","rust","tools/q121_runtime",*TESTS,*SOURCES,"pyproject.toml","uv.lock",
        "tools/check_module_architecture.py","contracts/module_ownership.json",
        "docs/upgrades/q121-16/DOMAIN_TWO_PUBLIC_PRODUCER_ADMISSION.md",
        "docs/upgrades/q121-16/DOMAIN_PRODUCER_SOURCE_FIXTURE_RECOVERY.md"],cwd=ROOT).decode().split("\0")
    pins = {n:q.digest(ROOT/n) for n in names if n and (ROOT/n).is_file()}
    python = Path(context.python).resolve(); pins[str(python)] = q.digest(python)
    for path in PREVIOUS.rglob("*"):
        if path.is_file() and not path.is_relative_to(PREVIOUS/"scratch"):
            pins[str(path.relative_to(ROOT))] = q.digest(path)
    prior = json.loads((PREVIOUS/"commands/pure/receipt.json").read_bytes())
    if prior["status"] != "FAIL_RETAINED" or not prior["source_unchanged"]:
        raise ValueError("original failed source receipt must remain intact")
    before = resources(context,entry=True)
    subprocess.run(["git","check-ignore","-q",str(context.lane.relative_to(ROOT))],cwd=ROOT,check=True)
    context.lane.mkdir()
    q.save(context.lane/"seal.json",dict(schema="quantbt.q121166.public_producer_source.v1",start=time.time(),
        first_main_read=FIRST_READ,deadline=DEADLINE,pins=pins,commands={n:context.command(n) for n in ORDER},
        tests=TESTS,preparation_reserve_seconds=60.,preparation_reserve_is_not_measured_cost=True,
        prior_failed_command_seconds=prior["wall_seconds"],
        resources=before,limits=dict(command_seconds=600,rss_bytes=512*1024**2,scratch_bytes=64*1024**2,
            retained_bytes=8*1024**2),financial_invocations=0,figures=0,
        cleanup_inventory=[str(p.relative_to(ROOT)) for p in context.roots]))
    return dict(status="SEALED_TWO_PUBLIC_PRODUCER_SOURCE_ZERO_FINANCE",pins=len(pins))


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
            raise ValueError("producer source tests cannot execute or render finance")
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
            raise ValueError("producer source boundary violated")


if __name__ == "__main__":
    context = Context()
    if sys.argv[1] == "seal": value = seal(context)
    elif sys.argv[1] == "worker":
        verify(context); raise SystemExit(worker(context))
    else:
        from .controller_native import run
        from .domains166_signal import run_guarded
        run.ORDER,run.WITNESSES,run.verify,run.resources,run.spent = ORDER,(),verify,resources,spent
        run.available_seconds = lambda c:min(180,600-spent(c)-60-30-verify(c)["prior_failed_command_seconds"],
            verify(c)["deadline"]-time.time()-30)
        value = run_guarded(lambda:run.run(sys.argv[1],context))
    print(json.dumps(value,sort_keys=True),flush=True)
    raise SystemExit(value["status"].startswith("FAIL"))
