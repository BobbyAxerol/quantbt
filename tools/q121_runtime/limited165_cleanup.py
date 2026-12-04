"""Host-verified cleanup for the two registered limited cold scratch roots."""
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess

from .campaign164_store import json_bytes, write_file
from .cleanup import host_owners
from .l2day165.control import digest, verify
from .limited165.control import ROOT, resources
from .owner import runtime_owner


def main():
    phase = ROOT / ".maturin/q121-16-5/attempt-001"
    lane = phase / "limited-adapter-02"
    entry = json.loads((lane / "entry.json").read_bytes())
    roots = [phase / "scratch" / ("limited-adapter-" + number) for number in ("01", "02")]
    for root in roots:
        if root.is_symlink() or root.resolve() != root:
            raise ValueError("CANONICAL_SCRATCH_ROOT_REQUIRED")
        subprocess.run(["git", "check-ignore", "-q", str(root.relative_to(ROOT))], cwd=ROOT, check=True)
    with runtime_owner(ROOT / ".maturin/q121-runtime-owner.lock", phase="Q121-16.5-limited-cold-cleanup",
                       command=["tools.q121_runtime.limited165_cleanup"]):
        verify(entry["pins"])
        pins = dict(entry["pins"])
        for name in ("limited-adapter-01", "limited-adapter-02"):
            for path in (phase / name).rglob("*"):
                if path.is_file():
                    pins[str(path.relative_to(ROOT))] = digest(path)
        pins[str(Path(__file__).relative_to(ROOT))] = digest(Path(__file__))
        write_file(lane, "cleanup-protected-pins.json", json_bytes(pins))
        checked, busy = host_owners(roots)
        if busy:
            raise RuntimeError("SCRATCH_HOST_OWNERS:" + repr(busy))
        links = []
        for root in roots:
            for path in root.rglob("*"):
                mode = path.lstat().st_mode
                if stat.S_ISLNK(mode):
                    target = path.resolve()
                    if not any(target.is_relative_to(r) for r in roots):
                        raise ValueError("UNREVIEWED_EXTERNAL_SCRATCH_SYMLINK")
                    links.append(dict(path=str(path.relative_to(ROOT)), target=str(target.relative_to(ROOT))))
                elif not (stat.S_ISDIR(mode) or stat.S_ISREG(mode)):
                    raise ValueError("UNREVIEWED_SCRATCH_SPECIAL_FILE")
        before = os.statvfs(ROOT)
        removed = []
        for root in roots:
            if root.exists():
                shutil.rmtree(root)
                removed.append(str(root.relative_to(ROOT)))
        verify(pins)
        after = os.statvfs(ROOT)
        result = dict(schema="quantbt.q121165.limited_cold_cleanup.v1", status="PASS",
            host_pids_checked=checked, busy_owners=busy, removed_paths=removed, reviewed_internal_symlinks=links,
            protected_files=len(pins), mismatches=[], native_calls=0, source_or_artifact_removal=False,
            before_free_bytes=before.f_bavail * before.f_frsize, after_free_bytes=after.f_bavail * after.f_frsize,
            observed_free_delta_bytes=(after.f_bavail * after.f_frsize - before.f_bavail * before.f_frsize),
            resources=resources(), protected_pins_sha256=digest(lane / "cleanup-protected-pins.json"))
        write_file(lane, "cleanup.json", json_bytes(result))
        print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
