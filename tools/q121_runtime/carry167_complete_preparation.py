"""Read-only historical custody proof, not current-source or runtime admission.

The caller must seal expected_index_sha256 independently. Encoded byte equality
and unchanged codecs reuse the original complete raw/typed readback certificate;
this reader never decompresses requests, facts, frames, or calendars.
"""
from collections import Counter
from copy import deepcopy
import math
from pathlib import Path, PurePosixPath
import re

from . import campaign164_store as store

SCHEMA = "quantbt.q121167.full_preparation.v1"
INDEX_SCHEMA = "quantbt.q121167.preparation_completion.v1"
INDEX_PATH = "docs/upgrades/q121-16/carry_preparation_completion_result.json"
INDEX_SHA256 = "c20d709838906138c5b86b66d4ec8ecc07ace1767ed5ce8fc865dd6fda3ae45a"
BASE = ".maturin/q121-16-7/attempt-001"
LANE = BASE + "/carry-full-preparation-04"
COMMANDS = ("pure", "architecture", "stage", "surface", "prepare")
CASES = (tuple(f"is-{i:02d}-{s}" for i in range(28) for s in ("low", "high"))
    + tuple(f"forward-{i:02d}-{s}" for i in range(28) for s in ("score", "audit"))
    + ("continuous-score", "continuous-audit"))
LINEAGE = dict(preparation_02=17, preparation_03=93, current=4)
PROOF17 = "c9afd1aac7bbe4fdaa325f430c4aea2c885c2a9655cc415875b4e9fb04a85f42"
PROOF110 = "0b0044a04adab6c70167d506abd94c9d0ad3abc785cec8288b6b07c8616fddc8"
AUTHORITY = "AUTHENTICATED_ORIGINAL_TYPED_PROJECTION_UNCHANGED_BUILDER_AND_INPUTS"
CODECS = ("tools/q121_runtime/campaign164_store.py",
    "tools/q121_runtime/carry167_study_archive.py", "src/quantbt/contracts/_shared.py",
    "tools/q121_runtime/carry167_full_preparation.py",
    "tools/q121_runtime/carry167_preparation_recovery.py",
    "tools/q121_runtime/carry167_pilot_inputs.py")
MIB = 1024**2
PART = MIB
HEADER = 256 * 1024
MAX_METADATA = 16 * MIB
MAX_ENCODED = 32 * MIB
MAX_OBJECTS = 512
MAX_PARTS = 2048
DAY = 86_400_000_000_000


def _need(ok, reason):
    store.require(ok, "Carry complete preparation: " + reason)


def _sha(value):
    return type(value) is str and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def _integer(value, minimum=0):
    return type(value) is int and value >= minimum


def _seconds(value):
    return type(value) in (int, float) and math.isfinite(value) and 0 <= value <= 900


def _refs(value, depth=0):
    _need(depth <= 64, "metadata nesting budget")
    if type(value) is dict:
        # A partial descriptor must fail, not disappear from recursive custody.
        if ("parts" in value and ("sha256" in value or type(value["parts"]) is list)
                or {"sha256", "raw_bytes"} <= set(value)):
            _need(set(value) == {"sha256", "raw_bytes", "parts"}, "object descriptor schema")
            yield value
        else:
            for child in value.values():
                yield from _refs(child, depth + 1)
    elif type(value) is list:
        for child in value:
            yield from _refs(child, depth + 1)


