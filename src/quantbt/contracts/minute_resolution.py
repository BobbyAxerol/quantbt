"""Declared parent signal and causal data-role evidence for minute preparation."""

from bisect import bisect_right
from dataclasses import dataclass
from decimal import Decimal, localcontext

from ._shared import ContractError, content_digest
from .bundle import MiniDataRowV1, QualifiedMiniBundle, _confirmed_minute_bars, _instant, _verified_content
from .data import DataIntervalV1, DataRequirementV1


@dataclass(frozen=True, slots=True)
class MinuteRoleEvidenceV1:
    requirement: DataRequirementV1
    record_ids: tuple[str | None, ...]
    status: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class MinuteResolutionV1:
    parent_signal: MiniDataRowV1
    execution_rows: tuple[MiniDataRowV1, ...]
    signal_consistency: str
    mismatched_fields: tuple[str, ...]
    role_evidence: tuple[MinuteRoleEvidenceV1, ...]
    parent_source_sha256: str
    minute_source_sha256: str
    known_at_ns: int
    schema: str = "quantbt.minute-resolution.v1"

    @property
    def fingerprint(self):
        return content_digest(self)


def _layer_key(layer):
    return layer.instrument_id, layer.kind, layer.role


def _bar_units(layer):
    return (layer.role, layer.unit, layer.base_asset_id, layer.quote_asset_id, layer.settlement_asset_id,
            layer.price_scale, layer.quantity_scale)


def _signal_check(signal, bars, signal_layer, execution_layer):
    if _bar_units(signal_layer) != _bar_units(execution_layer):
        return "INCOMPARABLE_ROLE_OR_UNITS", ()
    values = tuple(row.payload for row in bars)
    with localcontext() as ctx:
        ctx.prec = 160
        ctx.Emax, ctx.Emin = 200, -200
        aggregate = {
            "open": Decimal(values[0]["open"]),
            "high": max(Decimal(v["high"]) for v in values),
            "low": min(Decimal(v["low"]) for v in values),
            "close": Decimal(values[-1]["close"]),
            "volume": sum((Decimal(v["volume"]) for v in values), Decimal(0)),
        }
    payload = signal.payload
    fields = tuple(field for field, value in aggregate.items() if Decimal(payload[field]) != value)
    return ("DIFFERS_FROM_EXECUTION_AGGREGATE" if fields else "MATCHES_EXECUTION_AGGREGATE"), fields


def _role_evidence(need, rows, clocks, request, cutoff):
    if need not in request.requirements:
        return MinuteRoleEvidenceV1(need, (None,) * len(clocks), ("ROLE_NOT_QUALIFIED",) * len(clocks))
    starts = tuple(row.effective_from_ns for row in rows)
    result = []
    for clock in clocks:
        index = bisect_right(starts, clock) - 1
        row = rows[index] if index >= 0 else None
        frontier = min(clock, cutoff)
        if not request.interval.start_ns <= clock < request.interval.end_ns:
            result.append((None, "OUTSIDE_REQUEST"))
        elif row is None:
            result.append((None, "MISSING"))
        elif row.known_ns > frontier or (row.available_ns is not None and row.available_ns > frontier):
            result.append((None, "UNAVAILABLE"))
        elif clock - row.event_ns > need.max_staleness_ns:
            result.append((None, "STALE"))
        elif clock >= row.effective_to_ns:
            result.append((None, "MISSING"))
        else:
            result.append((row.record_id, "READY"))
    return MinuteRoleEvidenceV1(need, tuple(row[0] for row in result), tuple(row[1] for row in result))


def resolve_minute_data(parent_bundle: QualifiedMiniBundle, minute_bundle: QualifiedMiniBundle, *,
                        instrument_id: str, parent: DataIntervalV1, signal_role: str, known_at_ns: int,
                        required_inputs: tuple[DataRequirementV1, ...] = ()) -> MinuteResolutionV1:
    """Prepare trade-minute coverage while keeping the supplied signal and its authority."""
    if type(parent_bundle) is not QualifiedMiniBundle or type(minute_bundle) is not QualifiedMiniBundle:
        raise TypeError("minute preparation requires exact qualified bundles")
    if (type(required_inputs) is not tuple or len(required_inputs) > 128
            or any(type(need) is not DataRequirementV1 for need in required_inputs)):
        raise TypeError("declare a bounded tuple of typed input requirements")
    keys = tuple(_layer_key(need) for need in required_inputs)
    if len(set(keys)) != len(keys) or any(need.kind == "ohlcv" for need in required_inputs):
        raise ContractError("MINUTE_DEPENDENCY_SCOPE", "required_inputs", "declare distinct non-bar roles")
    cutoff = _instant(known_at_ns, "known_at_ns")
    parent_layers, parent_rows, _, parent_witness = _verified_content(
        parent_bundle.manifest_bytes, parent_bundle.rows_bytes, parent_bundle.request)
    minute_layers, minute_rows, _, minute_witness = _verified_content(
        minute_bundle.manifest_bytes, minute_bundle.rows_bytes, minute_bundle.request)
    bars = _confirmed_minute_bars(minute_rows, minute_bundle.request, instrument_id=instrument_id,
        role="trade_price", parent=parent, known_at_ns=cutoff)
    if bars[0].clock_role != "execution_observation":
        raise ContractError("MINUTE_EXECUTION_ROLE", "trade_price", "trade bars require explicit execution observation access")

    signal_key = instrument_id, "ohlcv", signal_role
    request = parent_bundle.request
    if (not any(_layer_key(need) == signal_key for need in request.requirements)
            or not request.interval.start_ns <= parent.end_ns < request.interval.end_ns):
        raise ContractError("PARENT_SIGNAL_SCOPE", "signal_role", "parent signal must be within its qualified request")
    candidates = [row for row in parent_rows if row.key == signal_key and row.event_ns == parent.end_ns
                  and row.payload["open_ns"] == parent.start_ns]
    if len(candidates) != 1:
        raise ContractError("PARENT_SIGNAL_MISSING", "parent", "require one supplied bar on the explicit parent interval")
    signal, = candidates
    if (signal.clock_role != "strategy_information" or signal.available_ns is None
            or signal.known_ns > cutoff or signal.available_ns > cutoff):
        raise ContractError("PARENT_SIGNAL_UNAVAILABLE", "known_at_ns", "parent signal is outside its strategy frontier")
    parent_layer = next(layer for layer in parent_layers.layers if _layer_key(layer) == signal_key)
    trade_layer = next(layer for layer in minute_layers.layers if _layer_key(layer) == bars[0].key)
    consistency, fields = _signal_check(signal, bars, parent_layer, trade_layer)
    clocks = tuple(row.event_ns for row in bars)
    grouped = {key: [] for key in keys}
    for row in minute_rows:
        if row.key in grouped:
            grouped[row.key].append(row)
    evidence = tuple(_role_evidence(need, grouped[key], clocks, minute_bundle.request, cutoff)
                     for need, key in zip(required_inputs, keys))
    return MinuteResolutionV1(signal, bars, consistency, fields, evidence,
                              content_digest(parent_witness), content_digest(minute_witness), cutoff)
