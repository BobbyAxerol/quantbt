"""Bounded pure schema/codec witnesses, NOT native/source-case certification.

Only newly constructed bytes are decoded. No retained source/output is opened.
The parent owns execution of this suite; this lane only authors these tests.
"""
import ast
from dataclasses import FrozenInstanceError, asdict, replace
from hashlib import sha256
import io
import json
import struct
import zipfile

import pytest

from tools.q121_runtime.limited165 import output_bound as bound
from tools.q121_runtime.limited165 import output_codec as codec


def _array(path, component, shape=(2,), dtype="<i8", aliases=1, mask=bound.NO_MASK):
    size = {"<i8": 8, "<u8": 8, "|u1": 1, "|i1": 1, "|b1": 1}[dtype]
    for dimension in shape:
        size *= dimension
    return bound.FieldBound(path, component, "array", dtype, shape, None,
                            shape[0] if shape else 1, "closed_schema.shape_times_itemsize.v1",
                            mask, aliases, size, True)


def _strings(path, component, maximum=16, required=True):
    return bound.FieldBound(path, component, "strings", None, None, bound.StringSchema(maximum),
                            1, "closed_schema.ascii_json.v1", bound.NO_MASK, 1, 4 + 6 * maximum, required)


def _base_fields(rows=2):
    fields = []
    for component in bound.PUBLIC_COMPONENTS:
        path = "result." + component
        if component in ("definitions", "metadata", "issues", "sidecars"):
            fields.append(_strings(path, component))
        elif component in ("history", "counters"):
            dtype, size = ("null", 4) if component == "history" else ("u64", 20)
            fields.append(bound.FieldBound(path, component, "scalar", dtype, (), None, 1,
                                           "closed_schema.fixed_scalar.v1", bound.NO_MASK, 1, size, True))
        elif component == "liquidity":
            fields.extend((
                _array(path + ".level_keys", component, (rows, 3), "<u8"),
                _array(path + ".level_sides", component, (rows,), "|i1"),
                _array(path + ".level_values", component, (rows, 5), mask=path + ".level_valid"),
                _array(path + ".level_valid", component, (rows,), "|b1"),
            ))
        else:
            fields.append(_array(path, component, (rows,)))
    return tuple(fields)


def _certificate(fields=None, *, reserve=bound.RESERVE_BYTES, depth=None, history=False):
    fields = _base_fields() if fields is None else fields
    getters = []
    for f in fields:
        getters.append(bound.GetterSpec(f.path, f.path, "synthetic-getter-v1"))
        for i in range(1, f.alias_multiplicity):
            getters.append(bound.GetterSpec(f.path + ".copy_" + str(i), f.path, "synthetic-getter-v1"))
    return codec.synthetic_certificate(fields=fields, getters=tuple(getters),
                                       retention=bound.Retention("audit", "synthetic-retention-v1", history),
                                       depth_staging=bound.DepthStaging(61) if depth is None else depth,
                                       reserved_bytes=reserve)


