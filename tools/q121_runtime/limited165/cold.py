"""Independent limited-pilot spot equations over hash-checked saved output."""
from dataclasses import dataclass
from fractions import Fraction

from ..pilot164.oracle import _get, _rows, _schema, _LAYOUTS
from .packets import ColdPacket, _need

@dataclass(frozen=True)
class SpotUnits:
    account_id: int
    symbol_id: int
    base_currency: int
    quote_currency: int
    price_tick: str
    size_lot: str
    base_quantum: str
    quote_quantum: str
    taker_fee: str
    opening_quote_counts: int
    opening_base_counts: int
    horizon_ns: int


@dataclass(frozen=True)
class ExpectedOrder:
    order_id: int
    task_id: int
    command_id: int
    revision_id: int
    lots: int
    limit_ticks: int


def _integer(value, name, minimum=0):
    _need(type(value) is int and minimum <= value < 2**64, "invalid exact integer: " + name)
    return value


def _exact_count(value, name):
    _need(value.denominator == 1 and -(2**63) <= value < 2**63, "off-grid/overflow: " + name)
    return value.numerator


def _layout(order):
    required = {k: v for k, v in _LAYOUTS.items() if k.startswith(("command_", "order_", "report_", "reserve_"))}
    required.update(order_keys=("uint32", ("account", "symbol")), order_sides=("int8", ("side",)),
                    order_terms=("int64", ("demand_count", "price_ticks")),
                    account_report_ids=("uint64", ("report_id", "source_event_id")),
                    account_report_times=("int64", ("economic_at", "available_at", "received_at")),
                    account_operation_ptr=("uint64", ("offset",)),
                    account_operation_ids=("uint64", ("operation_id",)),
                    account_report_delivered=("bool", ("delivered",)))
    for name in ("command_ids", "command_counts", "command_codes", "order_ids", "order_quantities",
                 "order_codes", "order_terms", "report_ids", "report_keys", "report_quantities",
                 "report_codes", "report_sides"):
        required[name + "_valid"] = ("bool", required[name][1])
    required["report_fill_price_valid"] = ("bool", ("fill_price_ticks",))
    arrays = _schema(order, required)
    for name in required:
        mask = name + "_valid"
        if mask in arrays:
            _need(len(arrays[mask]) == len(arrays[name]), "mask row count mismatch: " + name)
    return arrays


