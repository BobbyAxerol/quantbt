"""Fail-sticky PURE child: contracts only, never native execution or networking."""
from __future__ import annotations

import argparse
import importlib
from importlib.machinery import ModuleSpec
import json
import os
from pathlib import Path
import sys
import traceback

ROOT = Path(__file__).resolve().parents[2]
BLOCKED = ("_quantbt_native", "quantbt_native", "quantbt.endpoint", "quantbt.backends", "quantbt.engines")
PROCESS_EVENTS = {"subprocess.Popen", "os.system", "os.exec", "os.posix_spawn", "os.spawn",
                  "os.fork", "os.forkpty", "pty.spawn"}
COLD_BACKENDS = {"quantbt.backends", "quantbt.backends.financial_family_adapter"}


class PureViolation(RuntimeError):
    """A denied attempt poisons qualification even if the caller catches it."""


def forbidden(name):
    return (isinstance(name, str) and name not in COLD_BACKENDS
            and any(name == root or name.startswith(root + ".") for root in BLOCKED))


class PureBoundary:
    def __init__(self):
        self.count = 0
        self.violations = []

    def deny(self, event, detail):
        self.count += 1
        if len(self.violations) < 64:
            self.violations.append(dict(event=event, detail=str(detail)[:512]))
        raise PureViolation("PURE boundary denied " + event)

    def find_spec(self, fullname, path=None, target=None):
        if forbidden(fullname):
            self.deny("native_or_runtime_import", fullname)
        # Typed source modules are real; eager runtime-export __init__ files are not executed.
        if fullname in ("quantbt", "quantbt.core", "quantbt.backends"):
            spec = ModuleSpec(fullname, loader=None, is_package=True)
            spec.submodule_search_locations = [str(ROOT / "src" / fullname.replace(".", "/"))]
            return spec
        return None

    def audit(self, event, args):
        if event == "import" and args and forbidden(args[0]):
            self.deny("native_or_runtime_import", args[0])
        if event.startswith("socket.") or event in PROCESS_EVENTS:
            self.deny(event, "network/process operation")
        # ctypes' stdlib bootstrap opens the process handle; it loads no new library.
        if ((event == "ctypes.dlopen" and args and args[0] is not None)
                or event in {"ctypes.dlsym", "ctypes.dlsym/handle"}):
            self.deny(event, "dynamic library execution")

    def inspect_loaded(self, names):
        bad = sorted(name for name in names if forbidden(name))
        if bad:
            self.deny("loaded_native_or_runtime", ",".join(bad))

    def install(self):
        self.inspect_loaded(sys.modules)
        if "quantbt" in sys.modules or "quantbt.core" in sys.modules:
            self.deny("warm_contract_process", "fresh contract-only child required")
        sys.meta_path.insert(0, self)
        sys.addaudithook(self.audit)

    def report(self):
        return dict(schema="quantbt.q121164.stage1.pure_boundary.v1",
                    status="PASS_PURE_BOUNDARY" if self.count == 0 else "FAIL_RETAINED",
                    violation_count=self.count, violations=self.violations,
                    package_loading="SOURCE_CONTRACT_MODULES_WITHOUT_EAGER_RUNTIME_EXPORTS",
                    financial_execution="NOT_AUTHORIZED", native_import="NOT_AUTHORIZED")


def validate_entry(entry, role):
    if entry["role"] != role or entry.get("pure_boundary_required") is not True:
        raise ValueError("explicit PURE entry/role required")
    roster = entry["test_roster"]
    if not roster or roster != sorted(set(roster)):
        raise ValueError("fixed nonempty sorted test roster required")
    for name in roster:
        path = Path(name)
        if (path.parts[:2] != ("tests", "tools") or len(path.parts) != 3
                or not path.name.startswith("test_spot164_") or path.suffix != ".py"):
            raise ValueError("unregistered PURE test path")
    return roster


def execute(entry, role):
    roster = validate_entry(entry, role)
    if role == "tests":
        import pytest
        return int(pytest.main(["-q", "--noconftest", "-p", "no:cacheprovider",
                            "--basetemp=" + entry["pytest_basetemp"],
                            "--junitxml=" + entry["junit_path"], *roster]))
    if role != "preflight":
        raise ValueError("unregistered PURE role")
    sys.argv = ["spot164_preflight", "--output", entry["preflight_output"]]
    result = importlib.import_module("tools.q121_runtime.spot164_preflight").main()
    return 0 if result is None else result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--role", choices=("tests", "preflight"), required=True)
    parser.add_argument("--entry", type=Path, required=True)
    parser.add_argument("--boundary", type=Path, required=True)
    args = parser.parse_args()
    if os.environ.get("Q121_STAGE1_PURE_OWNER") != "APPROVED_SERIAL_GUARD":
        raise ValueError("use spot164_guard; no direct PURE command")
    if os.environ.get("PYTEST_DISABLE_PLUGIN_AUTOLOAD") != "1" or not sys.dont_write_bytecode:
        raise ValueError("PURE plugin/bytecode environment required")
    boundary, code, error = PureBoundary(), 1, None
    try:
        boundary.install()
        code = execute(json.loads(args.entry.read_bytes()), args.role)
        if type(code) is not int:
            raise TypeError("PURE command must return an integer exit status")
    except BaseException as exc:
        error = type(exc).__name__ + ":" + str(exc)
        traceback.print_exc()
    finally:
        try:
            boundary.inspect_loaded(sys.modules)
        except PureViolation:
            code = 1
        report = boundary.report() | dict(command_exit_code=code, error=error)
        if code != 0 or error is not None:
            report["status"] = "FAIL_RETAINED"
        with args.boundary.open("x") as stream:
            json.dump(report, stream, sort_keys=True, indent=2, allow_nan=False)
            stream.write("\n")
    return 0 if report["status"] == "PASS_PURE_BOUNDARY" else 1


if __name__ == "__main__":
    raise SystemExit(main())
