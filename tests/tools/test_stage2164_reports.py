"""Literal report/package/posting columns only; MAIN owns test execution."""
from dataclasses import replace
from types import SimpleNamespace as NS

import numpy as np
import pytest

from tools.q121_runtime.spot164_math import fill_flows
from tools.q121_runtime.stage2164_pair import ENTRY, EXIT, MS, make_pair_pilot
from tools.q121_runtime.stage2164_reports import bindings, prefixes, reports, source_commands
from tools.q121_runtime.stage2164_venue import (
    ENTRY as VENUE_ENTRY, EXIT as VENUE_EXIT, Q, make_venue_pilot,
)
from test_stage2164_pair import trending
from test_stage2164_venue import sources


def literal_order(ids, keys, times, sides, lots, ticks, fees=(), *, codes=None):
    n = len(ids)
    codes = [(3, 1)] * n if codes is None else codes
    return NS(reports_available=True, correction_count=0,
        original_fill_count=sum(code == 3 for code, _role in codes),
        report_codes=np.asarray(codes, dtype=np.int64).reshape(-1, 2),
        report_ids=np.asarray(ids, dtype=np.int64).reshape(-1, 6),
        report_keys=np.asarray(keys, dtype=np.int64).reshape(-1, 2),
        report_times=np.asarray(times, dtype=np.int64).reshape(-1, 3),
        report_sides=np.asarray(sides, dtype=np.int64),
        report_fill_delta_lots=np.asarray(lots, dtype=np.int64),
        report_fill_price_ticks=np.asarray(ticks, dtype=np.int64),
        report_fee_report_ids=np.asarray([row[0] for row in fees], dtype=np.int64),
        report_fee_currencies=np.asarray([row[1] for row in fees], dtype=np.int64),
        report_fee_counts=np.asarray([row[2] for row in fees], dtype=np.int64),
        report_ids_valid=np.ones((n, 6), dtype=bool),
        report_keys_valid=np.ones((n, 2), dtype=bool),
        report_codes_valid=np.ones((n, 2), dtype=bool),
        report_sides_valid=np.ones(n, dtype=bool),
        report_fill_price_valid=np.ones(n, dtype=bool))


def pair_witness():
    request = make_pair_pilot(trending()).request
    order = literal_order(
        [(1, 2816, 11, 2816, 1, 0), (2, 512, 2, 512, 1, 0),
         (3, 3072, 12, 3072, 1, 0), (4, 256000000, 1000000, 256000000, 1, 0)],
        [(1, 0), (0, 0), (1, 0), (0, 0)],
        [(ENTRY,) * 3, (ENTRY + MS,) * 3, (EXIT,) * 3, (EXIT + MS,) * 3],
        [1, -1, -1, 1], [1000, 100, 500, 100], [4500000, 300000, 4500000, 300000],
        [(1, 0, 1800000), (2, 0, 1200000), (3, 0, 900000), (4, 0, 1200000)])
    order.packages = NS(schema_version=1, audit_available=True,
        leg_ids=np.asarray([(1, 1), (1, 2), (1, 3), (2, 11), (2, 12)], dtype=np.int64),
        leg_values=np.asarray([
            (30300000, 0, 0, 0, 0, 0, 1, 0),
            (3030, 100, 100, 0, 0, 2930, 1, 30300000),
            (60606060, 0, 0, 0, 0, 0, 1, 0),
            (100000000000, 4500000000, 1000, 0, 0, 95500000000, 1, 0),
            (1000, 500, 500, 0, 0, 500, 1, 100000)], dtype=np.int64),
        trace_ids=np.asarray([(1, 1, 0), (1, 1, 0)], dtype=np.int64),
        trace_valid=np.asarray([(True, True, False)] * 2, dtype=bool),
        trace_values=np.asarray([(ENTRY, 30300000), (ENTRY, 0)], dtype=np.int64),
        trace_kinds=("FINANCIAL_EFFECTIVE", "FINANCIAL_FEEDBACK"))
    native = NS(order_execution=order,
        carry_trace=np.asarray([(144115188075855880, ENTRY, ENTRY, 0, 1, 0, 30300000, 30300000, 0)], dtype=np.int64),
        posting_metadata=np.asarray([(6917529027641081984, 6917529027641081984, ENTRY, ENTRY, 0, 1, 0),
                                     (6917529027641081984, 6917529027641081984, ENTRY, ENTRY, 0, 1, 3)], dtype=np.int64),
        posting_counts=np.asarray([(0, 30300000), (0, 30300000)], dtype=np.int64))
    return native, request