class _Reader:
    def __init__(self, repository):
        self.repository = store.absolute(repository)
        with store.directory(self.repository):
            pass
        self.root = self.repository / LANE / "preparation"
        self.objects, self.parts, self.anchors = {}, {}, {}
        self.metadata_bytes = self.metadata_decoded = self.encoded_bytes = self.encoded_read = 0
        self.part_count = 0
        self.document_objects, self.body_objects = set(), set()

    def path(self, name):
        _need(type(name) is str and name and "\x00" not in name, "repository path required")
        path = PurePosixPath(name)
        _need(not path.is_absolute() and str(path) == name and ".." not in path.parts,
            "canonical repository-relative path required")
        return self.repository / name

    def read(self, path, expected=None, *, limit=MAX_METADATA, metadata=True):
        if expected is not None:
            _need(_sha(expected), "explicit anchor SHA required")
        raw = store.read_file(path.parent, path.name, limit)
        sha = store.digest(raw)
        _need(expected is None or sha == expected, "anchor hash differs: " + path.name)
        if metadata:
            self.metadata_bytes += len(raw)
            _need(self.metadata_bytes <= MAX_METADATA, "metadata file budget")
        self.anchors[str(path.relative_to(self.repository))] = sha
        return raw

    def json(self, path, expected=None, *, limit=MAX_METADATA):
        return store.json_object(self.read(path, expected, limit=limit))

    def reference(self, ref):
        _need(type(ref) is dict and set(ref) == {"sha256", "raw_bytes", "parts"}
            and _sha(ref["sha256"]) and _integer(ref["raw_bytes"], 1)
            and ref["raw_bytes"] <= store.MAX_DECODED and type(ref["parts"]) is list
            and len(ref["parts"]) == (ref["raw_bytes"] + PART - 1) // PART,
            "object reference schema/length")
        previous = self.objects.get(ref["sha256"])
        _need(previous is None or previous == ref, "conflicting object identity")
        if previous is not None:
            return
        _need(len(self.objects) < MAX_OBJECTS and self.part_count + len(ref["parts"]) <= MAX_PARTS,
            "object/part census budget")
        self.part_count += len(ref["parts"])
        for ordinal, part in enumerate(ref["parts"]):
            _need(type(part) is dict and set(part) == {"shard", *store._REF_KEYS}
                and type(part["shard"]) is str and re.fullmatch(r"[0-9a-f]{2}", part["shard"]),
                "object part schema")
            blob = {key: value for key, value in part.items() if key != "shard"}
            store.validate_ref(blob, "request")
            _need(blob["raw_bytes"] == min(PART, ref["raw_bytes"] - ordinal * PART)
                and blob["raw_sha256"][:2] == part["shard"] and blob["encoded_bytes"] <= PART + 1024,
                "object part declared length/shard")
            if len(ref["parts"]) == 1:
                _need(blob["raw_sha256"] == ref["sha256"], "single-part raw identity")
            key = (part["shard"], blob["encoded_sha256"])
            _need(key not in self.parts or self.parts[key] == part, "conflicting encoded part identity")
            if key in self.parts:
                continue
            _need(self.encoded_bytes + blob["encoded_bytes"] <= MAX_ENCODED
                and self.encoded_read + blob["encoded_bytes"] <= MAX_ENCODED, "encoded byte budget")
            path = self.root / "objects" / part["shard"] / (blob["encoded_sha256"] + ".blob")
            encoded = self.read(path, blob["encoded_sha256"], limit=blob["encoded_bytes"], metadata=False)
            _need(len(encoded) == blob["encoded_bytes"] and store.digest(encoded) == blob["encoded_sha256"],
                "encoded part hash/length differs")
            self.encoded_bytes += len(encoded)
            self.encoded_read += len(encoded)
            self.parts[key] = deepcopy(part)
        self.objects[ref["sha256"]] = deepcopy(ref)

    def scan(self, value):
        for ref in _refs(value):
            self.reference(ref)

    def document(self, path, descriptor=None):
        if descriptor is not None:
            _need(type(descriptor) is dict and set(descriptor) == {"path", "sha256", "bytes"}
                and descriptor["path"] == path.name and _integer(descriptor["bytes"], 1)
                and descriptor["bytes"] <= HEADER, "exact document descriptor required")
        raw = self.read(path, None if descriptor is None else descriptor["sha256"], limit=HEADER)
        _need(descriptor is None or len(raw) == descriptor["bytes"], "document byte length differs")
        row = store.json_object(raw)
        if row.get("schema") == SCHEMA + ".lossless_document":
            _need(set(row) == {"schema", "object"}, "exact lossless document wrapper required")
            ref = row["object"]
            self.reference(ref)
            _need(ref["sha256"] not in self.body_objects, "raw body cannot be decoded as metadata")
            self.metadata_decoded += ref["raw_bytes"]
            _need(self.metadata_decoded <= MAX_METADATA, "metadata decompression budget")
            self.encoded_read += sum(part["encoded_bytes"] for part in ref["parts"])
            _need(self.encoded_read <= MAX_ENCODED, "total encoded read budget")
            # Only this metadata-only route may invoke the original full decoder.
            from .carry167_study_archive import Limits, Objects
            decoded = Objects(self.root / "objects", Limits(max_bytes=MAX_ENCODED,
                max_object_bytes=MAX_METADATA)).get(ref)
            row = store.json_object(decoded)
            _need(row.get("schema") != SCHEMA + ".lossless_document", "nested document wrapper")
            self.document_objects.add(ref["sha256"])
        self.scan(row)
        return row


