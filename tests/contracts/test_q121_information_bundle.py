"""Pure synthetic CAU-06/07 mapping controls; execution belongs to the owner.

These tests do not exercise native execution, accounts, fits, or venue data.
"""

from dataclasses import replace
from decimal import Decimal
from hashlib import sha256
import json

import pytest

from quantbt.contracts._shared import ContractError
from quantbt.contracts.bundle import MiniDataRowV1, QualifiedMiniBundle
from quantbt.contracts.data import (
    DataCapabilityManifestV1,
    DataCapabilityRequestV1,
    DataIntervalV1,
    DataLayerV1,
    DataRequirementV1,
    OpeningStateV1,
)
from quantbt.contracts.information import InformationKeyV1, InformationViewV1


EVENT, KNOWN, AVAILABLE, RECEIVED, END = 100, 110, 120, 130, 200
MAX_AGE = END - EVENT - 1
DATASET = "synthetic-information-source"


def _encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")


def _scalar_documents(
    kind="funding_rate", *, role=None, value="0.001", available_ns=AVAILABLE,
    received_ns=RECEIVED, clock_role="strategy_information",
    allow_negative_borrow_rate=False,
):
    unit, default_role, basis = {
        "funding_rate": ("decimal_rate", "estimate", "PER_EVENT_DECIMAL"),
        "fx": ("report_per_quote", "conversion", None),
        "borrow_rate": ("decimal_rate", "borrow_rate", "PER_DAY_DECIMAL"),
        "borrow_capacity": ("base_qty", "borrow_capacity", None),
        "risk_profile": ("quote_qty", "synthetic_limit", None),
        "fee": ("decimal_rate", "taker_fee_rate", "PER_FILL_NOTIONAL_DECIMAL"),
        "funding_settlement": ("decimal_rate", "final", "PER_EVENT_DECIMAL"),
    }[kind]
    role = default_role if role is None else role
    start = EVENT if clock_role == "financial_assessment" else max(EVENT, KNOWN, available_ns)
    span = DataIntervalV1(start, END)
    metadata = dict(
        clock_role=clock_role, profile_id="synthetic-profile-v1", rate_basis=basis,
        allow_negative_borrow_rate=allow_negative_borrow_rate,
    )
    layer = DataLayerV1(
        "opaque-instrument", kind, unit, role, (span,), 1, MAX_AGE,
        "synthetic", "point", **metadata,
    )
    need = DataRequirementV1(
        "opaque-instrument", kind, unit, role, MAX_AGE, "point",
        allowed_observations=("synthetic",), **metadata,
    )
    request = DataCapabilityRequestV1(span, (need,), "START_FLAT_BY_DESIGN")
    manifest = DataCapabilityManifestV1(
        DATASET, (layer,), OpeningStateV1("START_FLAT_BY_DESIGN"), "0" * 64, 1,
    )
    payload = {"value": value}
    if basis is not None:
        payload["rate_basis"] = basis
    row = dict(
        record_id=f"{kind}-{role}-0", instrument_id=layer.instrument_id,
        kind=kind, unit=unit, role=role, event_ns=EVENT,
        effective_from_ns=EVENT, effective_to_ns=END, known_ns=KNOWN,
        available_ns=available_ns, received_ns=received_ns,
        observation="synthetic", representation="point", clock_role=clock_role,
        profile_id=layer.profile_id, payload=payload,
    )
    rows = dict(schema="quantbt.mini_data_rows.v1", dataset_id=DATASET, rows=[row])
    return manifest.to_dict(), rows, request


def _bundle(manifest, rows, request):
    row_bytes = _encode(rows)
    manifest = dict(manifest, rows_sha256=sha256(row_bytes).hexdigest())
    return QualifiedMiniBundle(_encode(manifest), row_bytes, request)


def _key(bundle, record_id=None, **changes):
    row = next(row for row in bundle.rows if record_id is None or row.record_id == record_id)
    layer = next(layer for layer in bundle.manifest.layers
                 if (layer.instrument_id, layer.kind, layer.role) == row.key)
    key = InformationKeyV1(
        instrument_id=row.instrument_id, kind=row.kind, component="value",
        role=row.role, unit=row.unit, source_id=bundle.manifest.dataset_id,
        basis_ref=layer.rate_basis if layer.rate_basis is not None else layer.profile_id,
        max_staleness_ns=layer.max_staleness_ns, clock_role=row.clock_role,
        allow_negative_borrow_rate=layer.allow_negative_borrow_rate,
    )
    return replace(key, **changes)


def _at(view, key, when, actor="client"):
    return view.as_of(key, actor=actor, effective_at_ns=when, knowledge_at_ns=when)


