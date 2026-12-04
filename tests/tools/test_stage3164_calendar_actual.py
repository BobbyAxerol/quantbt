"""Literal native-shaped calendar witnesses; no native invocation or packets."""
from copy import deepcopy
from dataclasses import replace
from types import SimpleNamespace as NS
import json

import numpy as np
import pytest

from tools.q121_runtime.spot164_facts import Bar, HOUR, MS
from tools.q121_runtime.stage3164_facts import CalendarMarket, DatedDefinition, NAMES
from tools.q121_runtime.stage3164_calendar import make_calendar
from tools.q121_runtime.stage3164_calendar_actual import audit, UnsupportedCalendarPath

Q = 100_000_000
INTERNAL = 1 << 63
GENERATED = 1 << 57


def witness(*, traded=True, full_exit=False, stale_terminal=False):
    """Numbers below are hand-accounted, not obtained from the tested reducer."""
    definitions = tuple(DatedDefinition(name, HOUR, expiry * HOUR)
                        for name, expiry in zip(NAMES, (20, 40), strict=True))
    series = tuple(tuple(Bar(hour * HOUR, price, price, i, str(symbol + 1) * 64)
                         for i, (hour, price) in enumerate(((2, opening), (18, closing))))
                   for symbol, (opening, closing) in enumerate((("100", "120"), ("110", "125"))))
    request = make_calendar(CalendarMarket(definitions, series)).request
    if stale_terminal:
        request = replace(request, carry_bundle=replace(request.carry_bundle,
            events=tuple(replace(e, payload=(e.payload[0], 0)) for e in request.carry_bundle.events)))
    b = request.order_bundle
    opening, entry, exit_at, end = b.decision_times
    # state = (cash counts, lots near/far, basis near/far, realized counts, fees)
    states = [(20_000 * Q, (0, 0), (0., 0.), (0, 0), 0)]
    fills = []
    if traded:
        states += [
            (20_000 * Q - 4_000_000, (1000, 0), (100., 0.), (0, 0), 4_000_000),
            (20_000 * Q - 8_400_000, (1000, -1000), (100., 110.), (0, 0), 8_400_000),
        ]
        if full_exit:
            states += [
                (20_000 * Q + 1_986_800_000, (0, -1000), (0., 110.), (2_000_000_000, 0), 13_200_000),
                (20_000 * Q + 481_800_000, (0, 0), (0., 0.), (2_000_000_000, -1_500_000_000), 18_200_000),
            ]
        else:
            states += [
                (20_000 * Q + 490_400_000, (750, -1000), (100., 110.), (500_000_000, 0), 9_600_000),
                (20_000 * Q + 114_150_000, (750, -750), (100., 110.), (500_000_000, -375_000_000), 10_850_000),
            ]
        close = 1000 if full_exit else 250
        fills = [
            (1, 101, 0, 1, 1000, 400, entry, entry + MS, 4_000_000),
            (2, 102, 1, -1, 1000, 440, entry + 2 * MS, entry + 3 * MS, 4_400_000),
            (3, 103, 0, -1, close, 480, exit_at, exit_at + MS, 4_800_000 if full_exit else 1_200_000),
            (4, 104, 1, 1, close, 500, exit_at + 2 * MS, exit_at + 3 * MS, 5_000_000 if full_exit else 1_250_000),
        ]
    columns = {name: [] for name in (
        "clocks", "identities", "kinds", "nav", "valid", "flow_counts", "account_ids", "account_nav",
        "account_valid", "wallet_keys", "wallet_counts", "position_keys", "position_lots", "position_basis",
        "position_value", "position_valid", "price_keys", "price_clocks", "price_revisions", "price_values")}
    for group in ("account", "wallet", "position", "price"):
        columns[group + "_offsets"] = [0]
    issues, defined, marks, cursor = [], set(), {}, 0

    def snapshot(at, kind, identity=0, source=0, sequence=0, clocks=None):
        cash, lots, basis, _realized, _fees = states[cursor]
        touched = ({0} if cursor == 1 else {0, 1}) if cursor else set()
        columns["clocks"].append((at, *(clocks or (at,) * 3)))
        columns["identities"].append((identity, source, sequence))
        columns["kinds"].append(kind)
        columns["flow_counts"].append(0)
        columns["wallet_keys"].append((0, 0))
        columns["wallet_counts"].append((cash, 0, 0, 0, 0, 0, 0))
        row_issues, upl = [], 0.
        for symbol in sorted(touched):
            mark = marks[symbol]
            valid = lots[symbol] != 0 and at - mark[0] <= mark[2]
            value = lots[symbol] * .001 * (mark[4] - basis[symbol]) if valid else float("nan")
            if lots[symbol] and not valid:
                row_issues.append(f"StaleMark(InstrumentId({symbol}))")
            if valid:
                upl += value
            for name, value_ in (("position_keys", (0, symbol)), ("position_lots", lots[symbol]),
                                 ("position_basis", basis[symbol]), ("position_value", value), ("position_valid", valid)):
                columns[name].append(value_)
        valid = not row_issues
        nav = cash / Q + upl if valid else float("nan")
        for name, value in (("nav", nav), ("valid", valid), ("account_ids", 0),
                            ("account_nav", nav), ("account_valid", valid)):
            columns[name].append(value)
        fx = request.fx[0]
        prices = {(0, 0): (fx.economic_at, fx.available_at, fx.maximum_age_ns, fx.revision, fx.value)}
        prices.update({(1, s): marks[s] for s in defined})
        for key, (economic, available, age, revision, value) in sorted(prices.items()):
            columns["price_keys"].append(key)
            columns["price_clocks"].append((economic, available, age))
            columns["price_revisions"].append(revision)
            columns["price_values"].append(value)
        for group, field in (("account", "account_ids"), ("wallet", "wallet_keys"),
                              ("position", "position_lots"), ("price", "price_values")):
            columns[group + "_offsets"].append(len(columns[field]))
        issues.append(tuple(row_issues))

    def external(event):
        if getattr(event, "kind", None) == "definition":
            symbol = event.profile.instrument
            defined.add(symbol)
            p = request.marks[symbol]
            marks[symbol] = (p.economic_at, p.available_at, p.maximum_age_ns, p.revision, p.value)
        elif getattr(event, "kind", None) == "mark":
            marks[event.payload[0]] = (event.economic_at, event.available_at, event.payload[1], event.revision, float(event.reference))
        received = event.available_at if event.received_at is None else event.received_at
        snapshot(event.available_at, 1, event.event_id, event.source_id, event.source_sequence,
                 (event.economic_at, event.available_at, received))

    def fill(index):
        nonlocal cursor
        cursor = index + 1
        report = fills[index]
        snapshot(report[6], 1, GENERATED + 10 + index, INTERNAL | (GENERATED + 10 + index), 0,
                 (report[6], report[6], report[7]))

    snapshot(opening, 0)
    for event in request.product_bundle.events:
        external(event)
    for event in b.opportunities[:2]:
        external(event)
    if traded:
        fill(0)
        fill(1)
    snapshot(entry + 3 * MS, 4)
    # Same inventory at a later event: both marks now stale, no zero NAV fill.
    at = exit_at - 3 * MS
    snapshot(at, 1, GENERATED + 100, INTERNAL | (GENERATED + 100))
    for event in request.carry_bundle.events:
        external(event)
    external(b.package_bundle.risk_updates[0])
    for event in b.opportunities[2:]:
        external(event)
    if traded:
        fill(2)
        fill(3)
    snapshot(exit_at + 5 * MS, 4)
    snapshot(end, 4)
    snapshot(end, 5)
    widths = dict(clocks=4, identities=3, wallet_keys=2, wallet_counts=7, position_keys=2, price_keys=2, price_clocks=3)
    floats = {"nav", "account_nav", "position_basis", "position_value", "price_values"}
    bools = {"valid", "account_valid", "position_valid"}
    for name, values in columns.items():
        dtype = bool if name in bools else float if name in floats else np.uint64 if name == "identities" else np.int64
        columns[name] = np.asarray(values, dtype=dtype)
        if name in widths:
            columns[name] = columns[name].reshape(-1, widths[name])
    n = len(fills)
    primary = b.package_bundle.plans[0].nodes[0].command
    order = NS(reports_available=True, correction_count=0, original_fill_count=n,
        report_ids=np.array([(identity, primary.order_id + 1 if task == 101 else task * 256, task,
                              primary.command_id + 2 if task == 101 else task * 256, 1, identity)
                             for identity, task, *_ in fills], dtype=np.uint64).reshape(-1, 6),
        report_keys=np.array([(s, 0) for _id, _task, s, *_ in fills], dtype=np.int64).reshape(-1, 2),
        report_times=np.array([(at, at, received) for *_rest, at, received, _fee in fills], dtype=np.int64).reshape(-1, 3),
        report_codes=np.array([(3, 1)] * n, dtype=np.int64).reshape(-1, 2),
        report_quantities=np.array([(lots, lots, 0, 0, lots) for _id, _task, _s, _side, lots, *_ in fills], dtype=np.int64).reshape(-1, 5),
        report_sides=np.array([row[3] for row in fills], dtype=np.int64),
        report_fill_delta_lots=np.array([row[4] for row in fills], dtype=np.int64),
        report_fill_price_ticks=np.array([row[5] for row in fills], dtype=np.int64),
        report_fee_report_ids=np.array([row[0] for row in fills], dtype=np.uint64),
        report_fee_currencies=np.zeros(n, dtype=np.uint32),
        report_fee_counts=np.array([row[8] for row in fills], dtype=np.int64))
    for name, width in (("report_ids", 6), ("report_keys", 2), ("report_codes", 2), ("report_quantities", 5)):
        setattr(order, name + "_valid", np.ones((n, width), dtype=bool))
    order.report_sides_valid = np.ones(n, dtype=bool)
    order.report_fill_price_valid = np.ones(n, dtype=bool)
    cash, lots, basis, realized, _fees = states[-1]
    touched = (0, 1) if traded else ()
    terminal_valid = bool(columns["valid"][-1])
    native = NS(order_execution=order, nav=columns["nav"][-1] if terminal_valid else None, valuation_issues=issues[-1],
        carry_pending_events=0, carry_rejected=0, carry_shortfalls=0,
        balance_keys=np.array([[0, 0]], dtype=np.int64), balance_counts=np.array([[cash, 0, 0, 0, 0, 0, 0]], dtype=np.int64),
        position_keys=np.array([(0, s) for s in touched], dtype=np.int64).reshape(-1, 2),
        position_lots=np.array([lots[s] for s in touched], dtype=np.int64),
        position_basis=np.array([basis[s] for s in touched], dtype=float),
        position_realized_counts=np.array([realized[s] for s in touched], dtype=np.int64),
        account_ids=np.array([0], dtype=np.uint32), account_nav=np.array([columns["nav"][-1] if terminal_valid else 0.]),
        account_nav_valid=np.array([terminal_valid]), product_risk_as_of=None, product_risk_event_id=None, product_risk_base_nav=None,
        product_status=tuple(f"instrument{e.profile.instrument}:LinearFuture;expiry={e.profile.expires_at};halted=false"
                             for e in request.product_bundle.events),
        product_trace_metadata=np.array([(e.event_id, -1, e.profile.instrument, 0, 0, 0, 0, 0, 0, 0)
                                         for e in request.product_bundle.events], dtype=np.int64),
        product_trace_basis=np.zeros((2, 2)), product_profile_strike=np.zeros(2),
        product_profile_metadata=np.array([(p.instrument, 0, 0, 0, p.last_trade, p.fixing_start, p.fixing_end,
                                            p.expires_at, p.earliest_payment)
                                           for p in (e.profile for e in request.product_bundle.events)], dtype=np.int64),
        product_basis_keys=np.array([(0, s) for s in touched], dtype=np.uint32).reshape(-1, 2),
        product_trade_basis=np.array([basis[s] for s in touched], dtype=float))
    for name in ("capital_flows", "transfer_claims", "product_pending_claims", "product_risk_metadata", "product_scenario_ids"):
        setattr(native, name, np.empty(0, dtype=np.int64))
    for name in ("product_risk_values", "product_scenario_values"):
        setattr(native, name, np.empty(0))
    for name in ("product_risk_valid", "product_scenario_valid"):
        setattr(native, name, np.empty(0, dtype=bool))
    native.carry_trace = np.array([(e.event_id, e.economic_at, e.available_at, -1,
                                   0 if e.kind == "definition" else -1, 0, 0, 0, 1)
                                  for e in (*request.product_bundle.events, *request.carry_bundle.events)], dtype=np.int64)
    native.posting_metadata = np.array([(i + 1, row[0], row[6], row[6], 0, 0, 0)
                                       for i, row in enumerate(fills)], dtype=np.int64).reshape(-1, 7)
    native.posting_counts = np.array([(states[i][0], states[i + 1][0]) for i in range(n)], dtype=np.int64).reshape(-1, 2)
    native.position_posting_keys = np.array([(i + 1, row[0], row[6], row[6], 0, row[2])
                                            for i, row in enumerate(fills)], dtype=np.int64).reshape(-1, 6)
    native.position_posting_lots = np.array([(states[i][1][row[2]], states[i + 1][1][row[2]])
                                            for i, row in enumerate(fills)], dtype=np.int64).reshape(-1, 2)
    native.position_posting_basis = np.array([(states[i][2][row[2]], states[i + 1][2][row[2]])
                                             for i, row in enumerate(fills)], dtype=float).reshape(-1, 2)
    return NS(native=native, observation_history=NS(buffers=columns,
              header=dict(schema_version=1, complete=True, issues=tuple(issues)))), request


