"""Exact native order-transition DTO; no matching or financial state mutation."""
from dataclasses import dataclass
from collections.abc import Mapping

from .native_event_chronology_wire import _float, _integer, _need
from ..core.generated_chronology_contracts import CHRONOLOGY_BUNDLE_FINGERPRINT

JOURNAL_SCHEMA = "quantbt.native_event.chronology_order_journal.v1"


@dataclass(frozen=True, slots=True)
class ChronologyOrderJournalV1:
    bar_index: int
    records: tuple | None


def decode_chronological_order_journal_v1(payload, *, step, n_symbols, retained=True,profile=None,owned_policy=False,capacity_policy=False):
    _need(type(retained) is bool, "explicit order-journal retention")
    _integer(n_symbols, 1)
    _need(isinstance(payload, Mapping) and set(payload) ==
          {"schema", "bundle_fingerprint", "bar_index", "records"}, "exact order-journal fields")
    _need(payload["schema"] == JOURNAL_SCHEMA, "order-journal schema")
    from .native_event_chronology_wire import wire_binding
    _need(type(owned_policy) is bool,'explicit owned codec binding')
    _need(type(capacity_policy) is bool and (not capacity_policy or owned_policy),'explicit V2 capacity codec binding')
    _need(payload["bundle_fingerprint"] == wire_binding(profile)[2], "order-journal bundle")
    _need(_integer(payload["bar_index"]) == step.bar_index, "order-journal committed bar")
    rows = payload["records"]
    _need((rows is not None) == retained, "order-journal retention identity")
    if rows is None:
        return ChronologyOrderJournalV1(step.bar_index, None)
    _need(isinstance(rows, tuple) and 4 + 25 * len(rows) <= 100_000, "bounded order-journal tuple")
    base = step.base_values()
    previous = ((0, -1, 0.0), 0, 0)
    filled = set()
    for row in rows:
        _need(isinstance(row, tuple) and len(row) == 24, "order-journal row24")
        event, fill = _integer(row[0]), _integer(row[1])
        phase, segment, fraction = _integer(row[2], 0, 2), _integer(row[3], -1, 2), _float(row[4])
        point = (phase, segment, fraction)
        _need((phase == 0 and segment == -1 and fraction == 0.0)
              or (phase == 1 and segment >= 0 and 0.0 <= fraction <= 1.0)
              or (phase == 2 and segment == 2 and fraction == 1.0), "order-journal phase geometry")
        _need(point >= previous[0] and event >= previous[1] and fill >= previous[2], "order-journal native ordering")
        _need(event <= base["event_count"] and fill <= base["fill_count"], "order-journal native offsets")
        _need(any(record[0] == 0 and tuple(record[1:4]) == point
                  and record[6] <= event <= record[7] and record[8] <= fill <= record[9]
                  for record in step.records), "order-journal phase coverage")
        previous = (point, event, fill)
        _integer(row[5], 0, 7); _integer(row[6], 0, 3); _integer(row[7], -1)
        _integer(row[8], 0, n_symbols - 1)
        _need(type(row[9]) is int and row[9] in {-1, 1}, "order-journal side")
        _integer(row[10], 0, 3)
        for value in row[11:14]: _float(value, minimum=0.0)
        _need(row[11] > 0.0 and (row[10] not in {1, 3} or row[12] > 0.0)
              and (row[10] not in {2, 3} or row[13] > 0.0), "working quantity and price consistency")
        _need(row[6] in {0, 2} if row[5] == 2 else row[6] in {0, 1} if row[5] == 4 else
              row[6] == {0: 0, 1: 2, 3: 0, 5: 2, 6: 0, 7: 3}[row[5]],
              "order-journal transition/status consistency")
        _integer(row[14], 0, 3); _integer(row[15])
        for value in row[16:19]: _integer(value, -1)
        _integer(row[19], 0, 2); _integer(row[20], 0, 1); _integer(row[21], -1)
        _float(row[22], minimum=0.0); _integer(row[23], 0, 14 if capacity_policy else 13 if owned_policy else 8)
        _need(row[22] <= row[11] + 1e-12 and (row[5] != 7 or row[23] > 0),
              "actual quantity and rejection consistency")
        if row[5] == 4:
            _need(step.fills is not None and fill < len(step.fills) and fill not in filled,
                  "unique actual fill fact")
            actual = step.fills[fill]
            _need((row[7], row[8], row[9], row[22]) ==
                  (actual[0], actual[1], actual[2], actual[3]), "actual fill fact identity")
            _need(event < len(step.events) and step.events[event][0] == 4
                  and step.events[event][2] == row[7], "fill fact precedes its native event")
            filled.add(fill)
    _need(filled == set(range(base["fill_count"])), "complete actual fill facts")
    return ChronologyOrderJournalV1(step.bar_index, rows)
