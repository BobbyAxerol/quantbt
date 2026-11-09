"""Fresh Stage 3 contract-only child; native and financial execution are denied."""
import argparse
import json
import os
from pathlib import Path
import sys
import traceback

from . import stage2164_pure as shared

OWNER_ENV = "Q121_STAGE3_PURE_OWNER"
AFFECTED_TEST = "tests/tools/test_stage2164_guard.py"


def validate_entry(entry):
    if (entry.get("role") not in ("tests", "preflight")
        or entry.get("financial_execution") != "NOT_AUTHORIZED"):
        raise ValueError("explicit Stage3 pure-only entry required")
    roster = entry.get("test_roster")
    if (type(roster) is not list or not roster
        or any(type(name) is not str for name in roster)
        or roster != sorted(set(roster))):
        raise ValueError("frozen nonempty sorted Stage3 roster required")
    stage3 = False
    for name in roster:
        path = Path(name)
        own = path.name.startswith("test_stage3164_") and path.suffix == ".py"
        if (path.parts[:2] != ("tests", "tools") or len(path.parts) != 3
            or name != path.as_posix() or not (own or name == AFFECTED_TEST)):
            raise ValueError("unregistered Stage3 pure path")
        stage3 = stage3 or own
    if not stage3:
        raise ValueError("at least one Stage3 test is required")
    return roster


def configure():
    """Configure cold imports without replacing the Stage 2 test validator."""
    shared.base.COLD_BACKENDS = {"quantbt.backends",
        "quantbt.backends.financial_family_adapter", "quantbt.backends.financial_observations"}


def execute(entry, out):
    validate_entry(entry)
    if entry["role"] == "tests":
        import pytest
        return int(pytest.main(["-q", "--noconftest", "-p", "no:cacheprovider",
            "--basetemp=" + str(Path(os.environ["TMPDIR"]) / out.name),
            "--junitxml=" + str(out / "junit.xml"), *entry["test_roster"]]))
    from .stage3164_preflight import run
    run(out / "gate.json")
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--entry", type=Path, required=True)
    args = parser.parse_args()
    if (os.environ.get(OWNER_ENV) != "APPROVED_SERIAL_GUARD"
        or os.environ.get("PYTEST_DISABLE_PLUGIN_AUTOLOAD") != "1"
        or not sys.dont_write_bytecode):
        raise ValueError("use approved Stage3 serial guard")
    configure()
    out = args.entry.parent
    boundary = shared.base.PureBoundary()
    code, error = 1, None
    try:
        boundary.install()
        code = execute(json.loads(args.entry.read_bytes()), out)
        if type(code) is not int:
            raise TypeError("pure command must return an integer exit status")
    except BaseException as exc:
        error = type(exc).__name__ + ":" + str(exc)
        traceback.print_exc()
    finally:
        try:
            boundary.inspect_loaded(sys.modules)
        except shared.base.PureViolation:
            code = 1
        report = boundary.report() | dict(schema="quantbt.q121164.stage3.pure_boundary.v1",
            command_exit_code=code, error=error)
        if code != 0 or error is not None:
            report["status"] = "FAIL_RETAINED"
        with (out / "boundary.json").open("x") as stream:
            json.dump(report, stream, sort_keys=True, indent=2, allow_nan=False)
            stream.write("\n")
    return 0 if report["status"] == "PASS_PURE_BOUNDARY" else 1


if __name__ == "__main__":
    raise SystemExit(main())
