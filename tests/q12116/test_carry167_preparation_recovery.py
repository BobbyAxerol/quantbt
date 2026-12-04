"""Small authored registered prefixes; historical retained evidence is never touched."""
from dataclasses import replace
import pytest

from tools.q121_runtime import campaign164_store as store
from tools.q121_runtime import carry167_full_preparation as prep
from tools.q121_runtime import carry167_preparation_recovery as recovery
from tools.q121_runtime.joint166_identity import canonical_identity
from .test_carry167_full_preparation import h, document, rows, LIMITS, Objects, canonical_json


def rewrite(path, value):
    raw = value if type(value) is bytes else store.json_bytes(value)
    path.chmod(0o644)
    path.write_bytes(raw)


def snapshot(root):
    return {str(path.relative_to(root)): store.digest(path.read_bytes())
        for path in root.rglob("*") if path.is_file()}


def repin(prefix, *names):
    proof = store.json_object(prefix["proof"].read_bytes())
    for name in names:
        proof["case_files"][name] = store.digest((prefix["root"] / name).read_bytes())
    rewrite(prefix["proof"], proof)
    prefix["sha256"] = store.digest(prefix["proof"].read_bytes())


@pytest.fixture
def prefix(h):
    old = h.output.parent / "carry-full-preparation-02/preparation"
    old.parent.mkdir()
    h.output = old
    def interrupt(inputs, spec):
        if spec["case"] == "is-08-high": raise InterruptedError("authored original timeout")
        return h.entry(inputs, spec)
    with pytest.raises(InterruptedError): h.run(preparation_entry=interrupt)
    assert len(h.prepared) == 17
    for name in recovery.PREFIX:
        path = old / (name + ".json")
        row = document(old, path.name)
        # Match the original e32 record schema, before recovery provenance existed.
        del row["preparation_origin"]
        rewrite(path, row)
    store.write_file(old.parent, "seal.json", store.json_bytes(dict(authored=True, revision="e32be34")))
    store.write_file(old.parent, "cold-prefix-readback.py", b"# authored cold-reader source pin\n")
    proof = dict(status="PASS_RETAINED_PREPARATION_PREFIX_NOT_FULL114", complete_records=17,
        case_files={name + ".json": store.digest((old / (name + ".json")).read_bytes())
            for name in recovery.PREFIX}, byte_and_typed_equal_pairs=list(range(8)), unmatched_folds=[8],
        native_denials=[], financial_invocations=0, optimizer_proposals=0,
        source_seal_sha256=store.digest((old.parent / "seal.json").read_bytes()),
        script_sha256=store.digest((old.parent / "cold-prefix-readback.py").read_bytes()))
    store.write_file(old.parent, "prefix-readback.json", store.json_bytes(proof))
    value = dict(root=old, proof=old.parent / "prefix-readback.json",
        sha256=store.digest((old.parent / "prefix-readback.json").read_bytes()))
    h.output = old.parent.parent / "new-preparation"
    h.prepared.clear()
    h.constructed.clear()
    h.loaded = h.validated = 0
    return value


def resume(h, prefix, **kwargs):
    return h.run(previous_root=prefix["root"], previous_proof_sha256=prefix["sha256"], **kwargs)


def test_exact_17_reused_97_fresh_full_manifest_pairs_bodies_and_unchanged_originals(h, prefix):
    store.write_file(prefix["root"] / "objects/aa", "f" * 64 + ".blob", b"orphan incomplete bytes")
    before = snapshot(prefix["root"].parent)
    result = resume(h, prefix)
    records = rows(h)
    assert result["status"] == "PASS_CURRENT_CARRY_REQUEST_SHARING_ZERO_ACCOUNTS"
    assert (result["reused_preparations"], result["fresh_preparations"], result["preparations"]) == (17, 97, 114)
    assert result["original_lineage"] == dict(preparation_02=17, preparation_03=0, current=97)
    assert result["recovery"]["reused_cases"] == list(recovery.PREFIX)
    assert len(h.prepared) == 97 and h.loaded == h.validated == 1 and h.factory_calls == 0
    assert len(h.constructed) == 168
    assert all(row["preparation_origin"] == "REUSED_VERIFIED_PREFIX" for row in records[:17])
    assert all(row["preparation_origin"] == "FRESH" for row in records[17:])
    for offset in range(0, 56, 2):
        assert records[offset]["request"] == records[offset + 1]["request"]
        assert records[offset]["binding_sha256"] != records[offset + 1]["binding_sha256"]
    reader = Objects(h.output / "objects", LIMITS)
    for row in records[:17]:
        name = row["binding"]["case"]
        old = document(prefix["root"], name + ".json")
        assert row["request"] == old["request"] and row["binding"] == old["binding"]
        assert reader.get(row["request"]["object"]) == Objects(prefix["root"] / "objects", LIMITS).get(old["request"]["object"])
    assert snapshot(prefix["root"].parent) == before
    manifest = document(h.output, "manifest.json")
    assert manifest["fresh_preparations"] == 97 and manifest["reused_preparations"] == 17
    assert result["financial_invocations"] == result["optimizer_proposals"] == 0


