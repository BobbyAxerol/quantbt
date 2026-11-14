"""Finite package custody: lossless scratch archives, then host-only cleanup."""
import gzip
import hashlib
from pathlib import Path
import shutil
import tarfile

from ..cleanup import host_owners
from .night_control import HOME, ROOT, q, read, resources, save, verify


def scratch_inventory(home=HOME):
    roots = sorted(home.glob("N*/round-*/scratch"))
    inventory = {}
    for root in roots:
        if root.is_symlink() or root.resolve() != root:
            raise ValueError("unsafe scratch root")
        files = {}
        for path in root.rglob("*"):
            if path.is_symlink() or not (path.is_file() or path.is_dir()):
                raise ValueError("unreviewed scratch entry")
            if path.is_file():
                files[str(path.relative_to(root))] = q.digest(path)
        inventory[str(root)] = files
    return inventory


def archive(root, files):
    target = root.parent/"scratch-custody.tar.gz"
    with target.open("xb") as stream:
        with gzip.GzipFile(fileobj=stream, mode="wb", mtime=0) as compressed:
            with tarfile.open(fileobj=compressed, mode="w") as tar:
                for name in sorted(files):
                    tar.add(root/name, arcname=name, recursive=False)
        stream.flush()
        import os
        os.fsync(stream.fileno())
    got = {}
    with tarfile.open(target, "r:gz") as tar:
        for item in tar:
            if not item.isfile() or item.name in got:
                raise ValueError("invalid/duplicate custody member")
            with tar.extractfile(item) as data:
                got[item.name] = hashlib.file_digest(data, "sha256").hexdigest()
    if got != files:
        raise ValueError("lossless scratch custody readback mismatch")
    return dict(path=str(target.relative_to(ROOT)), sha256=q.digest(target), files=len(files))


def cleanup():
    # No archive/deletion before a genuine host process view has been established.
    if Path("/proc/1/comm").read_text().strip() != "systemd":
        raise ValueError("host-only cleanup required")
    inventory = scratch_inventory()
    roots = [Path(name) for name in inventory]
    checked, busy = host_owners(roots)
    if busy:
        raise ValueError("live host scratch owner")
    seals = sorted(HOME.glob("N*/round-*/seal.json"))
    # Only each stage's latest seal describes current approved source.
    latest = {}
    for path in seals:
        latest[path.parent.parent.name] = path.parent
    for lane in latest.values():
        verify(lane)
    before = resources()
    custody = [archive(Path(name), files) for name, files in inventory.items()]
    protected = {str(p.relative_to(ROOT)): q.digest(p)
        for p in HOME.rglob("*") if p.is_file() and not any(p.is_relative_to(root) for root in roots)}
    for lane in latest.values():
        protected.update(read(lane/"seal.json")["pins"])
    if scratch_inventory() != inventory:
        raise ValueError("scratch changed after host custody")
    checked_again, busy = host_owners(roots)
    if busy:
        raise ValueError("host owner appeared before deletion")
    for root in roots:
        shutil.rmtree(root)
    for name, digest in protected.items():
        if q.digest(ROOT/name) != digest:
            raise ValueError("protected source/evidence/artifact changed: "+name)
    after = resources()
    result = dict(status="PASS_HOST_CLEANUP", host_pids_checked=checked,
        host_pids_rechecked=checked_again, protected_files=len(protected), custody=custody,
        removed_allocated_scratch_bytes=before["scratch_bytes"], before=before, after=after,
        observed_free_delta_bytes=after["free_bytes"]-before["free_bytes"],
        scratch_remaining_bytes=after["scratch_bytes"], financial_calls=0,
        source_artifacts_data_environments_evidence_preserved=True)
    save(HOME/"N09/cleanup.json", result)
    return result
