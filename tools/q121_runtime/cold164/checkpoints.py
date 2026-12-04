"""Approved, lossless-indexed checkpoint projection of existing native facts."""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import json

import numpy as np

from ..campaign164_store import require
from .archives import ArchiveDeclaration, _history, inspect_archive
from .packets import ColdPacket, freeze

CONVENTION = "requested_checkpoint_projection_v1"
_SCALARS = ("clocks", "identities", "nav", "valid", "flow_counts")
_GROUPS = {
    "account": ("account_ids", "account_nav", "account_valid"),
    "wallet": ("wallet_keys", "wallet_counts"),
    "position": ("position_keys", "position_lots", "position_basis", "position_value", "position_valid"),
    "price": ("price_keys", "price_clocks", "price_revisions", "price_values"),
}


def _equal(a, b):
    return a.shape == b.shape and a.dtype == b.dtype and a.tobytes() == b.tobytes()


def same_recorded_state(h, issues, left, right):
    """Exact bytes, clocks, masks and issues; kind alone is not economic state."""
    if tuple(issues[left]) != tuple(issues[right]):
        return False
    if any(not _equal(h[key][left:left + 1], h[key][right:right + 1]) for key in _SCALARS):
        return False
    for group, names in _GROUPS.items():
        a = slice(*map(int, h[group + "_offsets"][left:left + 2]))
        b = slice(*map(int, h[group + "_offsets"][right:right + 2]))
        if any(not _equal(h[name][a], h[name][b]) for name in names):
            return False
    return True


@dataclass(frozen=True)
class CheckpointProjection:
    record: object

    @property
    def identity(self):
        return sha256(json.dumps(self.record, sort_keys=True, default=_json_value,
                                 allow_nan=False, separators=(",", ":")).encode()).hexdigest()


def _json_value(value):
    from collections.abc import Mapping
    if isinstance(value, Mapping):
        return dict(value)
    raise TypeError(type(value).__name__)


def project_checkpoints(packet: ColdPacket, declaration: ArchiveDeclaration, *, convention: str):
    require(convention == CONVENTION, "explicit approved checkpoint convention required")
    inspection = inspect_archive(packet, declaration)
    remaining = set(inspection["blockers"]) - {
        "CHECKPOINT_CONVENTION_NOT_APPROVED", "DUPLICATE_MARK_TIMES_REQUIRE_REVIEWED_PROJECTION"}
    require(not remaining, "checkpoint source BLOCKED: " + ",".join(sorted(remaining)))
    h = _history(packet)
    require(h["kinds"].dtype.kind == "u" and np.all(np.isin(h["kinds"], range(6))),
            "known typed native observation kinds required")
    plan = packet.request.get("observation_plan")
    require(plan is not None and plan.get("schema_version") == 1 and plan.get("capture_events") is True,
            "original explicit event observation plan required")
    opening, closing = plan.get("opening_at"), packet.request.get("as_of")
    grid = plan.get("grid_times")
    require(type(opening) is int and type(closing) is int and opening < closing,
            "explicit opening/closing horizon required")
    require(type(grid) in (tuple, list) and all(type(t) is int for t in grid)
            and list(grid) == sorted(set(grid)) and all(opening <= t <= closing for t in grid),
            "ordered unique in-horizon requested grid required")
    selected = [int(i) for i in np.flatnonzero(np.isin(h["kinds"], [0, 4, 5]))]
    times = h["clocks"][:, 0]
    expected = {0: [opening], 4: list(grid), 5: [closing]}
    for kind, required in expected.items():
        actual = [int(times[i]) for i in selected if h["kinds"][i] == kind]
        require(actual == required, "missing, repeated or unrequested checkpoint kind " + str(kind))
    require(int(times[0]) == opening and int(times[-1]) == closing,
            "full history must cover the original exact horizon")
    issues = packet.header["history_header"]["issues"]
    grouped = {}
    for i in selected:
        grouped.setdefault(int(times[i]), []).append(i)
    points, references = [], []
    for time_ns, indices in grouped.items():
        if len(indices) > 1:
            kinds = sorted(int(h["kinds"][i]) for i in indices)
            require(kinds in ([0, 4], [4, 5]), "unapproved coincident checkpoint kinds")
            require(all(same_recorded_state(h, issues, indices[0], i) for i in indices[1:]),
                    "coincident checkpoint state differs: BLOCKED")
        first = indices[0]
        valid = bool(h["valid"][first])
        points.append(dict(time_ns=time_ns, sequence=0,
                           available_at_ns=int(h["clocks"][first, 2]),
                           equity=float(h["nav"][first]) if valid else None,
                           status="VALID" if valid else "UNVALUED", segment_id="saved-account",
                           active_exposure=None, event_refs=["history:" + str(i) for i in indices]))
        references.append(dict(time_ns=time_ns, source_rows=indices,
                               kinds=[int(h["kinds"][i]) for i in indices]))
    sidecar = dict(inspection)
    sidecar.update(convention=CONVENTION, historical_c1_blockers=list(inspection["blockers"]),
                   blockers=[], status="CHECKPOINT_MAPPING_QUALIFIED_NOT_EVENTWISE_VALIDITY",
                   selected_source_rows=selected,
                   nonselected_event_rows=[i for i in range(len(times)) if i not in set(selected)],
                   checkpoint_references=references,
                   invalid_selected_rows=[i for i in selected if not h["valid"][i]],
                   sample_intervals_ns=[points[i]["time_ns"] - points[i - 1]["time_ns"]
                                        for i in range(1, len(points))],
                   daily_frequency_claim=False, all_event_valid_claim=False,
                   state_comparison="ALL_RECORDED_STATE_EXCEPT_KIND_EXACT_BYTES")
    return CheckpointProjection(freeze(dict(schema=CONVENTION, points=points, sidecar=sidecar)))
