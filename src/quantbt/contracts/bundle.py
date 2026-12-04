"""Bounded local JSON consumer. No provider, matcher, or financial-state loader."""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal, localcontext
from hashlib import sha256
import json
import math
import os
from pathlib import PurePosixPath
import stat

from ._shared import ContractError, canonical_json, content_digest, require_digest, require_identifier, timestamp_ns
from .data import (
    CLOCK_ROLES, DATA_KINDS, MAX_MINI_BYTES, MAX_MINI_ROWS, DataCapabilityManifestV1,
    DataCapabilityRequestV1, DataCapabilityWitnessV1, DataIntervalV1, _Spec,
    _check, _decimal, _integer, _items, _scale, preflight_data_capabilities,
)


MarketUnitBindingV1 = tuple[str, str, str | None, str | None, str | None, str, str]


def _json_bytes(raw: bytes, field_name: str):
    _check(type(raw) is bytes and 0 < len(raw) <= MAX_MINI_BYTES,
           "BYTE_LIMIT", field_name, "expected bounded nonempty UTF-8 JSON bytes")

    def pairs(items):
        result = {}
        for key, value in items:
            _check(key not in result, "DUPLICATE_JSON_KEY", field_name, f"duplicate key {key!r}")
            result[key] = value
        return result

    def invalid(value):
        raise ContractError("INVALID_JSON_NUMBER", field_name, f"non-finite or inexact JSON number {value!r}; use exact decimal strings")

    def integer(value):
        _check(len(value) <= 20, "INVALID_JSON_NUMBER", field_name, "integer exceeds mini-consumer bound")
        return int(value)

    try:
        result = json.loads(raw.decode("utf-8"), object_pairs_hook=pairs,
                            parse_constant=invalid, parse_float=invalid, parse_int=integer)
    except (UnicodeError, ValueError, RecursionError) as error:
        if isinstance(error, ContractError):
            raise
        raise ContractError("INVALID_JSON", field_name, str(error)) from error
    pending, count = [(result, 0)], 0
    while pending:
        value, depth = pending.pop()
        count += 1
        _check(depth <= 24 and count <= 65536, "JSON_COMPLEXITY_LIMIT", field_name, "JSON nesting/node budget exceeded")
        if isinstance(value, dict):
            pending.extend((item, depth + 1) for item in value.values())
        elif isinstance(value, list):
            pending.extend((item, depth + 1) for item in value)
        elif isinstance(value, str):
            _check(len(value) <= 16384, "JSON_COMPLEXITY_LIMIT", field_name, "JSON string budget exceeded")
    return result


def _fields(value, required, optional=(), *, field_name="row"):
    _check(isinstance(value, dict), "INVALID_SCHEMA", field_name, "expected JSON object")
    _check(set(required) <= value.keys() and value.keys() <= set(required) | set(optional),
           "INVALID_SCHEMA", field_name, "missing or unknown fields")


def _instant(value, name):
    _check(type(value) is int, "INVALID_TIMESTAMP", name, "mini rows require explicit integer UTC-ns")
    return timestamp_ns(value, name)


