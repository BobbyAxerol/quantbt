"""Tiny authored complete custody; never read/decode original request objects."""
from copy import deepcopy
import gzip
import hashlib
import inspect
import json
import os
from pathlib import Path
import shutil
from types import SimpleNamespace

import pytest

from tools.q121_runtime import carry167_complete_preparation as complete
from tools.q121_runtime import campaign164_store as store

REPOSITORY = Path(__file__).resolve().parents[2]
LANE = ".maturin/q121-16-7/attempt-001/carry-full-preparation-04"
INDEX = "docs/upgrades/q121-16/carry_preparation_completion_result.json"
CASES = (tuple(f"is-{i:02d}-{s}" for i in range(28) for s in ("low", "high"))
    + tuple(f"forward-{i:02d}-{s}" for i in range(28) for s in ("score", "audit"))
    + ("continuous-score", "continuous-audit"))
DAY, HOUR = 86_400_000_000_000, 3_600_000_000_000
SCHEMA = "quantbt.q121167.full_preparation.v1"
LINEAGE = dict(preparation_02=17, preparation_03=93, current=4)


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def _save(path, value):
    raw = store.json_bytes(value)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)
    return dict(path=path.name, bytes=len(raw), sha256=_sha(raw))


def _load(path):
    return json.loads(path.read_bytes())


def _put(root, raw):
    """Direct tiny fixture publication, deliberately no production writer/fsync."""
    parts = []
    for start in range(0, len(raw), 1024**2):
        part = raw[start:start + 1024**2]
        encoded = gzip.compress(part, mtime=0)
        sha, shard = _sha(encoded), _sha(part)[:2]
        path = root / "objects" / shard / (sha + ".blob")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(encoded)
        parts.append(dict(shard=shard, encoding="gzip", raw_bytes=len(part), raw_sha256=_sha(part),
            encoded_bytes=len(encoded), encoded_sha256=sha))
    return dict(sha256=_sha(raw), raw_bytes=len(raw), parts=parts)


def _document(root, name, value, *, wrapped=False):
    if wrapped:
        value = dict(schema=SCHEMA + ".lossless_document", object=_put(root, store.json_bytes(value)))
    return _save(root / name, value)


def _read_document(root, name):
    value = _load(root / name)
    if value.get("schema") == SCHEMA + ".lossless_document":
        raw = b"".join(gzip.decompress((root / "objects" / p["shard"] /
            (p["encoded_sha256"] + ".blob")).read_bytes()) for p in value["object"]["parts"])
        return json.loads(raw)
    return value


def _refs(value):
    if isinstance(value, dict):
        if set(value) == {"sha256", "raw_bytes", "parts"}:
            yield value
        else:
            for child in value.values():
                yield from _refs(child)
    elif isinstance(value, list):
        for child in value:
            yield from _refs(child)


def _counts(refs):
    parts = [p for ref in refs.values() for p in ref["parts"]]
    unique = {(p["shard"], p["encoded_sha256"]): p for p in parts}
    return dict(unique_objects=len(refs), raw_bytes=sum(r["raw_bytes"] for r in refs.values()),
        parts=len(parts), unique_encoded_parts=len(unique), encoded_bytes=sum(p["encoded_bytes"]
            for p in unique.values()), hashes=sorted(refs))


def _inventory(root, manifest):
    objects = {ref["sha256"]: ref for ref in _refs(manifest)}
    for name in ("manifest.json", *(r["case_record"]["path"] for r in manifest["cases"])):
        if (root / name).exists():
            for ref in _refs(_load(root / name)):
                objects[ref["sha256"]] = ref
    requests = {r["request"]["object"]["sha256"]: r["request"]["object"] for r in manifest["cases"]}
    return dict(requests=_counts(requests), all_objects=_counts(objects),
        preparation_raw_bytes=sum(r["request"]["object"]["raw_bytes"] for r in manifest["cases"]),
        case_record_metadata_bytes=sum(r["case_record"]["bytes"] for r in manifest["cases"]))


def _prior(number):
    # Authenticated metadata records historical paths, not the copied fixture root.
    return "/historical/repository/.maturin/q121-16-7/attempt-001/carry-full-preparation-" + number + "/preparation"


