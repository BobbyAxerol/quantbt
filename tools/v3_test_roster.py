"""Opt-in pytest routing for explicitly enumerated historical cases."""

from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path

import pytest


ROSTER = Path(__file__).resolve().parents[1] / "tests" / "v3_history_roster.json"
CORE_ARCHIVE_ROSTER = Path("tests/core_archive_roster.json")
_HISTORICAL_ONLY = pytest.StashKey[bool]()


def load_history(root: Path, *, groups: frozenset[str] | None = None) -> frozenset[str]:
    return _load_history(
        root, ROSTER.read_bytes(), "quantbt.test-v3-history.v1", "V3", groups=groups,
    )


def _load_history(
    root: Path, raw: bytes, schema: str, label: str, *, groups: frozenset[str] | None = None,
) -> frozenset[str]:
    payload = json.loads(raw)
    if payload["schema"] != schema:
        raise ValueError(f"unknown {label} test roster schema")
    selected = set()
    matched = set()
    for file, row in payload["files"].items():
        relative = Path(file)
        if not relative.parts or relative.is_absolute() or relative.parts[0] != "tests" or ".." in relative.parts:
            raise ValueError(f"invalid {label} roster test path {file!r}")
        test = root / relative
        if sha256(test.read_bytes()).hexdigest() != row["sha256"]:
            raise ValueError(f"review {label} roster after editing {file}")
        nodes = row["nodes"]
        if not nodes or len(nodes) != len(set(nodes)):
            raise ValueError(f"empty or duplicate {label} test IDs for {file}")
        for name in nodes:
            if not name.startswith("test_") or any(c in name for c in ("\n", "\r")):
                raise ValueError(f"invalid {label} test ID {name!r}")
            nodeid = f"{relative.as_posix()}::{name}"
            selected.add(nodeid)
            if groups is None or row["group"] in groups:
                matched.add(nodeid)
    if len(selected) != payload["historical_count"]:
        raise ValueError(f"{label} roster case count differs from its manifest")
    return frozenset(matched)


def pytest_addoption(parser):
    parser.addoption(
        "--v3-test-lane", choices=("current", "historical"), default=None,
        help="Select active or explicitly registered historical V3 cases.",
    )
    parser.addoption(
        "--core-archive-collection", type=Path, default=None,
        help="Route reviewed Core archive cases and record the exact IDs collected for the local gate.",
    )


@pytest.hookimpl(trylast=True)
def pytest_collection_modifyitems(config, items):
    lane = config.getoption("--v3-test-lane")
    archive_receipt = config.getoption("--core-archive-collection")
    if lane is None and archive_receipt is None:
        return
    try:
        historical = load_history(config.rootpath) if lane else frozenset()
        archive = frozenset()
        if archive_receipt is not None:
            if lane != "current":
                raise ValueError("Core archive routing requires the current V3 lane")
            raw = (config.rootpath / CORE_ARCHIVE_ROSTER).read_bytes()
            archive = _load_history(config.rootpath, raw, "quantbt.test-core-archive.v1", "Core archive")
            if not archive:
                raise ValueError("Core archive roster is empty")
            if archive & historical:
                raise ValueError("Core archive and V3 historical rosters overlap")
            collected = sorted(item.nodeid for item in items if item.nodeid in archive)
            with archive_receipt.open("x", encoding="utf-8") as stream:
                json.dump({"manifest_sha256": sha256(raw).hexdigest(), "nodes": collected}, stream)
    except (OSError, ValueError, KeyError, TypeError) as error:
        label = "Core archive/V3" if archive_receipt is not None else "V3"
        raise pytest.UsageError(f"{label} test roster preflight: {error}") from error
    keep, dropped = [], []
    for item in items:
        registered = item.nodeid in historical
        group = keep if registered == (lane == "historical") and item.nodeid not in archive else dropped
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