@pytest.mark.parametrize("change", ["params", "source", "prefix", "clock", "retention", "role",
    "calendar", "binding_sha", "extra", "duplicate_case"])
def test_changed_old_binding_and_unknown_metadata_fail_before_any_preparation(h, prefix, change):
    path = prefix["root"] / "is-00-low.json"
    row = document(prefix["root"], path.name)
    binding = row["binding"]
    if change == "params": binding["params"]["funding_lookback"] = 60
    elif change == "source": binding["source_identity"] = "d" * 64
    elif change == "prefix": binding["prefix"]["sha256"] = "d" * 64
    elif change == "clock": binding["policies"][0]["period"]["first_action_at_ns"] += 1
    elif change == "retention": binding["retention"] = "audit"
    elif change == "role": binding["account_role"] = "continuous_deployment"
    elif change == "calendar": binding["calendar"]["sha256"] = "d" * 64
    elif change == "extra": row["unknown_source_metadata"] = dict(extra="not admitted")
    elif change == "duplicate_case": binding["case"] = "is-00-high"
    row["binding_sha256"] = store.digest(canonical_json(binding).encode()) if change != "binding_sha" else "d" * 64
    rewrite(path, row)
    repin(prefix, path.name)
    with pytest.raises(ValueError, match="binding differs|case metadata"):
        resume(h, prefix)
    assert not h.prepared and not (h.output / "result.json").exists()


@pytest.mark.parametrize("change", ["missing", "unknown", "duplicate_json", "proof", "seal", "script"])
def test_roster_proof_and_duplicate_metadata_are_strict(h, prefix, change):
    root = prefix["root"]
    if change == "missing": (root / "is-00-high.json").unlink()
    elif change == "unknown": store.write_file(root, "is-09-low.json", b"{}")
    elif change == "duplicate_json":
        path = root / "dependencies.json"
        rewrite(path, b'{"source_identity":"' + b"a" * 64 + b'",' + path.read_bytes()[1:])
    elif change == "proof": prefix["sha256"] = "d" * 64
    elif change == "seal": rewrite(root.parent / "seal.json", dict(source="changed"))
    else: rewrite(root.parent / "cold-prefix-readback.py", b"changed source")
    with pytest.raises(ValueError): resume(h, prefix)
    assert not h.prepared and not (h.output / "result.json").exists()


@pytest.mark.parametrize("change", ["facts", "frame", "missing", "extra", "body"])
def test_full_original_source_bodies_and_metadata_are_required(h, prefix, change):
    path = prefix["root"] / "dependencies.json"
    dependencies = document(prefix["root"], path.name)
    if change in {"facts", "frame"}: dependencies[change]["sha256"] = "d" * 64
    elif change == "missing": del dependencies["frame"]
    elif change == "extra": dependencies["unregistered_source"] = "not admitted"
    else:
        part = dependencies["facts"]["parts"][0]
        body = prefix["root"] / "objects" / part["shard"] / (part["encoded_sha256"] + ".blob")
        rewrite(body, b"bad source bytes")
    rewrite(path, dependencies)
    with pytest.raises(ValueError): resume(h, prefix)
    assert not h.prepared


@pytest.mark.parametrize("change", ["canonical_sha", "canonical_size", "body", "projection", "typed_contract", "missing_contract"])
def test_original_request_hash_body_and_typed_projection_cannot_change(h, prefix, change):
    path = prefix["root"] / "is-00-low.json"
    row = document(prefix["root"], path.name)
    request = row["request"]
    if change == "canonical_sha": request["canonical_identity"]["sha256"] = "d" * 64
    elif change == "canonical_size": request["canonical_identity"]["canonical_bytes"] += 1
    elif change == "projection": request["projection"]["carry_events"] += 1
    elif change == "typed_contract": request["projection"]["request_contract"] = "d" * 64
    elif change == "missing_contract": del request["projection"]["request_contract"]
    else:
        part = request["object"]["parts"][0]
        body = prefix["root"] / "objects" / part["shard"] / (part["encoded_sha256"] + ".blob")
        rewrite(body, b"bad request bytes")
    rewrite(path, row)
    if change != "typed_contract": repin(prefix, path.name)
    with pytest.raises(ValueError): resume(h, prefix)
    assert not h.prepared and document(h.output, "failure.json")["complete_case_records"] == 0


