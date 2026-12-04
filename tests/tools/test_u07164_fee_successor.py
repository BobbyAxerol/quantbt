"""Pure input delta/temporal coverage; not a positive native-path certificate."""
from dataclasses import FrozenInstanceError, replace
from hashlib import sha256
import json
from pathlib import Path

import pytest

from quantbt.contracts._shared import canonical_json
from tools.q121_runtime import u07164 as s
from tools.q121_runtime.campaign164_store import BlobStore
from tools.q121_runtime.request164.preflight import validate_case
from tools.q121_runtime.request164.u07 import cases as original_cases

ROOT = Path(__file__).resolve().parents[2]


def profile(case):
    return case.request.order_bundle.fee_profiles[0]


@pytest.mark.parametrize("original", original_cases(), ids=lambda c: c.key)
def test_only_new_baseline_schedule_differs_and_expectations_are_identical(original):
    candidate = s.successor(original)
    envelope, coverage = s.validate_successor(original, candidate)
    assert canonical_json(envelope) != canonical_json(validate_case(original))
    p = profile(candidate)
    assert p.schedules[1:] == profile(original).schedules
    assert p.schedules[0] == s.baseline_schedule()
    baseline = p.schedules[0]
    assert (baseline.revision, baseline.effective_at, baseline.available_at) == (1, 0, 0)
    assert len(baseline.tiers) == 1
    tier, = baseline.tiers
    assert tier.minimum_committed_count == 0
    for role in (tier.maker_fees, tier.taker_fees):
        assert len(role) == 1
        fee, = role
        assert (fee.currency, fee.basis, fee.rate, fee.minimum_count) == (0, "native_per_lot", "1", 0)
    assert (p.account, p.currency, p.opening_volume_count) == (0, 0, 0)
    bundle = replace(candidate.request.order_bundle, fee_profiles=original.request.order_bundle.fee_profiles)
    restored = replace(candidate, request=replace(candidate.request, order_bundle=bundle))
    assert restored == original
    assert candidate.expected_json.encode() == original.expected_json.encode()
    assert candidate.comparison == original.comparison
    assert candidate.expected_outcome == original.expected_outcome
    assert coverage[0] == {"frontier": 0, "revision": 1}


@pytest.mark.parametrize("at,revision", [(-1, None), (0, 1), (1, 1), (2, 1),
    (3, 1), (5, 1), (6, 2), (7, 2), (8, 2), (12, 2)])
def test_exact_effective_and_available_boundaries(at, revision):
    p = profile(s.cases()[6])
    if revision is None:
        with pytest.raises(ValueError, match="no currently available"):
            s.fee_schedule_at(p, at)
    else:
        selected = s.fee_schedule_at(p, at)
        assert selected.revision == revision
        fees = selected.tiers[0]
        assert fees.maker_fees == fees.taker_fees
        assert fees.maker_fees[0].rate == str(revision)


@pytest.mark.parametrize("at,revision", [(0, 1), (5, 1), (6, 1), (7, 1), (8, 1), (11, 1), (12, 2)])
def test_future_available_revision_cannot_affect_earlier_selection(at, revision):
    future = next(c for c in s.cases() if c.key == "U07-future-update-not-active")
    assert profile(future).schedules[1].effective_at == 6
    assert profile(future).schedules[1].available_at == 12
    assert s.fee_schedule_at(profile(future), at).revision == revision
    assert future.request.order_bundle.package_bundle.risk_updates[0].available_at == 12


def test_mutating_future_fee_does_not_change_eligible_initial_schedule():
    p = profile(s.cases()[6])
    later = replace(p.schedules[1], available_at=12)
    altered = replace(p, schedules=(p.schedules[0], later))
    for t in (0, 1, 2, 3, 5):
        assert s.fee_schedule_at(p, t) == s.fee_schedule_at(altered, t)
    assert s.fee_schedule_at(altered, 6).revision == 1


def test_available_but_not_yet_effective_fee_is_not_selected():
    p = profile(s.cases()[6])
    later = replace(p.schedules[1], effective_at=12, available_at=6)
    delayed = replace(p, schedules=(p.schedules[0], later))
    assert s.fee_schedule_at(delayed, 11).revision == 1
    assert s.fee_schedule_at(delayed, 12).revision == 2


@pytest.mark.parametrize("late_field", ["effective_at", "available_at"])
def test_delayed_baseline_is_rejected_at_opening_not_covered_by_static_binding(late_field):
    candidate = s.cases()[6]
    p = profile(candidate)
    altered = replace(p, schedules=(replace(p.schedules[0], **{late_field: 1}), p.schedules[1]))
    bundle = replace(candidate.request.order_bundle, fee_profiles=(altered,))
    late = replace(candidate, request=replace(candidate.request, order_bundle=bundle))
    assert bundle.instruments[0].taker_fees[0].rate == "1"
    with pytest.raises(ValueError, match="no currently available"):
        s.fee_coverage(late)


