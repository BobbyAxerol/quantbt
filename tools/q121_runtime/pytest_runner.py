"""Use name-restricted retained test libraries, never a secondary environment."""
from __future__ import annotations

import base64
import csv
import hashlib
import importlib.abc
import importlib.machinery
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
SITE = ROOT / ".maturin/qms08/release-regression-v1/lib/python3.12/site-packages"
PHASE = os.environ.get("Q121_QUALIFICATION_PHASE", "q121-03")
if PHASE not in {"q121-03", "q121-04", "q121-05", "q121-06", "q121-07", "q121-08", "q121-09", "q121-10", "q121-11", "q121-12", "q121-13", "q121-14", "q121-15", "q121-16"}:
    raise ValueError("unknown qualification phase")
LANE = ROOT / ".maturin" / PHASE / "attempt-001"
LIBRARIES = {"hypothesis": "6.168.3", "sortedcontainers": "2.4.0"}
if PHASE in {"q121-15", "q121-16"}:
    LIBRARIES["cmaes"] = "0.12.0"
HELPERS = {"_hypothesis_globals", "_hypothesis_pytestplugin", "_hypothesis_ftz_detector"}


class TestLibraryFinder(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if path is None and (fullname in LIBRARIES or fullname in HELPERS):
            return importlib.machinery.PathFinder.find_spec(fullname, [str(SITE)])
        return None


def verify():
    pins = {}
    for name, version in LIBRARIES.items():
        metadata = SITE / f"{name}-{version}.dist-info"
        with (metadata / "RECORD").open(newline="") as stream:
            for relative, encoded, _size in csv.reader(stream):
                path = SITE / relative
                allowed_helper = name == "hypothesis" and relative in {helper+".py" for helper in HELPERS}
                if not encoded or not (relative.startswith(name+"/") or relative.startswith(metadata.name+"/") or allowed_helper):
                    continue
                algorithm, expected = encoded.split("=", 1)
                if algorithm != "sha256" or path.is_symlink() or not path.is_file():
                    raise ValueError("retained test library has an unsupported record")
                actual = hashlib.sha256(path.read_bytes()).digest()
                if base64.urlsafe_b64encode(actual).decode().rstrip("=") != expected:
                    raise ValueError(f"retained test library changed: {relative}")
                pins[str(path.relative_to(ROOT))] = actual.hex()
        if not any(key.startswith(str((SITE/name).relative_to(ROOT))+"/") for key in pins):
            raise ValueError("empty test library witness")
    receipt = {"schema": f"quantbt.{PHASE.replace('-', '')}.offline_test_libraries.v1", "versions": LIBRARIES,
        "files": pins, "policy": "NAME_RESTRICTED_RETAINED_TEST_ONLY_NO_ENVIRONMENT_INSTALL"}
    receipt_path = LANE / ("offline-test-libraries-v3.json" if PHASE == "q121-15" else "offline-test-libraries-v2.json")
    if receipt_path.exists():
        if json.loads(receipt_path.read_text()) != receipt:
            raise ValueError("test library pins changed between runs")
    else:
        with receipt_path.open("x") as stream:
            json.dump(receipt, stream, sort_keys=True, indent=2)
            stream.write("\n")
    if PHASE in {"q121-15", "q121-16"}:
        # Spawned scheduler/checkpoint consumers need both the exact optional
        # package and its metadata, never a second environment on sys.path.
        target = LANE / "scratch/pytest/optional-dependencies"
        for relative, expected in pins.items():
            original = ROOT / relative
            name = original.relative_to(SITE)
            if name.parts[0] not in {"cmaes", "cmaes-0.12.0.dist-info"}:
                continue
            destination = target / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            if destination.exists():
                if hashlib.sha256(destination.read_bytes()).hexdigest() != expected:
                    raise ValueError("isolated optional dependency changed")
            else:
                with destination.open("xb") as stream:
                    stream.write(original.read_bytes())
        sys.path.insert(0, str(target))
        os.environ["PYTHONPATH"] = str(target) + os.pathsep + os.environ.get("PYTHONPATH", "")


def main():
    verify()
    sys.meta_path.insert(0, TestLibraryFinder())
    import pytest
    temporary = [f"--basetemp={LANE / 'scratch/pytest/cases'}"] if PHASE in {"q121-10", "q121-11", "q121-12", "q121-13", "q121-14", "q121-15"} else []
    class Progress:
        def pytest_runtest_logstart(self, nodeid, location):
            if PHASE == "q121-15":
                path = LANE / "scratch/pytest/active_test.json"
                path.write_text(json.dumps({"nodeid": nodeid, "phase": PHASE}, sort_keys=True))

    return pytest.main(["-p", "_hypothesis_pytestplugin", "--hypothesis-seed=731",
                        "-p", "no:cacheprovider", *temporary, *sys.argv[1:]], plugins=[Progress()])


if __name__ == "__main__":
    raise SystemExit(main())
