"""Typed request and independent equation checks; no risk/account evaluator."""
from dataclasses import asdict
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path

from quantbt.contracts._shared import canonical_json
from quantbt.core.financial_transport import FinancialExecutionRequestV1

from ..campaign164_store import BlobStore
from ..cold164.oracles import linear_projection, short_option_projection, fee_reserve_counts
from .cases import PreparedCase


def all_cases():
    from .u04_u05 import cases as option_recovery
    from .u06 import cases as quota
    from .u07 import cases as working
    return option_recovery() + quota() + working()


def input_events(r):
    events = []
    for bundle in (r.carry_bundle, r.product_bundle):
        if bundle is not None:
            events.extend(bundle.events)
    orders = r.order_bundle
    if orders is not None:
        events.extend(orders.scheduled_commands + orders.opportunities + orders.definition_events)
        if orders.package_bundle is not None:
            events.extend(orders.package_bundle.risk_updates)
    return tuple(events)


def _equations(case):
    r, e = case.request, case.expected
    if case.tuple_id == "U04":
        cash = Fraction(r.opening_balances[0][2][0], 100)
        projection, cash_after = short_option_projection(cash=cash, mark="10", shocked_mark="30")
        assert projection.im == Fraction(e["projected_im"]) == 20
        assert projection.mm == Fraction(e["projected_mm"]) == 10
        assert projection.im_deficit == Fraction(e["im_deficit"])
        if e["admission"] == "ADMIT":
            assert cash_after * 100 == e["cash_counts"]
    elif case.tuple_id == "U05" and "nav" in e:
        position = e["position_lots"]
        mark = "15" if "late-mark" in case.key else "10"
        projection = linear_projection(cash="7", principal="2", position=position, entry="10", mark=mark,
            paid_fees=Fraction(e.get("paid_fee_counts", 0), 100), im_rate="0.5", mm_rate="0.4")
        assert projection.nav == Fraction(e["nav"])
        if "im" in e:
            assert projection.im == Fraction(e["im"]) and projection.mm == Fraction(e["mm"])
        if "im_deficit" in e:
            assert projection.im_deficit == Fraction(e["im_deficit"])
        if "reserve_counts" in e and position == -1:
            assert fee_reserve_counts(opening_cash=700, paid_fee=25, remaining_lots=1, per_lot_fee=25) == (
                e["cash_counts"], e["reserve_counts"])
    elif case.tuple_id == "U07" and "nav" in e:
        profile = r.risk_request.profiles[0]
        projection = linear_projection(cash="25", principal="0", position=e["position_lots"],
            entry="100", mark="100", paid_fees=Fraction(e.get("paid_fees_counts", 0), 100),
            im_rate=str(profile.margin.initial_rate), mm_rate=str(profile.margin.maintenance_rate))
        assert projection.nav == Fraction(e["nav"])
        assert projection.im == Fraction(e["im"]) and projection.mm == Fraction(e["mm"])
        assert e["available_counts"] + e["reserve_counts"] + e["paid_fees_counts"] == 2500


def validate_case(case):
    if type(case) is not PreparedCase:
        raise TypeError("exact immutable prepared case required")
    envelope = FinancialExecutionRequestV1(financial=case.request)
    envelope.validate_components()
    r = case.request
    if r.observation_plan is not None:
        r.observation_plan.validate_horizon(r.as_of)
    if r.retention != "audit" or r.admission != "model_proposal" or r.accounts != (0,):
        raise ValueError("fixed audit/model-proposal account scope required")
    ids, streams = set(), set()
    for event in input_events(r):
        if event.event_id in ids or (event.source_id, event.source_sequence) in streams:
            raise ValueError("duplicate event/source-sequence identity")
        ids.add(event.event_id);streams.add((event.source_id, event.source_sequence))
        received = event.received_at
        if (any(type(t) is not int for t in (event.economic_at, event.available_at, received))
                or not event.economic_at <= event.available_at <= received):
            raise ValueError("explicit causal source clocks required")
    _equations(case)
    return envelope