@dataclass(frozen=True, slots=True)
class MiniDataRowV1(_Spec):
    record_id: str
    instrument_id: str
    kind: str
    unit: str
    role: str
    event_ns: int
    effective_from_ns: int
    effective_to_ns: int
    known_ns: int
    available_ns: int | None
    payload_json: str
    observation: str = "observed"
    representation: str = "point"
    clock_role: str = "strategy_information"
    profile_id: str | None = None
    source_published_ns: int | None = None
    received_ns: int | None = None
    ingested_ns: int | None = None
    sequence: int | None = None
    previous_sequence: int | None = None
    is_snapshot: bool = False
    schema: str = "quantbt.mini_data_row.v1"

    def __post_init__(self):
        _check(self.schema == "quantbt.mini_data_row.v1", "SCHEMA_VERSION", "row.schema", "unsupported row version")
        for name in ("record_id", "instrument_id", "kind", "unit", "role", "representation",
                     "schema", "clock_role", "observation"):
            require_identifier(getattr(self, name), name)
        _check(self.kind in DATA_KINDS, "UNSUPPORTED_DATA_KIND", "kind", "unknown consumer kind")
        _check(self.clock_role in CLOCK_ROLES, "INVALID_CLOCK_ROLE", "clock_role", "unknown access clock")
        _check(self.observation in ("observed", "modeled", "synthetic"), "INVALID_OBSERVATION", "observation", "unknown provenance")
        for name in ("event_ns", "effective_from_ns", "effective_to_ns", "known_ns"):
            _instant(getattr(self, name), name)
        for name in ("available_ns", "source_published_ns", "received_ns", "ingested_ns"):
            if getattr(self, name) is not None:
                _instant(getattr(self, name), name)
        _check(self.event_ns <= self.effective_from_ns < self.effective_to_ns,
               "INVALID_INTERVAL", "effective_from_ns", "require event <= effective_from < effective_to")
        _check(self.available_ns is not None or self.clock_role == "financial_assessment",
               "AVAILABILITY_REQUIRED", "available_ns", "an assessment without signal availability is not strategy information")
        _check(self.available_ns is None or self.known_ns <= self.available_ns,
               "KNOWLEDGE_AFTER_AVAILABILITY", "known_ns", "availability cannot precede knowledge")
        _check(self.source_published_ns is None or self.source_published_ns <= self.known_ns,
               "KNOWLEDGE_BEFORE_PUBLICATION", "known_ns", "knowledge cannot precede declared publication")
        _check(self.received_ns is None or self.ingested_ns is None or self.received_ns <= self.ingested_ns,
               "INVALID_TIMESTAMP", "ingested_ns", "ingestion precedes receipt")
        if self.profile_id is not None:
            require_identifier(self.profile_id, "profile_id")
        for name in ("sequence", "previous_sequence"):
            if getattr(self, name) is not None:
                _integer(getattr(self, name), name)
        _check(type(self.is_snapshot) is bool, "INVALID_SCHEMA", "is_snapshot", "expected boolean")
        _check(self.kind == "book_l2" or (self.sequence is None and self.previous_sequence is None and not self.is_snapshot),
               "INVALID_SEQUENCE", "sequence", "non-book row has book sequence fields")
        _check(isinstance(self.payload_json, str), "INVALID_SCHEMA", "payload", "expected canonical JSON object")
        payload = _json_bytes(self.payload_json.encode("utf-8"), "payload")
        _check(isinstance(payload, dict), "INVALID_SCHEMA", "payload", "expected JSON object")
        object.__setattr__(self, "payload_json", canonical_json(payload))

    @classmethod
    def from_dict(cls, value):
        _check(isinstance(value, dict) and "payload" in value and "payload_json" not in value,
               "INVALID_SCHEMA", "row", "row needs payload object, not executable or serialized objects")
        values = dict(value)
        values["payload_json"] = canonical_json(values.pop("payload"))
        try:
            return cls(**values)
        except (TypeError, AttributeError) as error:
            raise ContractError("INVALID_SCHEMA", "row", str(error)) from error

    @property
    def payload(self):
        """A fresh mutable view; the snapshot retains only canonical JSON."""
        return _json_bytes(self.payload_json.encode("utf-8"), "payload")

    def to_dict(self):
        value = super(MiniDataRowV1, self).to_dict()
        del value["payload_json"]
        value["payload"] = self.payload
        return value

    @property
    def key(self):
        return self.instrument_id, self.kind, self.role

    @property
    def usable_interval(self):
        start = self.effective_from_ns
        if self.clock_role != "financial_assessment":
            start = max(start, self.known_ns, self.available_ns)
        if start >= self.effective_to_ns:
            return None
        return DataIntervalV1(start, self.effective_to_ns)


