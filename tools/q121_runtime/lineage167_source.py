"""Bounded source/fake lineage gates, with no native account or optimizer."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from . import qualify as q
from .controller_native.context import Context as Base
from .controller_controls_source import allocated
from .controller_ingress_native import spent as lane_spent
from .final166_visual_lane import verify

ROOT=Path(__file__).resolve().parents[2]
ORDER=("pure","architecture")
TESTS=("tests/q12116/test_work_lineage.py","tests/q12116/test_wfo_lineage_wiring.py",
    "tests/q12116/test_work_capture.py","tests/q12116/test_work_capture_wiring.py",
    "tests/q12116/test_financial_work_capture.py","tests/q12116/test_native_work_snapshot.py",
    "tests/q12116/test_work_telemetry.py","tests/walkforward/test_exact_is_shard_reuse.py")
DEADLINE=datetime(2026,11,15,7,43,48,tzinfo=timezone.utc).timestamp()
PARENT=ROOT/".maturin/q121-16-7/attempt-001/physical-lineage-source-01"
PREVIOUS=PARENT.with_name("physical-lineage-source-02")
RECOVERY="docs/upgrades/q121-16/WFO_LINEAGE_ALLOWLIST_SUCCESSOR.md"


class Context(Base):
    @property
    def lane(self):return ROOT/".maturin/q121-16-7/attempt-001/physical-lineage-source-03"

    @property
    def tests(self):return tuple(reuse()["remaining_node_ids"])

    @property
    def order(self):return ORDER

    def command(self,name):
        if name not in ORDER:raise ValueError("registered physical lineage source gate required")
        return [self.python,"-B","tools/check_module_architecture.py"] if name=="architecture" else [
            self.python,"-B","-m","tools.q121_runtime.lineage167_source","worker",name]

    def rss_limit(self,_):return 512*1024**2


def reuse():
    old=json.loads((PREVIOUS/"seal.json").read_bytes())
    evidence=json.loads((PREVIOUS/"allowlist-recovery-preimage.json").read_bytes())
    path="tools/q121_runtime/lineage167_source.py"
    if evidence["path"]!=path or evidence["sha256"]!=old["pins"][path]:
        raise ValueError("exact allow-list recovery preimage required")
    for name,sha in old["pins"].items():
        if name!=path and q.digest(ROOT/name)!=sha:
            raise ValueError("lineage reuse dependency changed: "+name)
    boundary=json.loads((PREVIOUS/"commands/pure/boundary.json").read_bytes())
    if boundary!={"execution":["quantbt.backends.financial_wfo_policy"],
            "execution_calls":[],"io":[],"native":[]}:
        raise ValueError("exact data-only import boundary failure required")
    return evidence


def spent(context,*,permit_failure=False):
    from types import SimpleNamespace
    return sum(lane_spent(SimpleNamespace(lane=p),permit_failure=True)-30 for p in (PARENT,PREVIOUS))+lane_spent(
        context,permit_failure=permit_failure)


def resources(context,*,entry=False):
    fs=os.statvfs(ROOT)
    ram=next(int(row.split()[1])*1024 for row in Path("/proc/meminfo").read_text().splitlines()
             if row.startswith("MemAvailable:"))
    scratch=sum(allocated(lane/"scratch") for lane in (PARENT,PREVIOUS,context.lane))
    retained=sum(q.retained_bytes(lane) for lane in (PARENT,PREVIOUS,context.lane))
    if (fs.f_bavail*fs.f_frsize<5*1024**3+(96*1024**2 if entry else 0)
            or fs.f_favail<10000 or ram<512*1024**2 or scratch>64*1024**2 or retained>32*1024**2):
        raise ValueError("PHYSICAL_LINEAGE_SOURCE_RESOURCE_GUARD")
    return dict(free_bytes=fs.f_bavail*fs.f_frsize,free_inodes=fs.f_favail,
        ram_available_bytes=ram,scratch_bytes=scratch,retained_bytes=retained)


def seal(context):
    if context.lane.exists() or time.time()+60>=DEADLINE:
        raise ValueError("fresh unexpired lineage source lane required")
    reused=reuse()
    names=subprocess.check_output(["git","ls-files","--cached","--others","--exclude-standard","-z","--",
        "src","rust","tools/q121_runtime",*TESTS,"tools/check_module_architecture.py",
        "contracts/module_ownership.json","pyproject.toml","uv.lock",
        "docs/upgrades/q121-16/WFO_PHYSICAL_LINEAGE_SOURCE_ADMISSION.md",RECOVERY],cwd=ROOT).decode().split("\0")
    pins={name:q.digest(ROOT/name) for name in names if name and (ROOT/name).is_file()}
    for folder in (PARENT,PREVIOUS):
        for path in folder.rglob("*"):
            if path.is_file() and not path.is_relative_to(folder/"scratch"):
                pins[str(path.relative_to(ROOT))]=q.digest(path)
    if not all(name in pins for name in TESTS):raise ValueError("complete lineage test roster required")
    before=resources(context,entry=True)
    subprocess.run(["git","check-ignore","-q",str(context.lane.relative_to(ROOT))],cwd=ROOT,check=True)
    context.lane.mkdir(parents=True)
    q.save(context.lane/"seal.json",dict(schema="quantbt.q121167.physical_lineage_source.v1",pins=pins,
        start=time.time(),deadline=DEADLINE,first_main_read="2026-11-15T06:43:48Z",
        runtime=dict(interpreter=str(Path(context.python).resolve()),python_version=sys.version),
        commands={name:context.command(name) for name in ORDER},tests=context.tests,
        original_test_files=TESTS,reused_nodes=len(reused["passed_node_ids"]),resources=before,
        limits=dict(command_seconds=600,rss_bytes=512*1024**2,scratch_bytes=64*1024**2,
            retained_bytes=32*1024**2),cleanup_inventory=[str(p.relative_to(ROOT)) for p in context.roots],
        financial_invocations=0,optimizer_proposals=0,full_study_qualification=False))
    return dict(status="SEALED_PHYSICAL_LINEAGE_SOURCE",pins=len(pins),resources=before)


def worker(context,name):
    from .joint166_full_inputs import isolated_packages
    from .joint166_source_boundary import SourceExecutionBoundary,execution_name
    from .packet_a_source import NoNative,no_runtime_io,IO_DENIALS
    verify(context)
    isolated_packages(ROOT)
    allowed={"quantbt.walkforward","quantbt.backends._financial_callback",
        "quantbt.backends.financial_wfo_policy"}
    def permitted(fullname):
        return fullname in allowed or fullname.startswith("quantbt.optimization.")
    class Boundary(SourceExecutionBoundary):
        def find_spec(self,fullname,path=None,target=None):
            return None if permitted(fullname) else super().find_spec(fullname,path,target)
        def verify_loaded(self):
            for module_name,module in tuple(sys.modules.items()):
                if execution_name(module_name) and not permitted(module_name) and getattr(module,"__file__",None):
                    raise ValueError("unexpected lineage source execution import: "+module_name)
    native,execution,denied=NoNative(),Boundary(),[]
    sys.meta_path[:0]=[native,execution]
    def guard(frame,event,arg):
        if event=="call" and frame.f_globals.get("__name__","").startswith("quantbt.") and frame.f_code.co_name in {
            "simulate","backtest","optimize_params","run_financial_replay","run_native_financial_orders",
            "run_native_financial_replay","_feedback_execution","execute_window","execute_financial_window",
            "full_report","render_domain_view"}:
            denied.append(frame.f_code.co_name)
            raise ValueError("lineage cold proof cannot execute an account/optimizer")
    sys.setprofile(guard)
    try:
        # Numba's existing shared-library initialization is not account work.
        # Keep native/account/import guards active while warming that dependency.
        import numba
        sys.addaudithook(no_runtime_io)
        if name!="pure":raise ValueError("only pure lineage worker registered")
        from .packet_native.worker import pure
        return pure(context)
    finally:
        sys.setprofile(None)
        execution.verify_loaded()
        q.save(context.lane/"commands"/name/"boundary.json",dict(native=native.denied,
            execution=execution.denied,execution_calls=denied,io=IO_DENIALS))
        if native.denied or execution.denied or denied or IO_DENIALS:
            raise ValueError("physical lineage source boundary violated")


if __name__=="__main__":
    context=Context()
    if sys.argv[1]=="worker":raise SystemExit(worker(context,sys.argv[2]))
    if sys.argv[1]=="seal":value=seal(context)
    else:
        from .controller_native import run
        from .domains166_signal import run_guarded
        run.ORDER,run.WITNESSES,run.verify,run.resources,run.spent=ORDER,(),verify,resources,spent
        run.available_seconds=lambda c:min(180,600-spent(c)-60,verify(c)["deadline"]-time.time()-30)
        value=run_guarded(lambda:run.run(sys.argv[1],context))
    print(json.dumps(value,sort_keys=True),flush=True)
    raise SystemExit(value["status"].startswith("FAIL"))
