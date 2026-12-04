"""Lossless one-account archive conversion using retained facts, never finance."""
import time

from . import campaign164_store as store
from . import carry167_packed_archive as packed
from . import carry167_score_supplement as codec
from . import carry167_study_archive as archive
from .carry167_transcode import footprint


def convert(case, target):
    case, target = store.absolute(case), store.absolute(target)
    source = case / "archive"
    archive._need(source != target and not target.is_relative_to(source) and not source.is_relative_to(target),
        "distinct nonnested retained source and target required")
    result = store.json_object(store.read_file(case, "result.json", archive.HEADER))
    archive._need(result["status"] == "PASS_ONE_NEW_LIVE_WRITER_CONTROL" and result["native_invocations"] == 1,
        "one qualified original retained live account required")
    intent = store.json_object(store.read_file(source, "intent.json", archive.HEADER))
    limits = archive.Limits(**intent["limits"])
    phases, started = {}, time.monotonic()
    original = archive.read_records(source, manifest_sha256=result["archive"]["manifest_sha256"], limits=limits)
    phases["source_read_seconds"] = time.monotonic() - started
    packets = [r["payload"] for r in original if r["kind"] == "native_packet"]
    archive._need(len(packets) == 1 and packets[0]["account"] == 0, "exact one-account original roster required")
    packet_ref = packets[0]
    packet = packed.read_output(packet_ref["path"], manifest_sha256=packet_ref["manifest_sha256"])
    archive._need(packet.manifest["provenance"]["kind"] == "actual_native", "actual original native provenance required")
    binding = original[0]["decoded"]
    started = time.monotonic()
    writer = archive.StudyArchive(target, binding=binding, limits=limits, supplement_encoding="native_refs_v1")
    for row in original[1:]:
        kind, data, value = row["kind"], row["payload"], row["decoded"]
        if kind == "request": writer.register_request(value, request_identity=data["request_identity"])
        elif kind == "account_intent":
            number = writer.begin_account(request=data["request"], binding=value, native_binding=packet.manifest["binding"])
            archive._need(number == data["account"], "original account ordinal differs")
        elif kind == "native_packet": writer.attach_native(data["account"], data["path"], manifest_sha256=data["manifest_sha256"])
        elif kind == "supplement": writer.supplement(data["account"], value)
        elif kind == "table_chunk": writer.append_chunk(archive.restore_chunk(value))
        elif kind == "source_chunk_roster": manifest = writer.finalize(expected_chunks=value)
        else: raise ValueError("unexpected original retained record: " + kind)
    phases["reference_archive_write_seconds"] = time.monotonic() - started
    started = time.monotonic()
    restored = archive.read_records(target, manifest_sha256=manifest["manifest_sha256"], limits=limits)
    phases["reference_archive_read_seconds"] = time.monotonic() - started
    started = time.monotonic()
    comparison = []
    archive._need(len(original) == len(restored), "retained journal roster differs")
    for before, after in zip(original, restored):
        left, right = codec.encode(before["decoded"]), codec.encode(after["decoded"])
        comparison.append(dict(ordinal=before["ordinal"], kind=before["kind"], restored_kind=after["kind"],
            original_declared_sha256=store.digest(left), restored_declared_sha256=store.digest(right), equal=left == right))
    phases["whole_declared_comparison_seconds"] = time.monotonic() - started
    old_supp = next(r["payload"]["object"] for r in original if r["kind"] == "supplement")
    new_supp = next(r["payload"]["object"] for r in restored if r["kind"] == "supplement")
    source_storage, target_storage = footprint(source), footprint(target)
    dependency_storage = footprint(packet_ref["path"])
    measured = dict(schema="quantbt.q121167.native_reference_cold_result.v1",
        status="PASS_COMPLETE_RETAINED_ARCHIVE_ROUNDTRIP" if all(r["equal"] and r["kind"] == r["restored_kind"] for r in comparison)
            else "FAIL_RETAINED_ARCHIVE_ROUNDTRIP", source=str(source), target=str(target),
        original_archive_manifest_sha256=result["archive"]["manifest_sha256"],
        reference_archive_manifest_sha256=manifest["manifest_sha256"],
        original_native_manifest_sha256=packet_ref["manifest_sha256"], original_account=0,
        source_storage=source_storage, reference_archive_storage=target_storage,
        common_original_native_dependency_storage=dependency_storage,
        original_complete_representation_allocated_bytes=source_storage["allocated_bytes"],
        reference_complete_representation_allocated_bytes=target_storage["allocated_bytes"] + dependency_storage["allocated_bytes"],
        original_supplement_raw_bytes=old_supp["raw_bytes"], reference_supplement_raw_bytes=new_supp["raw_bytes"],
        original_supplement_encoded_debit_bytes=sum(r["encoded_bytes"] for r in old_supp["parts"]),
        reference_supplement_encoded_debit_bytes=sum(r["encoded_bytes"] for r in new_supp["parts"]),
        comparisons=comparison, phases=phases, immutable_field_bit_comparison="CANONICAL_DECLARED_BYTES_EQUAL",
        reclaimed_bytes=0, new_native_accounts=0, new_optimizer_proposals=0,
        full_study_admitted=False, speedup_claim=False)
    store.write_file(target.parent, target.name + "-comparison.json", store.json_bytes(measured))
    archive._need(len(store.json_bytes(measured)) <= archive.HEADER, "complete cold report overflow retained")
    archive._need(measured["status"] == "PASS_COMPLETE_RETAINED_ARCHIVE_ROUNDTRIP", "complete cold tree mismatch")
    return measured