@pytest.mark.parametrize("kind,value", (
    ("funding_rate", "0.000000000000000000123456789012345678"),
    ("funding_rate", "-0.001"), ("funding_rate", "0"),
    ("fx", "1.250000000000000001"),
    ("borrow_rate", "0.001"), ("borrow_rate", "0"),
    ("borrow_capacity", "0"),
))
def test_supported_scalar_mapping_preserves_exact_value_clocks_and_provenance(kind, value):
    bundle = _bundle(*_scalar_documents(kind, value=value))
    row = bundle.rows[0]
    key = _key(bundle)
    view = bundle.information_view(((row.record_id, key),))
    assert type(view) is InformationViewV1
    assert view.keys == (key,)
    assert view.source_binding == bundle.fingerprint
    assert len(view.revisions) == 1
    revision = view.revisions[0]
    assert revision.key == key
    assert revision.observation_id == revision.revision_id == row.record_id
    assert revision.revision == 0 and revision.supersedes is None
    assert revision.value.as_tuple() == Decimal(value).as_tuple()
    assert (revision.economic_ns, revision.effective_from_ns, revision.effective_to_ns) == (EVENT, EVENT, END)
    assert (revision.known_ns, revision.available_ns, revision.received_ns) == (KNOWN, AVAILABLE, RECEIVED)
    assert revision.observation == "synthetic"
    assert revision.fit_cutoff_ns is revision.fit_ready_ns is revision.activation_ns is None
    selected = _at(view, key, RECEIVED)
    assert selected.status == "VALID" and selected.selected == revision
    assert selected.value == Decimal(value)
    assert _at(view, key, END).status == "MISSING"


@pytest.mark.parametrize("received_ns", (None, RECEIVED))
def test_mapping_never_infers_client_receipt_from_availability(received_ns):
    bundle = _bundle(*_scalar_documents(received_ns=received_ns))
    key = _key(bundle)
    view = bundle.information_view(((bundle.rows[0].record_id, key),))
    for actor in ("client", "exchange_native"):
        before = _at(view, key, AVAILABLE - 1, actor)
        assert before.status == "MISSING" and before.selected is None and before.value is None
    assert _at(view, key, AVAILABLE, "exchange_native").status == "VALID"
    before_receipt = _at(view, key, RECEIVED - 1)
    assert before_receipt.status == "MISSING"
    assert before_receipt.selected is None and before_receipt.value is None
    at_receipt = _at(view, key, RECEIVED)
    assert at_receipt.status == ("MISSING" if received_ns is None else "VALID")
    assert view.revisions[0].received_ns == received_ns
    if received_ns is None:
        assert _at(view, key, END - 1).selected is None


def test_funding_estimate_and_final_remain_separate_mapping_roles():
    manifest, rows, request = _scalar_documents(role="estimate", value="0.001")
    final_manifest, final_rows, final_request = _scalar_documents(
        role="final", value="0.002", received_ns=150,
    )
    manifest["layers"].extend(final_manifest["layers"])
    manifest["row_count"] = 2
    rows["rows"].extend(final_rows["rows"])
    request = replace(request, requirements=request.requirements + final_request.requirements)
    bundle = _bundle(manifest, rows, request)
    estimate, final = (_key(bundle, row.record_id) for row in bundle.rows)
    view = bundle.information_view(tuple((row.record_id, key) for row, key in zip(bundle.rows, (estimate, final))))
    assert _at(view, estimate, RECEIVED).value == Decimal("0.001")
    assert _at(view, final, RECEIVED).status == "MISSING"
    assert _at(view, final, 150).value == Decimal("0.002")
    assert _at(view, estimate, 150).value == Decimal("0.001")
    for row, other_role in ((bundle.rows[0], "final"), (bundle.rows[1], "estimate")):
        wrong_key = replace(_key(bundle, row.record_id), role=other_role)
        with pytest.raises(ContractError, match="INFORMATION_IDENTITY_MISMATCH"):
            bundle.information_view(((row.record_id, wrong_key),))


@pytest.mark.parametrize("field,value", (
    ("instrument_id", "different-instrument"), ("kind", "greek"),
    ("role", "final"), ("unit", "percent"),
    ("source_id", "different-source"), ("clock_role", "financial_assessment"),
))
def test_mapping_rejects_identity_relabeling(field, value):
    bundle = _bundle(*_scalar_documents())
    key = _key(bundle, **{field: value})
    with pytest.raises(ContractError, match="INFORMATION_IDENTITY_MISMATCH"):
        bundle.information_view(((bundle.rows[0].record_id, key),))


@pytest.mark.parametrize("kind", ("funding_rate", "borrow_rate", "fx", "borrow_capacity"))
def test_mapping_rejects_rate_basis_or_profile_substitution(kind):
    bundle = _bundle(*_scalar_documents(kind))
    layer = bundle.manifest.layers[0]
    replacement = layer.profile_id if layer.rate_basis is not None else "different-profile"
    key = _key(bundle, basis_ref=replacement)
    with pytest.raises(ContractError, match="INFORMATION_POLICY_MISMATCH"):
        bundle.information_view(((bundle.rows[0].record_id, key),))


