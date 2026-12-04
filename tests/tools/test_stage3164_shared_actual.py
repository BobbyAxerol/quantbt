"""Handwritten actual-shaped buffers only; no engine/native or file fixtures."""
from copy import deepcopy
from fractions import Fraction
from types import SimpleNamespace as NS

import numpy as np
import pytest

from tools.q121_runtime.stage3164_shared_actual import audit, reports

Q = 100_000_000
MS = 1_000_000
DAY = 86_400_000_000_000
OPENING = 1_000_000_000
ENTRY = OPENING + MS
CANCEL = OPENING + DAY + 20 * MS
EXIT = CANCEL + 4 * MS
END = OPENING + 2 * DAY + MS
DAILY_INTEREST = 6_849_315  # round-half-even(500 * 1e8 * .05 / 365).


def price(value, at=OPENING):
    return NS(value=float(value), economic_at=at, available_at=at,
              maximum_age_ns=10 * DAY, revision=0)


def event(ident, kind, payload, at, *, available=None, reference="0", rate="0", law="per_period"):
    return NS(event_id=ident, kind=kind, payload=payload, economic_at=at,
        available_at=at if available is None else available,
        received_at=at if available is None else available,
        source_id=3 if kind != "fx" else 1, source_sequence=ident,
        reference=reference, rate=rate, law=law, fees=(), revision=0, causes=())


def quote(ident, symbol, side, ticks, lots, at):
    return NS(event_id=ident, liquidity_id=ident, symbol=symbol, side=side,
        price_ticks=ticks, lots=lots, role="taker", economic_at=at - MS,
        available_at=at, received_at=at + 100 * MS, maximum_age_ns=1000 * MS)


