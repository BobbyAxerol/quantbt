"""Approved package-metadata recovery, preserving partial PASS and original FAIL."""
import ast
import json
import os
import signal
import subprocess
import sys
import time

from . import controller_fixed_source as lane
from . import controller_controls_source as base
from . import packet_a_source as owner
from .owner import runtime_owner

ROOT, PARENT = lane.ROOT, lane.PARENT
OLD = lane.LANE
LANE = PARENT / "controller-fixed-profile-09"
SCRATCH = LANE / "scratch"
OLD_ENTRY_SHA = "5e49679c1d6edd58a3551cbe4bd3e390f1ad1ddabc6b68e4b7ec099d339e7e33"
CHANGED = {
    "tools/q121_runtime/controller_route_custody.py":"controller_route_custody.original.py",
    "tests/q12116/test_controller_route_custody.py":"test_controller_route_custody.original.py",
}
TESTS = ("tests/q12116/test_controller_route_custody.py",)
REGISTRATION = "docs/upgrades/q121-16/PACKET_B_FIXED_PROFILE_METADATA_SUCCESSOR.md"
BASE_RESOURCES = lane.BASE_RESOURCES


def predecessor():
    lane.prior.verify()
    if owner.digest(OLD/"entry.json") != OLD_ENTRY_SHA:
        raise ValueError("fixed-profile08 entry identity changed")
    entry = json.loads((OLD/"entry.json").read_bytes())
    for name,digest in entry["pins"].items():
        path = OLD/CHANGED[name] if name in CHANGED else ROOT/name
        if not path.is_file() or path.is_symlink() or owner.digest(path) != digest:
            raise ValueError("unapproved source delta or predecessor invalidation: " + name)
    return entry


def verify():
    predecessor()
    entry = json.loads((LANE/"entry.json").read_bytes())
    for name,digest in entry["pins"].items():
        path = ROOT/name
        if not path.is_file() or path.is_symlink() or owner.digest(path) != digest:
            raise ValueError("metadata successor source/evidence invalidation: " + name)
    return entry


def resources():
    row = BASE_RESOURCES()
    new = row["retained_bytes"]+base.allocated(OLD)
    combined = new+sum(base.allocated(PARENT/name) for name in lane.OLD_LANES)
    if new > 8*1024**2 or combined > 16*1024**2:
        raise RuntimeError("METADATA_SUCCESSOR_RETAINED_GUARD")
    return row | dict(grant_retained_bytes=new,combined_retained_bytes=combined)


def configure():
    base.LANE,base.SCRATCH,base.START,base.DEADLINE = LANE,SCRATCH,lane.START,lane.DEADLINE
    base.TESTS,base.resources = TESTS,resources
    base.configure()
    owner.verify = verify


def seal():
    if LANE.exists() or time.time()+480 >= lane.DEADLINE:
        raise ValueError("fresh metadata successor before original deadline required")
    predecessor()
    old = ast.parse((OLD/CHANGED["tools/q121_runtime/controller_route_custody.py"]).read_text())
    current = ast.parse((ROOT/"tools/q121_runtime/controller_route_custody.py").read_text())
    old_functions = {n.name:ast.dump(n) for n in old.body if isinstance(n,ast.FunctionDef)}
    new_functions = {n.name:ast.dump(n) for n in current.body if isinstance(n,ast.FunctionDef)}
    if old_functions.keys() != new_functions.keys() or any(old_functions[n] != new_functions[n]
            for n in old_functions if n != "authored_adapter"):
        raise ValueError("metadata recovery touched another source function")
    records = json.loads((OLD/"pure-nodes.json").read_bytes())["results"]
    passed = sorted({r["nodeid"] for r in records if r["when"] == "call" and r["outcome"] == "passed"})
    failed = [r for r in records if r["when"] == "call" and r["outcome"] == "failed"]
    if len(passed) != 53 or len(failed) != 1 or any(not n.startswith(
            "tests/q12116/test_controller_fixed_profile.py::") for n in passed):
        raise ValueError("exact53 unaffected PASS and one retained failure required")
    if any(len([r for r in records if r["nodeid"] == n]) != 3 or any(
            r["outcome"] != "passed" for r in records if r["nodeid"] == n) for n in passed):
        raise ValueError("complete predecessor PASS stages required")
    receipts = {p.parent.name:json.loads(p.read_bytes()) for p in OLD.glob("commands/*/receipt.json")}
    for kind,row in receipts.items():
        if row["log_sha256"] != owner.digest(OLD/"commands"/kind/"command.log"):
            raise ValueError("predecessor log identity changed")
    if receipts["collect"]["returncode"] != 0 or receipts["pure"]["returncode"] != 1:
        raise ValueError("exact partial predecessor disposition")
    debit = 45+sum(r["elapsed_seconds"] for r in receipts.values())
    before = resources()
    if before["grant_retained_bytes"]+2*1024**2 > 8*1024**2:
        raise ValueError("full2MiB successor forecast required")
    names = ("tools/q121_runtime/controller_fixed_profile.py", "tools/q121_runtime/controller_fixed_source.py",
        "tools/q121_runtime/controller_fixed_successor.py", *CHANGED, *TESTS, REGISTRATION)
    paths = set(names) | {str(p.relative_to(ROOT)) for p in OLD.rglob("*")
                         if p.is_file() and not p.is_relative_to(OLD/"scratch")}
    subprocess.run(["git","check-ignore","-q",str(LANE.relative_to(ROOT))],cwd=ROOT,check=True)
    owner.save(LANE/"entry.json",dict(schema="quantbt.fixed_profile_metadata_successor.v1",
        started_utc=lane.START,deadline_utc=lane.END,predecessor_entry_sha256=OLD_ENTRY_SHA,
        pins={n:owner.digest(ROOT/n) for n in sorted(paths)},
        reused_prior_nodes=802,reused_partial_nodes=passed,current_reused_nodes=855,
        original_failure_retained=True,prior_debit_seconds=debit,metadata_allowance_seconds=20,
        tests=TESTS,expected_fresh_nodes=10,resources=before,
        limits=dict(command_seconds=600,rss_bytes=512*1024**2,scratch_bytes=64*1024**2,
            grant_retained_bytes=8*1024**2,combined_retained_bytes=16*1024**2),
        native_execution_authorized=False))
    verify()
    return dict(status="SEALED_METADATA_SUCCESSOR",reused_nodes=855,expected_fresh_nodes=10,prior_debit_seconds=debit)