def test_mapping_requires_an_explicit_source_basis_or_profile():
    manifest, rows, request = _scalar_documents("fx", value="1.25")
    manifest["layers"][0]["profile_id"] = None
    rows["rows"][0]["profile_id"] = None
    request = replace(request, requirements=(replace(request.requirements[0], profile_id=None),))
    bundle = _bundle(manifest, rows, request)
    row = bundle.rows[0]
    key = InformationKeyV1(
        row.instrument_id, row.kind, "value", row.role, row.unit,
        DATASET, "invented-basis", MAX_AGE,
    )
    with pytest.raises(ContractError, match="INFORMATION_POLICY_MISMATCH"):
        bundle.information_view(((row.record_id, key),))


@pytest.mark.parametrize("component", ("value", "caller-component", "delta"))
def test_mapping_preserves_caller_explicit_component_without_inference(component):
    bundle = _bundle(*_scalar_documents())
    key = _key(bundle, component=component)
    view = bundle.information_view(((bundle.rows[0].record_id, key),))
    assert view.keys == (key,)
    selected = _at(view, key, RECEIVED)
    assert selected.status == "VALID" and selected.key.component == component
    assert selected.value == Decimal("0.001")


def test_mapping_allows_stricter_age_but_never_relaxes_source_age():
    bundle = _bundle(*_scalar_documents())
    key = _key(bundle, max_staleness_ns=40)
    view = bundle.information_view(((bundle.rows[0].record_id, key),))
    assert _at(view, key, EVENT + 40).status == "VALID"
    stale = _at(view, key, EVENT + 41)
    assert stale.status == "STALE" and stale.value is None
    assert stale.selected == view.revisions[0]
    with pytest.raises(ContractError, match="INFORMATION_POLICY_MISMATCH"):
        bundle.information_view(((bundle.rows[0].record_id, replace(key, max_staleness_ns=MAX_AGE + 1)),))


@pytest.mark.parametrize("source_consent,key_consent", ((False, True), (True, False)))
def test_negative_borrow_consent_must_match_even_for_positive_values(source_consent, key_consent):
    bundle = _bundle(*_scalar_documents("borrow_rate", allow_negative_borrow_rate=source_consent))
    key = _key(bundle, allow_negative_borrow_rate=key_consent)
    with pytest.raises(ContractError, match="INFORMATION_POLICY_MISMATCH"):
        bundle.information_view(((bundle.rows[0].record_id, key),))


def test_explicit_negative_borrow_mapping_preserves_signed_rate_without_conversion():
    bundle = _bundle(*_scalar_documents(
        "borrow_rate", value="-0.001", allow_negative_borrow_rate=True,
    ))
    key = _key(bundle)
    view = bundle.information_view(((bundle.rows[0].record_id, key),))
    assert key.basis_ref == "PER_DAY_DECIMAL" and key.allow_negative_borrow_rate is True
    assert _at(view, key, RECEIVED).value == Decimal("-0.001")
    with pytest.raises(ContractError, match="NEGATIVE_BORROW_RATE"):
        _bundle(*_scalar_documents("borrow_rate", value="-0.001"))


def test_assessment_mapping_cannot_be_promoted_to_strategy_information():
    bundle = _bundle(*_scalar_documents(role="final", clock_role="financial_assessment"))
    key = _key(bundle)
    view = bundle.information_view(((bundle.rows[0].record_id, key),))
    for actor in ("client", "exchange_native"):
        selection = _at(view, key, RECEIVED, actor)
        assert selection.status == "NOT_AUTHORIZED"
        assert selection.selected is None and selection.value is None
    with pytest.raises(ContractError, match="INFORMATION_IDENTITY_MISMATCH"):
        bundle.information_view(((bundle.rows[0].record_id, replace(key, clock_role="strategy_information")),))


def test_assessment_without_availability_cannot_be_mapped_as_information():
    bundle = _bundle(*_scalar_documents(
        role="final", clock_role="financial_assessment", available_ns=None,
    ))
    with pytest.raises(ContractError, match="UNSUPPORTED_INFORMATION_MAPPING"):
        bundle.information_view(((bundle.rows[0].record_id, _key(bundle)),))


@pytest.mark.parametrize("information_kind", ("greek", "haircut", "ratio"))
def test_risk_profile_scalar_cannot_disguise_new_typed_information(information_kind):
    bundle = _bundle(*_scalar_documents("risk_profile", value="0.5"))
    key = InformationKeyV1(
        "opaque-instrument", information_kind, "delta", "synthetic_limit", "quote_qty",
        DATASET, "synthetic-profile-v1", MAX_AGE,
    )
    with pytest.raises(ContractError, match="UNSUPPORTED_INFORMATION_MAPPING"):
        bundle.information_view(((bundle.rows[0].record_id, key),))


