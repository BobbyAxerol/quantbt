"""Four/eight-hour evidence clocks, resumable confirmation and sealed axis support."""

from dataclasses import replace
import os
from pathlib import Path

import pytest

from quantbt.diagnostics import (
    AccessPolicy, AccessWitness, DirectoryEvidenceSource, InMemoryEvidenceSource, QuantBTDiagnostics,
    QuickCloseV1, QuickContextV1, QuickEfficiencyRuleV1, RegimeAxisTapeV1,
    RegimeConfirmationSession, RegimeConfirmationV1, build_quick_efficiency_tape,
)
from quantbt.diagnostics.apf import EvidenceError, export_evidence
from quantbt.diagnostics.apf.contracts import EvidenceBudget
from quantbt.diagnostics.apf.errors import ResourceLimit
from quantbt.mode5.diagnostics.identity import canonical
from quantbt.mode5.dossier.records import Record
from tests.diagnostics.test_quick_preflight import HOUR, account, inputs, state


ROLE = "diagnostic_development"
RECIPE = "1" * 64


def provider_fixture():
    scope = "reference"
    rule = QuickEfficiencyRuleV1(4 * HOUR, 1, .3, .6, 12 * HOUR)
    # Each close has its own vintage and availability at its real close.
    witnesses = tuple(AccessWitness(f"close-{i}", ROLE, (i-1)*4*HOUR, i*4*HOUR, i*4*HOUR)
                      for i in range(1, 7))
    bars = tuple(QuickCloseV1(ref.start_ns, ref.end_ns, ref.ready_ns, ref.ready_ns, 2, 100. + i, ref)
                 for i, ref in enumerate(witnesses))
    recipe_witness = AccessWitness(rule.identity, ROLE, -HOUR, 0, 0)
    access = AccessPolicy("raw-efficiency", (ROLE,), (rule.identity, *(w.manifest_id for w in witnesses)),
                          24*HOUR, "diagnostic")
    original = build_quick_efficiency_tape(scope_id=scope, bars=bars, rule=rule,
                                           rule_access=recipe_witness, access=access)
    context = original.context
    confirm = RegimeConfirmationV1(context.axis_id, "confirmed_efficiency", scope, 4*HOUR, 2, rule.identity)
    witness = AccessWitness(confirm.identity, ROLE, -HOUR, 0, 0)
    grants = (confirm.identity, *access.manifests, *(context.witness(row).manifest_id for row in context.observations))
    policy = AccessPolicy("confirmation", (ROLE,), grants, 24*HOUR, "diagnostic")
    return original, dict(rule=confirm, rule_witness=witness, access=policy)


def test_confirmation_one_shot_chunk_and_cold_checkpoint_are_identical():
    raw, registration = provider_fixture()
    recipe = raw.audit.data["rule_id"]
    rows = raw.context.observations
    batch = RegimeConfirmationSession(**registration)
    batch.append(rows, source_recipe_id=recipe)
    assert [row.label for row in batch.tape().context.observations] == ["UNKNOWN", "UNKNOWN"] + ["EFFICIENT"] * 4
    assert batch.tape().reasons[:3] == ("SOURCE_STATE_UNKNOWN", "CONFIRMATION_WARMUP", None)
    chunk = RegimeConfirmationSession(**registration)
    first = chunk.append(rows[:2], source_recipe_id=recipe)
    checkpoint = chunk.checkpoint()
    assert chunk.append(rows[:2], source_recipe_id=recipe) == ()
    assert chunk.checkpoint() == checkpoint
    resumed = RegimeConfirmationSession.resume(Record(checkpoint.payload), expected_id=checkpoint.identity, **registration)
    assert resumed.append(rows[1:4], source_recipe_id=recipe) == tuple(batch.tape().context.observations[2:4])
    resumed.append(rows[4:], source_recipe_id=recipe)
    assert resumed.tape() == batch.tape()
    assert resumed.tape().context.observations[:2] == first
    assert resumed.checkpoint() == batch.checkpoint()
    with pytest.raises(EvidenceError, match="incompatible"):
        revised = registration | {"access": replace(registration["access"], cutoff_ns=25*HOUR)}
        RegimeConfirmationSession.resume(checkpoint, expected_id=checkpoint.identity, **revised)
    with pytest.raises(EvidenceError, match="registered confirmation checkpoint"):
        RegimeConfirmationSession.resume(checkpoint, expected_id=RECIPE, **registration)


