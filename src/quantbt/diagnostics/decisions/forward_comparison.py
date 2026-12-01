"""Summarize exact same-task Mode 4 labels under one preregistered calendar."""

from collections import Counter
from dataclasses import dataclass
from itertools import islice
from math import isfinite
from statistics import mean

from quantbt.mode5.diagnostics.identity import canonical
from quantbt.mode5.dossier.evidence import EvidenceCatalog
from quantbt.mode5.dossier.records import Record, require_text

from ..contracts import require_diagnostic_access
from ..regime_catalog import require_regime_catalog_sources
from .contracts import FoldDecisionEvidence
from .forward_evidence import _require_visible_revision


_SCHEMA = "quantbt.ri.retained_forward_comparison.v1"
_ROSTER = "quantbt.ri.forward_comparison_roster.v1"
_UNAVAILABLE = "RETAINED_OBSERVER_NOT_AVAILABLE_AT_CUTOFF"
_BLOCKERS = (
    "MODE4_OBSERVER_RECEIPT_REQUIRED",
    "FORWARD_RESPONSE_EVIDENCE_REQUIRED",
    "MATCHED_FULL_POLICY_OUTCOMES_REQUIRED",
    "ACTUAL_ACTIVATION_AND_TRANSITION_RECEIPTS_REQUIRED",
    "INDEPENDENT_CONFIRMATION_REQUIRED",
    "NATIVE_EXECUTION_EVIDENCE_REQUIRED",
)


@dataclass(frozen=True)
class RetainedForwardOrigin:
    """The caller's verified original Mode 4 fold and exact catalog pointers."""

    fold: FoldDecisionEvidence
    catalog: EvidenceCatalog
    registration_ref: Record
    evidence_ref: Record

    def __post_init__(self):
        if (not isinstance(self.fold, FoldDecisionEvidence) or not isinstance(self.catalog, EvidenceCatalog)
                or type(self.registration_ref) is not Record or type(self.evidence_ref) is not Record):
            raise TypeError("typed original fold, catalog and exact immutable references required")


def _fields(value, fields):
    if type(value) is not dict or value.keys() != set(fields):
        raise ValueError("unexpected forward comparison roster fields")


def _validate_roster(roster, witness, max_origins):
    _fields(roster, ("schema", "mode", "role", "family_id", "economics_id", "metric_contract_id",
                     "comparison_metric", "challenger", "horizon_ns", "embargo_ns", "protected_windows", "origins"))
    if (roster["schema"] != _ROSTER or roster["mode"] != "MODE4" or roster["role"] != witness.role
            or roster["comparison_metric"] != "RAW_SHARPE_LABEL" or roster["challenger"] not in ("PROPOSED", "APPLIED")
            or type(roster["horizon_ns"]) is not int or roster["horizon_ns"] <= 0
            or type(roster["embargo_ns"]) is not int or roster["embargo_ns"] < 0):
        raise ValueError("explicit bounded Mode 4 development comparison contract required")
    for name in ("family_id", "economics_id", "metric_contract_id"):
        require_text(roster[name])
    entries, windows = roster["origins"], roster["protected_windows"]
    if (type(entries) is not list or not 0 < len(entries) <= max_origins
            or type(windows) is not list or len(windows) > max_origins):
        raise ValueError("bounded original origin and protected window rosters required")
    ids, origins, groups = set(), {}, {}
    for row in entries:
        names = ("fold_id", "group_id", "origin_ns", "information_cutoff_ns", "start_ns", "stop_ns", "nominal_ns")
        _fields(row, names)
        fold_id, group_id = row["fold_id"], row["group_id"]
        require_text(fold_id)
        require_text(group_id)
        if (any(type(row[name]) is not int for name in names[2:]) or fold_id in ids
                or row["stop_ns"] - row["start_ns"] != roster["horizon_ns"]
                or not witness.ready_ns < row["information_cutoff_ns"] <= row["origin_ns"] < row["start_ns"]
                or row["nominal_ns"] < row["stop_ns"]):
            raise ValueError("unique registered folds with an equal horizon and pre-origin availability required")
        ids.add(fold_id)
        window = tuple(row[name] for name in names[2:])
        if groups.setdefault(group_id, window) != window or origins.setdefault(row["origin_ns"], group_id) != group_id:
            raise ValueError("one immutable group for each decision origin and target window required")
    for window in windows:
        _fields(window, ("start_ns", "stop_ns"))
        if (type(window["start_ns"]) is not int or type(window["stop_ns"]) is not int
                or window["start_ns"] >= window["stop_ns"]):
            raise ValueError("exact half-open protected evaluation windows required")
    return ids, groups


