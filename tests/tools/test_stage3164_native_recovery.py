"""Synthetic cold-custody witnesses; no runtime imports or child execution."""
import hashlib
import json
import sys
from types import ModuleType, SimpleNamespace

import pytest

from tools.q121_runtime import stage3164_native_guard as guard
from tools.q121_runtime import stage3164_native_recovery as recovery


CASE_FILES = (
    "entry.json", "receipt.json", "packet-manifest.json", "stage3-native-extra.json",
    "packet-intent.json", "policy-intent.json", "callback-on-failure.json",
    "public-metadata.json", "report-text.json",
)
COMMAND_FILES = ("entry.json", "receipt.json", "command.log", "source-pins.json", "test-roster.json")
CHECKS = ("oracle", "policy-check", "command-check")
SOURCE = {"tools/synthetic.py": "a" * 64}


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding="ascii")


def load(path):
    return json.loads(path.read_text(encoding="ascii"))


@pytest.fixture
def sandbox(tmp_path, monkeypatch):
    parent, docs = tmp_path / "attempt", tmp_path / "docs"
    for name, value in dict(ROOT=tmp_path, PARENT=parent, LANE=parent / "stage3-native",
            DOCS=docs, ADMISSION=docs / "stage3_native_admission.json",
            SCRATCH=parent / "scratch/stage3-native-pytest",
            TARGET=parent / "scratch/observation-v2-import",
            PURE_GATE=parent / "stage3-pure/commands/preflight-02/gate.json",
            PURE_CLOSEOUT=parent / "stage3-pure/docs-final-01/receipt.json").items():
        monkeypatch.setattr(guard, name, value)
    monkeypatch.setattr(recovery.q, "ROOT", tmp_path)
    monkeypatch.setattr(recovery, "AUTHORITY", docs / "stage3_native_recovery.json")

    def digest(path):
        assert path.is_relative_to(tmp_path), "only synthetic evidence may be hashed"
        return hashlib.sha256(path.read_bytes()).hexdigest()

    def denied(*_args, **_kwargs):
        raise AssertionError("cold tests must never execute children or configure a native owner")

    monkeypatch.setattr(recovery.q, "digest", digest)
    monkeypatch.setattr(guard, "source_pins", lambda: dict(SOURCE))
    monkeypatch.setattr(guard, "configure", denied)
    monkeypatch.setattr(guard.shared, "run", denied)
    monkeypatch.setattr(guard.shared.subprocess, "Popen", denied)
    monkeypatch.setattr(guard.shared.subprocess, "check_output", denied)
    save(guard.ADMISSION, dict(guard.LIMITS, schema="quantbt.q121164.stage3_native_admission.v1",
        status="OWNER_APPROVED_PREPARATION_THEN_EIGHT_IF_GATES_PASS", maximum_workers=1,
        numeric_threads=1, maximum_network_requests=0, maximum_builds=0,
        read_only_diagnosis_charge_seconds=5, minimum_disk_reserve_bytes=5 * 1024**3,
        incremental_peak_forecast_bytes=512 * 1024**2, minimum_available_ram_bytes=512 * 1024**2,
        minimum_free_inodes=10000, families=list(guard.FAMILIES), scenarios=list(guard.SCENARIOS),
        facades=list(guard.FACADES), allowed_roles=list(guard.ROLES),
        evidence_root=str(guard.LANE.relative_to(tmp_path)),
        scratch_roots=[str(path.relative_to(tmp_path)) for path in (guard.SCRATCH, guard.TARGET)],
        native_candidate=str((parent / "native-candidate-observation-v2.json").relative_to(tmp_path)),
        pure_gate=str(guard.PURE_GATE.relative_to(tmp_path)), pure_gate_sha256=guard.PURE_GATE_SHA256,
        pure_closeout=str(guard.PURE_CLOSEOUT.relative_to(tmp_path)),
        pure_closeout_sha256=guard.PURE_CLOSEOUT_SHA256,
        native_wheel_sha256="a" * 64, native_extension_sha256="b" * 64))
    return tmp_path


