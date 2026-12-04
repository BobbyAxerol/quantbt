"""Host-visible cleanup of the one registered cold-only scratch root."""
from __future__ import annotations

import json
import os
from pathlib import Path
import shutil

from ..cleanup import host_owners
from ..owner import runtime_owner
from ..qualify import digest, scratch_bytes
from .control import ROOT, LANE, SCRATCH, DOC, resources, save, verify


def main():
    entry = json.loads((LANE / "entry.json").read_bytes())
    with runtime_owner(ROOT / ".maturin/q121-runtime-owner.lock",
                       phase="Q121-16.5-cold-cleanup", command="cold165.closeout"):
        verify(entry)
        resources()
        pins = dict(entry["pins"])
        for folder in (LANE, DOC):
            for path in folder.rglob("*"):
                if path.is_file():
                    pins[str(path.relative_to(ROOT))] = digest(path)
        if SCRATCH.is_symlink() or SCRATCH.resolve() != SCRATCH:
            raise RuntimeError("unregistered or symlinked scratch root")
        links = []
        for path in SCRATCH.rglob("*"):
            if path.is_symlink():
                if not path.resolve().is_relative_to(SCRATCH):
                    raise RuntimeError("external scratch link requires separate review")
                links.append(str(path.relative_to(SCRATCH)))
        checked, busy = host_owners([SCRATCH])
        if busy:
            raise RuntimeError("registered scratch still has owners")
        allocated = scratch_bytes(SCRATCH)
        before = os.statvfs(ROOT)
        shutil.rmtree(SCRATCH)
        errors = [name for name, expected in pins.items()
                  if not (ROOT / name).is_file() or digest(ROOT / name) != expected]
        if errors:
            raise RuntimeError("protected cleanup inputs changed")
        after = os.statvfs(ROOT)
        value = {"schema": "quantbt.q121165.cold_cleanup.v1", "status": "PASS",
                 "host_pid1": "systemd", "host_pids_checked": checked,
                 "busy_owners": busy, "protected_paths": len(pins),
                 "hash_mismatches": errors, "removed_paths": [str(SCRATCH.relative_to(ROOT))],
                 "reviewed_internal_symlinks": links, "scratch_allocated_bytes_before": allocated,
                 "observed_free_delta_bytes": (after.f_bavail - before.f_bavail) * after.f_frsize,
                 "free_bytes_after": after.f_bavail * after.f_frsize,
                 "retained_allocated_bytes": scratch_bytes(LANE) + scratch_bytes(DOC),
                 "native_staging_removed": False, "evidence_or_services_removed": False}
        save(LANE / "cleanup.json", value)
    print(json.dumps(value, sort_keys=True))


if __name__ == "__main__":
    main()