def worker(kind):
    verify()
    lane.prior.bootstrap()
    if kind in ("pure","architecture"):
        return owner.worker(kind)
    boundary = owner.NoNative()
    sys.meta_path.insert(0,boundary)
    sys.addaudithook(owner.no_runtime_io)
    if kind == "collect":
        import pytest
        class Collection:
            def pytest_collection_finish(self,session):
                self.nodes = [item.nodeid for item in session.items]
        collection = Collection()
        code = pytest.main(["-q","--collect-only","--noconftest","-p","no:cacheprovider",*TESTS],plugins=[collection])
        nodes = getattr(collection,"nodes",[])
        owner.save(LANE/"collection.json",dict(exitstatus=int(code),nodes=nodes))
        if code or len(nodes) != 10 or len(set(nodes)) != 10:
            raise ValueError("exact10 successor nodes required")
    else:
        lane.LANE = LANE
        lane.export()
        code = 0
    if boundary.denied or owner.IO_DENIALS:
        raise RuntimeError("SUCCESSOR_BOUNDARY_DENIAL")
    verify()
    return int(code)


def command(kind):
    entry = verify()
    past = {p.parent.name:json.loads(p.read_bytes()) for p in LANE.glob("commands/*/receipt.json")}
    if any(r["returncode"] or r["guard_failure"] for r in past.values()):
        raise RuntimeError("FAIL_RETAINED_NO_AUTOMATIC_RETRY")
    prerequisite = {"pure":"collect","export":"pure","architecture":"export"}.get(kind)
    if prerequisite and prerequisite not in past:
        raise ValueError("metadata successor prerequisite missing")
    timeout = {"collect":20,"pure":180,"export":180,"architecture":30}[kind]
    debit = entry["prior_debit_seconds"]+20+sum(r["elapsed_seconds"] for r in past.values())
    if debit+timeout+30 > 600 or time.time()+timeout+30 >= lane.DEADLINE:
        raise RuntimeError("SUCCESSOR_ORIGINAL_TIME_BUDGET")
    out = LANE/"commands"/kind
    out.mkdir(parents=True,exist_ok=False)
    SCRATCH.mkdir(parents=True,exist_ok=True)
    argv = [sys.executable,"-B","-m",__spec__.name,"worker",kind]
    owner.save(out/"intent.json",dict(argv=argv,timeout_seconds=timeout,prior_debit_seconds=debit))
    env = dict(os.environ,PYTHONNOUSERSITE="1",PYTHONDONTWRITEBYTECODE="1",PYTHONPATH=str(ROOT),
        PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",TMPDIR=str(SCRATCH),OMP_NUM_THREADS="1",
        OPENBLAS_NUM_THREADS="1",MKL_NUM_THREADS="1",NUMBA_NUM_THREADS="1")
    for name in ("PYTEST_ADDOPTS","PYTEST_PLUGINS"):
        env.pop(name,None)
    start,peak,child,code,failure = time.monotonic(),0,None,-1,None
    try:
        with runtime_owner(ROOT/".maturin/q121-runtime-owner.lock",phase="Q121-16.6-fixed-metadata",
                           command=argv,inherit_to_child=True) as lock:
            resources()
            with (out/"command.log").open("xb") as stream:
                child = subprocess.Popen(argv,cwd=ROOT,env=env,stdout=stream,stderr=subprocess.STDOUT,
                    start_new_session=True,pass_fds=(lock["lock_fd"],))
                while child.poll() is None:
                    peak = max(peak,owner.owned_rss(os.getpid()))
                    resources()
                    if peak > 512*1024**2 or time.monotonic()-start >= timeout or time.time() >= lane.DEADLINE:
                        raise RuntimeError("SUCCESSOR_RSS_OR_TIME_GUARD")
                    time.sleep(.05)
                code = child.wait()
            verify()
    except BaseException as error:
        failure = f"{type(error).__name__}: {error}"
        if child is not None:
            if child.poll() is None:
                os.killpg(child.pid,signal.SIGKILL)
            code = child.wait()
    row = dict(returncode=code,guard_failure=failure,elapsed_seconds=time.monotonic()-start,
        peak_owned_rss_bytes=peak,prior_debit_seconds=debit,native_imports=0,financial_accounts=0,
        log_sha256=owner.digest(out/"command.log") if (out/"command.log").is_file() else None)
    owner.save(out/"receipt.json",row)
    return row


