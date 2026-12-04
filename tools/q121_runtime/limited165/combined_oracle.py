"""Bounded G-request cold audit over the shared lossless packet, never a run.

Only the registered synthetic request trees are supported. Source dataclasses
are imported at call time; there is no endpoint, matcher, account or native
dependency. PASS describes the saved evidence, not output/native admission.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from fractions import Fraction
import math
from types import SimpleNamespace

import numpy as np

from ..pilot164.oracle import _get, _rows, _schema, _LAYOUTS, _near
from .packets import ColdPacket, SCHEMA

__all__ = ("audit_combined",)

_CASES = ("D01N", "D04", "D05", "D06", "D07", "D08", "D09")
_ZERO = (0,) * 7
_EXPECTED = {
    "D01N": (1000, 10, 0, 0, "2000"),
    "D04": (980000, 10000, 0, 0, "100"),
    "D05": (8000, 6000, 0, 0, "2"),
    "D06": (999990, 1, 100, 0, "100.08"),
    "D07": (999998, 5, 94, 0, "100.08"),
    "D08": (700000, 30000, 10000, -30000, "101"),
    "D09": (700000, 30000, 10000, 10000, "101"),
}


def _need(condition, message):
    if not condition:
        raise ValueError("combined oracle: " + message)


def _spec(dtype, columns):
    return dtype, tuple(columns.split())


def _array(obj, name, width=1, dtype="int64", *, matrix=False):
    value = _get(obj, name)
    _need(type(value) is np.ndarray and value.ndim == (2 if matrix else 1)
          and (not matrix or value.shape[1] == width) and not value.flags.writeable
          and value.dtype == np.dtype(dtype) and value.dtype.isnative,
          "immutable flat exact-dtype buffer required: " + name)
    return _rows(obj, name, width, dtype)


def _strict_schema(obj, required):
    declared = _get(obj, "array_schema")
    _need(type(declared) in (list, tuple), "captured array schema required")
    for entry in declared:
        _need(type(entry) in (list, tuple) and len(entry) == 4, "malformed array schema")
        name, dtype, width, _ = entry
        _array(obj, name, width, dtype)
    return _schema(obj, required)


def _order_layout():
    layout = dict(_LAYOUTS)
    layout.update({name: _spec(dtype, columns) for name, dtype, columns in (
        ("command_keys", "uint32", "account symbol"),
        ("command_sides", "int8", "side"),
        ("order_keys", "uint32", "account symbol"),
        ("order_sides", "int8", "side"),
        ("order_terms", "int64", "demand_count price_ticks"),
        ("account_report_ids", "uint64", "report_id source_event_id"),
        ("account_report_times", "int64", "economic_at available_at received_at"),
        ("account_operation_ptr", "uint64", "offset"),
        ("account_operation_ids", "uint64", "operation_id"),
        ("account_report_delivered", "bool", "delivered"),
        ("instrument_revisions", "uint64", "definition_revision"),
        ("instrument_keys", "uint32", "symbol base quote instrument"),
        ("instrument_keys_valid", "bool", "symbol base quote instrument"),
        ("instrument_kinds", "uint8", "instrument_kind"),
        ("instrument_quantum_coefficients", "int64", "price_quantum quantity_quantum"),
        ("instrument_quantum_valid", "bool", "price_quantum quantity_quantum"),
        ("instrument_quantum_scales", "uint32", "price_quantum quantity_quantum"),
    )})
    for name in ("command_ids", "command_keys", "command_times", "command_sides",
                 "command_counts", "command_codes", "order_ids", "order_quantities",
                 "order_codes", "order_terms", "order_times", "report_ids", "report_keys",
                 "report_quantities", "report_codes", "report_sides", "reserve_ids"):
        layout[name + "_valid"] = ("bool", layout[name][1])
    layout["report_fill_price_valid"] = _spec("bool", "fill_price_ticks")
    return layout


_ALGORITHM = {name: _spec(dtype, columns) for name, dtype, columns in (
    ("task_ids", "uint64", "policy_id profile_revision task_id order_id_base command_id_base target_revision"),
    ("task_times", "int64", "starts_at submit_at deadline_at known_at as_of"),
    ("task_time_valid", "bool", "starts_at submit_at deadline_at known_at as_of"),
    ("task_values", "int64", "original_target_count known_filled_count known_entry_fill_lots known_working_count known_pending_count known_unreleased_count known_terminal_unfilled_count known_exit_fill_lots known_open_protection_lots known_virtual_protection_lots known_exit_committed_lots known_pending_protection_lots actual_filled_count actual_entry_fill_lots actual_exit_fill_lots actual_working_count actual_pending_count actual_unreleased_count actual_terminal_unfilled_count action_count"),
    ("child_ids", "uint64", "policy_id order_id"),
    ("child_values", "int64", "accepted_count filled_count actual_fill_lots working_count committed_count"),
    ("trace_ids", "uint64", "policy_id order_id command_id report_id"),
    ("trace_id_valid", "bool", "policy_id order_id command_id report_id"),
    ("trace_values", "int64", "at price_ticks auxiliary_ticks source_known_at reference_level quote_age_ns"),
    ("trace_valid", "bool", "at price_ticks auxiliary_ticks source_known_at reference_level quote_age_ns"),
)}

_PACKAGE = {name: _spec(dtype, columns) for name, dtype, columns in (
    ("package_ids", "uint64", "package_id profile_revision account"),
    ("package_values", "int64", "starts_at deadline_at as_of target_units actual_matched_units known_matched_units steps trace_dropped actor_at physical_observed_at adverse_completion_paths rejected_completion_paths"),
    ("package_flags", "bool", "quantity_complete lifecycle_complete sweep_complete sweep_specified stopped failed pending_atomic actor_at_valid physical_observed_at_valid"),
    ("package_risk", "float64", "actual_residual actor_known_residual projected_residual absolute_residual_seconds peak_residual unknown_seconds adverse_residual_min adverse_residual_max"),
    ("package_risk_valid", "bool", "actual_residual actor_known_residual projected_residual absolute_residual_seconds peak_residual unknown_seconds adverse_residual_min adverse_residual_max"),
    ("leg_ids", "uint64", "package_id node_id"),
    ("leg_values", "int64", "requested_count actual_filled_count actual_fill_lots working_count pending_count terminal_count attempts allocated_resource_count"),
    ("balance_ids", "uint64", "package_id account currency"),
    ("balance_counts", "int64", "available reserved locked principal interest receivable payable"),
    ("trace_ids", "uint64", "package_id node_id order_id"),
    ("trace_valid", "bool", "package_id node_id order_id"),
    ("trace_values", "int64", "at count"),
    ("mandate_ids", "uint64", "factor_id factor_unit_code risk_currency"),
    ("mandate_values", "float64", "target tolerance exposure_per_lot"),
    ("mandate_clocks", "int64", "factor_economic_at factor_available_at maximum_age_ns"),
    ("mandate_valid", "bool", "has_hedge_mandate"),
    ("match_ids", "uint64", "package_id source_event_id quote_id"),
    ("match_valid", "bool", "package_id source_event_id quote_id"),
    ("match_values", "int64", "actual_units economic_at available_at"),
)}


def _pairs(keys, values, label):
    _need(len(keys) == len(values) and len(set(keys)) == len(keys), label + " duplicate/misaligned keys")
    return dict(zip(keys, values, strict=True))


def _request(case_id, request):
    # These are immutable source constructors and input checks, never dispatch.
    from quantbt.core.financial_replay import FinancialReplayRequest
    from quantbt.core.financial_transport import FinancialExecutionRequestV1
    from .combined_requests import qualify_input
    if type(request) is FinancialReplayRequest:
        envelope = FinancialExecutionRequestV1(financial=request)
    else:
        _need(type(request) is FinancialExecutionRequestV1, "typed financial request required")
        envelope = request
    qualification = qualify_input(case_id, envelope)
    return envelope.financial, qualification


def _owner(request, oid):
    task = request.order_bundle.algorithm_bundle.tasks[0]
    if task.template.order_id <= oid <= task.template.order_id + task.maximum_actions:
        return "algorithm", task
    packages = request.order_bundle.package_bundle
    if packages is not None:
        for plan in packages.plans:
            for node in plan.nodes:
                base = node.command.order_id
                if base <= oid <= base + plan.maximum_attempts + 2:
                    return node.node_id, node
    raise ValueError("combined oracle: order outside reserved owner ranges")


def _orders(request, n):
    o = _get(n, "order_execution")
    _need(o is not None and _get(o, "schema_version") == 1
          and _get(o, "reports_available") is True and _get(o, "callback_failed") is False,
          "complete order audit required")
    a = _strict_schema(o, _order_layout())
    _instruments(request, o, a)
    enums = dict(_get(o, "enum_schema"))
    expected_enums = {"report_kind": {0: "Submitted", 1: "Accepted", 2: "Rejected", 3: "Filled",
                                     6: "CancelPending", 7: "Canceled", 10: "Expired"},
                      "command_kind": {0: "Place", 1: "Cancel", 2: "Amend"},
                      "liquidity_role": {0: "Maker", 1: "Taker"},
                      "demand_unit": {0: "Lots"}, "style": {1: "Limit"}}
    for name, expected in expected_enums.items():
        _need(name in enums and all(dict(enums[name]).get(k) == v for k, v in expected.items()),
              "enum schema changed: " + name)
    commands = {}
    names = ("command_keys", "command_times", "command_counts", "command_codes", "command_sides")
    count = len(a["command_ids"])
    _need(count == _get(o, "command_count"), "command counter differs")
    for name in names:
        _need(len(a[name]) == count and len(a[name + "_valid"]) == count, "command alignment")
    for i, ids in enumerate(a["command_ids"]):
        cid, oid, task, revision = ids
        _need(cid not in commands and all(a["command_ids_valid"][i][:2]), "duplicate/masked command")
        owner, source = _owner(request, oid)
        kind = a["command_codes"][i][0]
        _need(a["command_codes_valid"][i][0] and kind in (0, 1), "unsupported command kind")
        at = a["command_times"][i][0]
        _need(a["command_times_valid"][i][0] and 0 <= at <= request.as_of, "command clock")
        if owner == "algorithm":
            _need(source.command_id_base <= cid <= source.command_id_base + source.maximum_actions,
                  "algorithm command namespace")
            template = source.template
        else:
            plan = request.order_bundle.package_bundle.plans[0]
            template = source.command
            _need(template.command_id <= cid <= template.command_id + plan.maximum_steps + plan.maximum_attempts + 32
                  or (cid == 900000 and oid == 200000 and kind == 1), "package command namespace")
        if kind == 0:
            _need(all(a["command_ids_valid"][i]) and (task, revision) == (template.task_id, 1)
                  and all(a["command_keys_valid"][i]) and a["command_keys"][i] == (0, template.symbol)
                  and a["command_sides_valid"][i] == (True,)
                  and a["command_sides"][i][0] in (-1, 1)
                  and all(a["command_counts_valid"][i]) and a["command_counts"][i][0] > 0
                  and all(a["command_codes_valid"][i]) and a["command_codes"][i][1:3] == (0, 1),
                  "place command ownership/units/revision")
        commands[cid] = dict(oid=oid, owner=owner, kind=kind, at=at, index=i)
    orders = {}
    count = len(a["order_ids"])
    _need(count == _get(o, "order_count"), "order counter differs")
    for name in ("order_keys", "order_sides", "order_terms", "order_quantities", "order_codes", "order_times"):
        _need(len(a[name]) == count, "order alignment: " + name)
    for i, (oid, task, revision, *_rest) in enumerate(a["order_ids"]):
        owner, source = _owner(request, oid)
        template = source.template if owner == "algorithm" else source.command
        _need(oid not in orders and all(a["order_ids_valid"][i][:3])
              and (task, revision) == (template.task_id, 1)
              and a["order_keys"][i] == (0, template.symbol)
              and a["order_sides"][i][0] in (-1, 1)
              and all(a["order_terms_valid"][i]) and all(a["order_quantities_valid"][i])
              and all(a["order_codes_valid"][i][:5]), "order owner/revision/units/masks")
        q = a["order_quantities"][i]
        original, accepted, filled, leaves, working, pending, terminal, gross = q
        _need(min(q) >= 0 and gross == filled and leaves == accepted - filled
              and accepted <= original and working <= leaves and pending <= leaves
              and (accepted == 0 or filled + working + pending + terminal == accepted),
              "order quantity conservation")
        _need(any(c["oid"] == oid and c["kind"] == 0 for c in commands.values()), "order has no place command")
        orders[oid] = dict(index=i, owner=owner, task=task, reservation=a["order_ids"][i][3],
                           reservation_valid=a["order_ids_valid"][i][3], symbol=template.symbol,
                           side=a["order_sides"][i][0], lots=original, filled=filled,
                           working=working, pending=pending, price=a["order_terms"][i][1])
    nr = len(a["report_ids"])
    _need(nr == _get(o, "report_count") and len(_get(o, "report_reasons")) == nr, "report counter/reasons")
    for name in a:
        if name.startswith("report_") and not name.startswith("report_fee_"):
            _need(len(a[name]) == nr, "report row alignment: " + name)
    fees = defaultdict(list)
    for (rid,), (currency,), (count,) in zip(a["report_fee_report_ids"], a["report_fee_currencies"],
                                          a["report_fee_counts"], strict=True):
        _need(0 <= currency < len(request.currencies) and count == 0, "nonzero/unregistered fee")
        fees[rid].append((currency, count))
    seen, fills, reports, cumulative = set(), [], [], defaultdict(int)
    for i, ids in enumerate(a["report_ids"]):
        rid, oid, task, cid, revision, _ = ids
        _need(rid not in seen and oid in orders and cid in commands
              and commands[cid]["oid"] == oid and all(a["report_ids_valid"][i][:5])
              and (task, revision) == (a["order_ids"][orders[oid]["index"]][1], 1),
              "report order/command/task/revision join")
        seen.add(rid)
        clock = a["report_times"][i]
        _need(0 <= clock[0] <= clock[1] <= clock[2] <= request.as_of, "report clock/frontier")
        kind, role = a["report_codes"][i]
        _need(a["report_codes_valid"][i][0] and kind in (0, 1, 2, 3, 6, 7, 10),
              "unsupported/masked report status")
        _need(all(a["report_quantities_valid"][i]), "unavailable report quantity")
        row = dict(id=rid, oid=oid, cid=cid, clock=clock, kind=kind,
                   quantities=a["report_quantities"][i], reason=_get(o, "report_reasons")[i])
        reports.append(row)
        delta = a["report_fill_delta_lots"][i][0]
        if kind == 3:
            order = orders[oid]
            _need(delta > 0 and a["report_fill_price_valid"][i] == (True,)
                  and all(a["report_keys_valid"][i]) and a["report_keys"][i] == (order["symbol"], 0)
                  and a["report_sides_valid"][i] == (True,)
                  and a["report_sides"][i] == (order["side"],)
                  and a["report_codes_valid"][i][1] and role == 1, "fill masks/account/symbol/side/role")
            price = a["report_fill_price_ticks"][i][0]
            _need(price > 0 and (price - order["price"]) * order["side"] <= 0, "fill outside limit")
            cumulative[oid] += delta
            fills.append(dict(row, symbol=order["symbol"], side=order["side"], lots=delta,
                              price=price, owner=order["owner"], fee=fees.get(rid, [])))
        else:
            _need(delta == 0 and rid not in fees, "nonfill delta/fee")
        accepted, actual, working, terminal, gross = row["quantities"]
        _need(min(row["quantities"]) >= 0 and actual == gross == cumulative[oid]
              and (accepted == 0 or actual + working + terminal == accepted), "report quantity conservation")
    _need(set(fees) <= {f["id"] for f in fills} and len(fills) == _get(o, "original_fill_count")
          and _get(o, "correction_count") == 0
          and sum(r["kind"] == 2 for r in reports) == _get(o, "rejected_count")
          and all(cumulative[oid] == order["filled"] for oid, order in orders.items()),
          "fill/fee/rejection/order conservation")
    return o, a, commands, orders, reports, fills


def _instruments(request, output, arrays):
    bindings = request.order_bundle.instruments
    names = ("instrument_revisions", "instrument_keys", "instrument_keys_valid", "instrument_kinds",
             "instrument_quantum_coefficients", "instrument_quantum_valid", "instrument_quantum_scales")
    _need(all(len(arrays[name]) == len(bindings) for name in names), "instrument row alignment")
    exact = _get(output, "instrument_quantum_exact")
    _need(len(exact) == 2 * len(bindings) and not _get(output, "fee_rate_exact"), "instrument exact units/fee law")
    for i, binding in enumerate(bindings):
        spot = binding.kind == "spot"
        expected_key = (binding.symbol, binding.base, binding.quote, 0) if spot else (binding.symbol, 0, 0, binding.instrument)
        _need(arrays["instrument_keys"][i] == expected_key
              and arrays["instrument_keys_valid"][i] == ((True, True, True, False) if spot else (True, False, False, True))
              and arrays["instrument_kinds"][i] == (0 if spot else 1,)
              and arrays["instrument_revisions"][i] == (binding.definition_revision,)
              and all(arrays["instrument_quantum_valid"][i]), "instrument source/revision/masks")
        for j, unit in enumerate((binding.price_quantum, binding.quantity_quantum)):
            _need(type(exact[2*i+j]) is str and Fraction(exact[2*i+j]) == Fraction(unit)
                  and Fraction(arrays["instrument_quantum_coefficients"][i][j],
                               10 ** arrays["instrument_quantum_scales"][i][j]) == Fraction(unit),
                  "instrument exact quantity/price quantum differs")


def _algorithm(case_id, request, o, commands, orders, reports, fills):
    output = _get(o, "algorithms")
    _need(output is not None and _get(output, "schema_version") == 1
          and _get(output, "audit_available") is True, "algorithm audit missing")
    a = _strict_schema(output, _ALGORITHM)
    task = request.order_bundle.algorithm_bundle.tasks[0]
    _need(a["task_ids"] == [(1, 1, 77, 10000, 10000, 1)] and len(a["task_values"]) == 1
          and len(a["task_times"]) == 1 and a["task_time_valid"] == [(True,) * 5]
          and a["task_times"][0][:3] == (task.starts_at, task.submit_at, task.deadline_at)
          and a["task_times"][0][4] == request.as_of
          and task.submit_at <= a["task_times"][0][3] <= request.as_of,
          "algorithm task77 identity/timing")
    wanted = 10 if case_id == "D01N" else 6000 if case_id in ("D04", "D05") else 1 if case_id in ("D06", "D07") else 10000
    actual = sum(f["lots"] for f in fills if f["owner"] == "algorithm" and f["side"] == 1)
    q = a["task_values"][0]
    _need(actual == wanted and q[0] == task.template.demand_count
          and q[1] == q[2] == q[12] == q[13] == actual and q[7] == q[14] == 0
          and 0 < q[19] <= task.maximum_actions and _get(output, "trace_dropped") == [0],
          "algorithm actual versus known quantities/action/trace loss")
    _need(_get(output, "policy_kind") == ["bracket" if case_id == "D01N" else "visible_slicing"]
          and _get(output, "locus") == ["native_modeled" if case_id == "D01N" else "client"]
          and _get(output, "quantity_unit") == ["lots"], "algorithm policy/locus/units")
    children = _pairs(a["child_ids"], a["child_values"], "algorithm children")
    expected_children = {(1, oid) for oid, order in orders.items() if order["owner"] == "algorithm"}
    _need(set(children) == expected_children and len(_get(output, "child_roles")) == len(children), "algorithm child ownership")
    for (_, oid), values in children.items():
        order = orders[oid]
        _need(values[2] == order["filled"] and values[3] == order["working"], "algorithm child actual quantity")
    kinds, descriptions = _get(output, "trace_kinds"), _get(output, "trace_descriptions")
    _need(len(kinds) == len(descriptions) == len(a["trace_ids"]) == len(a["trace_values"])
          == len(a["trace_id_valid"]) == len(a["trace_valid"]), "algorithm trace alignment")
    seen_commands, seen_reports = set(), set()
    by_report = {r["id"]: r for r in reports}
    for ids, mask, values, valid, kind in zip(a["trace_ids"], a["trace_id_valid"], a["trace_values"],
                                            a["trace_valid"], kinds, strict=True):
        _need(mask[0] and ids[0] == 1 and valid[0] and 0 <= values[0] <= request.as_of,
              "algorithm trace identity/clock")
        if mask[1]:
            _need((1, ids[1]) in children, "algorithm trace foreign order")
        if kind == "command":
            _need(mask[2] and ids[2] in commands and commands[ids[2]]["owner"] == "algorithm"
                  and commands[ids[2]]["at"] == values[0], "algorithm trace command join")
            seen_commands.add(ids[2])
        elif kind == "report":
            _need(mask[3] and ids[3] in by_report and by_report[ids[3]]["oid"] == ids[1]
                  and values[0] == by_report[ids[3]]["clock"][2], "algorithm future/foreign received report")
            seen_reports.add(ids[3])
    _need(seen_commands == {cid for cid, c in commands.items() if c["owner"] == "algorithm"}
          and {r["id"] for r in reports if orders[r["oid"]]["owner"] == "algorithm"} <= seen_reports,
          "algorithm command/report trace omitted")
    if case_id == "D01N":
        rejects = [r for r in reports if r["kind"] == 2 and r["reason"] == "PRICE_BAND"]
        _need(rejects and all(r["clock"] == (4, 4, 4) for r in rejects)
              and q[19] == 5 and any("MAXIMUM_ACTIONS" in str(v) for v in descriptions)
              and all(order["working"] == order["pending"] == 0 for order in orders.values()),
              "D01N natural rejection/retry/maximum-actions correction missing")
    return actual


def _fill_economics(request, fill):
    binding = next(i for i in request.order_bundle.instruments if i.symbol == fill["symbol"])
    _need(binding.definition_revision == 1 and not binding.maker_fees and not binding.taker_fees,
          "unsupported definition/fee law")
    quantity = Fraction(binding.quantity_quantum) * fill["lots"] * fill["side"]
    price = Fraction(binding.price_quantum) * fill["price"]
    if binding.kind == "spot":
        base = quantity / Fraction(request.currencies[binding.base].quantum)
        principal = -quantity * price / Fraction(request.currencies[binding.quote].quantum)
        _need(base.denominator == principal.denominator == 1, "off-grid principal/base")
        return {binding.quote: int(principal), binding.base: int(base)}, None
    _need(binding.kind == "position" and len(request.instruments) == 1 and binding.instrument == 0,
          "unsupported fill instrument")
    definition = request.instruments[0]
    _need(definition.product == "linear" and definition.multiplier == "1"
          and binding.quantity_quantum == definition.quantity_quantum and price == 10,
          "unsupported position cost-basis/principal law")
    return {}, fill["lots"] * fill["side"]


def _ledger(request, n, a, orders, fills):
    opening = {c: list(counts) for account, c, counts in request.opening_balances if account == 0}
    wallet = {c: list(opening.get(c, _ZERO)) for c in range(len(request.currencies))}
    _need(len(opening) == len(request.opening_balances) and not request.opening_positions,
          "unsupported opening owner/position")
    meta = _array(n, "posting_metadata", 7)
    counts = _array(n, "posting_counts", 2)
    _need(len(meta) == len(counts) == _get(n, "posting_count") == _get(n, "audit_posting_rows"),
          "financial posting counters")
    groups, op_index = [], {}
    for row, pair in zip(meta, counts, strict=True):
        op, source, economic, available, account, currency, bucket = row
        _need(op >= 0 and source == op and account == 0 and currency in wallet
              and bucket in (0, 1) and 0 <= economic <= available <= request.as_of,
              "unsupported posting identity/currency/bucket/clock")
        if not groups or groups[-1]["id"] != op:
            _need(op not in op_index, "noncontiguous duplicate operation")
            op_index[op] = len(groups)
            groups.append(dict(id=op, clock=(economic, available), rows=[], position=None))
        g = groups[-1]
        _need(g["clock"] == (economic, available), "operation clocks disagree")
        g["rows"].append((currency, bucket, *pair))
    positions = _array(n, "position_posting_keys", 6)
    lots = _array(n, "position_posting_lots", 2)
    bases = _array(n, "position_posting_basis", 2, "float64")
    seen_position_ops = set()
    for key, pair, basis in zip(positions, lots, bases, strict=True):
        op, source, economic, available, account, instrument = key
        _need(op not in seen_position_ops and op >= 0 and source == op and account == instrument == 0
              and 0 <= economic <= available <= request.as_of, "position posting provenance")
        seen_position_ops.add(op)
        if op not in op_index:
            op_index[op] = len(groups)
            groups.append(dict(id=op, clock=(economic, available), rows=[], position=None))
        g = groups[op_index[op]]
        _need(g["clock"] == (economic, available), "position/wallet operation clocks")
        g["position"] = (pair, basis)
    groups.sort(key=lambda g: g["id"])
    _need(all(x["clock"][1] <= y["clock"][1] for x, y in zip(groups, groups[1:])), "noncausal operation order")
    expected = defaultdict(list)
    for f in fills:
        cash, position = _fill_economics(request, f)
        expected[f["clock"][:2]].append((cash, position, f["id"]))
    states, position, basis = [(0, {c: tuple(v) for c, v in wallet.items()}, 0, Fraction(0))], 0, Fraction(0)
    matched, fill_operations = set(), {}
    for g in groups:
        changes = Counter()
        raw = []
        for currency, bucket, before, after in g["rows"]:
            _need(wallet[currency][bucket] == before and after >= 0, "posting before/after continuity")
            wallet[currency][bucket] = after
            changes[currency] += after - before
            raw.append((currency, bucket, after - before))
        cash = {c: v for c, v in changes.items() if v}
        position_delta = None
        if g["position"] is not None:
            (before, after), (old_basis, new_basis) = g["position"]
            _need(before == position and after != before, "position posting continuity/zero fill")
            _near(old_basis, basis, "position before basis")
            position_delta = after - before
            position = after
            basis = Fraction(10) if position else Fraction(0)
            _near(new_basis, basis, "position after basis")
        if cash or position_delta is not None:
            candidates = [(c, p, rid) for c, p, rid in expected[g["clock"]]
                          if rid not in matched and c == cash and p == position_delta]
            _need(len(candidates) == 1, "per-fill principal/position operation missing, duplicated or ambiguous")
            rid = candidates[0][2]
            matched.add(rid)
            fill_operations[rid] = g["id"]
            if position_delta is None:
                # A spot principal and base exchange is one actual operation.
                _need(len(raw) == 2 and all(b == 0 for _, b, _ in raw), "spot principal posting multiplicity")
            else:
                _need(not any(delta for _, _, delta in raw), "linear position exchanged principal")
        else:
            _need(len(raw) == 2 and raw[0][0] == raw[1][0] and {raw[0][1], raw[1][1]} == {0, 1}
                  and raw[0][2] == -raw[1][2] != 0, "unexplained financial operation")
        states.append((g["clock"][1], {c: tuple(v) for c, v in wallet.items()}, position, basis))
    _need(matched == {f["id"] for f in fills}, "actual fill lacks independent ledger operation")
    terminal_keys = _array(n, "balance_keys", 2, "uint32")
    terminal = _pairs(terminal_keys, _array(n, "balance_counts", 7), "terminal balances")
    _need(set(terminal) <= {(0, c) for c in wallet}
          and all(terminal.get((0, c), _ZERO) == tuple(values) for c, values in wallet.items()),
          "terminal financial wallet disagrees with journal")
    expected_cash = {c: sum(opening.get(c, _ZERO)[:3]) for c in wallet}
    for fill in fills:
        cash, _ = _fill_economics(request, fill)
        for currency, delta in cash.items():
            expected_cash[currency] += delta
    _need(all(sum(values[:3]) == expected_cash[c] and tuple(values[2:]) == _ZERO[2:]
              for c, values in wallet.items()), "terminal native cash/principal/fees equation")
    pkeys = _array(n, "position_keys", 2, "uint32")
    pl = _array(n, "position_lots")
    pb = _array(n, "position_basis", 1, "float64")
    realized = _array(n, "position_realized_counts")
    _need(len(pkeys) == len(pl) == len(pb) == len(realized), "position terminal alignment")
    _need(pkeys in ([], [(0, 0)]) and (position == 0 if not pl else pl == [(position,)])
          and all(v == (0,) for v in realized), "terminal actual position/realized PNL")
    if pl:
        _near(pb[0][0], basis, "terminal position basis")
    for name, width in (("capital_flows", 6), ("transfer_claims", 5)):
        _need(not _array(n, name, width), "unrequested " + name)
    _reservations(request, n, a, orders, wallet)
    _account_reports(request, a, groups, fill_operations)
    return terminal, position, states, groups


def _reservations(request, n, a, orders, wallet):
    resources = _array(n, "reservation_resources", 3)
    metadata = _array(n, "reservation_metadata_u64", 4, "uint64")
    owners = _pairs([(row[0],) for row in metadata], [row[1:] for row in metadata], "reservation owners")
    reserve_rows = {}
    totals = Counter()
    for (oid, rid), valid, (currency,), (count,) in zip(a["reserve_ids"], a["reserve_ids_valid"],
            a["reserve_currencies"], a["reserve_counts"], strict=True):
        _need(all(valid) and oid in orders and count > 0 and (rid, currency) not in reserve_rows
              and (rid,) in owners and owners[(rid,)] == (0, orders[oid]["task"], 0),
              "reserve order/native task owner join")
        order = orders[oid]
        _need(order["reservation_valid"] and order["reservation"] == rid, "order reservation token differs")
        binding = next(i for i in request.order_bundle.instruments if i.symbol == order["symbol"])
        _need(binding.kind == "spot", "unsupported terminal position fee reserve")
        remaining = order["working"] + order["pending"]
        amount = Fraction(binding.quantity_quantum) * remaining
        wanted = (amount * order["price"] * Fraction(binding.price_quantum)
                  / Fraction(request.currencies[binding.quote].quantum) if order["side"] == 1 else
                  amount / Fraction(request.currencies[binding.base].quantum))
        _need(wanted.denominator == 1 and count == wanted
              and currency == (binding.quote if order["side"] == 1 else binding.base),
              "actual reserve differs from executable remainder")
        reserve_rows[(rid, currency)] = count
        totals[currency] += count
    native_rows = _pairs([(rid, c) for rid, c, _ in resources], [count for _, _, count in resources], "reserve resources")
    _need(native_rows == reserve_rows and {rid for rid, _ in native_rows} == {key[0] for key in owners}
          and all(values[1] == totals[c] for c, values in wallet.items()), "native reserved buckets not backed by actual orders")


def _account_reports(request, a, groups, fill_operations):
    ids, times, delivered = a["account_report_ids"], a["account_report_times"], a["account_report_delivered"]
    ptr = [r[0] for r in a["account_operation_ptr"]]
    ops = [r[0] for r in a["account_operation_ids"]]
    _need(len(ids) == len(times) == len(delivered) and len({r[0] for r in ids}) == len(ids)
          and len(ptr) == len(ids) + 1 and ptr[0] == 0 and ptr[-1] == len(ops)
          and all(x <= y for x, y in zip(ptr, ptr[1:]))
          and len(set(ops)) == len(ops), "account report/operation pointer schema")
    by_op = {g["id"]: g for g in groups}
    _need(set(fill_operations.values()) <= by_op.keys(), "fill financial journal custody")
    # Order commits carry their effects on order reports, not standalone
    # AccountFeedback. These exact requests contain no separate finance event.
    _need(not ids and not times and not delivered and not ops and ptr == [0],
          "unexpected standalone account financial report")
    for i, clock in enumerate(times):
        _need(delivered[i] == (True,) and 0 <= clock[0] <= clock[1] <= clock[2] <= request.as_of
              and all(by_op[op]["clock"] == clock[:2] for op in ops[ptr[i]:ptr[i+1]]),
              "account operation delivery/clock")


def _nav(request, wallet, position, sampled):
    total = Fraction(0)
    for currency, counts in wallet.items():
        net = sum(counts[:3]) + counts[5] - counts[3] - counts[4] - counts[6]
        if net:
            price = request.fx[currency]
            _need(price is not None and price.available_at <= sampled
                  and 0 <= sampled - price.economic_at <= price.maximum_age_ns,
                  "unavailable/stale FX witness")
            total += net * Fraction(request.currencies[currency].quantum) * Fraction(str(price.value))
    if position:
        mark = request.marks[0]
        _need(mark is not None and mark.available_at <= sampled
              and 0 <= sampled - mark.economic_at <= mark.maximum_age_ns and mark.value == 10,
              "unavailable/stale mark")
        # All admitted linear fills have entry 10; there is no exchanged principal.
    return total


_HISTORY = {name: (width, dtype) for width, dtype, names in (
    (4, "int64", "clocks"), (3, "uint64", "identities"), (1, "uint8", "kinds"),
    (1, "float64", "nav account_nav position_basis position_value price_values"),
    (1, "bool", "valid account_valid position_valid"),
    (1, "int64", "account_offsets wallet_offsets position_offsets position_lots price_offsets"),
    (1, "uint32", "account_ids"), (2, "uint32", "wallet_keys position_keys price_keys"),
    (7, "int64", "wallet_counts"), (1, "uint64", "flow_counts price_revisions"),
    (3, "int64", "price_clocks"),
) for name in names.split()}


def _reserve_frontier(request, orders, reports, sampled, *, boundary):
    current = {}
    candidates = set()
    def snapshot():
        total = [0] * len(request.currencies)
        for oid, working in current.items():
            order = orders[oid]
            binding = next(b for b in request.order_bundle.instruments if b.symbol == order["symbol"])
            if binding.kind != "spot" or not working:
                continue
            currency = binding.quote if order["side"] == 1 else binding.base
            amount = Fraction(working) * Fraction(binding.quantity_quantum)
            if order["side"] == 1:
                amount *= order["price"] * Fraction(binding.price_quantum)
            amount /= Fraction(request.currencies[currency].quantum)
            _need(amount.denominator == 1, "off-grid reserve frontier")
            total[currency] += int(amount)
        return tuple(total)
    for report in reports:
        if report["clock"][1] < sampled:
            current[report["oid"]] = report["quantities"][2]
    candidates.add(snapshot())
    for report in reports:
        if report["clock"][1] == sampled:
            current[report["oid"]] = report["quantities"][2]
            candidates.add(snapshot())
    return {snapshot()} if boundary else candidates


def _history(case_id, request, result, states, groups, reports, orders):
    h = _get(result, "observation_history")
    _need(h is not None, "eventwise observation history omitted")
    header, raw = _get(h, "header"), _get(h, "buffers")
    _need(type(raw) is dict and set(raw) == set(_HISTORY) and type(header) is dict
          and header.get("schema_version") == 1 and header.get("complete") is True, "incomplete/unknown history schema")
    b = SimpleNamespace(**raw)
    a = {name: _array(b, name, width, dtype, matrix=width > 1)
         for name, (width, dtype) in _HISTORY.items()}
    alias = _get(result.native, "observation_history")
    _need(alias is not None and _get(alias, "schema_version") == 1
          and _get(alias, "complete") is True and _get(alias, "issues") == header["issues"],
          "native/history wrapper completion alias differs")
    for name, (width, dtype) in _HISTORY.items():
        _array(alias, name, width, dtype)
        _need(np.array_equal(getattr(alias, name), raw[name].reshape(-1), equal_nan=True),
              "native/history wrapper buffer alias differs: " + name)
    count = len(a["clocks"])
    _need(2 <= count <= request.observation_plan.maximum_snapshots
          and len(header["issues"]) == count, "history length/capacity")
    for name in ("identities", "kinds", "nav", "valid", "flow_counts"):
        _need(len(a[name]) == count, "history snapshot alignment")
    groupspec = {"wallet": ("wallet_keys", "wallet_counts"),
                 "position": ("position_keys", "position_lots", "position_basis", "position_value", "position_valid"),
                 "account": ("account_ids", "account_nav", "account_valid"),
                 "price": ("price_keys", "price_clocks", "price_revisions", "price_values")}
    offsets = {}
    for group, names in groupspec.items():
        size = len(a[names[0]])
        _need(all(len(a[name]) == size for name in names), "history cells misaligned")
        ptr = [r[0] for r in a[group + "_offsets"]]
        _need(len(ptr) == count + 1 and ptr[0] == 0 and ptr[-1] == size
              and all(0 <= x <= y <= size for x, y in zip(ptr, ptr[1:])), "history offsets")
        offsets[group] = ptr
    external = {}
    bundle = request.order_bundle
    events = list(bundle.opportunities) + list(bundle.scheduled_commands) + list(bundle.algorithm_bundle.observations)
    if bundle.package_bundle is not None:
        for name in ("quotes", "hedge_updates", "risk_updates"):
            events.extend(getattr(bundle.package_bundle, name))
    for event in events:
        _need(event.event_id not in external, "duplicate source budget/event identity")
        external[event.event_id] = event
    frontiers, seen, grids, grid_wallets = {0}, set(), [], {}
    for i, (clock, identity, (kind,)) in enumerate(zip(a["clocks"], a["identities"], a["kinds"], strict=True)):
        sampled, economic, available, received = clock
        _need(0 <= economic <= available <= received and available <= sampled <= request.as_of
              and (i == 0 or sampled >= a["clocks"][i-1][0]) and kind in (0, 1, 4, 5), "history clock/kind")
        if kind == 1:
            ident, source, sequence = identity
            _need(ident > 0 and ident not in seen, "duplicate dispatch identity")
            seen.add(ident)
            if ident in external:
                e = external[ident]
                _need(identity == (e.event_id, e.source_id, e.source_sequence)
                      and clock[1:] == (e.economic_at, e.available_at, e.received_at), "external source clocks/revision")
            else:
                _need(source == ((1 << 63) | ident) and sequence == 0, "generated dispatch provenance")
        else:
            _need(identity == (0, 0, 0) and clock == (sampled,) * 4, "boundary identity/clock")
        lo, hi = offsets["wallet"][i:i+2]
        actual = _pairs(a["wallet_keys"][lo:hi], a["wallet_counts"][lo:hi], "history wallet")
        _need(set(actual) <= {(0, c) for c in range(len(request.currencies))}, "foreign history account")
        wallet = {c: actual.get((0, c), _ZERO) for c in range(len(request.currencies))}
        allowed_reserves = ({tuple(0 for _ in wallet)} if kind == 0 else _reserve_frontier(
            request, orders, reports, sampled, boundary=kind in (4, 5)))
        _need(tuple(wallet[c][1] for c in wallet) in allowed_reserves,
            "hypothetical/early native reserve release or ghost reserve")
        lo, hi = offsets["position"][i:i+2]
        _need(a["position_keys"][lo:hi] in ([], [(0, 0)]), "foreign history position")
        position = a["position_lots"][lo][0] if hi > lo else 0
        matches = [j for j in range(min(frontiers), len(states)) if states[j][1] == wallet and states[j][2] == position
                   and states[j][0] <= sampled]
        # Same-clock reserve/release may revisit an identical wallet. Preserve
        # all monotone compatible prefixes; a greedy max can skip a real event.
        candidates = {j for j in matches
            if all(g["clock"][1] >= sampled for g in groups[j:])
            and (kind not in (4, 5) or all(g["clock"][1] > sampled for g in groups[j:]))
            and any(j == old or j > old and kind == 1
                    and all(g["clock"] == (economic, available) for g in groups[old:j])
                    for old in frontiers)}
        _need(candidates, "history is not an actual contiguous journal prefix/dispatch frontier")
        frontiers = candidates
        if hi > lo:
            for j in frontiers:
                _near(a["position_basis"][lo][0], states[j][3], "history cost basis")
            _need(a["position_valid"][lo] == (True,), "unavailable position value")
            _near(a["position_value"][lo][0], 0, "history linear unrealized PNL")
        nav = _nav(request, wallet, position, sampled)
        lo, hi = offsets["account"][i:i+2]
        _need(a["account_ids"][lo:hi] == [(0,)] and a["account_valid"][lo:hi] == [(True,)]
              and a["valid"][i] == (True,) and a["flow_counts"][i] == (0,)
              and not header["issues"][i], "invalid/unavailable financial observation")
        _near(a["nav"][i][0], nav, "history NAV")
        _near(a["account_nav"][lo][0], nav, "history account NAV")
        lo, hi = offsets["price"][i:i+2]
        wanted = {(0, j): p for j, p in enumerate(request.fx) if p is not None}
        wanted.update({(1, j): p for j, p in enumerate(request.marks) if p is not None})
        _need(set(a["price_keys"][lo:hi]) == set(wanted) and hi-lo == len(wanted), "price vintage roster")
        for key, vintage, (revision,), (value,) in zip(a["price_keys"][lo:hi], a["price_clocks"][lo:hi],
                a["price_revisions"][lo:hi], a["price_values"][lo:hi], strict=True):
            p = wanted[key]
            _need(vintage == (p.economic_at, p.available_at, p.maximum_age_ns) and revision == p.revision,
                  "price vintage refreshed/substituted")
            _near(value, p.value, "history price")
        if kind == 4:
            grids.append(sampled)
            grid_wallets[sampled] = wallet
    _need(a["kinds"][0] == (0,) and a["clocks"][0][0] == 0 and a["kinds"][-1] == (5,)
          and a["clocks"][-1][0] == request.as_of and len(groups) in frontiers
          and grids == list(request.observation_plan.grid_times) and set(external) <= seen,
          "missing opening/grid/closing/source/commit history")
    if case_id == "D05":
        for at in (3, 6):
            _need(grid_wallets[at][0] == (8000, 12000, 0, 0, 0, 0, 0), "D05 accepted native reserve/spendable witness")
        _need(grid_wallets[11][0] == (8000, 0, 0, 0, 0, 0, 0)
              and any(r["kind"] == 2 and r["oid"] >= 100000 and r["reason"]
                      and any(word in r["reason"].lower() for word in ("spendable", "insufficient", "resource"))
                      for r in reports), "D05 actual rejection/fill history")
    return count


def _liquidity(case_id, request, fills, matches):
    used, identities = Counter(), set()
    opportunities = request.order_bundle.opportunities
    for p in opportunities:
        identity = (p.liquidity_id, p.symbol)
        _need(identity not in identities, "duplicate shared opportunity budget")
        identities.add(identity)
    private = {f["id"] for f in fills if case_id == "D07" and f["owner"] != "algorithm"}
    for f in fills:
        if f["id"] in private:
            continue
        at = f["clock"][0]
        eligible = [p for p in opportunities if (p.symbol, p.side, p.price_ticks) == (f["symbol"], f["side"], f["price"])
                    and p.available_at <= at and 0 <= at - p.economic_at <= p.maximum_age_ns
                    and used[p.liquidity_id] < p.lots]
        _need(len(eligible) == 1, "actual fill has unknown/ambiguous opportunity provenance")
        p = eligible[0]
        used[p.liquidity_id] += f["lots"]
        _need(used[p.liquidity_id] <= p.lots, "shared opportunity overdrawn/reissued")
    if case_id == "D04":
        _need(sum(used.values()) == 10000, "D04 shared depletion")
    if case_id == "D07":
        _need(matches == 2 and sum(used.values()) == 1 and len(private) == 2,
              "private quote and public source conflated")
    return dict(used)


def _packages(case_id, request, o, orders, fills, terminal):
    output = _get(o, "packages")
    if case_id == "D01N":
        _need(output is None, "D01N unexpected package")
        return None, 0
    _need(output is not None and _get(output, "schema_version") == 1
          and _get(output, "audit_available") is True, "package audit missing")
    a = _strict_schema(output, _PACKAGE)
    plan = request.order_bundle.package_bundle.plans[0]
    _need(a["package_ids"] == [(1, 2 if case_id == "D09" else 1, 0)]
          and len(a["package_values"]) == len(a["package_flags"]) == 1,
          "package owner/revision/counter")
    values, flags = a["package_values"][0], a["package_flags"][0]
    _need(values[:4] == (plan.starts_at, plan.deadline_at, request.as_of, plan.target_units)
          and 0 <= values[6] <= plan.maximum_steps and values[7] == 0
          and not flags[0] and not flags[1] and not flags[6], "package target/completion/trace loss")
    policy = {"concurrent": "concurrent_best_effort"}.get(plan.policy, plan.policy)
    _need(_get(output, "policies") == [policy]
          and _get(output, "loci") == ["client" if plan.locus == "client" else "native_modeled"], "package policy/locus")
    balances = _pairs([(account, currency) for package, account, currency in a["balance_ids"]
                       if package == 1], a["balance_counts"], "package balance view")
    _need(all(ids[0] == 1 for ids in a["balance_ids"]) and balances == terminal,
          "package manufactured a second account wallet")
    legs = _pairs(a["leg_ids"], a["leg_values"], "package legs")
    _need(set(legs) == {(1, node.node_id) for node in plan.nodes}
          and len(_get(output, "leg_units")) == len(legs)
          and all(unit == "lots" for unit in _get(output, "leg_units")), "package leg roster/units")
    expected_fills = {"D04": (4000,), "D05": (0,), "D06": (0, 0), "D07": (4, 6),
                      "D08": (30000, 30000), "D09": (30000, 60000)}[case_id]
    for node, expected in zip(plan.nodes, expected_fills, strict=True):
        row = legs[(1, node.node_id)]
        actual = sum(f["lots"] for f in fills if f["owner"] == node.node_id)
        _need(row[1] == row[2] == actual == expected and row[4] == 0
              and 0 <= row[6] <= plan.maximum_attempts, "package actual leg fills/attempts")
        requested = (2 if node.node_id == 1 else 3) * 2 if case_id == "D07" else 0 if case_id == "D06" else node.command.demand_count
        if case_id not in ("D08", "D09") or node.node_id == 1:
            _need(row[0] == requested, "package requested original/matched quantity")
        if case_id in ("D08", "D09") and node.node_id == 1:
            _need(row[3] == 70000, "primary real working remainder erased")
    matched = values[4]
    _need(matched == values[5] == (2 if case_id == "D07" else 0), "matched target/known remainder")
    _need(len(a["trace_ids"]) == len(a["trace_values"]) == len(a["trace_valid"])
          == len(_get(output, "trace_kinds")) == len(_get(output, "trace_reasons")), "package trace alignment")
    trace = []
    for ids, valid, (at, count), kind in zip(a["trace_ids"], a["trace_valid"], a["trace_values"],
                                            _get(output, "trace_kinds"), strict=True):
        _need(valid[0] and ids[0] == 1 and 0 <= at <= request.as_of
              and (not valid[1] or (1, ids[1]) in legs)
              and (not valid[2] or ids[2] in orders and orders[ids[2]]["owner"] != "algorithm"),
              "package trace owner/clock")
        trace.append((kind, at, count, ids, valid))
    if case_id == "D06":
        _need(any(t[0] == "ATOMIC_REJECTED" for t in trace)
              and not any(order["owner"] != "algorithm" for order in orders.values())
              and not a["match_ids"], "failed atomic package left ghost committed state")
    if case_id == "D07":
        _need(a["match_valid"] == [(True, True, True)] and len(a["match_ids"]) == len(a["match_values"]) == 1
              and a["match_ids"][0][0] == 1 and a["match_ids"][0][1] >= 1 << 57
              and a["match_ids"][0][2] == 77 and a["match_values"] == [(2, 10, 10)]
              and any(t[0] == "ATOMIC_COMMITTED" for t in trace), "actual private quote match provenance")
    else:
        _need(not a["match_ids"] and not a["match_values"] and not a["match_valid"], "unexpected atomic matches")
    return (output, a, trace), matched


def _hedge(case_id, request, package, commands, orders, reports, fills):
    output, a, trace = package
    # The mandate changes at actor receipt, not its earlier economic/available time.
    target_at = 23 if case_id == "D09" else None
    points = {2, request.as_of}
    points.update(f["clock"][0] for f in fills)
    if target_at is not None:
        points.add(target_at)
    integral, peak, physical_rows, received_rows, projected_rows = Fraction(0), Fraction(0), [], [], []
    endpoints = sorted(points)
    all_points = sorted(points | {r["clock"][2] for r in reports} | {c["at"] for c in commands.values()})
    def residual(at, known):
        exposure = sum(Fraction(f["lots"] * f["side"], 10000) for f in fills
                       if f["owner"] != "algorithm" and f["clock"][2 if known else 0] <= at)
        return exposure - (4 if target_at is not None and at >= target_at else 0)
    for start, end in zip(endpoints, endpoints[1:]):
        value = residual(start, False)
        integral += abs(value) * Fraction(end-start, 10**9)
        peak = max(peak, abs(value))
    for at in all_points:
        physical_rows.append((at, str(residual(at, False))))
        known = residual(at, True)
        received_rows.append((at, str(known)))
        working = 0
        for oid, order in orders.items():
            if order["owner"] != 2:
                continue
            latest = [r for r in reports if r["oid"] == oid and r["clock"][2] <= at]
            if latest:
                working += latest[-1]["quantities"][2] * order["side"]
        projected_rows.append((at, str(known + Fraction(working, 10000))))
    wanted = Fraction(49 if case_id == "D09" else 27, 10**9)
    _need(integral == wanted, "independent physical residual integral differs")
    risk, valid = a["package_risk"], a["package_risk_valid"]
    _need(len(risk) == len(valid) == 1 and all(valid[0]), "unavailable residual/risk must not become zero")
    expected = (residual(request.as_of, False), residual(request.as_of, True),
                Fraction(projected_rows[-1][1]), integral, peak, Fraction(0))
    for i, value in enumerate(expected):
        actual = risk[0][i]
        _need(math.isfinite(actual), "nonfinite residual")
        if i in (3, 5):
            _need(abs(actual-float(value)) <= 1e-15, "residual integral/unknown clock unit")
        else:
            _near(actual, value, "physical/received/projected residual")
    _near(risk[0][6], 0, "adverse residual minimum")
    _near(risk[0][7], 7, "adverse primary working remainder")
    _need(_get(output, "adverse_status") == ["AVAILABLE_FROZEN_PRICE_FULL_FILL_ENVELOPE"],
          "unavailable adverse risk")
    target = 4 if case_id == "D09" else 0
    _need(a["mandate_valid"] == [(True,)] and a["mandate_ids"] == [(1, 0, 0)]
          and a["mandate_clocks"] == [(0, 0, 1000)] and len(a["mandate_values"]) == 1,
          "hedge factor/numeraire/vintage")
    for actual, expected_value in zip(a["mandate_values"][0], (target, .00001, .0001), strict=True):
        _near(actual, expected_value, "received mandate")
    old_cancel = [r for r in reports if r["oid"] == 200000 and r["kind"] == 7]
    _need(len(old_cancel) == 1 and old_cancel[0]["clock"] == (24, 24, 26)
          and any(c["oid"] == 200000 and c["kind"] == 1 and c["at"] == 20 for c in commands.values()),
          "old cancel request/effective/received frontier")
    hedge_fills = sorted((f["clock"], f["side"], f["lots"]) for f in fills if f["owner"] == 2)
    expected_fills = [((16, 16, 18), -1, 20000), ((22, 22, 24), -1, 5000),
                      ((30, 30, 32), 1, 35000) if case_id == "D09" else ((28, 28, 30), -1, 5000)]
    _need(hedge_fills == expected_fills, "actual late/replacement signed hedge fills")
    places = [(cid, c) for cid, c in commands.items() if c["owner"] == 2 and c["kind"] == 0]
    _need(len(places) == 2 and any(c["oid"] == 200000 and c["at"] == 12 for _, c in places)
          and any(c["oid"] == 200001 and c["at"] == 26 for _, c in places), "received-frontier hedge requests")
    replacement = orders[200001]
    _need(replacement["lots"] == (35000 if case_id == "D09" else 5000)
          and replacement["side"] == (1 if case_id == "D09" else -1), "opposite replacement before known cancel/late-fill receipt")
    hedge_trace = [(t[1], t[2]) for t in trace if t[0] == "HEDGE_REQUEST"]
    _need(hedge_trace == [(12, -30000), (26, 35000 if case_id == "D09" else -5000)],
          "signed actor hedge trace differs")
    return dict(absolute_residual_seconds=str(integral), physical=physical_rows,
                received=received_rows, projected=projected_rows)


def _terminal_risk(case_id, request, n, terminal, position):
    keys = _array(n, "risk_unit_keys", 1, "uint32")
    values = _array(n, "risk_unit_values", 8, "float64")
    valid = _array(n, "risk_unit_valid", 8, "bool")
    report = _get(n, "risk_summary")
    # initial_risk governs order preflight; only risk_request publishes this report.
    _need(request.risk_request is None and report is None and not keys and not values
          and not valid, "unrequested terminal risk report/units")
    if case_id not in ("D08", "D09"):
        return "NOT_REQUESTED"
    nav = _nav(request, {c: terminal.get((0, c), _ZERO) for c in range(3)}, position, request.as_of)
    gross = Fraction(abs(position), 1000)
    return dict(status="TERMINAL_REPORT_NOT_REQUESTED", initial_risk="DECLARED_ORDER_PREFLIGHT",
                diagnostic_only=True, nav=str(nav), position_gross=str(gross),
                position_initial_margin=str(gross/10), position_maintenance_margin=str(gross/20))


def audit_combined(case_id, request, packet) -> dict:
    """Audit saved D04-D09/D01N evidence; malformed/unsupported inputs fail closed.

    ``packet`` must be a shared ``read_packet`` ColdPacket with case_id and
    request_sha256 bindings. Legacy typed financial requests are enveloped for
    the exact input qualifier. No test, decoder, simulation or native call runs.
    """
    base = dict(case_id=case_id if type(case_id) is str else None,
                output_admission="HOLD_OUTPUT_BOUND", native_execution_authorized=False)
    if type(case_id) is str and case_id in ("G01", "G02", "G03", "D01", "D02", "D03"):
        return dict(base, status="HELD", reason="HOLD_EXACT_TUPLE")
    try:
        _need(type(case_id) is str and case_id in _CASES, "unknown/unsupported case")
        _need(type(packet) is ColdPacket and type(packet.manifest) is dict
              and packet.manifest.get("schema") == SCHEMA and packet.manifest.get("complete_output") is True,
              "complete shared ColdPacket required")
        r, qualified = _request(case_id, request)
        manifest, result = packet.manifest, packet.result
        binding = manifest["binding"]
        _need(binding.get("case_id") == case_id and binding.get("request_sha256") == qualified["request_sha256"],
              "packet request/case binding differs")
        _need(type(packet.manifest_sha256) is str and len(packet.manifest_sha256) == 64,
              "caller-pinned manifest digest required")
        _need(_get(result, "exception") is None and not _get(result, "capture_errors"), "partial/failed output cannot PASS")
        kind = manifest["provenance"]["kind"]
        _need(kind in ("synthetic_test", "actual_native"), "unknown evidence provenance")
        _need(kind != "actual_native" or str(manifest.get("native_class", "")).startswith("_quantbt_native."),
              "actual native class identity missing")
        n = _get(result, "native")
        _need(n is not None and _get(n, "schema_version") == 1 and _get(n, "status") == "COMPLETE"
              and not _get(n, "valuation_issues") and not _get(n, "risk_discrepancies"), "incomplete financial output")
        o, a, commands, orders, reports, fills = _orders(r, n)
        _need(len(fills) == {"D01N": 1, "D04": 2, "D05": 1, "D06": 1, "D07": 3, "D08": 5, "D09": 5}[case_id],
              "registered original financial fill count differs")
        algorithm = _algorithm(case_id, r, o, commands, orders, reports, fills)
        terminal, position, states, groups = _ledger(r, n, a, orders, fills)
        quote, first, second, expected_position, nav_string = _EXPECTED[case_id]
        reserve = 700000 if case_id in ("D08", "D09") else 0
        wanted = (quote-reserve, reserve, 0, 0, 0, 0, 0)
        _need(terminal.get((0, 0)) == wanted and terminal.get((0, 1), _ZERO) == (first, 0, 0, 0, 0, 0, 0)
              and (len(r.currencies) == 2 or terminal.get((0, 2), _ZERO) == (second, 0, 0, 0, 0, 0, 0))
              and position == expected_position, "registered actual money/position state differs")
        nav = _nav(r, {c: terminal.get((0, c), _ZERO) for c in range(len(r.currencies))}, position, r.as_of)
        _need(nav == Fraction(nav_string), "independent registered NAV differs")
        _near(_get(n, "nav"), nav, "terminal NAV")
        _near(_get(n, "collateral_adjusted_value"), nav, "terminal collateral value")
        _need(_array(n, "account_ids", 1, "uint32") == [(0,)]
              and _array(n, "account_nav_valid", 1, "bool") == [(True,)], "account NAV owner/validity")
        account_nav = _array(n, "account_nav", 1, "float64")
        _need(len(account_nav) == 1, "account NAV alignment")
        _near(account_nav[0][0], nav, "account NAV")
        package, matched = _packages(case_id, r, o, orders, fills, terminal)
        liquidity = _liquidity(case_id, r, fills, matched)
        observations = _history(case_id, r, result, states, groups, reports, orders)
        residual = _hedge(case_id, r, package, commands, orders, reports, fills) if case_id in ("D08", "D09") else None
        risk = _terminal_risk(case_id, r, n, terminal, position)
        return dict(base, status="PASS", proof="SYNTHETIC_TEST_ONLY" if kind == "synthetic_test" else "SAVED_NATIVE_COLD_EVIDENCE_ONLY",
                    manifest_sha256=packet.manifest_sha256, request_sha256=qualified["request_sha256"],
                    fills_checked=len(fills), algorithm_task77_fill_lots=algorithm, matched_units=matched,
                    remaining_units=3 if case_id == "D07" else None,
                    terminal_balances={str(c): list(v) for (_, c), v in terminal.items()},
                    position_lots=position, nav=str(nav), opportunity_consumption=liquidity,
                    observations_checked=observations, residual=residual, risk=risk,
                    prefix_terminal_states="NOT_INFERRED_FROM_TERMINAL_PACKET",
                    exact_G01_G03="HELD", D01N_disposition="VARIANT_NOT_LITERAL" if case_id == "D01N" else None)
    except (ValueError, TypeError, AttributeError, KeyError, IndexError, OverflowError, StopIteration) as error:
        return dict(base, status="FAIL_CLOSED", reason=str(error),
                    manifest_sha256=packet.manifest_sha256 if type(packet) is ColdPacket else None)
