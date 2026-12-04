"""Resume unexecuted pytest cases, not optimizer or financial-state recovery."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET

from regression16 import GROUPS
from source16 import verify

ROOT = Path(__file__).resolve().parents[2]
LANE = ROOT / ".maturin/q121-16/attempt-001"


def node_id(case):
    return case.attrib["classname"].replace(".", "/") + ".py::" + case.attrib["name"]


def remaining_shards(ordered, completed, size=96):
    if len(ordered) != len(set(ordered)) or not set(completed) <= set(ordered):
        raise ValueError("duplicate/foreign test identity in resume inventory")
    remaining = [n for n in ordered if n not in completed]
    return [remaining[i:i + size] for i in range(0, len(remaining), size)]


def inventory():
    verify()
    receipt = json.loads((LANE / "mature-meta-final/receipt.json").read_text())
    if receipt["status"] != "FAIL_RETAINED" or receipt["exit_code"] != 2 or not receipt["source_unchanged"]:
        raise ValueError("only the recorded graceful partial test run is resumable")
    original = LANE / "mature.xml"
    cases = list(ET.parse(original).getroot().iter("testcase"))
    if any(c.find("failure") is not None or c.find("error") is not None for c in cases):
        raise ValueError("partial numerical failure must be reviewed, not treated as completed")
    completed = {node_id(c) for c in cases}
    collected = subprocess.check_output([sys.executable, "tools/q121_runtime/pytest_runner.py",
        "--collect-only", "-q", *GROUPS["mature"], "-p", "no:cacheprovider"], cwd=ROOT, text=True)
    ordered = [line for line in collected.splitlines() if line.startswith("tests/") and ".py::" in line]
    if not ordered:
        raise ValueError("empty mature test inventory")
    value = dict(schema="quantbt.q12116.test_shards.v1", scope="PYTEST_CASES_ONLY_NOT_WFO_RECOVERY",
        original_partial_sha256=hashlib.sha256(original.read_bytes()).hexdigest(),
        collected=len(ordered), completed=sorted(completed),
        completed_passed=sum(c.find("skipped") is None for c in cases),
        completed_skipped=sum(c.find("skipped") is not None for c in cases),
        shards=remaining_shards(ordered, completed), ordered=ordered)
    path = LANE / "mature-shard-inventory.json"
    if path.exists():
        if json.loads(path.read_text()) != value:
            raise ValueError("immutable resume inventory changed")
    else:
        with path.open("x") as stream:
            json.dump(value, stream, sort_keys=True, indent=2)
            stream.write("\n")
    return value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--shard", type=int, required=True)
    args = parser.parse_args()
    value = inventory()
    if not 0 <= args.shard < len(value["shards"]):
        raise ValueError("unregistered shard")
    name = "mature-rest-" + str(args.shard)
    output = LANE / (name + ".xml")
    if output.exists():
        raise ValueError("never overwrite a completed shard")
    return subprocess.call([sys.executable, "tools/q121_runtime/pytest_runner.py", "-q",
        *value["shards"][args.shard], "-p", "no:cacheprovider", "--tb=short",
        "--basetemp=" + str(LANE / "scratch/pytest" / name), "--junitxml=" + str(output)], cwd=ROOT)


if __name__ == "__main__":
    raise SystemExit(main())
