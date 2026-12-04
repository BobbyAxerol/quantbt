"""Closed-source read-only proof and receipt publication, never financial work."""
import json
import os
import sys
import time

from . import qualify as q
from . import carry167_requalification_lane as lane
from . import campaign164_store as store


def _json(path, maximum=4 * 1024**2):
    return store.json_object(store.read_file(path.parent, path.name, maximum))


def _save(path, value):
    q.save(path, value)
    if path.stat().st_size > 4 * 1024**2:
        raise ValueError("complete qualification output overflow retained")


def cold(context, sealed):
    from .carry167_complete_preparation import verify_complete_preparation
    from .carry167_preparation_dependencies import verify_preparation_dependencies
    custody = verify_complete_preparation(context.root, index_path=context.root / lane.INDEX,
        expected_index_sha256=lane.INDEX_SHA)
    original = _json(context.root / ".maturin/q121-16-7/attempt-001/carry-full-preparation-04/seal.json")
    preimages = _json(context.lane / "preimages.json")
    dependencies = verify_preparation_dependencies(context.root, historical_seal=original,
        reviewed_source=preimages["reviewed_source"], current_source_pins=sealed["preparation_source_pins"],
        runtime_preimage=preimages["runtime"].encode("utf-8"),
        grant_test_preimage=preimages["grant_test"].encode("utf-8"),
        output_preimage=preimages["output"].encode("utf-8"))
    expected = dict(preparations=114, unique_request_objects=86, is_equal_pairs=28, raw_request_decodes=0)
    if (any(type(custody.get(k)) is not int or custody[k] != v for k, v in expected.items())
            or custody.get("original_lineage") != dict(preparation_02=17, preparation_03=93, current=4)):
        raise ValueError("complete authenticated original custody census required")
    index = _json(context.root / lane.INDEX)
    result = dict(status="PASS_CURRENT_COMPLETE_PREPARATION_COLD_PROOF", **expected,
        new_preparations=0, financial_invocations=0, optimizer_proposals=0,
        original_lineage=custody["original_lineage"], custody=custody, dependencies=dependencies,
        current_source_pins=sealed["preparation_source_pins"],
        historical_seal_sha256=index["seal_sha256"], historical_result_sha256=index["result_sha256"],
        dependency_status=dependencies["status"],
        decode_authority="AUTHENTICATED_PRIOR_COMPLETE_DECODE_WITH_IDENTICAL_ENCODED_BYTES")
    _save(context.lane / "commands/cold/result.json", result)


def publish(context, sealed):
    from .carry167_requalification_receipt import SCHEMA, STATUS
    cold_result = context.lane / "commands/cold/result.json"
    value = _json(cold_result)
    if value["status"] != "PASS_CURRENT_COMPLETE_PREPARATION_COLD_PROOF":
        raise ValueError("complete cold proof required before current publication")
    pins, producers = dict(value["custody"]["evidence_pins"]), {}
    paths = [context.lane / "seal.json", cold_result]
    for name in ("pure", "architecture", "cold"):
        folder = context.lane / "commands" / name
        receipt, custody = _json(folder / "receipt.json"), _json(folder / "custody.json")
        if (receipt["status"] != "PASS" or receipt["source_unchanged"] is not True or custody["status"] != "PASS"
                or custody["controller_receipt_sha256"] != q.digest(folder / "receipt.json")):
            raise ValueError("qualified complete producer command and custody required")
        producers[name] = str((folder / "receipt.json").relative_to(context.root))
        paths += [folder / name for name in ("receipt.json", "custody.json", "command.log")]
        if (folder / "boundary.json").exists(): paths.append(folder / "boundary.json")
    for path in paths: pins[str(path.relative_to(context.root))] = q.digest(path)
    keys = ("preparations", "unique_request_objects", "is_equal_pairs", "raw_request_decodes",
        "new_preparations", "financial_invocations", "optimizer_proposals", "original_lineage",
        "current_source_pins", "historical_seal_sha256", "historical_result_sha256",
        "dependency_status", "decode_authority")
    result = dict(schema=SCHEMA, status=STATUS, **{key:value[key] for key in keys},
        evidence_pins=pins, producer_commands=producers,
        producer_seal=str((context.lane / "seal.json").relative_to(context.root)),
        cold_result=str(cold_result.relative_to(context.root)), whole_study_qualified=False)
    _save(context.lane / "commands/publish/requalification.json", result)


def check(context, sealed):
    from .carry167_requalification_receipt import validate_current_preparation
    path = context.lane / "commands/publish/requalification.json"
    reference = dict(path=str(path.relative_to(context.root)), sha256=q.digest(path),
        publisher_receipt_sha256=q.digest(path.with_name("receipt.json")),
        publisher_custody_sha256=q.digest(path.with_name("custody.json")))
    index = _json(context.root / lane.INDEX)
    value = validate_current_preparation(context.root, reference,
        current_source_pins=sealed["preparation_source_pins"], historical_seal_sha256=index["seal_sha256"],
        historical_result_sha256=index["result_sha256"])
    _save(context.lane / "commands/check/result.json", dict(status="PASS_CURRENT_RECEIPT_CONSUMER_NOT_RUNTIME_GRANT",
        reference=reference, preparations=value["preparations"], financial_invocations=0))


def worker(context, name):
    sealed = lane.controller.verify(context)
    out = context.lane / "commands" / name
    entry, owner = _json(out / "entry.json"), _json(context.root / ".maturin/q121-runtime-owner.lock")
    if (name not in {"pure", "cold", "publish", "check"} or (out / "receipt.json").exists()
            or time.time() >= lane.DEADLINE or entry["command"] != context.command(name)
            or entry["python_financial_calls_authorized"] != 0
            or owner != dict(pid=os.getppid(), phase="Q121-controller-native", command=context.command(name))):
        raise ValueError("live sealed zero-account qualification worker required")
    if name == "pure":
        from .lineage167_source import worker as source_worker
        return source_worker(context, name)
    from .joint166_full_inputs import isolated_packages
    from .packet_a_source import NoNative, no_runtime_io, IO_DENIALS
    from .carry167_live_capture_lane import CaptureSourceBoundary
    isolated_packages(context.root)
    native, execution = NoNative(), CaptureSourceBoundary()
    sys.meta_path[:0] = [native, execution]
    try:
        import numpy
        sys.addaudithook(no_runtime_io)
        {"cold":cold, "publish":publish, "check":check}[name](context, sealed)
        return 0
    finally:
        execution.verify_loaded()
        q.save(out / "boundary.json", dict(native=native.denied, execution=execution.denied,
            io=IO_DENIALS, financial_invocations=0, raw_request_execution=0))
        if native.denied or execution.denied or IO_DENIALS:
            raise ValueError("complete-preparation read-only boundary violated")
