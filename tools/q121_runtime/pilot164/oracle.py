"""Cold arithmetic for the five admitted U04-U07 pilots, never execution.

Inputs are captured public getters, not native objects. IDs in receipts come
from actual history/report buffers; no generated event ordinal is predicted.
"""
from fractions import Fraction
import math

__all__ = ("audit",)

DAY = 86_400_000_000_000
KEYS = ("U04-cash-19", "U04-cash-20", "U05-partial-one-lot",
        "U06-quota-grace-daily", "U07-main-cancel-remainder")
_REASON = "order risk initial deficit requires a nonreversing risk reduction"
_RISK = ("nav", "eligible_collateral", "gross_exposure", "initial_margin",
         "maintenance_margin", "initial_shortfall", "maintenance_shortfall",
         "currency_shortfall_risk_value")
_LAYOUTS = {
    "command_ids": ("uint64", ("command_id", "order_id", "task_id", "revision_id")),
    "command_times": ("int64", ("requested_at", "expires_at")),
    "command_counts": ("int64", ("demand_count", "price_ticks")),
    "command_codes": ("uint8", ("command_kind", "demand_unit", "style", "tif")),
    "order_ids": ("uint64", ("order_id", "task_id", "revision_id", "reservation_id",
                             "pending_command_id", "terminal_economic_ordinal")),
    "order_quantities": ("int64", ("original_total", "accepted_total", "filled", "leaves",
                                  "working", "pending_submission", "terminal_remainder", "actual_fill_lots")),
    "order_times": ("int64", ("expires_at", "terminal_economic_at", "terminal_available_at", "terminal_received_at")),
    "order_codes": ("uint8", ("demand_unit", "style", "tif", "lifecycle", "pending_action", "terminal_reason")),
    "report_ids": ("uint64", ("report_id", "order_id", "task_id", "command_id", "revision_id", "execution_detail_watermark")),
    "report_keys": ("uint32", ("symbol", "account")),
    "report_times": ("int64", ("economic_at", "available_at", "received_at")),
    "report_quantities": ("int64", ("accepted_count", "filled_count", "working_count", "terminal_unfilled_count", "actual_fill_lots")),
    "report_codes": ("uint8", ("report_kind", "liquidity_role")),
    "report_sides": ("int8", ("side",)),
    "report_fill_delta_lots": ("int64", ("fill_delta_lots",)),
    "report_fill_price_ticks": ("int64", ("fill_price_ticks",)),
    "report_fee_report_ids": ("uint64", ("report_id",)),
    "report_fee_currencies": ("uint32", ("currency",)),
    "report_fee_counts": ("int64", ("count",)),
    "reserve_ids": ("uint64", ("order_id", "reservation_id")),
    "reserve_currencies": ("uint32", ("currency",)),
    "reserve_counts": ("int64", ("count",)),
}


def _need(condition, message):
    if not condition:
        raise ValueError("pilot oracle: " + message)


def _get(obj, name):
    _need(hasattr(obj, name), "missing " + name)
    value = getattr(obj, name)
    _need(not callable(value), name + " must be a captured value")
    return value


def _near(actual, expected, name):
    _need(type(actual) in (int, float) and not isinstance(actual, bool)
          and math.isfinite(actual), name + " is unavailable/nonfinite")
    target = float(expected)
    _need(abs(actual - target) <= 1e-8 + 1e-12 * max(abs(actual), abs(target)),
          name + " differs from independent arithmetic")


def _flat(value):
    if hasattr(value, "tolist"):
        value = value.tolist()
    _need(isinstance(value, (list, tuple)), "numeric buffer required")
    result = []
    for item in value:
        result.extend(_flat(item) if isinstance(item, (list, tuple)) else [item])
    return result


def _rows(obj, name, width=1, dtype="int64"):
    value = _get(obj, name)
    _need(value is not None, name + " was omitted")
    if hasattr(value, "dtype"):
        _need(str(value.dtype) == dtype, name + " dtype differs")
    flat = _flat(value)
    _need(width > 0 and len(flat) % width == 0, name + " width differs")
    for item in flat:
        if dtype == "bool":
            _need(type(item) is bool, name + " needs exact bools")
        elif dtype == "float64":
            _need(type(item) in (float, int) and not isinstance(item, bool), name + " needs floats")
        else:
            _need(type(item) is int, name + " needs exact integers")
            bits = int(dtype.lstrip("uint"))
            lower = 0 if dtype.startswith("u") else -(1 << (bits - 1))
            upper = (1 << bits) if dtype.startswith("u") else (1 << (bits - 1))
            _need(lower <= item < upper, name + " integer overflow")
    return [tuple(flat[i:i + width]) for i in range(0, len(flat), width)]


