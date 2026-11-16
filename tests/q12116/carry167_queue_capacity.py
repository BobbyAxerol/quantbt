"""Exact reproducible repo-cache census; no account or deletion implementation."""
import hashlib
from importlib.util import source_from_cache
from contextlib import contextmanager
import fcntl
import json
import math
import os
from pathlib import Path
import stat
import time

FIXED = tuple("rust/target/" + prefix + "/" + name for prefix in
    ("debug", "release", "qms04-candidate/release", "qms08-candidate/release")
    for name in ("build", ".fingerprint")) + (".pytest_cache",)
SOURCE = ("tools", "tests", "src")
FIELDS = ("st_dev", "st_ino", "st_mode", "st_size", "st_mtime_ns", "st_ctime_ns", "st_nlink", "st_blocks")


def need(value, message):
    if not value: raise ValueError("queue cache: " + message)


def allowed_root(root, repo):
    root, repo = Path(root), Path(repo)
    need(root.is_absolute() and root.resolve() == root and root.is_relative_to(repo), "canonical repo root required")
    relative = root.relative_to(repo)
    need(bool(relative.parts) and (str(relative) in FIXED or relative.parts[0] in SOURCE and relative.name == "__pycache__"),
        "root outside exact reproducible candidates")
    return root


def discovery(repo):
    repo = Path(repo)
    held = {}
    result = [repo / name for name in FIXED if (repo / name).exists() or (repo / name).is_symlink()]
    for name in SOURCE:
        for folder, dirs, _ in os.walk(repo / name, followlinks=False):
            parent = Path(folder)
            for child in tuple(dirs):
                path = parent / child
                if path.is_symlink():
                    dirs.remove(child)
                    if child == "__pycache__": raise ValueError("queue cache: symlink cache root")
                elif child == "__pycache__":
                    members = list(path.rglob("*"))
                    valid = True
                    for member in members:
                        if member.is_symlink() or not member.is_file():
                            valid = False
                            break
                        try: source = Path(source_from_cache(str(member)))
                        except ValueError:
                            valid = False
                            break
                        if source.is_symlink() or not source.is_file():
                            valid = False
                            break
                    if valid: result.append(path)
                    else: held[str(path)] = "NOT_A_FLAT_RECONSTRUCTIBLE_BYTECODE_CACHE"
                    dirs.remove(child)
    result = sorted(set(allowed_root(path, repo) for path in result))
    need(all(not a.is_relative_to(b) for a in result for b in result if a != b), "nested cache roots")
    return result, held


def candidates(repo):
    return discovery(repo)[0]


def signature(info):
    return {name: getattr(info, name) for name in FIELDS}


def protected_ancestors(paths):
    return {parent for path in map(Path, paths) for parent in (path, *path.parents)}


