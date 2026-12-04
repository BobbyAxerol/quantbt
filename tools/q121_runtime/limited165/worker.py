"""Cold-only worker: forbid native/account/network before test collection."""
import json
from pathlib import Path
import sys
from collections import Counter


def main():
    from .control import ROOT, LANE, verify_entry
    from ..campaign164_store import json_bytes, write_file
    from ..cold165.guard import NativeDeny, audit, forbidden_module
    entry = json.loads((LANE / "entry.json").read_bytes())
    verify_entry(entry)
    if any(forbidden_module(key) for key in sys.modules):
        raise RuntimeError("NATIVE_ALREADY_LOADED")
    sys.meta_path.insert(0, NativeDeny(entry["pins"]))
    sys.addaudithook(audit)
    calls = []

    def deny(frame, event, arg):
        if event != "call":
            return
        file, name = frame.f_code.co_filename, frame.f_code.co_name
        if file.startswith(str(ROOT / "src/quantbt")) and (
                name in {"simulate", "run_financial_replay", "native_financial_module", "execute", "restore"}
                or name.startswith("_engine_")
                or name == "__init__" and type(frame.f_locals.get("self")).__name__ == "QuantBTEndpoint"):
            calls.append(name)
            raise RuntimeError("ACCOUNT_OR_ENDPOINT_EXECUTION_FORBIDDEN")
    sys.setprofile(deny)
    mode = sys.argv[1]
    result, code = {}, 0
    if mode == "tests":
        import pytest
        reports, roster = [], []
        class Gates:
            def pytest_collection_modifyitems(self, session, config, items):
                counts = Counter()
                for item in items:
                    name = item.nodeid.split("/")[-1].split("[")[0]
                    counts[name] += 1
                    roster.append(item.nodeid)
                if dict(counts) != entry["test_roster"]:
                    raise ValueError("SEALED_TEST_ROSTER_CHANGED")

            def pytest_runtest_logreport(self, report):
                reports.append(dict(nodeid=report.nodeid, when=report.when, outcome=report.outcome))
        paths = [str(ROOT / "tests/liquidity_q121165" / name)
                 for name in sorted({key.split("::")[0] for key in entry["test_roster"]})]
        code = int(pytest.main(["-q", "-o", "addopts=", "-p", "no:cacheprovider",
            "--basetemp", str(ROOT / entry["scratch_inventory"][0] / "pytest"),
            "--junitxml", str(LANE / mode / "junit.xml"), *paths], plugins=[Gates()]))
        bad = [row for row in reports if row["outcome"] != "passed"]
        code = code or int(bool(bad) or len(roster) != sum(entry["test_roster"].values()))
        result = dict(tests=len(roster), named_tests=len(entry["test_roster"]),
                      reports=reports, bad_reports=bad, roster=roster)
    elif mode == "prepare":
        from .prepare import execute
        result = execute(ROOT, LANE / mode)
    else:
        raise ValueError("COLD_ONLY_COMMAND")
    origins = {}
    for name, module in sys.modules.items():
        if forbidden_module(name):
            raise RuntimeError("NATIVE_IMPORT_FORBIDDEN")
        if name.startswith("quantbt") and getattr(module, "__file__", None):
            path = Path(module.__file__).resolve()
            if not path.is_relative_to(ROOT / "src/quantbt"):
                raise RuntimeError("CORE_SOURCE_ORIGIN_MISMATCH")
            origins[name] = str(path.relative_to(ROOT))
    result.update(core_origins=origins, native_imports=0, native_calls=0, financial_calls=0,
                  prohibited_calls=calls, status=result.get("status", "PASS" if not code else "FAIL_RETAINED"))
    verify_entry(entry)
    write_file(LANE / mode, "result.json", json_bytes(result))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
