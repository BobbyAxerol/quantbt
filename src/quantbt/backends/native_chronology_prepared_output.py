"""Immutable consumers of committed typed chronology, never execution owners."""
from collections.abc import Mapping
from dataclasses import dataclass

import numpy as np

from ..metrics.reporting.snapshots import SnapshotValue, immutable_storage
from ..results.raw import RawEngineSummary
from .native_chronology_prepared_columns import OUTPUT_SCHEMA, PUBLIC_SCORE_FIELD, validate_packet
from .native_chronology_prepared_trace import validate_prepared_chronology_trace

_NESTED = ("detail_retention", "terminal_state_v1", "chronology")


def _items(value):
    if value is None:
        return None
    if not isinstance(value, Mapping) or any(type(name) is not str for name in value):
        raise ValueError("chronological output requires named native mappings")
    return tuple(sorted(value.items()))


def _mapping(value):
    if value is None:
        return None
    if (type(value) is not tuple or any(type(row) is not tuple or len(row) != 2
            or type(row[0]) is not str for row in value)
            or len({row[0] for row in value}) != len(value)):
        raise ValueError("chronological output requires unique immutable named fields")
    return dict(value)


def _seal(value):
    if isinstance(value, np.ndarray):
        return immutable_storage(value)
    if type(value) is tuple:
        return tuple(_seal(item) for item in value)
    if type(value) in (str, int, float, bool, type(None)):
        return value
    raise ValueError("chronological output contains an unsupported mutable value")


@dataclass(frozen=True, slots=True, kw_only=True, eq=False)
class ChronologicalPreparedSnapshotV2(SnapshotValue):
    """Original MET V2 fields and complete retained facts, not a legacy report.

    Missing per-bar counters are not synthesized to fit RawEngineResult V1.
    Only its shared scalar account summary is reused. Scope/clock rights remain
    the caller/planner's responsibility; this verifies the admitted identities.
    """

    values: tuple
    detail_retention: tuple | None
    terminal_state: tuple | None
    chronology: tuple | None
    opening_ns: np.ndarray
    closing_ns: np.ndarray
    n_symbols: int
    request_fingerprint: str
    template_fingerprint: str
    policy_fingerprint: str
    public_event_score_v1: tuple | None = None
    public_score_policy: tuple | None = None
    public_score_fingerprint: str | None = None

    def __post_init__(self):
        packet = _mapping(self.values)
        if packet is None or set(packet) & {*_NESTED, PUBLIC_SCORE_FIELD}:
            raise ValueError("chronological output requires separate native sidecars")
        packet.update(zip(_NESTED, map(_mapping, (self.detail_retention, self.terminal_state, self.chronology)), strict=True))
        if self.public_event_score_v1 is not None:
            packet[PUBLIC_SCORE_FIELD] = _mapping(self.public_event_score_v1)
        validate_packet(packet, opening_ns=self.opening_ns, closing_ns=self.closing_ns,
            n_symbols=self.n_symbols, request_fingerprint=self.request_fingerprint,
            template_fingerprint=self.template_fingerprint, policy_fingerprint=self.policy_fingerprint,
            public_score_policy=_mapping(self.public_score_policy),
            public_score_fingerprint=self.public_score_fingerprint)
        validate_prepared_chronology_trace(packet["chronology"], payload=packet,
            opening_ns=self.opening_ns, closing_ns=self.closing_ns, n_symbols=self.n_symbols)
        for name in ("values", "detail_retention", "terminal_state", "chronology", "opening_ns", "closing_ns",
                     "public_event_score_v1", "public_score_policy"):
            object.__setattr__(self, name, _seal(getattr(self, name)))
        self._seal_arrays()

    @property
    def schema(self):
        return OUTPUT_SCHEMA

    def value(self, name):
        self.validate_snapshot()
        for key, value in self.values:
            if key == name:
                return _seal(value)
        raise KeyError(name)

    @property
    def summary(self):
        self.validate_snapshot()
        values = dict(self.values)
        return RawEngineSummary(**{name: _seal(values[name]) for name in RawEngineSummary.__dataclass_fields__})

    @property
    def native_metrics(self):
        self.validate_snapshot()
        return {name: value for name, value in self.values if name.startswith("native_metric_")}

    def as_dict(self):
        """Return private ndarray headers over immutable bytes, never a replay."""
        self.validate_snapshot()
        packet = {name: _seal(value) for name, value in self.values}
        for name, values in zip(_NESTED, (self.detail_retention, self.terminal_state, self.chronology), strict=True):
            packet[name] = None if values is None else {key: _seal(value) for key, value in values}
        if self.public_event_score_v1 is not None:
            packet[PUBLIC_SCORE_FIELD] = dict(self.public_event_score_v1)
        return packet


