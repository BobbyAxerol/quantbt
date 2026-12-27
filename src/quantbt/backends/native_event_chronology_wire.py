"""Strict detached chronology transport; no account, matching or metric logic."""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
import math

from ..core.event_contracts import (
    ORDER_EVENT_REJECT, ORDER_STATUS_REJECTED,
    REJECT_EXPIRED_REPLACEMENT, REJECT_FOK_INSUFFICIENT_QUANTITY,
)
from ..core.generated_chronology_contracts import CHRONOLOGY_BUNDLE_FINGERPRINT
from ..core.event_chronology_contract import EVENT_LIFECYCLE_V4_CHRONOLOGICAL

SCHEMA = "quantbt.native_event.chronology_step.v1"
DESCRIPTOR_SCHEMA = "quantbt.native_event.chronology_descriptor.v1"
BASE_FIELDS = (
    "equity", "fee", "turnover", "funding", "initial_margin", "maintenance_margin",
    "total_fee", "total_turnover", "total_funding", "total_rejected", "total_canceled",
    "fill_count", "event_count", "rejected_count", "canceled_count", "liquidated",
    "liquidation_bar", "liquidation_reason", "positions", "fills", "events", "active_orders",
    "fill_begin", "fill_end", "event_begin", "event_end", "order_delta_begin", "order_delta_end",
    "position_delta_begin", "position_delta_end",
)
STEP_FIELDS = frozenset(("schema", "bundle_fingerprint", "contract_id", "bar_index", "path",
    "legacy_event_count", "semantic_extra_count", "semantic_event_count", "semantic_event_begin",
    "semantic_event_end", "fills", "events", "records"))
I64_MIN, I64_MAX, U64_MAX = -(2**63), 2**63 - 1, 2**64 - 1


def _need(value, reason):
    if not value:
        raise ValueError("chronology transport: " + reason)


def _integer(value, minimum=0, maximum=I64_MAX):
    _need(type(value) is int and minimum <= value <= maximum, "exact integer units/range")
    return value


def _float(value, *, minimum=None):
    _need(type(value) is float and math.isfinite(value), "finite f64 value")
    _need(minimum is None or value >= minimum, "financial value range")
    return value


def _vector(value, size, *, positive=False):
    _need(isinstance(value, (list, tuple)) and len(value) == size, "aligned symbol vector")
    result = tuple(_float(item) for item in value)
    _need(not positive or all(item > 0.0 for item in result), "positive valuation prices")
    return result


def _coverage(intervals, count):
    cursor = 0
    for first, end in sorted((first, end) for first, end in intervals if first != end):
        _need(first == cursor, "phase spans must cover each row exactly once")
        cursor = end
    _need(cursor == count, "complete phase coverage")


def wire_binding(profile=None):
    from ..core.event_chronology_contract import ChronologicalOHLCV1
    from ..core.close_ingress import CloseIngressOHLCV1,EVENT_LIFECYCLE_V5_CLOSE_CHRONOLOGICAL
    from ..core.generated_close_ingress_contracts import CLOSE_INGRESS_BUNDLE_FINGERPRINT
    if type(profile) is CloseIngressOHLCV1:return EVENT_LIFECYCLE_V5_CLOSE_CHRONOLOGICAL,5,CLOSE_INGRESS_BUNDLE_FINGERPRINT
    _need(profile is None or type(profile) is ChronologicalOHLCV1,'exact chronology profile type')
    return EVENT_LIFECYCLE_V4_CHRONOLOGICAL,4,CHRONOLOGY_BUNDLE_FINGERPRINT


def validate_chronology_descriptor(value,*,profile=None):
    contract,code,bundle=wire_binding(profile)
    fields = {"schema", "contract_id", "contract_code", "bundle_fingerprint", "routes",
              "snapshot_schema", "legacy_registry_unchanged"}
    _need(isinstance(value, Mapping) and set(value) == fields, "exact descriptor fields")
    _need(value["schema"] == DESCRIPTOR_SCHEMA and value["snapshot_schema"] == SCHEMA, "descriptor version")
    _need(value["contract_id"] == contract, "descriptor contract")
    _need(type(value["contract_code"]) is int and value["contract_code"] == code, "descriptor code")
    _need(value["bundle_fingerprint"] == bundle, "descriptor bundle")
    _need(tuple(value["routes"]) == ("full_session_typed_step",), "descriptor route")
    _need(value["legacy_registry_unchanged"] is True, "frozen legacy registry")
    return True


@dataclass(frozen=True, slots=True)
class ChronologyStepSnapshotV1:
    base: tuple
    bar_index: int
    path: str
    records: tuple
    fills: tuple | None
    events: tuple | None
    semantic_event_begin: int
    semantic_event_end: int
    semantic_extra_count: int
    closeout: object = None

    def base_values(self):
        return dict(self.base)


