"""Q121-02 consumer controls. Authored, not run by the data subtask.

Admission: .maturin/q121-02/attempt-001/entry.json. Primary owns execution:
one worker/thread, 1 GiB RSS, 60 s/case, 600 s/suite, 32 MiB retained,
384 MiB scratch, 512 MiB incremental disk and 5 GiB reserve. These synthetic
controls do not qualify any observed venue data, matcher or account ledger.
"""

from copy import copy, deepcopy
from dataclasses import FrozenInstanceError, replace
from decimal import Decimal, localcontext
from hashlib import sha256
import importlib
import json
from pathlib import Path
import pickle
import shutil
import socket

import pytest

from quantbt.contracts._shared import ContractError
from quantbt.contracts.bundle import MiniDataRowV1, PreparedBundleWitnessV1, QualifiedMiniBundle, read_mini_bundle
from quantbt.contracts.data import (
    MAX_MINI_BYTES, MAX_MINI_ROWS, DataCapabilityManifestV1, DataCapabilityRequestV1,
    DataIntervalV1, DataLayerV1, DataRequirementV1, OpeningStateV1,
    preflight_data_capabilities,
)


FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "q12102_data" / "adp_core"
START, STEP = 1704067200000000000, 60000000000
END = START + 2 * STEP
TEST_REGISTER = {
    "status": "AUTHORED_NOT_RUN_BY_DATA_SUBTASK",
    "phase": "Q121-02-W05/W06",
    "requirements": ("HDA-04", "HDA-11", "CAU-03", "CAU-05", "CAU-07", "ACC-02", "ACC-03", "ACC-11"),
    "entry": ".maturin/q121-02/attempt-001/entry.json",
    "not_claimed": ("full-chain ADP-CORE", "venue execution", "profile registry", "restored financial state"),
}


def _documents():
    return tuple(json.loads((FIXTURE / name).read_bytes()) for name in ("manifest.json", "rows.json", "request.json"))


def _encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def _bundle(manifest, rows, request, *, raw_rows=None):
    row_bytes = _encode(rows) if raw_rows is None else raw_rows
    manifest = deepcopy(manifest)
    manifest["rows_sha256"] = sha256(row_bytes).hexdigest()
    typed_request = request if isinstance(request, DataCapabilityRequestV1) else DataCapabilityRequestV1.from_dict(request)
    return QualifiedMiniBundle(_encode(manifest), row_bytes, typed_request)


def _fixture_bundle():
    request = DataCapabilityRequestV1.from_dict(_documents()[2])
    return read_mini_bundle(FIXTURE, request)


def test_minute_role_membership_respects_parent_and_knowledge_clocks():
    bundle = _fixture_bundle()
    parent = DataIntervalV1(START - STEP, START + STEP)
    def bars(span=parent, cutoff=START + STEP, role="trade_price"):
        return bundle.confirmed_minute_bars(instrument_id="inst-z", role=role, parent=span, known_at_ns=cutoff)

    assert [row.event_ns for row in bars()] == [START, START + STEP]
    assert [row.payload["open_ns"] for row in bars()] == [START - STEP, START]
    with pytest.raises(ContractError, match="MINUTE_UNAVAILABLE"):
        bars(cutoff=START + STEP - 1)
    with pytest.raises(ContractError, match="MINUTE_ROLE_NOT_REQUESTED"):
        bars(role="mark_price")
    with pytest.raises(ContractError, match="UNSUPPORTED_MINUTE_GRID"):
        bars(span=DataIntervalV1(START, START + 90_000_000_000))
    with pytest.raises(ContractError, match="MINUTE_COVERAGE_GAP"):
        bars(span=DataIntervalV1(START, END))
    with pytest.raises(ContractError, match="MINUTE_COVERAGE_GAP"):
        bars(span=DataIntervalV1(START - STEP + 15_000_000_000, START + 15_000_000_000))


@pytest.mark.parametrize("mutation,code", [("duplicate", "ROW_ORDER"), ("unfinished", "UNCONFIRMED_BAR"), ("zero", None)])
def test_minute_roles_preserve_zero_volume_and_reject_duplicate_or_unfinished_bars(mutation, code):
    manifest, rows, request = _documents()
    first, second = [row for row in rows["rows"] if row["instrument_id"] == "inst-z" and row["kind"] == "ohlcv"]
    if mutation == "duplicate":
        identity = second["record_id"]
        second.update(deepcopy(first), record_id=identity)
    elif mutation == "unfinished":
        second["payload"]["confirm"] = False
    else:
        second["payload"]["volume"] = "0"
    if code is not None:
        with pytest.raises(ContractError, match=code):
            _bundle(manifest, rows, request)
    else:
        bundle = _bundle(manifest, rows, request)
        bars = bundle.confirmed_minute_bars(instrument_id="inst-z", role="trade_price",
            parent=DataIntervalV1(START, START + STEP), known_at_ns=START + STEP)
        assert len(bars) == 1 and bars[0].payload["volume"] == "0"


def _market_context_documents(*, price_scale="1", quantity_scale="1"):
    manifest, rows, request = _documents()
    bases = {"inst-z": "opaque-base-z", "inst-a": "opaque-base-a"}
    for items in (manifest["layers"], request["requirements"]):
        for item in items:
            if item["kind"] == "ohlcv":
                item.update(base_asset_id=bases[item["instrument_id"]], quote_asset_id="opaque-quote",
                            settlement_asset_id="opaque-settlement", price_scale=price_scale,
                            quantity_scale=quantity_scale)
    return manifest, rows, request


