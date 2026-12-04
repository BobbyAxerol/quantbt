"""Serial owner for nine gated long campaigns; no retry or extra execution."""
import argparse
import hashlib
import json
import os
import signal
import subprocess
import sys
import time

from . import qualify as q
from .owner import runtime_owner

ROOT=q.ROOT
LANE=ROOT/".maturin/q121-16-4/attempt-001"
QUEUE=LANE/"long-campaign"
SCRATCH=LANE/"scratch"
ADMISSION=ROOT/"docs/upgrades/q121-16-4/long_campaign_admission.json"
PYTHON="/root/bobby/pool_alpha/.venv/bin/python"


def used_seconds():
    used=0.
    for path in sorted((QUEUE/"commands").glob("*/entry.json")):
        receipt=path.with_name("receipt.json")
        if not receipt.exists():raise ValueError("nonterminal prior long owner")
        used+=json.loads(receipt.read_bytes())["wall_seconds"]
    return used


def resources(grant, *, forecast=False):
    fs=os.statvfs(ROOT)
    from pathlib import Path
    ram=next(int(s.split()[1])*1024 for s in Path("/proc/meminfo").read_text().splitlines() if s.startswith("MemAvailable:"))
    retained=q.retained_bytes(LANE)
    if (fs.f_bavail*fs.f_frsize<grant["minimum_disk_reserve_bytes"]+(grant["incremental_peak_forecast_bytes"] if forecast else 0)
            or fs.f_favail<grant["minimum_free_inodes"] or ram<grant["minimum_available_ram_bytes"]
            or retained>grant["maximum_retained_bytes"] or q.scratch_bytes(SCRATCH)>grant["maximum_scratch_bytes"]):
        raise ValueError("long campaign resource guard")
    return dict(free_bytes=fs.f_bavail*fs.f_frsize,free_inodes=fs.f_favail,available_ram_bytes=ram,retained_bytes=retained)


def commands(role,out):
    base=[PYTHON,"-B","-m"]
    if role=="tests":
        return base+["pytest","-q","-p","no:cacheprovider","--basetemp="+str(SCRATCH/"long-campaign-pytest/fixtures"),
            "--junitxml="+str(out/"junit.xml"),"tests/tools/test_campaign164_history.py","tests/tools/test_campaign164_packet.py",
            "tests/tools/test_campaign164_policy.py","tests/tools/test_campaign164_combined_oracle.py","tests/tools/test_family164_oracle.py",
            "tests/tools/test_campaign164_loan.py","tests/tools/test_pilot164_packet.py","tests/tools/test_campaign164_guard.py",
            "tests/tools/test_campaign164_metrics.py","tests/tools/test_campaign164_store.py"]
    if role=="preflight":return base+["tools.q121_runtime.campaign164_admit","--output",str(out/"gate.json")]
    if role=="restore":return base+["tools.q121_runtime.observation164_candidate","--restore"]
    if role=="finance":return base+["tools.q121_runtime.campaign164_execute"]
    if role=="readback":return base+["tools.q121_runtime.campaign164_readback","--output",str(out/"cold.json")]
    raise ValueError("unregistered long command")