def census(roots, *, protected=(), maximum_files=20000, maximum_bytes=2 * 1024**3, seconds=120):
    """Read and authenticate every candidate; path and inode overlap fail closed."""
    need(type(maximum_files) is int and maximum_files > 0 and type(maximum_bytes) is int
        and maximum_bytes > 0 and type(seconds) in (int, float) and seconds > 0, "finite census budgets")
    roots = tuple(Path(path) for path in roots)
    need(len(set(roots)) == len(roots) and all(not a.is_relative_to(b) for a in roots for b in roots if a != b),
        "distinct disjoint cache roots")
    paths, inodes = [], set()
    for name in protected:
        path = Path(name)
        paths.append(path)
        info = path.stat()
        inodes.add((info.st_dev, info.st_ino))
    ancestors = protected_ancestors(paths)
    files, directories, used, start = {}, [], 0, time.monotonic()
    for root in roots:
        need(root.is_absolute() and root.resolve() == root and not root.is_symlink()
            and root.is_dir(), "canonical existing cache directory required")
        need(root not in ancestors, "protected path overlaps cache")
        directories.append(str(root))
        for path in sorted(root.rglob("*")):
            need(time.monotonic() - start < seconds, "census time budget")
            info = path.lstat()
            need(not stat.S_ISLNK(info.st_mode), "symlink cache member")
            if stat.S_ISDIR(info.st_mode):
                directories.append(str(path))
                continue
            need(stat.S_ISREG(info.st_mode), "special cache member")
            need(root.name != "__pycache__" or path.suffix in {".pyc", ".pyo"}, "non-bytecode cache member")
            need((info.st_dev, info.st_ino) not in inodes, "protected inode overlaps cache")
            need(len(files) < maximum_files, "census member budget")
            digest = hashlib.sha256()
            with path.open("rb") as stream:
                need(signature(os.fstat(stream.fileno())) == signature(info), "cache changed before read")
                while chunk := stream.read(64 * 1024):
                    used += len(chunk)
                    need(used <= maximum_bytes and time.monotonic() - start < seconds, "census byte/time budget")
                    digest.update(chunk)
                need(signature(os.fstat(stream.fileno())) == signature(info), "cache changed during read")
            need(signature(path.lstat()) == signature(info), "cache changed after read")
            files[str(path)] = dict(stat=signature(info), sha256=digest.hexdigest())
    groups = {}
    for row in files.values():
        info = row["stat"]
        groups.setdefault((info["st_dev"], info["st_ino"]), []).append(info)
    credit = 0
    for rows in groups.values():
        need(all(info == rows[0] for info in rows), "shared cache inode metadata differs")
        need(len(rows) <= rows[0]["st_nlink"], "cache link census exceeds inode links")
        if len(rows) == rows[0]["st_nlink"]: credit += rows[0]["st_blocks"] * 512
    return dict(roots=list(map(str, roots)), files=files, directories=sorted(directories),
        bytes_read=used, regular_files=len(files), unique_inodes=len(groups),
        last_link_allocated_bytes=credit, seconds=time.monotonic() - start)


def unchanged(plan, *, protected=()):
    actual = census(plan["roots"], protected=protected)
    need(all(actual[key] == plan[key] for key in ("roots", "files", "directories")), "registered cache roster/stat/content drift")
    return actual


def active_debit(entry, command, *, now, deadline, cap):
    """Charge a verified enclosing intent without treating it as terminal work."""
    prior, start, timeout = (entry[key] for key in ("prior_debit_seconds", "started_at", "timeout"))
    need(entry["command"] == command and all(type(v) in (int, float) and math.isfinite(v)
        for v in (prior, start, timeout, now, deadline, cap)), "finite exact active debit required")
    need(0 <= prior < cap and 0 <= now - start < timeout and now < deadline,
        "active debit clock or budget exhausted")
    value = prior + now - start
    need(value < cap, "active debit total exhausted")
    return value


@contextmanager
def borrowed_owner(path, expected):
    """Retain the live controller's inherited flock; never release its lock."""
    path = Path(path)
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and not path.is_symlink(), "unsafe inherited owner path")
    need(json.loads(path.read_bytes()) == expected, "inherited owner metadata differs")
    held = None
    for name in os.listdir("/proc/self/fd"):
        try: info = os.fstat(int(name))
        except OSError: continue
        if (info.st_dev, info.st_ino) != (before.st_dev, before.st_ino): continue
        try: fcntl.flock(int(name), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError: continue
        held = int(name)
        break
    need(held is not None, "live inherited lock descriptor required")
    try:
        yield dict(fd=held, device=before.st_dev, inode=before.st_ino, inherited_owner=expected,
            release_policy="CONTROLLER_OWNS_RELEASE_NO_CHILD_UNLOCK")
    finally:
        after = path.lstat()
        need((after.st_dev, after.st_ino, after.st_nlink) == (before.st_dev, before.st_ino, 1)
            and json.loads(path.read_bytes()) == expected, "inherited lock changed during cleanup")