def _book_documents():
    span = DataIntervalV1(10, 30)
    layer = DataLayerV1(
        "opaque-book", "book_l2", "quote_per_base", "executable_book", (span,), 2, 9,
        "synthetic", "incremental", sequence_policy="contiguous", sequence_scope="channel-book",
        starting_snapshot_ref="snapshot", min_levels=1, min_visible_size="3",
        size_unit="base_qty", size_region="ask", update_semantics="absolute_size", book_price_max="10",
        clock_role="execution_observation",
    )
    need = DataRequirementV1(
        "opaque-book", "book_l2", "quote_per_base", "executable_book", 9, "incremental",
        allowed_observations=("synthetic",), min_levels=1, min_visible_size="3",
        size_unit="base_qty", size_region="ask", book_price_max="10", clock_role="execution_observation",
    )
    request = DataCapabilityRequestV1(span, (need,), "START_FLAT_BY_DESIGN", fidelity="l2_replay")
    manifest = DataCapabilityManifestV1("tiny-book", (layer,), OpeningStateV1("START_FLAT_BY_DESIGN"), "0" * 64, 2)
    rows = []
    for index, (start, end) in enumerate(((10, 20), (20, 30))):
        rows.append({
            "record_id": "snapshot" if index == 0 else "delta", "instrument_id": "opaque-book",
            "kind": "book_l2", "unit": "quote_per_base", "role": "executable_book",
            "event_ns": start, "effective_from_ns": start, "effective_to_ns": end,
            "known_ns": start, "available_ns": start, "observation": "synthetic",
            "representation": "incremental", "clock_role": "execution_observation",
            "sequence": 100 + index, "previous_sequence": None if index == 0 else 100,
            "is_snapshot": index == 0,
            "payload": {"sequence_scope": "channel-book", "size_unit": "base_qty",
                        "bids": [["9", "2"], ["8", "1"]] if index == 0 else [],
                        "asks": [["10", "3"], ["11", "2"]] if index == 0 else [["10", "4"]]},
        })
    return manifest.to_dict(), {"schema": "quantbt.mini_data_rows.v1", "dataset_id": "tiny-book", "rows": rows}, request


def test_adp_core_consumer_bytes_and_existing_market_preparation():
    from quantbt.core.market_calendar_v2 import prepare_market_handle_v2
    from quantbt.core.market_tape import prepare_market_tape

    bundle = _fixture_bundle()
    frames = bundle.market_frames()
    assert tuple(frames) == bundle.witness.instrument_ids == ("inst-z", "inst-a")
    assert bundle.verify_content() == bundle.witness
    assert bundle.witness.rules_basis == "historical_vintage"
    assert bundle.witness.row_count == 13
    assert bundle.witness.rows_sha256 == sha256(bundle.rows_bytes).hexdigest()
    assert "NOT_EXECUTION_CERTIFICATION" in bundle.witness.scope
    assert "DECLARED_DATA_CAPABILITIES_ONLY" in bundle.preflight_witness.scope
    assert str(frames["inst-z"].index.tz) == "UTC"
    assert frames["inst-z"].index.as_unit("ns").asi8.tolist() == [START, START + STEP]
    tape = prepare_market_tape(data=frames, use_funding=False)
    assert tape.symbols == ("inst-z", "inst-a")
    assert tape.closes.tolist() == [[10.0, 5.0], [11.0, 6.0]]
    handle = prepare_market_handle_v2(frames)
    try:
        assert handle.symbols == ("inst-a", "inst-z")
        assert handle.closes.tolist() == [[5.0, 10.0], [6.0, 11.0]]
    finally:
        handle.close()


def test_ohlcv_market_unit_context_is_manifest_and_row_hash_bound():
    manifest, rows, request = _market_context_documents()
    bundle = _bundle(manifest, rows, request)
    expected = (
        ("inst-z", "quote_per_base;volume=base", "opaque-base-z", "opaque-quote", "opaque-settlement", "1", "1"),
        ("inst-a", "quote_per_base;volume=base", "opaque-base-a", "opaque-quote", "opaque-settlement", "1", "1"),
    )
    witness = bundle.verify_content()
    assert witness.market_unit_bindings == expected
    assert witness.manifest_sha256 == sha256(bundle.manifest_bytes).hexdigest()
    assert witness.rows_sha256 == sha256(bundle.rows_bytes).hexdigest()
    manifest["layers"][0]["quote_asset_id"] = "revised-quote"
    request["requirements"][0]["quote_asset_id"] = "revised-quote"
    revised = _bundle(manifest, rows, request)
    assert revised.witness.manifest_sha256 != witness.manifest_sha256
    assert revised.witness.rows_sha256 == witness.rows_sha256
    assert revised.witness.market_unit_bindings[0][3] == "revised-quote"
    object.__setattr__(bundle.manifest.layers[0], "base_asset_id", "forged-cache")
    object.__setattr__(bundle.witness, "market_unit_bindings", ())
    assert bundle.verify_content().market_unit_bindings == expected
    assert tuple(bundle.market_frames()) == witness.instrument_ids
    object.__setattr__(bundle, "rows_bytes", bundle.rows_bytes + b" ")
    with pytest.raises(ContractError, match="CHECKSUM_MISMATCH"):
        bundle.verify_content()