@dataclass(frozen=True, slots=True)
class PreparedBundleWitnessV1(_Spec):
    """Content evidence only. Opaque IDs still require the primary registry join."""

    instrument_ids: tuple[str, ...]
    rules_basis: str
    manifest_fingerprint: str
    request_fingerprint: str
    manifest_sha256: str
    rows_sha256: str
    row_count: int
    matched_layers: tuple[tuple[str, str, str], ...]
    opening_state_mode: str
    schema: str = "quantbt.prepared_bundle_witness.v1"
    scope: str = "CHECKSUMMED_MINI_ROWS_ONLY_NOT_EXECUTION_CERTIFICATION"
    market_unit_bindings: tuple[MarketUnitBindingV1, ...] = ()

    def __post_init__(self):
        for name in ("rules_basis", "opening_state_mode", "schema", "scope"):
            require_identifier(getattr(self, name), name)
        ids = _items(self.instrument_ids, "instrument_ids")
        for item in ids:
            require_identifier(item, "instrument_ids")
        _check(len(set(ids)) == len(ids), "DUPLICATE_IDENTITY", "instrument_ids", "market column IDs must be unique")
        object.__setattr__(self, "instrument_ids", ids)
        for name in ("manifest_fingerprint", "request_fingerprint", "manifest_sha256", "rows_sha256"):
            object.__setattr__(self, name, require_digest(getattr(self, name), name))
        _integer(self.row_count, "row_count", 1, MAX_MINI_ROWS)
        values = tuple(_items(v, "matched_layer", 3) for v in _items(self.matched_layers, "matched_layers"))
        _check(all(len(v) == 3 for v in values), "INVALID_SCHEMA", "matched_layers", "expected identity/kind/role triples")
        for value in values:
            for item in value:
                require_identifier(item, "matched_layers")
        object.__setattr__(self, "matched_layers", values)
        bindings = []
        for value in _items(self.market_unit_bindings, "market_unit_bindings"):
            binding = _items(value, "market_unit_binding", 7)
            _check(len(binding) == 7, "INVALID_SCHEMA", "market_unit_bindings", "expected instrument/unit/base/quote/settlement/price-scale/quantity-scale")
            for index in (0, 1, 2, 3, 4):
                if index < 2 or binding[index] is not None:
                    require_identifier(binding[index], "market_unit_bindings")
            for index in (5, 6):
                _check(isinstance(binding[index], str), "INVALID_SCHEMA", "market_unit_bindings", "witness scales must be exact decimal strings")
            bindings.append((*binding[:5], format(_scale(binding[5], "price_scale"), "f"),
                             format(_scale(binding[6], "quantity_scale"), "f")))
        binding_ids = tuple(value[0] for value in bindings)
        _check(len(set(binding_ids)) == len(binding_ids), "DUPLICATE_MARKET_UNIT_BINDING", "market_unit_bindings", "one unit binding per market instrument")
        _check(set(binding_ids) == set(ids), "MARKET_IDENTITY_MISMATCH", "market_unit_bindings", "binding IDs must match market IDs; assets may remain unspecified for data-only use")
        object.__setattr__(self, "market_unit_bindings", tuple(bindings))
        _check(self.rules_basis in ("historical_vintage", "current_rules_counterfactual"), "INVALID_RULES_BASIS", "rules_basis", "unknown rules basis")
        _check(self.opening_state_mode == "START_FLAT_BY_DESIGN", "UNSUPPORTED_OPENING_STATE", "opening_state_mode", "mini consumer does not restore financial state")
        _check(self.schema == "quantbt.prepared_bundle_witness.v1" and self.scope == "CHECKSUMMED_MINI_ROWS_ONLY_NOT_EXECUTION_CERTIFICATION",
               "INVALID_SCOPE", "witness", "unsupported witness schema or claim")


def _merged(intervals):
    result = []
    for span in sorted((v for v in intervals if v is not None), key=lambda v: v.start_ns):
        if result and span.start_ns <= result[-1].end_ns:
            result[-1] = DataIntervalV1(result[-1].start_ns, max(result[-1].end_ns, span.end_ns))
        else:
            result.append(span)
    return tuple(result)


