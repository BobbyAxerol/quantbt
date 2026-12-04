"""Reviewed calendar and retained provider revisions across the public tape boundary."""

from dataclasses import replace

import pytest

from quantbt.core.carry import CarryEvent
from quantbt.diagnostics import (
    AccessPolicy, AccessWitness, InMemoryEvidenceSource, QuantBTDiagnostics, QuickContextV1, QuickStateV1,
    RegimeAxisTapeV1, RegimeCalendarPresetV1, RegimeNamespaceV1, regime_funding_witness,
    review_regime_funding_vintage, review_regime_namespaces,
)
from tests.diagnostics.test_quick_preflight import HOUR, account, inputs


ROLE = "diagnostic_development"
RECIPE = "3" * 64


def policy(*ids, cutoff=30, purpose="diagnostic"):
    return AccessPolicy("review-vintage", (ROLE,), ids, cutoff, purpose)


def model_tape(recipe, start, labels, *, frequency=1):
    states = []
    for time, label in enumerate(labels, start=start):
        begin, end = time * frequency, (time + 1) * frequency
        evidence = AccessWitness(f"original-{recipe[0]}-{time}", ROLE, begin, end, end)
        states.append(QuickStateV1(begin, end, end, end, 1, end + 2 * frequency,
                                  f"{recipe[0]}-{time}", label, ROLE, (evidence,)))
    return RegimeAxisTapeV1(QuickContextV1("market", "one", tuple(states)), recipe, "ASOF_ELIGIBLE")


def tape_grants(tape):
    return [ref.manifest_id for row in tape.context.observations
            for ref in (tape.context.witness(row), *row.dependencies)]


def test_calendar_preset_is_sealed_and_read_through_reviewed_intervals():
    preset = RegimeCalendarPresetV1("historical-calendar", "one", "v1", ((0, HOUR, "FIRST"), (HOUR, 3 * HOUR, "NEXT")))
    witness = AccessWitness(preset.identity, ROLE, 0, 3 * HOUR, 4 * HOUR)
    base = policy(witness.manifest_id, cutoff=4 * HOUR)
    calendar = preset.tape(witness=witness, access=base)
    assert calendar.usage == "DESCRIPTIVE_ONLY" and calendar.recipe_id == preset.identity
    assert RegimeAxisTapeV1.from_record(calendar.seal(), expected_id=calendar.identity) == calendar
    assert calendar.prefix(3 * HOUR).context.observations == ()
    with pytest.raises(PermissionError, match="descriptive calendar"):
        preset.tape(witness=witness, access=replace(base, purpose="selection"))
    with pytest.raises(ValueError, match="exclusive"):
        replace(preset, intervals=((0, 2, "X"), (1, 3, "Y")))

    evidence = account(end=4)
    options = inputs(evidence)
    service = QuantBTDiagnostics(InMemoryEvidenceSource((evidence,)))
    market = model_tape(RECIPE, 0, ("RISK_LOW", "RISK_HIGH", "RISK_HIGH"), frequency=HOUR)
    original_access = options["access"]
    access = replace(original_access, roles=(*original_access.roles, ROLE),
                     manifests=tuple(dict.fromkeys((*original_access.manifests, *tape_grants(market),
                                                    *tape_grants(calendar)))))
    request = {key: options[key] for key in ("run", "plan", "source_dependencies", "path_kind")}
    reviewed = service.qualify_regime_axes(**request, access=access, axes=(market, calendar)).data
    assert reviewed["axes"][1]["alignment"] == "REVIEWED_INTERVAL"
    assert [p["states"][1]["label"] for p in reviewed["periods"]] == ["FIRST", "NEXT", "NEXT", "UNKNOWN"]
    with pytest.raises(PermissionError, match="diagnostic"):
        service.qualify_regime_axes(**request, access=replace(access, purpose="selection"), axes=(market, calendar))