def _values(obj, name, dtype="int64"):
    return [row[0] for row in _rows(obj, name, dtype=dtype)]


def _schema(obj, required):
    declared = {}
    arrays = {}
    for entry in _get(obj, "array_schema"):
        _need(len(entry) == 4, "malformed array_schema")
        name, dtype, width, columns = entry
        _need(type(name) is str and name not in declared and type(width) is int
              and width == len(columns) and width > 0 and len(set(columns)) == width,
              "duplicate/malformed schema " + str(name))
        declared[name] = (dtype, tuple(columns))
        arrays[name] = _rows(obj, name, width, dtype)
    for name, layout in required.items():
        _need(declared.get(name) == layout, "schema differs: " + name)
    for name, rows in arrays.items():
        if name.endswith("_valid"):
            base = name[:-6]
            if base in arrays:
                _need(declared[name] == ("bool", declared[base][1])
                      and len(rows) == len(arrays[base]), "mask shape differs: " + name)
    return arrays


def _scope(case):
    _need(case.key in KEYS, "case is outside the five admitted pilots")
    r, e = case.request, case.expected
    _need(case.expected_outcome == "COMPLETE" and case.tuple_id == case.key[:3], "case disposition differs")
    _need(r.accounts == (0,) and len(r.currencies) == 1 and r.reporting_currency == 0
          and r.currencies[0].quantum == "0.01" and r.currencies[0].rounding == "half_even"
          and r.operations == () and r.retention == "audit" and r.admission == "model_proposal"
          and not r.opening_reservations and not r.opening_transfer_claims,
          "bounded account/currency/request scope differs")
    cash, debt, lots, mark, end = {
        KEYS[0]: (1900, 0, 0, 10, 3), KEYS[1]: (2000, 0, 0, 10, 3),
        KEYS[2]: (700, 200, -2, 10, 10), KEYS[3]: (15000, 10000, 0, 0, 3 * DAY),
        KEYS[4]: (2500, 0, 0, 100, 8),
    }[case.key]
    opening = (cash, 0, 0, debt, 0, 0, 0)
    _need(r.opening_balances == ((0, 0, opening),) and r.as_of == end, "opening/horizon changed")
    _need(r.opening_positions == (() if not lots else ((0, 0, lots, float(mark), 0),)),
          "opening position changed")
    _need(len(r.fx) == 1 and r.fx[0].value == 1 and r.fx[0].economic_at == 0
          and r.fx[0].available_at == 0 and r.fx[0].maximum_age_ns >= end, "FX witness differs")
    if case.tuple_id != "U06":
        _need(len(r.marks) == len(r.instruments) == 1 and r.marks[0].value == mark
              and r.marks[0].economic_at == r.marks[0].available_at == 0
              and r.marks[0].maximum_age_ns >= end and r.observation_plan is not None
              and r.observation_plan.capture_events, "mark/history scope differs")
    return r, e, opening, lots, mark


