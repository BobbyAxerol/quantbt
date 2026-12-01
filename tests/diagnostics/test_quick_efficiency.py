"""RI-03 Quick immutable tape, literal arithmetic and public preflight."""

from dataclasses import FrozenInstanceError, replace
from fractions import Fraction

import pytest

from quantbt.diagnostics import (
    AccessPolicy, AccessWitness, EvidenceBudget, InMemoryEvidenceSource, QuantBTDiagnostics,
    QuickCloseV1, QuickEfficiencyRuleV1, build_quick_efficiency_tape,
)
from quantbt.diagnostics.apf.errors import ResourceLimit
from tests.diagnostics.test_quick_preflight import HOUR, SOURCE_ROLE, account, inputs


RULE = QuickEfficiencyRuleV1(HOUR, 2, .25, .75, 2 * HOUR)


def close(start, value, *, delay=0, sequence=1):
    begin, end = start * HOUR, (start + 1) * HOUR
    witness = AccessWitness(f"reviewed-close-{start}", SOURCE_ROLE, begin, end, end)
    return QuickCloseV1(begin, end, end, end + delay, sequence, value, witness)


def arguments(bars, *, rule=RULE, cutoff=12 * HOUR, ready=0):
    rule_access = AccessWitness(rule.identity, SOURCE_ROLE, -HOUR, 0, ready)
    grants = (rule.identity, *(bar.source.manifest_id for bar in bars if bar.available_ns <= cutoff))
    access = AccessPolicy("tape-reader", (SOURCE_ROLE,), grants, cutoff, "diagnostic")
    return dict(scope_id="published-reference", bars=bars, rule=rule, rule_access=rule_access, access=access)


def build(bars, **options):
    return build_quick_efficiency_tape(**arguments(bars, **options))


def labels(tape):
    return [row.label for row in tape.context.observations]


def reasons(tape):
    return [row["reason"] for row in tape.audit.data["observations"]]


def test_quick_efficiency_oracle_with_monotone_reversal_and_intermediate_ratio():
    prices = (100, 102, 104, 103, 104, 107)
    bars = tuple(close(i, value) for i, value in enumerate(prices))
    tape = build(bars)
    expected = [None, None, Fraction(1), Fraction(1, 3), Fraction(0), Fraction(1)]
    audit = tape.audit.data["observations"]
    assert [row["efficiency_ratio"] for row in audit[:2]] == expected[:2]
    assert [row["efficiency_ratio"] for row in audit[2:]] == pytest.approx(list(map(float, expected[2:])))
    assert labels(tape) == ["UNKNOWN", "UNKNOWN", "EFFICIENT", "MIXED_EFFICIENCY", "CHOP_LIKE", "EFFICIENT"]
    assert reasons(tape) == ["WARMUP"] * 2 + ["VALID"] * 4
    assert [row["state_ref"] for row in audit] == [
        tape.context.witness(state).manifest_id for state in tape.context.observations
    ]
    assert tape.context.axis_id == "trend_efficiency"
    assert tape.audit.data["capability"] == "IMMUTABLE_TAPE"
    assert len(tape.context.observations[2].dependencies) == 4


@pytest.mark.parametrize("low,high,label", [(.5, .8, "CHOP_LIKE"), (.2, .5, "EFFICIENT")])
def test_quick_efficiency_thresholds_are_explicit_and_inclusive(low, high, label):
    rule = replace(RULE, chop_at_or_below=low, efficient_at_or_above=high)
    tape = build(tuple(close(i, value) for i, value in enumerate((100, 103, 102))), rule=rule)
    assert tape.audit.data["observations"][-1]["efficiency_ratio"] == .5
    assert labels(tape)[-1] == label


def test_quick_efficiency_flat_gap_and_missing_close_have_separate_unknown_reasons():
    observations = ((0, 100), (1, 100), (2, 100), (4, 101), (5, 102), (6, None),
                    (7, 103), (8, 104), (9, 105))
    tape = build(tuple(close(t, price) for t, price in observations))
    assert reasons(tape) == ["WARMUP", "WARMUP", "FLAT_UNDEFINED", "GAP_RESET", "WARMUP",
                              "MISSING_CLOSE", "WARMUP", "WARMUP", "VALID"]
    assert labels(tape) == ["UNKNOWN"] * 8 + ["EFFICIENT"]
    assert all(row["efficiency_ratio"] is None for row in tape.audit.data["observations"][:8])


def test_quick_efficiency_keeps_finite_ratio_for_large_alternating_positive_closes():
    tape = build(tuple(close(i, value) for i, value in enumerate((1., 1e308, 1.))))
    assert tape.audit.data["observations"][-1]["efficiency_ratio"] == 0
    assert labels(tape)[-1] == "CHOP_LIKE"


def test_quick_efficiency_rule_ready_at_actual_delivery_emits_no_earlier_publications():
    bars = tuple(close(i, 100 + i) for i in range(5))
    tape = build(bars, ready=3 * HOUR)
    assert [row.available_ns for row in tape.context.observations] == [3 * HOUR, 4 * HOUR, 5 * HOUR]
    assert labels(tape) == ["EFFICIENT"] * 3
    assert tape.audit.data["observations"][0]["window_rows"] == 3
    assert bars[0].source in tape.context.observations[0].dependencies


def test_quick_efficiency_unauthorized_future_close_is_outside_the_published_prefix():
    bars = tuple(close(i, 100 + i) for i in range(5))
    args = arguments(bars, cutoff=3 * HOUR)
    first = build_quick_efficiency_tape(**args)
    changed = bars[:3] + (replace(bars[3], close=500.), bars[4])
    assert build_quick_efficiency_tape(**(args | {"bars": changed})) == first
    extended = build(changed, cutoff=5 * HOUR)
    assert extended.context.observations[:3] == first.context.observations
    assert extended.audit.data["observations"][:3] == first.audit.data["observations"]