def test_ohlcv_missing_asset_context_remains_data_only():
    bundle = _fixture_bundle()
    assert bundle.witness.market_unit_bindings == (
        ("inst-z", "quote_per_base;volume=base", None, None, None, "1", "1"),
        ("inst-a", "quote_per_base;volume=base", None, None, None, "1", "1"),
    )
    for values in (bundle.manifest.layers, bundle.request.requirements):
        for value in values:
            if value.kind == "ohlcv":
                assert value.price_scale == value.quantity_scale == Decimal(1)
                assert isinstance(value.price_scale, Decimal) and isinstance(value.quantity_scale, Decimal)
    assert bundle.witness.scope == "CHECKSUMMED_MINI_ROWS_ONLY_NOT_EXECUTION_CERTIFICATION"
    manifest, rows, request = _market_context_documents()
    for need in request["requirements"]:
        if need["kind"] == "ohlcv":
            for name in ("base_asset_id", "quote_asset_id", "settlement_asset_id"):
                del need[name]
    contextual = _bundle(manifest, rows, request)
    assert contextual.witness.market_unit_bindings[0][2:5] == ("opaque-base-z", "opaque-quote", "opaque-settlement")


@pytest.mark.parametrize("field_name", ("base_asset_id", "quote_asset_id", "settlement_asset_id"))
def test_ohlcv_requested_asset_context_must_match_manifest(field_name):
    for actual in (None, "different-opaque-asset"):
        manifest, rows, request = _market_context_documents()
        manifest["layers"][0][field_name] = actual
        with pytest.raises(ContractError) as error:
            _bundle(manifest, rows, request)
        assert error.value.code == "MARKET_ASSET_MISMATCH"
        assert error.value.field.endswith("." + field_name)


def test_ohlcv_market_scales_are_exact_without_conversion():
    price_scale = "1.000000000000000000000000000000000001"
    quantity_scale = "0.000000000000000000000000000000000001"
    manifest, rows, request = _market_context_documents(price_scale=price_scale, quantity_scale=quantity_scale)
    with localcontext() as context:
        context.prec = 2
        bundle = _bundle(manifest, rows, request)
        for value in (bundle.manifest.layers[0], bundle.request.requirements[0]):
            assert value.price_scale.as_tuple() == Decimal(price_scale).as_tuple()
            assert value.quantity_scale.as_tuple() == Decimal(quantity_scale).as_tuple()
        assert bundle.witness.market_unit_bindings[0][5:] == (price_scale, quantity_scale)
        assert bundle.witness.to_dict()["market_unit_bindings"][0][5:] == [price_scale, quantity_scale]
        frame = bundle.market_frames()["inst-z"]
        assert frame["close"].tolist() == [10.0, 11.0]
        assert frame["volume"].tolist() == [20.0, 30.0]
    assert DataCapabilityManifestV1.from_dict(bundle.manifest.to_dict()) == bundle.manifest
    assert DataCapabilityRequestV1.from_dict(bundle.request.to_dict()) == bundle.request


@pytest.mark.parametrize("field_name", ("price_scale", "quantity_scale"))
@pytest.mark.parametrize("target", ("layers", "requirements"))
def test_ohlcv_market_scale_mismatch_is_not_float_rounded(field_name, target):
    manifest, rows, request = _market_context_documents()
    values = manifest if target == "layers" else request
    values[target][0][field_name] = "1.000000000000000000000000000000000001"
    with pytest.raises(ContractError) as error:
        _bundle(manifest, rows, request)
    assert error.value.code == "MARKET_SCALE_MISMATCH"
    assert error.value.field.endswith("." + field_name)


@pytest.mark.parametrize("field_name", ("price_scale", "quantity_scale"))
@pytest.mark.parametrize("invalid", ("0", "-1", "NaN", "Infinity", True, 1.0))
def test_ohlcv_market_scales_reject_inexact_or_nonpositive_inputs(field_name, invalid):
    manifest, _, request = _market_context_documents()
    manifest["layers"][0][field_name] = invalid
    request["requirements"][0][field_name] = invalid
    with pytest.raises(ContractError, match="INVALID_SCALE|INVALID_NUMBER"):
        DataCapabilityManifestV1.from_dict(manifest)
    with pytest.raises(ContractError, match="INVALID_SCALE|INVALID_NUMBER"):
        DataCapabilityRequestV1.from_dict(request)


@pytest.mark.parametrize("snapshot", (copy, deepcopy, lambda value: pickle.loads(pickle.dumps(value))))
def test_market_unit_bindings_snapshot_nested_tuples_for_copy_and_pickle(snapshot):
    bundle = _bundle(*_market_context_documents())
    expected = bundle.witness.market_unit_bindings
    mutable = [list(value) for value in expected]
    rebuilt = replace(bundle.witness, market_unit_bindings=mutable)
    mutable[0][2] = "changed-after-construction"
    restored = snapshot(rebuilt)
    assert restored.market_unit_bindings == expected
    assert isinstance(restored.market_unit_bindings, tuple)
    assert all(isinstance(value, tuple) for value in restored.market_unit_bindings)
    restored.to_dict()["market_unit_bindings"][0][2] = "changed-view"
    assert restored.market_unit_bindings == expected
    with pytest.raises((FrozenInstanceError, AttributeError, TypeError)):
        restored.market_unit_bindings = ()
    canonical = replace(restored, instrument_ids=tuple(sorted(restored.instrument_ids)))
    assert canonical.market_unit_bindings == expected