def _terminal(case, n, opening, mark):
    e = case.expected
    if case.tuple_id == "U06":
        expected = tuple(e["balance_counts"])
        lots, fee = 0, 0
    else:
        available = e["available_counts"] if case.tuple_id == "U07" else e["cash_counts"]
        expected = (available, e["reserve_counts"], 0, opening[3], 0, 0, 0)
        lots = e["position_lots"]
        fee = e.get("paid_fee_counts", e.get("paid_fees_counts", e.get("fees_counts", 0)))
    _need(_rows(n, "balance_keys", 2, "uint32") == [(0, 0)]
          and _rows(n, "balance_counts", 7) == [expected], "terminal balances differ from sealed literals")
    pkeys = _rows(n, "position_keys", 2, "uint32")
    pl = _values(n, "position_lots")
    pb = _values(n, "position_basis", "float64")
    realized = _values(n, "position_realized_counts")
    _need(len(pkeys) == len(pl) == len(pb) == len(realized), "terminal position lengths differ")
    if lots:
        _need(pkeys == [(0, 0)] and pl == [lots] and realized == [0], "terminal position differs")
        _near(pb[0], mark, "terminal entry basis")
    else:
        _need(not pkeys, "unexpected terminal position record")
    nav = Fraction(sum(expected[:3]) + expected[5] - sum(expected[3:5]) - expected[6], 100)
    if case.tuple_id == "U04":
        nav += lots * mark
        _near(-lots * mark, Fraction(e["option_liability"]), "sealed option liability")
    if "nav" in e:
        _near(float(nav), Fraction(e["nav"]), "sealed NAV")
    for name in ("nav", "collateral_adjusted_value"):
        _near(_get(n, name), nav, "terminal " + name)
    _need(_values(n, "account_ids", "uint32") == [0]
          and _values(n, "account_nav_valid", "bool") == [True], "terminal account validity differs")
    account_nav = _values(n, "account_nav", "float64")
    _need(len(account_nav) == 1, "terminal account NAV length differs")
    _near(account_nav[0], nav, "terminal account NAV")
    _need(_get(n, "schema_version") == 1 and _get(n, "status") == "COMPLETE"
          and not _get(n, "valuation_issues") and not _get(n, "risk_discrepancies"),
          "incomplete/invalid financial output")
    _need(not _rows(n, "capital_flows", 6) and not _rows(n, "transfer_claims", 5),
          "unrequested capital flow/transfer")
    if case.tuple_id != "U06":
        _need(sum(expected[:3]) == opening[0] - fee + (1000 if lots == -1 and case.tuple_id == "U04" else 0),
              "sealed cash/fee equation differs")
    return expected, lots, fee, nav


def _journal(case, n, opening, initial_lots, mark, terminal, terminal_lots):
    meta, counts = _rows(n, "posting_metadata", 7), _rows(n, "posting_counts", 2)
    _need(len(meta) == len(counts) == _get(n, "audit_posting_rows") == _get(n, "posting_count"),
          "posting rows/counters differ")
    pmeta = _rows(n, "position_posting_keys", 6)
    plots = _rows(n, "position_posting_lots", 2)
    basis = _rows(n, "position_posting_basis", 2, "float64")
    _need(len(pmeta) == len(plots) == len(basis), "position posting lengths differ")
    position_ops = {}
    before_lots, before_basis = initial_lots, Fraction(mark if initial_lots else 0)
    for row, (before, after), (old_basis, new_basis) in zip(pmeta, plots, basis, strict=True):
        op, source, economic, available, account, instrument = row
        _need(op not in position_ops and source == op and (account, instrument) == (0, 0)
              and before == before_lots and after - before == (-1 if case.tuple_id == "U04" else 1),
              "position posting continuity/side/identity differs")
        _near(old_basis, before_basis, "position posting before basis")
        _near(new_basis, mark, "position posting after basis")
        position_ops[op] = (economic, available, after)
        before_lots, before_basis = after, Fraction(mark)
    groups = []
    for row, pair in zip(meta, counts, strict=True):
        op, source, economic, available, account, currency, bucket = row
        _need(source == op and (account, currency) == (0, 0) and 0 <= bucket < 7
              and 0 <= economic <= available <= case.request.as_of, "posting metadata differs")
        if not groups or groups[-1]["id"] != op:
            _need(all(g["id"] != op for g in groups), "noncontiguous/duplicate posting operation")
            groups.append(dict(id=op, economic=economic, available=available, rows=[]))
        g = groups[-1]
        _need((g["economic"], g["available"]) == (economic, available)
              and bucket not in [b for b, _ in g["rows"]], "operation metadata/bucket duplicated")
        g["rows"].append((bucket, pair))
    wallet, lots = list(opening), initial_lots
    states = [(tuple(wallet), lots)]
    fees = 0
    for g in groups:
        old_owned = sum(wallet[:3])
        for bucket, (before, after) in g["rows"]:
            _need(wallet[bucket] == before, "posting before_count breaks continuity")
            wallet[bucket] = after
        _need(wallet[2] == wallet[5] == wallet[6] == 0 and wallet[3] == opening[3],
              "unrequested debt/lock/claim/payable mutation")
        delta = sum(wallet[:3]) - old_owned
        if case.tuple_id == "U06":
            _need(delta == 0 and wallet[1] == 0 and g["id"] not in position_ops,
                  "U06 cash/position mutation")
        else:
            _need(wallet[4] == 0, "unrequested interest")
            fill = position_ops.pop(g["id"], None)
            if fill is None:
                _need(delta == 0, "cash expense/receipt has no actual position fill")
            else:
                _need(fill[:2] == (g["economic"], g["available"]), "fill/posting clocks differ")
                at = 2 if case.tuple_id == "U04" else 10 if case.tuple_id == "U05" else 5
                charge = 0 if case.tuple_id == "U04" else 25 if case.tuple_id == "U05" else 100
                _need(g["economic"] == g["available"] == at
                      and delta == (1000 if case.tuple_id == "U04" else -charge),
                      "fill cash/fee arithmetic or clock differs")
                fees += charge
                lots = fill[2]
        states.append((tuple(wallet), lots))
    _need(not position_ops and (tuple(wallet), lots) == (terminal, terminal_lots),
          "journal does not reconcile terminal state")
    _need(fees == case.expected.get("paid_fee_counts", case.expected.get("paid_fees_counts", 0)),
          "journal fee total differs")
    _need((not groups and _get(n, "last_committed_operation") is None)
          or (groups and _get(n, "last_committed_operation") == groups[-1]["id"]),
          "last committed operation differs")
    return groups, states