def test_literal_partial_calendar_cash_basis_fees_and_each_nav():
    result, request = witness()
    answer = audit(result, request)
    assert answer["terminal_position_lots"] == [750, -750]
    assert answer["position_basis"] == {"0": "100", "1": "110"}
    assert answer["position_realized_counts"] == {"0": 500_000_000, "1": -375_000_000}
    assert answer["terminal_cash_economic_count"] == 2_000_114_150_000
    assert answer["fees_quote_count"] == 10_850_000
    assert answer["terminal_nav"] == pytest.approx(20_004.8915, abs=1e-8)
    assert answer["valid_observations"] + answer["invalid_observations"] == answer["observations_checked"]
    assert answer["invalid_observations"] == 2
    assert answer["original_sources_checked"] == 9 and answer["original_fills"] == 4
    assert answer["reasons"] == {"StaleMark(InstrumentId(0))": 1, "StaleMark(InstrumentId(1))": 2}
    assert json.loads(json.dumps(answer, allow_nan=False)) == answer


def test_flat_positions_have_absent_upl_not_invalid_nav():
    result, request = witness(full_exit=True)
    answer = audit(result, request)
    assert answer["terminal_position_lots"] == [0, 0]
    assert answer["position_basis"] == {"0": "0", "1": "0"}
    assert answer["terminal_nav"] == pytest.approx(20_004.818, abs=1e-8)


