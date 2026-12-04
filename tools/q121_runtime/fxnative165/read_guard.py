"""Scoped retained-file audit with descriptor-relative open attribution."""
from contextvars import ContextVar
import os
from pathlib import Path
import sys


class RetainedReadGuard:
    def __init__(self, retained_root, allowed_roots):
        self.retained_root = Path(retained_root).resolve()
        self.allowed_roots = tuple(Path(root).resolve() for root in allowed_roots)
        if not self.allowed_roots or any(not root.is_relative_to(self.retained_root) for root in self.allowed_roots):
            raise ValueError("registered roots must be inside retained root")
        self.denied = []
        self._pending = ContextVar("q121_retained_open", default=None)
        self._original_open = None

    def allowed_open(self, path, flags=0):
        raw = Path(path)
        if not raw.is_absolute():
            raw = Path.cwd() / raw
        lexical = Path(os.path.abspath(raw))
        resolved = raw.resolve()
        scoped = lexical.is_relative_to(self.retained_root) or resolved.is_relative_to(self.retained_root)
        if not scoped:
            return True
        if ".." in raw.parts:
            return False
        # O_NOFOLLOW protects the final component; parent aliases must still be
        # rejected. A final symlink attempt is left to the OS to reject safely.
        if flags & os.O_NOFOLLOW:
            effective = raw.parent.resolve() / raw.name
            if effective != lexical:
                return False
        else:
            effective = resolved
            if effective != lexical:
                return False
        if any(effective.is_relative_to(root) for root in self.allowed_roots):
            return True
        directory_only = flags & os.O_DIRECTORY and flags & os.O_NOFOLLOW
        return bool(directory_only and any(root.is_relative_to(effective) for root in self.allowed_roots))

    def _open(self, file, flags, mode=0o777, *, dir_fd=None):
        name = os.fsdecode(os.fspath(file))
        path = Path(name)
        if not path.is_absolute():
            parent = Path.cwd() if dir_fd is None else Path(os.readlink(f"/proc/self/fd/{dir_fd}"))
            path = parent / path
        token = self._pending.set((name, flags, path))
        try:
            return self._original_open(file, flags, mode, dir_fd=dir_fd)
        finally:
            self._pending.reset(token)

    def audit(self, event, args):
        if event.startswith(("socket.", "http.client.")):
            self.denied.append(dict(event=event, reason="network"))
            raise RuntimeError("network is not admitted")
        if event != "open":
            return
        file = args[0]
        flags = args[2] if type(args[2]) is int else 0
        if isinstance(file, (str, bytes)):
            pending = self._pending.get()
            name = os.fsdecode(file)
            # CPython adds CLOEXEC to os.open audit flags. Do not attribute an
            # unrelated nested open to the outer descriptor-relative request.
            matching = pending is not None and pending[0] == name and (
                pending[1] & ~os.O_CLOEXEC) == (flags & ~os.O_CLOEXEC)
            path = pending[2] if matching else Path(name)
        elif type(file) is int:
            path = Path(os.readlink(f"/proc/self/fd/{file}"))
        else:
            return
        if not self.allowed_open(path, flags):
            self.denied.append(dict(event=event, path=str(path), flags=flags, reason="retained_payload"))
            raise RuntimeError("retained source/checkpoint payload access is not admitted")

    def install(self):
        if self._original_open is not None:
            raise RuntimeError("retained read guard already installed")
        self._original_open = os.open
        sys.addaudithook(self.audit)
        os.open = self._open
        return self