def decode_chronological_request_output_v2(payload, *, opening_ns, closing_ns, n_symbols,
                                         request_fingerprint, template_fingerprint, policy_fingerprint,
                                         public_score_policy=None, public_score_fingerprint=None):
    """Validate and freeze retained native facts; do not fit/reduce metrics."""
    if not isinstance(payload, Mapping) or not set(_NESTED) <= set(payload):
        raise ValueError("complete chronological native envelope required")
    if PUBLIC_SCORE_FIELD in payload and payload[PUBLIC_SCORE_FIELD] is None:
        raise ValueError("absent public score sidecar must be omitted")
    return ChronologicalPreparedSnapshotV2(
        values=_items({name: value for name, value in payload.items() if name not in {*_NESTED, PUBLIC_SCORE_FIELD}}),
        detail_retention=_items(payload["detail_retention"]), terminal_state=_items(payload["terminal_state_v1"]),
        chronology=_items(payload["chronology"]), opening_ns=opening_ns, closing_ns=closing_ns,
        n_symbols=n_symbols, request_fingerprint=request_fingerprint,
        template_fingerprint=template_fingerprint, policy_fingerprint=policy_fingerprint,
        public_event_score_v1=_items(payload.get(PUBLIC_SCORE_FIELD)),
        public_score_policy=_items(public_score_policy), public_score_fingerprint=public_score_fingerprint)


def consume_chronological_output(output, request, *, opening_ns, closing_ns, n_symbols):
    """Join a cached request to its committed output without account execution."""
    from ..preparation.native_execution import NativePreparedRequest

    try:
        if not isinstance(request, NativePreparedRequest) or request.workload != "chronological_command_tape_v2":
            raise TypeError("consumer requires its immutable chronological V2 request")
        template = request.template
        if (template is None or request.signature != str(request.core.fingerprint)
                or template.signature != str(template.core.fingerprint)
                or request.market_signature != template.market.signature):
            raise ValueError("chronological prepared request/source identity changed")
        if output.schema != OUTPUT_SCHEMA or output.fingerprint != request.signature:
            raise ValueError("committed chronological output belongs to another request")
        score_policy = getattr(request.core, "public_score_policy", None)
        score_fingerprint = getattr(request.core, "public_score_fingerprint", None)
        if score_policy is not None and type(score_policy) is not dict:
            raise ValueError("native request public score policy must be an exact dictionary")
        return decode_chronological_request_output_v2(output.as_dict(),
            opening_ns=opening_ns, closing_ns=closing_ns, n_symbols=n_symbols,
            request_fingerprint=request.signature, template_fingerprint=template.signature,
            policy_fingerprint=str(template.core.policy_fingerprint),
            public_score_policy=score_policy, public_score_fingerprint=score_fingerprint)
    except BaseException as error:
        error.quantbt_committed_native_output = output
        error.quantbt_prepared_request = request
        raise


__all__ = ["ChronologicalPreparedSnapshotV2", "decode_chronological_request_output_v2", "consume_chronological_output"]
