"""Validate retained native V2 chronology facts without executing or reducing them."""
from __future__ import annotations

from collections.abc import Mapping

from .native_event_chronology_wire import (
    I64_MIN, U64_MAX, _coverage, _float, _integer, _need, _vector,
)


_RETENTION_FIELDS = frozenset(("row_limit", "retained_rows", "dropped_rows", "truncated"))
_RECORD_WIDTHS = (10, 9, 11, 13)


def _scalar(value):
    # Only caller/root arrays use NumPy scalars; trace cells stay strictly typed.
    return value.item() if hasattr(value, "item") else value


def _at(payload, name, index):
    return _scalar(payload[name][index])


def _clocks(opening_ns, closing_ns):
    opening = opening_ns.tolist() if hasattr(opening_ns, "tolist") else opening_ns
    closing = closing_ns.tolist() if hasattr(closing_ns, "tolist") else closing_ns
    _need(isinstance(opening, (tuple, list)) and isinstance(closing, (tuple, list))
          and len(opening) == len(closing) and len(opening) > 0, "aligned caller clocks")
    previous = None
    for first, end in zip(opening, closing):
        _integer(first, I64_MIN + 1)
        _integer(end, I64_MIN + 1)
        _need(first < end and (previous is None or previous <= first), "caller clock bounds")
        previous = end
    return opening, closing


def _retention(value, serialized):
    _need(isinstance(value, Mapping) and set(value) == _RETENTION_FIELDS,
          "exact retention fields")
    limit = _integer(value["row_limit"], maximum=U64_MAX)
    retained = _integer(value["retained_rows"], maximum=U64_MAX)
    dropped = _integer(value["dropped_rows"], maximum=U64_MAX)
    _need(type(value["truncated"]) is bool and value["truncated"] == (dropped > 0),
          "dropped/truncated identity")
    _need(retained == serialized and retained <= limit, "serialized retention row budget")
    _need(not dropped or retained == limit, "dropped rows require an exhausted row budget")


def _point(phase, segment, fraction):
    _integer(phase, 0, 2)
    _integer(segment, -1, 2)
    _float(fraction)
    _need((phase == 0 and segment == -1 and fraction == 0.0)
          or (phase == 1 and segment >= 0 and 0.0 <= fraction <= 1.0)
          or (phase == 2 and segment == 2 and fraction == 1.0), "phase geometry")
    return phase, segment, fraction


def _bar_slices(column, n_bars):
    slices = {}
    previous = -1
    for index, value in enumerate(column):
        bar = _integer(_scalar(value), 0, n_bars - 1)
        _need(bar >= previous, "canonical detail bar ordering")
        first = slices[bar][0] if bar == previous else index
        slices[bar] = (first, index + 1)
        previous = bar
    return slices


def _fill_prefix(payload, events, fills, *, whole):
    event_first, event_end = events
    fill_first, fill_end = fills
    prefix = [0]
    for index in range(event_first, event_end):
        filled = _at(payload, "event_kind", index) == 4
        if filled:
            actual = fill_first + prefix[-1]
            if actual < fill_end:
                _need((_at(payload, "event_order_id", index), _at(payload, "event_symbol", index))
                      == (_at(payload, "fill_order_id", actual), _at(payload, "fill_symbol", actual)),
                      "native fill/event lineage")
        prefix.append(prefix[-1] + int(filled))
    if whole:
        _need(prefix[-1] == fill_end - fill_first, "one native FILL event per actual fill")
    return prefix


def _insertion(event, fill, prefix):
    if event < len(prefix):
        _need(prefix[event] == fill, "native event/fill insertion offsets")


