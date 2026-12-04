"""Relink byte-identical old source pins; retain every path and content hash."""

import hashlib
import json
import os
from pathlib import Path

try:
    from .public15_benchmark import LANE, ROOT, allocated, qualification_fd, save
except ImportError:
    from public15_benchmark import LANE, ROOT, allocated, qualification_fd, save


def reconcile(lane):
    lane = Path(lane)
    store = lane / "source-pin-sets"
    store.mkdir(exist_ok=True)
    paths = sorted(path for path in lane.glob("*/source-pins.json") if path.parent != store)
    before = allocated(lane, exclude_scratch=True)
    fs = os.statvfs(lane)
    free_before = fs.f_bavail * fs.f_frsize
    hashes, changed = {}, []
    for path in paths:
        if path.is_symlink() or not path.is_file():
            raise ValueError("regular source pin required")
        data = path.read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        hashes[str(path.relative_to(lane))] = digest
        shared = store / (digest + ".json")
        if shared.exists():
            if shared.is_symlink() or shared.read_bytes() != data:
                raise ValueError("content-addressed storage mismatch")
        else:
            os.link(path, shared)
        shared.chmod(0o444)
        if (path.stat().st_dev, path.stat().st_ino) != (shared.stat().st_dev, shared.stat().st_ino):
            temporary = path.with_name(".source-pins-dedup.tmp")
            if temporary.exists() or temporary.is_symlink():
                raise ValueError("temporary pin path already exists")
            os.link(shared, temporary)
            os.replace(temporary, path)
            changed.append(str(path.relative_to(lane)))
    for name, digest in hashes.items():
        if hashlib.sha256((lane / name).read_bytes()).hexdigest() != digest:
            raise ValueError("source pin content changed")
    fs = os.statvfs(lane)
    return dict(paths_and_sha256=hashes, relinked_paths=changed,
        allocated_before_bytes=before, allocated_after_bytes=allocated(lane, exclude_scratch=True),
        available_bytes_delta=fs.f_bavail * fs.f_frsize - free_before,
        policy="Exact byte identity only; all original paths/hashes retained; no JUnit/log/artifact deletion")


def main():
    qualification_fd()
    output = LANE / "pin-storage-reconciliation-v2"
    output.mkdir(exist_ok=False)
    value = reconcile(LANE)
    save(output / "storage_receipt.json", dict(schema="quantbt.q12115.pin_reconciliation.v1",
        status="PATHS_AND_CONTENT_UNCHANGED", **value))
    print(json.dumps(dict(output=str(output.relative_to(ROOT)),
        reclaimed_allocated_bytes=value["allocated_before_bytes"]-value["allocated_after_bytes"],
        available_bytes_delta=value["available_bytes_delta"], paths=len(value["paths_and_sha256"]))))


if __name__ == "__main__":
    main()