def _payload_values(row, layer):
    payload = row.payload
    if row.kind == "ohlcv":
        _fields(payload, ("open", "high", "low", "close", "volume", "open_ns", "close_ns", "label_convention", "confirm"), field_name="ohlcv.payload")
        values = {k: _decimal(payload[k], k) for k in ("open", "high", "low", "close", "volume")}
        _check(all(values[k] > 0 for k in ("open", "high", "low", "close")) and values["volume"] >= 0
               and values["low"] <= min(values["open"], values["close"])
               and values["high"] >= max(values["open"], values["close"]),
               "INVALID_OHLCV", "ohlcv.payload", "positive coherent OHLC and nonnegative volume required")
        opening = _instant(payload["open_ns"], "open_ns")
        closing = _instant(payload["close_ns"], "close_ns")
        _check(opening < closing == row.event_ns and payload["label_convention"] == "close" and payload["confirm"] is True,
               "UNCONFIRMED_BAR", "ohlcv.payload", "mini adapter supports confirmed close-labelled bars only")
        _check(row.known_ns >= closing, "BAR_KNOWN_BEFORE_CLOSE", "known_ns",
               "confirmed OHLCV cannot be known before its close")
        _check(row.representation == "bar", "REPRESENTATION_MISMATCH", "ohlcv.representation", "expected bar")
    elif row.kind != "book_l2":
        required = ("value", "rate_basis") if layer.rate_basis is not None else ("value",)
        _fields(payload, required, field_name=f"{row.kind}.payload")
        value = _decimal(payload["value"], "value")
        if row.kind in ("borrow_capacity", "debt", "claim"):
            _check(value >= 0, "INVALID_NUMBER", "value", "capacity, debt and claim amounts cannot be negative")
        if row.kind == "borrow_rate":
            _check(value >= 0 or layer.allow_negative_borrow_rate, "NEGATIVE_BORROW_RATE", "payload.value",
                   "negative borrow rates require explicit allow_negative_borrow_rate policy; this does not enable carry execution")
        if layer.rate_basis is not None:
            _check(payload["rate_basis"] == layer.rate_basis, "RATE_BASIS_MISMATCH", "payload.rate_basis", "row basis differs from manifest")


def _book_evidence(layer, rows):
    bids, asks, previous = {}, {}, None
    min_levels, min_size = None, None
    for index, row in enumerate(rows):
        _check(row.sequence is not None, "SEQUENCE_REQUIRED", "row.sequence", "book records require source sequence")
        if layer.representation == "snapshot":
            _check(row.is_snapshot and row.previous_sequence is None, "SEQUENCE_REQUIRED", "book_l2", "snapshot-only records must be independent snapshots")
            if index == 0 and layer.starting_snapshot_ref is not None:
                _check(row.record_id == layer.starting_snapshot_ref, "STARTING_SNAPSHOT_MISMATCH", "starting_snapshot_ref", "snapshot reference differs from actual first row")
        else:
            _check(layer.update_semantics == "absolute_size", "UNSUPPORTED_BOOK_SEMANTICS", "update_semantics", "no inferred incremental quantity semantics")
            if index == 0:
                _check(row.is_snapshot and row.record_id == layer.starting_snapshot_ref and row.previous_sequence is None,
                       "STARTING_SNAPSHOT_MISMATCH", "starting_snapshot_ref", "first actual row must be referenced snapshot")
            else:
                _check(not row.is_snapshot and row.previous_sequence == previous and row.sequence == previous + 1,
                       "SEQUENCE_GAP", "row.sequence", "lost, reset or duplicate sequence; no gap filling")
        _check(previous is None or row.sequence > previous, "SEQUENCE_GAP", "row.sequence", "non-increasing sequence")
        previous = row.sequence
        payload = row.payload
        _fields(payload, ("bids", "asks", "sequence_scope", "size_unit"), field_name="book.payload")
        _check(payload["sequence_scope"] == layer.sequence_scope and payload["size_unit"] == layer.size_unit,
               "DEPTH_SCOPE_MISMATCH", "book.payload", "sequence scope or quantity units differ")
        if row.is_snapshot:
            bids, asks = {}, {}
        for name, side in (("bids", bids), ("asks", asks)):
            levels, seen, prices = _items(payload[name], name, MAX_MINI_ROWS), set(), []
            for level in levels:
                pair = _items(level, name, 2)
                _check(len(pair) == 2, "INVALID_BOOK", name, "expected exact price/size pair")
                price, size = _decimal(pair[0], "price"), _decimal(pair[1], "size")
                _check(price > 0 and size >= 0 and (not row.is_snapshot or size > 0),
                       "INVALID_BOOK", name, "positive prices and snapshot sizes; zero delta size deletes")
                _check(price not in seen, "DUPLICATE_LEVEL", name, "distinct price levels required")
                seen.add(price)
                prices.append(price)
                if size == 0:
                    _check(price in side, "INVALID_BOOK_DELETE", name, "cannot delete unknown level")
                    del side[price]
                else:
                    side[price] = size
            _check(prices == sorted(prices, reverse=name == "bids"), "INVALID_BOOK", name, "levels must be in price order")
        _check(bool(bids) and bool(asks) and max(bids) < min(asks), "INVALID_BOOK", "book", "empty or crossed book")
        _check(len(bids) + len(asks) <= MAX_MINI_ROWS, "ROW_LIMIT", "book.levels", "bounded book state exceeded")
        selected = (bids,) if layer.size_region == "bid" else (asks,) if layer.size_region == "ask" else (bids, asks)
        counts, sizes = [], []
        for side in selected:
            eligible = [size for price, size in side.items()
                        if (layer.book_price_min is None or price >= layer.book_price_min)
                        and (layer.book_price_max is None or price <= layer.book_price_max)]
            counts.append(len(eligible))
            # 64 source digits, +/-36 scale and <=4096 levels fit exactly.
            with localcontext() as context:
                context.prec = 160
                context.Emax, context.Emin = 200, -200
                sizes.append(sum(eligible, Decimal(0)))
        count, size = min(counts), min(sizes)
        min_levels = count if min_levels is None else min(min_levels, count)
        min_size = size if min_size is None else min(min_size, size)
    _check(layer.min_levels <= min_levels, "INSUFFICIENT_LEVELS", "min_levels", "actual rows contradict manifest level claim")
    _check(layer.min_visible_size <= min_size, "INSUFFICIENT_DEPTH_EVIDENCE", "min_visible_size", "actual eligible size contradicts manifest claim")


