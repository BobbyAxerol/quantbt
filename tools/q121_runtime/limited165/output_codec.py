"""Closed synthetic codec specification and conditional byte derivation only.

No live getter, retained payload, native result or filesystem is accessed. The
test-only wire witness uses this NPY1/ZIP-STORE/ASCII-JSON contract. It is not the
reflective packets codec and does not certify any financial/source output.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, replace
from hashlib import sha256
import json
from math import prod
from types import MappingProxyType

from .output_bound import (
    SCHEMA, PUBLIC_COMPONENTS, ClosedErrorSchema, CodecIdentity, DepthStaging,
    FieldBound, FullOutputBound, GetterSpec, OutputBounds, OutputIdentity,
    RESERVE_BYTES, Retention, StringSchema, VersionPin, _ITEMSIZE, _SCALAR_BYTES,
    _gaps, _need,
)

SYNTHETIC_EMITTER = "quantbt.q121165.synthetic.closed_emitter.v1"
SYNTHETIC_CODEC = "quantbt.q121165.synthetic.npy1.zip_stored.json_ascii.v1"


def _json(value: object) -> bytes:
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("ascii")


def _digest(value: object) -> str:
    return sha256(_json(value)).hexdigest()


def _object_bytes(items: tuple[tuple[str, int], ...]) -> int:
    return 2 + sum(len(_json(key)) + 1 + size for key, size in items) + max(0, len(items) - 1)


def string_json_bytes(strings: StringSchema) -> int | None:
    if strings.enum:
        return max(len(_json(s)) for s in strings.enum)
    # Every UTF-8 byte costs at most six ASCII JSON bytes, including controls.
    return None if strings.max_utf8_bytes is None else 2 + 6 * strings.max_utf8_bytes


def field_bytes(f: FieldBound) -> int | None:
    """One occurrence; arrays exclude NPY/NPZ framing, strings include JSON []."""
    if f.count_upper is None:
        return None
    if f.kind == "array":
        if f.dtype is None or f.shape is None or any(d is None for d in f.shape):
            return None
        return prod(f.shape) * _ITEMSIZE[f.dtype]
    if f.kind == "strings":
        item = None if f.strings is None else string_json_bytes(f.strings)
        return None if item is None else 2 + f.count_upper * item + max(0, f.count_upper - 1)
    return _SCALAR_BYTES.get(f.dtype)


def npy_header(f: FieldBound) -> bytes:
    """Exact synthetic NPY v1 header for independent pure codec witnesses."""
    _need(type(f) is FieldBound and f.kind == "array" and field_bytes(f) is not None,
          "known array layout required for NPY header")
    text = ("{'descr': '" + f.dtype + "', 'fortran_order': False, 'shape': "
            + repr(f.shape) + ", }").encode("ascii")
    padding = (-(10 + len(text) + 1)) % 64
    header = text + b" " * padding + b"\n"
    _need(len(header) <= 65535, "synthetic NPY1 header length exceeded")
    return b"\x93NUMPY\x01\x00" + len(header).to_bytes(2, "little") + header


@dataclass(frozen=True, slots=True)
class CodecEvidence:
    evidence_id: str
    emitter_schema: str
    artifact_sha256: str
    codec: CodecIdentity
    proof_kind: str = "synthetic_test"
    reference_preservation: bool = False
    actual_source_certified: bool = False


# Code-owned wire specifications, not assertions about installed packing libs.
# ZIP records have fixed 30/46/22-byte headers, ASCII names, no extras/comments,
# data descriptors or ZIP64. Blobs are identity encoded, never gzip/DEFLATE.
_CODEC = CodecIdentity(
    VersionPin("closed_synthetic_writer", SYNTHETIC_CODEC),
    VersionPin("closed_synthetic_decoder", SYNTHETIC_CODEC),
    (VersionPin("NPY", "1.0-C-LE-align64"), VersionPin("ZIP", "STORE-32-no-extras-v1"),
     VersionPin("JSON", "ascii-compact-finite-v1"), VersionPin("blob", "identity-v1")),
)
_ARTIFACT = _digest({"emitter": SYNTHETIC_EMITTER, "codec": asdict(_CODEC)})
_ERROR = ClosedErrorSchema(
    "quantbt.q121165.synthetic.closed_error.v1", _ARTIFACT,
    ("OK", "PREFLIGHT_REJECT", "CURRENT_EVENT_REJECT", "COMMITTED_OUTPUT_INCOMPLETE"),
    ("pre_mutation", "current_event", "after_dispatch"),
    ("NO_MUTATION", "CURRENT_EVENT_ROLLED_BACK", "EARLIER_STATE_COMMITTED", "COMMITTED_OUTPUT_INCOMPLETE"),
    StringSchema(128), True,
)
TRUSTED_EMITTER_SCHEMAS = MappingProxyType({
    SYNTHETIC_EMITTER: CodecEvidence(SYNTHETIC_CODEC, SYNTHETIC_EMITTER, _ARTIFACT, _CODEC),
})


def descriptor(c: FullOutputBound) -> dict:
    return dict(schema=c.schema, emitter=c.identity.emitter_schema,
                result_schemas=[asdict(p) for p in c.identity.result_schemas],
                component_versions=[asdict(p) for p in c.identity.component_versions],
                codec=asdict(c.identity.codec), retention=asdict(c.retention),
                fields=[asdict(f) for f in c.fields], getters=[asdict(g) for g in c.getters],
                error_schema=None if c.error_schema is None else asdict(c.error_schema),
                depth_staging=None if c.depth_staging is None else asdict(c.depth_staging),
                internal_trace_coverage=c.internal_trace_coverage)


def synthetic_evidence_matches(c: FullOutputBound) -> bool:
    evidence = TRUSTED_EMITTER_SCHEMAS.get(c.identity.emitter_schema)
    pin = _digest(descriptor(c))
    return (evidence is not None and c.identity.proof_kind == "synthetic_test"
            and c.identity.codec == evidence.codec and c.identity.artifact_sha256 == evidence.artifact_sha256
            and c.error_schema == _ERROR and c.evidence_id == evidence.evidence_id
            and c.identity.result_schemas == (VersionPin("public_result", "synthetic-flat-paths-v1"),)
            and c.identity.component_versions == tuple(VersionPin(n, "synthetic-v1") for n in PUBLIC_COMPONENTS)
            and c.identity.descriptor_sha256 == pin
            and c.identity.request_sha256 == _digest(dict(kind="DECLARED_SYNTHETIC_CODEC_DOMAIN", descriptor=pin)))


def error_bytes(error: ClosedErrorSchema) -> int | None:
    message = string_json_bytes(error.message)
    if message is None:
        return None
    return _object_bytes((
        ("schema", len(_json(error.schema))),
        ("code", max(len(_json(s)) for s in error.codes)),
        ("phase", max(len(_json(s)) for s in error.phases)),
        ("committed_state", max(len(_json(s)) for s in error.committed_states)),
        ("intent_sha256", len(_json("0" * 64))), ("message", message),
    ))


def manifest_template(c: FullOutputBound, specs: dict) -> dict:
    """Worst-case reference slots; the complete declaration is not assumed free."""
    ref = dict(sha256="0" * 64, raw_bytes=2**64 - 1, encoded_bytes=2**64 - 1, codec="identity-v1")
    return dict(schema=SCHEMA, identity=asdict(c.identity), descriptor=descriptor(c),
                arrays=specs, payloads=dict(header=ref, arrays=ref))


def derive_synthetic_bounds(c: FullOutputBound) -> OutputBounds:
    """Conditional algebra only; caller integers confer no actual-source proof.

    Public fields are flat JSON path keys, arrays referenced by native__aNNNN.
    Each getter/alias is a separate NPY member, including zero-length arrays.
    The closed error object coexists with all available public/partial output.
    """
    _need(type(c) is FullOutputBound, "typed certificate required")
    if _gaps(c) or any(field_bytes(f) is None or field_bytes(f) != f.byte_upper for f in c.fields):
        return OutputBounds()
    arrays = npy = local = directory = 0
    items, specs = [], {}
    fields = {f.path: f for f in c.fields}
    for getter in c.getters:
        f = fields[getter.field_path]
        if f.kind == "array":
            name = "native__a" + str(len(specs)).zfill(4)
            filename = name + ".npy"
            specs[name] = dict(dtype=f.dtype, shape=f.shape, fortran_order=False)
            arrays += f.byte_upper
            npy += len(npy_header(f))
            local += 30 + len(filename)
            directory += 46 + len(filename)
            value_bytes = len(_json({"$array": name}))
        else:
            value_bytes = f.byte_upper
        items.append((getter.path, max(value_bytes, 4) if not f.required else value_bytes))
    error = error_bytes(c.error_schema)
    header = _object_bytes(tuple(items) + (("error", error),))
    expanded = arrays + npy
    directory += 22  # An empty NPZ still has an end-of-central-directory record.
    archive = expanded + local + directory
    manifest = len(_json(manifest_template(c, specs)))
    return OutputBounds(arrays, len(specs), npy, expanded, expanded, local, directory,
                        archive, header, manifest, archive + header, archive + header, error)


def synthetic_certificate(*, fields: tuple[FieldBound, ...], getters: tuple[GetterSpec, ...],
                          retention: Retention, depth_staging: DepthStaging,
                          reserved_bytes: int = RESERVE_BYTES) -> FullOutputBound:
    """Bind a DECLARED codec domain, never an actual source request or result.

    A matching encoder must enforce the declared domain before emitting. No
    result/getter is inspected here; no financial/disk custody proof is made.
    """
    identity = OutputIdentity(
        "0" * 64, _ARTIFACT, "0" * 64, SYNTHETIC_EMITTER,
        (VersionPin("public_result", "synthetic-flat-paths-v1"),),
        tuple(VersionPin(name, "synthetic-v1") for name in PUBLIC_COMPONENTS), _CODEC, "synthetic_test",
    )
    c = FullOutputBound(identity, retention, fields, getters, _ERROR, depth_staging,
                        reserved_bytes=reserved_bytes, evidence_id=SYNTHETIC_CODEC)
    pin = _digest(descriptor(c))
    identity = replace(identity, descriptor_sha256=pin,
                       request_sha256=_digest(dict(kind="DECLARED_SYNTHETIC_CODEC_DOMAIN", descriptor=pin)))
    c = replace(c, identity=identity)
    return replace(c, bounds=derive_synthetic_bounds(c))
