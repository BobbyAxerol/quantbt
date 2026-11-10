"""Independent order/fill/reservation checks for the frozen pilot graph."""
from fractions import Fraction
from .oracle import _need, _rows, _values, _schema, _get, _LAYOUTS, _REASON


def reservations(case, n, count):
    ids = _rows(n, "reservation_metadata_u64", 4, "uint64")
    resources = _rows(n, "reservation_resources", 3)
    if not count:
        _need(not ids and not resources, "ghost terminal reservation")
        return
    _need(case.tuple_id == "U05" and len(ids) == len(resources) == 1,
        "only the partial recovery retains one fee reservation")
    rid, account, parent, package = ids[0]
    _need(account == 0 and parent == 100000 and package == 0
        and resources == [(rid, 0, count)], "reservation owner/currency/count differs")
    order = _get(n, "order_execution")
    reserve_ids = _rows(order, "reserve_ids", 2, "uint64")
    _need(reserve_ids == [(100000, rid)]
        and _rows(order, "reserve_ids_valid", 2, "bool") == [(True, True)]
        and _values(order, "reserve_currencies", "uint32") == [0]
        and _values(order, "reserve_counts") == [count], "order and financial reservation custody differ")


def orders(case, n, groups, lineage):
    order = _get(n, "order_execution")
    _need(order is not None and _get(order, "reports_available") is True
        and _get(order, "callback_failed") is False, "required complete order audit missing")
    arrays = _schema(order, _LAYOUTS)
    enum = dict(_get(order, "enum_schema"))
    _need(dict(enum["report_kind"])[2] == "Rejected" and dict(enum["report_kind"])[3] == "Filled"
        and dict(enum["report_kind"])[7] == "Canceled", "report kind schema changed")
    ids, times, codes = arrays["report_ids"], arrays["report_times"], arrays["report_codes"]
    quantity = arrays["report_quantities"]
    deltas = [row[0] for row in arrays["report_fill_delta_lots"]]
    prices = [row[0] for row in arrays["report_fill_price_ticks"]]
    sides = [row[0] for row in arrays["report_sides"]]
    reasons = _get(order, "report_reasons")
    _need(len(ids) == len(times) == len(codes) == len(quantity) == len(deltas) == len(prices)
        == len(sides) == len(reasons) == _get(order, "report_count"), "report row alignment differs")
    _need(len({row[0] for row in ids}) == len(ids), "duplicate report identity")
    for mask in ("report_ids_valid", "report_codes_valid", "report_quantities_valid"):
        _need(len(arrays[mask]) == len(ids), "missing report validity mask")
    fee_ids = [row[0] for row in arrays["report_fee_report_ids"]]
    fee_counts = [row[0] for row in arrays["report_fee_counts"]]
    _need(len(fee_ids) == len(fee_counts) == len(arrays["report_fee_currencies"])
        and all(row == (0,) for row in arrays["report_fee_currencies"]), "fee report join differs")
    wanted_fills = case.expected["fills"]
    out = []
    for i, (ident, clock, code) in enumerate(zip(ids, times, codes, strict=True)):
        _need(clock[0] <= clock[1] <= clock[2] <= case.request.as_of,
            "report clocks exceed horizon/order")
        _need(arrays["report_ids_valid"][i][:2] == (True, True)
            and arrays["report_codes_valid"][i][0], "masked report identity/kind")
        if code[0] != 3:
            _need(deltas[i] == 0, "nonfill carries actual fill delta")
            continue
        at = 2 if case.tuple_id == "U04" else 10 if case.tuple_id == "U05" else 5
        oid = 100000 if case.tuple_id == "U05" else 10000
        price = 100 if case.tuple_id == "U07" else 10
        fee = 25 if case.tuple_id == "U05" else 100 if case.tuple_id == "U07" else 0
        _need(ident[1] == oid and ident[4] == 1 and all(arrays["report_ids_valid"][i][:5])
            and clock == (at, at, at) and code[1] == 1 and arrays["report_codes_valid"][i][1]
            and deltas[i] == 1 and prices[i] == price
            and _values(order, "report_fill_price_valid", "bool")[i]
            and sides[i] == (-1 if case.tuple_id == "U04" else 1)
            and all(arrays["report_quantities_valid"][i]), "actual fill contract differs")
        paid = sum(v for k, v in zip(fee_ids, fee_counts, strict=True) if k == ident[0])
        _need(paid == fee, "actual fill fees differ from sealed law")
        _need(any(x["economic_at"] == at and x["available_at"] == at for x in lineage),
            "actual fill has no committed history/journal witness")
        out.append(dict(report_id=ident[0], order_id=oid, command_id=ident[3], revision=ident[4],
            economic_at=at, available_at=at, received_at=at, lots=1, side=sides[i],
            price_ticks=price, fee_counts=paid))
    _need(len(out) == wanted_fills == _get(order, "original_fill_count")
        and _get(order, "correction_count") == 0
        and set(fee_ids) <= {row["report_id"] for row in out}, "fills/corrections/fee identity differ")
    rejects = [(ident, clock, reason) for ident, clock, code, reason in zip(ids, times, codes, reasons, strict=True)
        if code[0] == 2]
    if case.key == "U04-cash-19":
        _need(len(rejects) == 1 and rejects[0][0][3] == 10000
            and rejects[0][1] == (1, 1, 1) and rejects[0][2] == _REASON and not groups,
            "actual short-option rejection/zero mutation differs")
    elif case.tuple_id == "U07":
        # These sealed values describe the canceled prospective completion,
        # not the solvent final account after it was prevented.
        prospective_nav = Fraction(25) - 1 - 2
        prospective_im = Fraction("0.12") * 2 * 100
        _need(prospective_nav == Fraction(case.expected["prospective_nav"])
            and prospective_im == Fraction(case.expected["prospective_im"])
            and prospective_im-prospective_nav == Fraction(case.expected["im_deficit"]),
            "sealed prospective canceled-completion arithmetic differs")
        rejected = {ident[3]: (clock, reason) for ident, clock, reason in rejects}
        _need(rejected == {200000: ((2, 2, 2), _REASON), 10001: ((3, 3, 3), _REASON)},
            "joint X or TOTAL3 amend was not independently rejected")
        canceled = [(ident, clock, reason) for ident, clock, code, reason in zip(ids, times, codes, reasons, strict=True)
            if code[0] == 7]
        _need(len(canceled) == 1 and canceled[0][0][1] == 10000
            and canceled[0][1] == (7, 7, 7) and canceled[0][2] == _REASON,
            "risk change did not cancel remainder before second fill")
        _need(not any(g["economic"] == 6 and any(b == 0 and before != after
            for b, (before, after) in g["rows"]) for g in groups), "profile activation posted a cash expense")
    else:
        _need(not rejects, "unexpected rejected command")
    _need(len(rejects) == _get(order, "rejected_count"), "rejected count differs")
    records = {row[0]: i for i, row in enumerate(arrays["order_ids"])}
    expected_orders = {100000} if case.tuple_id == "U05" else {10000, 200000} if case.tuple_id == "U07" else {10000}
    _need(set(records) == expected_orders and len(records) == _get(order, "order_count"), "order inventory differs")
    if case.tuple_id in ("U05", "U07"):
        oid = 100000 if case.tuple_id == "U05" else 10000
        i = records[oid]; q = arrays["order_quantities"][i]; code = arrays["order_codes"][i]
        _need(arrays["order_ids"][i][2] == 1 and arrays["order_ids_valid"][i][2]
            and q[0] == q[1] == 2 and q[2] == q[7] == 1 and q[5] == 0,
            "accepted revision/total/fills changed by rejected amendment")
        if case.tuple_id == "U05":
            _need(q[3] == q[4] == 1 and q[6] == 0 and code[3] == 3,
                "partial reduce remainder was silently flattened")
        else:
            _need(q[4] == 0 and q[6] == 1 and code[3] == 4 and code[5] == 2,
                "canceled W retains ghost working exposure")
    return out