@pytest.fixture
def original(sandbox):
    case = guard.LANE / recovery.CASE
    command = guard.LANE / "commands/calendar-base-family"
    intent = guard.LANE / "native-session-intents/01.json"
    paths = [case / name for name in CASE_FILES]
    paths += [command / name for name in COMMAND_FILES]
    paths += [intent, guard.LANE / "blobs/.campaign164-store.lock"]
    paths += [guard.LANE / "blobs" / f"{i:064x}.blob" for i in range(1, 8)]
    for path in paths:
        save(path, {"synthetic": str(path.relative_to(sandbox))})
    save(command / "receipt.json", dict(status="FAIL_RETAINED"))
    save(case / "receipt.json", dict(status="FAIL_RETAINED", error=dict(
        type="AttributeError", message="'mappingproxy' object has no attribute 'clocks'")))
    save(intent, dict(key=recovery.CASE, output=str(case.relative_to(sandbox))))
    pins = {str(path.relative_to(sandbox)): recovery.q.digest(path) for path in paths}
    grant = dict(schema="quantbt.q121164.stage3_native_recovery.v1",
        status="OWNER_APPROVED_MAPPING_FIX_COLD_RECONCILIATION_THEN_SEVEN_IF_PASS",
        case=recovery.CASE, failed_command="calendar-base-family",
        reconciliation_command=recovery.COMMAND, maximum_cumulative_native_sessions=8,
        maximum_total_seconds=1200, no_financial_rerun=True,
        read_only_diagnosis_charge_seconds=5,
        prior_admission_sha256=recovery.q.digest(guard.ADMISSION), protected_pins=pins)
    save(recovery.AUTHORITY, grant)
    return SimpleNamespace(case=case, command=command, intent=intent, paths=paths, grant=grant)


@pytest.fixture
def reconciled(original, monkeypatch):
    out = guard.LANE / "commands" / recovery.COMMAND
    for name in CHECKS:
        save(out / (name + ".json"), {"synthetic_check": name})
    save(out / "source-pins.json", SOURCE)
    save(out / "cold.json", dict(status=recovery.PASS, new_native_sessions=0,
        native_imports=0, failed_receipts_preserved=True,
        authority_sha256=recovery.q.digest(recovery.AUTHORITY),
        protected_pins=original.grant["protected_pins"],
        pure_boundary=dict(status="PASS_PURE_BOUNDARY", violation_count=0),
        **{name + "_sha256": recovery.q.digest(out / (name + ".json")) for name in CHECKS}))
    save(out / "receipt.json", dict(status="PASS", source_unchanged=True,
        financial_intents_unchanged=True, roster_unchanged=True, new_native_sessions=0,
        source_pins_sha256=recovery.q.digest(out / "source-pins.json"),
        output_sha256={"cold.json": recovery.q.digest(out / "cold.json")}))
    seen = []
    bundle = ModuleType("tools.q121_runtime.campaign164_store")
    bundle.read_bundle = lambda folder: seen.append(folder)
    monkeypatch.setitem(sys.modules, bundle.__name__, bundle)
    return SimpleNamespace(original=original, out=out, seen=seen, bundle=bundle)


def update_cold(witness, **changes):
    save(witness.out / "cold.json", load(witness.out / "cold.json") | changes)
    receipt = load(witness.out / "receipt.json")
    receipt["output_sha256"]["cold.json"] = recovery.q.digest(witness.out / "cold.json")
    save(witness.out / "receipt.json", receipt)


def test_exact_authority_preserves_all_23_original_pins(original):
    assert len(original.grant["protected_pins"]) == 23
    assert recovery.authority() == original.grant
    assert load(original.case / "receipt.json")["status"] == "FAIL_RETAINED"
    assert load(original.command / "receipt.json")["status"] == "FAIL_RETAINED"


@pytest.mark.parametrize("key,value", [
    ("schema", "other"), ("status", "PROPOSED"), ("case", "portfolio-base-family"),
    ("failed_command", "calendar-base-generic"), ("reconciliation_command", "reconcile-first-02"),
    ("maximum_cumulative_native_sessions", 9), ("maximum_cumulative_native_sessions", 8.0),
    ("maximum_total_seconds", 1201), ("maximum_total_seconds", 1200.0),
    ("no_financial_rerun", False), ("no_financial_rerun", 1),
    ("read_only_diagnosis_charge_seconds", 0), ("read_only_diagnosis_charge_seconds", 5.0),
])
def test_authority_cannot_expand_redirect_or_coerce(original, key, value):
    save(recovery.AUTHORITY, original.grant | {key: value})
    with pytest.raises(ValueError, match="exact owner-approved"):
        recovery.authority()


