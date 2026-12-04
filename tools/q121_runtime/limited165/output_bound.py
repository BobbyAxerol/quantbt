"""Pure full-public-output declarations; no account, reflective getter or I/O.

Only the closed synthetic codec in output_codec has schema evidence. Its byte
proof is NOT evidence about a native result, a source descriptor or disk custody.
The production reflective packets writer/decoder is deliberately unregistered.
Parent integration must establish an artifact-bound emitter/error schema, exact
packing/decoder evidence and a pre-mutation gate before admitting any source case.
Unavailable internal scheduler/source trace is not part of public-result proof.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from types import MappingProxyType
from typing import Literal

SCHEMA = "quantbt.q121165.full_output_bound.v1"
MAX_BYTES = 4 * 1024**2
MAX_ARRAYS = 256
MAX_HEADER = 256 * 1024
RESERVE_BYTES = 9_175_040
DEPTH_STAGING_OPERATIONS = 62
PUBLIC_COMPONENTS = (
    "balances", "positions", "postings", "fees", "orders", "reservations",
    "exchange_reports", "account_reports", "delivery", "carry", "product",
    "liquidity", "counters", "definitions", "metadata", "issues", "history",
    "sidecars",
)
NO_MASK = "NOT_APPLICABLE"
_ITEMSIZE = MappingProxyType({
    "|b1": 1, "|i1": 1, "|u1": 1, "<i2": 2, "<u2": 2,
    "<i4": 4, "<u4": 4, "<i8": 8, "<u8": 8, "<f4": 4, "<f8": 8,
})
_SCALAR_BYTES = MappingProxyType({"u64": 20, "i64": 20, "bool": 5, "f64": 32, "null": 4})


def _need(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError("full output bound: " + message)


def _text(value: object) -> bool:
    return type(value) is str and bool(value) and value.isascii()


def _natural(value: object, *, unknown: bool = True) -> bool:
    return (unknown and value is None) or (type(value) is int and 0 <= value <= 2**63 - 1)


def _pin(value: object) -> bool:
    return type(value) is str and len(value) == 64 and all(c in "0123456789abcdef" for c in value)


def _tuple(value: object, cls: type) -> bool:
    return type(value) is tuple and all(type(item) is cls for item in value)


@dataclass(frozen=True, slots=True)
class VersionPin:
    name: str
    version: str

    def __post_init__(self) -> None:
        _need(_text(self.name) and _text(self.version), "named version pin required")


@dataclass(frozen=True, slots=True)
class CodecIdentity:
    writer: VersionPin
    decoder: VersionPin
    packing_libraries: tuple[VersionPin, ...]

    def __post_init__(self) -> None:
        _need(type(self.writer) is VersionPin and type(self.decoder) is VersionPin,
              "writer and decoder pins required")
        _need(_tuple(self.packing_libraries, VersionPin) and bool(self.packing_libraries),
              "exact packing specification/library pins required")
        _need(len({p.name for p in self.packing_libraries}) == len(self.packing_libraries),
              "duplicate packing library")


@dataclass(frozen=True, slots=True)
class OutputIdentity:
    request_sha256: str
    artifact_sha256: str
    descriptor_sha256: str
    emitter_schema: str
    result_schemas: tuple[VersionPin, ...]
    component_versions: tuple[VersionPin, ...]
    codec: CodecIdentity
    proof_kind: Literal["unverified", "synthetic_test", "actual_source"] = "unverified"

    def __post_init__(self) -> None:
        _need(all(_pin(v) for v in (self.request_sha256, self.artifact_sha256, self.descriptor_sha256)),
              "request/artifact/descriptor SHA-256 pins required")
        _need(_text(self.emitter_schema) and type(self.codec) is CodecIdentity, "emitter/codec identity required")
        for pins in (self.result_schemas, self.component_versions):
            _need(_tuple(pins, VersionPin) and bool(pins), "immutable result/component version roster required")
            _need(len({p.name for p in pins}) == len(pins), "duplicate version pin")
        _need(self.proof_kind in ("unverified", "synthetic_test", "actual_source"), "unknown proof kind")


@dataclass(frozen=True, slots=True)
class Retention:
    profile: str
    schema_version: str
    history_requested: bool

    def __post_init__(self) -> None:
        _need(_text(self.profile) and _text(self.schema_version) and type(self.history_requested) is bool,
              "explicit retention/history policy required")


@dataclass(frozen=True, slots=True)
class StringSchema:
    max_utf8_bytes: int | None
    enum: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        _need(_natural(self.max_utf8_bytes) and _tuple(self.enum, str), "bounded string schema required")
        _need(len(set(self.enum)) == len(self.enum), "duplicate string enum")
        if self.max_utf8_bytes is not None:
            _need(all(len(s.encode("utf-8")) <= self.max_utf8_bytes for s in self.enum),
                  "string enum exceeds UTF-8 bound")


@dataclass(frozen=True, slots=True)
class FieldBound:
    """byte_upper is one occurrence, before alias copies and container overhead.

    Array shape is an upper shape; count_upper equals its first dimension (one
    for a scalar array). Strings are JSON lists; scalar fields are single values.
    Optional values still budget their full present representation or JSON null.
    An explicit NO_MASK is distinct from an unknown mask (None).
    """
    path: str
    component: str
    kind: Literal["array", "strings", "scalar"]
    dtype: str | None
    shape: tuple[int | None, ...] | None
    strings: StringSchema | None
    count_upper: int | None
    derivation: str | None
    validity_mask: str | None
    alias_multiplicity: int
    byte_upper: int | None
    required: bool

    def __post_init__(self) -> None:
        _need(_text(self.path) and not self.path.startswith("$"), "plain ASCII field path required")
        _need(self.component in PUBLIC_COMPONENTS and self.kind in ("array", "strings", "scalar"),
              "unknown public field family/kind")
        _need(_natural(self.count_upper) and _natural(self.byte_upper), "invalid field count/bytes")
        _need(_natural(self.alias_multiplicity, unknown=False) and self.alias_multiplicity >= 1,
              "positive alias multiplicity required")
        _need(type(self.required) is bool, "required/optional status required")
        _need(self.derivation is None or _text(self.derivation), "invalid derivation")
        _need(self.validity_mask is None or _text(self.validity_mask), "invalid validity mask")
        if self.kind == "array":
            _need(self.dtype is None or self.dtype in _ITEMSIZE, "unbounded/object/unsupported array dtype")
            _need(self.shape is None or (type(self.shape) is tuple and len(self.shape) <= 8
                                        and all(_natural(d) for d in self.shape)), "invalid immutable shape")
            _need(self.strings is None, "array cannot have a string schema")
            if self.shape is not None and all(d is not None for d in self.shape) and self.count_upper is not None:
                _need(self.count_upper == (self.shape[0] if self.shape else 1), "array count/shape disagree")
        elif self.kind == "strings":
            _need(self.dtype is None and self.shape is None
                  and (self.strings is None or type(self.strings) is StringSchema), "invalid string layout")
        else:
            _need(self.dtype is None or self.dtype in _SCALAR_BYTES, "unknown scalar schema")
            _need(self.shape == () and self.strings is None and self.count_upper in (None, 1),
                  "scalar shape/count disagree")


@dataclass(frozen=True, slots=True)
class GetterSpec:
    path: str
    field_path: str
    schema_version: str

    def __post_init__(self) -> None:
        _need(all(_text(v) for v in (self.path, self.field_path, self.schema_version)), "getter version/path required")
        _need(not self.path.startswith("$"), "tagged getter path forbidden")


@dataclass(frozen=True, slots=True)
class ClosedErrorSchema:
    schema: str
    artifact_sha256: str
    codes: tuple[str, ...]
    phases: tuple[str, ...]
    committed_states: tuple[str, ...]
    message: StringSchema
    closed: bool

    def __post_init__(self) -> None:
        _need(_text(self.schema) and _pin(self.artifact_sha256), "error schema/artifact identity required")
        for values in (self.codes, self.phases, self.committed_states):
            _need(_tuple(values, str) and bool(values) and all(_text(s) for s in values)
                  and len(set(values)) == len(values), "closed error enum required")
        _need(type(self.message) is StringSchema and type(self.closed) is bool, "typed closed error policy required")


@dataclass(frozen=True, slots=True)
class DepthStaging:
    nonzero_fills_upper: int | None
    reservation_release_operations_upper: int | None = 1
    other_operations_upper: int | None = 0

    def __post_init__(self) -> None:
        _need(all(_natural(v) for v in (self.nonzero_fills_upper,
                                      self.reservation_release_operations_upper,
                                      self.other_operations_upper)), "invalid depth staging count")


@dataclass(frozen=True, slots=True)
class DepthStagingDecision:
    status: str
    operation_upper: int | None
    maximum_operations: int = DEPTH_STAGING_OPERATIONS
    earlier_financial_state_may_be_committed: bool = True
    actual_preflight_proven: bool = False


def guard_depth_staging(bound: DepthStaging) -> DepthStagingDecision:
    """Declared arithmetic only: 61 fills + release fit; 62 + release do not.

    This does not prove a source sweep's fill count or undo prior acceptance.
    Native preflight/current-event atomicity and prior-state custody remain due.
    """
    _need(type(bound) is DepthStaging, "typed depth staging obligation required")
    values = (bound.nonzero_fills_upper, bound.reservation_release_operations_upper, bound.other_operations_upper)
    if any(v is None for v in values):
        return DepthStagingDecision("HOLD_DEPTH_STAGING_PROOF", None)
    total = sum(values)
    return DepthStagingDecision("DEPTH_STAGING_BOUND_FITS" if total <= DEPTH_STAGING_OPERATIONS
                                else "REJECT_DEPTH_STAGING_BOUND", total)


@dataclass(frozen=True, slots=True)
class OutputBounds:
    array_bytes: int | None = None
    array_count: int | None = None
    npy_header_bytes: int | None = None
    expanded_npy_bytes: int | None = None
    npz_member_bytes: int | None = None
    npz_local_header_bytes: int | None = None
    npz_directory_bytes: int | None = None
    archive_bytes: int | None = None
    header_bytes: int | None = None
    manifest_bytes: int | None = None
    encoded_blob_bytes: int | None = None
    raw_packet_bytes: int | None = None
    error_bytes: int | None = None

    def __post_init__(self) -> None:
        _need(all(v is None or (type(v) is int and v >= 0) for v in asdict(self).values()),
              "bounds must be nonnegative integers or unknown, never booleans")


@dataclass(frozen=True, slots=True)
class FullOutputBound:
    identity: OutputIdentity
    retention: Retention
    fields: tuple[FieldBound, ...]
    getters: tuple[GetterSpec, ...]
    error_schema: ClosedErrorSchema | None
    depth_staging: DepthStaging | None
    bounds: OutputBounds = field(default_factory=OutputBounds)
    reserved_bytes: int | None = None
    evidence_id: str | None = None
    schema: str = SCHEMA
    internal_trace_coverage: Literal["UNAVAILABLE_NOT_EXPORTED"] = "UNAVAILABLE_NOT_EXPORTED"

    def __post_init__(self) -> None:
        _need(self.schema == SCHEMA and self.internal_trace_coverage == "UNAVAILABLE_NOT_EXPORTED",
              "schema mismatch or fabricated internal trace coverage")
        _need(type(self.identity) is OutputIdentity and type(self.retention) is Retention,
              "typed identity/retention required")
        _need(_tuple(self.fields, FieldBound) and _tuple(self.getters, GetterSpec), "immutable fields/getters required")
        _need(len({f.path for f in self.fields}) == len(self.fields), "duplicate field path")
        _need(len({g.path for g in self.getters}) == len(self.getters), "duplicate getter path")
        _need(self.error_schema is None or type(self.error_schema) is ClosedErrorSchema, "typed error schema required")
        _need(self.depth_staging is None or type(self.depth_staging) is DepthStaging, "typed staging obligation required")
        _need(type(self.bounds) is OutputBounds and _natural(self.reserved_bytes), "invalid bounds/reserve")
        _need(self.evidence_id is None or _text(self.evidence_id), "invalid evidence identity")


def _gaps(c: FullOutputBound) -> tuple[str, ...]:
    gaps = []
    fields = {f.path: f for f in c.fields}
    if {f.component for f in c.fields} != set(PUBLIC_COMPONENTS):
        gaps.append("INCOMPLETE_PUBLIC_COMPONENT_COVERAGE")
    if not set(PUBLIC_COMPONENTS) <= {p.name for p in c.identity.component_versions}:
        gaps.append("INCOMPLETE_COMPONENT_VERSIONS")
    if {g.field_path for g in c.getters} != set(fields):
        gaps.append("GETTER_FIELD_ROSTER_MISMATCH")
    if any(g.path == "error" for g in c.getters):
        gaps.append("RESERVED_ERROR_PATH_COLLISION")
    for f in c.fields:
        getters = tuple(g for g in c.getters if g.field_path == f.path)
        if len(getters) != f.alias_multiplicity or f.path not in {g.path for g in getters}:
            gaps.append("ALIAS_ROSTER_MISMATCH:" + f.path)
        layout_unknown = (f.count_upper is None or f.dtype is None) if f.kind != "strings" else (
            f.strings is None or (f.strings.max_utf8_bytes is None and not f.strings.enum))
        if f.kind == "array":
            layout_unknown = layout_unknown or f.shape is None or any(d is None for d in f.shape)
        if layout_unknown or f.count_upper is None or f.byte_upper is None or not f.derivation or f.validity_mask is None:
            gaps.append("UNKNOWN_FIELD_PROOF:" + f.path)
        if f.validity_mask not in (None, NO_MASK):
            mask = fields.get(f.validity_mask)
            if (mask is None or f.kind != "array" or mask.kind != "array" or mask.dtype != "|b1"
                    or mask.shape not in (f.shape, (f.count_upper,)) or mask.count_upper != f.count_upper):
                gaps.append("VALIDITY_MASK_MISMATCH:" + f.path)
        if f.component == "history":
            absent = f.kind == "scalar" and f.dtype == "null" and f.required
            if absent == c.retention.history_requested:
                gaps.append("HISTORY_POLICY_MISMATCH")
        if f.component == "sidecars" and not f.required:
            gaps.append("PROVENANCE_SIDECAR_NOT_REQUIRED")
    error = c.error_schema
    if (error is None or not error.closed or error.artifact_sha256 != c.identity.artifact_sha256
            or (error.message.max_utf8_bytes is None and not error.message.enum)):
        gaps.append("CLOSED_ARTIFACT_BOUND_ERROR_SCHEMA_REQUIRED")
    if c.depth_staging is None:
        gaps.append("DEPTH_STAGING_OBLIGATION_MISSING")
    elif guard_depth_staging(c.depth_staging).operation_upper is None:
        gaps.append("DEPTH_STAGING_COUNT_UNKNOWN")
    if c.reserved_bytes is None:
        gaps.append("RESERVE_INVENTORY_UNKNOWN")
    return tuple(gaps)


@dataclass(frozen=True, slots=True)
class OutputBoundDecision:
    status: Literal["HOLD_OUTPUT_BOUND", "REJECT_OUTPUT_BOUND", "SYNTHETIC_OUTPUT_BOUND_ADMITTED"]
    evidence_status: Literal["UNVERIFIED", "VERIFIED_SYNTHETIC_CODEC_SPEC"]
    reasons: tuple[str, ...]
    bounds: OutputBounds
    complete_public_schema_bound: bool
    actual_source_certified: bool = field(default=False, init=False)
    actual_source_cases_status: str = field(default="SIX_CASES_HELD", init=False)
    internal_trace_coverage: str = field(default="UNAVAILABLE_NOT_EXPORTED", init=False)
    native_execution: str = field(default="NOT_AUTHORIZED", init=False)
    max_packet_bytes: int = field(default=MAX_BYTES, init=False)
    max_header_bytes: int = field(default=MAX_HEADER, init=False)
    max_arrays: int = field(default=MAX_ARRAYS, init=False)
    required_reserve_bytes: int = field(default=RESERVE_BYTES, init=False)


def guard_output_bound(c: FullOutputBound) -> OutputBoundDecision:
    """Unknown proof holds; a verified over-cap *schema bound* rejects admission.

    Rejection says the domain's bound cannot certify fit, NOT that an actual
    source output was measured oversized. No actual emitter is trusted this turn.
    Unexpected getter/extension/error/codec failures remain uncertified custody
    failures, not successful complete capture, truncation or automatic retries.
    """
    _need(type(c) is FullOutputBound, "typed certificate required; caller totals are not evidence")
    gaps = list(_gaps(c))
    # Actual-source declarations ALWAYS HOLD this turn, even if all supplied
    # totals fit or a caller copies the synthetic evidence/artifact identifiers.
    if c.identity.proof_kind != "synthetic_test":
        return OutputBoundDecision("HOLD_OUTPUT_BOUND", "UNVERIFIED",
                                   tuple(gaps) + ("ACTUAL_SOURCE_ALWAYS_HELD_NO_TRUSTED_EMITTER",), c.bounds, False)
    # Late import keeps the shared typed model independent of codec derivation.
    from .output_codec import derive_synthetic_bounds, synthetic_evidence_matches

    trusted = synthetic_evidence_matches(c)
    if not trusted:
        gaps.append("TRUSTED_EMITTER_SCHEMA_EVIDENCE_MISSING")
    derived = derive_synthetic_bounds(c) if trusted and not gaps else OutputBounds()
    if trusted and not gaps:
        if any(value is None for value in asdict(derived).values()):
            gaps.append("UNKNOWN_CODEC_DERIVATION_TERM")
        elif c.bounds != derived:
            gaps.append("BOUND_TOTALS_NOT_DERIVED_FROM_CODEC_SPEC")
    if gaps:
        return OutputBoundDecision("HOLD_OUTPUT_BOUND", "UNVERIFIED", tuple(gaps), c.bounds, False)
    limits = (
        ("ARRAY_BYTES", derived.array_bytes, MAX_BYTES), ("ARRAY_COUNT", derived.array_count, MAX_ARRAYS),
        ("NPY_HEADER_BYTES", derived.npy_header_bytes, MAX_BYTES),
        ("EXPANDED_NPY_BYTES", derived.expanded_npy_bytes, MAX_BYTES),
        ("NPZ_MEMBER_BYTES", derived.npz_member_bytes, MAX_BYTES),
        ("NPZ_LOCAL_HEADER_BYTES", derived.npz_local_header_bytes, MAX_BYTES),
        ("NPZ_DIRECTORY_BYTES", derived.npz_directory_bytes, MAX_BYTES),
        ("ARCHIVE_BYTES", derived.archive_bytes, MAX_BYTES), ("JSON_HEADER_BYTES", derived.header_bytes, MAX_HEADER),
        ("MANIFEST_BYTES", derived.manifest_bytes, MAX_HEADER),
        ("ENCODED_BLOB_BYTES", derived.encoded_blob_bytes, MAX_BYTES),
        ("RAW_PACKET_BYTES", derived.raw_packet_bytes, MAX_BYTES), ("ERROR_BYTES", derived.error_bytes, MAX_HEADER),
    )
    exceeded = [name + "_EXCEEDED" for name, value, maximum in limits if value > maximum]
    if c.reserved_bytes < RESERVE_BYTES:
        exceeded.append("EMERGENCY_RESERVE_INSUFFICIENT")
    if guard_depth_staging(c.depth_staging).status == "REJECT_DEPTH_STAGING_BOUND":
        exceeded.append("DEPTH_STAGING_BOUND_EXCEEDED")
    return OutputBoundDecision("REJECT_OUTPUT_BOUND" if exceeded else "SYNTHETIC_OUTPUT_BOUND_ADMITTED",
                               "VERIFIED_SYNTHETIC_CODEC_SPEC", tuple(exceeded), derived, True)