def _events(request):
    events = []
    for name in ("carry_bundle", "product_bundle"):
        bundle = getattr(request, name, None)
        if bundle is not None:
            events.extend(bundle.events)
    b = request.order_bundle
    if b is not None:
        events.extend(b.scheduled_commands + b.opportunities + b.definition_events)
        if b.package_bundle is not None:
            events.extend(b.package_bundle.risk_updates)
    return {e.event_id: e for e in events if e.available_at <= request.as_of}


def _history(case, result, groups, states, opening, initial_lots, mark):
    history = _get(result, "observation_history")
    _need(history is not None, "required eventwise history missing")
    header, raw = _get(history, "header"), _get(history, "buffers")
    _need(header["schema_version"] == 1 and header["complete"] is True, "history incomplete")
    from types import SimpleNamespace
    b = SimpleNamespace(**raw)
    clocks = _rows(b, "clocks", 4)
    identities = _rows(b, "identities", 3, "uint64")
    kinds = _values(b, "kinds", "uint8")
    navs, valid = _values(b, "nav", "float64"), _values(b, "valid", "bool")
    count = len(clocks)
    _need(2 <= count <= case.request.observation_plan.maximum_snapshots
          and len(identities) == len(kinds) == len(navs) == len(valid) == len(header["issues"]) == count,
          "history row lengths/capacity differ")
    wallet = _rows(b, "wallet_counts", 7)
    wkeys = _rows(b, "wallet_keys", 2, "uint32")
    pkeys = _rows(b, "position_keys", 2, "uint32")
    lots = _values(b, "position_lots")
    pb = _values(b, "position_basis", "float64")
    pv, pok = _values(b, "position_value", "float64"), _values(b, "position_valid", "bool")
    aid = _values(b, "account_ids", "uint32")
    av, aok = _values(b, "account_nav", "float64"), _values(b, "account_valid", "bool")
    pricekeys = _rows(b, "price_keys", 2, "uint32")
    priceclocks = _rows(b, "price_clocks", 3)
    prices = _values(b, "price_values", "float64")
    revisions = _values(b, "price_revisions", "uint64")
    _need(len(wallet) == len(wkeys) and len(pkeys) == len(lots) == len(pb) == len(pv) == len(pok)
          and len(aid) == len(av) == len(aok) and len(pricekeys) == len(priceclocks) == len(prices) == len(revisions),
          "history cell lengths differ")
    offsets = {}
    for label, size in (("wallet", len(wallet)), ("position", len(lots)),
                        ("account", len(aid)), ("price", len(prices))):
        v = _values(b, label + "_offsets")
        _need(len(v) == count + 1 and v[0] == 0 and v[-1] == size
              and all(0 <= x <= y <= size for x, y in zip(v, v[1:])), "invalid " + label + " offsets")
        offsets[label] = v
    _need(_values(b, "flow_counts", "uint64") == [0] * count, "unexpected history flow")
    external, seen, lineage, cursor = _events(case.request), set(), [], 0
    from .committed_dispatch import CommittedFillBoundary
    boundary = CommittedFillBoundary(402 if case.tuple_id == "U04" else 503
        if case.tuple_id == "U05" else 712, case.key != KEYS[0], _need)
    grids = []
    for i, ((sampled, economic, available, received), identity, kind) in enumerate(zip(clocks, identities, kinds, strict=True)):
        _need(0 <= economic <= available <= received and available <= sampled <= case.request.as_of
              and (i == 0 or sampled >= clocks[i - 1][0]) and kind in (0, 1, 4, 5), "history clock/kind differs")
        ident, source, sequence = identity
        if kind in (0, 4, 5):
            _need(identity == (0, 0, 0) and economic == available == received == sampled,
                  "boundary identity/clock differs")
            if kind == 4:
                grids.append(sampled)
        else:
            _need(ident not in seen, "duplicate history dispatch identity")
            seen.add(ident)
            if ident in external:
                event = external[ident]
                _need(identity == (event.event_id, event.source_id, event.source_sequence)
                      and (economic, available, received) == (event.economic_at, event.available_at, event.received_at),
                      "source event clocks/identity differ")
            else:
                _need(source == (1 << 63) | ident and sequence == 0, "generated event source identity differs")
        filled = boundary.observe(kind, ident, external, (sampled, economic, available, received))
        w0, w1 = offsets["wallet"][i:i + 2]
        p0, p1 = offsets["position"][i:i + 2]
        a0, a1 = offsets["account"][i:i + 2]
        t0, t1 = offsets["price"][i:i + 2]
        _need(wkeys[w0:w1] == [(0, 0)] and pkeys[p0:p1] in ([], [(0, 0)])
              and aid[a0:a1] == [0] and all(pok[p0:p1]) and aok[a0:a1] == [True]
              and valid[i] and not header["issues"][i], "invalid/masked history state")
        actual_lots = lots[p0] if p1 > p0 else 0
        expected_lots = initial_lots + ((-1 if case.tuple_id == "U04" else 1) if filled else 0)
        _need(actual_lots == expected_lots, "history position differs from committed dispatch")
        actual_wallet = wallet[w0]
        matches = [j for j in range(cursor, len(states)) if states[j] == (actual_wallet, actual_lots)
                   and all(g["available"] <= sampled for g in groups[cursor:j])]
        _need(bool(matches), "history state is not a contiguous posting prefix")
        next_cursor = max(matches)
        if next_cursor > cursor:
            _need(kind == 1 and all((g["economic"], g["available"]) == (economic, available)
                                    for g in groups[cursor:next_cursor]), "postings have no matching actual dispatch")
            lineage.append(dict(event_id=ident, source_id=source, source_sequence=sequence,
                                operation_ids=[g["id"] for g in groups[cursor:next_cursor]],
                                economic_at=economic, available_at=available, received_at=received))
        cursor = next_cursor
        fee = (25 if case.tuple_id == "U05" else 100 if case.tuple_id == "U07" else 0) if filled else 0
        gross = opening[0] - fee + (1000 if filled and case.tuple_id == "U04" else 0)
        _need(sum(actual_wallet[:3]) == gross and actual_wallet[2:] == (0, opening[3], 0, 0, 0),
              "history cash/debt/fee equation differs")
        if case.tuple_id == "U04":
            allowed = {0}
        elif case.tuple_id == "U05":
            allowed = {0} if sampled < 8 else {0, 50} if sampled == 8 and kind == 1 else {50} if not filled else {25}
        else:
            allowed = ({0} if sampled < 1 else {0, 200} if sampled == 1 and kind == 1 else
                       {200} if not filled else {100, 0} if sampled == 7 and kind == 1 else
                       {0} if sampled >= 7 else {100})
        _need(actual_wallet[1] in allowed, "history reservation violates independent boundary")
        economic_value = Fraction(actual_lots * mark if case.tuple_id == "U04" else 0)
        nav = Fraction(gross - opening[3], 100) + economic_value
        _near(navs[i], nav, "history NAV")
        _near(av[a0], nav, "history account NAV")
        if p1 > p0:
            _near(pb[p0], mark, "history entry basis")
            _near(pv[p0], economic_value, "history position value")
        before_product_definition = case.tuple_id == "U04" and i == 0 and kind == 0 and actual_lots == 0
        expected_keys = [(0, 0)] if before_product_definition else [(0, 0), (1, 0)]
        _need(pricekeys[t0:t1] == expected_keys, "history FX/mark keys differ")
        witnesses = [(t0, 1, case.request.fx[0])]
        if not before_product_definition:
            witnesses.append((t0 + 1, mark, case.request.marks[0]))
        for k, expected_price, supplied in witnesses:
            _near(prices[k], expected_price, "history price")
            _need(priceclocks[k] == (supplied.economic_at, supplied.available_at, supplied.maximum_age_ns)
                  and revisions[k] == supplied.revision, "history price vintage differs")
    boundary.finish()
    _need(kinds[0] == 0 and clocks[0][0] == 0 and kinds[-1] == 5
          and clocks[-1][0] == case.request.as_of and grids == list(case.request.observation_plan.grid_times)
          and cursor == len(groups) and set(external) <= seen, "missing opening/grid/closing/source/commit witness")
    return count, lineage


