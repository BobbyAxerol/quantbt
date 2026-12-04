"""Explicit Stage1 round paths and immutable successor cost custody, without native imports."""
from __future__ import annotations

import json
import math
import os
from pathlib import Path

from . import qualify as q

ROOT = q.ROOT
ATTEMPT = Path(".maturin/q121-16-4/attempt-001")
COMMANDS = ("tests-01", "preflight-01", "tests-02", "tests-03", "preflight-02",
            "restore-01", "basket-base-family", "basket-base-generic", "readback-stop-01")
STANDALONE = ("diagnostic-01/receipt.json", "scope-stop.json", "cleanup-01/receipt.json",
              "metadata-01/receipt.json")
TIMING_SCOPE = "GUARD_PREPARATION_THROUGH_TERMINAL_CHECK"


def round_config(round_name=None):
    """Return concrete paths; only consumers opt into the environment fallback."""
    name = os.environ.get("Q121_SPOT_NATIVE_ROUND", "original") if round_name is None else round_name
    if name not in ("original", "bands-v2"):
        raise ValueError("unregistered Stage1 native round: " + str(name))
    successor = name == "bands-v2"
    lane = "stage1-native-bands-v2" if successor else "stage1-native"
    admission = "stage1_band_admission.json" if successor else "stage1_native_admission.json"
    return dict(name=name, lane=ROOT / ATTEMPT / lane,
                admission=ROOT / "docs/upgrades/q121-16-4" / admission,
                scratch=ROOT / ATTEMPT / "scratch" / (lane + "-pytest"))


def _safe(path):
    if path.resolve() != path:
        raise ValueError("symlink/unsafe original evidence: " + str(path))
    return path


def _read(path):
    if not _safe(path).is_file():
        raise ValueError("missing regular original evidence: " + str(path))
    return json.loads(path.read_bytes())


def _pin_map(pins, label):
    if not isinstance(pins, dict) or not pins:
        raise ValueError("nonempty immutable pin map required: " + label)
    for name, sha in pins.items():
        if not isinstance(name, str):
            raise ValueError("unsafe original pin path: " + label)
        path = Path(name)
        if (path.is_absolute() or ".." in path.parts or path.as_posix() != name
                or not path.is_relative_to(ATTEMPT / "stage1-native")):
            raise ValueError("unsafe original pin path: " + name)
        if (not isinstance(sha, str) or len(sha) != 64
                or any(c not in "0123456789abcdef" for c in sha)):
            raise ValueError("invalid original SHA256 pin: " + name)
        absolute = _safe(ROOT / path)
        if not absolute.is_file() or q.digest(absolute) != sha:
            raise ValueError("original evidence custody changed: " + name)
    return pins


def _cost_pins(grant):
    pins = grant.get("inherited_cost_pins", grant.get("inherited_cost_manifest"))
    if ("inherited_cost_pins" in grant and "inherited_cost_manifest" in grant
            and grant["inherited_cost_pins"] != grant["inherited_cost_manifest"]):
        raise ValueError("inherited cost pin aliases differ")
    original = ATTEMPT / "stage1-native"
    expected = {str(original / "commands" / name / "receipt.json") for name in COMMANDS}
    expected.update(str(original / name) for name in STANDALONE)
    if not isinstance(pins, dict) or set(pins) != expected:
        raise ValueError("all nine command and four standalone inherited costs required")
    return _pin_map(pins, "inherited_cost_pins")


def _cost_seconds(pins):
    costs = []
    for name in sorted(pins):
        record = _read(ROOT / name)
        command = Path(name).parent.parent.name == "commands"
        value = record.get("wall_seconds" if command else "seconds")
        if (type(value) not in (int, float) or not math.isfinite(value) or value < 0
                or command and record.get("timing_scope") != TIMING_SCOPE):
            raise ValueError("unknown inherited aggregate cost: " + name)
        costs.append(value)
    total = math.fsum(costs)
    if not math.isfinite(total):
        raise ValueError("unknown inherited aggregate cost")
    return total


def validate_round_grant(grant):
    """Validate additional successor approval, old ledger, and the complete old tree."""
    config = round_config("bands-v2")
    expected = dict(schema="quantbt.q121164.stage1_native_admission.v1",
                    status="OWNER_APPROVED_PREPARATION_THEN_EIGHT_IF_GATES_PASS",
                    amendment="PREFIX125_BANDS_V2", original_native_sessions=2,
                    maximum_total_tranche_sessions=10,
                    evidence_root=str(config["lane"].relative_to(ROOT)),
                    scratch_roots=[str(config["scratch"].relative_to(ROOT)),
                                   str(ATTEMPT / "scratch/observation-v2-import")])
    if any(grant.get(k) != v for k, v in expected.items()):
        raise ValueError("explicit approved bands-v2 round grant required")
    for name, ceiling in (("maximum_native_sessions", 8), ("maximum_run_seconds", 120),
                          ("maximum_total_seconds", 1200), ("maximum_total_tranche_sessions", 10),
                          ("original_native_sessions", 2)):
        if type(grant.get(name)) is not int or not 0 < grant[name] <= ceiling:
            raise ValueError("unapproved successor ceiling: " + name)
    costs = _cost_pins(grant)
    protected = _pin_map(grant.get("protected_original_pins"), "protected_original_pins")
    original = _safe(ROOT / ATTEMPT / "stage1-native")
    actual = set()
    def walk_error(error):
        raise error
    for directory, folders, files in os.walk(original, onerror=walk_error):
        for name in folders:
            _safe(Path(directory) / name)
        for name in files:
            path = _safe(Path(directory) / name)
            if not path.is_file():
                raise ValueError("nonregular protected original evidence")
            actual.add(str(path.relative_to(ROOT)))
    if set(protected) != actual or any(protected.get(k) != v for k, v in costs.items()):
        raise ValueError("complete protected original file manifest required")
    ledger = _safe(original / "native-session-intents")
    paths = sorted(ledger.iterdir()) if ledger.is_dir() else []
    if [p.name for p in paths] != ["01.json", "02.json"]:
        raise ValueError("original two ordered intents must be preserved")
    for path, key in zip(paths, ("index_basket-base-family", "index_basket-base-generic")):
        item = _read(path)
        output = original / key
        if (item.get("key") != key or item.get("output") != str(output.relative_to(ROOT))
                or item.get("request_sha256") != _read(output / "entry.json").get("request_sha256")
                or _read(output / "receipt.json").get("status") != "PASS_BOUNDED_SPOT_PILOT"):
            raise ValueError("original intent/output custody changed")
    stop = _read(original / "scope-stop.json")
    if stop.get("status") != "STOP_NOT_ACCEPTED_ZERO_FILL" or stop.get("native_sessions_spent") != 2:
        raise ValueError("original scope-stop must remain stopped with two sessions")
    _cost_seconds(costs)
    return grant


def inherited_seconds(grant):
    """Charge every frozen prior attempt, including failed preparation and cleanup."""
    validate_round_grant(grant)
    return _cost_seconds(_cost_pins(grant))
