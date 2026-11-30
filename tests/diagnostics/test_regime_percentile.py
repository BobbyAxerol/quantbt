"""Independent causal and exact-tie checks for the relative-state provider."""

from dataclasses import replace

import pytest

from quantbt.diagnostics import AccessPolicy, AccessWitness, RegimeAxisTapeV1
from quantbt.diagnostics.apf.contracts import EvidenceBudget
from quantbt.diagnostics.apf.errors import ResourceLimit
from quantbt.diagnostics.regime_percentile import (
    RegimePercentileRuleV1, RegimeScoreV1, build_regime_percentile_tape,
)


def score(end, value, *, available=None, sequence=1):
    delivery = end if available is None else available
    source = AccessWitness(f"score-{end}", "development", end - 1, end, delivery)
    return RegimeScoreV1("quote-risk", end - 1, end, delivery, delivery, sequence, value, source)


def test_threshold_uses_only_earlier_effective_and_delivered_scores():
    rule = RegimePercentileRuleV1("relative-risk", "quote-risk", 1, 4, 2, .2, .8, 5)
    witness = AccessWitness(rule.identity, "development", -1, 0, 0)
    scores = (score(1, 1.), score(2, 4., available=4, sequence=2),
              score(3, 1.), score(4, 1.), score(5, 3.), score(6, None), score(7, 10., available=12))
    access = AccessPolicy("rank", ("development",),
                          (rule.identity, *(row.source.manifest_id for row in scores)), 12, "diagnostic")
    request = dict(scope_id="one-market", rule=rule, rule_witness=witness)
    tape, audit = build_regime_percentile_tape(**request, scores=scores, access=access)
    by_end = {row["effective_end_ns"]: row for row in audit.data["observations"]}
    assert by_end[1]["reason"] == by_end[3]["reason"] == "INSUFFICIENT_PRIOR_SUPPORT"
    assert by_end[4]["rank"] == .5
    assert by_end[4]["prior_score_ids"] == [by_end[end]["source_score_id"] for end in (1, 3)]
    assert by_end[5]["rank"] == .75
    assert by_end[6]["reason"] == "SCORE_MISSING" and by_end[6]["rank"] is None
    assert by_end[7]["reason"] == "SCORE_STALE_AT_DELIVERY"
    assert RegimeAxisTapeV1.from_record(tape.seal(), expected_id=tape.identity) == tape

    prefix_access = replace(access, cutoff_ns=4)
    mutated = scores[:4] + (replace(scores[4], value=1e99),) + scores[5:]
    prefix, prefix_audit = build_regime_percentile_tape(**request, scores=mutated, access=prefix_access)
    assert prefix == tape.prefix(4)
    assert prefix_audit.data["observations"] == audit.data["observations"][:4]
    with pytest.raises(PermissionError, match="role/manifest"):
        build_regime_percentile_tape(**request, scores=mutated, access=replace(access,
            manifests=tuple(m for m in access.manifests if m != "score-1")))


def test_threshold_refuses_cross_basis_and_ambiguous_revisions():
    rule = RegimePercentileRuleV1("relative-risk", "quote-risk", 1, 3, 1, .2, .8, 5)
    witness = AccessWitness(rule.identity, "development", -1, 0, 0)
    row = score(1, 2.)
    access = AccessPolicy("rank", ("development",), (rule.identity, row.source.manifest_id), 1, "diagnostic")
    request = dict(scope_id="one-market", rule=rule, rule_witness=witness, access=access)
    with pytest.raises(ValueError, match="basis"):
        build_regime_percentile_tape(**request, scores=(replace(row, basis_id="base-risk"),))
    with pytest.raises(ValueError, match="revision"):
        build_regime_percentile_tape(**request, scores=(row, replace(row, sequence=2)))


@pytest.mark.parametrize("layout", ("sparse", "missing", "late"))
def test_percentile_budget_tracks_actual_predecessors_and_exact_output_bytes(layout):
    rule = RegimePercentileRuleV1("relative-risk", "quote-risk", 1, 128, 2, .2, .8, 256)
    witness = AccessWitness(rule.identity, "development", -1, 0, 0)
    if layout == "sparse":
        scores = tuple(score(129 * index, 1.) for index in range(1, 97))
    elif layout == "missing":
        scores = tuple(score(index, None) for index in range(1, 97))
    else:
        scores = tuple(score(index, 1., available=200 - index) for index in range(1, 97))
    access = AccessPolicy("budget", ("development",),
                          (rule.identity, *(row.source.manifest_id for row in scores)),
                          max(row.available_ns for row in scores), "diagnostic")
    request = dict(scope_id="one-market", rule=rule, rule_witness=witness, scores=scores, access=access)
    tape, audit = build_regime_percentile_tape(**request)
    assert len(audit.data["observations"]) == 96
    assert all(row["prior_score_ids"] == [] for row in audit.data["observations"])
    exact_size = len(tape.seal().payload.encode()) + len(audit.payload.encode())
    assert exact_size < 64 * 95 * 96 // 2
    assert build_regime_percentile_tape(**request, budget=EvidenceBudget(max_total_bytes=exact_size)) == (tape, audit)
    with pytest.raises(ResourceLimit, match="tape and audit exceed"):
        build_regime_percentile_tape(**request, budget=EvidenceBudget(max_total_bytes=exact_size - 1))


def test_percentile_refuses_dense_references_before_sealing(monkeypatch):
    rule = RegimePercentileRuleV1("relative-risk", "quote-risk", 1, 64, 2, .2, .8, 128)
    witness = AccessWitness(rule.identity, "development", -1, 0, 0)
    scores = tuple(score(index, 1.) for index in range(1, 33))
    access = AccessPolicy("budget", ("development",),
                          (rule.identity, *(row.source.manifest_id for row in scores)), 32, "diagnostic")

    def seal_forbidden(*args):
        pytest.fail("the reference lower bound should refuse before tape serialization")

    monkeypatch.setattr(RegimeAxisTapeV1, "seal", seal_forbidden)
    with pytest.raises(ResourceLimit, match="window references exceed"):
        build_regime_percentile_tape(scope_id="one-market", rule=rule, rule_witness=witness,
                                     scores=scores, access=access, budget=EvidenceBudget(max_total_bytes=8192))