def test_confirmation_checkpoint_caps_serialization_without_changing_state(monkeypatch):
    from quantbt.diagnostics import regime_axis

    raw, registration = provider_fixture()
    recipe = raw.audit.data["rule_id"]
    rows = raw.context.observations

    def session(**options):
        result = RegimeConfirmationSession(**(registration | options))
        result.append(rows, source_recipe_id=recipe)
        return result

    original = session().checkpoint()
    expected = original.data
    expected["budget"]["max_total_bytes"] = len(original.payload.encode())
    exact_bytes = len(canonical(expected).encode())
    expected["budget"]["max_total_bytes"] = exact_bytes
    exact = session(budget=EvidenceBudget(max_total_bytes=exact_bytes))
    assert exact.checkpoint().payload == canonical(expected)
    with pytest.raises(ResourceLimit, match="confirmation checkpoint exceeds"):
        session(budget=EvidenceBudget(max_total_bytes=exact_bytes - 1)).checkpoint()

    cap = len(canonical(expected["output"][:2]).encode()) - 1
    limited = session(budget=EvidenceBudget(max_total_bytes=cap))
    emitted = limited.tape().context.observations
    visits = []
    to_dict = regime_axis.asdict

    def track(value):
        if value in emitted:
            visits.append(value.delivery_key)
        return to_dict(value)

    monkeypatch.setattr(regime_axis, "asdict", track)
    with pytest.raises(ResourceLimit, match="confirmation checkpoint exceeds"):
        limited.checkpoint()
    assert visits == [row.delivery_key for row in emitted[:2]]
    assert limited.tape().context.observations == emitted
    assert limited.append(rows, source_recipe_id=recipe) == ()


def test_stale_and_corrected_inputs_cannot_advance_original_checkpoint():
    raw, registration = provider_fixture()
    a, b, c, *_ = raw.context.observations
    stale = replace(b, expires_ns=9*HOUR, revision="stale-raw")
    correction = replace(stale, sequence=3, revision="rewritten-while-running")
    late = replace(c, known_ns=24*HOUR, available_ns=25*HOUR)
    extra = tuple(raw.context.witness(row).manifest_id for row in (stale, correction, late))
    allowed = replace(registration["access"], manifests=registration["access"].manifests + extra)
    session = RegimeConfirmationSession(**(registration | {"access": allowed}))
    recipe = raw.audit.data["rule_id"]
    session.append((a, stale, c), source_recipe_id=recipe)
    assert session.tape().reasons[-1] == "STALE_PENDING_RESET"
    checkpoint = session.checkpoint()
    with pytest.raises(EvidenceError, match="distinct tape vintage"):
        session.append((correction,), source_recipe_id=recipe)
    with pytest.raises(PermissionError, match="cutoff"):
        session.append((late,), source_recipe_id=recipe)
    with pytest.raises(EvidenceError, match="provider recipe"):
        session.append((), source_recipe_id=RECIPE)
    assert session.checkpoint() == checkpoint


def _with_changed_state_grants(raw, registration, *rows):
    access = registration["access"]
    grants = tuple(raw.context.witness(row).manifest_id for row in rows)
    return registration | {"access": replace(access, manifests=(*access.manifests, *grants))}


@pytest.mark.parametrize("expired_index, label, reason", (
    (0, "EFFICIENT", None), (1, "UNKNOWN", "STALE_PENDING_RESET"),
), ids=("outside-window", "inside-window"))
def test_confirmation_uses_fresh_suffix_at_expiry(expired_index, label, reason):
    raw, registration = provider_fixture()
    rows = list(raw.context.observations[1:4])
    changed = replace(rows[expired_index], expires_ns=16 * HOUR)
    rows[expired_index] = changed
    registration = _with_changed_state_grants(raw, registration, changed)
    recipe = raw.audit.data["rule_id"]
    batch = RegimeConfirmationSession(**registration)
    batch.append(tuple(rows), source_recipe_id=recipe)
    chunk = RegimeConfirmationSession(**registration)
    chunk.append(tuple(rows[:2]), source_recipe_id=recipe)
    checkpoint = chunk.checkpoint()
    resumed = RegimeConfirmationSession.resume(Record(checkpoint.payload), expected_id=checkpoint.identity, **registration)
    emission, = resumed.append((rows[-1],), source_recipe_id=recipe)
    assert emission.label == label
    assert resumed.tape().reasons[-1] == reason
    assert resumed.checkpoint() == batch.checkpoint()
    assert RegimeAxisTapeV1.from_record(batch.tape().seal(), expected_id=batch.tape().identity) == resumed.tape()
    dependencies = {witness.manifest_id for witness in emission.dependencies}
    assert raw.context.witness(rows[0]).manifest_id not in dependencies
    assert raw.context.witness(rows[1]).manifest_id in dependencies


