"""Exact historical-evidence sealing; no numeric decoding or financial execution."""
from contextlib import contextmanager
import hashlib
import math
import os
from pathlib import Path
import stat
import time

from .carry167_capacity_inventory import STAT_FIELDS

NAMES = frozenset({"decisions.json", "dossier.json", "paths.npz", "fills.json", "campaigns.json",
    *(prefix + "design-A-" + alpha + ".json" for prefix in ("", "17-") for alpha in ("HMA", "HASH", "VWAP"))})
SCHEMA = "quantbt.q121167.immutable_dedup.v1"
CHUNK = 1024**2


def snapshot(info):
    return {name: getattr(info, "st_" + name) for name in STAT_FIELDS}


def need(value, reason):
    if not value: raise ValueError("immutable evidence: " + reason)


@contextmanager
def parent(path):
    """Anchor every directory component without following symlinks."""
    path = os.fspath(path)
    need(path.startswith("/") and not path.startswith("//") and os.path.normpath(path) == path,
         "canonical absolute path required")
    fd = os.open("/", os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        for name in path.split("/")[1:-1]:
            child = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            os.close(fd)
            fd = child
        yield fd, os.path.basename(path)
    finally:
        os.close(fd)


@contextmanager
def opened(path):
    with parent(path) as (directory, name):
        fd = os.open(name, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW, dir_fd=directory)
        try:
            need(stat.S_ISREG(os.fstat(fd).st_mode), "regular file required")
            yield fd, directory, name
        finally:
            os.close(fd)


def _attrs(fd):
    need(not os.listxattr(fd), "xattrs/ACLs are excluded")


def build_plan(inventory, roots):
    roots = tuple(map(str, roots))
    need(inventory["status"] == "PASS_READ_ONLY_DUPLICATE_INVENTORY"
         and inventory["complete"] is True and sorted(roots) == inventory["roots"],
         "complete authenticated original inventory required")
    indexed = {}
    for row in inventory["completed_prefix"]:
        for name in row["paths"]:
            need(name not in indexed, "duplicate inventory path")
            indexed[name] = row
    groups, excluded = [], {}
    for group in inventory["groups"]:
        if not group["potential_allocated_savings_bytes"]: continue
        reason = None
        if any(Path(p).name not in NAMES for p in group["paths"]): reason = "name"
        rows = { (indexed[p]["stat_before"]["dev"], indexed[p]["stat_before"]["ino"]): indexed[p]
                 for p in group["paths"] }
        if any(r["external_link_count"] for r in rows.values()): reason = "external_links"
        if group["mode"] != stat.S_IFREG | 0o644: reason = "mode"
        if reason:
            excluded[reason] = excluded.get(reason, 0) + 1
            continue
        for row in rows.values():
            need(set(row["paths"]) <= set(group["paths"]) and row["sha256"] == group["sha256"]
                 and row["stat_before"] == row["stat_after_verify"], "group identity differs")
            for path in row["paths"]:
                need(any(Path(path).is_relative_to(Path(root)) and path != root for root in roots),
                     "path outside exact roots")
                with opened(path) as (fd, _, _):
                    need(snapshot(os.fstat(fd)) == row["stat_before"], "historical file changed")
                    _attrs(fd)
        canonical = group["canonical_path"]
        need(canonical in group["paths"], "missing canonical path")
        groups.append(dict(canonical_path=canonical, paths=group["paths"], sha256=group["sha256"],
            size_bytes=group["size_bytes"], inodes=list(rows.values()),
            potential_allocated_savings_bytes=group["potential_allocated_savings_bytes"]))
    return dict(schema=SCHEMA, roots=roots, groups=groups, excluded_groups=excluded,
        original_inventory_schema=inventory["schema"], access_contract="SEALED_READ_ONLY_HISTORICAL_EVIDENCE",
        logical_content_changes_authorized=False, live_metadata_changes_authorized=True,
        potential_allocated_savings_bytes=sum(g["potential_allocated_savings_bytes"] for g in groups))


class Reader:
    def __init__(self, deadline, max_read_bytes, clock):
        need(type(deadline) in (int, float) and math.isfinite(deadline), "finite deadline required")
        need(type(max_read_bytes) is int and 0 < max_read_bytes <= 32 * 1024**3, "bounded reads required")
        self.deadline, self.maximum, self.clock, self.bytes = deadline, max_read_bytes, clock, 0
        self.last = None

    def tick(self):
        now = self.clock()
        need(type(now) in (int, float) and math.isfinite(now) and now >= 0
             and (self.last is None or now >= self.last) and now < self.deadline, "time guard")
        self.last = now

    def read(self, fd, offset, amount):
        self.tick()
        need(self.bytes + amount <= self.maximum, "read budget exhausted")
        raw = os.pread(fd, amount, offset)
        self.bytes += len(raw)
        need(len(raw) == amount, "short or changed file")
        self.tick()
        return raw

    def digest(self, fd, size, other=None):
        hasher = hashlib.sha256()
        for offset in range(0, size, CHUNK):
            amount = min(CHUNK, size - offset)
            raw = self.read(fd, offset, amount)
            if other is not None: need(raw == self.read(other, offset, amount), "bytes differ")
            hasher.update(raw)
        return hasher.hexdigest()


def _same_path(fd, directory, name):
    need(snapshot(os.fstat(fd)) == snapshot(os.stat(name, dir_fd=directory, follow_symlinks=False)),
         "path replaced during operation")


def execute(plan, *, emit, deadline, max_read_bytes=32 * 1024**3, clock=time.monotonic):
    """Journal every intent; partial metadata/publication remains FAIL, never retried."""
    result = dict(schema=SCHEMA, status="FAIL_RETAINED_IMMUTABLE_DEDUP", groups_complete=0,
        paths_replaced=0, inodes_sealed=0, released_allocated_bytes=0, read_bytes=0, error=None,
        content_mutations=0, finance_calls=0)
    reader = Reader(deadline, max_read_bytes, clock)
    temporary = None
    try:
        need(plan["schema"] == SCHEMA and plan["access_contract"] == "SEALED_READ_ONLY_HISTORICAL_EVIDENCE"
             and plan["logical_content_changes_authorized"] is False
             and plan["live_metadata_changes_authorized"] is True, "explicit immutable convention required")
        need(0 < len(plan["groups"]) <= 576 and sum(len(g["paths"]) for g in plan["groups"]) <= 3015,
             "bounded exact group roster required")
        reader.tick()
        emit(dict(event="operation_start", groups=len(plan["groups"])))
        seen = set()
        for gi, group in enumerate(plan["groups"]):
            reader.tick()
            need(len(set(group["paths"])) == len(group["paths"])
                 and not seen.intersection(group["paths"]), "overlapping groups")
            seen.update(group["paths"])
            need(all(Path(p).name in NAMES and any(Path(p).is_relative_to(Path(r)) and p != r
                 for r in plan["roots"]) for p in group["paths"]), "excluded path")
            canonical = group["canonical_path"]
            rows = group["inodes"]
            first = next(r for r in rows if canonical in r["paths"])
            need(set(p for r in rows for p in r["paths"]) == set(group["paths"]), "incomplete inode roster")
            # Validate the entire group before the first metadata mutation.
            for row in rows:
                need(row["external_link_count"] == 0 and row["sha256"] == group["sha256"]
                     and row["stat_before"]["nlink"] == len(row["paths"])
                     and row["stat_before"]["size"] == group["size_bytes"]
                     and 0 < group["size_bytes"] <= 64 * 1024**2
                     and row["stat_before"]["mode"] == stat.S_IFREG | 0o644,
                     "external/inconsistent links or size/mode")
                for path in row["paths"]:
                    with opened(path) as (fd, _, _):
                        need(snapshot(os.fstat(fd)) == row["stat_before"], "historical file changed")
                        _attrs(fd)
            with opened(canonical) as (cf, cd, cn):
                need(reader.digest(cf, group["size_bytes"]) == group["sha256"], "canonical content changed")
                _same_path(cf, cd, cn)
                emit(dict(event="seal_intent", group=gi, inode=first["stat_before"]))
                os.fchmod(cf, 0o444)
                os.fsync(cf)
                result["inodes_sealed"] += 1
                for row in rows:
                    if row is first: continue
                    with opened(row["paths"][0]) as (fd, _, _):
                        need(snapshot(os.fstat(fd)) == row["stat_before"], "victim changed")
                        need(reader.digest(fd, group["size_bytes"], cf) == group["sha256"], "victim content changed")
                        emit(dict(event="seal_intent", group=gi, inode=row["stat_before"]))
                        os.fchmod(fd, 0o444)
                        os.fsync(fd)
                        result["inodes_sealed"] += 1
                        for path in row["paths"]:
                            with parent(path) as (pd, pn):
                                _same_path(fd, pd, pn)
                                _same_path(cf, cd, cn)
                                reader.tick()
                                temporary = ".q121-immutable-" + hashlib.sha256(path.encode()).hexdigest() + ".link"
                                emit(dict(event="replace_intent", group=gi, path=path, temporary=temporary))
                                os.link(cn, temporary, src_dir_fd=cd, dst_dir_fd=pd, follow_symlinks=False)
                                need(os.stat(temporary, dir_fd=pd, follow_symlinks=False).st_ino == os.fstat(cf).st_ino,
                                     "temporary source identity differs")
                                _same_path(fd, pd, pn)
                                os.replace(temporary, pn, src_dir_fd=pd, dst_dir_fd=pd)
                                temporary = None
                                os.fsync(pd)
                                result["paths_replaced"] += 1
                                emit(dict(event="replaced", group=gi, path=path))
                        need(os.fstat(fd).st_nlink == 0, "old inode has unexpected surviving link")
                        result["released_allocated_bytes"] += row["allocated_bytes"]
                need(reader.digest(cf, group["size_bytes"]) == group["sha256"], "published content differs")
                for path in group["paths"]:
                    with opened(path) as (fd, _, _):
                        info, base = os.fstat(fd), os.fstat(cf)
                        need((info.st_dev, info.st_ino) == (base.st_dev, base.st_ino)
                             and info.st_size == group["size_bytes"] and stat.S_IMODE(info.st_mode) == 0o444,
                             "final path identity/mode differs")
                        _attrs(fd)
                need(os.fstat(cf).st_nlink == len(group["paths"]), "final external alias detected")
            result["groups_complete"] += 1
            result["read_bytes"] = reader.bytes
            emit(dict(event="group_complete", group=gi, **result))
        need(result["released_allocated_bytes"] == plan["potential_allocated_savings_bytes"],
             "released allocation differs from exact plan")
        result["status"] = "PASS_IMMUTABLE_EVIDENCE_DEDUP"
    except BaseException as error:
        result["error"] = dict(type=type(error).__module__ + "." + type(error).__qualname__,
            reason=str(error), temporary_name_not_unlinked=temporary)
    result["read_bytes"] = reader.bytes
    emit(dict(event="operation_terminal", **result))
    return result
