"""Bounded private duplicate inventory; no mutation, decoding, or execution.

Only the caller persists the JSON-safe result. A failure never qualifies savings.
Deadlines use monotonic seconds. Hooks: clock(), hasher_factory() (SHA256 API),
and stat_hook(real_stat, absolute_path, phase) -> stat-like object. Hook errors,
including hash errors, are retained by type, never by potentially private text.
"""
from contextlib import contextmanager
import errno
import hashlib
import math
import os
import stat
import time

PASS = "PASS_READ_ONLY_DUPLICATE_INVENTORY"
FAIL = "FAIL_RETAINED_INPUT_INVENTORY"
ENTRY_CAP, READ_CAP, FILE_CAP = 250_000, 32 * 1024**3, 64 * 1024**2
CHUNK_BYTES = 1024**2
SUFFIXES = (".npy", ".npz", ".blob", ".json")
STAT_FIELDS = ("dev", "ino", "mode", "uid", "gid", "size", "nlink", "blocks",
               "mtime_ns", "ctime_ns")


class _Stop(Exception):
    pass


def _finite(value):
    return type(value) in (int, float) and -math.inf < value < math.inf


def _canonical(path):
    path = os.fspath(path)
    if (type(path) is not str or not path.startswith("/") or path.startswith("//")
            or "\x00" in path or os.path.normpath(path) != path):
        raise _Stop("invalid_root")
    return path


