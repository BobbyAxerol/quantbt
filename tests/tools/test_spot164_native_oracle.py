"""Hand-encoded reports/snapshots, no native import or financial execution."""
from copy import deepcopy
from dataclasses import replace
from types import SimpleNamespace as NS

import numpy as np
import pytest

from quantbt.core.financial_observations import FinancialObservationPlan
from quantbt.core.carry import CarryBundle
from tools.q121_runtime.spot164_facts import START, ENTRY, MS
from tools.q121_runtime.spot164_native_oracle import audit
from tools.q121_runtime.spot164_policy import make_pilot
from tools.q121_runtime.spot164_reports import ActualFill, bindings, reports, resources
from tools.q121_runtime.spot164_math import SpotFill
from test_spot164_facts import market


def witness():
    pilot = make_pilot(market(), "triangular")
    request = replace(pilot.request, as_of=ENTRY+2*MS, carry_bundle=CarryBundle(()),
        observation_plan=FinancialObservationPlan(opening_at=START, grid_times=(ENTRY+MS,), maximum_snapshots=100))
    # Actual 0.001 BTC at 45,000: gross45, fee0.018, cash19,954.982,
    # BTC0.001, NAV19,999.982. Reservation is a literal separate bucket fact.
    rows = ((START, 0, 0, 2_000_000_000_000, 0, 0, 20_000.),
            (ENTRY-1, 1, 100, 1_995_498_200_000, 4_501_800_000, 0, 20_000.),
            (ENTRY, 1, 101, 1_995_498_200_000, 0, 100_000, 19_999.982),
            (ENTRY+MS, 4, 0, 1_995_498_200_000, 0, 100_000, 19_999.982),
            (ENTRY+2*MS, 5, 0, 1_995_498_200_000, 0, 100_000, 19_999.982))
    b = {n: [] for n in ("clocks", "identities", "kinds", "nav", "valid", "flow_counts",
        "account_ids", "account_nav", "account_valid", "wallet_keys", "wallet_counts",
        "position_keys", "position_lots", "position_basis", "position_value", "position_valid",
        "price_keys", "price_clocks", "price_revisions", "price_values")}
    for group in ("account", "wallet", "position", "price"):
        b[group+"_offsets"] = [0]
    prior = {(0, c): [2_000_000_000_000 if c == 0 else 0, 0, 0, 0, 0, 0, 0] for c in range(3)}
    posts, values = [], []
    for i, (at, kind, ident, cash, reserved, btc, nav) in enumerate(rows):
        b["clocks"].append((at,)*4)
        b["identities"].append((ident, 20, ident) if kind == 1 else (0, 0, 0))
        for name, value in (("kinds", kind), ("nav", nav), ("valid", True), ("flow_counts", 0),
                            ("account_ids", 0), ("account_nav", nav), ("account_valid", True)):
            b[name].append(value)
        wallets = {(0, 0): [cash, reserved, 0, 0, 0, 0, 0], (0, 1): [btc, 0, 0, 0, 0, 0, 0], (0, 2): [0]*7}
        for key, amounts in wallets.items():
            b["wallet_keys"].append(key)
            b["wallet_counts"].append(amounts)
            for bucket, after in enumerate(amounts):
                if prior[key][bucket] != after:
                    posts.append((1000+i, ident, at, at, *key, bucket))
                    values.append((prior[key][bucket], after))
            prior[key] = amounts
        for c, p in enumerate(request.fx):
            b["price_keys"].append((0, c))
            b["price_clocks"].append((p.economic_at, p.available_at, p.maximum_age_ns))
            b["price_revisions"].append(p.revision)
            b["price_values"].append(p.value)
        for group, field in (("account", "account_ids"), ("wallet", "wallet_keys"),
                              ("position", "position_lots"), ("price", "price_values")):
            b[group+"_offsets"].append(len(b[field]))
    widths = dict(clocks=4, identities=3, wallet_keys=2, wallet_counts=7, position_keys=2, price_keys=2, price_clocks=3)
    for name, rows in b.items():
        dtype = bool if name in ("valid", "account_valid", "position_valid") else (
            float if name in ("nav", "account_nav", "position_basis", "position_value", "price_values") else np.int64)
        b[name] = np.asarray(rows, dtype=dtype)
        if name in widths:
            b[name] = b[name].reshape(-1, widths[name])
    order = NS(reports_available=True, correction_count=0, original_fill_count=1,
        report_codes=np.array([[3, 1]], dtype=np.int64), report_ids=np.array([[1, 256, 1, 256, 1, 0]], dtype=np.int64),
        report_keys=np.array([[0, 0]], dtype=np.int64), report_times=np.array([[ENTRY]*3], dtype=np.int64),
        report_sides=np.array([1]), report_fill_delta_lots=np.array([1000]), report_fill_price_ticks=np.array([4_500_000]),
        report_fee_report_ids=np.array([1]), report_fee_currencies=np.array([0]), report_fee_counts=np.array([1_800_000]),
        report_ids_valid=np.ones((1, 6), dtype=bool), report_keys_valid=np.ones((1, 2), dtype=bool),
        report_codes_valid=np.ones((1, 2), dtype=bool), report_sides_valid=np.ones(1, dtype=bool),
        report_fill_price_valid=np.ones(1, dtype=bool))
    native = NS(order_execution=order, carry_trace=np.empty((0, 9), dtype=np.int64),
        transfer_claims=np.empty(0, dtype=np.int64), capital_flows=np.empty(0, dtype=np.int64),
        carry_pending_events=0, carry_rejected=0, carry_shortfalls=0,
        posting_metadata=np.asarray(posts, dtype=np.int64), posting_counts=np.asarray(values, dtype=np.int64),
        balance_keys=np.asarray(list(wallets), dtype=np.int64), balance_counts=np.asarray(list(wallets.values()), dtype=np.int64),
        position_keys=np.empty((0, 2), dtype=np.int64), position_lots=np.empty(0, dtype=np.int64),
        position_basis=np.empty(0), position_realized_counts=np.empty(0, dtype=np.int64), nav=19_999.982)
    history = NS(buffers=b, header=dict(schema_version=1, complete=True, issues=((),)*5))
    return NS(native=native, observation_history=history), request