@pytest.mark.parametrize("field_name,value", (("base_asset_id", "opaque-base"), ("price_scale", "2"), ("quantity_scale", "2")))
def test_ohlcv_market_unit_context_is_not_accepted_for_other_kinds(field_name, value):
    manifest, _, request = _documents()
    next(v for v in manifest["layers"] if v["kind"] == "fx")[field_name] = value
    next(v for v in request["requirements"] if v["kind"] == "fx")[field_name] = value
    with pytest.raises(ContractError, match="INVALID_MARKET_UNIT_CONTEXT"):
        DataCapabilityManifestV1.from_dict(manifest)
    with pytest.raises(ContractError, match="INVALID_MARKET_UNIT_CONTEXT"):
        DataCapabilityRequestV1.from_dict(request)


def test_synthetic_arithmetic_trace_is_not_a_ledger_receipt():
    expected = json.loads((FIXTURE / "expected_trace.json").read_bytes())
    amounts = {key: Decimal(value) for key, value in expected["arithmetic_only"].items()}
    assert amounts["fill_base_qty"] * amounts["fill_price_quote_per_base"] == amounts["gross_quote_qty"]
    assert amounts["gross_quote_qty"] * amounts["fee_rate_per_fill_notional_decimal"] == amounts["fee_quote_qty"]
    assert amounts["gross_quote_qty"] + amounts["fee_quote_qty"] == amounts["quote_outflow_qty"]
    assert amounts["quote_outflow_qty"] * amounts["fx_report_per_quote"] == amounts["report_outflow_qty"]
    assert "NOT_FULL_CHAIN" in expected["status"]
    bundle = _fixture_bundle()
    zero = next(row for row in bundle.rows if row.kind == "borrow_capacity")
    assert zero.payload == {"value": "0"}


@pytest.mark.parametrize("snapshot", (copy, deepcopy, lambda value: pickle.loads(pickle.dumps(value))))
def test_copy_and_trusted_pickle_roundtrip_preserve_snapshot_immutability(snapshot):
    original = _fixture_bundle()
    bundle = snapshot(original)
    assert bundle.verify_content() == original.witness
    assert isinstance(bundle.rows, tuple) and isinstance(bundle.manifest.layers, tuple)
    assert isinstance(bundle.request.requirements, tuple)
    for value, field_name in ((bundle, "rows"), (bundle.manifest, "dataset_id"),
                              (bundle.request, "requirements"), (bundle.rows[0], "payload_json"),
                              (bundle.witness, "instrument_ids")):
        with pytest.raises((FrozenInstanceError, AttributeError, TypeError)):
            setattr(value, field_name, ())
    bundle.rows[0].payload["close"] = "999"
    bundle.witness.to_dict()["instrument_ids"].append("forged")
    frames = bundle.market_frames()
    frames["inst-z"].iloc[0, 3] = 999
    assert bundle.rows[0].payload["close"] == "10"
    assert bundle.market_frames()["inst-z"]["close"].iloc[0] == 10
    assert original.verify_content() == bundle.verify_content()


def test_input_arrays_are_snapshotted_without_mappingproxy():
    manifest, _, request = _documents()
    typed = DataCapabilityManifestV1.from_dict(manifest)
    need = DataCapabilityRequestV1.from_dict(request)
    fingerprints = typed.fingerprint, need.fingerprint
    manifest["layers"][0]["intervals"][0]["start_ns"] += 1
    request["requirements"][0]["allowed_observations"].append("observed")
    assert (typed.fingerprint, need.fingerprint) == fingerprints
    assert DataCapabilityManifestV1.from_dict(typed.to_dict()) == typed
    assert DataCapabilityRequestV1.from_dict(need.to_dict()) == need


def test_witness_is_not_a_verification_token_or_mutable_column_list():
    bundle = _fixture_bundle()
    fake = replace(bundle.witness, rows_sha256="0" * 64)
    assert isinstance(fake, PreparedBundleWitnessV1)
    with pytest.raises((ValueError, TypeError), match=r"field witness .*init=False"):
        replace(bundle, witness=fake)
    object.__setattr__(bundle, "witness", fake)
    object.__setattr__(bundle, "rows", ())
    verified = bundle.verify_content()
    assert verified.rows_sha256 == sha256(bundle.rows_bytes).hexdigest()
    assert verified != fake
    assert tuple(bundle.market_frames()) == verified.instrument_ids
    object.__setattr__(bundle, "rows_bytes", bundle.rows_bytes + b" ")
    with pytest.raises(ContractError, match="CHECKSUM_MISMATCH"):
        bundle.verify_content()


def test_direct_bundle_constructor_cannot_skip_row_verification():
    manifest, rows, request = _documents()
    rows["rows"][0]["payload"]["close"] = "1000"
    typed_manifest = DataCapabilityManifestV1.from_dict(manifest)
    typed_request = DataCapabilityRequestV1.from_dict(request)
    assert preflight_data_capabilities(typed_manifest, typed_request)
    with pytest.raises(ContractError, match="CHECKSUM_MISMATCH"):
        QualifiedMiniBundle(_encode(manifest), _encode(rows), typed_request)
    with pytest.raises(ContractError, match="INVALID_OHLCV"):
        _bundle(manifest, rows, request)
    with pytest.raises(TypeError, match="cannot override content verification"):
        type("FakeQualifiedMiniBundle", (QualifiedMiniBundle,), {})


