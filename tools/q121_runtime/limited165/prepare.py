"""Bounded source read and create-only typed request custody, not execution."""
import hashlib
import json

from ..campaign164_store import BlobStore, json_bytes, write_file
from .adapter import lower
from .request import controls, typed
from .source import bootstrap, read_window


def execute(root, output):
    from quantbt.contracts._shared import canonical_json
    doc = root / "docs/upgrades/q121-16-5"
    data = json.loads((doc / "limited_pilot_data_manifest.json").read_bytes())
    tasks = json.loads((doc / "limited_pilot_task_manifest.json").read_bytes())
    store = BlobStore(output / "blobs", max_store_bytes=12 * 1024**2)
    summaries, expanded = [], {"expanded_bytes": 0}
    for desc in controls(tasks):
        summaries.append(seal(store, output, desc, typed(desc, control=True), canonical_json))
    for window in data["windows"]:
        # Exactly one decode per source. Reuse immutable rows across three scenarios.
        rows = read_window(root, window, expanded)
        reference = bootstrap(root, window)
        for case in (c for c in tasks["source_model_cases"] if c["window_id"] == window["window_id"]):
            desc = lower(window, rows, case, bootstrap=reference)
            if desc["execution_readiness"].startswith("HELD_"):
                ref = store.put(json_bytes(desc))
                held = dict(case_id=desc["case_id"], native_execution="NOT_RUN",
                            status=desc["execution_readiness"], lowering_ref=ref,
                            final_source_status=desc["final_source_status"],
                            registered_slots=len(desc["slots"]),
                            prepared_slots=sum(s["disposition"] == "COMMAND_PREPARED_NOT_RUN" for s in desc["slots"]),
                            blocked_slots=[dict(slot=s["slot"], reason=s.get("reason")) for s in desc["slots"]
                                           if s["disposition"] == "BLOCKED"],
                            valuation_invalidation_hold_count=len(desc["valuation_invalidation_holds"]))
                write_file(output, desc["case_id"] + ".json", json_bytes(held))
                summaries.append(held)
            else:
                summaries.append(seal(store, output, desc, typed(desc), canonical_json))
        del rows
    if len(summaries) != 8:
        raise ValueError("EXACT_EIGHT_CASE_CUSTODY_REQUIRED")
    result = dict(status="PURE_REQUEST_CUSTODY_COMPLETE_NOT_NATIVE_QUALIFICATION", cases=summaries,
        typed_request_count=sum("request_sha256" in row for row in summaries),
        held_without_request=sum("request_sha256" not in row for row in summaries),
        native_execution_authorized=False, native_calls=0, raw_archive_decode_bytes=0,
        normalized_expanded_bytes=expanded["expanded_bytes"],
        cumulative_decompression_bytes=1_765_380_253 + expanded["expanded_bytes"],
        public_trade_decode_bytes=0, strict_source_admissions="0/6_UNCHANGED")
    if result["cumulative_decompression_bytes"] > 2 * 1024**3:
        raise ValueError("CUMULATIVE_DECOMPRESSION_BUDGET")
    write_file(output, "request-manifest.json", json_bytes(result))
    return result


def seal(store, output, descriptor, envelope, canonical_json):
    raw = canonical_json(envelope).encode()
    lowered = json_bytes(descriptor)
    refs = store.put_many({"request": (raw, "gzip"), "lowering": (lowered, "gzip")})
    if store.get(refs["request"]) != raw or store.get(refs["lowering"]) != lowered:
        raise ValueError("REQUEST_LOSSLESS_READBACK")
    # This verifies reconstruction without interpreting JSON as a public decoder.
    second = typed(descriptor, control=descriptor["case_id"].startswith("K"))
    if canonical_json(second).encode() != raw:
        raise ValueError("REBUILT_TYPED_REQUEST_IDENTITY")
    slots = descriptor["slots"]
    row = dict(case_id=descriptor["case_id"], native_execution="NOT_RUN", refs=refs,
        request_sha256=hashlib.sha256(raw).hexdigest(),
        liquidity_events=len(descriptor["liquidity"]), fx_events=len(descriptor["fx"]),
        commands_prepared=sum(s["disposition"] == "COMMAND_PREPARED_NOT_RUN" for s in slots),
        blocked_slots=[dict(slot=s["slot"], reason=s.get("reason")) for s in slots
                       if s["disposition"] == "BLOCKED"],
        final_source_status=descriptor.get("final_source_status", "SYNTHETIC_CONTROL"),
        execution_readiness=descriptor.get("execution_readiness", "AWAITING_NATIVE_ADMISSION"),
        terminal_valuation=descriptor.get("terminal_valuation"),
        valuation_invalidation_hold_count=len(descriptor.get("valuation_invalidation_holds", ())),
        required_capabilities=list(envelope.handshake.required_capabilities))
    write_file(output, descriptor["case_id"] + ".json", json_bytes(row))
    return row
