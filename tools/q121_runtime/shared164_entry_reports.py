"""Entry and cancel responses for the fixed two-spot shared164 pilot only."""
from .family164_oracle import _array, _require
from .shared164_provenance import submitted_pair
from .spot164_math import fill_fees
from .stage3164_shared_actual import _BUDGET


def validate_entries(order, request, fills):
    """Join original command, cumulative quote spend and terminal cancellation."""
    ids = _array(order, "report_ids", 6)
    n = len(ids)
    columns = {}
    for field, width, kind in (
        ("ids_valid", 6, "b"), ("keys", 2, "iu"), ("keys_valid", 2, "b"),
        ("sides", 1, "i"), ("sides_valid", 1, "b"), ("codes", 2, "iu"),
        ("codes_valid", 2, "b"), ("quantities", 5, "i"), ("quantities_valid", 5, "b"),
        ("fill_price_valid", 1, "b"), ("times", 3, "i"),
    ):
        values = _array(order, "report_" + field, width, kind=kind)
        _require(len(values) == n, "incomplete shared report columns")
        columns[field] = values
    counts = _array(order, "command_counts", 2, kind="i")
    valid = _array(order, "command_counts_valid", 2, kind="b")
    _require(len(counts) == len(valid) == len(_array(order, "command_ids", 4)), "incomplete command quantities")
    for symbol in (0, 1):
        _entry(order, request, fills, ids, columns, counts, valid, symbol)
    return ids, columns


def _entry(order, request, fills, ids, cols, counts, valid, symbol):
    task = 201 + symbol
    parent, cancel = task * 256, task + 100
    place, requested = submitted_pair(order, request, task=task, order_id=parent,
        command_id=cancel, revision=1, account=0, symbol=symbol, side=1)
    _require(place < len(counts) and valid[place, 0] and int(counts[place, 0]) == _BUDGET,
             "shared entry budget differs")
    rows = [i for i, row in enumerate(ids) if int(row[1]) == parent or int(row[3]) in (parent, cancel)]
    own = [row.fill for row in fills if row.task == task]
    _require(len(rows) == len(own) + 2, "entry requires place, fills and one cancel response")
    accepted = int(cols["codes"][rows[0], 0]) == 1
    _require(accepted or not own, "rejected entry has fills")
    profile = request.order_bundle.profile
    entry_at = request.order_bundle.decision_times[1] + profile.submit_latency_ns
    spent = lots = 0
    watermark = None
    for j, i in enumerate(rows):
        report_id, order_id, actual_task, command, revision, mark = map(int, ids[i])
        initial, terminal = j == 0, j == len(rows) - 1
        at = int(cols["times"][i, 1])
        expected_command = cancel if terminal or (not initial and at > requested) else parent
        _require(all(cols["ids_valid"][i, :5]) and all(cols["keys_valid"][i])
                 and cols["sides_valid"][i] and int(cols["sides"][i]) == 1
                 and tuple(map(int, cols["keys"][i])) == (symbol, 0)
                 and (order_id, actual_task, command, revision) == (parent, task, expected_command, 1),
                 "shared entry report lineage differs")
        if initial or terminal:
            effective = requested + profile.cancel_latency_ns if terminal else entry_at
            _require(tuple(map(int, cols["times"][i])) ==
                     (effective, effective, effective + profile.feedback_latency_ns),
                     "entry or cancel response clock differs")
            kind = (7 if terminal else 1) if accepted else 2
            _require(int(cols["codes"][i, 0]) == kind and not cols["codes_valid"][i, 1]
                     and not cols["fill_price_valid"][i], "entry or cancel response kind differs")
        else:
            fill = own[j - 1]
            _require(int(cols["codes"][i, 0]) == 3, "expected entry fill")
            leg = fill.leg
            spent += leg.quote.count(fill.lots * leg.quantity_quantum * fill.price_ticks * leg.price_quantum)
            spent += sum(f.count for f in fill_fees(fill) if f.currency == leg.quote)
            lots += fill.lots
            watermark = report_id
        _require(bool(cols["ids_valid"][i, 5]) == (watermark is not None)
                 and (watermark is None or mark == watermark), "entry execution watermark differs")
        remaining = _BUDGET - spent
        working = remaining if accepted and not terminal else 0
        expected = (_BUDGET if accepted else 0, spent, working, remaining - working, lots)
        _require(all(cols["quantities_valid"][i])
                 and tuple(map(int, cols["quantities"][i])) == expected,
                 "shared cumulative quote or lot counts differ")
