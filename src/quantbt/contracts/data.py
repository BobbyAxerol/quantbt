"""Q121-02 bounded declarations, not provider or execution certification."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Mapping

from ._shared import (ContractError, canonical_json, content_digest, require_digest,
                      require_identifier, strict_json, timestamp_ns)


MAX_MINI_ROWS = 4096
MAX_MINI_BYTES = 1048576
MAX_DATA_LAYERS = 128
DATA_KINDS = (
    "ohlcv", "trade", "book_l2", "mark", "index", "fx", "fixing",
    "funding_rate", "funding_settlement", "borrow_rate", "borrow_capacity",
    "fee", "fill", "debt", "claim", "lifecycle", "risk_profile", "instrument_history",
)
CLOCK_ROLES = ("strategy_information", "financial_assessment", "valuation", "execution_observation")
OPENING_MODES = ("START_FLAT_BY_DESIGN", "RESTORE_CERTIFIED_SNAPSHOT", "REPLAY_PREFIX")


def _check(ok, code, field, message):
    if not ok:
        raise ContractError(code, field, message)


def _integer(value, field, minimum=0, maximum=2**63 - 1):
    _check(type(value) is int and minimum <= value <= maximum, "INVALID_BOUND", field,
           f"expected integer in [{minimum}, {maximum}]")


def _decimal(value, field):
    try:
        _check(not isinstance(value, str) or len(value) <= 128,
               "INVALID_NUMBER", field, "decimal text exceeds mini-consumer bound")
        result = Decimal(value) if isinstance(value, (str, Decimal, int)) and not isinstance(value, bool) else Decimal("NaN")
        _check(result.is_finite(), "INVALID_NUMBER", field, "expected finite exact decimal")
        _check(len(result.as_tuple().digits) <= 64 and abs(result.as_tuple().exponent) <= 36,
               "INVALID_NUMBER", field, "decimal exceeds mini-consumer precision/scale bound")
        return result
    except (InvalidOperation, ValueError) as error:
        raise ContractError("INVALID_NUMBER", field, "expected finite exact decimal") from error


def _scale(value, field):
    result = _decimal(value, field)
    _check(result > 0, "INVALID_SCALE", field, "expected strictly positive exact scale; no inferred conversion")
    return result


def _decode(cls, value, **converters):
    _check(isinstance(value, Mapping), "INVALID_SCHEMA", cls.__name__, "expected object")
    try:
        return cls(**{key: converters[key](item) if key in converters else item
                      for key, item in value.items()})
    except (TypeError, KeyError, AttributeError) as error:
        raise ContractError("INVALID_SCHEMA", cls.__name__, str(error)) from error


class _Spec:
    __slots__ = ()

    @property
    def fingerprint(self):
        return content_digest(self)

    def to_dict(self):
        return strict_json(canonical_json(self))


@dataclass(frozen=True, slots=True)
class DataIntervalV1(_Spec):
    """UTC-ns half-open interval; timezone-aware inputs normalize once."""

    start_ns: int
    end_ns: int

    def __post_init__(self):
        for name in ("start_ns", "end_ns"):
            object.__setattr__(self, name, timestamp_ns(getattr(self, name), name))
        _check(self.start_ns < self.end_ns, "INVALID_INTERVAL", "interval", "require start < end")


def _items(values, field, maximum=MAX_DATA_LAYERS):
    _check(isinstance(values, (tuple, list)) and len(values) <= maximum,
           "INVALID_BOUND", field, f"expected bounded array of at most {maximum} items")
    return tuple(values)


def _intervals(values):
    result = tuple(v if isinstance(v, DataIntervalV1) else _decode(DataIntervalV1, v)
                   for v in _items(values, "intervals", MAX_MINI_ROWS))
    _check(all(a.end_ns <= b.start_ns for a, b in zip(result, result[1:])),
           "INVALID_INTERVAL", "intervals", "require ordered nonoverlapping intervals")
    return result


@dataclass(frozen=True, slots=True)
class OpeningStateV1(_Spec):
    mode: str
    artifact_ref: str | None = None
    sha256: str | None = None
    certification_ref: str | None = None

    def __post_init__(self):
        require_identifier(self.mode, "opening_state.mode")
        _check(self.mode in OPENING_MODES,
               "OPENING_STATE_REQUIRED", "opening_state.mode", "warmup is not financial state")
        if self.mode != "START_FLAT_BY_DESIGN":
            for name in ("artifact_ref", "certification_ref"):
                require_identifier(getattr(self, name), f"opening_state.{name}")
            object.__setattr__(self, "sha256", require_digest(self.sha256, "opening_state.sha256"))
        else:
            _check(all(v is None for v in (self.artifact_ref, self.sha256, self.certification_ref)),
                   "INVALID_OPENING_STATE", "opening_state", "flat declaration must not imply restored state")


@dataclass(frozen=True, slots=True)
class DataLayerV1(_Spec):
    instrument_id: str
    kind: str
    unit: str
    role: str
    intervals: tuple[DataIntervalV1, ...]
    record_count: int
    max_staleness_ns: int
    observation: str
    representation: str
    gap_intervals: tuple[DataIntervalV1, ...] = ()
    sequence_policy: str = "not_applicable"
    sequence_scope: str | None = None
    starting_snapshot_ref: str | None = None
    min_levels: int = 0
    min_visible_size: Decimal = Decimal(0)
    size_unit: str | None = None
    size_region: str | None = None
    clock_role: str = "strategy_information"
    profile_id: str | None = None
    rate_basis: str | None = None
    timestamp_resolution_ns: int = 1
    update_semantics: str = "not_applicable"
    book_price_min: Decimal | None = None
    book_price_max: Decimal | None = None
    allow_negative_borrow_rate: bool = False
    base_asset_id: str | None = None
    quote_asset_id: str | None = None
    settlement_asset_id: str | None = None
    price_scale: Decimal = Decimal(1)
    quantity_scale: Decimal = Decimal(1)

    def __post_init__(self):
        for name in ("instrument_id", "kind", "unit", "role", "representation", "observation",
                     "clock_role", "sequence_policy", "update_semantics"):
            require_identifier(getattr(self, name), name)
        _check(self.kind in DATA_KINDS, "UNSUPPORTED_DATA_KIND", "kind", "unknown consumer kind")
        _check(self.clock_role in CLOCK_ROLES, "INVALID_CLOCK_ROLE", "clock_role", "explicit clock access role required")
        for name in ("base_asset_id", "quote_asset_id", "settlement_asset_id"):
            if getattr(self, name) is not None:
                require_identifier(getattr(self, name), name)
        for name in ("price_scale", "quantity_scale"):
            object.__setattr__(self, name, _scale(getattr(self, name), name))
        _check(self.kind == "ohlcv" or (self.base_asset_id is None and self.quote_asset_id is None
               and self.settlement_asset_id is None and self.price_scale == 1 and self.quantity_scale == 1),
               "INVALID_MARKET_UNIT_CONTEXT", "kind", "OHLCV asset/scale context cannot be attached to another data kind")
        object.__setattr__(self, "intervals", _intervals(self.intervals))
        object.__setattr__(self, "gap_intervals", _intervals(self.gap_intervals))
        _integer(self.record_count, "record_count", maximum=MAX_MINI_ROWS)
        _integer(self.max_staleness_ns, "max_staleness_ns")
        _integer(self.min_levels, "min_levels", maximum=MAX_MINI_ROWS)
        _integer(self.timestamp_resolution_ns, "timestamp_resolution_ns", 1)
        size = _decimal(self.min_visible_size, "min_visible_size")
        _check(size >= 0, "INVALID_BOUND", "min_visible_size", "negative size")
        object.__setattr__(self, "min_visible_size", size)
        _check(self.observation in ("observed", "modeled", "synthetic"),
               "INVALID_OBSERVATION", "observation", "declare data provenance")
        _check(self.sequence_policy in ("not_applicable", "snapshot_only", "contiguous"),
               "INVALID_SEQUENCE", "sequence_policy", "unknown policy")
        for name in ("sequence_scope", "starting_snapshot_ref", "size_unit", "size_region", "profile_id", "rate_basis"):
            if getattr(self, name) is not None:
                require_identifier(getattr(self, name), name)
        _check(self.kind not in ("funding_rate", "funding_settlement", "borrow_rate", "fee") or self.rate_basis is not None,
               "RATE_BASIS_REQUIRED", "rate_basis", "per-event, percent and annualized rates are not interchangeable")
        _check(type(self.allow_negative_borrow_rate) is bool,
               "INVALID_RATE_POLICY", "allow_negative_borrow_rate", "expected explicit boolean domain policy")
        _check(not self.allow_negative_borrow_rate or self.kind == "borrow_rate",
               "INVALID_RATE_POLICY", "allow_negative_borrow_rate", "signed borrow consent is not a funding, fee or capacity policy")
        for name in ("book_price_min", "book_price_max"):
            if getattr(self, name) is not None:
                object.__setattr__(self, name, _decimal(getattr(self, name), name))
        _check(self.book_price_min is None or self.book_price_max is None or self.book_price_min <= self.book_price_max,
               "INVALID_BOUND", "book_price_max", "price region is reversed")
        if self.kind == "book_l2":
            _check(self.size_unit is not None and self.size_region in ("bid", "ask", "both"),
                   "DEPTH_SCOPE_REQUIRED", "size_region", "declare size units and relevant side(s); both means minimum per side")
            _check(self.update_semantics in ("absolute_size", "not_applicable"),
                   "UNSUPPORTED_BOOK_SEMANTICS", "update_semantics", "mini consumer supports absolute level sizes only")
        else:
            _check(self.sequence_policy == "not_applicable" and self.sequence_scope is None and self.starting_snapshot_ref is None,
                   "INVALID_SEQUENCE", "sequence_policy", "sequence evidence belongs to book layers")
            _check(self.min_levels == 0 and size == 0 and self.size_unit is None and self.size_region is None
                   and self.book_price_min is None and self.book_price_max is None and self.update_semantics == "not_applicable",
                   "DEPTH_SCOPE_MISMATCH", "kind", "book evidence cannot certify a non-book layer")


@dataclass(frozen=True, slots=True)
class DataRequirementV1(_Spec):
    instrument_id: str
    kind: str
    unit: str
    role: str
    max_staleness_ns: int
    representation: str
    allowed_observations: tuple[str, ...] = ("observed",)
    min_levels: int = 0
    min_visible_size: Decimal = Decimal(0)
    size_unit: str | None = None
    size_region: str | None = None
    clock_role: str = "strategy_information"
    profile_id: str | None = None
    rate_basis: str | None = None
    book_price_min: Decimal | None = None
    book_price_max: Decimal | None = None
    allow_negative_borrow_rate: bool = False
    base_asset_id: str | None = None
    quote_asset_id: str | None = None
    settlement_asset_id: str | None = None
    price_scale: Decimal = Decimal(1)
    quantity_scale: Decimal = Decimal(1)

    def __post_init__(self):
        # Reuse numeric/unit validation without inventing economic conversions.
        layer = DataLayerV1(self.instrument_id, self.kind, self.unit, self.role, (), 0,
                            self.max_staleness_ns, "observed", self.representation,
                            min_levels=self.min_levels, min_visible_size=self.min_visible_size,
                            size_unit=self.size_unit, size_region=self.size_region,
                            clock_role=self.clock_role, profile_id=self.profile_id, rate_basis=self.rate_basis,
                            book_price_min=self.book_price_min, book_price_max=self.book_price_max,
                            allow_negative_borrow_rate=self.allow_negative_borrow_rate,
                            base_asset_id=self.base_asset_id, quote_asset_id=self.quote_asset_id,
                            settlement_asset_id=self.settlement_asset_id,
                            price_scale=self.price_scale, quantity_scale=self.quantity_scale)
        object.__setattr__(self, "min_visible_size", layer.min_visible_size)
        object.__setattr__(self, "book_price_min", layer.book_price_min)
        object.__setattr__(self, "book_price_max", layer.book_price_max)
        object.__setattr__(self, "price_scale", layer.price_scale)
        object.__setattr__(self, "quantity_scale", layer.quantity_scale)
        allowed = _items(self.allowed_observations, "allowed_observations", 3)
        for item in allowed:
            require_identifier(item, "allowed_observations")
        _check(bool(allowed) and all(v in ("observed", "modeled", "synthetic") for v in allowed),
               "INVALID_OBSERVATION", "allowed_observations", "explicit consent required")
        _check(len(set(allowed)) == len(allowed), "INVALID_OBSERVATION", "allowed_observations", "duplicate consent")
        object.__setattr__(self, "allowed_observations", allowed)


@dataclass(frozen=True, slots=True)
class DataCapabilityManifestV1(_Spec):
    dataset_id: str
    layers: tuple[DataLayerV1, ...]
    opening_state: OpeningStateV1
    rows_sha256: str
    row_count: int
    rules_basis: str = "historical_vintage"
    time_unit: str = "UTC-ns"
    schema: str = "quantbt.data_capability_manifest.v1"

    def __post_init__(self):
        for name in ("schema", "rules_basis", "time_unit"):
            require_identifier(getattr(self, name), name)
        _check(self.schema == "quantbt.data_capability_manifest.v1", "SCHEMA_VERSION", "manifest.schema", "unsupported version")
        require_identifier(self.dataset_id, "dataset_id")
        object.__setattr__(self, "rows_sha256", require_digest(self.rows_sha256, "rows_sha256"))
        _integer(self.row_count, "row_count", 1, MAX_MINI_ROWS)
        layers = tuple(v if isinstance(v, DataLayerV1) else _decode(DataLayerV1, v)
                       for v in _items(self.layers, "layers"))
        _check(bool(layers), "INVALID_MANIFEST", "layers", "at least one layer required")
        keys = [(v.instrument_id, v.kind, v.role) for v in layers]
        _check(len(keys) == len(set(keys)), "DUPLICATE_LAYER", "layers", "one declaration per instrument/kind/role")
        object.__setattr__(self, "layers", layers)
        _check(sum(v.record_count for v in layers) == self.row_count,
               "ROW_COUNT_MISMATCH", "layers.record_count", "layer counts must sum to total row count")
        if not isinstance(self.opening_state, OpeningStateV1):
            object.__setattr__(self, "opening_state", _decode(OpeningStateV1, self.opening_state))
        _check(self.time_unit == "UTC-ns", "TIME_UNIT_MISMATCH", "time_unit", "explicit UTC nanoseconds required")
        _check(self.rules_basis in ("historical_vintage", "current_rules_counterfactual"),
               "INVALID_RULES_BASIS", "rules_basis", "latest rules are counterfactual")

    @classmethod
    def from_dict(cls, value):
        return _decode(cls, value)


@dataclass(frozen=True, slots=True)
class DataCapabilityRequestV1(_Spec):
    interval: DataIntervalV1
    requirements: tuple[DataRequirementV1, ...]
    opening_state_mode: str
    fidelity: str = "bar_cost"
    warmup_ns: int = 0
    allow_current_rules_counterfactual: bool = False
    max_rows: int = 4096
    max_bytes: int = 1048576
    schema: str = "quantbt.data_capability_request.v1"
    knowledge_cutoff_ns: int | None = None

    def __post_init__(self):
        require_identifier(self.schema, "request.schema")
        require_identifier(self.opening_state_mode, "opening_state_mode")
        _check(self.schema == "quantbt.data_capability_request.v1", "SCHEMA_VERSION", "request.schema", "unsupported version")
        require_identifier(self.fidelity, "fidelity")
        if not isinstance(self.interval, DataIntervalV1):
            object.__setattr__(self, "interval", _decode(DataIntervalV1, self.interval))
        values = tuple(v if isinstance(v, DataRequirementV1) else _decode(DataRequirementV1, v)
                       for v in _items(self.requirements, "requirements"))
        _check(bool(values), "INVALID_REQUEST", "requirements", "at least one explicit requirement")
        keys = [(v.instrument_id, v.kind, v.role) for v in values]
        _check(len(set(keys)) == len(keys), "DUPLICATE_REQUIREMENT", "requirements", "one requirement per instrument/kind/role")
        object.__setattr__(self, "requirements", values)
        _integer(self.warmup_ns, "warmup_ns")
        timestamp_ns(self.interval.start_ns - self.warmup_ns, "warmup_start_ns")
        _integer(self.max_rows, "max_rows", 1, MAX_MINI_ROWS)
        _integer(self.max_bytes, "max_bytes", 1, MAX_MINI_BYTES)
        if self.knowledge_cutoff_ns is not None:
            object.__setattr__(self, "knowledge_cutoff_ns", timestamp_ns(self.knowledge_cutoff_ns, "knowledge_cutoff_ns"))
        _check(type(self.allow_current_rules_counterfactual) is bool, "INVALID_REQUEST", "allow_current_rules_counterfactual", "expected boolean")
        _check(self.opening_state_mode in OPENING_MODES,
               "OPENING_STATE_REQUIRED", "opening_state_mode", "explicit financial opening mode required")

    @classmethod
    def from_dict(cls, value):
        return _decode(cls, value)


@dataclass(frozen=True, slots=True)
class DataCapabilityWitnessV1(_Spec):
    manifest_fingerprint: str
    request_fingerprint: str
    matched_layers: tuple[tuple[str, str, str], ...]
    rules_basis: str
    scope: str = "DECLARED_DATA_CAPABILITIES_ONLY_NOT_EXECUTION_CERTIFICATION"

    def __post_init__(self):
        require_identifier(self.rules_basis, "rules_basis")
        require_identifier(self.scope, "scope")
        for name in ("manifest_fingerprint", "request_fingerprint"):
            object.__setattr__(self, name, require_digest(getattr(self, name), name))
        values = tuple(_items(v, "matched_layer", 3) for v in _items(self.matched_layers, "matched_layers"))
        _check(all(len(v) == 3 for v in values), "INVALID_SCHEMA", "matched_layers", "expected identity/kind/role triples")
        for value in values:
            for item in value:
                require_identifier(item, "matched_layers")
        object.__setattr__(self, "matched_layers", values)
        _check(self.rules_basis in ("historical_vintage", "current_rules_counterfactual"),
               "INVALID_RULES_BASIS", "rules_basis", "unknown rules basis")
        _check(self.scope == "DECLARED_DATA_CAPABILITIES_ONLY_NOT_EXECUTION_CERTIFICATION",
               "INVALID_SCOPE", "scope", "a declaration is not row or execution certification")


def preflight_data_capabilities(manifest: DataCapabilityManifestV1,
                                request: DataCapabilityRequestV1) -> DataCapabilityWitnessV1:
    """Fail closed; levels and visible size are independent bounded evidence."""
    _check(isinstance(manifest, DataCapabilityManifestV1) and isinstance(request, DataCapabilityRequestV1),
           "INVALID_SCHEMA", "preflight", "typed manifest and request required")
    _check(request.fidelity in ("bar_cost", "l2_replay"), "UNSUPPORTED_FIDELITY", "fidelity", "no queue-priority or venue-exact claim")
    _check(manifest.opening_state.mode == request.opening_state_mode, "OPENING_STATE_MISMATCH", "opening_state", "warmup cannot restore financial state")
    _check(manifest.rules_basis != "current_rules_counterfactual" or request.allow_current_rules_counterfactual,
           "COUNTERFACTUAL_CONSENT_REQUIRED", "rules_basis", "current rules are not historical evidence")
    _check(manifest.row_count <= request.max_rows, "ROW_LIMIT", "row_count", "bundle exceeds request budget")
    start, end = request.interval.start_ns - request.warmup_ns, request.interval.end_ns
    matched = []
    for need in request.requirements:
        field = f"layers[{need.instrument_id}/{need.kind}/{need.role}]"
        candidates = [v for v in manifest.layers if (v.instrument_id, v.kind) == (need.instrument_id, need.kind)]
        _check(bool(candidates), f"MISSING_{need.kind.upper()}", field, "required layer absent; never substitute zero or another price role")
        layer = next((v for v in candidates if v.role == need.role), None)
        _check(layer is not None, "ROLE_MISMATCH", field, "observation/assessment/valuation roles differ")
        _check(layer.record_count > 0, f"MISSING_{need.kind.upper()}", field, "empty layer is not explicit zero")
        _check(layer.unit == need.unit, "UNIT_MISMATCH", field + ".unit", "no inferred rate, capacity, FX or fixing conversion")
        if need.kind == "ohlcv":
            for name in ("base_asset_id", "quote_asset_id", "settlement_asset_id"):
                _check(getattr(need, name) is None or getattr(layer, name) == getattr(need, name),
                       "MARKET_ASSET_MISMATCH", field + "." + name, "requested opaque asset handle must match; no inference from unit strings")
            for name in ("price_scale", "quantity_scale"):
                _check(getattr(layer, name) == getattr(need, name), "MARKET_SCALE_MISMATCH", field + "." + name,
                       "declared exact scales must match; no implicit conversion")
        _check(layer.clock_role == need.clock_role, "CLOCK_ROLE_MISMATCH", field + ".clock_role", "assessment is not strategy availability")
        _check(layer.profile_id == need.profile_id, "PROFILE_MISMATCH", field + ".profile_id", "opaque profile handles must match exactly")
        _check(layer.rate_basis == need.rate_basis, "RATE_BASIS_MISMATCH", field + ".rate_basis", "rate basis is not a capacity or percent conversion")
        _check(layer.allow_negative_borrow_rate == need.allow_negative_borrow_rate,
               "NEGATIVE_BORROW_RATE_POLICY_MISMATCH", field + ".allow_negative_borrow_rate",
               "signed borrow data requires matching explicit producer and consumer domain consent")
        _check(layer.observation in need.allowed_observations and layer.representation == need.representation,
               "FIDELITY_CONSENT_REQUIRED", field, "provenance/representation requires explicit matching consent")
        cursor = start
        for interval in layer.intervals:
            if interval.start_ns <= cursor < interval.end_ns:
                cursor = interval.end_ns
        _check(cursor >= end, "COVERAGE_GAP", field + ".intervals", "required half-open interval including warmup not covered")
        _check(not any(v.start_ns < end and start < v.end_ns for v in layer.gap_intervals),
               "SEQUENCE_GAP" if need.kind == "book_l2" else "COVERAGE_GAP", field + ".gap_intervals", "gap invalidates affected interval")
        _check(layer.max_staleness_ns <= need.max_staleness_ns, "STALE_DATA", field + ".max_staleness_ns", "declared worst staleness exceeds tolerance")
        if need.kind == "book_l2":
            _check(layer.representation in ("snapshot", "incremental"), "UNSUPPORTED_FIDELITY", field, "sampled/derived books are not contiguous replay")
            expected = "contiguous" if layer.representation == "incremental" else "snapshot_only"
            _check(layer.sequence_policy == expected and (expected != "contiguous" or
                   bool(layer.sequence_scope and layer.starting_snapshot_ref and layer.update_semantics == "absolute_size")), "SEQUENCE_REQUIRED", field, "incremental replay requires scoped chain, absolute sizes and initial snapshot")
            _check(layer.min_levels >= need.min_levels, "INSUFFICIENT_LEVELS", field, "not enough distinct eligible levels")
            _check(layer.size_unit == need.size_unit and layer.size_region == need.size_region
                   and layer.book_price_min == need.book_price_min and layer.book_price_max == need.book_price_max,
                   "DEPTH_SCOPE_MISMATCH", field, "size evidence must match units, side and price region")
            _check(layer.min_visible_size >= need.min_visible_size, "INSUFFICIENT_DEPTH_EVIDENCE", field, "levels do not imply enough visible quantity")
        matched.append((layer.instrument_id, layer.kind, layer.role))
    _check(request.fidelity != "l2_replay" or any(v[1] == "book_l2" for v in matched),
           "MISSING_BOOK_L2", "fidelity", "L2 replay requires an explicit book requirement")
    return DataCapabilityWitnessV1(manifest.fingerprint, request.fingerprint, tuple(matched), manifest.rules_basis)
