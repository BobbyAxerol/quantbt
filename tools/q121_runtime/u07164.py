"""Versioned U07 input successor; contract checks only, never account execution."""
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path

from quantbt.contracts._shared import canonical_json
from quantbt.core.order_execution import OrderExecutionFee
from quantbt.core.order_execution_rules import OrderExecutionFeeSchedule, OrderExecutionFeeTier

from .campaign164_store import BlobStore, json_bytes, write_file
from .request164.preflight import input_events, validate_case
from .request164.u07 import cases as original_cases

ORIGINAL_MANIFEST = Path(
    ".maturin/q121-16-4/attempt-001/u04-u07-preparation-01/commands/seal-01/case-manifest.json")
ORIGINAL_SHA256 = "b5a7afc5acdb24d6726795cc2876542589b78cb97a0a4f49a55dd711ac8af6cd"
SCHEMA = "quantbt.q121164.u07_fee_baseline_successor.v1"


def baseline_schedule():
    fees = (OrderExecutionFee(currency=0, basis="native_per_lot", rate="1", minimum_count=0),)
    return OrderExecutionFeeSchedule(revision=1, effective_at=0, available_at=0,
        tiers=(OrderExecutionFeeTier(minimum_committed_count=0, maker_fees=fees, taker_fees=fees),))


def successor(original):
    if original.tuple_id != "U07":
        raise ValueError("U07-only fixture successor")
    bundle = original.request.order_bundle
    if len(bundle.fee_profiles) != 1:
        raise ValueError("one explicit fee profile required")
    profile, = bundle.fee_profiles
    if (len(profile.schedules) != 1 or profile.schedules[0].revision != 2
            or profile.schedules[0].effective_at != 6):
        raise ValueError("unchanged original revision2 required")
    profile = replace(profile, schedules=(baseline_schedule(), *profile.schedules))
    return replace(original, request=replace(original.request,
        order_bundle=replace(bundle, fee_profiles=(profile,))))


def fee_schedule_at(profile, frontier):
    """Bounded integer-clock availability check, not fee or risk evaluation."""
    for schedule in reversed(profile.schedules):
        if schedule.effective_at <= frontier and schedule.available_at <= frontier:
            return schedule
    raise ValueError("no currently available effective fee schedule")


def fee_coverage(case):
    bundle, end = case.request.order_bundle, case.request.as_of
    profile, = bundle.fee_profiles
    times = {bundle.started_at, end}
    times.update(e.available_at for e in input_events(case.request) if e.available_at <= end)
    times.update(p.starts_at for p in bundle.package_bundle.plans if p.starts_at <= end)
    return [dict(frontier=t, revision=fee_schedule_at(profile, t).revision) for t in sorted(times)]


def validate_successor(original, candidate):
    # Exact object equality prevents this fixture repair from changing any other law.
    if candidate != successor(original):
        raise ValueError("only explicit revision1 fee baseline may differ")
    envelope = validate_case(candidate)
    coverage = fee_coverage(candidate)
    if any(row["revision"] != (2 if row["frontier"] >= max(6,
            original.request.order_bundle.fee_profiles[0].schedules[0].available_at) else 1)
            for row in coverage):
        raise ValueError("effective/available revision boundary differs")
    return envelope, coverage


def cases():
    return tuple(successor(c) for c in original_cases())


def seal(output, root, source_pins):
    """Reference historical expectations without copying or rewriting their blobs."""
    original_path = root / ORIGINAL_MANIFEST
    if sha256(original_path.read_bytes()).hexdigest() != ORIGINAL_SHA256:
        raise ValueError("original manifest hash differs")
    original_manifest = json.loads(original_path.read_text())
    old_store = BlobStore(original_path.parent / "blobs")
    originals = original_cases()
    original_rows = [r for r in original_manifest["cases"] if r["tuple_id"] == "U07"]
    if len(originals) != 13 or [c.key for c in originals] != [r["key"] for r in original_rows]:
        raise ValueError("fixed thirteen-case U07 roster required")
    # Create-only output ownership: a prior successful or failed seal cannot be overwritten.
    output.mkdir(exist_ok=False)
    store = BlobStore(output / "blobs", max_store_bytes=1024**2)
    rows = []
    for original, candidate, old in zip(originals, cases(), original_rows, strict=True):
        original_raw = canonical_json(validate_case(original)).encode()
        expected = original.expected_json.encode()
        if (original_raw != old_store.get(old["request_ref"])
                or expected != old_store.get(old["expected_ref"])
                or sha256(original_raw).hexdigest() != old["request_sha256"]
                or sha256(expected).hexdigest() != old["expected_sha256"]):
            raise ValueError("historical typed request or literal expectations differ")
        envelope, coverage = validate_successor(original, candidate)
        raw = canonical_json(envelope).encode()
        ref = store.put(raw)
        if store.get(ref) != raw:
            raise ValueError("successor request lossless readback differs")
        rows.append(dict(key=candidate.key, tuple_id="U07", original_number=old["number"],
            original_request_sha256=old["request_sha256"], request_ref=ref,
            request_sha256=sha256(raw).hexdigest(), expected_ref=old["expected_ref"],
            expected_sha256=old["expected_sha256"], expected_store=str(ORIGINAL_MANIFEST.parent / "blobs"),
            expected_outcome=candidate.expected_outcome, comparison=candidate.comparison,
            contract_refs=list(candidate.contract_refs), as_of=candidate.request.as_of,
            fee_coverage=coverage, required_capabilities=list(envelope.handshake.required_capabilities),
            native_execution="NOT_RUN", native_execution_authorized=False))
    manifest = dict(schema=SCHEMA, status="SEALED_PURE_INPUT_ONLY_NOT_NATIVE_QUALIFIED",
        predecessor_manifest=str(ORIGINAL_MANIFEST), predecessor_sha256=ORIGINAL_SHA256,
        source_pins_sha256=sha256(canonical_json(source_pins).encode()).hexdigest(),
        source_pins=source_pins, change="PREPEND_EXPLICIT_REVISION1_FEE1_EFFECTIVE0_AVAILABLE0_ONLY",
        expected_provenance="UNCHANGED_HISTORICAL_LITERAL_AND_FRACTION_EQUATIONS",
        native_execution_authorized=False, native_calls_executed=0,
        staging_authorized=False, native_builds_authorized=False, cases=rows)
    for original, candidate, row in zip(originals, cases(), rows, strict=True):
        envelope, _ = validate_successor(original, candidate)
        if canonical_json(envelope).encode() != store.get(row["request_ref"]):
            raise ValueError("rebuilt successor differs from sealed bytes")
    write_file(output, "case-manifest.json", json_bytes(manifest))
    return dict(status=manifest["status"], cases=len(rows),
        manifest_sha256=sha256((output / "case-manifest.json").read_bytes()).hexdigest(),
        native_calls_executed=0, expected_blobs_copied=0,
        encoded_blob_bytes=sum(p.stat().st_size for p in (output / "blobs").glob("*.blob")))