@pytest.mark.parametrize("mutation,code", (
    ("count", "ROW_COUNT_MISMATCH"), ("interval", "ACTUAL_COVERAGE_MISMATCH"),
    ("staleness", "STALE_DATA"), ("unit", "ROW_METADATA_MISMATCH"),
    ("profile", "ROW_METADATA_MISMATCH"), ("provenance", "ROW_METADATA_MISMATCH"),
))
def test_manifest_assertions_cannot_certify_contradicting_rows(mutation, code):
    manifest, rows, request = _documents()
    if mutation == "count":
        manifest["layers"][0]["record_count"] += 1
        manifest["row_count"] += 1
    elif mutation == "interval":
        manifest["layers"][0]["intervals"][0]["end_ns"] += 1
    elif mutation == "staleness":
        manifest["layers"][0]["max_staleness_ns"] = 0
    elif mutation == "unit":
        manifest["layers"][0]["unit"] = "contracts"
    elif mutation == "profile":
        manifest["layers"][0]["profile_id"] = "not-the-row-profile"
    else:
        manifest["layers"][0]["observation"] = "observed"
    with pytest.raises(ContractError, match=code):
        _bundle(manifest, rows, request)


@pytest.mark.parametrize("kind", ("borrow_capacity", "borrow_rate", "fx", "fee"))
def test_missing_kind_is_not_zero_or_a_different_financial_layer(kind):
    bundle = _fixture_bundle()
    layers = tuple(layer for layer in bundle.manifest.layers if layer.kind != kind)
    manifest = replace(bundle.manifest, layers=layers, row_count=sum(v.record_count for v in layers))
    with pytest.raises(ContractError, match=f"MISSING_{kind.upper()}"):
        preflight_data_capabilities(manifest, bundle.request)


def test_negative_borrow_rate_rejected_by_default():
    manifest, rows, request = _documents()
    row = next(v for v in rows["rows"] if v["kind"] == "borrow_rate")
    row["payload"]["value"] = "-0.001"
    layer = next(v for v in DataCapabilityManifestV1.from_dict(manifest).layers if v.kind == "borrow_rate")
    need = next(v for v in DataCapabilityRequestV1.from_dict(request).requirements if v.kind == "borrow_rate")
    assert layer.allow_negative_borrow_rate is False
    assert need.allow_negative_borrow_rate is False
    with pytest.raises(ContractError) as error:
        _bundle(manifest, rows, request)
    assert error.value.code == "NEGATIVE_BORROW_RATE"


def test_negative_borrow_rate_explicit_consent_accepts_data_only():
    manifest, rows, request = _documents()
    layer = next(v for v in manifest["layers"] if v["kind"] == "borrow_rate")
    need = next(v for v in request["requirements"] if v["kind"] == "borrow_rate")
    row = next(v for v in rows["rows"] if v["kind"] == "borrow_rate")
    layer["allow_negative_borrow_rate"] = need["allow_negative_borrow_rate"] = True
    row["payload"]["value"] = "-0.001"
    bundle = _bundle(manifest, rows, request)
    actual = next(v for v in bundle.rows if v.kind == "borrow_rate")
    assert actual.payload == {"value": "-0.001", "rate_basis": "PER_DAY_DECIMAL"}
    assert next(v for v in bundle.manifest.layers if v.kind == "borrow_rate").allow_negative_borrow_rate is True
    assert next(v for v in bundle.request.requirements if v.kind == "borrow_rate").allow_negative_borrow_rate is True
    witness = bundle.verify_content()
    assert witness == bundle.witness
    assert witness.rows_sha256 == sha256(bundle.rows_bytes).hexdigest()
    assert witness.scope == "CHECKSUMMED_MINI_ROWS_ONLY_NOT_EXECUTION_CERTIFICATION"
    assert bundle.preflight_witness.scope == "DECLARED_DATA_CAPABILITIES_ONLY_NOT_EXECUTION_CERTIFICATION"


def test_negative_borrow_rate_policy_mismatch_rejected():
    for producer_consent, consumer_consent, value in ((True, False, "-0.001"), (False, True, "0.001")):
        manifest, rows, request = _documents()
        layer = next(v for v in manifest["layers"] if v["kind"] == "borrow_rate")
        need = next(v for v in request["requirements"] if v["kind"] == "borrow_rate")
        row = next(v for v in rows["rows"] if v["kind"] == "borrow_rate")
        layer["allow_negative_borrow_rate"] = producer_consent
        need["allow_negative_borrow_rate"] = consumer_consent
        row["payload"]["value"] = value
        with pytest.raises(ContractError) as error:
            _bundle(manifest, rows, request)
        assert error.value.code == "NEGATIVE_BORROW_RATE_POLICY_MISMATCH"


def test_negative_borrow_rate_consent_does_not_supply_missing_capacity():
    manifest, rows, request = _documents()
    layer = next(v for v in manifest["layers"] if v["kind"] == "borrow_rate")
    need = next(v for v in request["requirements"] if v["kind"] == "borrow_rate")
    row = next(v for v in rows["rows"] if v["kind"] == "borrow_rate")
    layer["allow_negative_borrow_rate"] = need["allow_negative_borrow_rate"] = True
    row["payload"]["value"] = "-0.001"
    capacity = next(v for v in rows["rows"] if v["kind"] == "borrow_capacity")
    assert capacity["payload"]["value"] == "0"
    manifest["layers"] = [v for v in manifest["layers"] if v["kind"] != "borrow_capacity"]
    rows["rows"].remove(capacity)
    manifest["row_count"] = len(rows["rows"])
    with pytest.raises(ContractError) as error:
        _bundle(manifest, rows, request)
    assert error.value.code == "MISSING_BORROW_CAPACITY"