@pytest.mark.parametrize("kind", ("fee", "funding_settlement"))
def test_other_existing_scalar_kinds_are_not_information_mapping_aliases(kind):
    bundle = _bundle(*_scalar_documents(kind))
    row = bundle.rows[0]
    layer = bundle.manifest.layers[0]
    key = InformationKeyV1(
        row.instrument_id, "funding_rate", "value", "final", row.unit,
        DATASET, layer.rate_basis, MAX_AGE,
    )
    with pytest.raises(ContractError, match="UNSUPPORTED_INFORMATION_MAPPING"):
        bundle.information_view(((row.record_id, key),))


@pytest.mark.parametrize("kind", ("greek", "haircut", "ratio"))
def test_information_extension_does_not_relax_v1_data_kinds(kind):
    manifest, rows, request = _scalar_documents()
    manifest["layers"][0]["kind"] = kind
    rows["rows"][0]["kind"] = kind
    with pytest.raises(ContractError, match="UNSUPPORTED_DATA_KIND"):
        DataCapabilityManifestV1.from_dict(manifest)
    with pytest.raises(ContractError, match="UNSUPPORTED_DATA_KIND"):
        MiniDataRowV1.from_dict(rows["rows"][0])
    with pytest.raises(ContractError, match="UNSUPPORTED_DATA_KIND"):
        replace(request.requirements[0], kind=kind)


def test_information_extension_does_not_relax_v1_overlapping_rows():
    manifest, rows, request = _scalar_documents()
    overlapping = dict(rows["rows"][0], record_id="overlapping-observation",
                       event_ns=EVENT + 1, effective_from_ns=EVENT + 1)
    rows["rows"].append(overlapping)
    manifest["layers"][0]["record_count"] = manifest["row_count"] = 2
    with pytest.raises(ContractError, match="ROW_ORDER"):
        _bundle(manifest, rows, request)


@pytest.mark.parametrize("mapping_error", ("missing", "duplicate", "untyped_key", "wrong_arity"))
def test_mapping_requires_explicit_existing_row_and_exact_key_once(mapping_error):
    bundle = _bundle(*_scalar_documents())
    pair = (bundle.rows[0].record_id, _key(bundle))
    mappings, code = {
        "missing": ((("not-a-record", pair[1]),), "INVALID_INFORMATION_MAPPING"),
        "duplicate": ((pair, pair), "INVALID_INFORMATION_MAPPING"),
        "untyped_key": (((pair[0], pair[1].to_dict()),), "INVALID_SCHEMA"),
        "wrong_arity": (((pair[0],),), "INVALID_SCHEMA"),
    }[mapping_error]
    with pytest.raises(ContractError, match=code):
        bundle.information_view(mappings)


@pytest.mark.parametrize("mutation", ("whitespace", "value"))
def test_mapping_rechecks_original_row_checksum_after_construction(mutation):
    bundle = _bundle(*_scalar_documents())
    mappings = ((bundle.rows[0].record_id, _key(bundle)),)
    if mutation == "whitespace":
        changed_bytes = bundle.rows_bytes + b" "
    else:
        rows = json.loads(bundle.rows_bytes)
        rows["rows"][0]["payload"]["value"] = "0.002"
        changed_bytes = _encode(rows)
    object.__setattr__(bundle, "rows_bytes", changed_bytes)
    with pytest.raises(ContractError, match="CHECKSUM_MISMATCH"):
        bundle.information_view(mappings)


@pytest.mark.parametrize("cached_field", ("value", "receipt", "basis", "source"))
def test_mapping_uses_verified_bytes_not_mutated_cached_rows_or_manifest(cached_field):
    bundle = _bundle(*_scalar_documents())
    key = _key(bundle)
    record_id = bundle.rows[0].record_id
    original_binding = bundle.fingerprint
    if cached_field == "value":
        payload = dict(bundle.rows[0].payload, value="0.999")
        object.__setattr__(bundle.rows[0], "payload_json", _encode(payload).decode("utf-8"))
    elif cached_field == "receipt":
        object.__setattr__(bundle.rows[0], "received_ns", AVAILABLE)
    elif cached_field == "basis":
        object.__setattr__(bundle.manifest.layers[0], "rate_basis", "UNVERIFIED_BASIS")
    else:
        object.__setattr__(bundle.manifest, "dataset_id", "unverified-source")
    view = bundle.information_view(((record_id, key),))
    assert view.source_binding == original_binding
    assert view.revisions[0].value == Decimal("0.001")
    assert view.revisions[0].received_ns == RECEIVED
    assert _at(view, key, RECEIVED - 1).status == "MISSING"
    assert _at(view, key, RECEIVED).value == Decimal("0.001")