def _period(opening, days):
    return dict(opening_at_ns=opening, closing_at_ns=opening + days * DAY,
        first_action_at_ns=opening + HOUR, interval_ns=HOUR, schema_version=1)


def _build(repository):
    root, lane = repository / LANE / "preparation", repository / LANE
    root.mkdir(parents=True)
    pins = {}
    for name in complete.CODECS:
        path = repository / name
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(REPOSITORY / name, path)
        pins[name] = _sha(path.read_bytes())
    wheel = repository / "artifacts/fixture-native.whl"
    wheel.parent.mkdir()
    wheel.write_bytes(b"authored wheel anchor; never imported")
    native_sha = pins["artifacts/fixture-native.whl"] = _sha(wheel.read_bytes())
    commands = {name: ["fixture-python", "-B", name] for name in
        ("pure", "architecture", "stage", "surface", "prepare")}
    seal = dict(schema="quantbt.q121167.full_carry_lane.v1", mode="prepare", all_writers_done=True,
        runtime_admission="PREPARATION_ONLY_NO_FINANCE", financial_attempt_slots=0, pins=pins,
        commands=commands)
    seal_ref = _save(lane / "seal.json", seal)
    receipts = {}
    for name, command in commands.items():
        folder = lane / "commands" / name
        folder.mkdir(parents=True)
        log = ("authored " + name + " PASS\n").encode()
        (folder / "command.log").write_bytes(log)
        receipts[name] = _save(folder / "receipt.json", dict(status="PASS", exit_code=0,
            source_unchanged=True, financial_attempt_slots_debited=0, observed_native_invocations=0,
            command=command, log_sha256=_sha(log), wall_seconds=1.0, automatic_retry=False,
            stop_reason=None))["sha256"]
    cleanup_ref = _save(lane / "cleanup/receipt.json", dict(status="PASS_HOST_VERIFIED_CLEANUP",
        source_artifact_evidence_preserved=True, python_financial_calls=0, stop_reason=None))
    identities = {k: _sha(k.encode()) for k in ("source_identity", "market_identity", "custody_identity")}
    dependencies = {k: _put(root, b"\xffNOT RAW JSON: " + k.encode()) for k in ("facts", "frame")}
    _save(root / "dependencies.json", dict(**dependencies, **identities))
    _save(root / "intent.json", dict(schema=SCHEMA, account_capacity=0, automatic_retry=False,
        max_seconds=600, limits=dict(max_accounts=1, max_bytes=48 * 1024**2,
            max_object_bytes=16 * 1024**2, max_records=114)))
    rows, shared = [], {}
    for ordinal, name in enumerate(CASES):
        role = "is" if ordinal < 56 else "forward" if ordinal < 112 else "continuous"
        fold = ordinal // 2 if role == "is" else (ordinal - 56) // 2 if role == "forward" else None
        retention = "score" if role == "is" or ordinal % 2 == 0 else "audit"
        params = dict(funding_lookback=3 if ordinal % 2 == 0 else 60,
            entry_bps=0.0 if ordinal % 2 == 0 else 2.0) if role == "is" else dict(funding_lookback=33, entry_bps=1.2)
        days, opening = (56, 0) if role == "continuous" else (2, (fold + (100 if role == "forward" else 0)) * 3 * DAY)
        period = _period(opening, days)
        calendar = _put(root, b"\xffcalendar encoded only " + str((role, fold)).encode())
        policies = [dict(period=_period(opening + i * 2 * DAY, 2), params=params,
            source_signature=_sha(str((role, fold, i)).encode()),
            calendar=_put(root, b"\xffpolicy calendar encoded only " + str((role, fold, i)).encode()))
            for i in range(28 if role == "continuous" else 1)]
        binding = dict(case=name, role=role, fold_id=fold, retention=retention, params=params,
            **identities, dependencies=dependencies, source_signature=_sha(name.encode()),
            account_role="continuous_deployment" if role == "continuous" else "independent_diagnostic",
            period=period, interval_ns=HOUR, provider_id="authored-provider-metadata-only",
            economics_id=_sha(b"economics"), bound_params={} if role == "continuous" else params,
            calendar=calendar, policies=policies,
            prefix=dict(sha256=_sha(name.encode()), canonical_bytes=17, through_at_ns=opening,
                rows=dict(spot=1, perpetual=1, funding=1),
                reconstruction="FULL_FACTS_ROWS_AT_OR_BEFORE_OPENING", facts=dependencies["facts"]),
            strategy_inputs_equivalent="NOT_INFERRED_FROM_REQUEST_EQUALITY")
        key = f"is-{fold:02d}" if role == "is" else name
        if key not in shared:
            ref = _put(root, b"\xffrequest cannot be parsed as JSON: " + key.encode())
            shared[key] = dict(object=ref, canonical_identity=dict(sha256=ref["sha256"], canonical_bytes=ref["raw_bytes"]),
                projection=dict(request_contract=_sha(("typed:" + key).encode()), retention=retention,
                    opening_at_ns=opening, closing_at_ns=period["closing_at_ns"], daily_endpoints=days,
                    carry_events=3, opportunities=4, decision_times=days))
        row = dict(binding=binding, binding_sha256=_sha(_canonical(binding)), request=deepcopy(shared[key]),
            seconds=0.001, preparation_origin="REUSED_VERIFIED_PREFIX" if ordinal < 110 else "FRESH")
        if ordinal < 110:
            row["previous"] = dict(previous_root=_prior("03"), case_file_sha256=_sha(("old:" + name).encode()),
                prefix_proof_sha256=complete.PROOF110, original_seconds=0.001,
                typed_contract_authority=complete.AUTHORITY,
                original_lineage="preparation_02" if ordinal < 17 else "preparation_03",
                preparation_origin="REUSED_VERIFIED_PREFIX" if ordinal < 17 else "FRESH")
            if ordinal < 17:
                row["previous"]["previous"] = dict(previous_root=_prior("02"),
                    case_file_sha256=_sha(("old17:" + name).encode()), prefix_proof_sha256=complete.PROOF17,
                    original_seconds=0.001, typed_contract_authority=complete.AUTHORITY)
        row["case_record"] = _document(root, name + ".json", row, wrapped=ordinal == 0)
        rows.append(row)
    recovery = dict(previous_root=_prior("03"), prefix_proof_sha256=complete.PROOF110,
        reused_cases=list(CASES[:110]), reused_preparations=110)
    manifest = dict(schema=SCHEMA, dependencies=dependencies, cases=rows, recovery=recovery,
        fresh_preparations=4, reused_preparations=110, original_lineage=LINEAGE)
    descriptor = _document(root, "manifest.json", manifest, wrapped=True)
    inventory = _inventory(root, manifest)
    result = dict(schema=SCHEMA, status="PASS_CURRENT_CARRY_REQUEST_SHARING_ZERO_ACCOUNTS", preparations=114,
        IS_preparations=56, forward_preparations=56, continuous_preparations=2, is_equal_pairs=28,
        fresh_preparations=4, reused_preparations=110, recovery=recovery, original_lineage=LINEAGE,
        source_identity=identities["source_identity"], dependencies=dependencies, inventory=inventory,
        manifest=descriptor, financial_invocations=0, optimizer_proposals=0, account_capacity=0,
        full_study_admitted=False, whole_study_bound=False)
    result_ref = _save(root / "result.json", result)
    index = dict(schema="quantbt.q121167.preparation_completion.v1",
        status="PASS_114_GATED_SOURCE_PREPARATIONS_NOT_FULL_STUDY", lane=LANE,
        seal_sha256=seal_ref["sha256"], pins=len(pins), receipts=receipts, result_sha256=result_ref["sha256"],
        manifest_sha256=descriptor["sha256"], cleanup_sha256=cleanup_ref["sha256"], native_wheel_sha256=native_sha,
        preparations=114, IS_preparations=56, forward_preparations=56, continuous_preparations=2,
        byte_and_typed_equal_IS_pairs=28, immediate_reused=110, immediate_fresh=4, original_lineage=LINEAGE,
        unique_request_objects=86, unique_request_raw_bytes=inventory["requests"]["raw_bytes"],
        unique_request_encoded_bytes=inventory["requests"]["encoded_bytes"],
        all_objects=inventory["all_objects"]["unique_objects"], all_object_raw_bytes=inventory["all_objects"]["raw_bytes"],
        command_seconds=5.0, prior_command_seconds=7.0, financial_invocations=0, optimizer_proposals=0,
        model_fits=0, builds=0, full_study_admitted=False, whole_phase_qualified=False,
        public_speedup_qualified=False, remote_release_authorized=False)
    return _save(repository / INDEX, index)["sha256"]