@pytest.mark.parametrize("field_name,value,code", (
    ("unit", "percent", "UNIT_MISMATCH"), ("rate_basis", "APR_DECIMAL", "RATE_BASIS_MISMATCH"),
    ("profile_id", "borrow-v2", "PROFILE_MISMATCH"), ("role", "indicative_rate", "ROLE_MISMATCH"),
    ("clock_role", "financial_assessment", "CLOCK_ROLE_MISMATCH"),
))
def test_units_profile_handles_rate_basis_and_roles_do_not_coerce(field_name, value, code):
    bundle = _fixture_bundle()
    requirements = tuple(replace(v, **{field_name: value}) if v.kind == "borrow_rate" else v for v in bundle.request.requirements)
    with pytest.raises(ContractError, match=code):
        preflight_data_capabilities(bundle.manifest, replace(bundle.request, requirements=requirements))


def test_synthetic_and_current_rules_require_distinct_explicit_consent():
    bundle = _fixture_bundle()
    requirements = tuple(replace(v, allowed_observations=("observed",)) for v in bundle.request.requirements)
    with pytest.raises(ContractError, match="FIDELITY_CONSENT_REQUIRED"):
        preflight_data_capabilities(bundle.manifest, replace(bundle.request, requirements=requirements))
    current = replace(bundle.manifest, rules_basis="current_rules_counterfactual")
    with pytest.raises(ContractError, match="COUNTERFACTUAL_CONSENT_REQUIRED"):
        preflight_data_capabilities(current, bundle.request)
    assert preflight_data_capabilities(current, replace(bundle.request, allow_current_rules_counterfactual=True)).rules_basis == "current_rules_counterfactual"


def test_utc_ns_half_open_boundaries_and_warmup_are_exact():
    span = DataIntervalV1("2024-01-01T07:00:00+07:00", "2024-01-01T07:01:00+07:00")
    assert span == DataIntervalV1(START, START + STEP)
    with pytest.raises(ContractError, match="INVALID_TIMESTAMP"):
        DataIntervalV1("2024-01-01T00:00:00", "2024-01-01T00:01:00")
    bundle = _fixture_bundle()
    first = replace(bundle.request, interval=DataIntervalV1(START, START + STEP))
    bounded = QualifiedMiniBundle(bundle.manifest_bytes, bundle.rows_bytes, first)
    assert bounded.market_frames()["inst-z"].index.asi8.tolist() == [START]
    warm = replace(bundle.request, interval=DataIntervalV1(START + STEP, END), warmup_ns=STEP)
    assert len(QualifiedMiniBundle(bundle.manifest_bytes, bundle.rows_bytes, warm).market_frames()["inst-z"]) == 2
    with pytest.raises(ContractError, match="COVERAGE_GAP"):
        preflight_data_capabilities(bundle.manifest, replace(warm, warmup_ns=STEP + 1))
    with pytest.raises(ContractError, match="COVERAGE_GAP"):
        preflight_data_capabilities(bundle.manifest, replace(bundle.request, interval=DataIntervalV1(START, END + 1)))


def test_event_effective_known_available_received_ingested_are_distinct():
    manifest, rows, request = _documents()
    for row in rows["rows"]:
        row["received_ns"], row["ingested_ns"] = END + STEP, END + STEP + 1
    bundle = _bundle(manifest, rows, request)
    assert len(bundle.market_frames()["inst-z"]) == 2
    rows["rows"][0]["known_ns"] += 1
    rows["rows"][0]["available_ns"] += 1
    with pytest.raises(ContractError, match="ACTUAL_COVERAGE_MISMATCH"):
        _bundle(manifest, rows, request)
    with pytest.raises(ContractError, match="KNOWLEDGE_CUTOFF"):
        _bundle(manifest, _documents()[1], replace(bundle.request, knowledge_cutoff_ns=START))


def test_final_assessment_without_signal_availability_stays_assessment_only():
    manifest, rows, request = _documents()
    row = next(v for v in rows["rows"] if v["kind"] == "fill")
    row["known_ns"] += 100
    assert row["available_ns"] is None
    bundle = _bundle(manifest, rows, request)
    requirements = tuple(replace(v, clock_role="strategy_information") if v.kind == "fill" else v for v in bundle.request.requirements)
    with pytest.raises(ContractError, match="CLOCK_ROLE_MISMATCH"):
        preflight_data_capabilities(bundle.manifest, replace(bundle.request, requirements=requirements))
    row["clock_role"] = "strategy_information"
    with pytest.raises(ContractError, match="AVAILABILITY_REQUIRED"):
        MiniDataRowV1.from_dict(row)


def test_rows_keep_positive_one_ns_half_open_lifetime():
    row = _documents()[1]["rows"][0]
    row["effective_to_ns"] = START + 1
    typed = MiniDataRowV1.from_dict(row)
    assert typed.usable_interval == DataIntervalV1(START, START + 1)
    assert MiniDataRowV1.from_dict(typed.to_dict()) == typed
    row["effective_to_ns"] = START
    with pytest.raises(ContractError, match="INVALID_INTERVAL"):
        MiniDataRowV1.from_dict(row)