def _risk(case, n, nav, lots, mark):
    report = _get(n, "risk_summary")
    keys = _values(n, "risk_unit_keys", "uint32")
    values = _rows(n, "risk_unit_values", 8, "float64")
    valid = _rows(n, "risk_unit_valid", 8, "bool")
    if case.tuple_id == "U06":
        _need(report is None and not keys and not values and not valid, "unrequested U06 risk")
        return None
    _need(isinstance(report, dict) and report["schema_version"] == 1
          and report["as_of"] == case.request.as_of and report["risk_currency"] == 0,
          "terminal risk schema/frontier differs")
    im, mm = ((20 * abs(lots), 10 * abs(lots)) if case.tuple_id == "U04" else
              (Fraction(5) * abs(lots), Fraction(4) * abs(lots)) if case.tuple_id == "U05" else
              (Fraction(12) * abs(lots), Fraction(5) * abs(lots)))
    expected = (nav, nav, abs(lots) * mark, im, mm, max(im - nav, 0), max(mm - nav, 0), 0)
    actual = report["actual"]
    status = "MarginBreach" if expected[5] or expected[6] else "SolventAndLiquid"
    _need(actual["status"] == status and not actual["flags"]["unavailable"]
          and len(actual["units"]) == 1 and keys == [0] and len(values) == 1
          and valid == [(True,) * 8], "terminal risk status/validity differs")
    unit = actual["units"][0]
    _need(unit["account"] == 0 and unit["status"] == status and not unit["issues"]
          and unit["profile_id"] == 1 and unit["profile_revision"] == (2 if case.tuple_id in ("U05", "U07") else 1),
          "terminal risk profile/status differs")
    for name, value, native in zip(_RISK, expected, values[0], strict=True):
        _near(unit[name], value, "risk " + name)
        _near(native, value, "risk buffer " + name)
    for name, value in (("im", im), ("mm", mm), ("im_deficit", expected[5]), ("mm_deficit", expected[6])):
        if name in case.expected and case.tuple_id != "U04" and not (
                case.tuple_id == "U07" and name.endswith("deficit")):
            _near(float(value), Fraction(case.expected[name]), "sealed " + name)
    if case.tuple_id == "U04":
        _need(unit["method"] == "Scenario" and len(unit["scenarios"]) == 1, "option scenario missing")
        scenario = unit["scenarios"][0]
        _need(scenario["scenario_id"] == 1, "option scenario identity differs")
        _near(scenario["nav"], nav - 20 * abs(lots), "scenario NAV")
        _near(scenario["loss"], 20 * abs(lots), "scenario loss")
    return status