def _excluded_groups(roster, groups):
    excluded = {}
    counts = Counter(row["group_id"] for row in roster["origins"])
    chronological = sorted((window[2], window[3], key) for key, window in groups.items())
    for index, (start, stop, key) in enumerate(chronological):
        if counts[key] > 1:
            excluded.setdefault(key, "OVERLAPPING_ORIGIN_GROUP")
        for next_start, _, next_key in chronological[index + 1:]:
            if next_start >= stop:
                break
            excluded.setdefault(key, "OVERLAPPING_TARGET_GROUP")
            excluded.setdefault(next_key, "OVERLAPPING_TARGET_GROUP")
        for window in roster["protected_windows"]:
            left, right = window["start_ns"], window["stop_ns"]
            if start < right and left < stop:
                excluded.setdefault(key, "PURGED_PROTECTED_TARGET_OVERLAP")
            elif start < right + roster["embargo_ns"] and right <= start:
                excluded.setdefault(key, "EMBARGOED_TARGET_GROUP")
    return excluded


def _label_values(origin, comparison):
    outcomes = {item.evaluation_id: item.observation for item in origin.fold.revision.outcomes}
    anchor = outcomes[comparison["anchor"]["evaluation_id"]]
    challenger = outcomes[comparison["challenger"]["evaluation_id"]]
    if (anchor.sample_count, anchor.input_frontier) != (challenger.sample_count, challenger.input_frontier):
        return None
    difference = challenger.raw_sharpe - anchor.raw_sharpe
    if not isfinite(difference):
        raise ValueError("matched label difference exceeds strict numeric bounds")
    return dict(anchor=anchor.raw_sharpe, challenger=challenger.raw_sharpe, challenger_minus_anchor=difference)


def _read_origin(owner, entry, archive, roster, access, cutoff_order, max_report_bytes):
    row = dict(entry, status="MISSING_AT_CUTOFF", reason=_UNAVAILABLE, qualified_origin=None, labels=None)
    if access.cutoff_ns < entry["nominal_ns"]:
        return dict(row, status="PENDING_MATURITY", reason="REGISTERED_FORWARD_MATURITY_NOT_REACHED")
    if archive is None:
        return row
    fold = archive.fold
    if fold.witness.role != roster["role"] or fold.witness.role not in access.roles or fold.witness.manifest_id not in access.manifests:
        raise PermissionError("forward origin role or manifest is not authorized")
    if fold.witness.ready_ns > access.cutoff_ns:
        return row
    registration_ref, evidence_ref = archive.registration_ref.data, archive.evidence_ref.data
    require_regime_catalog_sources(archive.catalog, access, registration_ref, evidence_ref)
    try:
        _require_visible_revision(fold.revision, access.cutoff_ns, cutoff_order)
    except PermissionError:
        return row

    admitted = owner.qualify_forward_origin(
        fold, access=access, catalog=archive.catalog, registration_ref=registration_ref,
        evidence_ref=evidence_ref, cutoff_order=cutoff_order, max_report_bytes=max_report_bytes,
    )
    data = admitted.data
    origin = data["origin"]
    comparison = data["comparison"]
    if (any(origin[key] != entry[field] for key, field in (("origin_ns", "origin_ns"),
            ("information_cutoff_ns", "information_cutoff_ns"), ("forward_start_ns", "start_ns"),
            ("forward_stop_ns", "stop_ns"))) or origin["family_id"] != roster["family_id"]
            or comparison["metric_contract_id"] != roster["metric_contract_id"]
            or comparison["economics_id"] != roster["economics_id"]
            or comparison["challenger_role"] != roster["challenger"]):
        raise ValueError("original origin, arm or label scope differs from the frozen comparison roster")
    row["qualified_origin"] = data
    if comparison["status"] == "MATCHED_RETAINED_LABELS":
        labels = _label_values(archive, comparison)
        if labels is None:
            return dict(row, status="INCOMPATIBLE_OPERAND", reason="EXACT_LABEL_SUPPORT_MISMATCH")
        return dict(row, status="MATCHED_RETAINED_LABELS", reason=None, labels=labels)
    reasons = [blocker["reason"] for blocker in comparison["blockers"]]
    status = "SAME_EVALUATION" if "SAME_EVALUATION_AS_ANCHOR" in reasons else (
        "MISSING_OPERAND" if any(arm["status"] == "MISSING"
                                 for arm in (comparison["anchor"], comparison["challenger"])) else "FAILED_OPERAND")
    return dict(row, status=status, reason=reasons[0])


