"""Lossless producer mapping checks; deliberately no APF return calculation."""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import json
from typing import Mapping

import numpy as np

from ..campaign164_store import require
from .packets import ColdPacket


@dataclass(frozen=True)
class Revision:
    source_id: str
    revision: int
    depends_on: tuple[tuple[str, int], ...] = ()


def revision_reasons(rows: tuple[Revision, ...]) -> tuple[str, ...]:
    require(type(rows) is tuple and len(rows) <= 256 and all(isinstance(r, Revision) for r in rows),
            "bounded typed archive revisions required")
    nodes = {r.source_id: r for r in rows}
    reasons = set()
    if not rows or len(nodes) != len(rows):
        reasons.add("MISSING_OR_DUPLICATE_SOURCE_REVISION")
    for row in rows:
        if not row.source_id or type(row.revision) is not int or row.revision < 0:
            reasons.add("INVALID_SOURCE_REVISION")
        for source, version in row.depends_on:
            if type(version) is not int or source not in nodes or nodes[source].revision != version:
                reasons.add("DEPENDENCY_REVISION_MISMATCH")
    done, active = set(), set()

    def visit(key):
        if key in active:
            reasons.add("SOURCE_DEPENDENCY_CYCLE")
        elif key not in done:
            active.add(key)
            for source, _ in nodes[key].depends_on:
                if source in nodes:
                    visit(source)
            active.remove(key)
            done.add(key)

    for key in nodes:
        visit(key)
    return tuple(sorted(reasons))


@dataclass(frozen=True)
class ArchiveDeclaration:
    namespace: str
    run_id: str
    artifact_available_at_ns: int
    revisions: tuple[Revision, ...]
    expected_invalid_indices: tuple[int, ...]
    roles: tuple[str, str] = ("research", "retrospective")
    external_flows: str = "UNKNOWN"

    def __post_init__(self):
        require(type(self.expected_invalid_indices) is tuple
                and all(type(i) is int and i >= 0 for i in self.expected_invalid_indices)
                and tuple(sorted(set(self.expected_invalid_indices))) == self.expected_invalid_indices,
                "ordered exact invalid snapshot indices required")


def _history(packet: ColdPacket):
    h = {name.removeprefix("history__"): array for name, array in packet.arrays.items()
         if name.startswith("history__")}
    required = {"clocks", "identities", "kinds", "nav", "valid", "account_offsets", "account_ids",
                "account_nav", "account_valid", "wallet_offsets", "wallet_keys", "wallet_counts",
                "position_offsets", "position_keys", "position_lots", "position_basis", "position_value",
                "position_valid", "price_offsets", "price_keys", "price_clocks", "price_revisions",
                "price_values", "flow_counts"}
    require(set(h) == required, "complete cold history roster required; terminal-only input is insufficient")
    n = len(h["nav"])
    require(n >= 2, "at least two archived observations required")
    for name, shape in {"nav": (n,), "valid": (n,), "clocks": (n, 4), "identities": (n, 3),
                        "kinds": (n,), "flow_counts": (n,)}.items():
        require(h[name].shape == shape, "history shape mismatch: " + name)
    require(h["valid"].dtype.kind == "b" and h["clocks"].dtype.kind == "i"
            and h["identities"].dtype.kind == "u" and h["flow_counts"].dtype.kind == "u",
            "exact clock/identity/validity/flow types required")
    times, economic, available, received = h["clocks"].T
    require(np.all(times[1:] >= times[:-1]) and np.all(economic <= available)
            and np.all(available <= received) and np.all(available <= times), "history causal clock mismatch")
    for values, valid in (("nav", "valid"), ("account_nav", "account_valid"),
                          ("position_value", "position_valid")):
        require(h[valid].dtype.kind == "b" and h[values].shape == h[valid].shape,
                "explicit matching masks required")
        require(np.all(np.isfinite(h[values][h[valid]])) and np.all(np.isnan(h[values][~h[valid]])),
                "valid/invalid NAV or position mask suppressed")
    shapes = {"account": ("account_ids", 1), "wallet": ("wallet_keys", 2),
              "position": ("position_keys", 2), "price": ("price_keys", 2)}
    for group, (keys, width) in shapes.items():
        count = len(h[keys]);offsets = h[group + "_offsets"]
        require(h[keys].shape == ((count,) if width == 1 else (count, width))
                and h[keys].dtype.kind == "u", "history key shape/type mismatch")
        require(offsets.dtype.kind == "i" and offsets.shape == (n + 1,) and offsets[0] == 0
                and offsets[-1] == count and np.all(offsets[1:] >= offsets[:-1])
                and np.all(offsets >= 0) and np.all(offsets <= count), "history offsets mismatch")
    require(h["wallet_counts"].shape == (len(h["wallet_keys"]), 7)
            and h["wallet_counts"].dtype.kind == "i", "seven exact wallet buckets required")
    require(h["account_nav"].shape == (len(h["account_ids"]),)
            and h["position_lots"].shape == h["position_basis"].shape == h["position_value"].shape
            == (len(h["position_keys"]),) and h["position_lots"].dtype.kind == "i",
            "account/position row counts differ")
    require(h["price_clocks"].shape == (len(h["price_keys"]), 3)
            and h["price_revisions"].shape == h["price_values"].shape == (len(h["price_keys"]),),
            "price provenance arrays differ")
    return h