def test_namespace_permutation_and_mapping_revision_do_not_inflate_transitions():
    old = model_tape(RECIPE, 0, ("0", "1"))
    refit = model_tape("4" * 64, 2, ("0", "1"))
    mapping_probe = model_tape("4" * 64, 4, ("1",))
    old_map = RegimeNamespaceV1("engine-old", "fit-1", "reviewed-risk", "review-1", (("0", "LOW"), ("1", "HIGH")))
    new_map = RegimeNamespaceV1("engine-new", "fit-2", "reviewed-risk", "review-2", (("0", "HIGH"), ("1", "LOW")))
    corrected_map = replace(new_map, mapping_revision="review-3", label_mapping=old_map.label_mapping)
    models = ((old, old_map, old_map.witness(old, role=ROLE, ready_ns=2)),
              (refit, new_map, new_map.witness(refit, role=ROLE, ready_ns=4)),
              (mapping_probe, corrected_map, corrected_map.witness(mapping_probe, role=ROLE, ready_ns=5)))
    gates = tuple(ref.manifest_id for _, _, ref in models)
    rights = policy(*gates, *tape_grants(old), *tape_grants(refit), *tape_grants(mapping_probe))
    recorded = tuple((RegimeAxisTapeV1.from_record(tape.seal(), expected_id=tape.identity), mapping, witness)
                     for tape, mapping, witness in models)
    report = review_regime_namespaces(recordings=recorded, access=rights).data
    assert [row["native_label"] for row in report["rows"]] == ["0", "1", "0", "1", "1"]
    assert [row["semantic_label"] for row in report["rows"]] == ["LOW", "HIGH", "HIGH", "LOW", "HIGH"]
    assert [row["boundary"] for row in report["rows"]] == [
        "FIRST_OBSERVATION", "MARKET_TRANSITION", "MODEL_REVISION", "MARKET_TRANSITION", "MAPPING_REVISION"]
    assert report["rows"][2]["model_revision"] == "fit-2"
    assert report["rows"][-1]["mapping_revision"] == "review-3"
    assert review_regime_namespaces(recordings=models, access=rights).data == report
    with pytest.raises(PermissionError, match="future or immature"):
        review_regime_namespaces(recordings=models, access=replace(rights, cutoff_ns=4))
    with pytest.raises(PermissionError, match="exact retained tape"):
        review_regime_namespaces(recordings=((old, new_map, models[0][2]),), access=rights)


def test_namespace_review_seals_each_retained_tape_once(monkeypatch):
    first = model_tape(RECIPE, 0, ("0", "1") * 4)
    second = model_tape("4" * 64, 8, ("0", "1") * 6)
    first_map = RegimeNamespaceV1("first", "one", "reviewed", "orig", (("0", "LOW"), ("1", "HIGH")))
    second_map = RegimeNamespaceV1("second", "two", "reviewed", "orig", (("0", "HIGH"), ("1", "LOW")))
    recordings = ((first, first_map, first_map.witness(first, role=ROLE, ready_ns=8)),
                  (second, second_map, second_map.witness(second, role=ROLE, ready_ns=20)))
    rights = policy(*(witness.manifest_id for _, _, witness in recordings), *tape_grants(first), *tape_grants(second))
    seals, mapping_hashes = [], []
    seal = RegimeAxisTapeV1.seal
    mapping_identity = RegimeNamespaceV1.identity.fget

    def tracked_seal(tape):
        seals.append(tape.recipe_id)
        return seal(tape)

    def tracked_mapping_identity(mapping):
        mapping_hashes.append(mapping.namespace_id)
        return mapping_identity(mapping)

    monkeypatch.setattr(RegimeAxisTapeV1, "seal", tracked_seal)
    monkeypatch.setattr(RegimeNamespaceV1, "identity", property(tracked_mapping_identity))
    report = review_regime_namespaces(recordings=recordings, access=rights)
    assert report.identity == "d0bc98dd6529feb33dd1f487e508b4c9cd9bca5c05ce2deebf222ffbf398f50a"
    assert seals == [first.recipe_id, second.recipe_id]
    assert mapping_hashes == [first_map.namespace_id, second_map.namespace_id]

    missing_dependency = replace(rights, manifests=rights.manifests[:-1])
    with pytest.raises(PermissionError, match="role/manifest not authorized"):
        review_regime_namespaces(recordings=recordings, access=missing_dependency)


def test_funding_uses_inclusive_publication_cutoff_and_separate_rate_vintages():
    request_id = "9" * 64
    estimate = CarryEvent(1, "funding_estimate", (0, 0), 5, 6, 11, 0, rate=".005", received_at=7)
    payment = CarryEvent(2, "funding_payment", (2,), 8, 9, 12, 0, rate=".001", received_at=11)
    e = regime_funding_witness(estimate, source_id=request_id, role=ROLE)
    f = regime_funding_witness(payment, source_id=request_id, role=ROLE)
    access = policy(e.manifest_id, f.manifest_id)
    request = dict(source_id=request_id, estimate=(estimate, e), final=(payment, f), access=access,
                   max_estimate_age_ns=5)
    early = review_regime_funding_vintage(**request, cutoff_ns=6).data
    assert early["estimate"]["status"] == early["final"]["status"] == "MISSING"
    eligible = review_regime_funding_vintage(**request, cutoff_ns=7).data
    assert eligible["estimate"]["rate"] == ".005" and eligible["final"]["rate"] is None
    assert review_regime_funding_vintage(**request, cutoff_ns=10).data["estimate"]["status"] == "STALE"
    assert review_regime_funding_vintage(**request, cutoff_ns=11).data["final"]["rate"] == ".001"
    wrong_suffix = request | {"final": (replace(payment, rate=".999"), f)}
    assert review_regime_funding_vintage(**wrong_suffix, cutoff_ns=7).data == eligible
    with pytest.raises(PermissionError, match="exact owner event"):
        review_regime_funding_vintage(**wrong_suffix, cutoff_ns=11)
    with pytest.raises(PermissionError, match="role/manifest"):
        review_regime_funding_vintage(**(request | {"access": policy(e.manifest_id)}), cutoff_ns=11)
