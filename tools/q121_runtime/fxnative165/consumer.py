"""Verify actual extension identity before bounded synthetic/public regressions."""
import importlib.machinery
import json
import os
from pathlib import Path
import sys

from ..qualify import digest, save
from .candidate import verify
from .context import CONTEXT as C, ENV, ROOT

REGRESSION = (
    "tests/accounting_q12104", "tests/carry_q12105", "tests/products_q12106",
    "tests/risk_q12107", "tests/orders_q12108", "tests/liquidity_q12109",
    "tests/algorithms_q12110", "tests/packages_q12111", "tests/families_q12112",
    "tests/test_q12105_funding_clock.py",
    "tests/liquidity_q121165/test_fxoutput_transport.py",
    "tests/liquidity_q121165/test_fxoutput_ledger.py",
    "tests/liquidity_q121165/test_fxoutput_bound.py",
    "tests/liquidity_q121165/test_fxoutput_guard.py",
)


def identity():
    if os.environ.get(ENV) != C.key:
        raise ValueError("missing inherited qualification context")
    candidate = verify()
    import _quantbt_native as native
    import quantbt
    if Path(quantbt.__file__).resolve() != ROOT / "src/quantbt/__init__.py":
        raise ValueError("core source origin mismatch")
    loaded = [Path(m.__file__).resolve() for n, m in sys.modules.items()
              if n.startswith("_quantbt_native") and getattr(m, "__file__", None)
              and any(m.__file__.endswith(s) for s in importlib.machinery.EXTENSION_SUFFIXES)]
    if len(loaded) != 1 or not loaded[0].is_relative_to(C.target):
        raise ValueError("one exact staged extension required")
    extension = loaded[0]
    if digest(extension) != candidate["files"].get(str(extension.relative_to(C.target))):
        raise ValueError("loaded extension hash mismatch")
    descriptor = native.q121_boundary_descriptor()
    if (quantbt.__version__ != "1.2.1" or native.__version__ != "0.4.4"
            or native.api_version() != "0.4" or native.core_abi_version() != "0.5"
            or native.FINANCIAL_FX_INVALIDATION_SCHEMA_VERSION != 1
            or "financial_fx_invalidation_v1" not in descriptor["required_capabilities"]):
        raise ValueError("FX schema/capability/pair handshake mismatch")
    return dict(core_origin=quantbt.__file__, extension=str(extension), extension_sha256=digest(extension),
                wheel_sha256=candidate["wheel_sha256"], descriptor=descriptor)


def install_read_guard():
    allowed = (C.lane, C.target, C.pytest_root)
    def guard(event, args):
        if event.startswith(("socket.", "http.client.")):
            raise RuntimeError("network is not admitted")
        if event == "open" and isinstance(args[0], (str, bytes)):
            path = Path(os.fsdecode(args[0])).resolve()
            if path.is_relative_to(ROOT / ".maturin") and not any(path.is_relative_to(p) for p in allowed):
                raise RuntimeError("retained source/checkpoint payload access is not admitted")
    sys.addaudithook(guard)


def main():
    suite = sys.argv[1]
    result = identity()
    save(C.lane / "commands" / suite / "identity.json", result)
    if suite == "identity":
        print(json.dumps(result, sort_keys=True))
        return 0
    if suite not in {"fx", "regression"}:
        raise ValueError("unregistered synthetic suite")
    install_read_guard()
    import pytest
    class Capture:
        def __init__(self):
            self.roster, self.reports, self.collection = [], [], []
        def pytest_collection_modifyitems(self, items):
            self.roster = [item.nodeid for item in items]
            save(C.lane / "commands" / suite / "collected.json", self.roster)
        def pytest_runtest_logreport(self, report):
            self.reports.append(dict(nodeid=report.nodeid, when=report.when, outcome=report.outcome))
        def pytest_collectreport(self, report):
            if report.failed:
                self.collection.append(dict(nodeid=report.nodeid, error=str(report.longrepr)))
    capture = Capture()
    targets = ["tests/liquidity_q121165/test_fxnative165_public.py",
               "tests/liquidity_q121165/test_fxnative165_packages.py"] if suite == "fx" else list(REGRESSION)
    code = int(pytest.main(["-q", "-o", "addopts=", "-p", "no:cacheprovider", "-x",
        "--basetemp", str(C.pytest_root / suite), "--junitxml", str(C.lane / "commands" / suite / "junit.xml"), *targets],
        plugins=[capture]))
    bad = [r for r in capture.reports if r["outcome"] != "passed"]
    save(C.lane / "commands" / suite / "test-results.json", dict(exit_code=code, roster=capture.roster,
        reports=capture.reports, nonpass=bad, collection_errors=capture.collection,
        legacy_account_call_count="NOT_INSTRUMENTED" if suite == "regression" else None,
        new_call_attempts=len(list((C.lane / "synthetic-calls").glob("call-*-intent.json")))))
    return code or int(bool(bad) or bool(capture.collection))


if __name__ == "__main__":
    raise SystemExit(main())
