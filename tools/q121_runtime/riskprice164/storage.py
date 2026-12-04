"""Lossless hardlink dedup of inactive historical source-pin manifests only."""
import json
import os
import re
import stat
import time

from . import CONTEXT, LANE, PARENT, ROOT, q
from ..cleanup import host_owners


def inventory(root):
    aliases, representatives = {}, {}
    for path in sorted(root.rglob("*.json")):
        if path.is_relative_to(root / "scratch") or path.is_symlink():
            continue
        info = path.lstat()
        if not stat.S_ISREG(info.st_mode):
            continue
        key = (info.st_dev, info.st_ino)
        aliases.setdefault(key, []).append(path)
        if path.name in {"source-pins.json", "rust-pins.json"}:
            representatives[key] = path
    groups = {}
    for key, path in representatives.items():
        value = json.loads(path.read_text())
        if not value or not all(isinstance(k, str) and isinstance(v, str)
                and re.fullmatch("[0-9a-f]{64}", v) for k, v in value.items()):
            raise ValueError("source-pin mapping required")
        info = path.stat()
        groups.setdefault((q.digest(path), stat.S_IMODE(info.st_mode)), []).append(aliases[key])
    return [group for group in groups.values() if len(group) > 1]


def reconcile(root, progress=None):
    progress = {} if progress is None else progress
    groups = inventory(root)
    paths = [path for group in groups for inode in group for path in inode]
    host_pids, busy = host_owners(paths)
    if busy:
        raise ValueError("historical source pins have active host owners")
    protected = {str(path.relative_to(root)): q.digest(path) for path in paths}
    before = q.retained_bytes(root)
    fs = os.statvfs(root)
    free_before = fs.f_bavail * fs.f_frsize
    changed = []
    progress.update(host_pids_checked=host_pids, protected_pins=protected,
        relinked_paths=changed, hash_mismatches=[], allocated_before=before,
        policy="PATH_HASH_MODE_PRESERVED_INODE_AND_MTIME_MAY_CHANGE")
    for group in groups:
        source = group[0][0]
        for inode in group[1:]:
            for path in inode:
                if path.is_symlink() or source.is_symlink() or path.read_bytes() != source.read_bytes():
                    raise ValueError("source-pin bytes changed before relink")
                if stat.S_IMODE(path.stat().st_mode) != stat.S_IMODE(source.stat().st_mode):
                    raise ValueError("source-pin mode changed before relink")
                temporary = path.with_name(path.name + ".carry-price-fee-relink")
                os.link(source, temporary)
                os.replace(temporary, path)
                changed.append(str(path.relative_to(root)))
    mismatches = [name for name, digest in protected.items() if q.digest(root/name) != digest]
    if mismatches:
        raise ValueError("source-pin custody failed after relink")
    fs = os.statvfs(root)
    progress.update(allocated_after=q.retained_bytes(root),
        observed_free_delta=fs.f_bavail*fs.f_frsize-free_before)
    return progress


def main():
    if CONTEXT.key != "carry-price-fee-v1":
        raise ValueError("explicit successor context required")
    start, result, error = time.monotonic(), {}, None
    try:
        reconcile(PARENT, result)
    except BaseException as failure:
        error = type(failure).__name__ + ":" + str(failure)
    receipt = dict(status="PASS" if error is None else "FAIL_RETAINED",
        error=error, result=result, seconds=time.monotonic()-start,
        new_financial_intents=0, artifacts_logs_receipts_deleted=0)
    q.save(LANE/"pin-storage.json", receipt)
    print(json.dumps(receipt, sort_keys=True))
    return 0 if error is None else 1


if __name__ == "__main__":
    raise SystemExit(main())
