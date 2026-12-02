"""Opt-in pytest routing for explicitly enumerated historical V3 cases."""

from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path

import pytest


ROSTER = Path(__file__).resolve().parents[1] / "tests" / "v3_history_roster.json"
_HISTORICAL_ONLY = pytest.StashKey[bool]()


def load_history(root: Path, *, groups: frozenset[str] | None = None) -> frozenset[str]:
    payload = json.loads(ROSTER.read_text())
    if payload["schema"] != "quantbt.test-v3-history.v1":
        raise ValueError("unknown V3 test roster schema")
    selected = set()
    matched = set()
    for file, row in payload["files"].items():
        relative = Path(file)
        if not relative.parts or relative.is_absolute() or relative.parts[0] != "tests" or ".." in relative.parts:
            raise ValueError(f"invalid V3 roster test path {file!r}")
        test = root / relative
        if sha256(test.read_bytes()).hexdigest() != row["sha256"]:
            raise ValueError(f"review V3 roster after editing {file}")
        nodes = row["nodes"]
        if not nodes or len(nodes) != len(set(nodes)):
            raise ValueError(f"empty or duplicate V3 test IDs for {file}")
        for name in nodes:
            if not name.startswith("test_") or any(c in name for c in ("\n", "\r")):
                raise ValueError(f"invalid V3 test ID {name!r}")
            nodeid = f"{relative.as_posix()}::{name}"
            selected.add(nodeid)
            if groups is None or row["group"] in groups:
                matched.add(nodeid)
    if len(selected) != payload["historical_count"]:
        raise ValueError("V3 roster case count differs from its manifest")
    return frozenset(matched)


def pytest_addoption(parser):
    parser.addoption(
        "--v3-test-lane", choices=("current", "historical"), default=None,
        help="Select active or explicitly registered historical V3 cases.",
    )


@pytest.hookimpl(trylast=True)
def pytest_collection_modifyitems(config, items):
    lane = config.getoption("--v3-test-lane")
    if lane is None:
        return
    try:
        historical = load_history(config.rootpath)
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise pytest.UsageError(f"V3 test roster preflight: {error}") from error
    keep, dropped = [], []
    for item in items:
        registered = item.nodeid in historical
        group = keep if registered == (lane == "historical") else dropped
        group.append(item)
    # Notify pytest and downstream reporters. Historical executions never count as current.
    if dropped:
        config.hook.pytest_deselected(items=dropped)
    items[:] = keep
    config.stash[_HISTORICAL_ONLY] = lane == "current" and bool(dropped) and not keep


def pytest_sessionfinish(session, exitstatus):
    if exitstatus == pytest.ExitCode.NO_TESTS_COLLECTED and session.config.stash.get(_HISTORICAL_ONLY, False):
        # The supplied file/shard collected tests and every one was explicitly routed to history.
        session.exitstatus = pytest.ExitCode.OK