def test_no_trades_does_not_invent_positions_or_require_fresh_unused_marks():
    result, request = witness(traded=False)
    answer = audit(result, request)
    assert answer["terminal_position_lots"] == [0, 0] and answer["original_fills"] == 0
    assert answer["terminal_nav"] == 20_000 and answer["invalid_observations"] == 0


def test_invalid_terminal_nav_stays_null_with_exact_counts_and_false_mask():
    result, request = witness(stale_terminal=True)
    answer = audit(result, request)
    assert answer["terminal_nav"] is None and answer["terminal_position_lots"] == [750, -750]
    assert answer["terminal_cash_economic_count"] == 2_000_114_150_000
    json.dumps(answer, allow_nan=False)
    result.native.account_nav_valid[0] = True
    with pytest.raises(AssertionError, match="validity"):
        audit(result, request)


@pytest.mark.parametrize("field,index", [
    ("report_ids_valid", (0, 2)), ("report_keys_valid", (0, 1)),
    ("report_codes_valid", (0, 1)), ("report_quantities_valid", (0, 0)),
    ("report_sides_valid", 0), ("report_fill_price_valid", 0),
])
def test_all_actual_report_masks_fail_closed(field, index):
    result, request = witness()
    getattr(result.native.order_execution, field)[index] = False
    with pytest.raises((AssertionError, ValueError)):
        audit(result, request)