def _json(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("ascii")


def test_closed_synthetic_codec_has_independent_npy_zip_json_witness():
    c = _certificate()
    decision = bound.guard_output_bound(c)
    assert decision.status == "SYNTHETIC_OUTPUT_BOUND_ADMITTED"
    assert decision.complete_public_schema_bound and not decision.actual_source_certified
    assert decision.actual_source_cases_status == "SIX_CASES_HELD"
    assert decision.native_execution == "NOT_AUTHORIZED"
    assert decision.internal_trace_coverage == "UNAVAILABLE_NOT_EXPORTED"
    fields = {f.path: f for f in c.fields}
    header, specs, members = {}, {}, {}
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_STORED, allowZip64=False) as archive:
        for getter in c.getters:
            f = fields[getter.field_path]
            if f.kind == "array":
                name = "native__a" + str(len(specs)).zfill(4)
                # Independent construction of the closed NPY1 wire specification.
                text = ("{'descr': %r, 'fortran_order': False, 'shape': %r, }" % (f.dtype, f.shape)).encode("ascii")
                text += b" " * ((-(10 + len(text) + 1)) % 64) + b"\n"
                npy = b"\x93NUMPY\x01\x00" + struct.pack("<H", len(text)) + text
                assert npy == codec.npy_header(f)
                data = bytes((i * 73) % 256 for i in range(f.byte_upper))
                members[name + ".npy"] = npy + data
                specs[name] = dict(dtype=f.dtype, shape=f.shape, fortran_order=False)
                archive.writestr(zipfile.ZipInfo(name + ".npy", (1980, 1, 1, 0, 0, 0)), npy + data)
                header[getter.path] = {"$array": name}
            elif f.kind == "strings":
                header[getter.path] = ["\x00" * f.strings.max_utf8_bytes]
            else:
                header[getter.path] = None if f.dtype == "null" else 2**64 - 1
    error = c.error_schema
    header["error"] = dict(schema=error.schema, code=max(error.codes, key=len), phase=max(error.phases, key=len),
                           committed_state=max(error.committed_states, key=len), intent_sha256="a" * 64,
                           message="\x00" * error.message.max_utf8_bytes)
    raw = stream.getvalue()
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        assert archive.comment == b"" and archive.namelist() == list(members)
        expanded = local = central = npy_bytes = 0
        for entry in archive.infolist():
            payload = archive.read(entry)
            assert payload == members[entry.filename]
            assert entry.compress_type == zipfile.ZIP_STORED and not entry.extra and not entry.comment
            assert not entry.flag_bits & (1 | 8)
            length = struct.unpack("<H", payload[8:10])[0]
            spec = ast.literal_eval(payload[10:10 + length].decode("ascii"))
            assert spec == {"descr": specs[entry.filename[:-4]]["dtype"],
                            "fortran_order": False, "shape": specs[entry.filename[:-4]]["shape"]}
            npy_bytes += 10 + length
            expanded += entry.file_size
            local += 30 + len(entry.filename)
            central += 46 + len(entry.filename)
        assert expanded == c.bounds.expanded_npy_bytes == c.bounds.npz_member_bytes
        assert npy_bytes == c.bounds.npy_header_bytes
        assert local == c.bounds.npz_local_header_bytes
        assert central + 22 == c.bounds.npz_directory_bytes
    assert len(raw) == c.bounds.archive_bytes == expanded + local + central + 22
    assert len(_json(header["error"])) == c.bounds.error_bytes
    assert len(_json(header)) == c.bounds.header_bytes
    manifest = codec.manifest_template(c, specs)
    for role, payload in (("header", _json(header)), ("arrays", raw)):
        manifest["payloads"][role] = dict(sha256=sha256(payload).hexdigest(), raw_bytes=len(payload),
                                         encoded_bytes=len(payload), codec="identity-v1")
    assert len(_json(manifest)) <= c.bounds.manifest_bytes
    assert len(raw) + len(_json(header)) == c.bounds.encoded_blob_bytes == c.bounds.raw_packet_bytes


def test_models_and_evidence_registry_are_immutable():
    c = _certificate()
    with pytest.raises(FrozenInstanceError):
        c.fields[0].byte_upper = 0
    with pytest.raises(TypeError):
        codec.TRUSTED_EMITTER_SCHEMAS["native"] = next(iter(codec.TRUSTED_EMITTER_SCHEMAS.values()))
    with pytest.raises(ValueError, match="immutable fields"):
        replace(c, fields=list(c.fields))


@pytest.mark.parametrize("attribute", ["request_sha256", "artifact_sha256", "descriptor_sha256"])
def test_identity_pin_drift_holds(attribute):
    c = _certificate()
    assert bound.guard_output_bound(replace(c, identity=replace(c.identity, **{attribute: "f" * 64}))).status == "HOLD_OUTPUT_BOUND"


@pytest.mark.parametrize("part", ["writer", "decoder", "packing_libraries", "result_schemas", "component_versions", "getter", "retention"])
def test_schema_retention_getter_and_codec_drift_holds(part):
    c = _certificate()
    if part in ("writer", "decoder", "packing_libraries"):
        value = bound.VersionPin("changed", "unproven-v2")
        changed = replace(c.identity.codec, **{part: (value,) if part == "packing_libraries" else value})
        c = replace(c, identity=replace(c.identity, codec=changed))
    elif part in ("result_schemas", "component_versions"):
        c = replace(c, identity=replace(c.identity, **{part: (bound.VersionPin("unknown", "v2"),)}))
    elif part == "getter":
        c = replace(c, getters=(replace(c.getters[0], schema_version="v2"),) + c.getters[1:])
    else:
        c = replace(c, retention=replace(c.retention, profile="score"))
    assert bound.guard_output_bound(c).status == "HOLD_OUTPUT_BOUND"


@pytest.mark.parametrize("term", tuple(bound.OutputBounds.__dataclass_fields__))
def test_unknown_or_forged_totals_are_not_codec_evidence(term):
    c = _certificate()
    for value in (None, 0):
        changed = replace(c, bounds=replace(c.bounds, **{term: value}))
        assert bound.guard_output_bound(changed).status == "HOLD_OUTPUT_BOUND"


@pytest.mark.parametrize("missing", ["dtype", "shape", "count_upper", "derivation", "validity_mask", "byte_upper"])
def test_unknown_field_proof_holds(missing):
    c = _certificate()
    c = replace(c, fields=(replace(c.fields[0], **{missing: None}),) + c.fields[1:])
    assert bound.guard_output_bound(c).status == "HOLD_OUTPUT_BOUND"


