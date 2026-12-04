"""Use only the verified remaining collection allowance, never replay finance."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import time

from .collect164 import CollectionDeadline
from .collection164_followup import collect_conventions, collect_deribit, collect_okx
from .collection164_http import CollectionSession, save
from .collection164_prior import prior_usage
from .owner import runtime_owner

ROOT = Path(__file__).resolve().parents[2]
LANE = ROOT/".maturin/q121-16-4/attempt-001"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    path = ROOT/"docs/upgrades/q121-16-4/collection_followup_admission.json"
    plan = json.loads(path.read_bytes())
    prior, pins = prior_usage(ROOT)
    if (sha(ROOT/plan["previous_collection"]) != plan["previous_collection_sha256"]
            or prior["collection_requests"] != plan["previous_requests"]
            or prior["collection_body_bytes"] != plan["previous_body_bytes"]
            or plan["maximum_followup_requests"] != 31):
        raise ValueError("exact approved remaining-budget registry required")
    output = LANE/"collection-02"
    if output.exists() or any(p.is_symlink() for p in (output, *output.parents)):
        raise ValueError("fresh canonical followup only;no automatic retry")
    fs = os.statvfs(ROOT)
    available = next(int(x.split()[1])*1024 for x in Path("/proc/meminfo").read_text().splitlines() if x.startswith("MemAvailable:"))
    if fs.f_bavail*fs.f_frsize < 5*1024**3+64*1024**2 or fs.f_favail < 10000 or available < 512*1024**2:
        raise ValueError("resource admission failed")
    for p in (path, Path(__file__), ROOT/"tools/q121_runtime/collection164_followup.py", ROOT/"tools/q121_runtime/collection164_prior.py"):
        pins[str(p.relative_to(ROOT))] = sha(p)
    with runtime_owner(ROOT/".maturin/q121-runtime-owner.lock", phase="q121-16-4-collection-followup", command=[__file__]):
        output.mkdir()
        save(output/"entry.json", dict(source_pins=pins, registry=plan,
            previous_requests=144, previous_body_bytes=2675955, new_allowance=False))
        session = CollectionSession(output, prior_requests=144, prior_body_bytes=2675955,
            prior_objects=prior["objects"])
        catalog, error, started = {}, None, time.monotonic()
        def deadline(_number, _frame):
            raise CollectionDeadline("registered1800secondfollowupdeadline")
        old = signal.signal(signal.SIGALRM, deadline);signal.alarm(1800)
        try:
            catalog["deribit"] = collect_deribit(session)
            catalog["okx"] = collect_okx(session)
            catalog["conventions"] = collect_conventions(session)
        except Exception as exc:
            error = dict(type=type(exc).__name__, message=str(exc))
        finally:
            signal.alarm(0);signal.signal(signal.SIGALRM, old)
            same = all(sha(ROOT/name) == value for name, value in pins.items())
            peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024
            count = session.requests-144
            status = ("COLLECTION_COMPLETE_NOT_FINANCIAL_ADMITTED" if error is None and same
                and count <= 31 and len(catalog) == 3 and peak <= 2*1024**3 else "FAIL_RETAINED")
            # Decimal source values are rendered as strings; raw JSON remains
            # authoritative. No Timestamp/Decimal receipt failure after finance.
            catalog = json.loads(json.dumps(catalog, default=str, allow_nan=False))
            result = dict(schema="quantbt.q121164.collection_followup.v1", status=status, error=error,
                collection_requests=session.requests, collection_body_bytes=session.body_bytes,
                followup_requests=count, followup_body_bytes=session.body_bytes-2675955,
                total_requests_with_discovery=32+session.requests,
                total_body_bytes_with_discovery=558326+session.body_bytes,
                remaining_collection_requests=192-session.requests,
                remaining_collection_body_bytes=32*1024**2-session.body_bytes,
                objects=session.rows, source_catalog=catalog, source_unchanged=same,
                seconds=time.monotonic()-started, peak_rss_bytes=peak,
                financial_executions=0, optimizer_attempts=0, retries=0, redirects=0,
                data_admission="NOT_GRANTED_BY_HTTP_SUCCESS", automatic_retry="FORBIDDEN")
            save(output/"collection.json", result)
        print(json.dumps({k:v for k,v in result.items() if k not in ("objects", "source_catalog")}), flush=True)
        return 0 if status != "FAIL_RETAINED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