@pytest.fixture(scope="module")
def immutable_base(tmp_path_factory):
    repository = tmp_path_factory.mktemp("complete114-base")
    expected = _build(repository)
    assert sum(p.stat().st_blocks * 512 for p in repository.rglob("*")) < 8 * 1024**2
    for path in repository.rglob("*"):
        if path.is_file():
            path.chmod(0o444)
    return repository, expected


@pytest.fixture
def h(tmp_path, immutable_base):
    base, expected = immutable_base
    repository = tmp_path / "independent-copy"
    shutil.copytree(base, repository, copy_function=shutil.copyfile)
    packet = SimpleNamespace(repository=repository, root=repository / LANE / "preparation",
        lane=repository / LANE, expected=expected)
    assert (repository / INDEX).stat().st_ino != (base / INDEX).stat().st_ino
    try:
        yield packet
    finally:
        # Only this test's independent synthetic copy; immutable base stays intact.
        shutil.rmtree(repository)


def _verify(h):
    return complete.verify_complete_preparation(h.repository, index_path=INDEX,
        expected_index_sha256=h.expected)


def _reseal(h, manifest=None, *, rewrite_cases=()):
    """Authored authority changes to exercise semantic checks beyond hash checks."""
    index, result = _load(h.repository / INDEX), _load(h.root / "result.json")
    manifest = _read_document(h.root, "manifest.json") if manifest is None else manifest
    for ordinal in rewrite_cases:
        row = manifest["cases"][ordinal]
        value = {key: child for key, child in row.items() if key != "case_record"}
        row["case_record"] = _document(h.root, row["case_record"]["path"], value)
    result["manifest"] = _document(h.root, "manifest.json", manifest, wrapped=True)
    result["inventory"] = _inventory(h.root, manifest)
    index["manifest_sha256"] = result["manifest"]["sha256"]
    index["result_sha256"] = _save(h.root / "result.json", result)["sha256"]
    for key, value in dict(unique_request_raw_bytes=result["inventory"]["requests"]["raw_bytes"],
        unique_request_encoded_bytes=result["inventory"]["requests"]["encoded_bytes"],
        all_objects=result["inventory"]["all_objects"]["unique_objects"],
        all_object_raw_bytes=result["inventory"]["all_objects"]["raw_bytes"]).items():
        index[key] = value
    h.expected = _save(h.repository / INDEX, index)["sha256"]