def test_quick_efficiency_changed_raw_close_changes_dependent_publication_even_with_same_label():
    bars = tuple(close(i, 100 + i) for i in range(5))
    prior, revised = build(bars), build(bars[:1] + (replace(bars[1], close=100.5),) + bars[2:])
    assert labels(prior) == labels(revised)
    assert prior.context.observations[0] == revised.context.observations[0]
    assert prior.context.observations[2].revision != revised.context.observations[2].revision
    assert prior.context.observations[4] == revised.context.observations[4]
    assert prior.audit.identity != revised.audit.identity


def test_quick_efficiency_bound_rule_and_granted_close_required_before_materialization():
    bars = (close(0, 100), close(1, 101), close(2, 102))
    args = arguments(bars)
    with pytest.raises(PermissionError, match="exact frozen"):
        build_quick_efficiency_tape(**(args | {"rule": replace(RULE, lookback=1)}))
    denied = replace(args["access"], manifests=(RULE.identity, bars[1].source.manifest_id, bars[2].source.manifest_id))
    with pytest.raises(PermissionError, match="authorized"):
        build_quick_efficiency_tape(**(args | {"access": denied}))
    with pytest.raises(PermissionError, match="descriptive"):
        build_quick_efficiency_tape(**(args | {"access": replace(args["access"], purpose="selection")}))


@pytest.mark.parametrize("bad", [0, -1, float("inf"), float("nan"), True])
def test_quick_efficiency_rejects_invalid_close_without_converting_to_zero(bad):
    with pytest.raises(ValueError, match="close"):
        close(0, bad)


def test_quick_efficiency_refuses_early_publication_and_unready_source():
    with pytest.raises(ValueError, match="completed close"):
        replace(close(0, 100), available_ns=HOUR - 1)
    row = close(0, 100)
    with pytest.raises(ValueError, match="registered witness"):
        replace(row, source=replace(row.source, ready_ns=HOUR + 1))


@pytest.mark.parametrize("kind", ["duplicate", "overlap", "reversed", "decreasing_delivery", "off_grid"])
def test_quick_efficiency_requires_unambiguous_input_and_delivery_chronology(kind):
    first, second = close(0, 100), close(1, 105)
    if kind == "decreasing_delivery":
        bars = (replace(first, available_ns=3 * HOUR), second)
    elif kind == "off_grid":
        source = replace(second.source, end_ns=3 * HOUR, ready_ns=3 * HOUR)
        shifted = replace(second, start_ns=HOUR + 1, end_ns=2 * HOUR + 1, known_ns=3 * HOUR,
                          available_ns=3 * HOUR, source=source)
        bars = (first, shifted)
    else:
        bars = {"duplicate": (first, first), "overlap": (first, replace(first, sequence=2)),
                "reversed": (second, first)}[kind]
    with pytest.raises(ValueError, match="grid and delivery"):
        build(bars)


def test_quick_efficiency_delayed_close_expires_at_observation_age_and_resets_window():
    bars = (close(0, 100), close(1, 101), close(2, 102, delay=2 * HOUR),
            close(3, 103, delay=HOUR, sequence=2), close(4, 104, sequence=3))
    tape = build(bars)
    assert reasons(tape) == ["WARMUP", "WARMUP", "EXPIRED_BEFORE_DELIVERY", "WARMUP", "WARMUP"]
    stale = tape.context.observations[2]
    assert stale.expires_ns == stale.available_ns == 5 * HOUR
    assert stale.label == "UNKNOWN"


def test_quick_efficiency_sources_and_audit_are_immutable_and_bounded():
    bars = tuple(close(i, 100 + i) for i in range(4))
    args = arguments(bars)
    tape = build_quick_efficiency_tape(**args)
    audit = tape.audit.data
    audit["observations"].clear()
    assert len(tape.audit.data["observations"]) == 4
    with pytest.raises(FrozenInstanceError):
        tape.context.observations[0].label = "EFFICIENT"
    with pytest.raises(ResourceLimit, match="row budget"):
        build_quick_efficiency_tape(**args, budget=EvidenceBudget(max_rows=3))
    with pytest.raises(ResourceLimit, match="byte budget"):
        build_quick_efficiency_tape(**args, budget=EvidenceBudget(max_total_bytes=100))


def test_public_quick_preflight_uses_efficiency_tape_without_backdating_or_resurrection():
    bars = (close(0, 100), close(1, 101), close(2, 102, sequence=2))
    tape = build(bars)
    evidence = account(end=7)
    args = inputs(evidence)
    context = tape.context
    extra = tuple(ref.manifest_id for row in context.observations
                  for ref in (context.witness(row), *row.dependencies))
    granted = tuple(dict.fromkeys(args["access"].manifests + extra))
    args.update(context=context, access=replace(args["access"], manifests=granted))
    service = QuantBTDiagnostics(InMemoryEvidenceSource((evidence,)))
    periods = service.preflight_quick(**args).data["binding"]["periods"]
    assert [row["label"] for row in periods] == ["UNKNOWN"] * 4 + ["EFFICIENT"] + ["UNKNOWN"] * 2
    assert periods[4]["state_ref"] == tape.audit.data["observations"][-1]["state_ref"]
    assert periods[5]["reason"] == "STATE_EXPIRED_AT_OPEN"
    assert service.work["normalizations"] == service.work["financial_replays"] == 0