class _Scan:
    def __init__(self, result, deadline, clock, hasher_factory, stat_hook):
        self.result, self.deadline, self.clock = result, deadline, clock
        self.hasher_factory, self.stat_hook = hasher_factory, stat_hook
        self.last, self.path, self.phase = None, None, "validation"
        self.inodes, self.directories, self.directory_ids = {}, {}, set()

    def tick(self):
        now = self.clock()
        if not _finite(now) or now < 0 or (self.last is not None and now < self.last):
            raise _Stop("invalid_clock")
        initial = self.last is None
        self.last = self.result["observed_at"] = now
        if now >= self.deadline:
            raise _Stop("invalid_deadline" if initial else "deadline_exhausted")

    def snapshot(self, info, path, phase):
        self.path, self.phase = path, phase
        self.tick()
        if self.stat_hook is not None:
            info = self.stat_hook(info, path, phase)
        row = {name: getattr(info, "st_" + name, None) for name in STAT_FIELDS}
        if (any(type(value) is not int for value in row.values())
                or any(row[name] < 0 for name in STAT_FIELDS[:-2]) or row["nlink"] == 0):
            raise _Stop("invalid_stat")
        self.tick()
        return row

    def same(self, before, after):
        if before != after:
            raise _Stop("changed_input")

    def open_at(self, name, flags, parent=None):
        self.tick()
        flags |= os.O_NOFOLLOW | getattr(os, "O_CLOEXEC", 0)
        noatime = getattr(os, "O_NOATIME", 0)
        try:
            return os.open(name, flags | noatime, dir_fd=parent)
        except OSError as error:
            if not noatime or error.errno != errno.EPERM:
                raise
            return os.open(name, flags, dir_fd=parent)

    @contextmanager
    def directory(self, path):
        fd = self.open_at("/", os.O_RDONLY | os.O_DIRECTORY)
        try:
            for name in path.split("/")[1:]:
                if not name:
                    continue
                child = self.open_at(name, os.O_RDONLY | os.O_DIRECTORY, fd)
                os.close(fd)
                fd = child
            yield fd
        finally:
            os.close(fd)

    def skip(self, reason):
        counts = self.result["skipped_counts"]
        counts[reason] = counts.get(reason, 0) + 1

    def walk(self, roots):
        pending = [(root, None) for root in reversed(roots)]
        limits, debit = self.result["limits"], self.result["debits"]
        while pending:
            path, expected = pending.pop()
            self.path, self.phase = path, "directory_open"
            with self.directory(path) as fd:
                before = self.snapshot(os.fstat(fd), path, "directory_before")
                if not stat.S_ISDIR(before["mode"]):
                    raise _Stop("not_directory")
                if expected is not None:
                    self.same(expected, before)
                identity = before["dev"], before["ino"]
                if identity in self.directory_ids:
                    raise _Stop("duplicate_directory_identity")
                self.directory_ids.add(identity)
                self.directories[path] = before
                with os.scandir(fd) as entries:
                    while True:
                        self.tick()
                        # At the exact cap, do not inspect another name to prove EOF.
                        if debit["entries"] >= limits["max_entries"]:
                            raise _Stop("entry_budget_exhausted")
                        try:
                            entry = next(entries)
                        except StopIteration:
                            break
                        debit["entries"] += 1
                        name = entry.name
                        if (type(name) is not str or name in ("", ".", "..")
                                or "/" in name or "\x00" in name):
                            raise _Stop("invalid_entry_name")
                        member = os.path.join(path, name)
                        info = self.snapshot(os.stat(name, dir_fd=fd, follow_symlinks=False),
                                             member, "entry")
                        if stat.S_ISLNK(info["mode"]):
                            self.skip("symlink")
                        elif stat.S_ISDIR(info["mode"]):
                            pending.append((member, info))
                        elif not stat.S_ISREG(info["mode"]):
                            self.skip("not_regular")
                        else:
                            key = info["dev"], info["ino"]
                            item = self.inodes.setdefault(key, dict(stat=info, paths=[], candidates=[]))
                            self.same(item["stat"], info)
                            item["paths"].append(member)
                            if not name.endswith(SUFFIXES):
                                self.skip("suffix")
                            elif not limits["min_size"] <= info["size"] <= limits["max_size"]:
                                self.skip("size")
                            else:
                                item["candidates"].append(member)
                self.same(before, self.snapshot(os.fstat(fd), path, "directory_after"))

    def hash_inode(self, item, *, verification=None):
        path, before = min(item["candidates"]), item["stat"]
        self.path, self.phase = path, "file_open"
        if before["nlink"] < len(item["paths"]):
            raise _Stop("inconsistent_link_count")
        with self.directory(os.path.dirname(path)) as parent:
            fd = self.open_at(os.path.basename(path), os.O_RDONLY | os.O_NONBLOCK, parent)
            try:
                self.same(before, self.snapshot(os.fstat(fd), path, "file_open"))
                self.phase = "hasher_factory"
                hasher = self.hasher_factory() if verification is None else hashlib.sha256()
                remaining = before["size"]
                while remaining:
                    self.tick()
                    available = self.result["limits"]["max_read_bytes"] - self.result["debits"]["read_bytes"]
                    amount = min(CHUNK_BYTES, remaining, available)
                    if amount <= 0:
                        raise _Stop("read_budget_exhausted")
                    self.phase = "read"
                    raw = os.read(fd, amount)
                    self.result["debits"]["read_bytes"] += len(raw)
                    if not raw or len(raw) > amount:
                        raise _Stop("changed_input")
                    self.tick()
                    self.phase = "hasher_update"
                    hasher.update(raw)
                    remaining -= len(raw)
                self.phase = "hasher_digest"
                digest = hasher.hexdigest()
                if (type(digest) is not str or len(digest) != 64
                        or any(char not in "0123456789abcdef" for char in digest)):
                    raise _Stop("invalid_sha256")
                after = self.snapshot(os.fstat(fd), path, "file_after_read")
                self.same(before, after)
                self.same(before, self.snapshot(os.stat(os.path.basename(path), dir_fd=parent,
                    follow_symlinks=False), path, "file_path_after_read"))
            finally:
                os.close(fd)
        if verification is not None:
            self.phase = "content_verify"
            if digest != verification["sha256"]:
                raise _Stop("changed_input")
            verification["stat_after_verify"] = after
            return
        row = dict(paths=sorted(item["paths"]), candidate_paths=sorted(item["candidates"]),
            sha256=digest, size_bytes=before["size"], allocated_bytes=before["blocks"] * 512,
            stat_before=before, stat_after_read=after, stat_after_verify=None,
            external_link_count=before["nlink"] - len(item["paths"]))
        self.result["completed_prefix"].append(row)
        self.result["debits"]["hashed_inodes"] += 1

    def verify(self):
        hashed = {(row["stat_before"]["dev"], row["stat_before"]["ino"]): row
                  for row in self.result["completed_prefix"]}
        for key, item in self.inodes.items():
            if not item["candidates"]:
                continue
            for path in item["paths"]:
                self.path, self.phase = path, "file_verify"
                with self.directory(os.path.dirname(path)) as parent:
                    after = self.snapshot(os.stat(os.path.basename(path), dir_fd=parent,
                        follow_symlinks=False), path, "file_verify")
                self.same(item["stat"], after)
            if key in hashed:
                self.hash_inode(item, verification=hashed[key])
        for path, before in sorted(self.directories.items()):
            self.path, self.phase = path, "directory_verify"
            with self.directory(path) as fd:
                after = self.snapshot(os.fstat(fd), path, "directory_verify")
            self.same(before, after)
            if path in self.result["roots"]:
                self.result["root_stats"].append(dict(path=path, stat_before=before, stat_after=after))

    def groups(self):
        buckets = {}
        for row in self.result["completed_prefix"]:
            info = row["stat_before"]
            key = tuple(info[name] for name in ("size", "mode", "uid", "gid")) + (row["sha256"],)
            buckets.setdefault(key, []).append(row)
        groups = []
        for rows in buckets.values():
            paths = sorted(path for row in rows for path in row["paths"])
            if len(paths) < 2:
                continue
            canonical = min(path for row in rows for path in row["candidate_paths"])
            saving = sum(row["allocated_bytes"] for row in rows
                         if canonical not in row["paths"] and row["external_link_count"] == 0)
            groups.append(dict(canonical_path=canonical, paths=paths, sha256=rows[0]["sha256"],
                size_bytes=rows[0]["size_bytes"], mode=rows[0]["stat_before"]["mode"],
                uid=rows[0]["stat_before"]["uid"], gid=rows[0]["stat_before"]["gid"],
                unique_inodes=len(rows), potential_allocated_savings_bytes=saving))
        self.result["groups"] = sorted(groups, key=lambda row: row["canonical_path"])
        self.result["summary"]["potential_allocated_savings_bytes"] = sum(
            group["potential_allocated_savings_bytes"] for group in groups)