def _validate_rows(manifest, request, rows):
    _check(len(rows) == manifest.row_count, "ROW_COUNT_MISMATCH", "rows", "actual count differs from manifest")
    ids = [row.record_id for row in rows]
    _check(len(set(ids)) == len(ids), "DUPLICATE_RECORD", "record_id", "record identities must be unique")
    layers = {(v.instrument_id, v.kind, v.role): v for v in manifest.layers}
    grouped = {key: [] for key in layers}
    for row in rows:
        _check(row.key in layers, "UNDECLARED_LAYER", "row", "actual row not declared by manifest")
        layer = layers[row.key]
        for name in ("unit", "observation", "representation", "clock_role", "profile_id"):
            _check(getattr(row, name) == getattr(layer, name), "ROW_METADATA_MISMATCH", f"row.{name}", "row differs from manifest")
        _check(row.event_ns % layer.timestamp_resolution_ns == 0, "TIME_RESOLUTION_MISMATCH", "event_ns", "event precision differs from source declaration")
        _check(request.knowledge_cutoff_ns is None or row.known_ns <= request.knowledge_cutoff_ns,
               "KNOWLEDGE_CUTOFF", "known_ns", "revision was not known by requested cutoff")
        _payload_values(row, layer)
        grouped[row.key].append(row)
    for key, layer in layers.items():
        values = grouped[key]
        _check(len(values) == layer.record_count, "ROW_COUNT_MISMATCH", "layer.record_count", "actual layer count differs")
        _check(all(a.event_ns < b.event_ns and a.effective_to_ns <= b.effective_from_ns for a, b in zip(values, values[1:])),
               "ROW_ORDER", "rows", "per-layer events must increase with nonoverlapping validity")
        coverage = _merged(v.usable_interval for v in values)
        _check(_merged(layer.intervals) == coverage, "ACTUAL_COVERAGE_MISMATCH", "layer.intervals", "actual clock-qualified row intervals differ from declarations")
        gaps = tuple(DataIntervalV1(a.end_ns, b.start_ns) for a, b in zip(coverage, coverage[1:]))
        _check(_merged(layer.gap_intervals) == gaps, "ACTUAL_GAP_MISMATCH", "gap_intervals", "actual gaps differ from declarations")
        worst = max((v.usable_interval.end_ns - 1 - v.event_ns for v in values if v.usable_interval is not None), default=0)
        _check(worst <= layer.max_staleness_ns, "STALE_DATA", "max_staleness_ns", "actual worst age exceeds declared bound")
        if layer.kind == "book_l2" and values:
            _check(layer.representation in ("snapshot", "incremental") and layer.sequence_scope is not None,
                   "SEQUENCE_REQUIRED", "book_l2", "actual replay needs explicit source scope and representation")
            expected = "contiguous" if layer.representation == "incremental" else "snapshot_only"
            _check(layer.sequence_policy == expected, "SEQUENCE_REQUIRED", "sequence_policy", "representation and sequence policy differ")
            _book_evidence(layer, values)


