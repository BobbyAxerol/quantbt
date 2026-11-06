"""Reproduce two legacy optional-adapter failures without changing live sources."""
from __future__ import annotations

import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
LANE = ROOT / ".maturin/q121-11/attempt-001"
BASE = "d7b5145"
CASES = (
    "test_nautilus_option_two_leg_spread_and_settlement",
    "test_nautilus_option_underlying_delta_hedge_is_labelled_future_work",
)


def main():
    target = LANE / "scratch/pytest/legacy-baseline"
    target.mkdir(exist_ok=False)
    archive = subprocess.check_output(["git", "archive", BASE, "src"], cwd=ROOT)
    with tarfile.open(fileobj=io.BytesIO(archive)) as source:
        for member in source:
            relative = Path(member.name)
            if relative.is_absolute() or ".." in relative.parts or member.issym() or member.islnk():
                raise ValueError("unsafe baseline member")
            if member.isfile():
                path = target / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                with source.extractfile(member) as content:
                    path.write_bytes(content.read())
    test = "tests/options/test_nautilus_options.py"
    old_test = subprocess.check_output(["git", "show", f"{BASE}:{test}"], cwd=ROOT)
    if old_test != (ROOT / test).read_bytes():
        raise ValueError("baseline comparison requires identical test inputs")
    sys.path.insert(0, str(target / "src"))
    import quantbt
    if not Path(quantbt.__file__).is_relative_to(target):
        raise ValueError("baseline package was not loaded")
    import pytest_runner
    junit = LANE / "legacy-baseline-check/junit.xml"
    sys.argv = [sys.argv[0], "-q", *(test + "::" + name for name in CASES),
                f"--junitxml={junit}"]
    result = pytest_runner.main()
    cases = list(ET.parse(junit).getroot().iter("testcase"))
    failures = {case.attrib["name"] for case in cases if case.find("failure") is not None}
    if result != 1 or failures != set(CASES) or len(cases) != 2:
        raise ValueError("legacy failures did not reproduce exactly on baseline")
    value = {
        "schema": "quantbt.q12111.legacy_baseline_comparison.v1",
        "status": "TWO_PREEXISTING_FAILURES_REPRODUCED_NOT_TEST_PASS",
        "baseline_commit": subprocess.check_output(["git", "rev-parse", BASE], cwd=ROOT).decode().strip(),
        "archive_sha256": hashlib.sha256(archive).hexdigest(),
        "test_sha256": hashlib.sha256(old_test).hexdigest(),
        "failures": sorted(failures), "production_source_modified": False,
        "outstanding_scope": "LEGACY_NAUTILUS_OPTIONS_NOT_Q12111_PACKAGE_COORDINATION",
    }
    with (LANE / "legacy-baseline-comparison.json").open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2)
        stream.write("\n")
    print(json.dumps(value, sort_keys=True))


if __name__ == "__main__":
    main()
