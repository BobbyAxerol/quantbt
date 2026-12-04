"""Host-verified cleanup of registered Packet B scratch, never old evidence."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time

from .apf166_source import PHASE, ROOT, configure
from . import packet_a_source as owner
from .cleanup import host_owners
from .owner import runtime_owner
from .night165_native import allocated


def cleanup(number):
    start = time.monotonic()
    configure(number)
    owner.verify()
    roots = [PHASE/"scratch"/f"packet-b-source-{n:02d}" for n in range(1, number+1)]
    for n, root in enumerate(roots, 1):
        if not (PHASE/f"packet-b-source-{n:02d}"/"entry.json").is_file():
            raise ValueError("cleanup root has no immutable registration")
        if root.is_symlink() or root.resolve() != root or any(p.is_symlink() for p in root.rglob("*")):
            raise ValueError("unreviewed cleanup symlink/path")
        subprocess.run(["git", "check-ignore", "-q", str(root.relative_to(ROOT))], cwd=ROOT, check=True)
    destination = owner.LANE/"round-cleanup.json"
    if destination.exists():
        raise ValueError("immutable cleanup receipt already exists")
    protected = dict(json.loads((owner.LANE/"entry.json").read_bytes())["pins"])
    for lane in PHASE.glob("packet-b-source-*"):
        for path in lane.rglob("*"):
            if path.is_file():
                protected[str(path.relative_to(ROOT))] = owner.digest(path)
    protected[str(Path(__file__).resolve().relative_to(ROOT))] = owner.digest(Path(__file__))
    owner.save(owner.LANE/"cleanup-protected-pins.json", protected)
    before = owner.resources()
    with runtime_owner(ROOT/".maturin/q121-runtime-owner.lock", phase="Q121-16.6-Packet-B-cleanup",
                       command=[__file__, str(number)]):
        checked, busy = host_owners(roots)
        if busy:
            raise ValueError("active host owners; scratch preserved: " + repr(busy))
        inventory = {str(root.relative_to(ROOT)): dict(
            allocated_bytes=allocated(root),
            files={str(p.relative_to(root)): owner.digest(p) for p in root.rglob("*") if p.is_file()})
            for root in roots}
        for root in roots:
            if root.exists():
                shutil.rmtree(root)
        changed = [n for n, expected in protected.items() if owner.digest(ROOT/n) != expected]
        if changed:
            raise ValueError("protected file changed: " + repr(changed))
        after = owner.resources()
        result = dict(schema="quantbt.packet_b.cleanup.v1", status="PASS_HOST_VERIFIED_CLEANUP",
            host_pids_checked=checked, busy_owners=busy, protected_files=len(protected),
            protected_hashes_unchanged=True, inventory=inventory,
            scratch_remaining_bytes=sum(allocated(root) for root in roots),
            observed_free_delta_bytes=after["free_bytes"]-before["free_bytes"],
            before=before, after=after, elapsed_seconds=time.monotonic()-start,
            account_calls=0, source_only_not_joint_execution_qualification=True)
        owner.save(destination, result)
    return result


if __name__ == "__main__":
    print(json.dumps(cleanup(int(sys.argv[1])), sort_keys=True))