@pytest.mark.parametrize("field,index,delta", [
    ("report_fee_counts", 0, 1), ("report_fee_report_ids", 0, 100),
    ("report_fee_currencies", 0, 1), ("report_fill_price_ticks", 0, 1),
    ("report_ids", (0, 2), 4), ("report_ids", (1, 3), 1),
])
def test_fee_and_task_lineage_cannot_be_matched_by_amount_alone(field, index, delta):
    result, request = witness()
    getattr(result.native.order_execution, field)[index] += delta
    with pytest.raises((AssertionError, ValueError)):
        audit(result, request)


def test_capacity_shared_by_liquidity_identity_not_reset_per_fill():
    result, request = witness()
    quotes = list(request.order_bundle.opportunities)
    quotes[0] = replace(quotes[0], lots=999)
    request = replace(request, order_bundle=replace(request.order_bundle, opportunities=tuple(quotes)))
    with pytest.raises(AssertionError, match="capacity"):
        audit(result, request)


def test_two_details_cannot_each_reconsume_one_finite_opportunity():
    result, request = witness()
    order = result.native.order_execution
    # A second original primary detail has a fresh report ID, same order/source.
    for name, array in tuple(vars(order).items()):
        if name.startswith("report_") and isinstance(array, np.ndarray) and not name.startswith("report_fee_"):
            setattr(order, name, np.concatenate((array[:1], array[:1], array[1:]), axis=0))
    order.report_ids[1, 0] = order.report_ids[1, 5] = 5
    order.report_quantities[1] = (2000, 2000, 0, 0, 2000)
    order.report_fee_report_ids = np.append(order.report_fee_report_ids, np.uint64(5))
    order.report_fee_currencies = np.append(order.report_fee_currencies, np.uint32(0))
    order.report_fee_counts = np.append(order.report_fee_counts, np.int64(4_000_000))
    order.original_fill_count = 5
    quotes = list(request.order_bundle.opportunities)
    quotes[0] = replace(quotes[0], lots=1999)
    request = replace(request, order_bundle=replace(request.order_bundle, opportunities=tuple(quotes)))
    with pytest.raises(AssertionError, match="capacity"):
        audit(result, request)


