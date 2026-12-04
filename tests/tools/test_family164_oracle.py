"""Tiny literal accounting witnesses; no quantbt/native imports or execution."""
from copy import deepcopy
from types import SimpleNamespace as NS

import numpy as np
import pytest

from tools.q121_runtime.family164_oracle import (
    UnsupportedFinancingError, UnsupportedOraclePath, audit,
)


class PackageFinancial(NS):
    pass


class PackageTrade(NS):
    pass


def _price(value, at=0, age=100):
    return NS(value=float(value), economic_at=at, available_at=at,
              maximum_age_ns=age, revision=0)


def _event(identifier, kind, payload, at, *, reference="0", rate="0"):
    return NS(event_id=identifier, kind=kind, payload=payload, economic_at=at,
              available_at=at, received_at=None, source_id=10,
              source_sequence=identifier, reference=reference, rate=rate,
              revision=0, fees=())


def _request(events=(), grids=(8,), horizon=9):
    return NS(accounts=(0,), reporting_currency=0, operations=(), as_of=horizon,
              currencies=(NS(quantum="1e-8", rounding="half_even"),) * 2,
              instruments=(NS(settlement=0, product="linear", quantity_quantum=".0001", multiplier="1"),),
              opening_balances=((0, 0, (2_000_000_000_000, 0, 0, 0, 0, 0, 0)),),
              opening_positions=(), opening_reservations=(), opening_transfer_claims=(),
              product_bundle=None, carry_bundle=NS(events=events),
              fx=(_price(1), _price(90)), marks=(_price(100),),
              observation_plan=NS(opening_at=0, grid_times=grids, capture_events=True, maximum_snapshots=100),
              order_bundle=NS(package_bundle=None, instruments=(
                  NS(symbol=0, kind="spot", base=1, quote=0, instrument=None,
                     quantity_quantum=".0001", price_quantum=".01"),
                  NS(symbol=1, kind="position", base=None, quote=None, instrument=0,
                     quantity_quantum=".0001", price_quantum=".01"))))


def _row(at, identity, quote, base, nav, position=None, value=None, *, reserved=0, kind=1):
    return NS(at=at, identity=identity, quote=quote, base=base, nav=float(nav),
              position=position, value=value, reserved=reserved, kind=kind)