def _counts(refs):
    parts = [part for ref in refs.values() for part in ref["parts"]]
    unique = {(p["shard"], p["encoded_sha256"]): p for p in parts}
    return dict(unique_objects=len(refs), raw_bytes=sum(r["raw_bytes"] for r in refs.values()),
        parts=len(parts), unique_encoded_parts=len(unique),
        encoded_bytes=sum(p["encoded_bytes"] for p in unique.values()), hashes=sorted(refs))


def _prior_root(value, number):
    _need(type(value) is str and "\x00" not in value, "historical provenance root required")
    path = PurePosixPath(value)
    suffix = BASE + f"/carry-full-preparation-{number}/preparation"
    _need(path.is_absolute() and str(path) == value and ".." not in path.parts
        and value.endswith("/" + suffix), "original preparation provenance root differs")
    return value[:-len(suffix)]


def _lineage(row, ordinal, repository_prefix):
    if ordinal >= 110:
        _need(row.get("preparation_origin") == "FRESH" and "previous" not in row,
            "four fresh completion cases required")
        return "current"
    _need(row.get("preparation_origin") == "REUSED_VERIFIED_PREFIX", "110 reused cases required")
    previous = row.get("previous")
    fields = {"previous_root", "case_file_sha256", "prefix_proof_sha256", "original_seconds",
        "typed_contract_authority", "original_lineage", "preparation_origin"}
    if ordinal < 17:
        fields.add("previous")
    _need(type(previous) is dict and set(previous) == fields, "exact original lineage metadata required")
    origin = "preparation_02" if ordinal < 17 else "preparation_03"
    _need(_prior_root(previous["previous_root"], "03") == repository_prefix
        and previous["prefix_proof_sha256"] == PROOF110 and _sha(previous["case_file_sha256"])
        and previous["typed_contract_authority"] == AUTHORITY and _seconds(previous["original_seconds"])
        and previous["original_lineage"] == origin
        and previous["preparation_origin"] == ("REUSED_VERIFIED_PREFIX" if ordinal < 17 else "FRESH"),
        "original 17+93 lineage differs")
    if ordinal < 17:
        old = previous["previous"]
        _need(type(old) is dict and set(old) == {"previous_root", "case_file_sha256",
            "prefix_proof_sha256", "original_seconds", "typed_contract_authority"}
            and _prior_root(old["previous_root"], "02") == repository_prefix
            and old["prefix_proof_sha256"] == PROOF17 and _sha(old["case_file_sha256"])
            and old["typed_contract_authority"] == AUTHORITY and _seconds(old["original_seconds"]),
            "nested original17 lineage differs")
    return origin