def inventory(roots, *, deadline, max_entries=ENTRY_CAP, max_read_bytes=READ_CAP,
              min_size=64 * 1024, max_size=FILE_CAP, clock=None, hasher_factory=None,
              stat_hook=None):
    """Return a complete PASS or retained FAIL dict, with no open handles.

    Roots must be canonical absolute directory paths with no symlink components,
    duplicates, or nesting. Entries debit each yielded child (not roots); reaching
    the entry cap before EOF proof fails conservatively. Reads debit actual bytes
    before hashing, including verification reads and a failed active inode. Every
    hashed inode is content-verified on a second no-follow read; stat identity
    alone is insufficient on coarse-timestamp filesystems. completed_prefix contains only
    fully hashed unique inodes, not a successful partial inventory. Its paths and
    stat identities are private. Never use potential savings as reclaimed space.
    """
    result = dict(schema="quantbt.q121167.capacity_inventory.v1", status=FAIL, complete=False,
        roots=[], root_stats=[], limits={}, debits=dict(entries=0, read_bytes=0, hashed_inodes=0),
        observed_at=None, skipped_counts={}, completed_prefix=[], groups=[], error=None,
        summary=dict(potential_allocated_savings_bytes=None, savings_kind="POTENTIAL_ALLOCATED_ONLY"),
        mutation_authorized=False)
    scan = _Scan(result, deadline, time.monotonic if clock is None else clock,
                 hashlib.sha256 if hasher_factory is None else hasher_factory, stat_hook)
    try:
        if not _finite(deadline):
            raise _Stop("invalid_deadline")
        limits = dict(max_entries=max_entries, max_read_bytes=max_read_bytes,
                      min_size=min_size, max_size=max_size)
        if (any(type(value) is not int for value in limits.values())
                or not 1 <= max_entries <= ENTRY_CAP or not 0 <= max_read_bytes <= READ_CAP
                or not 0 <= min_size <= max_size <= FILE_CAP):
            raise _Stop("invalid_limits")
        result["limits"] = dict(limits, deadline=deadline)
        scan.tick()
        if isinstance(roots, (str, bytes, os.PathLike)):
            raise _Stop("invalid_roots")
        for root in roots:
            scan.tick()
            if len(result["roots"]) >= max_entries:
                raise _Stop("root_budget_exhausted")
            result["roots"].append(_canonical(root))
        result["roots"].sort()
        if not result["roots"]:
            raise _Stop("invalid_roots")
        root_set = set(result["roots"])
        if len(root_set) != len(result["roots"]):
            raise _Stop("duplicate_or_nested_roots")
        for root in result["roots"]:
            parent = os.path.dirname(root)
            while parent != root:
                if parent in root_set:
                    raise _Stop("duplicate_or_nested_roots")
                root, parent = parent, os.path.dirname(parent)
        if not hasattr(os, "O_NOFOLLOW") or not hasattr(os, "O_DIRECTORY"):
            raise _Stop("unsupported_platform")
        scan.walk(result["roots"])
        buckets = {}
        for item in scan.inodes.values():
            if item["candidates"]:
                key = tuple(item["stat"][name] for name in ("size", "mode", "uid", "gid"))
                buckets.setdefault(key, []).append(item)
        candidates = []
        for items in buckets.values():
            if len(items) == 1 and len(items[0]["paths"]) == 1:
                scan.skip("metadata_singleton_inodes")
            else:
                candidates.extend(items)
        result["summary"].update(candidate_inodes=len(candidates),
            candidate_bytes_per_pass=sum(item["stat"]["size"] for item in candidates),
            planned_two_pass_bytes=2 * sum(item["stat"]["size"] for item in candidates))
        for item in sorted(candidates, key=lambda item: min(item["candidates"])):
            scan.hash_inode(item)
        scan.verify()
        scan.groups()
        scan.tick()
        result.update(status=PASS, complete=True)
    except BaseException as error:
        result["groups"] = []
        result["summary"]["potential_allocated_savings_bytes"] = None
        result["error"] = dict(reason=str(error) if type(error) is _Stop else "scan_exception",
            exception_type=type(error).__module__ + "." + type(error).__qualname__,
            errno=error.errno if isinstance(error, OSError) and type(error.errno) is int else None,
            path=scan.path, phase=scan.phase)
    return result