def _assemble(request, fills, rows, traces=(), realized=0):
    """Encode supplied literal states, not accounting calculations."""
    buffers = {name: [] for name in (
        "clocks", "identities", "kinds", "nav", "valid", "flow_counts",
        "account_ids", "account_nav", "account_valid", "wallet_keys", "wallet_counts",
        "position_keys", "position_lots", "position_basis", "position_value", "position_valid",
        "price_keys", "price_clocks", "price_revisions", "price_values")}
    for group in ("account", "wallet", "position", "price"):
        buffers[group + "_offsets"] = [0]
    prices = {(0, i): deepcopy(p) for i, p in enumerate(request.fx) if p is not None}
    prices.update({(1, i): deepcopy(p) for i, p in enumerate(request.marks) if p is not None})
    events = {e.event_id: e for e in request.carry_bundle.events}
    posts, counts, prior = [], [], {(0, 0): list(request.opening_balances[0][2]), (0, 1): [0] * 7}
    for index, row in enumerate(rows):
        event = events.get(row.identity)
        if event and event.kind in ("fx", "mark"):
            key = (0 if event.kind == "fx" else 1, event.payload[0])
            prices[key] = _price(event.reference, event.economic_at, event.payload[1])
        buffers["clocks"].append((row.at,) * 4)
        buffers["identities"].append((row.identity, 10 if event else 20, row.identity)
                                     if row.kind == 1 else (0, 0, 0))
        buffers["kinds"].append(row.kind)
        buffers["nav"].append(row.nav)
        buffers["valid"].append(True)
        buffers["flow_counts"].append(0)
        buffers["account_ids"].append(0)
        buffers["account_nav"].append(row.nav)
        buffers["account_valid"].append(True)
        wallets = {(0, 0): [row.quote - row.reserved, row.reserved, 0, 0, 0, 0, 0],
                   (0, 1): [row.base, 0, 0, 0, 0, 0, 0]}
        for key, values in wallets.items():
            buffers["wallet_keys"].append(key)
            buffers["wallet_counts"].append(values)
            for bucket, after in enumerate(values):
                before = prior[key][bucket]
                if before != after:
                    posts.append((1000 + index, row.identity, row.at, row.at, *key, bucket))
                    counts.append((before, after))
            prior[key] = values
        if row.position is not None:
            lots, basis = row.position
            buffers["position_keys"].append((0, 0))
            buffers["position_lots"].append(lots)
            buffers["position_basis"].append(basis)
            buffers["position_value"].append(np.nan if row.value is None else row.value)
            buffers["position_valid"].append(row.value is not None)
        for key, price in prices.items():
            buffers["price_keys"].append(key)
            buffers["price_clocks"].append((price.economic_at, price.available_at, price.maximum_age_ns))
            buffers["price_revisions"].append(price.revision)
            buffers["price_values"].append(price.value)
        for group, name in (("account", "account_ids"), ("wallet", "wallet_keys"),
                            ("position", "position_lots"), ("price", "price_values")):
            buffers[group + "_offsets"].append(len(buffers[name]))
    widths = dict(clocks=4, identities=3, wallet_keys=2, wallet_counts=7,
                  position_keys=2, price_keys=2, price_clocks=3)
    for name, values in buffers.items():
        dtype = bool if name in ("valid", "account_valid", "position_valid") else (
            float if name in ("nav", "account_nav", "position_basis", "position_value", "price_values") else np.int64)
        buffers[name] = np.array(values, dtype=dtype)
        if name in widths:
            buffers[name] = buffers[name].reshape(-1, widths[name])
    n = len(fills)
    order = NS(reports_available=True, correction_count=0, original_fill_count=n,
               report_codes=np.array([(3, 1)] * n, dtype=np.int64).reshape(-1, 2),
               report_ids=np.array([(i + 1, 100 + i, 0, 200 + i, 0, 0) for i in range(n)], dtype=np.int64).reshape(-1, 6),
               report_keys=np.array([(f[1], 0) for f in fills], dtype=np.int64).reshape(-1, 2),
               report_times=np.array([(f[0],) * 3 for f in fills], dtype=np.int64).reshape(-1, 3),
               report_sides=np.array([1 if f[2] > 0 else -1 for f in fills], dtype=np.int64),
               report_fill_delta_lots=np.array([abs(f[2]) for f in fills], dtype=np.int64),
               report_fill_price_ticks=np.array([f[3] for f in fills], dtype=np.int64),
               report_fee_report_ids=np.arange(1, n + 1, dtype=np.int64),
               report_fee_currencies=np.zeros(n, dtype=np.int64),
               report_fee_counts=np.array([f[4] for f in fills], dtype=np.int64),
               report_ids_valid=np.ones((n, 6), dtype=bool), report_keys_valid=np.ones((n, 2), dtype=bool),
               report_codes_valid=np.ones((n, 2), dtype=bool), report_sides_valid=np.ones(n, dtype=bool),
               report_fill_price_valid=np.ones(n, dtype=bool))
    last = rows[-1]
    native = NS(order_execution=order, carry_trace=np.array(traces, dtype=np.int64).reshape(-1, 9),
                transfer_claims=np.array([], dtype=np.int64), capital_flows=np.array([], dtype=np.int64),
                carry_pending_events=0, carry_rejected=0, carry_shortfalls=0,
                posting_metadata=np.array(posts, dtype=np.int64).reshape(-1, 7),
                posting_counts=np.array(counts, dtype=np.int64).reshape(-1, 2),
                balance_keys=np.array(list(wallets), dtype=np.int64),
                balance_counts=np.array(list(wallets.values()), dtype=np.int64),
                position_keys=np.array([(0, 0)] if last.position is not None else [], dtype=np.int64).reshape(-1, 2),
                position_lots=np.array([last.position[0]] if last.position is not None else [], dtype=np.int64),
                position_basis=np.array([last.position[1]] if last.position is not None else [], dtype=float),
                position_realized_counts=np.array([realized] if last.position is not None else [], dtype=np.int64),
                nav=last.nav)
    return NS(native=native, observation_history=NS(buffers=buffers, header=dict(
        schema_version=1, complete=True, issues=((),) * len(rows))))


