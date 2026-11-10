"""Fail-sticky native/network/process guard for fresh cold qualification workers."""
from __future__ import annotations

import sys


def forbidden(name: str) -> bool:
    return any(name == root or name.startswith(root + ".")
               for root in ("quantbt", "_quantbt_native", "quantbt_native"))


class ColdViolation(RuntimeError):
    pass


class ColdBoundary:
    def __init__(self):
        self.violations: list[str] = []

    def deny(self, detail):
        self.violations.append(str(detail)[:512])
        raise ColdViolation("cold-only boundary denied: " + str(detail))

    def find_spec(self, fullname, path=None, target=None):
        if forbidden(fullname):
            self.deny(fullname)
        return None

    def inspect(self):
        loaded = sorted(name for name in sys.modules if forbidden(name))
        if loaded:
            self.deny("already loaded: " + ",".join(loaded))

    def audit(self, event, args):
        if event == "import" and args and forbidden(args[0]):
            self.deny(args[0])
        if event.startswith("socket.") or event in {
            "subprocess.Popen", "os.system", "os.exec", "os.posix_spawn",
            "os.spawn", "os.fork", "os.forkpty", "pty.spawn",
        }:
            self.deny(event)
        if ((event == "ctypes.dlopen" and args and args[0] is not None)
                or event in {"ctypes.dlsym", "ctypes.dlsym/handle"}):
            self.deny(event)

    def install(self):
        self.inspect()
        sys.meta_path.insert(0, self)
        sys.addaudithook(self.audit)

    def report(self):
        self.inspect()
        return {"status": "PASS_COLD_BOUNDARY" if not self.violations else "FAIL_RETAINED",
                "violations": list(self.violations), "native_finance_authorized": False}