def venue_witness():
    market, daily = sources()
    request = make_venue_pilot(market, daily).request
    order = literal_order(
        [(1, 256, 1, 256, 1, 0), (2, 768, 3, 768, 1, 0),
         (3, 256000000, 1000000, 256000000, 1, 0), (4, 256000256, 1000001, 256000256, 1, 0)],
        [(0, 0), (1, 1), (0, 0), (1, 1)],
        [(VENUE_ENTRY + 2 * MS,) * 3] * 2 + [(VENUE_EXIT + 2 * MS,) * 3] * 2,
        [1, -1, -1, 1], [7, 3, 7, 3], [300000, 301000, 300000, 301000],
        [(1, 0, 84000), (2, 0, 36120), (3, 0, 84000), (4, 0, 36120)])
    return NS(order_execution=order), request


def test_pair_actual_reports_keep_base_loan_and_real_fill_resources_separate():
    native, request = pair_witness()
    currencies, fills, checks = reports(native, request, "stat_arb_pair")
    assert tuple(c.code for c in currencies) == ("USDT", "ETH", "BTC")
    assert [(f.account, f.task, f.fill.lots) for f in fills] == [(0, 11, 1000), (0, 2, 100), (0, 12, 500), (0, 1000000, 100)]
    assert fills[0].economic == fills[0].available == fills[0].received == ENTRY
    assert fills[0].flows == fill_flows(fills[0].fill)
    assert {f.currency.code: f.count for f in fills[0].flows} == {"USDT": -4501800000, "BTC": 100000}
    assert checks == [dict(package=1, node=2, account=0, currency="ETH",
        actual_predecessor_net_count=30300000, allocated_ceiling_count=30300000,
        native_allocated_count=30300000, actual_consumer_debit_count=1000000, retained_count=29300000),
        dict(package=2, node=12, account=0, currency="BTC", actual_predecessor_net_count=100000,
        allocated_ceiling_count=100000, native_allocated_count=100000,
        actual_consumer_debit_count=50000, retained_count=50000)]


def test_pair_final_fill_can_precede_client_quote_receipt_without_rewriting_clocks():
    native, request = pair_witness()
    quotes = request.order_bundle.opportunities
    quote, = (o for o in quotes if o.liquidity_id == 20_002)
    times = native.order_execution.report_times.copy()
    assert (quote.economic_at, quote.available_at, quote.received_at) == (EXIT, EXIT, EXIT + 2 * MS)
    assert tuple(times[-1]) == (EXIT + MS,) * 3
    _currencies, fills, _checks = reports(native, request, "stat_arb_pair")
    final = fills[-1]
    assert final.task == 1000000 and final.fill.lots == 100
    assert final.economic == final.available == final.received == EXIT + MS
    assert source_commands(request, "stat_arb_pair")[final.task].starts_at == final.economic
    assert quote.available_at <= final.economic < quote.received_at
    assert request.order_bundle.opportunities is quotes
    assert (quote.economic_at, quote.available_at, quote.received_at) == (EXIT, EXIT, EXIT + 2 * MS)
    np.testing.assert_array_equal(native.order_execution.report_times, times)