@pytest.fixture
def witness():
    events = (
        _event(1, "fx", (1, 100), 1, reference="100"),
        _event(2, "funding_entitlement", (0, 0, 999999), 4, reference="100"),
        _event(3, "funding_payment", (2,), 4, rate=".01"),
        _event(4, "mark", (0, 100), 5, reference="130"),
        _event(5, "fx", (1, 100), 5, reference="140"),
    )
    request = _request(events)
    fills = [(2, 0, 10000, 10000, 4_000_000), (3, 1, 10000, 11000, 4_400_000),
             (4, 1, -5000, 12000, 2_400_000), (6, 1, -10000, 14000, 5_600_000),
             (7, 1, 5000, 13000, 2_600_000), (8, 0, -4000, 15000, 2_400_000)]
    rows = [
        _row(0, 0, 2_000_000_000_000, 0, "20000", kind=0),
        _row(1, 1, 2_000_000_000_000, 0, "20000"),
        _row(2, 100, 2_000_000_000_000, 0, "20000", reserved=10_004_000_000),
        _row(2, 101, 1_989_996_000_000, 100_000_000, "19999.96"),
        _row(3, 102, 1_989_991_600_000, 100_000_000, "19989.916", (10000, 110), -10),
        _row(4, 2, 1_989_991_600_000, 100_000_000, "19989.916", (10000, 110), -10),
        _row(4, 3, 1_989_891_600_000, 100_000_000, "19988.916", (10000, 110), -10),
        _row(4, 103, 1_990_389_200_000, 100_000_000, "19998.892", (5000, 110), -5),
        _row(5, 4, 1_990_389_200_000, 100_000_000, "20013.892", (5000, 110), 10),
        _row(5, 5, 1_990_389_200_000, 100_000_000, "20053.892", (5000, 110), 10),
        _row(6, 104, 1_991_883_600_000, 100_000_000, "20063.836", (-5000, 140), 5),
        _row(7, 105, 1_992_381_000_000, 100_000_000, "20063.81", (0, 0)),
        _row(8, 106, 1_998_378_600_000, 60_000_000, "20067.786", (0, 0)),
        _row(8, 0, 1_998_378_600_000, 60_000_000, "20067.786", (0, 0), kind=4),
        _row(9, 0, 1_998_378_600_000, 60_000_000, "20067.786", (0, 0), kind=5),
    ]
    traces = [(1, 1, 1, -1, 1, 0, 0, 0, 1),
              (2, 4, 4, 0, 0, 10000, 0, 999999, 0),
              (3, 4, 4, 0, 0, 10000, -100_000_000, 999999, 0),
              (4, 5, 5, -1, -1, 0, 0, 0, 1), (5, 5, 5, -1, 1, 0, 0, 0, 1)]
    return _assemble(request, fills, rows, traces, realized=2_500_000_000), request


def test_literal_partial_close_flip_and_funding_without_score(witness):
    result, request = witness
    original = deepcopy(result)
    receipt = audit(result, request)
    assert receipt["status"] == "RECONCILED_BOUNDED_NO_DEBT"
    assert receipt["observations_checked"] == 15
    assert receipt["fees_quote_count"] == 21_400_000
    assert receipt["funding_quote_count"] == -100_000_000
    assert receipt["realized_perp_quote_count"] == 2_500_000_000
    assert receipt["terminal_quote_count"] == 1_998_378_600_000
    assert receipt["terminal_spot_count"] == 60_000_000
    assert receipt["terminal_perp_lots"] == 0
    assert receipt["terminal_nav"] == 20067.786
    assert receipt["maximum_nav_abs_error"] == 0
    assert not hasattr(result, "score")
    for key, value in result.observation_history.buffers.items():
        np.testing.assert_array_equal(value, original.observation_history.buffers[key])
    for key, value in vars(result.native).items():
        if isinstance(value, np.ndarray):
            np.testing.assert_array_equal(value, getattr(original.native, key))


@pytest.mark.parametrize("field,index,delta", [
    ("nav", 6, 1), ("account_nav", 6, 1), ("position_basis", 4, 1),
    ("position_lots", 4, 1), ("position_value", 4, 1),
    ("price_values", 18, 1), ("price_revisions", 18, 1),
])
def test_each_intermediate_economic_or_price_observation_is_checked(witness, field, index, delta):
    result, request = witness
    result.observation_history.buffers[field][index] += delta
    with pytest.raises(AssertionError):
        audit(result, request)


def test_wallet_bucket_split_and_posting_chain_are_checked(witness):
    result, request = witness
    result.observation_history.buffers["wallet_counts"][4, :2] += (-1, 1)
    with pytest.raises(AssertionError, match="posting chain"):
        audit(result, request)