def _records(rows, *, opening, closing, n_symbols, event_bound, fill_bound, whole, prefix):
    spans, pending = [], []
    previous_point = (0, -1, 0.0)
    covered = last_extra = (0, 0)
    funding = liquidation = None
    for row in rows:
        _need(isinstance(row, tuple) and len(row) >= 1, "record tuple")
        kind = _integer(row[0], 0, 3)
        _need(len(row) == _RECORD_WIDTHS[kind], "exact record row fields")
        point = _point(*row[1:4])
        _need((_integer(row[4], I64_MIN + 1), _integer(row[5], I64_MIN + 1))
              == (opening, closing), "exact record clocks")
        _need(point >= previous_point, "record point ordering")
        previous_point = point
        if kind == 0:
            first, end, fill_first, fill_end = row[6:]
            _need(_integer(first) <= _integer(end) <= event_bound
                  and _integer(fill_first) <= _integer(fill_end) <= fill_bound, "phase span bounds")
            _need(first >= covered[0] and fill_first >= covered[1], "monotone phase offsets")
            if whole:
                _need((first, fill_first) == covered, "contiguous phase spans")
            _need(all(at == point and first <= event <= end and fill_first <= fill <= fill_end
                      for at, event, fill in pending), "extra records belong to their phase span")
            pending.clear()
            _insertion(first, fill_first, prefix)
            _insertion(end, fill_end, prefix)
            covered = end, fill_end
            spans.append((point, first, end, fill_first, fill_end))
            continue
        event, fill = _integer(row[6]), _integer(row[7])
        _need(covered[0] <= event <= event_bound and covered[1] <= fill <= fill_bound
              and event >= last_extra[0] and fill >= last_extra[1], "extra record offsets")
        _insertion(event, fill, prefix)
        last_extra = event, fill
        pending.append((point, event, fill))
        if kind == 1:
            _integer(row[8])
        elif kind == 2:
            _need(funding is None and point[0] == 2, "single close funding witness")
            funding = _float(row[8])
            _vector(row[9], n_symbols)
            _vector(row[10], n_symbols, positive=True)
        else:
            _need(liquidation is None, "single liquidation witness")
            _float(row[8])
            _float(row[9], minimum=0.0)
            liquidation = _integer(row[10], 1, 3)
            _vector(row[11], n_symbols)
            _vector(row[12], n_symbols, positive=True)
    if whole:
        _need(not pending, "extra records need a committed phase span")
        _coverage([(row[1], row[2]) for row in spans], covered[0])
        _coverage([(row[3], row[4]) for row in spans], covered[1])
    return spans, covered, funding, liquidation


def _commands(rows, event_bound, *, payload, events, orders):
    previous_end = 0
    for index, row in enumerate(rows):
        _need(isinstance(row, tuple) and len(row) == 10, "exact command row fields")
        _need(_integer(row[0]) == index, "stable local command row")
        _integer(row[1], -1)
        action = _integer(row[2], I64_MIN)
        _integer(row[3], -1)
        _integer(row[4], -1)
        _need(type(row[5]) is bool, "exact command accepted boolean")
        reason = _integer(row[6], 0, 8)
        _need((row[5] and reason == 0) or (not row[5] and reason > 0), "command acceptance/reason")
        _need(0 <= action <= 4 or (not row[5] and reason == 6), "unsupported action rejection")
        _integer(row[7])
        first, end = _integer(row[8]), _integer(row[9])
        _need(previous_end <= first < end <= event_bound, "command event span bounds")
        previous_end = end
        if not row[5]:
            _need(not any(isinstance(order, tuple) and len(order) == 24
                          and order[21] == row[1] and first <= order[0] < end
                          and (order[5] in {0, 6} or order[5] == 2 and order[6] == 0)
                          for order in orders), "rejected command/accepted order provenance")
        available = events[1] - events[0]
        for offset in range(first, min(end, available)):
            actual = events[0] + offset
            kind = _at(payload, "event_kind", actual)
            status = _at(payload, "event_status", actual)
            code = _at(payload, "event_reject_code", actual)
            _need((kind != 7 and code == 0) if row[5] else
                  (kind == 7 and status == 3 and code == reason),
                  "command outcome/canonical event identity")
            if offset == first and row[5]:
                _need(kind == {0: 0, 1: 1, 2: 2, 3: 3, 4: 1}[action],
                      "command action/canonical completion identity")
            if action in {0, 2} or offset == first:
                expected_order = -1 if action in {1, 3} else row[3]
                _need(_at(payload, "event_order_id", actual) == expected_order,
                      "command order/canonical identity")


def _order_event(row, payload, actual, commands):
    kind, status, order, symbol, reason = row[5], row[6], row[7], row[8], row[23]
    canonical = tuple(_at(payload, name, actual) for name in (
        "event_kind", "event_status", "event_order_id", "event_symbol", "event_reject_code"))
    if kind in {0, 4, 5, 6, 7} or (kind == 2 and status == 0):
        _need(canonical == (kind, status, order, symbol, reason),
              "order journal native event identity")
    elif kind == 3:
        _need(canonical == (3, 1, -1, symbol, 0)
              and _at(payload, "event_target_id", actual) == order,
              "amend journal/native completion identity")
    elif kind == 1:
        cancel_all = any(command[2] == 4 and command[5] and command[7] > 0
                         and command[8] <= row[0] < command[9] for command in commands)
        _need(canonical[0] == 1 and canonical[1] in {1, 2} and canonical[4] == 0
              and (canonical[3] == symbol or cancel_all and canonical[3] == -1)
              and (canonical[2] == order or _at(payload, "event_target_id", actual) == order or cancel_all),
              "cancel journal/native completion identity")
    else:
        # A replace releases the old slot before its success/rejection event;
        # requested target can be an alias, so do not invent old-slot identity.
        _need(any(command[2] == 2 and command[8] <= row[0] < command[9]
                  and canonical[0] == (2 if command[5] else 7)
                  and canonical[2] == command[3]
                  and _at(payload, "event_target_id", actual) == command[4]
                  for command in commands), "replace release/completion provenance")