def _verified_content(manifest_bytes, rows_bytes, request):
    _check(isinstance(request, DataCapabilityRequestV1), "INVALID_SCHEMA", "request", "typed bounded request required")
    _check(type(manifest_bytes) is bytes and type(rows_bytes) is bytes, "INVALID_SCHEMA", "bundle", "only immutable JSON bytes accepted")
    _check(len(manifest_bytes) + len(rows_bytes) <= request.max_bytes, "BYTE_LIMIT", "bundle", "total JSON bytes exceed request budget")
    manifest = DataCapabilityManifestV1.from_dict(_json_bytes(manifest_bytes, "manifest"))
    _check(sha256(rows_bytes).hexdigest() == manifest.rows_sha256, "CHECKSUM_MISMATCH", "rows_sha256", "actual file bytes differ from manifest")
    value = _json_bytes(rows_bytes, "rows")
    _fields(value, ("schema", "dataset_id", "rows"), field_name="rows")
    _check(value["schema"] == "quantbt.mini_data_rows.v1", "SCHEMA_VERSION", "rows.schema", "JSON rows schema unsupported; no pickle or imports")
    _check(value["dataset_id"] == manifest.dataset_id, "DATASET_MISMATCH", "dataset_id", "row envelope differs from manifest")
    rows = tuple(MiniDataRowV1.from_dict(v) for v in _items(value["rows"], "rows", request.max_rows))
    _check(manifest.opening_state.mode == "START_FLAT_BY_DESIGN", "UNSUPPORTED_OPENING_STATE", "opening_state", "mini reader cannot certify snapshot restoration or prefix replay")
    _validate_rows(manifest, request, rows)
    declared = preflight_data_capabilities(manifest, request)
    market_ids = tuple(v.instrument_id for v in request.requirements if v.kind == "ohlcv")
    _check(len(set(market_ids)) == len(market_ids), "AMBIGUOUS_MARKET_ROLE", "requirements", "one OHLCV role per stable instrument for frame preparation")
    layers = {(v.instrument_id, v.kind, v.role): v for v in manifest.layers}
    bindings = tuple((layer.instrument_id, layer.unit, layer.base_asset_id, layer.quote_asset_id,
                      layer.settlement_asset_id, format(layer.price_scale, "f"), format(layer.quantity_scale, "f"))
                     for need in request.requirements if need.kind == "ohlcv"
                     for layer in (layers[(need.instrument_id, need.kind, need.role)],))
    witness = PreparedBundleWitnessV1(
        market_ids, manifest.rules_basis, manifest.fingerprint, request.fingerprint,
        sha256(manifest_bytes).hexdigest(), manifest.rows_sha256, len(rows),
        declared.matched_layers, manifest.opening_state.mode, market_unit_bindings=bindings,
    )
    return manifest, rows, declared, witness