def _snapshot(root):
    return {str(p.relative_to(root)): (p.stat().st_mode, p.stat().st_ino, p.stat().st_mtime_ns,
        _sha(p.read_bytes()) if p.is_file() else None) for p in root.rglob("*")}


def test_complete114_86_sharing_lineage_and_detached_evidence_pins(h):
    summary = _verify(h)
    assert summary["index_path"] == INDEX
    assert summary["cases"] == list(CASES)
    assert summary["preparations"] == 114 and summary["unique_request_objects"] == 86
    assert summary["is_equal_pairs"] == 28 and summary["original_lineage"] == LINEAGE
    assert summary["new_raw_request_decodes"] == summary["raw_body_decodes"] == 0
    assert summary["raw_readback_authority"] == "reuse-of-authenticated-prior-full-decode"
    assert not summary["fresh_raw_roundtrip"] and not summary["self_authentication"]
    assert not summary["current_source_attested"] and not summary["runtime_admitted"]
    assert summary["metadata_decompressed_bytes"] < 2 * 1024**2
    expected_files = {str(p.relative_to(h.repository)) for p in h.repository.rglob("*")
        if p.is_file() and p.suffix != ".whl"}
    assert set(summary["evidence_pins"]) == expected_files
    for name, sha in summary["evidence_pins"].items():
        assert not Path(name).is_absolute() and sha == _sha((h.repository / name).read_bytes())
    summary["cases"].clear()
    summary["evidence_pins"].clear()
    assert len(_verify(h)["cases"]) == 114