def _quota(case, n, groups, states):
    e, r = case.expected, case.request
    _need(r.observation_plan is None and r.order_bundle is None and not r.instruments
          and not r.marks, "U06 request scope differs")
    events = r.carry_bundle.events
    _need(len(events) == 4 and events[0].kind == "borrow_terms"
          and events[0].payload == (0, 0, DAY, 2000, 10000, 2 * DAY, 4 * DAY, 1)
          and events[0].rate == "0.01" and events[0].law == "per_period", "U06 terms changed")
    expected, last, interest = [], 0, 0
    for i, event in enumerate(events):
        at = i * DAY
        _need(event.event_id == 606000 + i and event.economic_at == event.available_at == at
              and event.received_at == at + (7 if i else 0)
              and event.source_id == (607 if i else 606) and event.source_sequence == max(0, i - 1),
              "U06 source identity/clocks changed")
        charge = Fraction(8000) * Fraction("0.01") * Fraction(max(at - max(last, 2 * DAY), 0), DAY)
        booked = round(charge)
        _need(charge.denominator == 1, "bounded quota arithmetic unexpectedly fractional")
        if i:
            _need(event.kind == "accrue" and event.payload == (0, 0, 0) and event.rate == "0", "U06 accrual changed")
        expected.append((event.event_id, at, at, 0, 0, 10000 if i else 0, booked, 0, 0 if i else 1))
        last, interest = at, interest + booked
    _need(interest == 80 and expected == [tuple(row) for row in e["carry_trace"]]
          and _rows(n, "carry_trace", 9) == expected, "U06 exact carry trace differs")
    for name, value in (("carry_visited", 4), ("carry_observations", 1), ("carry_rejected", 0),
                        ("carry_shortfalls", 0), ("carry_pending_events", 0)):
        _need(_get(n, name) == e[name] == value, "U06 " + name + " differs")
    _need(len(groups) == 1 and groups[0]["economic"] == groups[0]["available"] == 3 * DAY
          and groups[0]["rows"] == [(4, (0, 80))], "U06 accrual posting differs")
    _need(_rows(n, "carry_liquidity", 10) == [tuple(row) for row in e["carry_liquidity"]]
          and _get(n, "lifecycle_status") == "OUTSTANDING_OR_CENSORED"
          and _get(n, "carry_outstanding") == [
              "account0/currency0: debt=10000,interest=80,claim=0,payable=0,locked=0,cash=15000"],
          "U06 outstanding debt/liquidity differs")
    _need(_get(n, "order_execution") is None, "unrequested U06 orders")
    return [dict(event_id=row[0], source_id=events[i].source_id,
                 source_sequence=events[i].source_sequence, economic_at=row[1],
                 available_at=row[2], received_at=events[i].received_at,
                 interest_counts=0 if i < 3 else 80, principal_counts=10000)
            for i, row in enumerate(expected)]