@pytest.mark.parametrize("fault,message", [
    ("future_exchange_availability", "unique registered finite opportunity"),
    ("stale", "unique registered finite opportunity"),
    ("missing_identity", "unique registered finite opportunity"),
    ("duplicate_identity", "unique registered finite opportunity"),
    ("capacity", "shared opportunity capacity"),
])
def test_pair_final_fill_still_requires_one_available_fresh_finite_opportunity(fault, message):
    native, request = pair_witness()
    bundle = request.order_bundle
    quote = bundle.opportunities[-1]
    assert quote.liquidity_id == 20_002
    if fault == "future_exchange_availability":
        quotes = (*bundle.opportunities[:-1], replace(quote, available_at=EXIT + MS + 1))
    elif fault == "stale":
        quotes = (*bundle.opportunities[:-1], replace(quote, maximum_age_ns=MS - 1))
    elif fault == "missing_identity":
        quotes = bundle.opportunities[:-1]
    elif fault == "duplicate_identity":
        quotes = (*bundle.opportunities, quote)
    else:
        quotes = (*bundle.opportunities[:-1], replace(quote, lots=99))
    request = replace(request, order_bundle=replace(bundle, opportunities=quotes))
    with pytest.raises(AssertionError, match=message):
        reports(native, request, "stat_arb_pair")


def test_venue_real_accounts_and_prefixes_do_not_pool_cash_or_require_entry_resources():
    native, request = venue_witness()
    currencies, fills, checks = reports(native, request, "cross_exchange")
    assert checks == []
    assert tuple(c.code for c in currencies) == ("USDT", "ETH")
    assert [row.account for row in fills] == [0, 1, 0, 1]
    opening = {(a, c): b[0] for a, c, b in request.opening_balances}
    states, fees = prefixes(fills, currencies, opening)
    assert states[1][0, 1] == Q + 70000 and states[1][1, 1] == Q
    assert states[2][1, 1] == Q - 30000
    assert states[-1] == {(0, 0): 7000 * Q - 168000, (0, 1): Q,
                          (1, 0): 7000 * Q - 72240, (1, 1): Q}
    assert fees == {(0, 0): 168000, (1, 0): 72240}
    assert states[0] == opening


def test_only_registered_once_callback_ids_are_permission_bounds_not_fills():
    _native, request = pair_witness()
    commands = source_commands(request, "stat_arb_pair")
    assert set(commands) == {2, 11, 12, 1000000}
    assert commands[1000000].callback and commands[1000000].order_span == commands[1000000].command_span == 0
    assert commands[1000000].command.symbol == 0 and commands[1000000].command.side == 1
    assert commands[1000000].command.demand_count == make_pair_pilot(trending()).policy_setup.maximum_buyback_lots
    _native, request = venue_witness()
    commands = source_commands(request, "cross_exchange")
    assert set(commands) == {1, 3, 1000000, 1000001}
    assert [(commands[i].command.account, commands[i].command.symbol, commands[i].command.side)
            for i in (1000000, 1000001)] == [(0, 0, -1), (1, 1, 1)]


@pytest.mark.parametrize("kind", [0, 1, 2, 5, 6, 7, 8, 9, 10])
def test_nonfills_and_rejects_never_create_requested_activity(kind):
    _native, request = venue_witness()
    order = literal_order([(1, 256, 1, 256, 1, 0)], [(0, 0)], [(VENUE_ENTRY + 2 * MS,) * 3],
                          [1], [0], [0], codes=[(kind, 0)])
    order.report_codes_valid[0, 1] = False
    order.report_fill_price_valid[0] = False
    currencies, fills, checks = reports(NS(order_execution=order), request, "cross_exchange")
    assert len(currencies) == 2 and fills == () and checks == []


@pytest.mark.parametrize("kind", [2, 5, 4, 11])
def test_nonfill_deltas_corrections_and_unknown_kinds_reject(kind):
    native, request = venue_witness()
    native.order_execution.report_codes[0, 0] = kind
    with pytest.raises(AssertionError):
        reports(native, request, "cross_exchange")