def test_only_metadata_decompression_no_put_no_reader_writes(h, monkeypatch):
    from tools.q121_runtime.carry167_study_archive import Objects
    manifest = _read_document(h.root, "manifest.json")
    raw_hashes = {r["sha256"] for r in _refs(manifest)}
    original_get, original_open = Objects.get, os.open
    seen = []
    def metadata_get(self, ref):
        assert ref["sha256"] not in raw_hashes
        seen.append(ref["sha256"])
        return original_get(self, ref)
    def readonly_open(path, flags, *args, **kwargs):
        assert not flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND)
        return original_open(path, flags, *args, **kwargs)
    def forbidden(*args, **kwargs):
        raise AssertionError("reader attempted a write")
    before = _snapshot(h.repository)
    with monkeypatch.context() as patch:
        patch.setattr(Objects, "get", metadata_get)
        patch.setattr(Objects, "put", forbidden)
        patch.setattr(store, "write_file", forbidden)
        patch.setattr(os, "open", readonly_open)
        summary = _verify(h)
    assert len(seen) == 2 and summary["raw_request_decodes"] == 0
    assert _snapshot(h.repository) == before


@pytest.mark.parametrize("name", ["seal.json", "cleanup/receipt.json", "preparation/result.json",
    "preparation/manifest.json", "preparation/is-00-low.json", "commands/pure/receipt.json",
    "commands/pure/command.log", "commands/architecture/command.log", "commands/stage/command.log",
    "commands/surface/command.log", "commands/prepare/command.log"])
def test_tampered_historical_anchors_case_and_all_logs_fail(h, name):
    path = h.lane / name
    path.write_bytes(path.read_bytes() + b" ")
    with pytest.raises(ValueError):
        _verify(h)


@pytest.mark.parametrize("kind", ["request", "facts", "frame", "calendar", "policy_calendar"])
@pytest.mark.parametrize("operation", ["missing", "tampered", "symlink"])
def test_every_recursive_encoded_body_part_is_required(h, kind, operation):
    manifest = _read_document(h.root, "manifest.json")
    row = manifest["cases"][0]
    refs = dict(request=row["request"]["object"], facts=manifest["dependencies"]["facts"],
        frame=manifest["dependencies"]["frame"], calendar=row["binding"]["calendar"],
        policy_calendar=row["binding"]["policies"][0]["calendar"])
    part = refs[kind]["parts"][0]
    path = h.root / "objects" / part["shard"] / (part["encoded_sha256"] + ".blob")
    if operation == "tampered":
        path.write_bytes(b"x" * part["encoded_bytes"])
    else:
        raw = path.read_bytes()
        path.unlink()
        if operation == "symlink":
            target = h.repository / "foreign.blob"
            target.write_bytes(raw)
            path.symlink_to(target)
    with pytest.raises(ValueError):
        _verify(h)


@pytest.mark.parametrize("change", ["missing", "duplicate", "reordered", "foreign", "extra"])
def test_exact_ordered114_roster_not_directory_census(h, change):
    manifest = _read_document(h.root, "manifest.json")
    if change == "missing":
        manifest["cases"].pop()
    elif change == "duplicate":
        manifest["cases"][1] = deepcopy(manifest["cases"][0])
    elif change == "reordered":
        manifest["cases"][0], manifest["cases"][1] = manifest["cases"][1], manifest["cases"][0]
    elif change == "foreign":
        manifest["cases"][0]["case_record"]["path"] = "foreign.json"
    else:
        manifest["cases"].append(deepcopy(manifest["cases"][0]))
    _reseal(h, manifest)
    with pytest.raises(ValueError):
        _verify(h)


@pytest.mark.parametrize("change", ["wire", "typed_pair", "retention", "opening", "daily", "decision", "bool", "field"])
def test_typed_projection_and_canonical_wire_identity_are_separate(h, change):
    manifest = _read_document(h.root, "manifest.json")
    request = manifest["cases"][1]["request"]
    if change == "wire":
        request["canonical_identity"]["sha256"] = request["projection"]["request_contract"]
    elif change == "typed_pair":
        request["projection"]["request_contract"] = request["canonical_identity"]["sha256"]
    elif change == "retention":
        request["projection"]["retention"] = "audit"
    elif change == "opening":
        request["projection"]["opening_at_ns"] += 1
    elif change == "daily":
        request["projection"]["daily_endpoints"] += 1
    elif change == "decision":
        request["projection"]["decision_times"] += 1
    elif change == "bool":
        request["projection"]["carry_events"] = True
    else:
        request["projection"]["unregistered"] = 1
    _reseal(h, manifest, rewrite_cases=(1,))
    with pytest.raises(ValueError):
        _verify(h)