def _confirmed_minute_bars(rows, request, *, instrument_id, role, parent, known_at_ns):
    if type(parent) is not DataIntervalV1:
        raise TypeError("parent must be an exact DataIntervalV1")
    require_identifier(instrument_id, "instrument_id")
    require_identifier(role, "role")
    cutoff = _instant(known_at_ns, "known_at_ns")
    minute = 60_000_000_000
    size, remainder = divmod(parent.end_ns - parent.start_ns, minute)
    _check(remainder == 0 and 0 < size <= MAX_MINI_ROWS,
           "UNSUPPORTED_MINUTE_GRID", "parent", "parent requires a positive bounded whole-minute span")
    key = instrument_id, "ohlcv", role
    _check(any((need.instrument_id, need.kind, need.role) == key for need in request.requirements),
           "MINUTE_ROLE_NOT_REQUESTED", "role", "the minute data role must be qualified by the request")
    first = request.interval.start_ns - request.warmup_ns
    bars = tuple(row for row in rows if row.key == key
                 and parent.start_ns < row.event_ns <= parent.end_ns
                 and first <= row.event_ns < request.interval.end_ns)
    for closing, row in zip(range(parent.start_ns + minute, parent.end_ns + 1, minute), bars):
        _check(row.event_ns == closing and row.payload["open_ns"] == closing - minute,
               "MINUTE_COVERAGE_GAP", "parent", "confirmed bars must match every explicit minute interval")
        _check(row.known_ns <= cutoff and row.available_ns is not None and row.available_ns <= cutoff,
               "MINUTE_UNAVAILABLE", "known_at_ns", "confirmed bar is outside the declared availability cutoff")
    _check(len(bars) == size, "MINUTE_COVERAGE_GAP", "parent", "missing or additional confirmed minute intervals")
    return bars


@dataclass(frozen=True, slots=True)
class QualifiedMiniBundle:
    """Owned byte snapshot; construction and every prepare verify actual content.

    A witness alone is not an authorization token. Consumers must call
    verify_content() and join its opaque IDs to the canonical registry.
    """

    manifest_bytes: bytes
    rows_bytes: bytes
    request: DataCapabilityRequestV1
    manifest: DataCapabilityManifestV1 = field(init=False)
    rows: tuple[MiniDataRowV1, ...] = field(init=False)
    preflight_witness: DataCapabilityWitnessV1 = field(init=False)
    witness: PreparedBundleWitnessV1 = field(init=False)

    def __init_subclass__(cls, **kwargs):
        raise TypeError("QualifiedMiniBundle cannot override content verification")

    def __post_init__(self):
        values = _verified_content(self.manifest_bytes, self.rows_bytes, self.request)
        for name, value in zip(("manifest", "rows", "preflight_witness", "witness"), values):
            object.__setattr__(self, name, value)

    def verify_content(self) -> PreparedBundleWitnessV1:
        """Revalidate bytes, not cached flags, before each primary preparation."""
        return _verified_content(self.manifest_bytes, self.rows_bytes, self.request)[3]

    @property
    def fingerprint(self):
        return content_digest(self.verify_content())

    @property
    def bytes_read(self):
        return len(self.manifest_bytes) + len(self.rows_bytes)

    def confirmed_minute_bars(self, *, instrument_id, role, parent, known_at_ns):
        """Read one explicit data role on the exact UTC opening/closing grid of a parent bar."""
        _, rows, _, _ = _verified_content(self.manifest_bytes, self.rows_bytes, self.request)
        return _confirmed_minute_bars(rows, self.request, instrument_id=instrument_id, role=role,
                                      parent=parent, known_at_ns=known_at_ns)

    def market_frames(self):
        """Fresh OHLCV frames keyed by stable IDs, in witness column order.

        No filling, funding defaults or registry inference is performed. This
        legacy projection rejects delayed information; event/availability-aware
        consumers may instead use the immutable rows.
        """
        import pandas as pd

        _, rows, _, witness = _verified_content(self.manifest_bytes, self.rows_bytes, self.request)
        roles = {v.instrument_id: v.role for v in self.request.requirements if v.kind == "ohlcv"}
        start = self.request.interval.start_ns - self.request.warmup_ns
        end = self.request.interval.end_ns
        frames = {}
        for instrument_id in witness.instrument_ids:
            values = [v for v in rows if v.key == (instrument_id, "ohlcv", roles[instrument_id]) and start <= v.event_ns < end]
            _check(bool(values), "MISSING_OHLCV", "market_frames", "no bar labels inside requested half-open interval")
            _check(all(v.clock_role == "strategy_information" and v.known_ns <= v.event_ns
                       and v.available_ns is not None and v.available_ns <= v.event_ns for v in values),
                   "UNSUPPORTED_BAR_AVAILABILITY", "market_frames", "legacy OHLCV frames cannot encode delayed or assessment-only information")
            records = [{k: float(_decimal(v.payload[k], k)) for k in ("open", "high", "low", "close", "volume")} for v in values]
            _check(all(math.isfinite(item) for record in records for item in record.values()),
                   "INVALID_NUMBER", "market_frames", "exact values overflow float projection")
            index = pd.to_datetime([v.event_ns for v in values], unit="ns", utc=True).as_unit("ns")
            frames[instrument_id] = pd.DataFrame(records, index=index, columns=("open", "high", "low", "close", "volume"))
        _check(bool(frames), "MISSING_OHLCV", "market_frames", "request did not qualify any OHLCV layers")
        return frames

    def information_view(self, mappings):
        """Explicit scalar-row/key mappings; no inferred role, basis or receipt."""
        from .information_bundle import information_from_bundle
        return information_from_bundle(self, mappings)


