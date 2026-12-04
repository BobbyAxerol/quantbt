"""Offline stdlib-only worker with explicit forbidden native/network entry points."""
from __future__ import annotations

import sys


def install_guard():
    def deny(event, args):
        if event == "import" and args[0].startswith(("quantbt", "_quantbt_native")):
            raise RuntimeError("CORE_NATIVE_IMPORT_FORBIDDEN")
        if (event.startswith("socket.") or event.startswith("ctypes.")
                or event in {"subprocess.Popen", "os.system", "os.posix_spawn", "os.exec",
                             "os.fork", "os.forkpty", "pty.spawn", "os.spawn"}):
            raise RuntimeError("NETWORK_OR_EXTRA_PROCESS_FORBIDDEN")
    sys.addaudithook(deny)


def main():
    install_guard()
    from .control import ROOT, LANE, verify_entry
    from ..source165.metadata import save
    import json
    entry = json.loads((LANE / "entry.json").read_bytes())
    verify_entry(ROOT, entry)
    mode = sys.argv[1]
    if mode == "tests":
        import unittest
        suite = unittest.defaultTestLoader.discover(str(ROOT / "tests/liquidity_q121165"), pattern="test_row_order*.py")
        roster = []
        def collect(node):
            if isinstance(node, unittest.TestSuite):
                for child in node:
                    collect(child)
            else:
                module, cls, method = node.id().rsplit(".", 2)
                roster.append(f"{module}.py:{cls}.{method}")
        collect(suite)
        expected = entry["pure_test_roster"]
        if sorted(roster) != expected:
            raise ValueError("REGISTERED_TEST_ROSTER_MISMATCH")
        result = unittest.TextTestRunner(verbosity=2).run(suite)
        forbidden = [key for key in sys.modules if key.startswith(("quantbt", "_quantbt_native"))]
        save(LANE / mode / "result.json", {"tests": result.testsRun, "failures": len(result.failures),
             "errors": len(result.errors), "skipped": len(result.skipped), "forbidden_imports": forbidden,
             "roster": roster, "native_or_financial_calls": 0})
        return int(not result.wasSuccessful() or not result.testsRun or bool(result.skipped) or bool(forbidden))
    if mode == "source-readback":
        from .readback import reconcile
        save(LANE / mode / "result.json", reconcile(ROOT))
        return 0
    raise ValueError("PURE_COMMAND_ONLY")


if __name__ == "__main__":
    raise SystemExit(main())