@pytest.mark.parametrize("field,index,value", [
    ("report_ids_valid", (0, 0), False), ("report_ids_valid", (0, 3), False),
    ("report_ids_valid", (0, 4), False), ("report_keys_valid", (0, 1), False),
    ("report_codes_valid", (0, 0), False), ("report_codes_valid", (0, 1), False),
    ("report_sides_valid", 0, False), ("report_fill_price_valid", 0, False),
    ("report_keys", (0, 1), 1), ("report_keys", (1, 0), 0), ("report_keys", (0, 0), 99),
    ("report_ids", (0, 0), 0), ("report_ids", (0, 0), 2), ("report_ids", (0, 2), 999999),
    ("report_ids", (0, 4), 2), ("report_sides", 0, -1), ("report_fill_delta_lots", 0, 0),
    ("report_fill_price_ticks", 0, 1), ("report_fee_counts", 0, 84001),
    ("report_fee_currencies", 0, 1), ("report_fee_report_ids", 0, 99),
    ("report_codes", (0, 1), 2), ("report_times", (0, 0), VENUE_ENTRY),
    ("report_times", (0, 2), VENUE_EXIT + 10 * MS),
])
def test_actual_report_masks_bindings_clocks_ids_and_fees_are_not_guessed(field, index, value):
    native, request = venue_witness()
    getattr(native.order_execution, field)[index] = value
    with pytest.raises((AssertionError, ValueError)):
        reports(native, request, "cross_exchange")


@pytest.mark.parametrize("field,offset", [("report_ids", 1), ("report_ids", 3)])
def test_callback_order_and_command_ids_do_not_get_package_retry_ranges(field, offset):
    native, request = venue_witness()
    getattr(native.order_execution, field)[2, offset] += 1
    with pytest.raises(AssertionError, match="reserved source range"):
        reports(native, request, "cross_exchange")


def test_maker_is_zero_taker_is_one_and_both_must_match_the_opportunity():
    native, request = venue_witness()
    native.order_execution.report_codes[0, 1] = 0
    with pytest.raises(AssertionError, match="unique registered"):
        reports(native, request, "cross_exchange")
    quotes = tuple(replace(o, role="maker") if o.symbol == 0 and o.side == 1 else o
                   for o in request.order_bundle.opportunities)
    request = replace(request, order_bundle=replace(request.order_bundle, opportunities=quotes))
    assert len(reports(native, request, "cross_exchange")[1]) == 4


def test_opportunity_budget_is_consumed_across_reports_not_reset_per_fill():
    _native, request = venue_witness()
    order = literal_order([(1, 256, 1, 256, 1, 0), (2, 256, 1, 256, 1, 0)], [(0, 0)] * 2,
        [(VENUE_ENTRY + 2 * MS,) * 3] * 2, [1, 1], [7, 7], [300000, 300000],
        [(1, 0, 84000), (2, 0, 84000)])
    quotes = tuple(replace(o, lots=10) if o.symbol == 0 and o.side == 1 else o
                   for o in request.order_bundle.opportunities)
    request = replace(request, order_bundle=replace(request.order_bundle, opportunities=quotes))
    with pytest.raises(AssertionError, match="shared opportunity capacity"):
        reports(NS(order_execution=order), request, "cross_exchange")


def test_cumulative_callback_lots_are_not_reset_for_multiple_actual_fills():
    _native, request = venue_witness()
    order = literal_order([(1, 256, 1, 256, 1, 0), (2, 256000000, 1000000, 256000000, 1, 0),
        (3, 256000000, 1000000, 256000000, 1, 0)], [(0, 0)] * 3,
        [(VENUE_ENTRY + 2 * MS,) * 3] + [(VENUE_EXIT + 2 * MS,) * 3] * 2,
        [1, -1, -1], [100, 60, 60], [300000] * 3,
        [(1, 0, 1200000), (2, 0, 720000), (3, 0, 720000)])
    quotes = tuple(replace(o, lots=200) if o.symbol == 0 and o.side == -1 else o
                   for o in request.order_bundle.opportunities)
    request = replace(request, order_bundle=replace(request.order_bundle, opportunities=quotes))
    with pytest.raises(AssertionError, match="cumulative source/callback lots"):
        reports(NS(order_execution=order), request, "cross_exchange")


def test_exit_quote_does_not_fabricate_entry_inventory_for_a_callback_fill():
    native, request = venue_witness()
    native.order_execution.report_codes[0, 0] = 2
    native.order_execution.report_fill_delta_lots[0] = 0
    native.order_execution.original_fill_count = 3
    for name in ("report_fee_report_ids", "report_fee_currencies", "report_fee_counts"):
        setattr(native.order_execution, name, getattr(native.order_execution, name)[1:])
    with pytest.raises(AssertionError, match="received actual local entry"):
        reports(native, request, "cross_exchange")


