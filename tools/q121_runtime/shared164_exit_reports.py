"""Market IOC exits in the fixed shared164 two-spot pilot."""
from .family164_oracle import _array, _require


def validate_exits(order, request, fills, ids, cols):
    """Only received acquisitions can fund the exit. Opening coins stay protected."""
    bundle = request.order_bundle
    at = bundle.decision_times[3]
    profile = bundle.profile
    effective = at + profile.submit_latency_ns
    clocks = (effective, effective, effective + profile.feedback_latency_ns)
    commands = _array(order, "command_ids", 4)
    # submitted_pair has checked lengths, ID masks and uniqueness on both entries.
    by_id = {int(row[0]): i for i, row in enumerate(commands)}
    allowed = {201 * 256, 202 * 256, 301, 302}
    for symbol in (0, 1):
        task = 401 + symbol
        parent = task * 256
        demand = sum(f.fill.lots for f in fills if f.task == task - 200 and f.received <= at)
        if not demand:
            continue
        allowed.add(parent)
        _require(parent in by_id, "missing shared exit command")
        i = by_id[parent]
        _check_command(order, i, symbol, demand, at)
        rows = [j for j, row in enumerate(ids) if int(row[1]) == parent or int(row[3]) == parent]
        sold = [f.fill for f in fills if f.task == task]
        _require(bool(rows) and len(sold) <= 1, "expected one exit opportunity per symbol")
        rejected = int(cols["codes"][rows[0], 0]) == 2
        _require(not (rejected and sold), "rejected exit has fills")
        # This pilot has one sell opportunity. The final IOC fill includes any canceled remainder.
        kinds = (2,) if rejected else (1, 3 if sold else 7)
        _require(len(rows) == len(kinds), "incomplete or duplicate exit response")
        for j, kind in zip(rows, kinds, strict=True):
            _check_report(ids[j], cols, j, symbol, kind, clocks, demand, sold)
    _require(set(by_id) == allowed and all(int(row[3]) in allowed for row in ids),
             "unexpected shared command or report")


def _check_command(order, i, symbol, demand, at):
    task = 401 + symbol
    parent = task * 256
    for field, expected in (
        ("ids", (parent, parent, task, 1)), ("keys", (0, symbol)), ("codes", (0, 0, 0, 1)),
        ("counts", (demand, None)), ("times", (at, None)), ("flags", (False, False)),
    ):
        name = "command_" + field
        data = _array(order, name, len(expected), kind="b" if field == "flags" else "iu")
        valid = _array(order, name + "_valid", len(expected), kind="b")
        _require(len(data) == len(valid) and i < len(data), "incomplete exit command columns")
        actual = tuple(int(v) if ok else None for v, ok in zip(data[i], valid[i], strict=True))
        _require(actual == expected, "shared exit command differs: " + field)
    _require(_array(order, "command_sides_valid", kind="b")[i]
             and int(_array(order, "command_sides", kind="i")[i]) == -1, "exit must sell")


def _check_report(row, cols, i, symbol, kind, clocks, demand, sold):
    task = 401 + symbol
    parent = task * 256
    filled = kind == 3
    _require(all(cols["ids_valid"][i, :5]) and tuple(map(int, row[1:5])) == (parent, task, parent, 1)
             and all(cols["keys_valid"][i]) and tuple(map(int, cols["keys"][i])) == (symbol, 0)
             and cols["sides_valid"][i] and int(cols["sides"][i]) == -1,
             "shared exit response identity differs")
    _require(tuple(map(int, cols["times"][i])) == clocks and int(cols["codes"][i, 0]) == kind
             and tuple(map(bool, cols["codes_valid"][i])) == (True, filled)
             and bool(cols["fill_price_valid"][i]) == filled,
             "shared exit response clock or kind differs")
    _require(bool(cols["ids_valid"][i, 5]) == filled
             and (not filled or int(row[5]) == int(row[0]) == int(sold[0].fill_id)),
             "shared exit fill watermark differs")
    lots = sold[0].lots if filled else 0
    working = demand if kind == 1 else 0
    expected = (0 if kind == 2 else demand, lots, working, demand - lots - working, lots)
    _require(0 <= lots <= demand and all(cols["quantities_valid"][i])
             and tuple(map(int, cols["quantities"][i])) == expected,
             "shared exit lots or IOC remainder differs")