def compare_forward_origins(owner, origins, *, access, roster_catalog, roster_ref, cutoff_order=None,
                            max_origins=128, max_report_bytes=4 * 1024**2):
    require_diagnostic_access(access)
    if (type(max_origins) is not int or not 0 < max_origins <= 128
            or type(max_report_bytes) is not int or max_report_bytes < 1
            or (cutoff_order is not None and (type(cutoff_order) is not int or cutoff_order < 0))):
        raise ValueError("bounded forward comparison, report size and exact cutoff order required")
    (witness,) = require_regime_catalog_sources(roster_catalog, access, roster_ref)
    roster_catalog.verify_current()
    roster = roster_catalog.require_ref(roster_ref)
    ids, groups = _validate_roster(roster, witness, max_origins)

    supplied = tuple(islice(iter(origins), max_origins + 1))
    if len(supplied) > max_origins or any(type(row) is not RetainedForwardOrigin for row in supplied):
        raise ValueError("bounded original forward archive inputs required")
    by_id = {row.fold.fold_id: row for row in supplied}
    if len(by_id) != len(supplied) or not by_id.keys() <= ids:
        raise ValueError("distinct original archives within the frozen comparison roster required")
    excluded = _excluded_groups(roster, groups)
    rows = []
    origin_array_bytes = 2  # The brackets around the canonical JSON array.
    for entry in roster["origins"]:
        reason = excluded.get(entry["group_id"])
        row = dict(entry, status="EXCLUDED_GROUP", reason=reason, qualified_origin=None, labels=None) if reason else (
            _read_origin(owner, entry, by_id.get(entry["fold_id"]), roster, access, cutoff_order, max_report_bytes))
        separator_bytes = 1 if rows else 0
        origin_array_bytes += separator_bytes + len(canonical(row).encode("utf-8"))
        if origin_array_bytes > max_report_bytes:
            raise ValueError("forward comparison report budget exceeded")
        rows.append(row)
    differences = [row["labels"]["challenger_minus_anchor"] for row in rows if row["labels"] is not None]
    summary = dict(planned_origins=len(rows), matched_origins=len(differences),
                   status_counts=dict(Counter(row["status"] for row in rows)),
                   metric="RAW_SHARPE_LABEL", unit="sharpe_points",
                   mean_difference=mean(differences) if differences else None,
                   positive=sum(value > 0 for value in differences), ties=sum(value == 0 for value in differences),
                   negative=sum(value < 0 for value in differences))
    coverage = "COMPLETE" if len(differences) == len(rows) else "PARTIAL" if differences else "UNAVAILABLE"
    payload = canonical(dict(schema=_SCHEMA, scope="MATCHED_RETAINED_DEVELOPMENT_LABELS", coverage=coverage,
                           cohort_id=Record.of(roster).identity, roster_ref=roster_ref,
                           access_id=access.identity, cutoff_ns=access.cutoff_ns, cutoff_order=cutoff_order,
                           contract={name: roster[name] for name in ("mode", "family_id", "role", "economics_id",
                                     "metric_contract_id", "horizon_ns", "challenger", "embargo_ns", "protected_windows")},
                           summary=summary, origins=rows, blockers=list(_BLOCKERS)))
    if len(payload.encode("utf-8")) > max_report_bytes:
        raise ValueError("forward comparison report budget exceeded")
    return Record(payload)