def test_callback_still_cannot_use_entry_feedback_received_after_its_decision():
    native, request = venue_witness()
    native.order_execution.report_times[:2, 2] = VENUE_EXIT + 2 * MS
    with pytest.raises(AssertionError, match="received actual local entry"):
        reports(native, request, "cross_exchange")


def test_other_wallet_cash_cannot_fund_a_local_buy():
    native, request = venue_witness()
    balances = tuple((a, c, (0, 0, 0, 0, 0, 0, 0)) if (a, c) == (0, 0) else (a, c, b)
                     for a, c, b in request.opening_balances)
    request = replace(request, opening_balances=balances)
    with pytest.raises(ValueError, match="unfunded debit in USDT"):
        reports(native, request, "cross_exchange")


@pytest.mark.parametrize("fault", ["allocation", "fill_lots", "borrow_amount", "posting", "account", "currency", "clock"])
def test_pair_resource_uses_actual_native_borrow_and_real_predecessor_net(fault):
    native, request = pair_witness()
    if fault == "allocation":
        native.order_execution.packages.leg_values[1, 7] += 1
    elif fault == "fill_lots":
        native.order_execution.packages.leg_values[4, 2] += 1
    elif fault == "borrow_amount":
        native.carry_trace[0, 6] -= 1
    elif fault == "posting":
        native.posting_counts[0, 1] -= 1
    elif fault == "account":
        native.posting_metadata[0, 4] = 1
    elif fault == "currency":
        native.carry_trace[0, 4] = 0
    else:
        native.order_execution.packages.trace_values[0, 0] = ENTRY + 2 * MS
    with pytest.raises(AssertionError):
        reports(native, request, "stat_arb_pair")


def test_pair_cannot_substitute_requested_principal_for_missing_actual_draw():
    native, request = pair_witness()
    native.carry_trace = np.empty((0, 9), dtype=np.int64)
    with pytest.raises(AssertionError, match="ancestor ceiling"):
        reports(native, request, "stat_arb_pair")


def test_actual_borrow_postings_use_operation_not_carry_event_namespace():
    native,request=pair_witness()
    assert int(native.carry_trace[0,0]) != int(native.posting_metadata[0,1])
    assert len(reports(native,request,'stat_arb_pair')[1])==4


@pytest.mark.parametrize('fault', ['carry_id_join','wrong_operation','wrong_source','wrong_clock',
    'wrong_currency','wrong_account','missing_principal','wrong_principal','wrong_available'])
def test_borrow_lineage_and_money_must_match_without_amount_based_identity_search(fault):
    native,request=pair_witness()
    if fault=='carry_id_join':native.posting_metadata[:,1]=native.carry_trace[0,0]
    elif fault=='wrong_operation':native.posting_metadata[:,0]+=1
    elif fault=='wrong_source':native.posting_metadata[:,1]+=1
    elif fault=='wrong_clock':native.posting_metadata[:,3]+=1
    elif fault=='wrong_currency':native.posting_metadata[:,5]=2
    elif fault=='wrong_account':native.posting_metadata[:,4]=1
    elif fault=='missing_principal':
        native.posting_metadata=native.posting_metadata[:1];native.posting_counts=native.posting_counts[:1]
    elif fault=='wrong_principal':native.posting_counts[1,1]-=1
    else:native.posting_counts[0,1]-=1
    with pytest.raises(AssertionError,match='borrow'):
        reports(native,request,'stat_arb_pair')


def test_pair_resource_consumer_cannot_spend_unreceived_source_output():
    native, request = pair_witness()
    native.order_execution.report_times[0, 1:] = EXIT + MS
    with pytest.raises(AssertionError, match="out-of-order|unavailable predecessor"):
        reports(native, request, "stat_arb_pair")


def test_pair_resource_still_requires_received_predecessor_output_with_ordered_clocks():
    native, request = pair_witness()
    native.order_execution.report_times[:3, 2] = EXIT + 1
    with pytest.raises(AssertionError, match="consumer spent unavailable predecessor output"):
        reports(native, request, "stat_arb_pair")