def test_quote_exchange_availability_does_not_wait_for_client_receipt():
    result, request = witness()
    quotes = list(request.order_bundle.opportunities)
    quote = quotes[0]
    quotes[0] = replace(quote, received_at=quote.available_at + 10 * MS)
    request = replace(request, order_bundle=replace(request.order_bundle, opportunities=tuple(quotes)))
    history = result.observation_history.buffers
    index = np.flatnonzero(history["identities"][:, 0] == quote.event_id)[0]
    history["clocks"][index, 3] = quotes[0].received_at
    assert audit(result, request)["original_fills"] == 4


@pytest.mark.parametrize("target", ["wallet", "basis", "nav", "mark", "source", "posting", "product", "position_posting"])
def test_independent_intermediate_economics_and_full_sidecar_are_required(target):
    result, request = witness()
    b, native = result.observation_history.buffers, result.native
    if target == "wallet":
        b["wallet_counts"][5, 0] += 1
    elif target == "basis":
        b["position_basis"][0] += .01
    elif target == "nav":
        b["nav"][5] += 1
    elif target == "mark":
        b["price_values"][1] += 1
    elif target == "source":
        b["identities"][1, 1] += 1
    elif target == "posting":
        native.posting_counts[0, 0] -= 1
    elif target == "product":
        native.product_profile_metadata[0, 7] += 1
    else:
        native.position_posting_basis[0, 1] += 1
    with pytest.raises((AssertionError, ValueError)):
        audit(result, request)