def decode_chronological_step_v1(payload, *, bar_index, path, opening_ns, closing_ns,
                                n_symbols, semantic_event_begin=None, require_details=False,profile=None,owned_policy=False,
                                liquidation_policy=None,multipliers=None,calendar_ns=None,
                                capacity_opening_ns=None):
    """Validate one native snapshot against the caller's admitted exact clocks."""
    _integer(bar_index); _integer(n_symbols, 1)
    contract,_,bundle=wire_binding(profile)
    _need(type(owned_policy) is bool,'explicit owned codec binding')
    _integer(opening_ns, I64_MIN + 1); _integer(closing_ns, I64_MIN + 1)
    _need(opening_ns < closing_ns and path in {"OHLC", "OLHC"}, "declared clock/path")
    _need(isinstance(payload, Mapping) and set(payload) == {"base", "chronology"}, "exact envelope fields")
    wire = payload["chronology"]
    from ..core.native_closeout_facts import STEP_SCHEMA,closeout_witness
    from ..core.capacity_closeout import LiquidationCloseoutV2
    capacity_policy=type(liquidation_policy) is LiquidationCloseoutV2
    actual_closeout=liquidation_policy is not None
    if actual_closeout:
        from ..core.liquidation_closeout import LiquidationCloseoutV1
        _need(type(liquidation_policy) in (LiquidationCloseoutV1,LiquidationCloseoutV2),'exact native closeout policy required')
        liquidation_policy.__post_init__()
        _need(multipliers is not None and len(multipliers)==n_symbols,'explicit actual-closeout multipliers required')
    expected_fields=STEP_FIELDS|{'closeout_fee_rate','closeout'} if actual_closeout else STEP_FIELDS
    expected_schema=STEP_SCHEMA if actual_closeout else SCHEMA
    if capacity_policy:
        from ..core.native_capacity_closeout_witness import STEP_SCHEMA as CAPACITY_STEP_SCHEMA
        expected_fields=STEP_FIELDS|{'capacity_closeout_fee_rate','capacity_closeout'}
        expected_schema=CAPACITY_STEP_SCHEMA
    _need(isinstance(wire, Mapping) and set(wire) == expected_fields, "exact snapshot fields")
    _need(wire["schema"] == expected_schema and wire["contract_id"] == contract,
          "snapshot schema/contract")
    _need(wire["bundle_fingerprint"] == bundle, "snapshot bundle")
    _need(_integer(wire["bar_index"]) == bar_index and wire["path"] == path, "exact bar/path")
    source = payload["base"]
    if isinstance(source, Mapping):
        _need(set(source) == set(BASE_FIELDS), "exact base fields")
        base = dict(source)
    else:
        base = {name: getattr(source, name) for name in BASE_FIELDS}
    for name in BASE_FIELDS[:9]:
        _float(base[name])
    for name in ("fee", "turnover", "initial_margin", "maintenance_margin", "total_fee", "total_turnover"):
        _need(base[name] >= 0.0, "nonnegative account projection")
    for name in ("total_rejected", "total_canceled", "fill_count", "event_count", "rejected_count", "canceled_count"):
        _integer(base[name])
    for name in BASE_FIELDS[22:]:
        _integer(base[name], maximum=U64_MAX)
    _need(type(base["liquidated"]) is bool, "liquidation boolean")
    _integer(base["liquidation_bar"], -1, bar_index)
    _integer(base["liquidation_reason"], 0, 3)
    _need((base["liquidated"] and base["liquidation_bar"] >= 0 and base["liquidation_reason"] > 0)
          or (not base["liquidated"] and base["liquidation_bar"] == -1 and base["liquidation_reason"] == 0),
          "liquidation status identity")
    if base["positions"] is not None:
        base["positions"] = _vector(base["positions"], n_symbols)
    _need(all(base[name] is None for name in ("fills", "events", "active_orders")), "typed columns are the sole detail authority")
    _need(base["fill_end"] - base["fill_begin"] == base["fill_count"], "fill cursor/count")
    _need(base["event_end"] - base["event_begin"] == base["event_count"], "legacy event cursor/count")
    _need(base["order_delta_end"] - base["order_delta_begin"] == base["event_count"], "order delta cursor/count")
    _need(base["position_delta_end"] >= base["position_delta_begin"], "position delta cursor order")
    _need(_integer(wire["legacy_event_count"]) == base["event_count"], "legacy counter identity")
    beginning = _integer(wire["semantic_event_begin"], maximum=U64_MAX)
    end = _integer(wire["semantic_event_end"], maximum=U64_MAX)
    if semantic_event_begin is not None:
        _need(beginning == _integer(semantic_event_begin, maximum=U64_MAX), "semantic cursor continuity")
    fills, events = wire["fills"], wire["events"]
    _need(not require_details or (fills is not None and events is not None), "requested details unavailable")
    if fills is not None:
        _need(isinstance(fills, tuple) and len(fills) == base["fill_count"], "complete typed fills")
        for row in fills:
            _need(isinstance(row, tuple) and len(row) == 9, "fill row shape")
            _integer(row[0], -1); _integer(row[1], 0, n_symbols - 1)
            _need(type(row[2]) is int and row[2] in {-1, 1}, "fill side")
            _need(_float(row[3]) > 0.0 and _float(row[4]) > 0.0, "positive actual quantity/price")
            _float(row[5], minimum=0.0)
            for value in row[6:]: _integer(value)
            _need(row[8] <= 3, "fill order type")
    if events is not None:
        _need(isinstance(events, tuple) and len(events) == base["event_count"], "complete typed events")
        max_reject = 14 if capacity_policy else 13 if owned_policy else 8
        for row in events:
            _need(isinstance(row, tuple) and len(row) == 6, "event row shape")
            kind = _integer(row[0], 0, 7)
            status = _integer(row[1], 0, 3)
            _integer(row[2], -1)
            _integer(row[3], -1)
            _integer(row[4], -1, n_symbols - 1)
            reason = _integer(row[5])
            _need(reason <= max_reject or (kind == ORDER_EVENT_REJECT and status == ORDER_STATUS_REJECTED
                  and reason in (
                      REJECT_FOK_INSUFFICIENT_QUANTITY, REJECT_EXPIRED_REPLACEMENT,
                  )), "valid event rejection code")
        filled = [row for row in events if row[0] == 4]
        _need(len(filled) == base["fill_count"], "one native FILL event per actual fill")
        if fills is not None:
            _need(all(event[2] == fill[0] and event[4] == fill[1] for event, fill in zip(filled, fills)), "typed fill/event lineage")
    records = wire["records"]
    _need(isinstance(records, tuple) and len(records) <= 100_000, "bounded record tuple")
    normalized, event_spans, fill_spans, extras = [], [], [], []
    last_offsets = (0, 0)
    last_point = (-1, -1, 0.0)
    cells = 43 + (0 if base["positions"] is None else len(base["positions"]))
    cells += sum(len(row) + 1 for rows in (fills, events) if rows is not None for row in rows)
    covered = (0, 0)
    pending = []
    for row in records:
        _need(isinstance(row, tuple) and len(row) >= 6, "record tuple")
        kind, phase, segment, fraction, opening, closing = row[:6]
        _integer(kind, 0, 3); _integer(phase, 0, 2); _integer(segment, -1, 2); _float(fraction)
        _need((_integer(opening, I64_MIN + 1), _integer(closing, I64_MIN + 1)) == (opening_ns, closing_ns), "exact record clocks")
        _need((phase == 0 and segment == -1 and fraction == 0.0)
              or (phase == 1 and segment >= 0 and 0.0 <= fraction <= 1.0)
              or (phase == 2 and segment == 2 and fraction == 1.0), "phase/segment/fraction")
        _need(len(row) == {0: 10, 1: 9, 2: 11, 3: 13}[kind], "versioned record shape")
        cells += 1 + len(row) + sum(len(value) for value in row if isinstance(value, (list, tuple)))
        _need(cells <= 100_000, "snapshot cell budget")
        point = (phase, segment, fraction)
        _need(point >= last_point, "chronological point ordering")
        last_point = point
        if kind == 0:
            first, last, fill_first, fill_last = row[6:]
            _need(0 <= _integer(first) <= _integer(last) <= base["event_count"], "span event offsets")
            _need(0 <= _integer(fill_first) <= _integer(fill_last) <= base["fill_count"], "span fill offsets")
            _need((first, fill_first) == covered, "contiguous phase spans")
            _need(all(at == point and first <= offsets[0] <= last and fill_first <= offsets[1] <= fill_last
                      for at, offsets in pending), "extra records belong to their phase span")
            pending.clear(); covered = (last, fill_last)
            event_spans.append((first, last)); fill_spans.append((fill_first, fill_last))
        else:
            offsets = (_integer(row[6]), _integer(row[7]))
            _need(offsets[0] <= base["event_count"] and offsets[1] <= base["fill_count"], "extra record offsets")
            _need(offsets[0] >= last_offsets[0] and offsets[1] >= last_offsets[1], "stable extra order")
            last_offsets = offsets; extras.append(row); pending.append((point, offsets))
            if events is not None:
                _need(sum(event[0] == 4 for event in events[:offsets[0]]) == offsets[1], "extra insertion versus actual fills")
            if kind == 1:
                _integer(row[8], -1)
            elif kind == 2:
                _float(row[8]); row = (*row[:9], _vector(row[9], n_symbols), _vector(row[10], n_symbols, positive=True))
            else:
                _float(row[8]); _float(row[9], minimum=0.0); _integer(row[10], 1, 3)
                row = (*row[:11], _vector(row[11], n_symbols), _vector(row[12], n_symbols, positive=True))
        normalized.append(row)
    _coverage(event_spans, base["event_count"]); _coverage(fill_spans, base["fill_count"])
    _need(not pending, "extra records need a committed phase span")
    funding = [row[8] for row in extras if row[0] == 2]
    _need(len(funding) <= 1 and sum(funding) == base["funding"], "funding posting/witness identity")
    liquidations = [row for row in extras if row[0] == 3]
    current_liquidation = base["liquidated"] and base["liquidation_bar"] == bar_index
    _need(len(liquidations) == int(current_liquidation), "current liquidation witness identity")
    if current_liquidation:
        _need(liquidations[0][10] == base["liquidation_reason"], "liquidation reason identity")
    closeout=None
    if capacity_policy:
        from ..core.native_capacity_closeout_witness import capacity_closeout_witness
        from ..core.native_closeout_facts import SYSTEM_ID_BASE
        _need(_float(wire['capacity_closeout_fee_rate'],minimum=0.)==liquidation_policy.additional_fee_rate,'exact native capacity fee policy')
        closeout=capacity_closeout_witness(wire['capacity_closeout'],symbols=n_symbols,multipliers=multipliers,
            fee_rate=liquidation_policy.additional_fee_rate,bar=bar_index,positions=base['positions'],equity=base['equity'],
            liquidated=base['liquidated'],liquidation_bar=base['liquidation_bar'],
            opening_ns=tuple(map(int, profile.opening_ns if capacity_opening_ns is None else capacity_opening_ns)),
            calendar_ns=calendar_ns)
        system={} if closeout is None else {r[1][0]:r[1] for r in closeout['orders'] if r[0]==bar_index}
        if system:_need(fills is not None and events is not None,'actual capacity reductions require complete system fills')
        observed=[] if fills is None else [r for r in fills if r[0]>=SYSTEM_ID_BASE]
        _need(len(observed)==len(system),'complete once-only capacity system fills required')
        for fill in observed:
            _need(fill[0] in system,'capacity fill has no actual native system order')
            row=system[fill[0]]
            _need((fill[1],fill[2],fill[3],fill[4],fill[5],fill[6],fill[8])==
                (row[2],row[3],row[4],row[5],row[6]+row[7],13,0),'actual capacity fill identity/price/fees required')
    elif actual_closeout:
        _need(_float(wire['closeout_fee_rate'],minimum=0.)==liquidation_policy.additional_fee_rate,'exact native closeout fee policy')
        closeout=closeout_witness(wire['closeout'],symbols=n_symbols,fee_rate=liquidation_policy.additional_fee_rate,
            bar=bar_index,liquidated=base['liquidated'],liquidation_bar=base['liquidation_bar'],equity=base['equity'],multipliers=multipliers)
        if current_liquidation:
            _need(fills is not None and events is not None,'actual native closeout requires complete system fills')
            system={r[0]:r for r in closeout['orders']}
            observed=[r for r in fills if r[0] in system]
            _need(len(observed)==len(system),'complete once-only forced fills required')
            for fill in observed:
                row=system[fill[0]]
                _need((fill[1],fill[2],fill[3],fill[4],fill[5],fill[6],fill[8])==
                      (row[2],row[3],row[4],row[5],row[6]+row[7],13,0),'actual system fill identity/price/fees required')
    if base["liquidated"]:
        halted=(closeout['current_equity'] if capacity_policy else closeout['residual_equity']) if closeout is not None else 0.
        _need(base["equity"] == halted
              and base["initial_margin"] == base["maintenance_margin"] == 0.0
              and (base["positions"] is None or all(value == 0.0 for value in base["positions"])),
              "declared zero-equity liquidation projection")
    _need(_integer(wire["semantic_extra_count"]) == len(extras), "exact extra count")
    semantic_count = _integer(wire["semantic_event_count"])
    _need(semantic_count == base["event_count"] + len(extras) and end - beginning == semantic_count, "semantic counters/cursor")
    return ChronologyStepSnapshotV1(tuple((name, base[name]) for name in BASE_FIELDS), bar_index,
        path, tuple(normalized), fills, events, beginning, end, len(extras),closeout)