@pytest.mark.parametrize("ordinal,key,value", [(0, "original_lineage", "preparation_03"),
    (17, "preparation_origin", "REUSED_VERIFIED_PREFIX"), (109, "prefix_proof_sha256", "0" * 64),
    (0, "typed_contract_authority", "NEW_RAW_ROUNDTRIP")])
def test_original17_93_lineage_cannot_be_promoted_or_relabelled(h, ordinal, key, value):
    manifest = _read_document(h.root, "manifest.json")
    manifest["cases"][ordinal]["previous"][key] = value
    _reseal(h, manifest, rewrite_cases=(ordinal,))
    with pytest.raises(ValueError):
        _verify(h)


def test_four_fresh_cases_and_nested_original17_proof_are_required(h):
    manifest = _read_document(h.root, "manifest.json")
    manifest["cases"][0]["previous"]["previous"]["prefix_proof_sha256"] = "0" * 64
    _reseal(h, manifest, rewrite_cases=(0,))
    with pytest.raises(ValueError, match="original17"):
        _verify(h)


@pytest.mark.parametrize("ordinal", [110, 111, 112, 113])
def test_completion_four_are_fresh_not_recovered(h, ordinal):
    manifest = _read_document(h.root, "manifest.json")
    manifest["cases"][ordinal]["preparation_origin"] = "REUSED_VERIFIED_PREFIX"
    _reseal(h, manifest, rewrite_cases=(ordinal,))
    with pytest.raises(ValueError, match="fresh completion"):
        _verify(h)


def test_manifest_row_must_equal_authenticated_case_document(h):
    manifest = _read_document(h.root, "manifest.json")
    manifest["cases"][1]["seconds"] = 0.002
    _reseal(h, manifest)
    with pytest.raises(ValueError, match="exact manifest"):
        _verify(h)


def test_missing_case_file_does_not_use_manifest_as_substitute(h):
    (h.root / "continuous-audit.json").unlink()
    with pytest.raises(ValueError, match="missing payload"):
        _verify(h)


def test_references_nested_in_prefix_are_verified_even_if_not_top_level(h):
    manifest = _read_document(h.root, "manifest.json")
    ref = _put(h.root, b"nested reference must be read")
    manifest["cases"][1]["binding"]["prefix"]["facts"] = ref
    manifest["cases"][1]["binding_sha256"] = _sha(_canonical(manifest["cases"][1]["binding"]))
    _reseal(h, manifest, rewrite_cases=(1,))
    part = ref["parts"][0]
    (h.root / "objects" / part["shard"] / (part["encoded_sha256"] + ".blob")).unlink()
    with pytest.raises(ValueError, match="missing payload"):
        _verify(h)


def test_orphan_objects_unknown_files_and_failed_debits_are_preserved(h):
    _put(h.root, b"orphan object is not a case")
    (h.root / "orphan-case.json").write_bytes(b"not a case document")
    (h.root / "failure.json").write_bytes(b"earlier FAIL and debit must remain")
    before = _snapshot(h.repository)
    summary = _verify(h)
    assert summary["preparations"] == 114
    assert summary["orphan_policy"] == "PRESERVED_NOT_COUNTED_AS_CASES"
    assert not any("orphan-case" in name or "failure.json" in name for name in summary["evidence_pins"])
    assert _snapshot(h.repository) == before


@pytest.mark.parametrize("field,value", [("encoding", "raw"), ("encoded_bytes", True),
    ("raw_bytes", 0), ("shard", "../escape"), ("encoded_sha256", "not-a-sha")])
def test_declared_part_contract_is_validated_before_encoded_read(h, field, value):
    manifest = _read_document(h.root, "manifest.json")
    manifest["cases"][1]["request"]["object"]["parts"][0][field] = value
    _reseal(h, manifest, rewrite_cases=(1,))
    with pytest.raises(ValueError):
        _verify(h)


@pytest.mark.parametrize("name", ["intent.json", "dependencies.json"])
def test_unanchored_side_metadata_must_match_exact_authenticated_projection(h, name):
    path = h.root / name
    path.write_bytes(path.read_bytes() + b" ")
    with pytest.raises(ValueError):
        _verify(h)