@pytest.mark.parametrize("change", ["actions", "retention", "daily"])
def test_self_consistent_raw_hash_cannot_override_bound_request_clocks(h, prefix, change):
    path = prefix["root"] / "is-00-low.json"
    row = document(prefix["root"], path.name)
    reader = Objects(prefix["root"] / "objects", LIMITS)
    value = store.json_object(reader.get(row["request"]["object"]))
    if change == "actions": value["order_bundle"]["decision_times"] = []
    elif change == "retention": value["retention"] = "audit"
    else: value["observation_plan"]["grid_times"] = []
    raw = canonical_json(value).encode()
    row["request"]["object"] = reader.put(raw)
    row["request"]["canonical_identity"] = dict(sha256=store.digest(raw), canonical_bytes=len(raw))
    rewrite(path, row)
    repin(prefix, path.name)
    with pytest.raises(ValueError, match="clocks differ"): resume(h, prefix)
    assert not h.prepared


def test_new_facts_prehistory_change_rejects_reuse_even_when_request_would_be_equal(h, prefix):
    facts = h.inputs.facts
    h.inputs.facts = replace(facts, funding=((facts.funding[0][0], "0.0099"), *facts.funding[1:]))
    with pytest.raises(ValueError, match="dependency metadata differs"): resume(h, prefix)
    assert not h.prepared and document(h.output, "failure.json")["reused_preparations"] == 0


def test_recovered_pairs_and_singleton_are_checked_against_fresh_high(h, prefix):
    def changed(request, window):
        return replace(request, order_bundle=replace(request.order_bundle, decision_times=()))
    h.transform = changed
    with pytest.raises(ValueError, match="invariance failed"): resume(h, prefix)
    failure = document(h.output, "failure.json")
    assert (failure["reused_preparations"], failure["fresh_preparations"], failure["complete_case_records"]) == (17, 1, 18)
    assert len(h.prepared) == 1 and not (h.output / "result.json").exists()


def test_interruption_retains_reused_and_fresh_prefix_no_retry_and_original_files(h, prefix):
    before = snapshot(prefix["root"].parent)
    original = InterruptedError("authored successor interruption")
    def entry(inputs, spec):
        if spec["case"] == "is-09-low": raise original
        return h.entry(inputs, spec)
    with pytest.raises(InterruptedError) as caught:
        resume(h, prefix, preparation_entry=entry)
    assert caught.value is original
    failure = document(h.output, "failure.json")
    assert (failure["reused_preparations"], failure["fresh_preparations"]) == (17, 1)
    assert failure["complete_case_records"] == 18 and len(h.prepared) == 1
    assert snapshot(prefix["root"].parent) == before
    with pytest.raises(FileExistsError): resume(h, prefix)
    assert len(h.prepared) == 1


def test_recovered_canonical_metadata_matches_previous_encoder_and_typed_projection(h, prefix):
    first = next(prep.cases(h.inputs.folds))
    request = h.entry(h.inputs, first).prepare("score").request
    old = document(prefix["root"], first["case"] + ".json")["request"]
    from tools.q121_runtime.carry167_pilot_inputs import request_projection
    assert old["canonical_identity"] == canonical_identity(request)
    assert old["projection"] == request_projection(request)
    raw = Objects(prefix["root"] / "objects", LIMITS).get(old["object"])
    assert raw == canonical_json(request).encode()


def test_recovered_pair_contracts_are_checked_even_when_both_bodies_match(h, prefix):
    path = prefix["root"] / "is-00-high.json"
    row = document(prefix["root"], path.name)
    row["request"]["projection"]["request_contract"] = "d" * 64
    rewrite(path, row)
    repin(prefix, path.name)
    with pytest.raises(ValueError, match="invariance failed"): resume(h, prefix)
    failure = document(h.output, "failure.json")
    assert failure["complete_case_records"] == failure["reused_preparations"] == 2
    assert failure["fresh_preparations"] == 0 and not h.prepared


@pytest.mark.parametrize("seconds", [True, 0, -1, 901, float("inf"), float("nan")])
def test_prospective_900_second_cap_is_finite_and_strict(h, seconds):
    with pytest.raises(ValueError, match="finite preparation time cap"): h.run(max_seconds=seconds)
    assert not h.output.exists()


