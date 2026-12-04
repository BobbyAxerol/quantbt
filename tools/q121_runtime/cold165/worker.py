"""Guarded fresh-process import, exact collection and execution of cold tests."""
from __future__ import annotations

import importlib
import json
import os
from pathlib import Path
import resource
import sys

from .control import ROOT, LANE, SCRATCH, save
from . import guard


class ColdReport:
    def __init__(self, expected):
        self.expected = expected
        self.collected = []
        self.rows = []

    def pytest_collection_modifyitems(self, session, config, items):
        if config.option.collectonly:
            raise RuntimeError("collection-only is not admitted execution")
        self.collected = [item.nodeid for item in items]
        if self.collected != self.expected:
            raise RuntimeError("cold collection differs from the sealed24case roster")

    def pytest_runtest_logreport(self, report):
        self.rows.append({"nodeid": report.nodeid, "when": report.when,
                          "outcome": report.outcome, "duration": report.duration,
                          "xfail": bool(getattr(report, "wasxfail", False))})

    def validate(self):
        for nodeid in self.expected:
            rows = [row for row in self.rows if row["nodeid"] == nodeid]
            if (len(rows) != 3 or {row["when"] for row in rows} != {"setup", "call", "teardown"}
                    or any(row["outcome"] != "passed" or row["xfail"] for row in rows)):
                raise RuntimeError("cold case did not execute and PASS all three phases")


def main():
    mode = sys.argv[1]
    output = Path(os.environ["Q121165_OUTPUT"])
    if output.parent != LANE or output.is_symlink():
        raise RuntimeError("exact sealed output root required")
    sys.path.insert(0, str(ROOT / "src"))
    entry = json.loads((LANE / "entry.json").read_bytes())
    if mode == "catalog":
        from .catalog import probe
        return probe(output)
    guard.install(entry["pins"])
    if mode == "imports":
        # Use actual ordinary imports; never fake a quantbt.core package to
        # bypass its import behavior. Compilation/execution remains denied.
        for name in ("quantbt.core.order_algorithms", "quantbt.core.order_execution",
                     "quantbt.core.package_execution", "quantbt.core.package_events",
                     "quantbt.core.order_execution_rules"):
            importlib.import_module(name)
        result = {"status": "COLD_IMPORT_GATE_PASS", **guard.snapshot(entry["pins"]),
                  "worker_peak_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024}
        save(output / "result.json", result)
        return 0
    if mode not in {"tests", "harness"}:
        raise ValueError("unknown cold worker mode")
    import pytest
    if mode == "tests":
        target = "tests/liquidity_q121165/test_cold_preflight.py"
        plugin = ColdReport(entry["selectors"])
    else:
        target = "tests/liquidity_q121165/test_harness.py"
        plugin = ColdReport([
            target + "::" + name for name in
            ("test_native_name_guard", "test_catalog_allowlist", "test_archive_denied",
             "test_bad_body_length", "test_redirect_not_followed",
             "test_declared_oversize_body_not_read", "test_short_body_charged",
             "test_request_reservation_survives_failure")])
    code = pytest.main(["-q", "--assert=plain", "-o", "addopts=", "-p", "no:cacheprovider", "--confcutdir=tests/liquidity_q121165",
                        "--basetemp=" + str(SCRATCH / mode),
                        "--junitxml=" + str(output / "junit.xml"), target],
                       plugins=[plugin])
    state = guard.snapshot(entry["pins"])
    if code == 0:
        plugin.validate()
    save(output / "result.json", {"status": "PASS" if code == 0 else "FAIL_RETAINED",
         "pytest_exit": int(code), "collected": plugin.collected,
         "reports": plugin.rows, **state,
         "worker_peak_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024})
    return int(code)


if __name__ == "__main__":
    raise SystemExit(main())
