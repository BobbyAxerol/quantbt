"""No core/native imports; network is enabled only for the exact archive grant."""
from __future__ import annotations

import json
import sys

from .control import ROOT, DOC, LANE, RAW, PLAN
from ..source165.metadata import save


def main():
    mode = sys.argv[1]
    def deny(event, args):
        if event == "import" and args[0].startswith(("quantbt", "_quantbt_native")):
            raise RuntimeError("core/native import forbidden")
        if mode != "acquire" and event in {"socket.connect", "socket.getaddrinfo"}:
            raise RuntimeError("network forbidden in offline source command")
    sys.addaudithook(deny)
    if mode.startswith("tests"):
        import unittest
        patterns = (["test_one_day_decode.py", "test_one_day_recovery.py"] if mode == "tests-recovery" else
                    ["test_one_day_source.py", "test_one_day_framing_zip64.py"] if mode == "tests-review" else
                    ["test_one_day_source.py"] if mode in {"tests-transport", "tests-container"} else ["test_one_day_decode.py"])
        suite = unittest.TestSuite(unittest.defaultTestLoader.discover(str(ROOT / "tests/liquidity_q121165"), pattern=pattern)
                                   for pattern in patterns)
        result = unittest.TextTestRunner(verbosity=2).run(suite)
        save(LANE / mode / "result.json", {"tests": result.testsRun, "errors": len(result.errors),
             "failures": len(result.failures), "skipped": len(result.skipped),
             "core_native_imports": [key for key in sys.modules if key.startswith(("quantbt", "_quantbt_native"))]})
        return int(not result.wasSuccessful() or not result.testsRun or bool(result.skipped))
    if mode == "acquire":
        from .acquire import ArchiveGrant
        plan = json.loads(PLAN.read_bytes()); grant = ArchiveGrant(plan, ROOT, RAW); records = []
        for row in plan["objects"]:
            record = grant.fetch(row); records.append(record)
            print(json.dumps(record), flush=True)
            if record["status"] != "COMPLETE":
                break
        save(LANE / mode / "result.json", {"records": records, "requests": len(records),
             "body_bytes": sum(row["body_bytes"] for row in records), "native_calls": 0})
        return int(len(records) != 3 or any(row["status"] != "COMPLETE" for row in records))
    if mode == "inspect":
        from .inspect import inspect_archive
        rows = []
        for row in json.loads(PLAN.read_bytes())["objects"]:
            result = inspect_archive(RAW / (row["filename"] + ".payload"), row["kind"])
            rows.append({"id": row["id"], **result})
        save(LANE / mode / "result.json", {"archives": rows,
             "decompressed_bytes_attempted": sum(row["decompressed_bytes_attempted"] for row in rows),
             "native_calls": 0})
        return 0
    if mode == "decode":
        from .decode import execute
        return execute()
    if mode == "recover":
        from .recover import execute
        return execute()
    raise ValueError("unregistered worker mode")


if __name__ == "__main__":
    raise SystemExit(main())
