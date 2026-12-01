"""Clocked stage evidence for the existing APF execution comparison."""

from dataclasses import dataclass

from quantbt.mode5.dossier.evidence import EvidenceCatalog
from quantbt.mode5.diagnostics.identity import digest

from ..access import AccessPolicy
from ..regime_catalog import require_regime_catalog_sources
from .contracts import EvidenceBudget, integer, sha, text
from .errors import EvidenceError, ResourceLimit


STAGE_SCHEMA = "quantbt.apf_execution_stages.v1"
STAGES = ("DECISION", "ADMISSION", "ARRIVAL", "FILL", "CARRY", "VALUATION")
_MATCH_FIELDS = ("deployment", "account", "sizing", "cost", "cohort", "currency")
_FACT_FIELDS = {"origin", "stage", "economic_ns", "known_ns", "context", "source", "revision",
                "supersedes", "value", "unavailable"}


@dataclass(frozen=True)
class ExecutionStageReview:
    """An exact catalog pair and its separately requested historical visibility cutoff."""

    catalog: EvidenceCatalog
    expected_ref: dict
    observed_ref: dict
    access: AccessPolicy
    as_known_ns: int
    budget: EvidenceBudget = EvidenceBudget()

    def __post_init__(self):
        if (not isinstance(self.catalog, EvidenceCatalog) or not isinstance(self.access, AccessPolicy)
                or not isinstance(self.budget, EvidenceBudget)):
            raise TypeError("typed access and evidence budget required")
        integer(self.as_known_ns, "decision cutoff")


def _source(data, witness, identity, budget):
    if type(data) is not dict or set(data) != {"schema", "bindings", "anchor", "watermark_ns", "facts"}:
        raise EvidenceError("exact sealed stage evidence required")
    if data["schema"] != STAGE_SCHEMA or data["anchor"] != identity:
        raise EvidenceError("stage source has a different execution evidence anchor")
    bindings = data["bindings"]
    if type(bindings) is not dict or set(bindings) != set(_MATCH_FIELDS):
        raise EvidenceError("deployment, sizing, cost, cohort, account and currency are required")
    for name in _MATCH_FIELDS:
        text(bindings[name], name)
    if integer(data["watermark_ns"]) != witness.end_ns:
        raise EvidenceError("stage source watermark must seal its exact observation window")
    rows = data["facts"]
    if type(rows) is not list or not rows:
        raise EvidenceError("explicit stages or scoped unavailability required")
    if len(rows) > budget.max_rows:
        raise ResourceLimit("execution stage row budget exceeded")
    keys, revisions = {}, set()
    for row in rows:
        if type(row) is not dict or set(row) != _FACT_FIELDS:
            raise EvidenceError("exact clocked stage fact required")
        origin, stage = text(row["origin"], "origin"), text(row["stage"], "stage")
        if stage not in STAGES:
            raise EvidenceError("unknown execution stage")
        for name in ("context", "source", "revision"):
            text(row[name], name)
        observed, known = integer(row["economic_ns"]), integer(row["known_ns"])
        if not witness.start_ns <= observed <= witness.end_ns or not observed <= known <= witness.ready_ns:
            raise EvidenceError("stage observation outside sealed economic or knowledge interval")
        if row["value"] is None:
            text(row["unavailable"], "source-owned missing reason")
        elif row["unavailable"] is not None:
            raise EvidenceError("stage needs either observed value or unavailable reason")
        key = origin, stage
        previous = keys.setdefault(key, [])
        if row["revision"] in revisions or row["supersedes"] != (previous[-1]["revision"] if previous else None):
            raise EvidenceError("stage revisions require one ordered supersession chain")
        if previous and (observed != previous[-1]["economic_ns"] or known <= previous[-1]["known_ns"]):
            raise EvidenceError("revision must preserve economic time and advance knowledge")
        revisions.add(row["revision"])
        previous.append(row)
    return bindings, keys


def _visible(keyed, cutoff):
    out = {}
    for key, rows in keyed.items():
        for row in reversed(rows):
            if row["known_ns"] <= cutoff:
                out[key] = row
                break
    return out