def test_opening_modes_are_not_warmup_or_restoration_certificates():
    bundle = _fixture_bundle()
    with pytest.raises(ContractError, match="OPENING_STATE_MISMATCH"):
        preflight_data_capabilities(bundle.manifest, replace(bundle.request, opening_state_mode="REPLAY_PREFIX", warmup_ns=STEP))
    for mode in ("REPLAY_PREFIX", "RESTORE_CERTIFIED_SNAPSHOT"):
        opening = OpeningStateV1(mode, "opening.json", "a" * 64, "external-certification")
        manifest = replace(bundle.manifest, opening_state=opening)
        request = replace(bundle.request, opening_state_mode=mode)
        assert preflight_data_capabilities(manifest, request)
        with pytest.raises(ContractError, match="UNSUPPORTED_OPENING_STATE"):
            QualifiedMiniBundle(_encode(manifest.to_dict()), bundle.rows_bytes, request)
    with pytest.raises(ContractError, match="INVALID_OPENING_STATE"):
        OpeningStateV1("START_FLAT_BY_DESIGN", artifact_ref="not-flat")


def test_contiguous_book_checks_actual_levels_units_price_region_and_sizes():
    manifest, rows, request = _book_documents()
    bundle = _bundle(manifest, rows, request)
    assert bundle.witness.instrument_ids == ()
    assert bundle.verify_content().matched_layers == (("opaque-book", "book_l2", "executable_book"),)
    with pytest.raises(ContractError, match="MISSING_OHLCV"):
        bundle.market_frames()
    rows["rows"][0]["payload"]["asks"][0][1] = "2.999"
    with pytest.raises(ContractError, match="INSUFFICIENT_DEPTH_EVIDENCE"):
        _bundle(manifest, rows, request)


@pytest.mark.parametrize("mutation,code", (
    ("gap", "SEQUENCE_GAP"), ("reset", "SEQUENCE_GAP"),
    ("snapshot", "STARTING_SNAPSHOT_MISMATCH"), ("scope", "DEPTH_SCOPE_MISMATCH"),
    ("unit", "DEPTH_SCOPE_MISMATCH"), ("duplicate_level", "DUPLICATE_LEVEL"),
    ("missing_level", "INSUFFICIENT_LEVELS"), ("stale", "STALE_DATA"),
    ("clock_gap", "ACTUAL_COVERAGE_MISMATCH"), ("delete_unknown", "INVALID_BOOK_DELETE"),
))
def test_actual_book_mutations_cannot_hide_behind_a_good_manifest(mutation, code):
    manifest, rows, request = _book_documents()
    first, second = rows["rows"]
    if mutation == "gap": second["sequence"] = 102
    elif mutation == "reset": second["sequence"] = 1
    elif mutation == "snapshot": first["record_id"] = "not-the-starting-snapshot"
    elif mutation == "scope": first["payload"]["sequence_scope"] = "other-channel"
    elif mutation == "unit": first["payload"]["size_unit"] = "contracts"
    elif mutation == "duplicate_level": first["payload"]["asks"].append(["10", "1"])
    elif mutation == "missing_level": first["payload"]["asks"] = [["11", "1000"]]
    elif mutation == "stale": manifest["layers"][0]["max_staleness_ns"] = 8
    elif mutation == "clock_gap": first["effective_to_ns"] = 19
    else: second["payload"]["asks"] = [["12", "0"]]
    with pytest.raises(ContractError, match=code):
        _bundle(manifest, rows, request)


def test_level_count_alone_does_not_prove_size_or_queue_priority():
    manifest, rows, request = _book_documents()
    need = request.requirements[0]
    with pytest.raises(ContractError, match="INSUFFICIENT_DEPTH_EVIDENCE"):
        _bundle(manifest, rows, replace(request, requirements=(replace(need, min_visible_size="3.001"),)))
    with pytest.raises(ContractError, match="DEPTH_SCOPE_MISMATCH"):
        _bundle(manifest, rows, replace(request, requirements=(replace(need, book_price_max="11"),)))
    with pytest.raises(ContractError, match="UNSUPPORTED_FIDELITY"):
        _bundle(manifest, rows, replace(request, fidelity="queue_priority_observed"))


def test_visible_size_sums_do_not_depend_on_callers_decimal_context():
    manifest, rows, request = _book_documents()
    size = "3.000000000000000000000000000000000001"
    manifest["layers"][0]["min_visible_size"] = size
    rows["rows"][0]["payload"]["asks"][0][1] = size
    need = replace(request.requirements[0], min_visible_size=size)
    with localcontext() as context:
        context.prec = 2
        context.Emax, context.Emin = 1, -1
        assert _bundle(manifest, rows, replace(request, requirements=(need,))).verify_content()


def test_snapshot_only_is_not_observed_incremental_history():
    manifest, rows, request = _book_documents()
    layer = manifest["layers"][0]
    layer.update(representation="snapshot", sequence_policy="snapshot_only", starting_snapshot_ref=None, update_semantics="not_applicable")
    for row in rows["rows"]:
        row.update(representation="snapshot", is_snapshot=True, previous_sequence=None)
        row["payload"] = deepcopy(rows["rows"][0]["payload"])
    need = replace(request.requirements[0], representation="snapshot")
    assert _bundle(manifest, rows, replace(request, requirements=(need,)))
    with pytest.raises(ContractError, match="FIDELITY_CONSENT_REQUIRED"):
        _bundle(manifest, rows, request)