def test_confirmation_retains_newer_support_but_resets_at_gap_and_label_change():
    raw, registration = provider_fixture()
    recipe = raw.audit.data["rule_id"]
    rows = raw.context.observations[1:]
    first, second, third, fourth, fifth = rows
    changed_second = replace(second, expires_ns=20 * HOUR)
    rule = replace(registration["rule"], confirmations=3)
    witness = replace(registration["rule_witness"], manifest_id=rule.identity)
    access = _with_changed_state_grants(raw, registration, changed_second)["access"]
    access = replace(access, manifests=(*access.manifests, rule.identity))
    three = RegimeConfirmationSession(rule=rule, rule_witness=witness, access=access)
    three.append((first, changed_second, third, fourth, fifth), source_recipe_id=recipe)
    assert [row.label for row in three.tape().context.observations] == [
        "UNKNOWN", "UNKNOWN", "EFFICIENT", "UNKNOWN", "EFFICIENT",
    ]
    assert three.tape().reasons[3] == "STALE_PENDING_RESET"

    changed_fifth = replace(fifth, label="DIFFERENT")
    two = RegimeConfirmationSession(**_with_changed_state_grants(raw, registration, changed_fifth))
    separated = (first, second, fourth, changed_fifth)
    two.append(separated, source_recipe_id=recipe)
    assert two.tape().reasons == ("CONFIRMATION_WARMUP", None, "GAP_RESET", "CONFIRMATION_WARMUP")
    assert two.tape().context.observations[-1].label == "UNKNOWN"
    checkpoint = two.checkpoint()
    assert two.append(separated, source_recipe_id=recipe) == ()
    assert two.checkpoint() == checkpoint


def _legacy_confirmation_checkpoint(session):
    return Record.of(session.checkpoint().data | {"schema": "quantbt.ri.consecutive_confirmation_checkpoint.v1"})


def test_legacy_confirmation_restores_when_the_complete_prefix_is_proved():
    raw, registration = provider_fixture()
    rows = raw.context.observations[1:4]
    recipe = raw.audit.data["rule_id"]
    rule, witness = registration["rule"], registration["rule_witness"]
    one = replace(rule, confirmations=1)
    one_witness = replace(witness, manifest_id=one.identity, ready_ns=13 * HOUR)
    one_access = replace(registration["access"], manifests=(*registration["access"].manifests, one.identity))
    single = dict(rule=one, rule_witness=one_witness, access=one_access)
    for config in (registration, single):
        owner = RegimeConfirmationSession(**config)
        owner.append(rows[:2], source_recipe_id=recipe)
        previous = _legacy_confirmation_checkpoint(owner)
        restored = RegimeConfirmationSession.resume(previous, expected_id=previous.identity, **config)
        assert restored.tape() == owner.tape()
        assert restored.append(rows[-1:], source_recipe_id=recipe) == owner.append(
            rows[-1:], source_recipe_id=recipe)
        assert restored.checkpoint() == owner.checkpoint()


@pytest.mark.parametrize("before_rule_ready", (False, True), ids=("recorded-reset", "unemitted-prefix"))
def test_legacy_confirmation_with_possible_lost_support_requires_raw_replay(before_rule_ready):
    raw, registration = provider_fixture()
    recipe = raw.audit.data["rule_id"]
    first, second, third, fourth = raw.context.observations[1:5]
    changed = replace(first, expires_ns=16 * HOUR)
    rows = (changed, second, third, fourth)
    rule = replace(registration["rule"], confirmations=3)
    witness = replace(registration["rule_witness"], manifest_id=rule.identity,
                      ready_ns=17 * HOUR if before_rule_ready else 0)
    access = _with_changed_state_grants(raw, registration, changed)["access"]
    access = replace(access, manifests=(*access.manifests, rule.identity))
    options = dict(rule=rule, rule_witness=witness, access=access)
    owner = RegimeConfirmationSession(**options)
    owner.append(rows[:3], source_recipe_id=recipe)
    legacy = _legacy_confirmation_checkpoint(owner).data
    # The legacy reset retained only the last raw row, even when its fresher predecessor was usable.
    legacy["pending"] = legacy["pending"][-1:]
    checkpoint = Record.of(legacy)
    assert checkpoint.data["reasons"] == ([] if before_rule_ready else
           ["CONFIRMATION_WARMUP", "CONFIRMATION_WARMUP", "STALE_PENDING_RESET"])
    with pytest.raises(EvidenceError, match="replay of the original raw state source"):
        RegimeConfirmationSession.resume(checkpoint, expected_id=checkpoint.identity, **options)
    fresh = RegimeConfirmationSession(**options)
    fresh.append(rows, source_recipe_id=recipe)
    assert fresh.tape().context.observations[-1].label == "EFFICIENT"