def test_literal_native_columns_map_to_exact_spot_cash_fee_and_each_nav():
    result, request = witness()
    answer = audit(result, request, "triangular")
    assert answer["observations_checked"] == 5
    assert answer["terminal_currency_counts"] == {"USDT": 1_995_498_200_000, "BTC": 100_000, "ETH": 0}
    assert answer["fees_currency_counts"] == {"USDT": 1_800_000, "BTC": 0, "ETH": 0}
    assert answer["terminal_nav"] == 19_999.982
    assert answer["maximum_nav_abs_error"] == 0


@pytest.mark.parametrize("field,index,delta", [("nav", 2, 1), ("account_nav", 3, 1),
    ("wallet_counts", (6, 0), 1), ("price_values", 7, 1), ("price_clocks", (6, 0), 1)])
def test_each_intermediate_money_and_price_observation_is_independently_checked(field, index, delta):
    result, request = witness()
    result.observation_history.buffers[field][index] += delta
    with pytest.raises((AssertionError, ValueError)):
        audit(result, request, "triangular")


@pytest.mark.parametrize("name,value", [("report_fee_counts", 1), ("report_fee_currencies", 1),
    ("report_fill_price_ticks", 4_500_001), ("report_fill_delta_lots", 1001)])
def test_wrong_fee_units_and_actual_fill_inputs_fail(name, value):
    result, request = witness()
    getattr(result.native.order_execution, name)[0] = value
    with pytest.raises(AssertionError):
        audit(result, request, "triangular")


def test_posting_chain_is_separate_from_net_wallet_accounting():
    result, request = witness()
    result.native.posting_counts[0, 0] -= 1
    with pytest.raises(AssertionError, match="discontinuity"):
        audit(result, request, "triangular")


def test_future_price_is_not_allowed_to_revalue_the_past():
    result, request = witness()
    request = replace(request, fx=(request.fx[0], replace(request.fx[1], available_at=ENTRY+MS), request.fx[2]))
    with pytest.raises((AssertionError, ValueError)):
        audit(result, request, "triangular")


def test_actual_resource_deducts_quote_fee_and_retains_literal_lot_dust():
    _result, request = witness()
    currencies, legs = bindings(request, "triangular")
    source = ActualFill(ENTRY, ENTRY, ENTRY, 1, SpotFill("1", legs[0], "buy", 1000, 4_500_000))
    second = ActualFill(ENTRY+MS, ENTRY+MS, ENTRY+MS, 2, SpotFill("2", legs[1], "buy", 149, 6_666_666))
    record = resources((source, second), request, currencies)[0]
    assert record["allocated_ceiling_count"] == 100_000
    assert record["actual_consumer_debit_count"] == 99_373
    assert record["retained_count"] == 627
    oversized = replace(second, fill=replace(second.fill, lots=150))
    with pytest.raises(AssertionError, match="debit exceeds"):
        resources((source, oversized), request, currencies)
    with pytest.raises(AssertionError, match="unavailable predecessor"):
        resources((replace(source, available=ENTRY+2*MS), second), request, currencies)


def test_missing_horizon_or_incomplete_history_is_not_a_success():
    for field in ("complete", "closing"):
        result, request = witness()
        if field == "complete":
            result.observation_history.header["complete"] = False
        else:
            result.observation_history.buffers["clocks"][-1, 0] -= 1
        with pytest.raises((AssertionError, ValueError)):
            audit(result, request, "triangular")


def test_report_masks_and_unregistered_task_are_not_guessed():
    for change in ("mask", "task"):
        result, request = witness()
        if change == "mask":
            result.native.order_execution.report_ids_valid[0, 2] = False
        else:
            result.native.order_execution.report_ids[0, 2] = 999999
        with pytest.raises(AssertionError):
            reports(result.native, request, "triangular")