@pytest.mark.parametrize("command", ["pure", "architecture", "stage", "surface", "prepare"])
@pytest.mark.parametrize("change", ["FAIL", "source", "command", "missing_log_pin", "native"])
def test_all_five_pass_receipts_are_required_even_under_authored_anchor(h, command, change):
    path = h.lane / "commands" / command / "receipt.json"
    row, index = _load(path), _load(h.repository / INDEX)
    if change == "FAIL":
        row["status"] = "FAIL_RETAINED"
    elif change == "source":
        row["source_unchanged"] = False
    elif change == "command":
        row["command"] = ["foreign-producer"]
    elif change == "native":
        row["observed_native_invocations"] = 1
    else:
        del row["log_sha256"]
    index["receipts"][command] = _save(path, row)["sha256"]
    h.expected = _save(h.repository / INDEX, index)["sha256"]
    with pytest.raises(ValueError, match="PASS command"):
        _verify(h)


@pytest.mark.parametrize("key", ["seal_sha256", "result_sha256", "manifest_sha256", "cleanup_sha256",
    "native_wheel_sha256"])
def test_missing_anchor_must_not_fall_back_to_unpinned_read(h, key):
    index = _load(h.repository / INDEX)
    del index[key]
    h.expected = _save(h.repository / INDEX, index)["sha256"]
    with pytest.raises(ValueError, match="anchor hashes"):
        _verify(h)


@pytest.mark.parametrize("name", ["MAX_OBJECTS", "MAX_PARTS", "MAX_ENCODED"])
def test_small_resource_caps_fail_before_unbounded_work(h, monkeypatch, name):
    monkeypatch.setattr(complete, name, 1)
    with pytest.raises(ValueError, match="budget"):
        _verify(h)


def test_metadata_decompression_cap_checked_before_objects_get(h, monkeypatch):
    from tools.q121_runtime.carry167_study_archive import Objects
    monkeypatch.setattr(complete, "MAX_METADATA", 64 * 1024)
    def forbidden(*args, **kwargs):
        raise AssertionError("metadata decoder ran before budget admission")
    monkeypatch.setattr(Objects, "get", forbidden)
    with pytest.raises(ValueError, match="metadata decompression budget"):
        _verify(h)


def test_codec_drift_and_symlinked_parent_are_rejected(h):
    path = h.repository / complete.CODECS[0]
    path.write_bytes(path.read_bytes() + b"# drift\n")
    with pytest.raises(ValueError, match="anchor hash"):
        _verify(h)


def test_no_follow_directory_contract(h):
    original = h.root / "objects"
    moved = h.root / "retained-objects"
    original.rename(moved)
    original.symlink_to(moved, target_is_directory=True)
    with pytest.raises(ValueError, match="directory"):
        _verify(h)


def test_caller_pin_required_and_index_is_not_self_authenticating(h):
    with pytest.raises(TypeError):
        complete.verify_complete_preparation(h.repository, index_path=INDEX)
    for expected in (None, "", "0" * 64, True):
        with pytest.raises(ValueError):
            complete.verify_complete_preparation(h.repository, index_path=INDEX, expected_index_sha256=expected)
    index = _load(h.repository / INDEX)
    index["command_seconds"] = 0
    _save(h.repository / INDEX, index)
    with pytest.raises(ValueError, match="anchor hash"):
        _verify(h)


@pytest.mark.parametrize("path", ["../outside.json", "/tmp/foreign-index.json", "docs//index.json"])
def test_index_paths_cannot_escape_or_alias(h, path):
    with pytest.raises(ValueError):
        complete.verify_complete_preparation(h.repository, index_path=path, expected_index_sha256=h.expected)


def test_default_api_cannot_grant_runtime_or_build_requests():
    signature = inspect.signature(complete.verify_complete_preparation)
    assert tuple(signature.parameters) == ("repository", "index_path", "expected_index_sha256")
    assert all(signature.parameters[name].default is inspect.Parameter.empty for name in
        ("index_path", "expected_index_sha256"))
    source = inspect.getsource(complete)
    assert "from .carry167_full_lane" not in source
    assert "from .carry167_coordinator" not in source
    assert "make_provider(" not in source and "make_request(" not in source
    assert "write_file(" not in source and "subprocess" not in source