def validate_spot(packet, *, units: SpotUnits, expected_orders, zero_base_policy="require_explicit",
                  valuation_context=None):
    """Audit buy-only terminal IOC lots against actual report fees and ledger.

    Native v1 posting IDs are signed aliases, so negative IDs fail closed. No
    NAV valuation, source freshness or per-price depletion certification is
    implied. Report-to-ledger amounts are joined by economic/available clocks;
    native account-report operation IDs bind their subset of the full journal.
    Within each clock, fill report order binds distinct posting operations and
    their principal/base/fee posting ordinals, not just their net cash change.
    """
    _need(isinstance(packet, ColdPacket), "read and hash-check the packet first")
    _need(zero_base_policy in ("require_explicit", "native_absent_zero_v1"), "unknown zero-base policy")
    result, u = packet.result, units
    _need(result.exception is None and not result.capture_errors, "failed/incomplete capture cannot certify accounting")
    n = result.native
    from .valuation import require_completion
    _need(valuation_context is None or valuation_context.units == units, "valuation: monetary context join")
    require_completion(packet, valuation_context=valuation_context)
    _need(_get(n, "schema_version") == 1, "incomplete native schema")
    _need(not _get(n, "risk_discrepancies"), "native risk discrepancy")
    for name in ("posting_count", "audit_posting_rows"):
        _integer(_get(n, name), name)
    for name in ("account_id", "symbol_id", "base_currency", "quote_currency", "opening_quote_counts",
                 "opening_base_counts", "horizon_ns"):
        _integer(getattr(u, name), name)
    _need(u.base_currency != u.quote_currency and u.opening_base_counts == 0, "start-flat two-currency spot only")
    p, q, bq, cq, rate = (Fraction(getattr(u, name)) for name in
                          ("price_tick", "size_lot", "base_quantum", "quote_quantum", "taker_fee"))
    _need(all(type(getattr(u, name)) is str for name in
              ("price_tick", "size_lot", "base_quantum", "quote_quantum", "taker_fee")), "exact decimal strings required")
    _need(min(p, q, bq, cq) > 0 and rate >= 0, "invalid exact units/fee")
    wanted = {}
    commands = {}
    for e in expected_orders:
        _need(isinstance(e, ExpectedOrder), "explicit expected order identity required")
        for name in e.__dataclass_fields__:
            _integer(getattr(e, name), name, 1)
        _need(e.order_id not in wanted and e.command_id not in commands, "duplicate expected identity")
        wanted[e.order_id], commands[e.command_id] = e, e
    o = _get(n, "order_execution")
    _need(o is not None and _get(o, "schema_version") == 1 and _get(o, "reports_available") is True
          and _get(o, "callback_failed") is False, "complete audit reports required")
    for name in ("command_count", "order_count", "report_count", "original_fill_count", "correction_count",
                 "rejected_count", "account_report_count", "delivered_account_report_count"):
        _integer(_get(o, name), name)
    a = _layout(o)
    enums = dict(_get(o, "enum_schema"))
    for name, pairs in {"report_kind": {0: "Submitted", 1: "Accepted", 2: "Rejected", 3: "Filled", 7: "Canceled"},
                        "liquidity_role": {1: "Taker"}, "lifecycle": {4: "Terminal"},
                        "tif": {1: "Ioc"}, "demand_unit": {0: "Lots"}, "style": {1: "Limit"}}.items():
        _need(name in enums and all(dict(enums[name]).get(k) == v for k, v in pairs.items()), "enum schema mismatch: " + name)
    ids = a["order_ids"]
    _need(len(ids) == len(wanted) == _get(o, "order_count")
          and len({r[0] for r in ids}) == len(ids) and {r[0] for r in ids} == set(wanted), "order roster/counter mismatch")
    for name in ("order_quantities", "order_codes", "order_keys", "order_sides", "order_terms"):
        _need(len(a[name]) == len(ids), "order row alignment: " + name)
    cmd = a["command_ids"]
    _need(len(cmd) == len(commands) == _get(o, "command_count")
          and len({r[0] for r in cmd}) == len(cmd) and {r[0] for r in cmd} == set(commands), "command roster/counter mismatch")
    for name in ("command_counts", "command_codes", "command_times"):
        _need(len(a[name]) == len(cmd), "command row alignment: " + name)
    for i, row in enumerate(cmd):
        e = commands[row[0]]
        _need(all(a["command_ids_valid"][i]) and all(a["command_counts_valid"][i])
              and all(a["command_codes_valid"][i])
              and row == (e.command_id, e.order_id, e.task_id, e.revision_id)
              and a["command_counts"][i] == (e.lots, e.limit_ticks)
              and a["command_codes"][i] == (0, 0, 1, 1), "command/order identity/terms mismatch")
    reports = a["report_ids"]
    nr = len(reports)
    _need(nr == _get(o, "report_count") and len({r[0] for r in reports}) == nr, "report roster/counter mismatch")
    report_names = [name for name in a if name.startswith("report_") and not name.startswith("report_fee_")]
    for name in report_names:
        _need(len(a[name]) == nr, "report row alignment: " + name)
    _need(len(_get(o, "report_reasons")) == nr, "report reasons row mismatch")
    _need(len(a["report_fee_report_ids"]) == len(a["report_fee_currencies"]) == len(a["report_fee_counts"]),
          "fee row alignment mismatch")
    fee_rows = zip(a["report_fee_report_ids"], a["report_fee_currencies"], a["report_fee_counts"], strict=True)
    fees = {}
    for (rid,), (currency,), (count,) in fee_rows:
        _need(currency == u.quote_currency and count >= 0 and rid not in fees, "fee currency/count/duplicate mismatch")
        fees[rid] = count
    filled = {oid: 0 for oid in wanted}
    by_clock, fill_ids, rejections, totals, last_quantities = {}, set(), 0, [0, 0, 0], {}
    fill_postings = {}
    for i, row in enumerate(reports):
        rid, oid, task, cid, revision, _ = row
        _need(oid in wanted and cid in commands and all(a["report_ids_valid"][i][:5]), "masked/orphan report identity")
        e = wanted[oid]
        _need((task, cid, revision) == (e.task_id, e.command_id, e.revision_id), "report task/command/revision join mismatch")
        clock = a["report_times"][i]
        _need(0 <= clock[0] <= clock[1] <= clock[2] <= u.horizon_ns, "report clock mismatch")
        kind, role = a["report_codes"][i]
        _need(a["report_codes_valid"][i][0] and kind in (0, 1, 2, 3, 7), "unsupported/masked report status")
        _need(all(a["report_quantities_valid"][i]), "unknown report quantities")
        delta = a["report_fill_delta_lots"][i][0]
        if kind == 3:
            _need(delta > 0 and a["report_fill_price_valid"][i][0]
                  and a["report_sides_valid"][i][0] and a["report_sides"][i] == (1,)
                  and a["report_codes_valid"][i][1] and role == 1
                  and a["report_keys_valid"][i] == (True, True)
                  and a["report_keys"][i] == (u.symbol_id, u.account_id), "invalid fill units/side/account/role")
            price = a["report_fill_price_ticks"][i][0]
            _need(0 < price <= e.limit_ticks, "fill outside price limit")
            principal = _exact_count(Fraction(price * delta) * p * q / cq, "principal")
            base = _exact_count(Fraction(delta) * q / bq, "base")
            fee = _exact_count(Fraction(principal) * rate, "fee")
            _need((rid in fees and fees[rid] == fee) or (fee == 0 and rid not in fees),
                  "missing/incorrect actual fee row")
            postings = [(u.quote_currency, 0, -principal), (u.base_currency, 0, base)]
            if fee:
                postings.append((u.quote_currency, 0, -fee))
            fill_postings.setdefault(clock[:2], []).append(postings)
            fill_ids.add(rid)
            filled[oid] += delta
            change = by_clock.setdefault(clock[:2], [0, 0])
            change[0] -= principal + fee
            change[1] += base
            totals = [totals[0] + principal, totals[1] + fee, totals[2] + base]
        else:
            _need(delta == 0 and rid not in fees, "nonfill has delta/fee")
        rejections += kind == 2
        accepted, cumulative, working, remainder, gross = a["report_quantities"][i]
        rejected = kind == 2 and accepted == cumulative == working == gross == 0 and remainder == e.lots
        _need(min(accepted, cumulative, working, remainder, gross) >= 0
              and cumulative == gross == filled[oid] and accepted <= e.lots
              and (rejected or cumulative + working + remainder == accepted), "report quantity conservation mismatch")
        last_quantities[oid] = a["report_quantities"][i]
    _need(set(fees) <= fill_ids and len(fill_ids) == _get(o, "original_fill_count")
          and _get(o, "correction_count") == 0 and rejections == _get(o, "rejected_count"), "fill/fee/reject counter mismatch")
    for i, row in enumerate(ids):
        oid, task, revision, *_ = row
        e, qty, code = wanted[oid], a["order_quantities"][i], a["order_codes"][i]
        _need(all(a["order_ids_valid"][i][:3]) and (task, revision) == (e.task_id, e.revision_id), "order identity mismatch")
        _need(all(a["order_quantities_valid"][i]) and all(a["order_codes_valid"][i])
              and a["order_terms_valid"][i] == (True, True), "unknown order quantities/terms/codes")
        _need(a["order_keys"][i] == (u.account_id, u.symbol_id) and a["order_sides"][i] == (1,)
              and a["order_terms"][i] == (e.lots, e.limit_ticks)
              and code[:5] == (0, 1, 1, 4, 0), "not terminal buy-limit IOC lots")
        original, accepted, actual, leaves, working, pending, remainder, gross = qty
        rejected = code[5] == 1 and accepted == actual == leaves == gross == 0 and remainder == original
        _need(oid in last_quantities and original == e.lots and min(qty) >= 0
              and code[5] in (0, 1, 2) and actual == gross == filled[oid]
              and (rejected or actual + remainder == accepted <= original)
              and leaves == accepted - actual and working == pending == 0
              and (code[5] != 0 or accepted == actual == original)
              and last_quantities[oid] == (accepted, actual, working, remainder, gross), "terminal order/report conservation mismatch")
    _audit_ledger(n, o, a, u, by_clock, totals, fill_postings, zero_base_policy=zero_base_policy)
    actual = packet.manifest["provenance"]["kind"] == "actual_native"
    _need(not actual or (type(packet.manifest["native_class"]) is str
                        and packet.manifest["native_class"].startswith("_quantbt_native.")), "missing native capture identity")
    report = dict(status="PASS", proof="ACTUAL_NATIVE_OUTPUT_COLD_ACCOUNTING" if actual else "SYNTHETIC_TEST_ONLY",
                manifest_sha256=packet.manifest_sha256, principal_counts=totals[0], fee_counts=totals[1],
                actual_fee_rows=len(fees), absent_zero_fee_reports=sorted(fill_ids - fees.keys()),
                acquired_base_counts=totals[2], filled_lots=filled,
                nav_status="UNAVAILABLE" if _get(n, "nav") is None else "NOT_VALIDATED",
                source_and_liquidity_validation="NOT_PERFORMED")
    if zero_base_policy != "require_explicit":
        report["zero_base_policy"] = zero_base_policy
    return report