def test_joint_report_uses_original_opening_microsteps_and_separates_restated_vintage(tmp_path, monkeypatch):
    original, registration = provider_fixture()
    producer = RegimeConfirmationSession(**registration)
    producer.append(original.context.observations, source_recipe_id=original.audit.data["rule_id"])
    confirmed = producer.tape()
    calendar_rows = (state(0,8,label="BEFORE",revision="calendar-1"), state(8,16,label="DURING",revision="calendar-2"),
                     state(16,24,label="AFTER",revision="calendar-3",expires=32))
    calendar_context = QuickContextV1("reviewed_calendar", "reference", calendar_rows)
    calendar = RegimeAxisTapeV1(calendar_context, RECIPE, "DESCRIPTIVE_ONLY")
    evidence = account(end=24)
    options = inputs(evidence)
    request = {key: options[key] for key in ("run","plan","source_dependencies","path_kind")}

    def grant(*tapes):
        original = options["access"]
        dependencies = [identifier for tape in tapes for row in tape.context.observations
                        if row.available_ns <= original.cutoff_ns
                        for identifier in (tape.context.witness(row).manifest_id,
                                           *(ref.manifest_id for ref in row.dependencies))]
        return replace(original, manifests=tuple(dict.fromkeys((*original.manifests, *dependencies))))

    memory = QuantBTDiagnostics(InMemoryEvidenceSource((evidence,)))
    target = export_evidence(evidence, tmp_path/"account")
    folder = QuantBTDiagnostics(DirectoryEvidenceSource(target))
    access = grant(confirmed, calendar)

    def forbidden(*args, **kwargs):
        pytest.fail("joint coverage attempted financial calculation")

    monkeypatch.setattr(QuantBTDiagnostics, "prepare_returns", forbidden)
    result = memory.qualify_regime_axes(**request, access=access, axes=(confirmed,calendar), min_periods=5)
    sealed_axes = tuple(RegimeAxisTapeV1.from_record(Record(tape.seal().payload), expected_id=tape.identity)
                        for tape in (confirmed, calendar))
    assert result == folder.qualify_regime_axes(**request, access=access, axes=sealed_axes, min_periods=5)
    expected = [("UNKNOWN", "BEFORE")]*8 + [("UNKNOWN","DURING")]*5
    expected += [("EFFICIENT","DURING")]*3 + [("EFFICIENT","AFTER")]*8
    assert [tuple(item["label"] for item in row["states"]) for row in result.data["periods"]] == expected
    assert result.data["periods"][12]["states"][0]["provider_reason"] == "CONFIRMATION_WARMUP"
    assert result.data["axes"][1]["alignment"] == "REVIEWED_INTERVAL"
    assert {tuple(row["labels"]):row["status"] for row in result.data["cells"]} == {
        ("UNKNOWN","BEFORE"):"UNKNOWN_COMPONENT", ("UNKNOWN","DURING"):"UNKNOWN_COMPONENT",
        ("EFFICIENT","DURING"):"BELOW_MIN_SUPPORT", ("EFFICIENT","AFTER"):"SUPPORTED",
    }
    future = replace(calendar_rows[0], label="FUTURE", known_ns=25*HOUR, available_ns=25*HOUR,
                     revision="later-correction")
    extended = replace(calendar, context=replace(calendar_context, observations=(*calendar_rows, future)))
    assert memory.qualify_regime_axes(**request, access=access, axes=(confirmed,extended), min_periods=5) == result
    amended = replace(future, label="RESTATED_BEFORE", known_ns=21*HOUR, available_ns=21*HOUR)
    corrected = RegimeAxisTapeV1.restate(calendar,
        context=replace(calendar_context, observations=(*calendar_rows, amended)), recipe_id=RECIPE)
    confirmed_review = RegimeAxisTapeV1.restate(confirmed, context=confirmed.context, recipe_id=confirmed.recipe_id)
    with pytest.raises(EvidenceError, match="common vintage"):
        memory.qualify_regime_axes(**request, access=grant(confirmed,corrected), axes=(confirmed,corrected))
    restated = memory.qualify_regime_axes(**request, access=grant(confirmed_review,corrected),
        axes=(confirmed_review,corrected), vintage="RESTATED")
    with pytest.raises(EvidenceError, match="registered axis tape"):
        RegimeAxisTapeV1.from_record(corrected.seal(), expected_id=calendar.identity)
    assert restated.data["axes"][1]["predecessor_id"] == calendar.identity
    assert restated.data["periods"][0]["states"][1]["label"] == "RESTATED_BEFORE"
    assert result.data["periods"][0]["states"][1]["label"] == "BEFORE"
    with pytest.raises(PermissionError, match="diagnostic access"):
        memory.qualify_regime_axes(**request, access=replace(access,purpose="selection"), axes=(confirmed,calendar))
    with pytest.raises(PermissionError, match="role/manifest"):
        memory.qualify_regime_axes(**request, access=replace(access,manifests=options["access"].manifests),
                                   axes=(confirmed,calendar))
    assert memory.work["normalizations"] == memory.work["financial_replays"] == 0
    path = os.environ.get("QUANTBT_RI_AXIS_QUALIFICATION")
    if path:
        Path(path).write_text(result.payload)