@pytest.fixture
def completion(h, prefix):
    current = prefix["root"].parent.parent / "carry-full-preparation-03/preparation"
    current.parent.mkdir()
    h.output = current
    def interrupt(inputs, spec):
        if spec["case"] == "forward-27-score": raise InterruptedError("authored 110-case timeout")
        return h.entry(inputs, spec)
    with pytest.raises(InterruptedError): resume(h, prefix, preparation_entry=interrupt)
    assert len(h.prepared) == 93
    for name in recovery.PREFIX:
        path = current / (name + ".json")
        row = document(current, path.name)
        row["previous"]["prefix_proof_sha256"] = recovery.PROOF_SHA256
        rewrite(path, row)
    store.write_file(current.parent, "seal.json", store.json_bytes(dict(authored=True, source="03")))
    store.write_file(current.parent, "cold-completion-prefix.py", b"# authored 110-case proof source\n")
    proof = dict(status="PASS_RETAINED_110_PREPARATION_PREFIX_NOT_FULL114", complete_records=110,
        case_files={name + ".json": store.digest((current / (name + ".json")).read_bytes())
            for name in recovery.COMPLETION_PREFIX}, byte_and_typed_equal_pairs=list(range(28)),
        financial_invocations=0, optimizer_proposals=0, original_lineage=dict(FRESH=93, REUSED_VERIFIED_PREFIX=17),
        source_seal_sha256=store.digest((current.parent / "seal.json").read_bytes()),
        script_sha256=store.digest((current.parent / "cold-completion-prefix.py").read_bytes()))
    path = current.parent / "completion-prefix-readback.json"
    store.write_file(current.parent, path.name, store.json_bytes(proof))
    h.output = current.parent.parent / "final-preparation"
    h.prepared.clear()
    h.constructed.clear()
    h.loaded = h.validated = 0
    return dict(root=current, proof=path, sha256=store.digest(path.read_bytes()))


def test_registered110_reuse_only_four_fresh_preserves_all_bodies_and_original_lineage(h, completion):
    before = snapshot(completion["root"].parent)
    def entry(inputs, spec):
        value = h.entry(inputs, spec)
        if spec["case"] in recovery.COMPLETION_PREFIX:
            value.prepare = lambda retention: pytest.fail("reused case called prepare")
        return value
    result = resume(h, completion, previous_prefix="completion110", preparation_entry=entry)
    assert result["fresh_preparations"] == 4 and result["reused_preparations"] == 110
    assert result["original_lineage"] == dict(preparation_02=17, preparation_03=93, current=4)
    assert result["preparations"] == 114 and result["is_equal_pairs"] == 28
    assert result["status"] == "PASS_CURRENT_CARRY_REQUEST_SHARING_ZERO_ACCOUNTS"
    assert len(h.prepared) == 4 and h.factory_calls == 0 and h.loaded == h.validated == 1
    assert [retention for _, retention in h.prepared] == ["score", "audit", "score", "audit"]
    assert [len(window.parts) for window, _ in h.prepared] == [0, 0, 28, 28]
    records = rows(h)
    reader = Objects(h.output / "objects", LIMITS)
    old_reader = Objects(completion["root"] / "objects", LIMITS)
    for row in records[:110]:
        old = document(completion["root"], row["binding"]["case"] + ".json")
        assert row["binding"] == old["binding"] and row["request"] == old["request"]
        assert reader.get(row["request"]["object"]) == old_reader.get(old["request"]["object"])
        if "previous" in old: assert row["previous"]["previous"] == old["previous"]
    assert snapshot(completion["root"].parent) == before
    assert document(h.output, "manifest.json")["original_lineage"] == result["original_lineage"]
    assert result["financial_invocations"] == result["optimizer_proposals"] == 0


@pytest.mark.parametrize("change", ["schema", "origin", "provenance", "proof", "forward_clocks"])
def test_completion110_wrong_schema_origin_proof_or_forward_clocks_fail_closed(h, completion, change):
    name = "forward-00-score.json" if change == "forward_clocks" else "is-00-low.json"
    path = completion["root"] / name
    row = document(completion["root"], name)
    if change == "schema":
        del row["preparation_origin"]
        del row["previous"]
    elif change == "origin": row["preparation_origin"] = "FRESH"
    elif change == "provenance": row["previous"]["prefix_proof_sha256"] = "d" * 64
    elif change == "proof": completion["sha256"] = recovery.PROOF_SHA256
    else:
        reader = Objects(completion["root"] / "objects", LIMITS)
        value = store.json_object(reader.get(row["request"]["object"]))
        value["order_bundle"]["decision_times"] = []
        raw = canonical_json(value).encode()
        row["request"]["object"] = reader.put(raw)
        row["request"]["canonical_identity"] = dict(sha256=store.digest(raw), canonical_bytes=len(raw))
    if change != "proof":
        rewrite(path, row)
        repin(completion, name)
    with pytest.raises(ValueError): resume(h, completion, previous_prefix="completion110")
    assert not h.prepared and not (h.output / "result.json").exists()
    assert document(h.output, "failure.json")["fresh_preparations"] == 0


def test_only_two_registered_prefix_kinds_are_accepted(h):
    with pytest.raises(ValueError, match="registered recovery prefix"):
        h.run(previous_root=h.output.parent, previous_prefix="arbitrary109")
    assert not h.output.exists()