def test_invalid_nav_must_retain_nan_and_exact_native_reason():
    for mutation in ("zero", "reason", "valid", "position"):
        result, request = witness()
        b = result.observation_history.buffers
        index = np.flatnonzero(~b["valid"])[0]
        if mutation == "zero":
            b["nav"][index] = 0
        elif mutation == "valid":
            b["valid"][index] = True
        elif mutation == "position":
            b["position_valid"][b["position_offsets"][index]] = True
        else:
            rows = list(result.observation_history.header["issues"])
            rows[index] = ()
            result.observation_history.header["issues"] = tuple(rows)
        with pytest.raises((AssertionError, ValueError)):
            audit(result, request)


@pytest.mark.parametrize("change", ["flow_kind", "duplicate", "unknown_source", "clock", "closing", "grid", "complete"])
def test_history_clock_identity_horizon_and_completeness_fail_closed(change):
    result, request = witness()
    b = result.observation_history.buffers
    if change == "flow_kind":
        b["kinds"][1] = 2  # kind 2 is pre-flow, never product definition.
    elif change == "duplicate":
        b["identities"][2] = b["identities"][1]
    elif change == "unknown_source":
        b["identities"][1, 0] = 1234
    elif change == "clock":
        b["clocks"][1, 1] -= 1
    elif change == "closing":
        b["clocks"][-1, 0] -= 1
    elif change == "grid":
        b["clocks"][b["kinds"] == 4, 0] -= 1
    else:
        result.observation_history.header["complete"] = False
    with pytest.raises((AssertionError, ValueError)):
        audit(result, request)


@pytest.mark.parametrize("change", ["expiry", "multiplier", "funding", "credit", "correction", "terminal_pnl"])
def test_unsupported_finance_or_unreconciled_final_counts_are_not_pass(change):
    result, request = witness()
    if change == "expiry":
        events = list(request.product_bundle.events)
        events[0] = replace(events[0], kind="expiry")
        request = replace(request, product_bundle=replace(request.product_bundle, events=tuple(events)))
    elif change == "multiplier":
        request = replace(request, instruments=(replace(request.instruments[0], multiplier="10"), request.instruments[1]))
    elif change == "funding":
        events = list(request.carry_bundle.events)
        events[0] = replace(events[0], kind="funding_payment")
        request = replace(request, carry_bundle=replace(request.carry_bundle, events=tuple(events)))
    elif change == "credit":
        request = replace(request, currencies=(replace(request.currencies[0], principal_limit=1),))
    elif change == "correction":
        result.native.order_execution.report_codes[0, 0] = 4
    else:
        result.native.position_realized_counts[0] += 1
    with pytest.raises((AssertionError, UnsupportedCalendarPath)):
        audit(result, request)


def test_audit_never_mutates_supplied_buffers_or_header():
    result, request = witness()
    before = deepcopy(result)
    audit(result, request)
    for name, value in result.observation_history.buffers.items():
        np.testing.assert_array_equal(value, before.observation_history.buffers[name])
    assert result.observation_history.header == before.observation_history.header