def _orders(rows, *, spans, event_bound, fill_bound, whole, payload, events, fills, prefix, commands,
            n_symbols):
    previous_point, previous_offsets = (0, -1, 0.0), (0, 0)
    filled = set()
    span_index = 0
    for row in rows:
        _need(isinstance(row, tuple) and len(row) == 24, "exact order row fields")
        event, fill = _integer(row[0]), _integer(row[1])
        point = _point(*row[2:5])
        _need(point >= previous_point and event >= previous_offsets[0]
              and fill >= previous_offsets[1], "order journal ordering")
        _need(event < event_bound and fill <= fill_bound, "order journal offset bounds")
        previous_point, previous_offsets = point, (event, fill)
        _insertion(event, fill, prefix)
        if whole:
            while span_index < len(spans) and (
                spans[span_index][0] < point or (spans[span_index][0] == point and (
                    spans[span_index][2] <= event or spans[span_index][4] < fill))
            ):
                span_index += 1
            _need(span_index < len(spans) and spans[span_index][0] == point
                  and spans[span_index][1] <= event < spans[span_index][2]
                  and spans[span_index][3] <= fill <= spans[span_index][4], "order journal phase coverage")
        else:
            while span_index < len(spans) and spans[span_index][2] <= event:
                span_index += 1
            if span_index < len(spans) and spans[span_index][1] <= event:
                span = spans[span_index]
                _need(span[0] == point and span[3] <= fill <= span[4],
                      "retained order journal phase coverage")
        kind, status = _integer(row[5], 0, 7), _integer(row[6], 0, 3)
        _integer(row[7])
        _integer(row[8], 0, n_symbols - 1)
        _need(type(row[9]) is int and row[9] in {-1, 1}, "order side")
        order_type = _integer(row[10], 0, 3)
        qty = _float(row[11], minimum=0.0)
        price, trigger = _float(row[12], minimum=0.0), _float(row[13], minimum=0.0)
        _need(qty > 0.0 and (order_type not in {1, 3} or price > 0.0)
              and (order_type not in {2, 3} or trigger > 0.0), "working quantity/price consistency")
        _integer(row[14], 0, 3)
        _integer(row[15], 0, 1)
        for value in row[16:19]:
            _integer(value, -1)
        _integer(row[19], 0, 2)
        _integer(row[20], 0, 1)
        _integer(row[21], -1)
        actual_qty = _float(row[22], minimum=0.0)
        reason = _integer(row[23], 0, 8)
        _need(actual_qty <= qty and (kind in {1, 7} or reason == 0)
              and (kind != 6 or row[20] == 0), "order quantity/reason consistency")
        _need(status in {0, 2} if kind == 2 else status in {0, 1} if kind == 4 else
              status == {0: 0, 1: 2, 3: 0, 5: 2, 6: 0, 7: 3}[kind], "order transition/status")
        _need(kind not in {0, 2, 3, 6, 7} or actual_qty == 0.0, "non-fill transition quantity")
        _need(kind != 7 or reason > 0, "order rejection reason")
        native_event = events[0] + event
        if native_event < events[1]:
            _order_event(row, payload, native_event, commands)
        if kind != 4:
            continue
        _need(actual_qty > 0.0 and fill < fill_bound and fill not in filled, "unique actual fill fact")
        filled.add(fill)
        actual = fills[0] + fill
        if actual < fills[1]:
            _need((row[7], row[8], row[9], row[10], actual_qty) == tuple(
                _at(payload, name, actual) for name in (
                    "fill_order_id", "fill_symbol", "fill_side", "fill_order_type", "fill_qty")),
                "order journal actual fill identity")
    if whole:
        _need(len(filled) == fill_bound, "complete order journal fill facts")