def inspect_archive(packet: ColdPacket, declaration: ArchiveDeclaration) -> dict:
    """Inspect preserved facts, never select checkpoints or generate returns."""
    h = _history(packet)
    require(declaration.namespace and declaration.run_id and type(declaration.artifact_available_at_ns) is int
            and declaration.artifact_available_at_ns > 0, "explicit archive identity/availability required")
    require(declaration.roles == ("research", "retrospective"), "unapproved archive role")
    n = len(h["nav"]);history_header = packet.header["history_header"]
    issues = history_header["issues"]
    require(type(history_header["schema_version"]) is int and history_header["schema_version"] == 1
            and type(history_header["complete"]) is bool and len(issues) == n
            and all(type(row) in (tuple, list) and all(type(reason) is str for reason in row) for row in issues),
            "versioned complete issue rows must survive mapping")
    invalid = tuple(int(i) for i in np.flatnonzero(~h["valid"]))
    require(invalid == declaration.expected_invalid_indices, "archived invalid mask differs from declared input")
    require(all(bool(issues[i]) for i in invalid), "invalid reason suppression")
    require(packet.entry["request_sha256"] == packet.payload_digests["request"], "request revision differs")
    reasons = set(revision_reasons(declaration.revisions))
    reasons.add("CHECKPOINT_CONVENTION_NOT_APPROVED")
    if declaration.artifact_available_at_ns < int(np.max(h["clocks"][:, 2])):
        reasons.add("ARTIFACT_AVAILABILITY_PRECEDES_SAVED_FACTS")
    if np.any(h["clocks"][1:, 0] == h["clocks"][:-1, 0]):
        reasons.add("DUPLICATE_MARK_TIMES_REQUIRE_REVIEWED_PROJECTION")
    if history_header["complete"] is not True or packet.header["native"]["status"] != "COMPLETE":
        reasons.add("INCOMPLETE_HISTORY_OR_ACCOUNT_STATUS")
    known_none = (not packet.arrays["native__capital_flows"].size
                  and not np.any(h["flow_counts"])
                  and not packet.request["operations"]
                  and all(e["kind"] not in {"operation", "capital", "capital_flow"}
                          for e in packet.request["carry_bundle"]["events"]))
    if declaration.external_flows != "ATTESTED_NONE" or not known_none:
        reasons.add("EXTERNAL_FLOW_RECONCILIATION_REQUIRED")
    fx_issues = set()
    currency_count = len(packet.request["currencies"])
    for row in range(n):
        start, stop = h["price_offsets"][row:row + 2]
        fx_rows = [i for i in range(int(start), int(stop)) if h["price_keys"][i, 0] == 0]
        fx = {int(h["price_keys"][i, 1]): i for i in fx_rows}
        require(len(fx) == len(fx_rows), "duplicate FX key cannot be silently selected")
        for currency in range(currency_count):
            index = fx.get(currency)
            if index is None:
                fx_issues.add((row, "FX_MISSING", currency));continue
            at, known, age = map(int, h["price_clocks"][index]);time = int(h["clocks"][row, 0])
            if age < 0 or known < at or known > time or at > time:
                fx_issues.add((row, "FX_CLOCK_INVALID", currency))
            elif time - at > age:
                fx_issues.add((row, "FX_STALE", currency))
            if not np.isfinite(h["price_values"][index]) or h["price_values"][index] <= 0:
                fx_issues.add((row, "FX_INVALID", currency))
    reasons.update(reason for _, reason, _ in fx_issues)
    event_hash = sha256()
    for name in sorted(packet.arrays):
        array = packet.arrays[name]
        event_hash.update(json.dumps([name, array.dtype.str, array.shape]).encode())
        event_hash.update(array.tobytes())
    last_wallet = slice(*map(int, h["wallet_offsets"][-2:]))
    last_positions = slice(*map(int, h["position_offsets"][-2:]))
    return {
        "status": "BLOCKED_POSITIVE_APF_CHAIN_COLD_MAPPING_INSPECTED",
        "blockers": sorted(reasons), "namespace": declaration.namespace, "run_id": declaration.run_id,
        "artifact_available_at_ns": declaration.artifact_available_at_ns, "roles": list(declaration.roles),
        "snapshots": n, "distinct_sampled_times": int(len(np.unique(h["clocks"][:, 0]))),
        "invalid_indices": list(invalid), "invalid_issues": {str(i): list(issues[i]) for i in invalid},
        "event_tape_sha256": event_hash.hexdigest(), "manifest_sha256": packet.manifest_sha256,
        "extra_sha256": packet.extra_sha256, "payload_digests": dict(packet.payload_digests),
        "native_wheel_sha256": packet.entry["native_wheel_sha256"],
        "external_flow_attestation": "SOURCE_BOUND_ATTESTED_NONE" if known_none and declaration.external_flows == "ATTESTED_NONE" else "UNKNOWN",
        "fx_issues": [list(item) for item in sorted(fx_issues)],
        "saved_final_nav_not_recomputed": float(h["nav"][-1]) if h["valid"][-1] else None,
        "terminal_wallet_keys": h["wallet_keys"][last_wallet].tolist(),
        "terminal_wallet_counts": h["wallet_counts"][last_wallet].tolist(),
        "terminal_position_keys": h["position_keys"][last_positions].tolist(),
        "terminal_position_lots": h["position_lots"][last_positions].tolist(),
        "remaining_obligations": list(packet.header["native"]["carry_outstanding"]),
        "canonical_returns": None, "positive_chain_executed": False,
        "genuine_revised_vintage_proof": "NOT_PRESENT", "account_reexecutions": 0,
    }