@pytest.mark.parametrize("original", original_cases(), ids=lambda c: c.key)
def test_old_missing_baseline_stays_invalid_and_original_builder_unchanged(original):
    with pytest.raises(ValueError, match="no currently available"):
        s.fee_coverage(original)
    assert len(profile(original).schedules) == 1
    assert profile(original).schedules[0].revision == 2


@pytest.mark.parametrize("kind", ["cash", "risk", "expected", "comparison", "later-fee", "clock"])
def test_exact_delta_gate_rejects_unapproved_other_mutations(kind):
    original = original_cases()[6]
    candidate = s.successor(original)
    if kind == "cash":
        candidate = replace(candidate, request=replace(candidate.request,
            opening_balances=((0, 0, (2501, 0, 0, 0, 0, 0, 0)),)))
    elif kind == "risk":
        candidate = replace(candidate, request=replace(candidate.request, risk_request=None))
    elif kind == "expected":
        candidate = replace(candidate, expected_json='{"nav":"25"}')
    elif kind == "comparison":
        candidate = replace(candidate, comparison="RELAXED")
    elif kind == "clock":
        candidate = replace(candidate, request=replace(candidate.request, as_of=9))
    else:
        p = profile(candidate)
        later = replace(p.schedules[1], available_at=7)
        bundle = replace(candidate.request.order_bundle,
            fee_profiles=(replace(p, schedules=(p.schedules[0], later)),))
        candidate = replace(candidate, request=replace(candidate.request, order_bundle=bundle))
    with pytest.raises(ValueError, match="only explicit revision1"):
        s.validate_successor(original, candidate)


def test_roster_determinism_and_nested_immutability():
    a, b = s.cases(), s.cases()
    assert len(a) == len(b) == len({c.key for c in a}) == 13
    assert [canonical_json(c) for c in a] == [canonical_json(c) for c in b]
    with pytest.raises(FrozenInstanceError):
        profile(a[0]).schedules[0].available_at = 9
    with pytest.raises(FrozenInstanceError):
        profile(a[0]).schedules[0].tiers[0].maker_fees[0].rate = "0"
    with pytest.raises(ValueError, match="U07-only"):
        s.successor(replace(a[0], tuple_id="U04", key="U04-fake"))
    with pytest.raises(ValueError, match="unchanged original revision2"):
        s.successor(a[0])


@pytest.fixture
def predecessor(tmp_path, monkeypatch):
    """Synthetic local custody for serializer tests, not copied native outcomes."""
    out = tmp_path / "history"
    store = BlobStore(out / "blobs")
    rows = []
    for number, case in enumerate(original_cases(), 22):
        raw = canonical_json(validate_case(case)).encode()
        expected = case.expected_json.encode()
        refs = store.put_many({"request": (raw, "gzip"), "expected": (expected, "gzip")})
        rows.append(dict(number=number, key=case.key, tuple_id="U07", request_ref=refs["request"],
            expected_ref=refs["expected"], request_sha256=sha256(raw).hexdigest(),
            expected_sha256=sha256(expected).hexdigest()))
    path = out / "case-manifest.json"
    path.write_text(json.dumps({"cases": rows}, sort_keys=True))
    monkeypatch.setattr(s, "ORIGINAL_MANIFEST", path.relative_to(tmp_path))
    monkeypatch.setattr(s, "ORIGINAL_SHA256", sha256(path.read_bytes()).hexdigest())
    return tmp_path, path


def test_lossless_seal_references_old_expected_blobs_and_is_create_only(predecessor):
    root, old_path = predecessor
    old = {p: p.read_bytes() for p in old_path.parent.rglob("*") if p.is_file()}
    output = root / "successor"
    result = s.seal(output, root, {"fixture": "a" * 64})
    assert result["cases"] == 13 and result["native_calls_executed"] == 0
    assert result["expected_blobs_copied"] == 0
    manifest = json.loads((output / "case-manifest.json").read_bytes())
    assert manifest["schema"] == s.SCHEMA
    assert manifest["native_execution_authorized"] is False
    for candidate, row in zip(s.cases(), manifest["cases"], strict=True):
        assert BlobStore(output / "blobs").get(row["request_ref"]) == canonical_json(validate_case(candidate)).encode()
        assert BlobStore(root / row["expected_store"]).get(row["expected_ref"]) == candidate.expected_json.encode()
        assert row["native_execution"] == "NOT_RUN"
    assert all(p.read_bytes() == raw for p, raw in old.items())
    with pytest.raises(FileExistsError):
        s.seal(output, root, {"fixture": "a" * 64})