def _relative_json_path(value):
    _check(isinstance(value, str) and value and "\\" not in value and ":" not in value and "\0" not in value,
           "UNSAFE_PATH", "path", "expected local relative JSON path")
    path = PurePosixPath(value)
    _check(not path.is_absolute() and all(part not in ("", ".", "..") for part in value.split("/")) and path.suffix == ".json",
           "UNSAFE_PATH", "path", "traversal, network paths and non-JSON formats are rejected")
    return path.parts


def _open_root(root):
    value = os.fspath(root)
    _check(isinstance(value, str) and value and "\0" not in value and "\\" not in value
           and ".." not in value.split("/"), "UNSAFE_PATH", "root", "invalid root path")
    absolute = os.path.abspath(value)
    descriptor = os.open("/", os.O_RDONLY | os.O_DIRECTORY)
    try:
        for part in PurePosixPath(absolute).parts[1:]:
            child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=descriptor)
            os.close(descriptor)
            descriptor = child
        return descriptor
    except BaseException:
        os.close(descriptor)
        raise


def _read_at(root_fd, parts, limit):
    descriptor = os.dup(root_fd)
    try:
        for part in parts[:-1]:
            child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=descriptor)
            os.close(descriptor)
            descriptor = child
        file_fd = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=descriptor)
        try:
            before = os.fstat(file_fd)
            _check(stat.S_ISREG(before.st_mode), "UNSAFE_PATH", "path", "only regular JSON files are allowed")
            _check(0 < before.st_size <= limit, "BYTE_LIMIT", "path", "file exceeds remaining byte budget")
            chunks, remaining = [], limit + 1
            while remaining:
                chunk = os.read(file_fd, min(remaining, 65536))
                if not chunk:
                    break
                chunks.append(chunk)
                remaining -= len(chunk)
            raw = b"".join(chunks)
            after = os.fstat(file_fd)
            _check(len(raw) <= limit, "BYTE_LIMIT", "path", "file grew beyond byte budget")
            _check(len(raw) == before.st_size == after.st_size and before.st_mtime_ns == after.st_mtime_ns,
                   "SOURCE_CHANGED", "path", "JSON changed during bounded read")
            return raw
        finally:
            os.close(file_fd)
    finally:
        os.close(descriptor)


def read_mini_bundle(root, request: DataCapabilityRequestV1, *, manifest_path="manifest.json", rows_path="rows.json") -> QualifiedMiniBundle:
    """Read only two bounded JSON files beneath an explicit no-symlink root."""
    _check(isinstance(request, DataCapabilityRequestV1), "INVALID_SCHEMA", "request", "typed bounded request required")
    _check(hasattr(os, "O_NOFOLLOW") and hasattr(os, "O_DIRECTORY"), "UNSUPPORTED_SAFE_IO", "platform", "descriptor-relative no-symlink reads are required")
    manifest_parts, row_parts = _relative_json_path(manifest_path), _relative_json_path(rows_path)
    _check(manifest_parts != row_parts, "UNSAFE_PATH", "path", "manifest and rows must be separate files")
    root_fd = None
    try:
        root_fd = _open_root(root)
        manifest = _read_at(root_fd, manifest_parts, request.max_bytes)
        rows = _read_at(root_fd, row_parts, request.max_bytes - len(manifest))
    except OSError as error:
        raise ContractError("UNSAFE_PATH", "bundle", "missing, symlinked or unreadable local JSON path") from error
    finally:
        if root_fd is not None:
            os.close(root_fd)
    return QualifiedMiniBundle(manifest, rows, request)