def _projection(row, spec, dependencies, encode):
    binding, request = row["binding"], row["request"]
    binding_fields = {"case", "role", "fold_id", "retention", "params", "source_identity",
        "market_identity", "custody_identity", "dependencies", "source_signature", "account_role",
        "period", "interval_ns", "provider_id", "economics_id", "bound_params", "calendar", "policies",
        "prefix", "strategy_inputs_equivalent"}
    _need(type(binding) is dict and set(binding) == binding_fields
        and all(binding.get(k) == v and type(binding.get(k)) is type(v)
        for k, v in spec.items()), "ordered case role/params/retention binding differs")
    _need(encode(binding["params"]) == encode(spec["params"])
        and encode(binding["bound_params"]) == encode({} if spec["role"] == "continuous" else spec["params"])
        and _sha(binding["source_signature"]) and _sha(binding["economics_id"])
        and type(binding["provider_id"]) is str and 0 < len(binding["provider_id"]) <= 256,
        "full source/parameter/provider metadata differs")
    _need(binding.get("dependencies") == dependencies and _sha(row["binding_sha256"])
        and store.digest(encode(binding)) == row["binding_sha256"], "binding hash/dependencies differ")
    _need(type(request) is dict and set(request) == {"object", "canonical_identity", "projection"},
        "exact request metadata required")
    ref, wire, projection = request["object"], request["canonical_identity"], request["projection"]
    _need(type(ref) is dict and set(ref) == {"sha256", "raw_bytes", "parts"},
        "request object reference required")
    _need(type(wire) is dict and set(wire) == {"sha256", "canonical_bytes"}
        and wire["sha256"] == ref["sha256"] and type(wire["canonical_bytes"]) is int
        and wire["canonical_bytes"] == ref["raw_bytes"], "wire canonical identity differs")
    keys = {"request_contract", "retention", "opening_at_ns", "closing_at_ns", "daily_endpoints",
        "carry_events", "opportunities", "decision_times"}
    _need(type(projection) is dict and set(projection) == keys and _sha(projection["request_contract"])
        and all(_integer(projection[k]) for k in ("daily_endpoints", "carry_events", "opportunities", "decision_times")),
        "authenticated typed projection schema differs")
    period, policies, interval = binding.get("period"), binding.get("policies"), binding.get("interval_ns")
    period_fields = {"opening_at_ns", "closing_at_ns", "first_action_at_ns", "interval_ns", "schema_version"}
    _need(type(period) is dict and set(period) == period_fields
        and type(period.get("schema_version")) is int and period["schema_version"] == 1
        and all(type(period.get(k)) is int for k in
        ("opening_at_ns", "closing_at_ns", "first_action_at_ns", "interval_ns"))
        and _integer(interval, 1) and period["interval_ns"] == interval
        and period["opening_at_ns"] < period["closing_at_ns"]
        and period["first_action_at_ns"] == period["opening_at_ns"] + interval
        and type(policies) is list and len(policies) == (28 if spec["role"] == "continuous" else 1),
        "period/policy metadata required")
    opening, closing = period["opening_at_ns"], period["closing_at_ns"]
    _need(projection["opening_at_ns"] == opening and type(projection["opening_at_ns"]) is int
        and projection["closing_at_ns"] == closing and type(projection["closing_at_ns"]) is int
        and projection["retention"] == spec["retention"]
        and projection["daily_endpoints"] == (closing - opening) // DAY,
        "typed period/retention/daily projection differs")
    _need(type(binding.get("calendar")) is dict
        and set(binding["calendar"]) == {"sha256", "raw_bytes", "parts"}
        and type(binding.get("prefix")) is dict
        and set(binding["prefix"]) == {"sha256", "canonical_bytes", "through_at_ns", "rows", "reconstruction", "facts"}
        and _sha(binding["prefix"]["sha256"]) and _integer(binding["prefix"]["canonical_bytes"], 1)
        and type(binding["prefix"]["through_at_ns"]) is int
        and type(binding["prefix"]["rows"]) is dict
        and set(binding["prefix"]["rows"]) == {"spot", "perpetual", "funding"}
        and all(_integer(count) for count in binding["prefix"]["rows"].values())
        and binding["prefix"].get("facts") == dependencies["facts"]
        and binding["prefix"].get("through_at_ns") == opening
        and binding["prefix"].get("reconstruction") == "FULL_FACTS_ROWS_AT_OR_BEFORE_OPENING"
        and binding.get("account_role") == ("continuous_deployment" if spec["role"] == "continuous"
            else "independent_diagnostic")
        and binding.get("strategy_inputs_equivalent") == "NOT_INFERRED_FROM_REQUEST_EQUALITY",
        "calendar/prefix/account-role binding differs")
    decisions, previous_close = 0, opening
    for policy in policies:
        _need(type(policy) is dict and set(policy) == {"period", "params", "source_signature", "calendar"}
            and type(policy["period"]) is dict and type(policy["calendar"]) is dict
            and set(policy["calendar"]) == {"sha256", "raw_bytes", "parts"},
            "full policy calendar reference required")
        child = policy["period"]
        _need(set(child) == period_fields and type(child.get("schema_version")) is int
            and child["schema_version"] == 1 and _sha(policy["source_signature"])
            and encode(policy["params"]) == encode(spec["params"])
            and all(type(child.get(k)) is int for k in ("opening_at_ns", "closing_at_ns",
            "first_action_at_ns", "interval_ns")) and child["interval_ns"] == interval
            and opening <= child["opening_at_ns"] < child["closing_at_ns"] <= closing
            and child["opening_at_ns"] >= previous_close
            and child["first_action_at_ns"] == child["opening_at_ns"] + interval,
            "ordered policy period/first-action metadata differs")
        first = max(0, -((opening + interval - child["first_action_at_ns"]) // DAY))
        last = (min(closing, child["closing_at_ns"]) - 1 - opening - interval) // DAY
        decisions += max(0, last - first + 1)
        previous_close = child["closing_at_ns"]
    _need(projection["decision_times"] == decisions, "typed decision-time projection differs")
    # Typed identity is deliberately not equated with the canonical wire SHA.
    return request


def verify_complete_preparation(repository, *, index_path, expected_index_sha256):
    """Return detached historical evidence; caller supplies an independently sealed pin.

    No writes, directory inventory cleanup, builders, policy/provider factories,
    current dependency exceptions, runtime grants or financial calls occur here.
    """
    _need(_sha(expected_index_sha256), "caller-sealed expected index SHA required")
    reader = _Reader(repository)
    name = str(index_path)
    if Path(name).is_absolute():
        path = store.absolute(name)
        _need(path.is_relative_to(reader.repository), "index outside repository")
        name = str(path.relative_to(reader.repository))
    index_relative = name
    index = reader.json(reader.path(name), expected_index_sha256, limit=HEADER)
    _need(index.get("schema") == INDEX_SCHEMA
        and index.get("status") == "PASS_114_GATED_SOURCE_PREPARATIONS_NOT_FULL_STUDY"
        and index.get("lane") == LANE and index.get("original_lineage") == LINEAGE,
        "historical completion index state/lineage differs")
    _need(all(_sha(index.get(k)) for k in ("seal_sha256", "result_sha256", "manifest_sha256",
        "cleanup_sha256", "native_wheel_sha256")), "all original anchor hashes required")
    census = dict(preparations=114, IS_preparations=56, forward_preparations=56,
        continuous_preparations=2, byte_and_typed_equal_IS_pairs=28,
        immediate_reused=110, immediate_fresh=4, unique_request_objects=86)
    _need(all(type(index.get(k)) is int and index[k] == v for k, v in census.items())
        and all(type(index.get(k)) is int and index[k] == 0 for k in
            ("financial_invocations", "optimizer_proposals", "model_fits", "builds"))
        and all(index.get(k) is False for k in ("full_study_admitted", "whole_phase_qualified",
            "public_speedup_qualified", "remote_release_authorized")), "historical index census/limits differ")
    lane = reader.repository / LANE
    seal = reader.json(lane / "seal.json", index.get("seal_sha256"))
    _need(seal.get("schema") == "quantbt.q121167.full_carry_lane.v1" and seal.get("mode") == "prepare"
        and seal.get("all_writers_done") is True and seal.get("runtime_admission") == "PREPARATION_ONLY_NO_FINANCE"
        and type(seal.get("financial_attempt_slots")) is int and seal["financial_attempt_slots"] == 0
        and type(seal.get("pins")) is dict and type(index.get("pins")) is int
        and len(seal["pins"]) == index["pins"], "original preparation seal required")
    codec_pins = {}
    for filename in CODECS:
        sha = seal["pins"].get(filename)
        _need(_sha(sha), "original codec source pin missing")
        reader.read(reader.path(filename), sha, metadata=False)
        codec_pins[filename] = sha
    reader.scan(index)
    reader.scan(seal)
    from quantbt.contracts._shared import canonical_json
    encode = lambda value: canonical_json(value).encode("utf-8")
    receipts = index.get("receipts")
    _need(type(receipts) is dict and set(receipts) == set(COMMANDS)
        and all(_sha(sha) for sha in receipts.values())
        and type(seal.get("commands")) is dict and set(seal["commands"]) == set(COMMANDS),
        "all five original commands required")
    command_seconds = 0.0
    for command in COMMANDS:
        folder = lane / "commands" / command
        receipt = reader.json(folder / "receipt.json", receipts[command], limit=HEADER)
        _need(receipt.get("status") == "PASS" and receipt.get("source_unchanged") is True
            and type(receipt.get("exit_code")) is int and receipt["exit_code"] == 0
            and receipt.get("stop_reason") is None and receipt.get("automatic_retry") is False
            and receipt.get("command") == seal["commands"][command]
            and _sha(receipt.get("log_sha256"))
            and all(type(receipt.get(k)) is int and receipt[k] == 0 for k in
                ("financial_attempt_slots_debited", "observed_native_invocations"))
            and _seconds(receipt.get("wall_seconds")), "original PASS command receipt differs")
        reader.scan(receipt)
        reader.read(folder / "command.log", receipt.get("log_sha256"), metadata=False)
        command_seconds += receipt["wall_seconds"]
    _need(type(index.get("command_seconds")) in (int, float)
        and math.isclose(command_seconds, index["command_seconds"], rel_tol=1e-12, abs_tol=1e-9),
        "original command debit differs")
    cleanup = reader.json(lane / "cleanup/receipt.json", index.get("cleanup_sha256"), limit=HEADER)
    reader.scan(cleanup)
    _need(cleanup.get("status") == "PASS_HOST_VERIFIED_CLEANUP"
        and cleanup.get("source_artifact_evidence_preserved") is True
        and type(cleanup.get("python_financial_calls")) is int and cleanup["python_financial_calls"] == 0
        and cleanup.get("stop_reason") is None, "original cleanup proof differs")
    native_sha = index.get("native_wheel_sha256")
    _need(_sha(native_sha) and any(name.endswith(".whl") and sha == native_sha
        for name, sha in seal["pins"].items()), "native wheel anchor missing from original seal")
    result = reader.json(reader.root / "result.json", index.get("result_sha256"), limit=HEADER)
    reader.scan(result)
    _need(result.get("schema") == SCHEMA
        and result.get("status") == "PASS_CURRENT_CARRY_REQUEST_SHARING_ZERO_ACCOUNTS"
        and all(type(result.get(k)) is int and result[k] == v for k, v in
            dict(preparations=114, IS_preparations=56, forward_preparations=56,
                continuous_preparations=2, is_equal_pairs=28, fresh_preparations=4, reused_preparations=110,
                financial_invocations=0, optimizer_proposals=0, account_capacity=0).items())
        and result.get("original_lineage") == LINEAGE and result.get("full_study_admitted") is False
        and result.get("whole_study_bound") is False, "original full readback result differs")
    inventory = result.get("inventory")
    _need(type(inventory) is dict and type(inventory.get("requests")) is dict
        and type(inventory["requests"].get("hashes")) is list
        and len(inventory["requests"]["hashes"]) == 86
        and all(_sha(sha) for sha in inventory["requests"]["hashes"])
        and len(set(inventory["requests"]["hashes"])) == 86, "original request inventory required")
    dependencies = result.get("dependencies")
    _need(type(dependencies) is dict and set(dependencies) == {"facts", "frame"}, "full facts/frame references required")
    reader.body_objects.update(inventory["requests"]["hashes"])
    for ref in dependencies.values():
        reader.reference(ref)
    reader.body_objects.update(ref["sha256"] for ref in _refs(dependencies))
    descriptor = result.get("manifest")
    _need(type(descriptor) is dict and descriptor.get("sha256") == index.get("manifest_sha256"),
        "manifest descriptor/index anchor differs")
    manifest = reader.document(reader.root / "manifest.json", descriptor)
    _need(manifest.get("schema") == SCHEMA and manifest.get("dependencies") == dependencies
        and manifest.get("original_lineage") == LINEAGE and manifest.get("fresh_preparations") == 4
        and manifest.get("reused_preparations") == 110 and manifest.get("recovery") == result.get("recovery")
        and type(manifest.get("cases")) is list and len(manifest["cases"]) == 114,
        "complete ordered manifest required")
    recovery = manifest.get("recovery")
    _need(type(recovery) is dict and set(recovery) == {"previous_root", "prefix_proof_sha256",
        "reused_cases", "reused_preparations"} and recovery["prefix_proof_sha256"] == PROOF110
        and recovery["reused_cases"] == list(CASES[:110]) and type(recovery["reused_preparations"]) is int
        and recovery["reused_preparations"] == 110, "authenticated completion110 recovery proof differs")
    repository_prefix = _prior_root(recovery["previous_root"], "03")
    reader.body_objects.update(ref["sha256"] for ref in _refs(manifest))
    reader.body_objects.difference_update(reader.document_objects)
    intent = dict(schema=SCHEMA, account_capacity=0, automatic_retry=False, max_seconds=600,
        limits=dict(max_accounts=1, max_bytes=48 * MIB, max_object_bytes=16 * MIB, max_records=114))
    _need(reader.read(reader.root / "intent.json", limit=HEADER) == store.json_bytes(intent),
        "original exact preparation intent differs")
    dependency_raw = reader.read(reader.root / "dependencies.json", limit=HEADER)
    dependency_document = store.json_object(dependency_raw)
    reader.scan(dependency_document)
    requests, pairs, lineage, case_files, projections = {}, {}, Counter(), {}, []
    for ordinal, (name, row) in enumerate(zip(CASES, manifest["cases"])):
        _need(type(row) is dict and set(row) == {"binding", "binding_sha256", "request", "seconds",
            "preparation_origin", "case_record"} | ({"previous"} if ordinal < 110 else set())
            and _seconds(row["seconds"]), "exact case record schema required")
        case_descriptor = row["case_record"]
        _need(type(case_descriptor) is dict and case_descriptor.get("path") == name + ".json",
            "ordered case filename differs")
        body = reader.document(reader.root / (name + ".json"), case_descriptor)
        _need(encode(body) == encode({k: v for k, v in row.items() if k != "case_record"}),
            "case file differs from exact manifest record")
        role = "is" if ordinal < 56 else "forward" if ordinal < 112 else "continuous"
        fold = ordinal // 2 if role == "is" else (ordinal - 56) // 2 if role == "forward" else None
        retention = "score" if role == "is" or ordinal % 2 == 0 else "audit"
        params = dict(funding_lookback=3 if ordinal % 2 == 0 else 60,
            entry_bps=0.0 if ordinal % 2 == 0 else 2.0) if role == "is" else dict(funding_lookback=33, entry_bps=1.2)
        spec = dict(case=name, role=role, fold_id=fold, retention=retention, params=params)
        request = _projection(row, spec, dependencies, encode)
        for identity in ("source_identity", "market_identity", "custody_identity"):
            _need(_sha(row["binding"].get(identity)), "full input identity required")
        _need(row["binding"]["source_identity"] == result.get("source_identity"), "source identity differs")
        lineage[_lineage(row, ordinal, repository_prefix)] += 1
        sha = request["object"]["sha256"]
        _need(sha not in requests or requests[sha] == request["object"], "request object descriptor conflict")
        requests[sha] = request["object"]
        if role == "is":
            if ordinal % 2 == 0:
                pairs[fold] = request
            else:
                _need(encode(pairs[fold]) == encode(request), "IS byte and typed projection sharing differs")
        case_files[name + ".json"] = deepcopy(case_descriptor)
        projections.append(dict(case=name, wire_sha256=sha,
            request_contract=request["projection"]["request_contract"], binding_sha256=row["binding_sha256"],
            canonical_identity=deepcopy(request["canonical_identity"]),
            projection=deepcopy(request["projection"])))
    _need(dict(lineage) == LINEAGE and len(requests) == 86, "exact114/86/17+93+4 census required")
    first_binding = manifest["cases"][0]["binding"]
    expected_dependencies = dict(**dependencies, **{k: first_binding[k] for k in
        ("source_identity", "market_identity", "custody_identity")})
    _need(dependency_raw == store.json_bytes(expected_dependencies)
        and all(all(row["binding"][k] == first_binding[k] for k in
            ("source_identity", "market_identity", "custody_identity")) for row in manifest["cases"]),
        "exact source/facts/frame dependency document differs")
    _need(not (reader.document_objects & reader.body_objects), "metadata object aliases raw body")
    request_counts, all_counts = _counts(requests), _counts(reader.objects)
    _need(request_counts == inventory["requests"] and all_counts == inventory.get("all_objects"),
        "authenticated original object inventory differs")
    _need(all(type(index.get(k)) is int and index[k] == v for k, v in dict(
        unique_request_raw_bytes=request_counts["raw_bytes"], unique_request_encoded_bytes=request_counts["encoded_bytes"],
        all_objects=all_counts["unique_objects"], all_object_raw_bytes=all_counts["raw_bytes"]).items()),
        "index/body inventory differs")
    _need(inventory.get("preparation_raw_bytes") == sum(row["request"]["object"]["raw_bytes"] for row in manifest["cases"])
        and inventory.get("case_record_metadata_bytes") == sum(v["bytes"] for v in case_files.values()),
        "original case byte census differs")
    return deepcopy(dict(schema="quantbt.q121167.complete_preparation_custody.v1",
        status="PASS_HISTORICAL_CUSTODY_ONLY", repository=str(reader.repository), lane=LANE,
        index_path=index_relative, index_sha256=expected_index_sha256, caller_supplied_index_anchor=True,
        self_authentication=False, seal_sha256=index["seal_sha256"], result_sha256=index["result_sha256"],
        manifest_sha256=index["manifest_sha256"], cleanup_sha256=index["cleanup_sha256"],
        native_wheel_sha256=native_sha, receipts=receipts, anchors=reader.anchors,
        evidence_pins=reader.anchors, codec_source_pins=codec_pins,
        cases=list(CASES), case_files=case_files, preparations=114, unique_request_objects=86,
        all_objects=all_counts["unique_objects"], IS_preparations=56,
        forward_preparations=56, continuous_preparations=2, is_equal_pairs=28,
        original_lineage=dict(lineage), fresh_preparations=4, reused_preparations=110,
        inventory=dict(requests=request_counts, all_objects=all_counts), typed_projections=projections,
        encoded_bytes_verified=reader.encoded_bytes, encoded_bytes_read=reader.encoded_read,
        metadata_file_bytes=reader.metadata_bytes,
        metadata_decompressed_bytes=reader.metadata_decoded, new_raw_request_decodes=0,
        raw_request_decodes=0, raw_body_decodes=0,
        raw_readback_authority="reuse-of-authenticated-prior-full-decode",
        fresh_raw_roundtrip=False, current_source_attested=False, runtime_admitted=False,
        financial_invocations=0, optimizer_proposals=0, full_study_admitted=False,
        orphan_policy="PRESERVED_NOT_COUNTED_AS_CASES", command_seconds=command_seconds,
        prior_command_seconds=index.get("prior_command_seconds")))
