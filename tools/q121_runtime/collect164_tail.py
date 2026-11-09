"""Execute only a frozen static registry within the original collection grant."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import signal
import time

from .collect164 import CollectionDeadline
from .collection164_chain import usage
from .collection164_http import CollectionSession, save, validate_object
from .owner import runtime_owner

ROOT = Path(__file__).resolve().parents[2]
LANE = ROOT/".maturin/q121-16-4/attempt-001"


def main():
    parser = argparse.ArgumentParser(description=__doc__);parser.add_argument("--registry", type=Path, required=True)
    path = parser.parse_args().registry.resolve()
    match = re.fullmatch(r"collection_tail_(\d\d)\.json", path.name)
    if path.parent != ROOT/"docs/upgrades/q121-16-4" or match is None or int(match[1]) < 3:
        raise ValueError("only a phase-owned prospective tail registry is allowed")
    plan = json.loads(path.read_bytes())
    prior, count, size, pins = usage(ROOT, plan["previous_receipts"])
    specs = plan["objects"]
    if (plan["schema"] != "quantbt.q121164.static_tail.v1" or not specs
            or count+len(specs) > 192 or size+sum(r["maximum_bytes"] for r in specs) > 32*1024**2
            or len(plan["previous_receipts"])+1 != int(match[1])):
        raise ValueError("tail registry exceeds the unchanged owner collection budget")
    for row in specs:validate_object(row)
    if len({r["id"] for r in prior+specs}) != len(prior)+len(specs) or len({r["url"] for r in prior+specs}) != len(prior)+len(specs):
        raise ValueError("tail cannot retry an already observed object/URL")
    fs = os.statvfs(ROOT)
    ram = next(int(s.split()[1])*1024 for s in Path("/proc/meminfo").read_text().splitlines() if s.startswith("MemAvailable:"))
    if fs.f_bavail*fs.f_frsize < 5*1024**3+64*1024**2 or fs.f_favail < 10000 or ram < 512*1024**2:
        raise ValueError("tail resource admission failed")
    output = LANE/("collection-"+match[1])
    if output.exists() or any(p.is_symlink() for p in (output, *output.parents)):
        raise ValueError("fresh immutable tail output required")
    for p in (path, Path(__file__), ROOT/"tools/q121_runtime/collection164_chain.py", ROOT/"tools/q121_runtime/collection164_http.py"):
        pins[str(p.relative_to(ROOT))] = hashlib.sha256(p.read_bytes()).hexdigest()
    with runtime_owner(ROOT/".maturin/q121-runtime-owner.lock", phase="q121-16-4-static-tail", command=[str(path)]):
        output.mkdir();save(output/"entry.json", dict(source_pins=pins, registry=plan, previous_requests=count, previous_body_bytes=size))
        session = CollectionSession(output, prior_requests=count, prior_body_bytes=size, prior_objects=prior)
        error, started = None, time.monotonic()
        def deadline(_number, _frame):raise CollectionDeadline("boundedtaildeadline;noautomaticretry")
        old=signal.signal(signal.SIGALRM, deadline);signal.alarm(1800)
        try:
            for row in specs:session.fetch(row)
        except Exception as exc:error=dict(type=type(exc).__name__, message=str(exc))
        finally:
            signal.alarm(0);signal.signal(signal.SIGALRM, old)
            same=all(hashlib.sha256((ROOT/n).read_bytes()).hexdigest()==v for n,v in pins.items())
            peak=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024
            status="COLLECTION_COMPLETE_NOT_FINANCIAL_ADMITTED" if error is None and same and len(session.rows)==len(specs) and peak<=2*1024**3 else "FAIL_RETAINED"
            receipt=dict(schema="quantbt.q121164.static_tail_collection.v1", status=status,error=error,
                collection_requests=session.requests,collection_body_bytes=session.body_bytes,
                total_requests_with_discovery=32+session.requests,total_body_bytes_with_discovery=558326+session.body_bytes,
                remaining_collection_requests=192-session.requests,remaining_collection_body_bytes=32*1024**2-session.body_bytes,
                objects=session.rows,source_unchanged=same,seconds=time.monotonic()-started,peak_rss_bytes=peak,
                financial_executions=0,optimizer_attempts=0,retries=0,redirects=0,financial_admission="NOT_GRANTED")
            save(output/"collection.json",receipt)
        print(json.dumps({k:v for k,v in receipt.items() if k!="objects"}),flush=True)
        return 0 if status!="FAIL_RETAINED" else 1


if __name__=="__main__":raise SystemExit(main())
