"""Host-verified cleanup of this successor's one registered synthetic scratch."""
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess

from .campaign164_store import json_bytes, write_file
from .cleanup import host_owners
from .l2day165.control import digest, verify
from .owner import runtime_owner
from .preparation165_control import ROOT, LANE, SCRATCH, resources, verify_entry


def main():
    entry = json.loads((LANE / "entry.json").read_bytes())
    roots = [ROOT / name for name in entry["scratch_inventory"]]
    for root in roots:
        if root.is_symlink() or root.resolve() != root: raise ValueError("CANONICAL_SCRATCH_REQUIRED")
        subprocess.run(["git", "check-ignore", "-q", str(root.relative_to(ROOT))], cwd=ROOT, check=True)
    with runtime_owner(ROOT / ".maturin/q121-runtime-owner.lock", phase="Q121-16.5-preparation-cleanup",
                       command=["tools.q121_runtime.preparation165_cleanup"]):
        verify_entry(entry)
        pins = dict(entry["pins"])
        for path in LANE.rglob("*"):
            if path.is_file(): pins[str(path.relative_to(ROOT))] = digest(path)
        write_file(LANE, "cleanup-protected-pins.json", json_bytes(pins))
        checked, busy = host_owners(roots)
        if busy: raise ValueError("ACTIVE_SCRATCH_OWNERS:" + repr(busy))
        links = []
        for root in roots:
            for path in root.rglob("*"):
                mode = path.lstat().st_mode
                if stat.S_ISLNK(mode):
                    if not path.resolve().is_relative_to(root): raise ValueError("EXTERNAL_FIXTURE_SYMLINK")
                    links.append(str(path.relative_to(ROOT)))
                elif not (stat.S_ISREG(mode) or stat.S_ISDIR(mode)): raise ValueError("UNREVIEWED_SPECIAL_FILE")
        before = os.statvfs(ROOT)
        for root in roots: shutil.rmtree(root)
        verify(pins)
        after = os.statvfs(ROOT)
        result = dict(schema="quantbt.q121165.preparation_cleanup.v1", status="PASS",
            host_pids_checked=checked, busy_owners=busy, protected_files=len(pins), mismatches=[],
            removed_paths=[str(root.relative_to(ROOT)) for root in roots], reviewed_internal_symlinks=links,
            before_free_bytes=before.f_bavail*before.f_frsize, after_free_bytes=after.f_bavail*after.f_frsize,
            observed_free_delta_bytes=(after.f_bavail-before.f_bavail)*after.f_frsize,
            resources=resources(), native_calls=0, real_normalized_decodes=0)
        write_file(LANE, "cleanup.json", json_bytes(result))
        print(json.dumps({k: result[k] for k in ("status", "host_pids_checked", "protected_files", "observed_free_delta_bytes")}, sort_keys=True))


if __name__ == "__main__": main()