@pytest.mark.parametrize("column,value", [(5, 5000), (6, -50_000_000), (7, 5000), (8, 1)])
def test_funding_is_strictly_pre_boundary_actual_not_requested_or_post_fill(witness, column, value):
    result, request = witness
    result.native.carry_trace[2, column] = value
    with pytest.raises(AssertionError, match="carry_trace"):
        audit(result, request)


def test_same_timestamp_payment_cannot_be_advanced_into_entitlement_snapshot(witness):
    result, request = witness
    result.observation_history.buffers["wallet_counts"][10, 0] -= 100_000_000
    with pytest.raises(AssertionError, match="snapshot 5"):
        audit(result, request)


def test_future_requested_mark_cannot_revalue_prior_command_snapshot(witness):
    result, request = witness
    buffers = result.observation_history.buffers
    buffers["nav"][7] += 15
    buffers["account_nav"][7] += 15
    buffers["position_value"][3] = 10
    with pytest.raises(AssertionError, match="unrealized PNL"):
        audit(result, request)


@pytest.mark.parametrize("part", ["fee", "realized", "terminal", "mask", "trace_duplicate", "offset", "incomplete", "stale"])
def test_bad_or_incomplete_native_witnesses_fail_closed(witness, part):
    result, request = witness
    if part == "fee":
        result.native.order_execution.report_fee_counts[0] += 1
    elif part == "realized":
        result.native.position_realized_counts[0] += 1
    elif part == "terminal":
        result.native.balance_counts[0, 0] += 1
    elif part == "mask":
        result.native.order_execution.report_keys_valid[0, 0] = False
    elif part == "trace_duplicate":
        result.native.carry_trace = np.vstack((result.native.carry_trace, result.native.carry_trace[0]))
    elif part == "offset":
        result.observation_history.buffers["position_offsets"][3] = 99
    elif part == "incomplete":
        result.observation_history.header["complete"] = False
    else:
        request.fx[0].maximum_age_ns = 0
        result.observation_history.buffers["price_clocks"][::3, 2] = 0
    with pytest.raises((AssertionError, UnsupportedOraclePath)):
        audit(result, request)


@pytest.mark.parametrize("path", ["operation", "carry", "package", "opening", "transient_posting", "snapshot"])
def test_financing_is_explicitly_unsupported_even_when_terminal_debt_is_zero(witness, path):
    result, request = witness
    if path == "operation":
        request.operations = (NS(kind="borrow"),)
    elif path == "carry":
        request.carry_bundle.events += (_event(6, "borrow_terms", (0, 0), 0),)
    elif path == "package":
        request.order_bundle.package_bundle = NS(plans=(NS(nodes=(PackageFinancial(event=NS(kind="borrow")),)),))
    elif path == "opening":
        request.opening_balances = ((0, 0, (2_000_000_000_000, 0, 0, 1, 0, 0, 0)),)
    elif path == "transient_posting":
        result.native.posting_metadata[0, 6] = 3
    else:
        result.observation_history.buffers["wallet_counts"][4, 3] = 1
    with pytest.raises(UnsupportedFinancingError):
        audit(result, request)


def test_trade_only_package_nodes_do_not_need_nonexistent_financial_property(witness):
    result, request = witness
    request.order_bundle.package_bundle = NS(plans=(NS(nodes=(PackageTrade(command=object()),)),))
    assert audit(result, request)["original_fills"] == 6


def test_fixed_fee_stress_and_exact_half_even_zero_fee():
    request = _request((), (), 2)
    request.fx = (_price(1), _price(100))
    rows = [_row(0, 0, 2_000_000_000_000, 0, "20000", kind=0),
            _row(1, 101, 1_989_992_000_000, 100_000_000, "19999.92"),
            _row(2, 0, 1_989_992_000_000, 100_000_000, "19999.92", kind=5)]
    result = _assemble(request, [(1, 0, 10000, 10000, 8_000_000)], rows)
    assert audit(result, request, fee_rate=".0008")["fees_quote_count"] == 8_000_000
    with pytest.raises(AssertionError, match="fee"):
        audit(result, request)
    # One 1e-4 ETH lot at .01 costs 100 cash counts; .005 fee is exactly half a count.
    rows = [_row(0, 0, 2_000_000_000_000, 0, "20000", kind=0),
            _row(1, 101, 1_999_999_999_900, 10_000, "20000.009999"),
            _row(2, 0, 1_999_999_999_900, 10_000, "20000.009999", kind=5)]
    result = _assemble(request, [(1, 0, 1, 1, 0)], rows)
    assert audit(result, request, fee_rate=".005")["fees_quote_count"] == 0


