"""Serial final acceptance owner: pure -> exact stage/probe -> bounded tests."""
import argparse
import json
import os
import signal
import subprocess
import sys
import time

from . import control as c
from ..owner import runtime_owner


def child(kind, args):
    c.entry()
    if kind == "pure":
        import pytest
        code=pytest.main(["-q","--noconftest","-p","no:cacheprovider",*args])
        if any(n.startswith(("_quantbt_native","quantbt.")) for n in sys.modules):
            raise ValueError("pure qualification imported runtime")
        return code
    c.require_gate("pure");c.staging()
    import _quantbt_native as native
    import quantbt
    extension=sys.modules["_quantbt_native._quantbt_native"]
    from pathlib import Path
    if (Path(quantbt.__file__).resolve() != c.ROOT/"src/quantbt/__init__.py"
            or not Path(extension.__file__).resolve().is_relative_to(c.TARGET)
            or c.digest(Path(extension.__file__)) != c.EXTENSION_SHA
            or quantbt.__version__ != "1.2.1" or native.__version__ != "0.4.4"
            or native.api_version() != "0.4" or native.core_abi_version() != "0.5"):
        raise ValueError("actual loaded identity differs")
    if kind == "probe":
        c.save(c.IDENTITY,dict(status="PASS_ZERO_ACCOUNT_LOADED_ORIGIN",extension=extension.__file__,
            extension_sha256=c.EXTENSION_SHA,descriptor=native.q121_boundary_descriptor(),native_accounts=0))
        return 0
    c.require_gate("probe")
    import pytest
    if kind == "collect":
        from quantbt import QuantBTEndpoint
        def denied(*args,**kwargs):
            raise ValueError("collection cannot execute an account")
        QuantBTEndpoint.simulate=denied
        from .plugin import CollectionPlugin
        return pytest.main(["--collect-only","-q","-p","no:cacheprovider",*args],plugins=[CollectionPlugin()])
    c.require_gate("collect")
    from .capture import install
    install()
    from .plugin import EvidencePlugin
    return pytest.main(["-q","-p","no:cacheprovider","--maxfail=1",*args],plugins=[EvidencePlugin()])


def main():
    if sys.argv[1:] == ["--seal"]:
        with runtime_owner(c.ROOT/".maturin/q121-runtime-owner.lock",phase="q121164-final-seal",command=sys.argv):
            c.seal()
        print("PASS final source seal; no native account")
        return 0
    if sys.argv[1:] == ["--stage"]:
        with runtime_owner(c.ROOT/".maturin/q121-runtime-owner.lock",phase="q121164-final-stage",command=sys.argv):
            c.entry();c.require_gate("pure")
            from ..pilot164.artifact import restore
            started=time.monotonic()
            c.save(c.LANE/"restore.json",restore(owner=c))
            c.save(c.LANE/"stage-timing.json",dict(seconds=time.monotonic()-started))
        return 0
    parser=argparse.ArgumentParser()
    parser.add_argument("kind",choices=("pure","probe","collect","tests"))
    parser.add_argument("--name",required=True)
    parser.add_argument("--child",action="store_true")
    options,args=parser.parse_known_args()
    c.validate_args(options.kind,args,options.name)
    if options.child:
        return child(options.kind,args)
    if not options.name.startswith(options.kind+"-") or not options.name.replace("-","").isalnum():
        raise ValueError("explicit immutable command identity required")
    with runtime_owner(c.ROOT/".maturin/q121-runtime-owner.lock",phase="q121164-final",command=sys.argv,inherit_to_child=True) as owner:
        c.entry();before=c.resources(forecast=(256 if options.kind=="tests" else 64)*1024)
        previous=list((c.LANE/"commands").glob("*/receipt.json"))
        if any(json.loads(p.read_text())["status"] != "PASS"
               and json.loads(p.read_text())["entry_sha256"] == c.digest(c.ENTRY) for p in previous):
            raise ValueError("prior failed command stops final grant; preserve and diagnose")
        spent=sum(json.loads(p.read_text())["seconds"] for p in previous)
        if spent >= 1200:
            raise ValueError("final time budget exhausted")
        out=c.LANE/"commands"/options.name;out.mkdir(parents=True,exist_ok=False)
        env={k:v for k,v in os.environ.items() if not k.startswith(("Q121_","QUANTBT_"))
             and k not in {"PYTHONPATH","PYTHONHOME","PYTEST_ADDOPTS","PYTEST_PLUGINS"}}
        env.update(PYTHONPATH=os.pathsep.join((str(c.TARGET),str(c.ROOT/"src"),str(c.ROOT))),
            PYTHONDONTWRITEBYTECODE="1",PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",
            OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1",MKL_NUM_THREADS="1",NUMBA_NUM_THREADS="1",
            NUMEXPR_NUM_THREADS="1",TMPDIR=str(c.SCRATCH),NUMBA_CACHE_DIR=str(c.SCRATCH/"numba"),
            MPLCONFIGDIR=str(c.SCRATCH/"matplotlib"),Q121_FINAL164_ENTRY=c.ENTRY.name,
            Q121_FINAL164_COMMAND=options.name,
            Q121_FINAL_U03_NATIVE="1",
            Q121_FINAL164_OWNER_FD=str(owner["lock_fd"]))
        c.SCRATCH.mkdir(parents=True,exist_ok=True)
        command=[sys.executable,"-B","-m",__package__+".run",options.kind,"--name",options.name,"--child",*args]
        c.save(out/"entry.json",dict(command=command,entry_sha256=c.digest(c.ENTRY),resources=before))
        start=time.monotonic();peak=0;reason=None
        with (out/"command.log").open("x") as log:
            process=subprocess.Popen(command,cwd=c.ROOT,env=env,stdout=log,stderr=subprocess.STDOUT,
                                     start_new_session=True,pass_fds=(owner["lock_fd"],))
            while process.poll() is None:
                peak=max(peak,c.q.owned_rss(process.pid))
                try:c.resources()
                except ValueError:reason="RESOURCE_GUARD"
                if peak>2*1024**3 or time.monotonic()-start>min(120,1200-spent):reason="RESOURCE_OR_TIME_GUARD"
                if reason:
                    try:os.killpg(process.pid,signal.SIGTERM)
                    except ProcessLookupError:pass
                    break
                time.sleep(.1)
            try:code=process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid,signal.SIGKILL);code=process.wait()
        after=None
        try:c.entry();after=c.resources()
        except (ValueError,OSError) as error:reason=reason or "TERMINAL_CUSTODY_OR_RESOURCE:"+str(error)
        receipt=dict(status="PASS" if code==0 and reason is None else "FAIL_RETAINED",exit_code=code,
            stop_reason=reason,seconds=time.monotonic()-start,entry_sha256=c.digest(c.ENTRY),
            log_sha256=c.digest(out/"command.log"),peak_rss_bytes=peak,resources=after)
        c.save(out/"receipt.json",receipt);print(json.dumps(receipt,sort_keys=True))
        return 0 if receipt["status"]=="PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