@pytest.mark.parametrize("mode", ["family", "getter", "alias", "mask", "error", "open_error", "unbounded_error", "sidecar"])
def test_incomplete_public_roster_masks_and_closed_error_schema_hold(mode):
    c = _certificate()
    if mode == "family":
        c = replace(c, fields=tuple(f for f in c.fields if f.component != "fees"))
    elif mode == "getter":
        c = replace(c, getters=c.getters[1:])
    elif mode in ("alias", "mask"):
        change = dict(alias_multiplicity=2) if mode == "alias" else dict(validity_mask="absent.mask")
        c = replace(c, fields=(replace(c.fields[0], **change),) + c.fields[1:])
    elif mode == "sidecar":
        c = replace(c, fields=tuple(replace(f, required=False) if f.component == "sidecars" else f for f in c.fields))
    else:
        error = None if mode == "error" else replace(c.error_schema, **(
            dict(closed=False) if mode == "open_error" else dict(message=bound.StringSchema(None))))
        c = replace(c, error_schema=error)
    assert bound.guard_output_bound(c).status == "HOLD_OUTPUT_BOUND"


def test_zero_arrays_and_aliases_still_cost_npy_zip_and_header_bytes():
    fields = _base_fields(0)
    one = _certificate(fields)
    two = _certificate((replace(fields[0], alias_multiplicity=2),) + fields[1:])
    assert one.bounds.array_bytes == two.bounds.array_bytes == 0
    assert two.bounds.array_count == one.bounds.array_count + 1
    assert two.bounds.expanded_npy_bytes > one.bounds.expanded_npy_bytes > 0
    assert two.bounds.archive_bytes > one.bounds.archive_bytes
    assert two.bounds.header_bytes > one.bounds.header_bytes
    assert bound.guard_output_bound(two).status == "SYNTHETIC_OUTPUT_BOUND_ADMITTED"


def test_256_array_boundary_counts_every_alias():
    fields = _base_fields(0)
    initial = _certificate(fields).bounds.array_count
    exact = _certificate((replace(fields[0], alias_multiplicity=257 - initial),) + fields[1:])
    over = _certificate((replace(fields[0], alias_multiplicity=258 - initial),) + fields[1:])
    assert exact.bounds.array_count == 256 and over.bounds.array_count == 257
    assert bound.guard_output_bound(exact).status == "SYNTHETIC_OUTPUT_BOUND_ADMITTED"
    assert "ARRAY_COUNT_EXCEEDED" in bound.guard_output_bound(over).reasons


def test_exact_packet_limit_and_independent_expanded_npy_limit():
    fields = _base_fields(0)
    seed = _certificate((_array(fields[0].path, "balances", (bound.MAX_BYTES - 8192,), "|u1"),) + fields[1:])
    size = seed.fields[0].byte_upper + bound.MAX_BYTES - seed.bounds.raw_packet_bytes
    exact = _certificate((_array(fields[0].path, "balances", (size,), "|u1"),) + fields[1:])
    over = _certificate((_array(fields[0].path, "balances", (size + 1,), "|u1"),) + fields[1:])
    assert exact.bounds.raw_packet_bytes == bound.MAX_BYTES
    assert bound.guard_output_bound(exact).status == "SYNTHETIC_OUTPUT_BOUND_ADMITTED"
    assert "RAW_PACKET_BYTES_EXCEEDED" in bound.guard_output_bound(over).reasons
    raw_fits = _certificate((_array(fields[0].path, "balances", (bound.MAX_BYTES,), "|u1"),) + fields[1:])
    assert raw_fits.bounds.array_bytes == bound.MAX_BYTES
    assert "EXPANDED_NPY_BYTES_EXCEEDED" in bound.guard_output_bound(raw_fits).reasons
    assert raw_fits.bounds.encoded_blob_bytes == raw_fits.bounds.raw_packet_bytes


@pytest.mark.parametrize("which", ["header", "manifest", "reserve"])
def test_separate_header_manifest_and_emergency_reserve_limits(which):
    fields = _base_fields()
    if which == "header":
        fields = tuple(_strings(f.path, f.component, bound.MAX_HEADER) if f.component == "issues" else f for f in fields)
    elif which == "manifest":
        fields = (replace(fields[0], derivation="x" * bound.MAX_HEADER),) + fields[1:]
    c = _certificate(fields, reserve=bound.RESERVE_BYTES - (which == "reserve"))
    expected = {"header": "JSON_HEADER_BYTES_EXCEEDED", "manifest": "MANIFEST_BYTES_EXCEEDED",
                "reserve": "EMERGENCY_RESERVE_INSUFFICIENT"}[which]
    assert expected in bound.guard_output_bound(c).reasons
    assert (bound.MAX_BYTES, bound.MAX_ARRAYS, bound.MAX_HEADER, bound.RESERVE_BYTES) == (4194304, 256, 262144, 9175040)