def test_wrong_predecessor_hash_stops_before_output_creation(predecessor):
    root, path = predecessor
    path.write_text(path.read_text() + " ")
    with pytest.raises(ValueError, match="original manifest hash"):
        s.seal(root / "never-created", root, {})
    assert not (root / "never-created").exists()


def test_predecessor_blob_corruption_cannot_be_promoted(predecessor):
    root, path = predecessor
    blob = next((path.parent / "blobs").glob("*.blob"))
    blob.chmod(0o600)
    blob.write_bytes(b"bad")
    with pytest.raises(ValueError):
        s.seal(root / "failed-successor", root, {})
    assert not (root / "failed-successor/case-manifest.json").exists()


def test_final_rebuild_failure_never_publishes_success_manifest(predecessor, monkeypatch):
    root, _ = predecessor
    output = root / "failed-final-rebuild"
    real_get = BlobStore.get
    reads = 0
    def corrupt_final_read(store, ref):
        nonlocal reads
        if store.root == output / "blobs":
            reads += 1
            if reads > 13:
                return b"corrupt final rebuilt input"
        return real_get(store, ref)
    monkeypatch.setattr(BlobStore, "get", corrupt_final_read)
    with pytest.raises(ValueError, match="rebuilt successor differs"):
        s.seal(output, root, {})
    assert len(list((output / "blobs").glob("*.blob"))) == 13
    assert not (output / "case-manifest.json").exists()


@pytest.mark.parametrize("change", ["missing", "entry", "failure", "boundary"])
def test_seal_gate_requires_current_source_pass_not_historical_receipt(tmp_path, monkeypatch, change):
    from tools.q121_runtime import u07164_qualify as q
    monkeypatch.setattr(q, "LANE", tmp_path)
    out = tmp_path / "commands/tests"
    out.mkdir(parents=True)
    receipt = dict(status="PASS_PURE_ONLY", entry_sha256="a" * 64,
                   boundary=dict(status="PASS_CONTRACT_ONLY_BOUNDARY"))
    if change == "entry":
        receipt["entry_sha256"] = "b" * 64
    elif change == "failure":
        receipt["status"] = "FAIL_RETAINED"
    elif change == "boundary":
        receipt["boundary"]["status"] = "FAIL_RETAINED"
    if change != "missing":
        (out / "receipt.json").write_text(json.dumps(receipt))
    with pytest.raises(ValueError, match="current-source passing pure receipt"):
        q.require_tests("a" * 64)


def test_seal_gate_accepts_only_matching_pure_receipt(tmp_path, monkeypatch):
    from tools.q121_runtime import u07164_qualify as q
    monkeypatch.setattr(q, "LANE", tmp_path)
    out = tmp_path / "commands/tests"
    out.mkdir(parents=True)
    (out / "receipt.json").write_text(json.dumps(dict(status="PASS_PURE_ONLY",
        entry_sha256="a" * 64, boundary=dict(status="PASS_CONTRACT_ONLY_BOUNDARY"))))
    q.require_tests("a" * 64)


def test_source_custody_rejects_modified_or_symlinked_input(tmp_path, monkeypatch):
    from tools.q121_runtime import u07164_qualify as q
    monkeypatch.setattr(q, "ROOT", tmp_path)
    path = tmp_path / "fixture.py"
    path.write_bytes(b"original")
    pins = {"fixture.py": sha256(path.read_bytes()).hexdigest()}
    q.verify(pins)
    path.write_bytes(b"changed")
    with pytest.raises(ValueError, match="protected pin differs"):
        q.verify(pins)
    path.unlink()
    target = tmp_path / "target.py"
    target.write_bytes(b"original")
    path.symlink_to(target)
    with pytest.raises(ValueError, match="protected pin differs"):
        q.verify(pins)


def test_fixture_preparation_does_not_expose_native_staging_or_execution_roles():
    from tools.q121_runtime import u07164_qualify as q
    for role in ("case", "probe", "restore", "finance", "build"):
        with pytest.raises(ValueError, match="pure tests/seal roles only"):
            q.execute(role, "a" * 64)


def test_financial_intent_custody_excludes_test_scratch_but_never_real_intents(tmp_path, monkeypatch):
    from tools.q121_runtime import u07164_qualify as q
    monkeypatch.setattr(q, "ROOT", tmp_path)
    parent = tmp_path / "phase"
    real = parent / "native-session-intents/01.json"
    nested = parent / "native-03/native-session-intents/03.json"
    fake = parent / "scratch/pytest/test_case/native-session-intents/01.json"
    for path in (real, nested, fake):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("{}")
    expected = {str(p.relative_to(tmp_path)): sha256(p.read_bytes()).hexdigest() for p in (real, nested)}
    assert q.financial_intents(parent) == expected
    fake.write_text('{"fake":true}')
    assert q.financial_intents(parent) == expected
    real.write_text('{"changed":true}')
    assert q.financial_intents(parent) != expected