def cleanup():
    import shutil
    from .cleanup import host_owners
    verify()
    roots = (OLD/"scratch",SCRATCH)
    destination = LANE/"host-cleanup.json"
    if destination.exists():
        raise ValueError("create-only successor cleanup receipt")
    for root in roots:
        if root.is_symlink() or root.resolve() != root:
            raise ValueError("exact registered scratch roots required")
        subprocess.run(["git","check-ignore","-q",str(root.relative_to(ROOT))],cwd=ROOT,check=True)
    pins = dict(verify()["pins"])
    pins.update({str(p.relative_to(ROOT)):owner.digest(p) for p in LANE.rglob("*")
                 if p.is_file() and not p.is_relative_to(SCRATCH)})
    owner.save(LANE/"cleanup-protected.json",pins)
    before,start = resources(),time.monotonic()
    with runtime_owner(ROOT/".maturin/q121-runtime-owner.lock",phase="Q121-16.6-fixed-cleanup",
                       command=[__file__,"cleanup"]):
        checked,busy = host_owners(roots)
        if busy:
            raise ValueError("scratch still has host owners: " + repr(busy))
        files,links = {},{}
        for root in roots:
            for path in root.rglob("*"):
                name = str(path.relative_to(ROOT))
                if path.is_symlink():
                    if not path.resolve(strict=True).is_relative_to(root):
                        raise ValueError("external scratch symlink not admitted")
                    links[name] = os.readlink(path)
                elif path.is_file():
                    files[name] = owner.digest(path)
        removed = sum(base.allocated(root) for root in roots)
        owner.save(LANE/"scratch-inventory.json",dict(roots=[str(r.relative_to(ROOT)) for r in roots],
            files=files,symlinks=links,allocated_bytes=removed,host_pids_checked=checked))
        for name in links:
            (ROOT/name).unlink()
        for root in roots:
            if root.exists():
                shutil.rmtree(root)
        for name,digest in pins.items():
            if not (ROOT/name).is_file() or owner.digest(ROOT/name) != digest:
                raise ValueError("cleanup protected hash changed: " + name)
        verify()
        after = resources()
        result = dict(status="PASS_HOST_VERIFIED_CLEANUP",host_pids_checked=checked,busy=busy,
            roots=[str(r.relative_to(ROOT)) for r in roots],protected_files=len(pins),
            protected_hashes_unchanged=True,source_copies_and_original_fail_retained=True,
            symlinks_unlinked_without_following=len(links),scratch_files=len(files),
            allocated_scratch_bytes_removed=removed,scratch_remaining_bytes=sum(base.allocated(r) for r in roots),
            observed_free_delta_bytes=after["free_bytes"]-before["free_bytes"],before=before,after=after,
            elapsed_seconds=time.monotonic()-start,native_accounts=0)
        owner.save(destination,result)
    return result


def main():
    configure()
    action = sys.argv[1]
    if action == "worker":
        return worker(sys.argv[2])
    if action == "cleanup":
        row = cleanup()
    else:
        row = seal() if action == "seal" else command(action)
    print(json.dumps(row,sort_keys=True))
    return int(bool(row.get("returncode") or row.get("guard_failure")))


if __name__ == "__main__":
    raise SystemExit(main())