def seal_cases(output: Path, source_pins: dict, artifact: dict):
    """Create request custody only; this function contains no execution call."""
    cases = all_cases()
    if len(cases) != 34 or len({c.key for c in cases}) != len(cases):
        raise ValueError("fixed 34-case U04/U05/U06/U07 index required")
    source_digest = sha256(canonical_json(source_pins).encode()).hexdigest()
    store = BlobStore(output / "blobs", max_store_bytes=1024**2)
    rows = []
    for number, case in enumerate(cases, 1):
        envelope = validate_case(case)
        raw = canonical_json(envelope).encode()
        expected = case.expected_json.encode()
        refs = store.put_many({"request": (raw, "gzip"), "expected": (expected, "gzip")})
        if store.get(refs["request"]) != raw or store.get(refs["expected"]) != expected:
            raise ValueError("lossless request/expected readback differs")
        events = input_events(case.request)
        rows.append(dict(number=number, key=case.key, tuple_id=case.tuple_id,
            native_execution="NOT_RUN", expected_outcome=case.expected_outcome,
            request_ref=refs["request"], expected_ref=refs["expected"],
            request_sha256=sha256(raw).hexdigest(), expected_sha256=sha256(expected).hexdigest(),
            source_pins_sha256=source_digest, required_capabilities=list(envelope.handshake.required_capabilities),
            contract_refs=list(case.contract_refs), comparison=case.comparison,
            as_of=case.request.as_of, events=[dict(event_id=e.event_id, source_id=e.source_id,
                source_sequence=e.source_sequence, economic_at=e.economic_at,
                available_at=e.available_at, received_at=e.received_at) for e in events],
            route="fill_replay" if case.tuple_id == "U06" else "event_driven_orders",
            planned_financial_calls=1, future_events_retained=sum(e.available_at > case.request.as_of for e in events)))
    manifest = dict(schema="quantbt.q121164.prepared_native_cases.v1",
        status="SEALED_PURE_PREPARATION_NOT_NATIVE_QUALIFICATION", native_execution_authorized=False,
        source_pins_sha256=source_digest, source_pins=source_pins, artifact=artifact,
        builder="tools.q121_runtime.request164.preflight.all_cases", cases=rows,
        native_calls_planned_not_authorized=len(rows), native_calls_executed=0,
        serialization="CANONICAL_TYPED_ENVELOPE_NO_NEW_PUBLIC_JSON_DECODER",
        expected_provenance="LITERALS_AND_EXISTING_FRACTION_EQUATIONS_NOT_NATIVE_OUTPUT",
        comparison_source="tests/risk_q12107/support.py:number; native orders/risk/policy.rs:tolerance",
        future_execution="REBUILD_TYPED_VALIDATE_COMPONENTS_COMPARE_EXACT_BYTES_THEN_SEPARATE_NATIVE_GRANT")
    with (output / "case-manifest.json").open("x") as stream:
        json.dump(manifest, stream, sort_keys=True, indent=2, allow_nan=False);stream.write("\n")
    # Rebuild the typed inputs rather than pretending JSON has a new financial decoder.
    rebuilt = all_cases()
    for case, row in zip(rebuilt, rows, strict=True):
        envelope = validate_case(case)
        if (canonical_json(envelope).encode() != store.get(row["request_ref"])
                or case.expected_json.encode() != store.get(row["expected_ref"])):
            raise ValueError("rebuilt typed case differs from sealed bytes")
    return dict(status="PASS_TYPED_SCHEMA_COLD_ORACLES_AND_LOSSLESS_SEAL_ONLY", cases=len(rows),
        tuple_counts={t: sum(c.tuple_id == t for c in cases) for t in ("U04", "U05", "U06", "U07")},
        manifest_sha256=sha256((output / "case-manifest.json").read_bytes()).hexdigest(),
        request_blobs=len({r["request_ref"]["encoded_sha256"] for r in rows}),
        expected_blobs=len({r["expected_ref"]["encoded_sha256"] for r in rows}),
        encoded_blob_bytes=sum(p.stat().st_size for p in (output / "blobs").glob("*.blob")),
        native_calls_executed=0, native_calls_planned_not_authorized=len(rows),
        capabilities="REQUEST_REQUIREMENTS_ONLY_RUNTIME_HANDSHAKE_PENDING")