@pytest.mark.parametrize("kind", ["missing", "extra", "replace-required", "not-dict", "outside-lane"])
def test_authority_requires_complete_lane_custody(original, sandbox, kind):
    pins = dict(original.grant["protected_pins"])
    if kind in ("missing", "replace-required"):
        pins.pop(str((original.case / "policy-intent.json").relative_to(sandbox)))
    if kind in ("extra", "replace-required", "outside-lane"):
        extra = guard.LANE / "extra.json" if kind != "outside-lane" else sandbox / "outside.json"
        save(extra, {"extra": True})
        if kind == "outside-lane":
            pins.pop(str(original.paths[-1].relative_to(sandbox)))
        pins[str(extra.relative_to(sandbox))] = recovery.q.digest(extra)
    save(recovery.AUTHORITY, original.grant | {"protected_pins": [] if kind == "not-dict" else pins})
    with pytest.raises(ValueError, match="custody"):
        recovery.authority()


@pytest.mark.parametrize("target", ["admission", "packet", "policy", "command", "blob", "intent"])
def test_authority_rejects_original_evidence_tamper(original, target):
    path = dict(admission=guard.ADMISSION, packet=original.case / "packet-manifest.json",
        policy=original.case / "policy-intent.json", command=original.command / "receipt.json",
        blob=original.paths[-1], intent=original.intent)[target]
    save(path, {"tampered": True})
    with pytest.raises(ValueError, match="changed"):
        recovery.authority()


@pytest.mark.parametrize("which,change", [
    ("command", {"status": "PASS"}), ("case", {"status": "PASS"}),
    ("case", {"error": {"type": "ValueError", "message": "other failure"}}),
    ("case", {"error": {"type": "AttributeError", "message": "different attribute"}}),
])
def test_authority_rejects_other_failure_even_with_matching_digests(original, sandbox, which, change):
    path = getattr(original, which) / "receipt.json"
    save(path, load(path) | change)
    original.grant["protected_pins"][str(path.relative_to(sandbox))] = recovery.q.digest(path)
    save(recovery.AUTHORITY, original.grant)
    with pytest.raises(ValueError, match="only the original immutable Mapping failure"):
        recovery.authority()


def test_valid_recovery_reads_bundle_without_rewriting_failures(reconciled):
    before = {path: path.read_bytes() for path in reconciled.original.paths}
    assert recovery.recovered(reconciled.original.case)
    assert recovery.recovered(reconciled.original.case, dict(SOURCE))
    assert recovery.checks_path(reconciled.original.case) == reconciled.out
    assert guard.finance_case_accepted(reconciled.original.case)
    assert guard.finance_command_accepted(reconciled.original.command, {"role": "finance"},
        {"status": "FAIL_RETAINED"}, dict(SOURCE))
    assert guard.readback_accepted(reconciled.out)
    assert reconciled.seen == [reconciled.original.case] * 5
    assert {path: path.read_bytes() for path in before} == before


@pytest.mark.parametrize("key,value", [
    ("status", "FAIL_RETAINED"), ("source_unchanged", False), ("source_unchanged", 1),
    ("financial_intents_unchanged", False), ("roster_unchanged", False),
    ("new_native_sessions", 1), ("new_native_sessions", False),
    ("source_pins_sha256", "b" * 64), ("output_sha256", {}),
])
def test_recovery_requires_source_pinned_zero_session_parent(reconciled, key, value):
    path = reconciled.out / "receipt.json"
    save(path, load(path) | {key: value})
    with pytest.raises(ValueError, match="custody incomplete"):
        recovery.recovered(reconciled.original.case)
    assert reconciled.seen == []


@pytest.mark.parametrize("change", [
    {"status": "FAIL_RETAINED"}, {"new_native_sessions": 1},
    {"authority_sha256": "b" * 64}, {"protected_pins": {}},
    {"pure_boundary": {}},
    {"pure_boundary": {"status": "FAIL_PURE_BOUNDARY", "violation_count": 0}},
    {"pure_boundary": {"status": "PASS_PURE_BOUNDARY", "violation_count": 1}},
    *({name + "_sha256": "b" * 64} for name in CHECKS),
])
def test_recovery_rejects_cold_gate_tamper_even_if_parent_is_resealed(reconciled, change):
    update_cold(reconciled, **change)
    with pytest.raises(ValueError, match="custody incomplete"):
        recovery.recovered(reconciled.original.case)
    assert guard.readback_accepted(reconciled.out) is False
    assert reconciled.seen == []


