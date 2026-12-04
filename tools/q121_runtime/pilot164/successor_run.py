"""Monitored commands for the four-case grant; child reuses the public worker."""
import argparse
import json
import os
import signal
import subprocess
import sys
import time

from . import successor as c
from .. import qualify as q
from ..owner import runtime_owner


def main(*, owner=c, child_module=None):
    c = owner
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("role", choices=("pure", "recover", "restore", "probe", "case", "cold"))
    parser.add_argument("--name", required=True)
    parser.add_argument("--case", choices=c.SELECTED)
    args = parser.parse_args()
    c.validate_command(args.role,args.name)
    with runtime_owner(c.ROOT/".maturin/q121-runtime-owner.lock", phase=getattr(c,"OWNER_PHASE","q121164-four-pilot"),
                       command=sys.argv, inherit_to_child=True) as owner:
        c.load_entry()
        if hasattr(c,"before_command"):
            c.before_command(args.role,args.name,args.case)
        before = c.resources(forecast=512*1024)
        if any(json.loads(p.read_text())["status"] != "PASS"
               for p in (c.LANE/"guards").glob("*/receipt.json")):
            raise ValueError("prior failed command stops successor; no automatic retry")
        if args.role == "case":
            for gate in (("pure", "recover", "restore", "probe") if c.RECOVERY else ("pure", "restore", "probe")):
                c.require_gate(gate)
            c.require_case(args.case,current=args.name)
        elif c.RECOVERY and args.role == "restore":
            c.require_gate("pure");c.require_gate("recover")
        elif args.role == "probe" and list((c.LANE/"guards").glob("probe-*")):
            raise ValueError("one zero-account probe only")
        if args.role == "cold" and len(list((c.LANE/"native-session-intents").glob("*.json"))) != c.MAX_CALLS:
            raise ValueError("all unspent accounts required for final cold gate")
        out = c.LANE/"guards"/args.name;out.mkdir(parents=True, exist_ok=False)
        env = {k:v for k,v in os.environ.items() if not k.startswith(("Q121_", "QUANTBT_"))
            and k not in ("PYTHONPATH", "PYTHONHOME", "PYTEST_ADDOPTS", "PYTEST_PLUGINS")}
        env.update(PYTHONPATH=str(c.ROOT/"src")+os.pathsep+str(c.ROOT),
            PYTHONDONTWRITEBYTECODE="1", PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",
            OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1",
            NUMBA_NUM_THREADS="1", NUMEXPR_NUM_THREADS="1", RAYON_NUM_THREADS="1",
            Q121_FOUR_PILOT_COMMAND=args.name,
            Q121_U04_U07_CONTEXT=c.CONTEXT_KEY,
            Q121_FOUR_PILOT_OWNER_FD=str(owner["lock_fd"]))
        env.update(getattr(c,"CHILD_ENV",{}))
        c.SCRATCH.mkdir(parents=True, exist_ok=True)
        env.update(TMPDIR=str(c.SCRATCH), NUMBA_CACHE_DIR=str(c.SCRATCH/"numba"),
            MPLCONFIGDIR=str(c.SCRATCH/"matplotlib"))
        command = [sys.executable, "-B", "-m", child_module or __package__+".successor_run", "--child", *sys.argv[1:]]
        c.save(out/"entry.json", dict(command=command, entry_sha256=c.digest(c.ENTRY), resources=before))
        start = time.monotonic();peak=0;reason=None;code=None;process=None
        try:
            with (out/"command.log").open("x") as log:
                process=subprocess.Popen(command,cwd=c.ROOT,env=env,start_new_session=True,
                    stdout=log,stderr=subprocess.STDOUT,pass_fds=(owner["lock_fd"],))
                while process.poll() is None:
                    peak=max(peak,q.owned_rss(process.pid))
                    c.resources(current=args.name)
                    if peak>2*1024**3 or time.monotonic()-start>min(120,1200-before["charged_command_seconds"]):
                        raise ValueError("owned RSS/time guard")
                    time.sleep(.05)
                code=process.wait()
        except BaseException as error:
            reason=type(error).__name__+":"+str(error)
        finally:
            if process is not None:
                if process.poll() is None:
                    os.killpg(process.pid,signal.SIGTERM)
                    try:process.wait(timeout=5)
                    except subprocess.TimeoutExpired:os.killpg(process.pid,signal.SIGKILL)
                code=process.wait()
        try:
            c.load_entry();after=c.resources(current=args.name)
        except BaseException as error:
            reason=reason or "TERMINAL_CUSTODY_OR_RESOURCE:"+str(error);after=None
        child=c.LANE/"commands"/args.name/"receipt.json"
        child_pass=child.exists() and json.loads(child.read_text())["status"]=="PASS"
        seconds=time.monotonic()-start
        try:c.validate_elapsed(before["charged_command_seconds"],seconds)
        except ValueError as error:reason=reason or str(error)
        receipt=dict(status="PASS" if code==0 and reason is None and child_pass else "FAIL_RETAINED",
            exit_code=code,stop_reason=reason,seconds=seconds,
            observed_tree_peak_rss_bytes=peak,resources_before=before,resources_after=after,
            entry_sha256=c.digest(c.ENTRY),child_receipt_sha256=c.digest(child) if child.exists() else None)
        c.save(out/"receipt.json",receipt);print(json.dumps(receipt,sort_keys=True))
        return 0 if receipt["status"]=="PASS" else 1


if __name__ == "__main__":
    if sys.argv[1:2] == ["--child"]:
        sys.argv.pop(1)
        from .worker import main as run_worker, TESTS
        extra=("tests/tools/test_u04_u07_committed.py",) if c.RECOVERY else ()
        raise SystemExit(run_worker(owner=c,tests=(*TESTS,"tests/tools/test_u04_u07_successor.py",*extra)))
    raise SystemExit(main())