@pytest.mark.parametrize("path", ("../rows.json", "/tmp/rows.json", "https://example/rows.json",
                                  "a\\rows.json", "rows.pkl", "rows.json/../rows.json", ".//rows.json"))
def test_mini_reader_rejects_traversal_network_and_non_json_paths(path):
    with pytest.raises(ContractError, match="UNSAFE_PATH"):
        read_mini_bundle(FIXTURE, _fixture_bundle().request, rows_path=path)


@pytest.mark.parametrize("target", ("root", "parent", "rows", "manifest"))
def test_mini_reader_rejects_symlink_roots_parents_and_files(tmp_path, target):
    root = tmp_path / "pack"
    shutil.copytree(FIXTURE, root)
    if target in ("rows", "manifest"):
        name = target + ".json"
        (root / name).unlink()
        (root / name).symlink_to(FIXTURE / name)
    elif target == "root":
        alias = tmp_path / "alias"
        alias.symlink_to(root, target_is_directory=True)
        root = alias
    else:
        alias = tmp_path / "alias"
        alias.symlink_to(tmp_path, target_is_directory=True)
        root = alias / "pack"
    with pytest.raises(ContractError, match="UNSAFE_PATH"):
        read_mini_bundle(root, _fixture_bundle().request)


def test_row_and_total_byte_budgets_are_hard_bounded(tmp_path):
    bundle = _fixture_bundle()
    with pytest.raises(ContractError, match="INVALID_BOUND"):
        replace(bundle.request, max_rows=MAX_MINI_ROWS + 1)
    with pytest.raises(ContractError, match="INVALID_BOUND"):
        replace(bundle.request, max_bytes=MAX_MINI_BYTES + 1)
    with pytest.raises(ContractError, match="BYTE_LIMIT"):
        read_mini_bundle(FIXTURE, replace(bundle.request, max_bytes=32))
    with pytest.raises(ContractError, match="INVALID_BOUND|ROW_LIMIT"):
        read_mini_bundle(FIXTURE, replace(bundle.request, max_rows=12))
    shutil.copytree(FIXTURE, tmp_path / "pack")
    (tmp_path / "pack" / "rows.json").write_bytes(b" " * (MAX_MINI_BYTES + 1))
    with pytest.raises(ContractError, match="BYTE_LIMIT"):
        read_mini_bundle(tmp_path / "pack", bundle.request)


@pytest.mark.parametrize("bad_number", (b"NaN", b"Infinity", b"-Infinity", b"1e999", b"0.1"))
def test_nonfinite_and_inexact_json_numbers_are_rejected(bad_number):
    manifest, rows, request = _documents()
    raw = _encode(rows).replace(b'"value":"0"', b'"value":' + bad_number)
    with pytest.raises(ContractError, match="INVALID_JSON_NUMBER"):
        _bundle(manifest, rows, request, raw_rows=raw)


def test_duplicate_json_keys_records_and_nonfinite_decimal_strings_are_rejected():
    manifest, rows, request = _documents()
    raw = _encode(rows).replace(b'"record_id":"bar-z-0"', b'"record_id":"bar-z-0","record_id":"bar-z-0"')
    with pytest.raises(ContractError, match="DUPLICATE_JSON_KEY"):
        _bundle(manifest, rows, request, raw_rows=raw)
    rows["rows"][1]["record_id"] = rows["rows"][0]["record_id"]
    with pytest.raises(ContractError, match="DUPLICATE_RECORD"):
        _bundle(manifest, rows, request)
    rows = _documents()[1]
    rows["rows"][0]["payload"]["close"] = "NaN"
    with pytest.raises(ContractError, match="INVALID_NUMBER"):
        _bundle(manifest, rows, request)


def test_no_import_pickle_or_network_dispatch_from_json(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("data reader must not dispatch executable content")

    monkeypatch.setattr(importlib, "import_module", forbidden)
    monkeypatch.setattr(pickle, "loads", forbidden)
    monkeypatch.setattr(socket, "socket", forbidden)
    manifest, rows, request = _documents()
    rows["rows"][4]["payload"]["value"] = "__import__('os').system('not-executed')"
    with pytest.raises(ContractError, match="INVALID_NUMBER"):
        _bundle(manifest, rows, request)
    with pytest.raises(ContractError, match="INVALID_JSON"):
        _bundle(manifest, rows, request, raw_rows=b"\x80\x04pickle-not-json")


def test_duplicate_layers_requirements_and_schema_downgrades_reject():
    manifest, _, request = _documents()
    manifest["layers"].append(deepcopy(manifest["layers"][0]))
    with pytest.raises(ContractError, match="DUPLICATE_LAYER"):
        DataCapabilityManifestV1.from_dict(manifest)
    request["requirements"].append(deepcopy(request["requirements"][0]))
    with pytest.raises(ContractError, match="DUPLICATE_REQUIREMENT"):
        DataCapabilityRequestV1.from_dict(request)
    manifest, rows, request = _documents()
    manifest["schema"] = "quantbt.data_capability_manifest.v0"
    with pytest.raises(ContractError, match="SCHEMA_VERSION"):
        _bundle(manifest, rows, request)