@pytest.mark.parametrize("fills,status", [(61, "DEPTH_STAGING_BOUND_FITS"), (62, "REJECT_DEPTH_STAGING_BOUND"),
                                          (None, "HOLD_DEPTH_STAGING_PROOF")])
def test_depth_61_62_obligation_does_not_claim_rollback_or_native_preflight(fills, status):
    depth = bound.DepthStaging(fills)
    decision = bound.guard_depth_staging(depth)
    assert decision.status == status and decision.maximum_operations == 62
    assert decision.earlier_financial_state_may_be_committed and not decision.actual_preflight_proven
    output = bound.guard_output_bound(_certificate(depth=depth))
    assert output.status == {61: "SYNTHETIC_OUTPUT_BOUND_ADMITTED", 62: "REJECT_OUTPUT_BOUND", None: "HOLD_OUTPUT_BOUND"}[fills]


def test_requested_history_copies_count_and_unrequested_history_stays_null():
    c = _certificate()
    assert next(f for f in c.fields if f.component == "history").dtype == "null"
    assert bound.guard_output_bound(replace(c, retention=replace(c.retention, history_requested=True))).status == "HOLD_OUTPUT_BOUND"
    history = _array("result.history", "history", aliases=2)
    requested = _certificate(tuple(history if f.component == "history" else f for f in c.fields), history=True)
    assert requested.bounds.array_count == c.bounds.array_count + 2
    assert bound.guard_output_bound(requested).status == "SYNTHETIC_OUTPUT_BOUND_ADMITTED"


def test_generic_retained_maximum_rejects_bound_without_measuring_source_output():
    fields = tuple(replace(f, shape=(65536,) + f.shape[1:], count_upper=65536,
                           byte_upper=f.byte_upper // 2 * 65536) if f.component == "liquidity" else f
                   for f in _base_fields())
    assert sum(f.byte_upper for f in fields if f.component == "liquidity") == 4_325_376
    c = _certificate(fields)
    assert "ARRAY_BYTES_EXCEEDED" in bound.guard_output_bound(c).reasons
    actual = replace(c, identity=replace(c.identity, proof_kind="actual_source"))
    assert bound.guard_output_bound(actual).status == "HOLD_OUTPUT_BOUND"


def test_actual_source_and_copied_synthetic_identifiers_always_hold():
    c = _certificate()
    for proof_kind in ("actual_source", "unverified"):
        for totals in (c.bounds, bound.OutputBounds(**dict.fromkeys(asdict(c.bounds), 0))):
            actual = replace(c, identity=replace(c.identity, proof_kind=proof_kind), bounds=totals)
            decision = bound.guard_output_bound(actual)
            assert decision.status == "HOLD_OUTPUT_BOUND" and not decision.complete_public_schema_bound
            assert "ACTUAL_SOURCE_ALWAYS_HELD_NO_TRUSTED_EMITTER" in decision.reasons
            assert decision.actual_source_cases_status == "SIX_CASES_HELD"


def test_packets_financial_guard_never_promotes_synthetic_or_integer_declarations():
    from tools.q121_runtime.limited165 import packets

    c = _certificate()
    assert bound.guard_output_bound(c).status == "SYNTHETIC_OUTPUT_BOUND_ADMITTED"
    declared = dict(array_bytes=1, array_count=1, archive_bytes=128, expanded_archive_bytes=128,
                    header_bytes=128, encoded_bytes=256, complete_schema=True, reserved_bytes=bound.RESERVE_BYTES)
    for arguments in (declared, dict(certificate=c), dict(declared, certificate=c)):
        result = packets.admit_output_bound(**arguments)
        assert result["status"] == "HOLD_OUTPUT_BOUND"
        assert result["complete_output_bound"] is False and result["actual_source_certified"] is False
        assert result["declared_integer_limits_fit"] == ("array_bytes" in arguments)
    assert packets.admit_output_bound(certificate=c)["certificate_status"] == "SYNTHETIC_OUTPUT_BOUND_ADMITTED"
    over = _certificate(reserve=bound.RESERVE_BYTES - 1)
    assert packets.admit_output_bound(certificate=over)["status"] == "REJECT_OUTPUT_BOUND"


@pytest.mark.parametrize("value", [True, -1, 1.0])
def test_non_integer_or_negative_counts_cannot_be_proof(value):
    with pytest.raises(ValueError):
        replace(_base_fields()[0], count_upper=value)
    with pytest.raises(ValueError):
        bound.OutputBounds(array_bytes=value)


def test_live_reflective_getter_is_never_touched_or_certified():
    class LiveGetter:
        @property
        def native(self):
            raise AssertionError("no live getter permitted")

    with pytest.raises(ValueError, match="typed certificate required"):
        bound.guard_output_bound(LiveGetter())
