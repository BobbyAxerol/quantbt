"""Cleanup-only successor; cannot launch tests or financial execution."""
from datetime import datetime, timezone
import hashlib
import json
import subprocess
import sys
import time
from types import SimpleNamespace

from . import preparation as base
from .requests import ROOT

ORIGINAL = base.ORIGINAL_LANE.with_name("packet-a-whole-cold-01")
LANE = ORIGINAL.with_name("packet-a-whole-cleanup-01")
PRIOR = tuple(base.ORIGINAL_LANE.with_name(f"packet-a-public-preparation-{i:02d}") for i in (1, 2, 3))
SOURCE = "tools/q121_runtime/packet_public/whole_run.py"
REGISTRATION = "docs/upgrades/q121-16-5/PACKET_A_CLEANUP_METADATA_RECOVERY.md"
START = int(datetime(2026, 11, 13, 23, 45, 38, tzinfo=timezone.utc).timestamp())
DEADLINE = START+600


def configure():
    base.LANE, base.SCRATCH = LANE, LANE/"scratch"
    base.all_lanes = lambda: (*PRIOR, ORIGINAL, LANE)
    # A distinct owner-approved cleanup clock, never a renewal of source tests.
    base.DEADLINE = DEADLINE


def capture():
    if LANE.exists():
        raise ValueError("create-only cleanup recovery")
    parent = json.loads((ORIGINAL/"entry.json").read_bytes())
    for name, digest in parent["pins"].items():
        if base.q.digest(ROOT/name) != digest:
            raise ValueError("original source changed before capture: "+name)
    subprocess.run(["git", "check-ignore", "-q", str(LANE.relative_to(ROOT))], cwd=ROOT, check=True)
    configure()
    resources = base.resources(full=True)
    LANE.mkdir()
    raw = (ROOT/SOURCE).read_text()
    base.save(LANE/"before.json", dict(path=SOURCE, utf8=raw,
        sha256=parent["pins"][SOURCE], original_entry_sha256=base.q.digest(ORIGINAL/"entry.json"),
        started_at=START, cleanup_deadline=DEADLINE, old_source_deadline=base.START+3600,
        resources=resources))
    return dict(status="BEFORE_IMAGE_SAVED", pins=len(parent["pins"]))


def approved_source():
    before = json.loads((LANE/"before.json").read_bytes())
    parent = json.loads((ORIGINAL/"entry.json").read_bytes())
    if (hashlib.sha256(before["utf8"].encode()).hexdigest() != before["sha256"]
            or before["sha256"] != parent["pins"][SOURCE]
            or base.q.digest(ORIGINAL/"entry.json") != before["original_entry_sha256"]):
        raise ValueError("original source before-image authentication")
    expected = before["utf8"].replace("from types import SimpleNamespace\n", "").replace(
        "p.__spec__ = SimpleNamespace(name=__spec__.name)", "p.__spec__ = __spec__")
    if (ROOT/SOURCE).read_text() != expected:
        raise ValueError("only approved ModuleSpec metadata delta allowed")
    return before


def seal():
    approved_source()
    from ..packet_a_source import NoNative, no_runtime_io
    denied = NoNative()
    sys.meta_path.insert(0, denied)
    sys.addaudithook(no_runtime_io)
    from . import whole_run
    p = whole_run.p
    old = dict(__package__=p.__package__, __spec__=SimpleNamespace(name=p.__spec__.name))
    statement = compile("from ..cleanup import host_owners", "<metadata-import-control>", "exec")
    try:
        exec(statement, old)
    except AttributeError as error:
        if "parent" not in str(error):
            raise
    else:
        raise ValueError("negative import control must reproduce retained failure")
    exec(statement, p.__dict__)
    if (p.__spec__ is not whole_run.__spec__ or p.__spec__.parent != p.__package__
            or not callable(p.host_owners) or denied.denied):
        raise ValueError("real ModuleSpec/relative import/native denial proof")
    configure()
    parent = json.loads((ORIGINAL/"entry.json").read_bytes())
    pins = dict(parent["pins"])
    for name, digest in pins.items():
        if name != SOURCE and base.q.digest(ROOT/name) != digest:
            raise ValueError("unchanged source pin differs: "+name)
    pins[SOURCE] = base.q.digest(ROOT/SOURCE)
    for root in (*PRIOR, ORIGINAL):
        for path in root.rglob("*"):
            if path.is_file() and not path.is_relative_to(root/"scratch"):
                pins[str(path.relative_to(ROOT))] = base.q.digest(path)
    for path in (LANE/"before.json", ROOT/REGISTRATION, ROOT/"tools/q121_runtime/packet_public/whole_cleanup.py"):
        pins[str(path.relative_to(ROOT))] = base.q.digest(path)
    base.resources(full=True)
    base.save(LANE/"entry.json", dict(pins=pins, source_only=False, cleanup_only=True,
        tests_authorized=0, native_accounts_authorized=0, native_imports_authorized=0,
        clock=dict(started_at=START, deadline=DEADLINE, old_source_deadline=base.START+3600),
        import_controls=dict(old_failure_reproduced=True, actual_relative_import="PASS",
            module_spec="REAL_EXISTING_MODULE_SPEC", native_denials=denied.denied),
        old_receipts=base.receipts(), resources=base.resources(full=True)))
    return dict(status="PASS_IMPORT_AND_SUCCESSOR_SEAL", pins=len(pins), tests_rerun=0)


def cleanup():
    approved_source()
    configure()
    base.verify()
    return base.cleanup()


if __name__ == "__main__":
    start = time.monotonic()
    action = sys.argv[1]
    if action not in {"capture", "seal", "cleanup"} or time.time() >= DEADLINE:
        raise ValueError("cleanup-only action/clock")
    result = {"capture": capture, "seal": seal, "cleanup": cleanup}[action]()
    seconds = time.monotonic()-start
    if seconds >= 60:
        raise ValueError("cleanup-only command-time guard")
    result["seconds"] = seconds
    print(json.dumps(result, sort_keys=True))
