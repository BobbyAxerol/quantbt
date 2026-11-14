"""Native-denied source workers with durable collection/node accounting."""
import json
import os
from pathlib import Path
import runpy
import sys
from types import ModuleType

from ..packet_a_source import NoNative, no_runtime_io, IO_DENIALS
from .night_control import ROOT, save, verify


def main():
    lane = Path(os.environ["Q121_NIGHT_LANE"])
    out = Path(os.environ["Q121_NIGHT_COMMAND"])
    verify(lane)
    boundary = NoNative()
    sys.meta_path.insert(0, boundary)
    sys.addaudithook(no_runtime_io)
    for name, suffix in (("quantbt", ""), ("quantbt.core", "core"),
                         ("quantbt.backends", "backends"), ("quantbt.contracts", "contracts")):
        module = ModuleType(name)
        module.__path__ = [str(ROOT/"src/quantbt"/suffix)]
        sys.modules[name] = module
    task, *args = sys.argv[1:]
    if task == "architecture":
        sys.argv = [str(ROOT/"tools/check_module_architecture.py")]
        runpy.run_path(sys.argv[0], run_name="__main__")
        code = 0
    elif task == "bound-report":
        from .n06_bounds import report
        from .night_control import HOME
        row = report()
        row["source_pins"] = verify(lane)["pins"]
        save(out/"bounds.json", row)
        save(HOME/"N06/qualification.json", row)
        code = 0  # Publishing a proved rejection is not a native admission PASS.
    elif task == "report-amendment":
        from .night_control import register_report_amendment
        save(out/"amendment.json", register_report_amendment())
        code = 0
    elif task == "cleanup":
        from .night_closeout import cleanup
        if len(args) > 1:
            raise ValueError("explicit cleanup successor identity")
        save(out/"cleanup-result.json", cleanup(receipt_name=args[0] if args else "cleanup-final.json"))
        code = 0
    elif task == "package-report":
        from .night_report import report
        if args not in (["before"], ["final"]):
            raise ValueError("registered report stage")
        row = report(final=args == ["final"])
        print(json.dumps(dict(status=row["status"], tests=row["tests"]["valid_distinct_pass"],
            phase_closed=row["phase_closed"], native_calls=0, cleanup=row["cleanup"]["status"])))
        code = 0
    elif task == "pytest":
        if not args or any(not name.startswith("tests/") or ".." in Path(name).parts for name in args):
            raise ValueError("explicit source-test roster required")
        import pytest
        class Capture:
            @pytest.fixture
            def tmp_path(self, request, tmp_path_factory):
                import hashlib
                return tmp_path_factory.mktemp(hashlib.sha256(request.node.nodeid.encode()).hexdigest()[:24], numbered=False)
            def pytest_collection_modifyitems(self, items):
                save(out/"collected.json", [item.nodeid for item in items])
            def pytest_runtest_logreport(self, report):
                data = dict(nodeid=report.nodeid, when=report.when, outcome=report.outcome,
                    seconds=report.duration, longrepr=str(report.longrepr) if report.failed else None)
                with (out/"nodes.jsonl").open("ab") as stream:
                    stream.write((json.dumps(data, sort_keys=True)+"\n").encode())
                    stream.flush()
                    os.fsync(stream.fileno())
        code = pytest.main(["-q", "-x", "--noconftest", "-p", "no:cacheprovider", "-o", "addopts=",
            "--basetemp", str(lane/"scratch/pytest"), "--junitxml", str(out/"junit.xml"), *args], plugins=[Capture()])
    else:
        raise ValueError("source worker task not registered")
    if boundary.denied or IO_DENIALS:
        save(out/"boundary-denials.json", dict(imports=boundary.denied, io=IO_DENIALS))
        return 1
    return int(code)


if __name__ == "__main__":
    raise SystemExit(main())
