"""Host-verified cleanup of only registered grid-tranche test fixtures."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

from . import apf166_grid_source as lane
from . import packet_a_source as owner
from .cleanup import host_owners
from .night165_native import allocated
from .owner import runtime_owner


def cleanup(number):
    start = time.monotonic()
    lane.configure(number)
    owner.verify()
    root = owner.SCRATCH
    if root.is_symlink() or root.resolve() != root:
        raise ValueError("registered scratch root must not be a symlink")
    subprocess.run(["git", "check-ignore", "-q", str(root.relative_to(lane.ROOT))], cwd=lane.ROOT, check=True)
    destination = owner.LANE / "host-cleanup.json"
    if destination.exists():
        raise ValueError("create-only cleanup receipt")
    pins = dict(json.loads((owner.LANE / "entry.json").read_bytes())["pins"])
    pins[str(Path(__file__).relative_to(lane.ROOT))] = owner.digest(Path(__file__))
    for path in owner.LANE.rglob("*"):
        if path.is_file() and not path.is_relative_to(root):
            pins[str(path.relative_to(lane.ROOT))] = owner.digest(path)
    owner.save(owner.LANE / "cleanup-protected.json", pins)
    before = owner.resources()
    with runtime_owner(lane.ROOT / ".maturin/q121-runtime-owner.lock", phase="Q121-16.6-grid-cleanup",
                       command=[__file__, str(number)]):
        checked, busy = host_owners([root])
        if busy:
            raise ValueError("host owner still uses registered test scratch: " + repr(busy))
        links, files = {}, {}
        for path in root.rglob("*"):
            if path.is_symlink():
                # These are declared pytest-current/negative symlink fixtures;
                # no target outside this disposable test inventory is allowed.
                target = path.resolve(strict=True)
                if not target.is_relative_to(root):
                    raise ValueError("unregistered external symlink; preserve scratch")
                links[str(path.relative_to(root))] = os.readlink(path)
            elif path.is_file():
                files[str(path.relative_to(root))] = owner.digest(path)
        removed = allocated(root)
        owner.save(owner.LANE / "scratch-inventory.json", dict(symlinks=links, files=files,
                    allocated_bytes=removed, host_pids_checked=checked))
        for name in links:
            (root / name).unlink()  # Never follow the fixture symlink.
        if root.exists():
            shutil.rmtree(root)
        changed = [p for p, expected in pins.items() if not (lane.ROOT/p).is_file()
                   or owner.digest(lane.ROOT/p) != expected]
        if changed:
            raise ValueError("protected file changed: " + repr(changed))
        after = owner.resources()
        result = dict(status="PASS_HOST_VERIFIED_CLEANUP", host_pids_checked=checked, busy=busy,
            protected_files=len(pins), protected_hashes_unchanged=True,
            symlinks_unlinked_without_following=len(links), scratch_files=len(files),
            allocated_scratch_bytes_removed=removed, scratch_remaining_bytes=allocated(root),
            observed_free_delta_bytes=after["free_bytes"] - before["free_bytes"], before=before, after=after,
            elapsed_seconds=time.monotonic()-start, native_accounts=0)
        owner.save(destination, result)
    return result


if __name__ == "__main__":
    print(json.dumps(cleanup(int(sys.argv[1])), sort_keys=True))
