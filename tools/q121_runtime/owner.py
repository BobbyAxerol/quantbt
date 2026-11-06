"""A Linux flock owner shared by all Q121 build/test phases.

Callers must share one stable lock path in a trusted directory. Never unlink or
replace that file: ownership belongs to its locked inode, not its JSON or PID.
"""
from __future__ import annotations

from collections.abc import Iterator, Sequence
from contextlib import contextmanager
import errno
import fcntl
import json
import os
from pathlib import Path
import stat


class OwnerBusyError(RuntimeError):
    """Another owner holds the runtime lock; no work may start."""


class UnsafeLockError(RuntimeError):
    """The lock path is a symlink, non-regular, multiply linked, or replaced."""


@contextmanager
def runtime_owner(
    lock_path: str | os.PathLike[str],
    *,
    phase: str,
    command: str | Sequence[str],
    inherit_to_child: bool = False,
) -> Iterator[dict[str, object]]:
    """Acquire immediately or raise OwnerBusyError, holding until context exit.

    The caller supplies the same path across phases and creates its parent.
    Final-component symlinks and non-regular/multiply linked files are rejected.
    Once locked, write and yield {"pid", "phase", "command"} metadata; command
    strings stay strings and argument sequences become JSON arrays. Metadata and
    the inode remain after release, even on a body exception. Old metadata never
    determines ownership and no PID is probed or signalled. With inherit_to_child,
    yielded metadata additionally contains lock_fd for subprocess pass_fds; that
    descriptor keeps flock held if a supervising parent dies before its child.
    """
    if not isinstance(phase, str) or not phase.strip():
        raise ValueError("phase must be a nonempty string")
    if isinstance(command, str):
        if not command.strip():
            raise ValueError("command must not be empty")
        recorded_command: str | list[str] = command
    elif isinstance(command, Sequence):
        recorded_command = list(command)
        if not recorded_command or not all(isinstance(arg, str) for arg in recorded_command):
            raise ValueError("command must be a nonempty sequence of strings")
    else:
        raise TypeError("command must be a string or sequence of strings")

    path = Path(lock_path)
    metadata: dict[str, object] = {
        "pid": os.getpid(), "phase": phase, "command": recorded_command,
    }
    payload = (json.dumps(metadata, sort_keys=True) + "\n").encode("utf-8")
    # No O_TRUNC: a rejected contender must not alter the current owner's record.
    flags = os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK
    try:
        fd = os.open(path, flags, 0o600)
    except OSError as error:
        if error.errno == errno.ELOOP:
            raise UnsafeLockError(f"symlink runtime owner lock rejected: {path}") from error
        raise

    try:
        opened = os.fstat(fd)
        if not stat.S_ISREG(opened.st_mode) or opened.st_nlink != 1:
            raise UnsafeLockError(f"runtime owner lock must be a singly linked regular file: {path}")
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as error:
            if error.errno in (errno.EACCES, errno.EAGAIN):
                raise OwnerBusyError(f"runtime owner busy: {path}") from error
            raise

        current = path.lstat()
        if (not stat.S_ISREG(current.st_mode) or current.st_nlink != 1
                or (current.st_dev, current.st_ino) != (opened.st_dev, opened.st_ino)):
            raise UnsafeLockError(f"runtime owner lock path changed during acquisition: {path}")

        os.ftruncate(fd, 0)
        remaining = memoryview(payload)
        while remaining:
            written = os.write(fd, remaining)
            if written == 0:
                raise OSError(errno.EIO, "runtime owner metadata write made no progress")
            remaining = remaining[written:]
        os.fsync(fd)
        yield {**metadata, "lock_fd": fd} if inherit_to_child else metadata
    finally:
        # Closing releases flock without deleting the inode or touching metadata.
        os.close(fd)