def test_fee_rules_round_separately_before_currency_aggregation():
    native, request = pair_witness()
    bundle = request.order_bundle
    long_binding = bundle.instruments[1]
    half = replace(long_binding.taker_fees[0], rate="0.5")
    long_binding = replace(long_binding, maker_fees=(half, half), taker_fees=(half, half))
    quote = replace(bundle.opportunities[0], price_ticks=1)
    request = replace(request, order_bundle=replace(bundle, instruments=(bundle.instruments[0], long_binding),
        opportunities=(quote, *bundle.opportunities[1:])))
    native.order_execution = literal_order([(1, 2816, 11, 2816, 1, 0)], [(1, 0)], [(ENTRY,) * 3],
        [1], [1], [1], [(1, 0, 0), (1, 0, 0)])
    # One BTC lot at one tick is one quote count: each 0.5 fee rounds to zero.
    native.order_execution.packages = NS(schema_version=1, audit_available=True,
        leg_ids=np.asarray([(1, 1), (1, 2), (2, 11), (2, 12)], dtype=np.int64),
        leg_values=np.asarray([(0,) * 8, (0,) * 8, (1, 1, 1, 0, 0, 0, 1, 0), (0,) * 8], dtype=np.int64),
        trace_ids=np.empty((0, 3), dtype=np.int64), trace_valid=np.empty((0, 3), dtype=bool),
        trace_values=np.empty((0, 2), dtype=np.int64), trace_kinds=())
    currencies, fills, checks = reports(native, request, "stat_arb_pair")
    assert {f.currency.code: f.count for f in fills[0].flows} == {"USDT": -1, "BTC": 100}
    assert checks[1]["allocated_ceiling_count"] == 100
    native.order_execution.report_fee_counts[0] = 1
    with pytest.raises(AssertionError, match="per-rule/per-fill"):
        reports(native, request, "stat_arb_pair")


def test_repeated_fee_currency_rows_reconcile_each_native_rule_not_only_the_total():
    native, request = pair_witness()
    bundle = request.order_bundle
    binding = bundle.instruments[1]
    fee = replace(binding.taker_fees[0], rate="0.0002")
    binding = replace(binding, maker_fees=(fee, fee), taker_fees=(fee, fee))
    request = replace(request, order_bundle=replace(bundle, instruments=(bundle.instruments[0], binding)))
    order = native.order_execution
    order.report_fee_report_ids = np.asarray([1, 1, 2, 3, 3, 4], dtype=np.int64)
    order.report_fee_currencies = np.zeros(6, dtype=np.int64)
    order.report_fee_counts = np.asarray([900000, 900000, 1200000, 450000, 450000, 1200000], dtype=np.int64)
    assert len(reports(native, request, "stat_arb_pair")[1]) == 4
    order.report_fee_counts[0] += 1
    order.report_fee_counts[1] -= 1
    with pytest.raises(AssertionError, match="per-rule/per-fill"):
        reports(native, request, "stat_arb_pair")


@pytest.mark.parametrize("fault", ["length", "correction", "original_count", "retention", "fee_orphan", "role_mask"])
def test_incomplete_or_unreconciled_reports_fail_closed(fault):
    native, request = venue_witness()
    order = native.order_execution
    if fault == "length":
        order.report_times = order.report_times[:-1]
    elif fault == "correction":
        order.correction_count = 1
    elif fault == "original_count":
        order.original_fill_count = 5
    elif fault == "retention":
        order.reports_available = False
    elif fault == "fee_orphan":
        order.report_fee_report_ids[0] = 50
    else:
        order.report_codes_valid[0, 1] = False
    with pytest.raises((AssertionError, ValueError)):
        reports(native, request, "cross_exchange")


def test_no_stage1_fallback_or_cross_wallet_symbol_binding():
    _native, request = venue_witness()
    with pytest.raises(ValueError, match="Stage 2"):
        bindings(request, "triangular")
    with pytest.raises(AssertionError, match="roster"):
        bindings(request, "stat_arb_pair")
