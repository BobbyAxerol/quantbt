"""Read metadata only; downloaded Python/JavaScript is never imported or run."""
from __future__ import annotations

import json
import os
import sys
import time

from .control import DOC, LANE, ROOT
from .metadata import MetadataGrant, probe_complete, save


def main():
    def deny(event, args):
        if event == "import" and (args[0].startswith("quantbt") or "quantbt_native" in args[0]):
            raise RuntimeError("QuantBT/native import forbidden in source preparation")
    sys.addaudithook(deny)
    if sys.argv[1] in {"harness", "tests"}:
        import unittest
        pattern = "test_source_metadata.py" if sys.argv[1] == "harness" else "test_source_trace_expectations.py"
        suite = unittest.defaultTestLoader.discover(str(ROOT / "tests/liquidity_q121165"), pattern=pattern)
        result = unittest.TextTestRunner(verbosity=2).run(suite)
        forbidden = [name for name in sys.modules if name.startswith("quantbt")]
        save(LANE / os.environ.get("SOURCE165_COMMAND_NAME", sys.argv[1]) / "result.json", {"tests_run": result.testsRun,
             "failures": len(result.failures), "errors": len(result.errors),
             "skipped": len(result.skipped), "native_or_core_imports": forbidden})
        return int(not result.wasSuccessful() or result.testsRun == 0 or bool(forbidden))
    plan = json.loads((DOC / "source_metadata_plan.json").read_bytes())
    output = LANE / "responses"
    output.mkdir(exist_ok=True)
    session = MetadataGrant(plan, output)
    session.deadline = time.monotonic() + min(280, float(os.environ["SOURCE165_METADATA_REMAINING"]) - 10)
    bodies, skipped = {}, []
    if sys.argv[1] == "metadata":
        for row in plan["objects"]:
            reference = (ROOT / row["provenance"]).read_bytes() if "provenance" in row else bodies.get(row["requires_complete"], b"")
            if row["required_literal"].encode() not in reference:
                skipped.append({"id": row["id"], "status": "PRIMARY_PROVENANCE_NOT_VERIFIED"})
                continue
            record, body = session.fetch(row)
            if record["status"] == "COMPLETE":
                bodies[row["id"]] = body
            print(json.dumps(record), flush=True)
    else:
        derived = json.loads((LANE / "catalog-schema-seal.json").read_bytes())
        session.register_derived(derived["objects"], derived["schema_witness"])
        for row in derived["objects"]:
            record, _body = session.fetch(row)
            print(json.dumps(record), flush=True)
    expected = len(plan["objects"]) if sys.argv[1] == "metadata" else len(derived["objects"])
    complete = probe_complete(session.rows, skipped, expected)
    save(LANE / sys.argv[1] / "result.json", {"rows": session.rows, "skipped": skipped,
         "status": "PROBE_COMPLETE" if complete else "HELD_INCOMPLETE_OR_FAILED_PROBE",
         "new_requests": len(session.rows), "total_reserved_requests": len(session.intents),
         "new_body_bytes": sum(row["body_bytes"] for row in session.rows),
         "native_imports": [name for name in sys.modules if name.startswith("quantbt")],
         "archives_downloaded": 0, "financial_requests": 0})
    return int(not complete)


if __name__ == "__main__":
    raise SystemExit(main())
