"""Synthetic-only successor worker with source/native/network/execution guards."""
from collections import Counter
import json
from pathlib import Path
import sys


def real_source_guard(root, protected_basenames, allowed_normalization, denied_payload_opens):
    source = root / ".maturin/q121-16-5/attempt-001/one-day-source-01"
    allowed_books = {source / "normalized/book-0.jsonl.gz", source / "normalized/book-1.jsonl.gz"}
    allowed_basenames = {p.name for p in allowed_books}

    def no_real_source(event, args):
        if event == "open" and isinstance(args[0], (str, bytes)):
            path = Path(args[0].decode() if isinstance(args[0], bytes) else args[0]).resolve()
            payload = path.name in protected_basenames or (
                path.is_relative_to(source) and str(path).endswith((".payload", ".jsonl.gz")))
            allowed = allowed_normalization and (path in allowed_books or str(args[0]) in allowed_basenames)
            if payload and not allowed:
                denied_payload_opens.append(str(args[0]))
                raise RuntimeError("REAL_SOURCE_READ_REQUIRES_SEPARATE_LAUNCH_APPROVAL")

    return no_real_source


def main():
    from .preparation165_control import ROOT, LANE, SCRATCH, verify_entry
    from .campaign164_store import json_bytes, write_file
    from .cold165.guard import NativeDeny, audit, forbidden_module, STATE
    from .limited165.guard import ExecutionDeny
    entry = json.loads((LANE / "entry.json").read_bytes())
    verify_entry(entry, worker=True)
    mode = sys.argv[1]
    registration = None
    if mode == "normalize":
        from .preparation165_registration import require_launch
        registration = require_launch(entry)
    if any(forbidden_module(key) for key in sys.modules): raise RuntimeError("NATIVE_ALREADY_LOADED")
    sys.meta_path.insert(0, NativeDeny(entry["pins"]))
    sys.addaudithook(audit)
    protected_basenames = {Path(name).name for name in entry["market_payload_stat_identities"]}
    denied_payload_opens = []
    sys.addaudithook(real_source_guard(ROOT, protected_basenames, registration is not None, denied_payload_opens))
    guard = ExecutionDeny(ROOT).install()
    try:
        code = 0
        if mode == "tests":
            import pytest
            roster, reports = [], []
            class Gates:
                def pytest_collection_modifyitems(self, session, config, items):
                    counts = Counter()
                    for item in items:
                        counts[item.nodeid.split("/")[-1].split("[")[0]] += 1
                        roster.append(item.nodeid)
                    if dict(counts) != entry["test_roster"]: raise ValueError("SEALED_TEST_ROSTER_CHANGED")

                def pytest_runtest_logreport(self, report):
                    reports.append(dict(nodeid=report.nodeid, when=report.when, outcome=report.outcome))
            paths = [str(ROOT / "tests/liquidity_q121165" / name)
                     for name in sorted({key.split("::")[0] for key in entry["test_roster"]})]
            code = int(pytest.main(["-q", "-o", "addopts=", "-p", "no:cacheprovider", "--basetemp",
                str(SCRATCH / "pytest"), "--junitxml", str(LANE / mode / "junit.xml"), *paths], plugins=[Gates()]))
            bad = [row for row in reports if row["outcome"] != "passed"]
            code = code or int(bool(bad) or len(roster) != sum(entry["test_roster"].values()))
            result = dict(tests=len(roster), named_tests=len(entry["test_roster"]), bad_reports=bad, reports=reports, roster=roster)
        elif mode == "profile":
            from .preparation165_profile import execute
            result = execute(LANE / mode, guard)
        elif mode == "normalize":
            from .limited165.prepare import execute
            from .limited165.progress import PreparationProgress
            progress = PreparationProgress(LANE / mode / "progress")
            result = execute(ROOT, LANE / mode, progress=progress,
                builder_identity=registration["builder_identity"],
                reuse_controls=ROOT / registration["reuse_controls"])
        else:
            raise ValueError("SYNTHETIC_ONLY_NO_REAL_READ_COMMAND")
        origins = {}
        for name, module in sys.modules.items():
            if forbidden_module(name): raise RuntimeError("NATIVE_IMPORT_FORBIDDEN")
            if name.startswith("quantbt") and getattr(module, "__file__", None):
                path = Path(module.__file__).resolve()
                if not path.is_relative_to(ROOT / "src/quantbt"): raise RuntimeError("CORE_ORIGIN_MISMATCH")
                origins[name] = str(path.relative_to(ROOT))
        state = guard.snapshot()
        if guard.denied or any(STATE.values()): raise RuntimeError("UNEXPECTED_COLD_BOUNDARY_ATTEMPT")
        verify_entry(entry, worker=True)
        result.update(core_origins=origins, guard=state, native_imports=0, financial_calls=0,
                      denied_payload_open_probes=denied_payload_opens,
                      real_normalized_reads=0 if mode != "normalize" else progress.summary()["read_intents"],
                      status=result.get("status", "PASS" if not code else "FAIL_RETAINED"))
        write_file(LANE / mode, "result.json", json_bytes(result))
        return code
    finally:
        guard.close()


if __name__ == "__main__": raise SystemExit(main())