def _view(left, right, cutoff, blockers):
    left, right = _visible(left, cutoff), _visible(right, cutoff)
    pairs = []
    status_by_key = {}
    for origin, stage in sorted(set(left) | set(right), key=lambda key: (key[0], STAGES.index(key[1]))):
        key = origin, stage
        a, b = left.get(key), right.get(key)
        covered = a is not None and b is not None and a["unavailable"] is None and b["unavailable"] is None
        same = covered and a["economic_ns"] == b["economic_ns"] and digest(a["value"]) == digest(b["value"])
        status = "MISSING" if not covered else "MATCH" if same else "DIFFERENT"
        status_by_key[key] = status
        pairs.append(dict(origin=origin, stage=stage, expected=a, observed=b, status=status))
    different = [pair for pair in pairs if pair["status"] == "DIFFERENT"]
    first = min(different, default=None, key=lambda pair: (
        min(pair["expected"]["economic_ns"], pair["observed"]["economic_ns"]),
        STAGES.index(pair["stage"]), pair["origin"]))
    prior_gaps = []
    if first is not None:
        frontier = min(first["expected"]["economic_ns"], first["observed"]["economic_ns"])
        for stage in reversed(STAGES[:STAGES.index(first["stage"])]):
            key = first["origin"], stage
            if status_by_key.get(key) != "MATCH" or left[key]["economic_ns"] > frontier:
                prior_gaps.append(stage)
            else:
                frontier = left[key]["economic_ns"]
        prior_gaps.reverse()
    if blockers:
        verdict = "TUPLE_UNMATCHED"
    elif first and prior_gaps:
        verdict = "EARLIER_STAGE_COVERAGE_INCOMPLETE"
    elif first:
        verdict = "FIRST_VERIFIED_DIFFERENCE"
    else:
        verdict = "NO_VISIBLE_DIFFERENCE" if pairs and all(r["status"] == "MATCH" for r in pairs) else "INSUFFICIENT_COVERAGE"
    return dict(cutoff_ns=cutoff, stage_rows=pairs, first_observed_difference=first,
                first_attributable=first if verdict == "FIRST_VERIFIED_DIFFERENCE" else None,
                earlier_stage_gaps=prior_gaps, attribution_scope="ORIGIN_OF_FIRST_VISIBLE_DIFFERENCE", verdict=verdict)


def stage_comparison(review, *, expected_id, observed_id, asof_ns, bridge_blockers):
    if not isinstance(review, ExecutionStageReview):
        raise TypeError("typed ExecutionStageReview required")
    refs = (review.expected_ref, review.observed_ref)
    witnesses = require_regime_catalog_sources(review.catalog, review.access, *refs)
    if not max(w.start_ns for w in witnesses) <= review.as_known_ns <= asof_ns <= review.access.cutoff_ns:
        raise EvidenceError("stage comparison cutoffs outside the current grant")
    if any(w.ready_ns > asof_ns for w in witnesses):
        raise PermissionError("sealed stage source unavailable at restatement cutoff")
    sizes = [source["bytes"] for source in review.catalog.manifest.data["sources"]]
    if max(sizes) > review.budget.max_artifact_bytes or sum(sizes) > review.budget.max_total_bytes:
        raise ResourceLimit("execution stage bytes exceeded")
    review.catalog.verify_current()
    expected, observed = (_source(review.catalog.require_ref(ref), witness, sha(identity), review.budget)
                          for ref, witness, identity in zip(refs, witnesses, (expected_id, observed_id), strict=True))
    bindings, left = expected
    observed_bindings, right = observed
    mismatch = [key for key in _MATCH_FIELDS if bindings[key] != observed_bindings[key]]
    if (witnesses[0].start_ns, witnesses[0].end_ns) != (witnesses[1].start_ns, witnesses[1].end_ns):
        mismatch.append("sealed_window")
    blockers = sorted(set(bridge_blockers) | {f"STAGE_TUPLE_MISMATCH:{key}" for key in mismatch})
    return dict(schema="quantbt.apf_execution_stage_comparison.v1", sources=list(refs),
                expected_id=expected_id, observed_id=observed_id,
                witness_ids=[w.identity for w in witnesses], expected_bindings=bindings,
                observed_bindings=observed_bindings, blockers=blockers,
                as_known=_view(left, right, review.as_known_ns, blockers),
                restated_diagnostic=_view(left, right, asof_ns, blockers))