def test_flat_inactive_pilot_is_not_an_activity_certificate():
    request = _request((), (), 1)
    result = _assemble(request, [], [
        _row(0, 0, 2_000_000_000_000, 0, "20000", kind=0),
        _row(1, 0, 2_000_000_000_000, 0, "20000", kind=5)])
    receipt = audit(result, request)
    assert receipt["original_fills"] == 0
    assert any("activity" in limit for limit in receipt["limits"])


def test_weighted_basis_and_realized_pnl_are_independent_of_native_positions():
    request = _request((), (), 4)
    fills = [(1, 1, 10000, 10000, 4_000_000), (2, 1, 30000, 12000, 14_400_000),
             (3, 1, -20000, 13000, 10_400_000)]
    rows = [_row(0, 0, 2_000_000_000_000, 0, "20000", kind=0),
            _row(1, 101, 1_999_996_000_000, 0, "19999.96", (10000, 100), 0),
            _row(2, 102, 1_999_981_600_000, 0, "19939.816", (40000, 115), -60),
            _row(3, 103, 2_002_971_200_000, 0, "19999.712", (20000, 115), -30),
            _row(4, 0, 2_002_971_200_000, 0, "19999.712", (20000, 115), -30, kind=5)]
    result = _assemble(request, fills, rows, realized=3_000_000_000)
    receipt = audit(result, request)
    assert receipt["terminal_basis"] == "115"
    assert receipt["realized_perp_quote_count"] == 3_000_000_000


def test_funding_rounds_each_payment_half_even_not_the_total():
    events = (_event(1, "funding_entitlement", (0, 0, 123), 2, reference=".01"),
              _event(2, "funding_payment", (1,), 2, rate=".005"),
              _event(3, "funding_entitlement", (0, 0, 456), 3, reference=".01"),
              _event(4, "funding_payment", (3,), 3, rate=".015"))
    request = _request(events, (), 4)
    request.marks = (_price(".01"),)
    rows = [_row(0, 0, 2_000_000_000_000, 0, "20000", kind=0),
            _row(1, 101, 2_000_000_000_000, 0, "20000", (1, .01), 0),
            _row(2, 1, 2_000_000_000_000, 0, "20000", (1, .01), 0),
            _row(2, 2, 2_000_000_000_000, 0, "20000", (1, .01), 0),
            _row(3, 3, 2_000_000_000_000, 0, "20000", (1, .01), 0),
            _row(3, 4, 1_999_999_999_998, 0, "19999.99999998", (1, .01), 0),
            _row(4, 0, 1_999_999_999_998, 0, "19999.99999998", (1, .01), 0, kind=5)]
    traces = [(1, 2, 2, 0, 0, 1, 0, 123, 0), (2, 2, 2, 0, 0, 1, 0, 123, 0),
              (3, 3, 3, 0, 0, 1, 0, 456, 0), (4, 3, 3, 0, 0, 1, -2, 456, 0)]
    result = _assemble(request, [(1, 1, 1, 1, 0)], rows, traces)
    assert audit(result, request)["funding_quote_count"] == -2


def test_economically_earlier_but_uncommitted_fill_is_not_funding_eligible():
    events = (_event(1, "funding_entitlement", (0, 0, 10000), 2, reference="100"),
              _event(2, "funding_payment", (1,), 2, rate=".01"))
    request = _request(events, (), 4)
    rows = [_row(0, 0, 2_000_000_000_000, 0, "20000", kind=0),
            _row(2, 1, 2_000_000_000_000, 0, "20000"),
            _row(2, 2, 2_000_000_000_000, 0, "20000"),
            _row(3, 101, 1_999_996_000_000, 0, "19999.96", (10000, 100), 0),
            _row(4, 0, 1_999_996_000_000, 0, "19999.96", (10000, 100), 0, kind=5)]
    traces = [(1, 2, 2, 0, 0, 0, 0, 10000, 0), (2, 2, 2, 0, 0, 0, 0, 10000, 0)]
    result = _assemble(request, [(1, 1, 10000, 10000, 4_000_000)], rows, traces)
    result.native.order_execution.report_times[0] = (1, 3, 3)
    result.observation_history.buffers["clocks"][3] = (3, 1, 3, 3)
    assert audit(result, request)["funding_quote_count"] == 0
