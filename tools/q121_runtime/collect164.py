"""Admitted first archive tranche; immutable raw custody, no financial runs."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import time

from .collection164_archives import archive_objects, collect_archives
from .collection164_http import CollectionSession, save
from .discovery_readback import readback
from .owner import runtime_owner

ROOT = Path(__file__).resolve().parents[2]
LANE = ROOT/".maturin/q121-16-4/attempt-001"


class CollectionDeadline(RuntimeError):
    """Whole-job stop, not a swallowed/retriable network timeout."""


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    path = ROOT/"docs/upgrades/q121-16-4/collection_admission.json"
    plan = json.loads(path.read_bytes())
    if (plan["additional_maximum_requests"] != 192 or plan["additional_maximum_body_bytes"] != 32*1024**2
            or plan["automatic_retry"] is not False or plan["automatic_redirect"] is not False
            or plan["credentials"] != "FORBIDDEN" or plan["status"] != "OWNER_APPROVED_NOT_YET_EXECUTED"):
        raise ValueError("exact owner collection admission required")
    if sha(ROOT/plan["discovery_receipt"]) != plan["discovery_receipt_sha256"]:
        raise ValueError("original discovery receipt changed")
    previous = readback()
    if previous["request_budget"]["used"] != 32 or previous["request_budget"]["body_bytes_read"] != 558326:
        raise ValueError("prior discovery cost cannot be reset")
    fs = os.statvfs(ROOT)
    ram = next(int(x.split()[1])*1024 for x in Path("/proc/meminfo").read_text().splitlines() if x.startswith("MemAvailable:"))
    if (fs.f_bavail*fs.f_frsize < 5*1024**3+64*1024**2 or fs.f_favail < 10000 or ram < 512*1024**2):
        raise ValueError("collection resource admission failed")
    output = LANE/"collection-01"
    if output.exists() or any(p.is_symlink() for p in (output, *output.parents)):
        raise ValueError("fresh canonical output only; no automatic restarted collection")
    members = [path, Path(__file__), ROOT/"tools/q121_runtime/collection164_http.py",
        ROOT/"tools/q121_runtime/collection164_archives.py", ROOT/"tools/q121_runtime/wfo163_data.py",
        ROOT/"tools/q121_runtime/wfo163_market.py", ROOT/plan["discovery_receipt"]]
    pins = {str(p.relative_to(ROOT)): sha(p) for p in members}
    with runtime_owner(ROOT/".maturin/q121-runtime-owner.lock", phase="q121-16-4-collection", command=[__file__]):
        output.mkdir()
        save(output/"entry.json", dict(source_pins=pins, admission=plan,
            prospective_objects=archive_objects(), financial_executions=0, optimizer_attempts=0))
        session, catalog, error = CollectionSession(output), [], None
        started = time.monotonic()
        def deadline(_signum, _frame):
            raise CollectionDeadline("registered1800secondcollectiondeadline;noautomaticretry")
        old = signal.signal(signal.SIGALRM, deadline)
        signal.alarm(1800)
        try:
            collect_archives(session, catalog)
        except Exception as exc:
            error = dict(type=type(exc).__name__, message=str(exc))
        finally:
            signal.alarm(0); signal.signal(signal.SIGALRM, old)
            same = all(sha(ROOT/name) == value for name, value in pins.items())
            peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024
            status = ("COLLECTION_COMPLETE_NOT_FINANCIAL_ADMITTED" if error is None
                and session.requests == 144 and len(catalog) == 72 and same and peak <= 2*1024**3 else "FAIL_RETAINED")
            result = dict(schema="quantbt.q121164.collection.v1", status=status, error=error,
                collection_requests=session.requests, collection_body_bytes=session.body_bytes,
                total_requests_with_discovery=32+session.requests,
                total_body_bytes_with_discovery=558326+session.body_bytes,
                remaining_collection_requests=192-session.requests,
                remaining_collection_body_bytes=32*1024**2-session.body_bytes,
                objects=session.rows, archive_catalog=catalog, source_unchanged=same,
                seconds=time.monotonic()-started, peak_rss_bytes=peak,
                financial_executions=0, optimizer_attempts=0, retries=0, redirects=0,
                scientific_admission="NOT_GRANTED_BY_COLLECTION", automatic_resume="FORBIDDEN")
            save(output/"collection.json", result)
        print(json.dumps({k:v for k,v in result.items() if k not in ("objects", "archive_catalog")}), flush=True)
        return 0 if status != "FAIL_RETAINED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