def _witnesses(payload, bar, n_symbols, *, whole, funding, liquidation):
    posted = _at(payload, "funding", bar)
    _need(funding == posted if funding is not None else not whole or posted == 0.0,
          "funding posting/witness identity")
    current = payload["liquidated"] and payload["liquidation_bar"] == bar
    if whole:
        _need((liquidation is not None) == current, "current liquidation witness identity")
    if liquidation is not None:
        _need(current and liquidation == payload["liquidation_reason"], "liquidation reason identity")
    if payload["liquidated"] and bar >= payload["liquidation_bar"]:
        _need(all(_at(payload, name, bar) == 0.0 for name in (
            "equity", "initial_margin", "maintenance_margin")) and all(
                _at(payload, "positions", bar * n_symbols + symbol) == 0.0
                for symbol in range(n_symbols)), "zero liquidation projection")


def validate_prepared_chronology_trace(trace, *, payload, opening_ns, closing_ns, n_symbols) -> None:
    """Check a sidecar against already validated native V2 root/profile arrays.

    A retained detail prefix is not an actual per-bar count. Only complete detail
    or a whole sidecar's own committed spans can supply those local bounds.
    Missing facts in a truncated sink are never manufactured or certified whole.
    """
    _integer(n_symbols, 1)
    opening, closing = _clocks(opening_ns, closing_ns)
    n_bars = len(opening)
    claimed_complete = payload["audit_complete"]
    _need(claimed_complete is None or type(claimed_complete) is bool, "exact audit completeness")
    if trace is None:
        _need(claimed_complete is not True, "complete audit requires chronology")
        return
    _need(isinstance(trace, Mapping) and set(trace) == _RETENTION_FIELDS | {"bars"},
          "exact trace fields")
    bars = trace["bars"]
    _need(isinstance(bars, tuple), "trace bars tuple")
    serialized = 0
    for row in bars:
        _need(isinstance(row, tuple) and len(row) == 4, "exact bar row fields")
        _need(all(isinstance(rows, tuple) for rows in row[1:]), "bar fact tuples")
        serialized += 1 + sum(len(rows) for rows in row[1:])
    _retention({name: trace[name] for name in _RETENTION_FIELDS}, serialized)
    _need(trace["dropped_rows"] >= n_bars - len(bars), "missing bar rows need retention debit")
    whole = not trace["truncated"]
    detail = payload["detail_retention"]
    if detail is not None:
        _retention(detail, len(payload["fill_bar"]) + len(payload["event_bar"]))
    detail_whole = detail is not None and not detail["truncated"]
    _need(claimed_complete is not True or (whole and detail_whole), "incomplete sinks cannot be complete")
    fill_total = _integer(payload["fill_count"])
    event_total = _integer(payload["event_count"])
    if detail is not None:
        _need(detail["retained_rows"] + detail["dropped_rows"] == fill_total + event_total,
              "canonical detail retention totals")
    fill_slices = _bar_slices(payload["fill_bar"], n_bars) if detail is not None else {}
    event_slices = _bar_slices(payload["event_bar"], n_bars) if detail is not None else {}
    if whole:
        _need(len(bars) == n_bars, "whole trace requires all bars")
    previous_bar = -1
    covered_events = covered_fills = 0
    for index, (bar, records, commands, orders) in enumerate(bars):
        _integer(bar, 0, n_bars - 1)
        _need(bar > previous_bar, "strict trace bar ordering")
        if whole:
            _need(bar == index, "whole trace bar sequence")
        previous_bar = bar
        events, fills = event_slices.get(bar, (0, 0)), fill_slices.get(bar, (0, 0))
        event_count, fill_count = events[1] - events[0], fills[1] - fills[0]
        event_bound = event_count if detail_whole else event_total
        fill_bound = fill_count if detail_whole else fill_total
        prefix = _fill_prefix(payload, events, fills, whole=detail_whole)
        spans, covered, funding, liquidation = _records(records, opening=opening[bar], closing=closing[bar],
            n_symbols=n_symbols, event_bound=event_bound, fill_bound=fill_bound, whole=whole, prefix=prefix)
        if whole:
            if detail_whole:
                _coverage([(row[1], row[2]) for row in spans], event_count)
                _coverage([(row[3], row[4]) for row in spans], fill_count)
            else:
                _need(event_count <= covered[0] and fill_count <= covered[1], "retained detail span bounds")
            event_bound, fill_bound = covered
            covered_events += event_bound
            covered_fills += fill_bound
        _commands(commands, event_bound, payload=payload, events=events, orders=orders)
        _orders(orders, spans=spans, event_bound=event_bound, fill_bound=fill_bound, whole=whole,
                payload=payload, events=events, fills=fills, prefix=prefix, commands=commands, n_symbols=n_symbols)
        _witnesses(payload, bar, n_symbols, whole=whole, funding=funding, liquidation=liquidation)
    if whole:
        _need((covered_events, covered_fills) == (event_total, fill_total), "whole trace canonical totals")