def _audit_ledger(n, o, a, u, by_clock, totals, fill_postings, *, zero_base_policy):
    keys, counts = _rows(n, "balance_keys", 2, "uint32"), _rows(n, "balance_counts", 7)
    absent_zero = (zero_base_policy == "native_absent_zero_v1" and not any(totals)
                   and u.opening_base_counts == 0 and not fill_postings
                   and keys == [(u.account_id, u.quote_currency)] and len(counts) == 1)
    _need(absent_zero or (len(keys) == len(counts) == 2
          and set(keys) == {(u.account_id, u.quote_currency), (u.account_id, u.base_currency)}),
          "both explicit terminal currency balances required")
    wallet = {u.quote_currency: [u.opening_quote_counts, 0, 0, 0, 0, 0, 0],
              u.base_currency: [u.opening_base_counts, 0, 0, 0, 0, 0, 0]}
    meta, values = _rows(n, "posting_metadata", 7), _rows(n, "posting_counts", 2)
    _need(len(meta) == len(values) == _get(n, "posting_count") == _get(n, "audit_posting_rows"), "ledger row/counter mismatch")
    changes, operations, operation_postings = {}, {}, {}
    previous_op = None
    for row, (before, after) in zip(meta, values, strict=True):
        op, source, economic, available, account, currency, bucket = row
        # Order metadata::order_operation and execution_v1::financial::fill_operation
        # both set source_event_id=operation_id; causation is a separate field.
        _need(op >= 0 and source == op and account == u.account_id and currency in wallet
              and 0 <= bucket < 7 and 0 <= economic <= available <= u.horizon_ns,
              "ledger identity/clock/bucket mismatch")
        _need(wallet[currency][bucket] == before and min(before, after) >= 0,
              "ledger before-count continuity mismatch")
        _need(op not in operations or op == previous_op, "noncontiguous ledger operation")
        _need(op not in operations or operations[op] == (economic, available), "operation clocks mismatch")
        operations[op] = (economic, available)
        previous_op = op
        operation_postings.setdefault(op, []).append((currency, bucket, after - before))
        wallet[currency][bucket] = after
        _need(bucket < 2 or before == after == 0, "unrequested debt/lock/claim mutation")
        change = changes.setdefault((economic, available), [0, 0])
        change[currency == u.base_currency] += after - before
    matched = {}
    for op, postings in operation_postings.items():
        # Native buy-only reservations move quote between available/reserved;
        # they cannot absorb a principal, base credit or fee posting.
        if len(postings) == 2:
            (currency, bucket, delta), (other_currency, other_bucket, other_delta) = postings
            if (currency == other_currency == u.quote_currency and delta < 0
                    and other_delta == -delta and (bucket, other_bucket) in ((0, 1), (1, 0))):
                continue
        clock = operations[op]
        ordinal = matched.get(clock, 0)
        expected = fill_postings.get(clock, [])
        _need(ordinal < len(expected) and postings == expected[ordinal],
              "ledger per-operation principal/base/fee amount/order/multiplicity mismatch")
        matched[clock] = ordinal + 1
    _need(all(matched.get(clock, 0) == len(expected) for clock, expected in fill_postings.items()),
          "ledger fill operation multiplicity mismatch")
    changes = {k: v for k, v in changes.items() if any(v)}
    _need(changes == by_clock, "actual ledger and fill principal/base/fee conservation mismatch")
    terminal = {currency: tuple(wallet[currency]) for currency in wallet}
    _need(all(terminal[currency] == count for (_, currency), count in zip(keys, counts, strict=True)), "terminal/journal mismatch")
    _need(terminal[u.quote_currency] == (u.opening_quote_counts - totals[0] - totals[1], 0, 0, 0, 0, 0, 0)
          and terminal[u.base_currency] == (u.opening_base_counts + totals[2], 0, 0, 0, 0, 0, 0), "terminal cash/base conservation mismatch")
    for name, width, dtype in (("position_keys", 2, "uint32"), ("position_lots", 1, "int64"),
                               ("position_posting_keys", 6, "int64"), ("capital_flows", 6, "int64"),
                               ("transfer_claims", 5, "int64"), ("reservation_metadata_u64", 4, "uint64"),
                               ("reservation_resources", 3, "int64")):
        _need(not _rows(n, name, width, dtype), "unrequested terminal/ledger state: " + name)
    _need(not a["reserve_ids"] and not a["reserve_counts"] and not a["reserve_currencies"], "terminal order reservation remains")
    ar, times, ptr, ops, delivered = (a[name] for name in
        ("account_report_ids", "account_report_times", "account_operation_ptr", "account_operation_ids", "account_report_delivered"))
    flat_ops = [row[0] for row in ops]
    _need(len(ar) == len(times) == len(delivered) == _get(o, "account_report_count")
          and len(ptr) == len(ar) + 1 and ptr[0] == (0,) and ptr[-1] == (len(ops),)
          and all(ptr[i][0] <= ptr[i + 1][0] for i in range(len(ar)))
          and len(set(flat_ops)) == len(flat_ops) and set(flat_ops) <= operations.keys(),
          "account report operation/journal join mismatch")
    _need(sum(row[0] for row in delivered) == _get(o, "delivered_account_report_count"), "account delivery counter mismatch")
    _need(len({row[0] for row in ar}) == len(ar)
          and all(0 <= t[0] <= t[1] <= t[2] <= u.horizon_ns for t in times), "account report identity/clock mismatch")
    for i, clock in enumerate(times):
        _need(all(operations[op] == clock[:2] for op in flat_ops[ptr[i][0]:ptr[i + 1][0]]),
              "account report/journal clock mismatch")