def request(locked=False):
    tariff = NS(currency=0, basis="quote_notional", rate="0.0004", minimum_count=0)
    bindings = tuple(NS(symbol=i, kind="spot", base=i + 1, quote=0,
        quantity_quantum=q, price_quantum="0.01", lower_price_ticks=1,
        upper_price_ticks=upper, minimum_lots=1, maximum_lots=1_000_000,
        maker_fees=(tariff,), taker_fees=(tariff,)) for i, q, upper in
        ((0, "0.0001", 500_000), (1, "0.000001", 7_000_000)))
    lock = 15_000 * Q if locked else 0
    terms = event(10, "borrow_terms", (0, 0, 365 * DAY, 0, 500 * Q, 0, 10 * DAY),
                  OPENING, rate="0.05", law="nominal_apr")
    events = (terms, event(11, "accrue", (0, 0, 0), OPENING + DAY),
        event(20, "fx", (1, 10 * DAY), CANCEL - 4 * MS, available=CANCEL - 3 * MS, reference="3100"),
        event(21, "fx", (2, 10 * DAY), CANCEL - 3 * MS, available=CANCEL - 2 * MS, reference="44000"),
        event(12, "accrue", (0, 0, 0), OPENING + 2 * DAY),
        event(13, "accrue", (0, 0, 0), END))
    orders = NS(instruments=bindings, package_bundle=None, scheduled_commands=(), recorded_reports=(),
        fee_profiles=(), definition_events=(), algorithm_bundle=None, liquidity_bundle=None,
        decision_times=(OPENING, ENTRY, CANCEL, EXIT, END), started_at=OPENING,
        profile=NS(cancel_latency_ns=MS), opportunities=(
            quote(100, 0, 1, 300_000, 100, ENTRY),
            quote(101, 1, 1, 4_500_000, 100, ENTRY + MS),
            quote(102, 0, -1, 310_000, 40, EXIT),
            quote(103, 1, -1, 4_400_000, 100, EXIT)))
    return NS(accounts=(0,), currencies=tuple(NS(quantum="0.00000001", rounding="half_even",
            principal_limit=500 * Q if i == 0 else 0) for i in range(3)),
        reporting_currency=0, instruments=(), marks=(), operations=(), opening_positions=(),
        opening_reservations=(), opening_transfer_claims=(), product_bundle=None,
        opening_balances=((0, 0, (19_000 * Q - lock, 0, lock, 500 * Q, 0, 0, 0)),
                          (0, 1, (Q // 2, 0, 0, 0, 0, 0, 0))),
        fx=(price(1), price(3000), price(45000)), order_bundle=orders, carry_bundle=NS(events=events),
        as_of=END, observation_plan=NS(opening_at=OPENING, grid_times=(ENTRY + 5 * MS, END),
                                     capture_events=True, maximum_snapshots=100))


def literal_order():
    # Buy .01 ETH/$30, .0001 BTC/$4.5; sell .004 ETH/$12.4 and .0001 BTC/$4.4.
    # Cancellation reports carry command301 but keep original task201; no fills.
    rows = ((1, 201, 201 * 256, 0, 1, 100, 300_000, ENTRY + MS, 3, 1_200_000),
            (2, 202, 202 * 256, 1, 1, 100, 4_500_000, ENTRY + 3 * MS, 3, 180_000),
            (5, 201, 301, 0, 1, 0, 0, CANCEL, 6, 0),
            (6, 201, 301, 0, 1, 0, 0, CANCEL + MS, 7, 0),
            (3, 401, 401 * 256, 0, -1, 40, 310_000, EXIT + MS, 3, 496_000),
            (4, 402, 402 * 256, 1, -1, 100, 4_400_000, EXIT + 2 * MS, 3, 176_000))
    order = NS(reports_available=True, correction_count=0, original_fill_count=4,
        report_codes=np.asarray([(r[8], 1) for r in rows], dtype=np.int64),
        report_ids=np.asarray([(r[0], r[1] * 256, r[1], r[2], 1, 0) for r in rows], dtype=np.uint64),
        report_keys=np.asarray([(r[3], 0) for r in rows], dtype=np.uint32),
        report_times=np.asarray([(r[7], r[7], r[7] + MS) for r in rows], dtype=np.int64),
        report_sides=np.asarray([r[4] for r in rows], dtype=np.int8),
        report_fill_delta_lots=np.asarray([r[5] for r in rows], dtype=np.int64),
        report_fill_price_ticks=np.asarray([r[6] for r in rows], dtype=np.int64),
        report_fee_report_ids=np.asarray([r[0] for r in rows if r[9]], dtype=np.uint64),
        report_fee_currencies=np.zeros(4, dtype=np.uint32),
        report_fee_counts=np.asarray([r[9] for r in rows if r[9]], dtype=np.int64),
        report_ids_valid=np.ones((6, 6), dtype=bool), report_keys_valid=np.ones((6, 2), dtype=bool),
        report_codes_valid=np.ones((6, 2), dtype=bool), report_sides_valid=np.ones(6, dtype=bool),
        report_fill_price_valid=np.asarray([r[8] == 3 for r in rows], dtype=bool))
    order.report_codes_valid[2:4, 1] = False
    return order


def witness(locked=False):
    req = request(locked)
    wallets = {c: list(v) for _a, c, v in req.opening_balances}
    wallets[2] = [0] * 7
    prices = {c: (p.economic_at, p.available_at, p.maximum_age_ns, p.revision, Fraction(str(p.value)))
              for c, p in enumerate(req.fx)}
    b = {n: [] for n in ("clocks", "identities", "kinds", "nav", "valid", "flow_counts",
        "account_ids", "account_nav", "account_valid", "wallet_keys", "wallet_counts",
        "position_keys", "position_lots", "position_basis", "position_value", "position_valid",
        "price_keys", "price_clocks", "price_revisions", "price_values")}
    for group in ("account", "wallet", "position", "price"):
        b[group + "_offsets"] = [0]
    post_meta, post_values = [], []

    def snapshot(at, kind=1, ident=0, *, economic=None, received=None, source=9, sequence=None):
        b["clocks"].append((at, at if economic is None else economic, at, at if received is None else received))
        b["identities"].append((ident, source, ident if sequence is None else sequence) if kind == 1 else (0, 0, 0))
        nav = sum((Fraction(sum(v[:3]) - v[3] - v[4], Q) * prices[c][4]
                   for c, v in wallets.items()), Fraction(0))
        for name, value in (("kinds", kind), ("nav", float(nav)), ("valid", True), ("flow_counts", 0),
                             ("account_ids", 0), ("account_nav", float(nav)), ("account_valid", True)):
            b[name].append(value)
        for c, v in wallets.items():
            b["wallet_keys"].append((0, c));b["wallet_counts"].append(tuple(v))
        for c, p in prices.items():
            b["price_keys"].append((0, c));b["price_clocks"].append(p[:3])
            b["price_revisions"].append(p[3]);b["price_values"].append(float(p[4]))
        for group, name in (("account", "account_ids"), ("wallet", "wallet_keys"),
                            ("position", "position_lots"), ("price", "price_values")):
            b[group + "_offsets"].append(len(b[name]))

    def postings(op, source, at, changes):
        for c, bucket, delta in changes:
            before = wallets[c][bucket]
            wallets[c][bucket] += delta
            post_meta.append((op, source, at, at, 0, c, bucket))
            post_values.append((before, wallets[c][bucket]))

    snapshot(OPENING, 0)
    snapshot(OPENING, ident=10, source=3)
    postings(601, 7001, ENTRY, ((0, 0, -2000 * Q), (0, 1, 2000 * Q)))
    snapshot(ENTRY, ident=7001)
    postings(602, 7002, ENTRY + MS, ((0, 1, -3_001_200_000), (1, 0, 1_000_000)))
    snapshot(ENTRY + MS, ident=7002, received=ENTRY + 2 * MS)
    remainder = 2000 * Q - 3_001_200_000
    postings(603, 7003, ENTRY + 2 * MS, ((0, 1, -remainder), (0, 0, remainder)))
    snapshot(ENTRY + 2 * MS, ident=7003)
    postings(604, 7004, ENTRY + 3 * MS, ((0, 0, -450_180_000), (2, 0, 10_000)))
    snapshot(ENTRY + 3 * MS, ident=7004, received=ENTRY + 4 * MS)
    snapshot(ENTRY + 5 * MS, 4)
    for ident, at in ((11, OPENING + DAY),):
        op = (1 << 62) + ident * 16
        postings(op, op, at, ((0, 4, DAILY_INTEREST),))
        snapshot(at, ident=ident, source=3)
    for e in req.carry_bundle.events[2:4]:
        c, age = e.payload
        prices[c] = (e.economic_at, e.available_at, age, 0, Fraction(e.reference))
        snapshot(e.available_at, ident=e.event_id, economic=e.economic_at, source=e.source_id)
    snapshot(CANCEL, ident=7005)
    snapshot(CANCEL + MS, ident=7006)
    postings(605, 7007, EXIT + MS, ((0, 0, 1_239_504_000), (1, 0, -400_000)))
    snapshot(EXIT + MS, ident=7007, received=EXIT + 2 * MS)
    postings(606, 7008, EXIT + 2 * MS, ((0, 0, 439_824_000), (2, 0, -10_000)))
    snapshot(EXIT + 2 * MS, ident=7008, received=EXIT + 3 * MS)
    op = (1 << 62) + 12 * 16
    postings(op, op, OPENING + 2 * DAY, ((0, 4, DAILY_INTEREST),))
    snapshot(OPENING + 2 * DAY, ident=12, source=3)
    snapshot(END, ident=13, source=3)  # Last 1 ms interval rounds to zero.
    snapshot(END, 4)
    snapshot(END, 5)
    widths = dict(clocks=4, identities=3, wallet_keys=2, wallet_counts=7,
                  position_keys=2, price_keys=2, price_clocks=3)
    for name, values in b.items():
        kind = bool if name in ("valid", "account_valid", "position_valid") else float if name in (
            "nav", "account_nav", "position_basis", "position_value", "price_values") else np.int64
        b[name] = np.asarray(values, dtype=kind)
        if name in widths:
            b[name] = b[name].reshape(-1, widths[name])
    trace = ((10, OPENING, OPENING, 0, 0, 0, 0, 0, 1),
        (11, OPENING + DAY, OPENING + DAY, 0, 0, 500 * Q, DAILY_INTEREST, 0, 0),
        (20, CANCEL - 4 * MS, CANCEL - 3 * MS, -1, 1, 0, 0, 0, 1),
        (21, CANCEL - 3 * MS, CANCEL - 2 * MS, -1, 2, 0, 0, 0, 1),
        (12, OPENING + 2 * DAY, OPENING + 2 * DAY, 0, 0, 500 * Q, DAILY_INTEREST, 0, 0),
        (13, END, END, 0, 0, 500 * Q, 0, 0, 0))
    native = NS(order_execution=literal_order(), carry_trace=np.asarray(trace, dtype=np.int64),
        transfer_claims=np.empty(0, dtype=np.int64), capital_flows=np.empty(0, dtype=np.int64),
        carry_pending_events=0, carry_rejected=0, carry_shortfalls=0,
        posting_metadata=np.asarray(post_meta, dtype=np.int64), posting_counts=np.asarray(post_values, dtype=np.int64),
        balance_keys=np.asarray([(0, c) for c in wallets], dtype=np.int64),
        balance_counts=np.asarray(list(wallets.values()), dtype=np.int64),
        position_keys=np.empty((0, 2), dtype=np.int64), position_lots=np.empty(0, dtype=np.int64),
        position_basis=np.empty(0, dtype=float), position_realized_counts=np.empty(0, dtype=np.int64),
        nav=20050.7424937)
    return NS(native=native, observation_history=NS(buffers=b,
        header=dict(schema_version=1, complete=True, issues=((),) * len(b["nav"])))), req


@pytest.mark.parametrize("locked", [False, True])
def test_literal_shared_all_snapshots_debt_fees_and_static_lock(locked):
    result, req = witness(locked)
    before = deepcopy(result.observation_history.buffers)
    out = audit(result, req)
    assert out["observations_checked"] == 18 and out["original_fills"] == 4
    assert out["terminal_nav"] == 20050.7424937
    assert out["maximum_nav_abs_error"] <= 1e-8
    assert out["principal_count"] == 500 * Q
    assert out["interest_count"] == out["accrued_interest_count"] == 13_698_630
    assert out["fees_currency_counts"] == {"USDT": 2_052_000, "ETH": 0, "BTC": 0}
    assert out["terminal_wallet_counts"]["0/ETH"] == [50_600_000, 0, 0, 0, 0, 0, 0]
    assert out["terminal_wallet_counts"]["0/USDT"][2] == (15000 * Q if locked else 0)
    for name, old in before.items():
        np.testing.assert_array_equal(result.observation_history.buffers[name], old)


def test_fills_do_not_wait_for_client_quote_receipt_and_cancel_is_not_fill():
    result, req = witness()
    _currencies, fills = reports(result.native, req)
    assert [f.task for f in fills] == [201, 202, 401, 402]
    assert fills[0].economic < req.order_bundle.opportunities[0].received_at
    assert fills[0].fill.lots == 100 and fills[2].fill.lots == 40


@pytest.mark.parametrize("field,index,value", [
    ("report_ids", (0, 0), 0), ("report_ids", (0, 2), 301),
    ("report_ids", (0, 1), 201 * 256 + 1), ("report_ids", (0, 3), 301),
    ("report_ids", (0, 4), 2), ("report_keys", (0, 1), 1),
    ("report_keys", (0, 0), 1), ("report_sides", 0, -1),
    ("report_fill_delta_lots", 0, 0), ("report_fill_price_ticks", 0, 1),
    ("report_codes", (0, 0), 4), ("report_codes", (0, 1), 2),
    ("report_ids_valid", (0, 4), False), ("report_codes_valid", (0, 1), False),
    ("report_keys_valid", (0, 0), False), ("report_sides_valid", 0, False),
    ("report_fill_price_valid", 0, False), ("report_fee_counts", 0, 1_200_001),
    ("report_fee_currencies", 0, 1), ("report_fee_report_ids", 0, 99),
    ("report_times", (0, 0), ENTRY - 1), ("report_times", (0, 2), END + 1),
    ("report_fill_delta_lots", 2, 1),
])
def test_actual_report_identity_masks_fees_clocks_and_nonfills_fail_closed(field, index, value):
    result, req = witness()
    getattr(result.native.order_execution, field)[index] = value
    with pytest.raises((AssertionError, ValueError)):
        reports(result.native, req)


@pytest.mark.parametrize("fault", ["future", "stale", "missing", "duplicate", "capacity"])
def test_opportunity_is_exchange_available_finite_and_unique(fault):
    result, req = witness()
    quotes = req.order_bundle.opportunities
    if fault == "future":
        quotes[0].available_at = ENTRY + 2 * MS
    elif fault == "stale":
        quotes[0].maximum_age_ns = MS - 1
    elif fault == "missing":
        req.order_bundle.opportunities = quotes[1:]
    elif fault == "duplicate":
        req.order_bundle.opportunities += (deepcopy(quotes[0]),)
    else:
        quotes[0].lots = 99
    with pytest.raises(AssertionError):
        reports(result.native, req)


def test_selling_opening_inventory_or_unreceived_entry_is_not_permitted():
    for fault in ("opening", "unreceived"):
        result, req = witness()
        if fault == "opening":
            result.native.order_execution.report_fill_delta_lots[4] = 101
        else:
            result.native.order_execution.report_times[0, 2] = END
        with pytest.raises(AssertionError, match="received acquired"):
            reports(result.native, req)


def test_fee_inclusive_budget_not_notional_only_and_capacity_not_reset_per_report():
    for fault in ("budget", "shared_depth"):
        result, req = witness()
        o = result.native.order_execution
        if fault == "budget":
            # 6666*.0001*3000=1999.8, but .79992 fees exceed the 2000 budget.
            o.report_fill_delta_lots[0] = 6666
            o.report_fee_counts[0] = 79_992_000
            req.order_bundle.opportunities[0].lots = 10_000
        else:
            # Same received-entry task, two independent original fills on one quote.
            o.report_ids[1, 1:5] = (201 * 256, 201, 201 * 256, 1)
            o.report_keys[1, 0] = 0
            o.report_fill_price_ticks[1] = 300_000
            o.report_fee_counts[1] = 1_200_000
        with pytest.raises(AssertionError, match="budget|capacity"):
            reports(result.native, req)


def two_buys(symbol, lots, ticks, fee):
    req, order = request(), literal_order()
    columns = ("report_codes", "report_ids", "report_keys", "report_times", "report_sides",
        "report_fill_delta_lots", "report_fill_price_ticks", "report_ids_valid", "report_keys_valid",
        "report_codes_valid", "report_sides_valid", "report_fill_price_valid")
    for name in columns:
        setattr(order, name, getattr(order, name)[:2].copy())
    task = 201 + symbol
    order.original_fill_count = 2
    order.report_ids[:, 1:5] = (task * 256, task, task * 256, 1)
    order.report_keys[:, 0] = symbol
    order.report_fill_delta_lots[:] = lots
    order.report_fill_price_ticks[:] = ticks
    order.report_fee_report_ids = np.asarray([1, 2], dtype=np.uint64)
    order.report_fee_currencies = np.zeros(2, dtype=np.uint32)
    order.report_fee_counts = np.asarray([fee, fee], dtype=np.int64)
    source = deepcopy(req.order_bundle.opportunities[symbol])
    source.symbol, source.price_ticks, source.lots = symbol, ticks, 2 * lots
    req.order_bundle.opportunities = (source,)
    return NS(order_execution=order), req


@pytest.mark.parametrize("symbol,ticks,fee,aggregate", [(0, 35, 1, 3), (1, 1250, 0, 1), (1, 3750, 2, 3)])
def test_fee_rounding_is_per_original_fill_including_half_even_ties(symbol, ticks, fee, aggregate):
    native, req = two_buys(symbol, 1, ticks, fee)
    assert len(reports(native, req)[1]) == 2
    native.order_execution.report_fee_counts[:] = (0, aggregate)
    with pytest.raises(AssertionError, match="per-fill half-even"):
        reports(native, req)


@pytest.mark.parametrize("fault", ["quote", "lots"])
def test_cumulative_budget_and_lot_limits_are_not_reset_for_each_fill(fault):
    if fault == "quote":
        native, req = two_buys(0, 4000, 300_000, 48_000_000)
    else:
        native, req = two_buys(0, 6, 35, 8)
        req.order_bundle.instruments[0].maximum_lots = 10
    with pytest.raises(AssertionError, match="budget|lot limit"):
        reports(native, req)


def test_no_original_fills_does_not_create_requested_activity():
    native, req = two_buys(0, 1, 35, 1)
    order = native.order_execution
    for name, value in vars(order).copy().items():
        if isinstance(value, np.ndarray):
            setattr(order, name, value[:0].copy())
    order.original_fill_count = 0
    assert reports(native, req)[1] == ()


@pytest.mark.parametrize("field,index,delta", [
    ("nav", 4, .01), ("account_nav", 8, .01), ("wallet_counts", (12, 0), 1),
    ("wallet_counts", (12, 3), 1), ("wallet_counts", (12, 4), 1),
    ("wallet_counts", (12, 2), 1), ("price_values", 12, .01),
    ("price_clocks", (12, 0), 1), ("price_revisions", 12, 1),
])
def test_intermediate_measurement_counts_debt_lock_and_fx_are_checked(field, index, delta):
    result, req = witness()
    result.observation_history.buffers[field][index] += delta
    with pytest.raises((AssertionError, ValueError)):
        audit(result, req)


@pytest.mark.parametrize("column,value", [(3, 1), (4, 1), (5, 0), (6, DAILY_INTEREST + 1), (7, 1), (8, 1)])
def test_accrual_trace_scope_eligible_amount_and_disposition_are_exact(column, value):
    result, req = witness()
    result.native.carry_trace[1, column] = value
    with pytest.raises(AssertionError, match="carry trace"):
        audit(result, req)


@pytest.mark.parametrize("fault", ["source", "operation", "before", "clock", "missing", "principal"])
def test_loan_posting_identity_comes_from_source_not_matching_amount(fault):
    result, req = witness()
    meta, counts = result.native.posting_metadata, result.native.posting_counts
    i, = np.flatnonzero(meta[:, 0] == (1 << 62) + 11 * 16)
    if fault == "source":
        meta[i, 1] += 1
    elif fault == "operation":
        meta[i, :2] += 16
    elif fault == "before":
        counts[i, 0] += 1
    elif fault == "clock":
        meta[i, 2] += 1
    elif fault == "principal":
        meta[i, 6] = 3
    else:
        result.native.posting_metadata = np.delete(meta, i, axis=0)
        result.native.posting_counts = np.delete(counts, i, axis=0)
    with pytest.raises(AssertionError):
        audit(result, req)


def test_posting_continuity_cannot_replace_independent_fill_net_counts():
    result, req = witness()
    result.native.posting_counts[0, 0] -= 1
    with pytest.raises(AssertionError, match="discontinuity"):
        audit(result, req)


@pytest.mark.parametrize("fault", ["horizon", "account", "duplicate_event", "event_source", "event_clock", "missing_grid"])
def test_history_requires_full_horizon_account_and_source_clocks(fault):
    result, req = witness()
    b = result.observation_history.buffers
    if fault == "horizon":
        b["clocks"][-1, 0] -= 1
    elif fault == "account":
        b["account_ids"][3] = 1
    elif fault == "duplicate_event":
        b["identities"][2, 0] = 10
    elif fault == "event_source":
        b["identities"][1, 1] = 4
    elif fault == "event_clock":
        b["clocks"][1, 1] -= 1
    else:
        b["kinds"][6] = 1
    with pytest.raises((AssertionError, ValueError)):
        audit(result, req)


@pytest.mark.parametrize("fault", ["new_draw", "capitalizing", "rate", "daily", "repay", "fx_account", "terminal_debt"])
def test_unsupported_financing_or_wrong_fx_identity_is_not_zeroed(fault):
    result, req = witness()
    if fault == "new_draw":
        req.carry_bundle.events[1].kind = "borrow"
    elif fault == "repay":
        req.carry_bundle.events[1].kind = "repay"
    elif fault == "capitalizing":
        req.carry_bundle.events[1].payload = (0, 0, 1)
    elif fault == "rate":
        req.carry_bundle.events[0].rate = "0.06"
    elif fault == "daily":
        req.carry_bundle.events = req.carry_bundle.events[:1] + req.carry_bundle.events[2:]
    elif fault == "fx_account":
        result.native.carry_trace[2, 3] = 0
    else:
        result.native.balance_counts[0, 3] -= 1
    with pytest.raises((AssertionError, ValueError)):
        audit(result, req)