def main():
    started=time.monotonic()
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name",required=True)
    parser.add_argument("--role",choices=("tests","preflight","restore","finance","readback"),required=True)
    args=parser.parse_args()
    if not args.name.replace("-","").isalnum():raise ValueError("safe fresh name required")
    grant=json.loads(ADMISSION.read_bytes())
    if grant["status"]!="OWNER_APPROVED_CONDITIONAL_ON_PREFLIGHT":raise ValueError("explicit long grant required")
    with runtime_owner(ROOT/".maturin/q121-runtime-owner.lock",phase="q121-16-4-long",command=sys.argv,inherit_to_child=True) as owner:
        admission=resources(grant,forecast=True);remaining=grant["maximum_queue_seconds"]-used_seconds()
        if remaining<=0:raise ValueError("long aggregate budget exhausted")
        if args.role in ("finance","readback"):
            # A failed financial parent/unknown owner cannot be retried by a new name.
            for entry in (QUEUE/"commands").glob("*/entry.json"):
                if json.loads(entry.read_bytes())["role"]=="finance":
                    path=entry.with_name("receipt.json")
                    if not path.exists() or json.loads(path.read_bytes())["status"]!="PASS":
                        raise ValueError("prior finance guard incomplete/failed; owner review needed")
            if args.role=="finance" and (QUEUE/"native-session-intents").exists():
                raise ValueError("long finance already attempted; no restart/retry")
            if args.role=="finance":
                seal=json.loads((QUEUE/"admission.json").read_bytes())
                gate=ROOT/seal["receipt"]
                parent=json.loads(gate.with_name("receipt.json").read_bytes())
                if (seal["status"]!="PASS_LONG_SOURCE_OUTPUT_ACCOUNTING_PREFLIGHT"
                        or seal["receipt_sha256"]!=q.digest(gate) or parent["status"]!="PASS"
                        or not parent["source_unchanged"]):raise ValueError("preflight parent did not pass")
        out=QUEUE/"commands"/args.name;out.mkdir(parents=True,exist_ok=False)
        command=commands(args.role,out)
        temporary=SCRATCH/"long-campaign-pytest";temporary.mkdir(parents=True,exist_ok=True)
        env=dict(os.environ,PYTHONPATH=str(ROOT/"src"),PYTHONDONTWRITEBYTECODE="1",OMP_NUM_THREADS="1",MKL_NUM_THREADS="1",
            OPENBLAS_NUM_THREADS="1",NUMBA_NUM_THREADS="1",NUMEXPR_NUM_THREADS="1",TMPDIR=str(temporary),
            NUMBA_CACHE_DIR=str(temporary/"numba"),MPLCONFIGDIR=str(temporary/"matplotlib"),
            HYPOTHESIS_STORAGE_DIRECTORY=str(temporary/"hypothesis"),Q121_LONG_OWNER="APPROVED_SERIAL_GUARD")
        q.LANE=LANE
        pins={n:v for n,v in q.pins().items() if n.startswith(("src/","rust/","tools/"))}
        for p in (ADMISSION,*sorted((ROOT/"tests/tools").glob("test_campaign164_*.py"))):pins[str(p.relative_to(ROOT))]=q.digest(p)
        encoded=(json.dumps(pins,sort_keys=True,indent=2)+"\n").encode();store=QUEUE/"source-manifests";store.mkdir(exist_ok=True)
        source=store/(hashlib.sha256(encoded).hexdigest()+".json")
        if source.exists():
            if source.is_symlink() or source.read_bytes()!=encoded:raise ValueError("source manifest custody")
        else:
            with source.open("xb") as stream:stream.write(encoded)
        if args.role=="finance":
            spec=json.loads((LANE/"native-candidate-observation-v2.json").read_bytes())
            target=SCRATCH/"observation-v2-import"
            build=ROOT/spec["build_receipt"]
            if (q.digest(ROOT/spec["wheel"])!=grant["native_wheel_sha256"]
                    or json.loads(build.with_name("source-pins.json").read_bytes())!=q.pins(rust_only=True)
                    or any(q.digest(target/n)!=d for n,d in spec["files"].items())):raise ValueError("exact source-bound native needed")
            env["PYTHONPATH"]=str(target)+os.pathsep+env["PYTHONPATH"]
            env["Q121_LONG_SOURCE_MANIFEST"]=str(source)
            env["Q121_LONG_PARENT_COMMAND"]=str(out)
        q.save(out/"entry.json",dict(role=args.role,command=command,source_manifest=str(source.relative_to(ROOT)),source_sha256=q.digest(source),
            admission_sha256=q.digest(ADMISSION),remaining_seconds=remaining,**admission))
        peak,scratch_peak,reason=0,0,None
        limit=remaining if args.role=="finance" else min(remaining,600)
        with (out/"command.log").open("x") as log:
            child=subprocess.Popen(command,cwd=ROOT,env=env,start_new_session=True,stdout=log,stderr=subprocess.STDOUT,pass_fds=(owner["lock_fd"],))
            try:
                while child.poll() is None:
                    peak=max(peak,q.owned_rss(child.pid));scratch_peak=max(scratch_peak,q.scratch_bytes(SCRATCH));resources(grant)
                    if peak>grant["maximum_rss_bytes"] or time.monotonic()-started>limit:raise ValueError("RSS/aggregate time guard")
                    active=QUEUE/"active.json"
                    if args.role=="finance" and active.exists():
                        item=json.loads(active.read_bytes())
                        if item["status"]=="RUNNING" and time.monotonic()-item["started_monotonic"]>grant["maximum_session_seconds"]:
                            raise ValueError("per-session time guard")
                    time.sleep(.1)
            except BaseException as error:reason=type(error).__name__+":"+str(error)
            finally:
                if child.poll() is None:
                    os.killpg(child.pid,signal.SIGTERM)
                    try:child.wait(timeout=5)
                    except subprocess.TimeoutExpired:os.killpg(child.pid,signal.SIGKILL)
                code=child.wait()
        unchanged=all(q.digest(ROOT/n)==v for n,v in pins.items())
        try:terminal=resources(grant)
        except ValueError as error:terminal={};reason=reason or str(error)
        receipt=dict(status="PASS" if code==0 and reason is None and unchanged else "FAIL_RETAINED",exit_code=code,
            wall_seconds=time.monotonic()-started,source_unchanged=unchanged,stop_reason=reason,
            peak_tree_rss_bytes=peak,peak_scratch_bytes=scratch_peak,log_sha256=q.digest(out/"command.log"),terminal=terminal)
        q.save(out/"receipt.json",receipt);print(json.dumps(receipt,sort_keys=True))
        return 0 if receipt["status"]=="PASS" else 1


if __name__=="__main__":raise SystemExit(main())