@pytest.mark.parametrize("name", ["source-pins", "cold", *CHECKS])
def test_recovery_rejects_changed_output_bytes(reconciled, name):
    save(reconciled.out / (name + ".json"), {"changed": name})
    with pytest.raises(ValueError, match="custody incomplete"):
        recovery.recovered(reconciled.original.case)
    assert reconciled.seen == []


def test_recovery_requires_current_source_not_just_a_matching_file_checksum(reconciled, monkeypatch):
    changed = {"tools/synthetic.py": "b" * 64}
    monkeypatch.setattr(guard, "source_pins", lambda: changed)
    with pytest.raises(ValueError, match="custody incomplete"):
        recovery.recovered(reconciled.original.case)
    with pytest.raises(ValueError, match="custody incomplete"):
        recovery.recovered(reconciled.original.case, changed)
    assert reconciled.seen == []


def test_bundle_custody_failure_is_not_accepted(reconciled, monkeypatch):
    def invalid_bundle(_folder):
        raise ValueError("synthetic bundle custody changed")
    monkeypatch.setattr(reconciled.bundle, "read_bundle", invalid_bundle)
    with pytest.raises(ValueError, match="bundle custody changed"):
        recovery.recovered(reconciled.original.case)


@pytest.mark.parametrize("missing", ["authority", "receipt"])
def test_recovery_has_no_fallback_without_its_separate_authority_and_pass(reconciled, missing):
    path = recovery.AUTHORITY if missing == "authority" else reconciled.out / "receipt.json"
    path.unlink()
    assert recovery.recovered(reconciled.original.case) is False
    assert guard.finance_case_accepted(reconciled.original.case) is False
    with pytest.raises(ValueError, match="not independently reconciled"):
        recovery.checks_path(reconciled.original.case)


def test_recovery_and_check_routing_never_admit_a_second_failed_case(reconciled):
    for family in guard.FAMILIES:
        for scenario in guard.SCENARIOS:
            for facade in guard.FACADES:
                folder = guard.LANE / guard.case_key(family, scenario, facade)
                if folder == reconciled.original.case:
                    continue
                save(folder / "receipt.json", {"status": "FAIL_RETAINED"})
                assert recovery.recovered(folder) is False
                assert guard.finance_case_accepted(folder) is False
                with pytest.raises(ValueError, match="not independently reconciled"):
                    recovery.checks_path(folder)
    second_command = guard.LANE / "commands/calendar-base-generic"
    assert guard.finance_command_accepted(second_command, {"role": "finance"},
        {"status": "FAIL_RETAINED"}, dict(SOURCE)) is False
    save(second_command / "cold.json", load(reconciled.out / "cold.json"))
    assert guard.readback_accepted(second_command) is False
    assert reconciled.seen == []


def test_only_fixed_readback_command_routes_to_recovery_and_normal_pass_stays_local(reconciled):
    for name in (recovery.COMMAND, "reconcile-first-02", "readback-final-01"):
        out = guard.LANE / "commands" / name
        command = guard.command_for("readback", None, None, None, out)
        expected = "stage3164_native_recovery" if name == recovery.COMMAND else "stage3164_native_readback"
        assert command[4:] == ["tools.q121_runtime." + expected, "--output", str(out / "cold.json")]
    normal = guard.LANE / "portfolio-base-family"
    save(normal / "receipt.json", {"status": guard.FINANCE_PASS})
    assert recovery.checks_path(normal) == normal
    assert guard.finance_case_accepted(normal)
    assert reconciled.seen == []


def test_reconciliation_does_not_authorize_first_account_retry(reconciled, monkeypatch):
    monkeypatch.setenv(guard.OWNER_ENV, "APPROVED_SERIAL_GUARD")
    ledger = guard.LANE / "native-session-intents"
    with pytest.raises(ValueError, match="duplicate.*no retry"):
        guard.admit_session(ledger, recovery.CASE)