def audit(case, result):
    """Return JSON-compatible proof; every missing/contradictory witness raises."""
    from .order_oracle import orders as _orders, reservations as _reservations
    r, e, opening, initial_lots, mark = _scope(case)
    n = _get(result, "native")
    terminal, lots, fee, nav = _terminal(case, n, opening, mark)
    groups, states = _journal(case, n, opening, initial_lots, mark, terminal, lots)
    risk = _risk(case, n, nav, lots, mark)
    if case.tuple_id == "U06":
        _need(_get(result, "observation_history") is None, "unrequested U06 history")
        lineage, snapshots, fills = _quota(case, n, groups, states), 0, []
    else:
        snapshots, lineage = _history(case, result, groups, states, opening, initial_lots, mark)
        fills = _orders(case, n, groups, lineage)
    _reservations(case, n, terminal[1])
    metadata = _get(result, "metadata")
    _need(metadata["financial_contract"] == "native_currency_v1"
          and metadata["backend"] == "rust" and metadata["retention"] == "audit"
          and metadata["valuation_asof_ns"] == r.as_of, "public result metadata differs")
    return dict(schema="quantbt.q121164.pilot.cold_oracle.v1", case=case.key, status="PASS",
                snapshots_checked=snapshots, posting_rows_checked=_get(n, "audit_posting_rows"),
                terminal_balance_counts=list(terminal), terminal_position_lots=lots,
                paid_fee_counts=fee, nav=str(nav), risk_status=risk,
                causation_scope="INPUT_CLOCKS_IDS_AND_ACTUAL_COMMIT_JOINS_NOT_UNEXPOSED_PARENT_CAUSE_DAG",
                fills=fills, actual_event_lineage=lineage)
