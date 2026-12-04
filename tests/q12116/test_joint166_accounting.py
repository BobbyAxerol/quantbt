"""Hand-authored cold arithmetic witnesses; no engine, policy or native calls."""
from dataclasses import replace
from types import SimpleNamespace as NS

import numpy as np
import pytest

from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_observations import FinancialObservationPlan
from quantbt.core.financial_replay import (
    FinancialCurrency, FinancialInstrument, FinancialOperation, FinancialPrice, FinancialReplayRequest,
)
from quantbt.core.order_execution import (
    OrderExecutionBundle, OrderExecutionFee, OrderExecutionInstrument, OrderExecutionProfile,
)
from tools.q121_runtime.joint166_accounting import AccountingMismatch, _ledger, audit, audit_history


def ro(values=(), dtype="<i8"):
    result = np.array(values, dtype=dtype).reshape(-1)
    result.setflags(write=False)
    return result


def changed(owner, field, index, value):
    array = getattr(owner, field).copy()
    array[index] = value
    array.setflags(write=False)
    setattr(owner, field, array)


def request():
    bindings = []
    for symbol in range(3):
        fee = OrderExecutionFee(currency=2 if symbol == 2 else 0,
            basis="quote_notional", rate=".0004", minimum_count=0)
        bindings.append(OrderExecutionInstrument(symbol=symbol, definition_revision=1,
            kind="spot" if symbol == 0 else "position", base=1 if symbol == 0 else None,
            quote=0 if symbol == 0 else None, instrument=symbol - 1 if symbol else None,
            price_quantum=".01", quantity_quantum=".001", minimum_lots=1,
            maximum_lots=10_000, minimum_quote_notional_count=0,
            maker_fees=(fee,), taker_fees=(fee,)))
    orders = OrderExecutionBundle(profile=OrderExecutionProfile(revision=1,
        maximum_orders=16, maximum_reports_per_order=16, maximum_commands_per_callback=4,
        submit_latency_ns=0, cancel_latency_ns=0, amend_latency_ns=0, feedback_latency_ns=0),
        instruments=tuple(bindings))
    events = (
        CarryEvent(101, "redeem_request", (0, 0, 2, 100_000_000_000, 20, 100_000_000_000, 1),
                   1, 1, 9, 1, rate="1.001", received_at=1),
        CarryEvent(102, "redeem_accept", (101, 100_000_000_000), 2, 2, 9, 2, received_at=2),
        CarryEvent(103, "redeem_payment", (101, 100_100_000_000), 3, 3, 9, 3, received_at=3),
        CarryEvent(104, "funding_entitlement", (0, 0, -100), 13, 13, 9, 4,
                   reference="100", received_at=13),
        CarryEvent(105, "funding_payment", (104,), 14, 14, 9, 5, rate=".001", received_at=14),
    )
    return FinancialReplayRequest(accounts=(0,), currencies=(FinancialCurrency("1e-8"),) * 3,
        operations=(), as_of=20, reporting_currency=0, fx=(
            FinancialPrice(1., 0, 0, maximum_age_ns=20),
            FinancialPrice(110., 0, 0, maximum_age_ns=20),
            FinancialPrice(1.01, 0, 0, maximum_age_ns=20)),
        instruments=(FinancialInstrument(0, ".001"), FinancialInstrument(2, ".001")),
        marks=(FinancialPrice(110., 0, 0, maximum_age_ns=20),) * 2,
        opening_balances=((0, 0, (2_000_000_000_000, 0, 0, 0, 0, 0, 0)),),
        carry_bundle=CarryBundle(events), order_bundle=orders, retention="audit",
        observation_plan=FinancialObservationPlan(opening_at=0, grid_times=(),
                                                   capture_events=True, maximum_snapshots=128))


def golden():
    """Literal USD conversion, spot, short perp, TA roundtrip and funding.

    1,000 USDT -> 1,001 USD; buy .1 ETH @100; short .1 perp @100;
    TA buy .1 @100 / sell .1 @110; short funding receives .01 USDT.
    All fees are .0004 notional. Final NAV includes short UPL=-1 USDT,
    spot .1*110, and USD valued at 1.01 USDT/USD, not the conversion quote.
    """
    carry_base = 1 << 62
    # op, time, currency, bucket, before, after; all seven buckets remain visible.
    rows = [
        (carry_base + 1616, 1, 0, 0, 2_000_000_000_000, 1_900_000_000_000),
        (carry_base + 1616, 1, 0, 2, 0, 100_000_000_000),
        (carry_base + 1632, 2, 0, 2, 100_000_000_000, 0),
        (carry_base + 1632, 2, 2, 5, 0, 100_100_000_000),
        (carry_base + 1648, 3, 2, 5, 100_100_000_000, 0),
        (carry_base + 1648, 3, 2, 0, 0, 100_100_000_000),
        (301, 10, 0, 0, 1_900_000_000_000, 1_898_999_600_000),
        (301, 10, 1, 0, 0, 10_000_000),
        (302, 11, 0, 0, 1_898_999_600_000, 1_898_999_200_000),
        (303, 12, 2, 0, 100_100_000_000, 100_099_600_000),
        (carry_base + 1680, 14, 0, 0, 1_898_999_200_000, 1_899_000_200_000),
        (304, 15, 2, 0, 100_099_600_000, 100_199_600_000),
        (304, 15, 2, 0, 100_199_600_000, 100_199_160_000),
    ]
    order = NS(reports_available=True, correction_count=0, original_fill_count=4,
        report_ids=ro([(1001, 201, 1, 401, 1, 0), (1002, 202, 1, 402, 1, 0),
                       (1003, 203, 1, 403, 1, 0), (1004, 204, 1, 404, 1, 0)], "<u8"),
        report_keys=ro([(0, 0), (1, 0), (2, 0), (2, 0)], "<u4"),
        report_times=ro([(10, 10, 10), (11, 11, 11), (12, 12, 12), (15, 15, 15)]),
        report_codes=ro([(3, 1)] * 4, "u1"), report_sides=ro([1, -1, 1, -1], "i1"),
        report_quantities=ro([(100, 100, 0, 0, 100)] * 4),
        report_fill_delta_lots=ro([100] * 4), report_fill_price_ticks=ro([10_000, 10_000, 10_000, 11_000]),
        report_fee_report_ids=ro([1001, 1002, 1003, 1004], "<u8"),
        report_fee_currencies=ro([0, 0, 2, 2], "<u4"),
        report_fee_counts=ro([400_000, 400_000, 400_000, 440_000]))
    for name, width in (("report_ids_valid", 6), ("report_keys_valid", 2),
                        ("report_codes_valid", 2), ("report_quantities_valid", 5),
                        ("report_sides_valid", 1), ("report_fill_price_valid", 1)):
        setattr(order, name, ro([True] * (4 * width), "?"))
    audit_rows = [dict(bar_id=0, source_event_id=901 + i, source_economic_at=at,
        committed_at=at, order_id=oid, reason=reason, requested_lots=100, actual_fill_lots=100,
        actual_position_lots=pos, average_entry=basis, stop_ticks=None, take_ticks=None,
        raw_stop_numerator=1 << 95, raw_take_numerator=None, level_denominator=1 << 80,
        ambiguous=False, status="IOC_COMMITTED")
        for i, (at, oid, reason, pos, basis) in enumerate(
            ((12, 203, "ENTRY", 100, 100.), (15, 204, "STOP", 0, 0.)))]
    n = NS(schema_version=1, status="COMPLETE", nav=20_012.013516,
        audit_posting_rows=13, posting_count=13, order_execution=order,
        posting_metadata=ro([(op, op, at, at, 0, c, b) for op, at, c, b, _, _ in rows]),
        posting_counts=ro([(before, after) for _, _, _, _, before, after in rows]),
        balance_keys=ro([(0, 0), (0, 1), (0, 2)], "<u4"),
        balance_counts=ro([(1_899_000_200_000, 0, 0, 0, 0, 0, 0),
                           (10_000_000, 0, 0, 0, 0, 0, 0),
                           (100_199_160_000, 0, 0, 0, 0, 0, 0)]),
        position_keys=ro([(0, 0), (0, 1)], "<u4"), position_lots=ro([-100, 0]),
        position_basis=ro([100., 0.], "<f8"), position_realized_counts=ro([0, 100_000_000]),
        position_posting_keys=ro([(302, 302, 11, 11, 0, 0),
                                  (303, 303, 12, 12, 0, 1), (304, 304, 15, 15, 0, 1)]),
        position_posting_lots=ro([(0, -100), (0, 100), (100, 0)]),
        position_posting_basis=ro([(0., 100.), (0., 100.), (100., 0.)], "<f8"),
        carry_trace=ro([(101, 1, 1, 0, 0, 0, 100_000_000_000, 100_000_000_000, 0),
                        (102, 2, 2, 0, 2, 100_000_000_000, 100_100_000_000, 100_000_000_000, 0),
                        (103, 3, 3, 0, 2, 0, 100_100_000_000, 0, 0),
                        (104, 13, 13, 0, 0, -100, 0, -100, 0),
                        (105, 14, 14, 0, 0, -100, 1_000_000, -100, 0)]),
        # MTM convention: the short perp remains open, without debt or forced flatten.
        carry_pending_events=0, carry_rejected=0, carry_shortfalls=0,
        carry_outstanding=["account0/instrument0: open lots=-100"],
        lifecycle_status="OUTSTANDING_OR_CENSORED", transfer_claims=ro(),
        reservation_metadata_u64=ro(dtype="<u8"), capital_flows=ro(), product_pending_claims=ro(),
        account_ids=ro([0], "<u4"), account_nav=ro([20_012.013516], "<f8"),
        account_nav_valid=ro([True], "?"),
        bar_controller=dict(schema_version=2, audit_budget=dict(schema_version=2, maximum_rows=131_072),
            account=0, symbol=2, instrument=1, actual_position_lots=0, average_entry=0.,
            audit_detail_status="AVAILABLE", audit_dropped=0, audit=audit_rows))
    n.observation_history = NS(schema_version=1, complete=True,
        clocks=ro([(0, 0, 0, 0), (20, 20, 20, 20)]), kinds=ro([0, 5], "u1"),
        nav=ro([20_000., 20_012.013516], "<f8"), valid=ro([True, True], "?"),
        wallet_offsets=ro([0, 0, 3]), wallet_keys=n.balance_keys, wallet_counts=n.balance_counts,
        price_offsets=ro([0, 0, 5]), price_keys=ro([(0, 0), (0, 1), (0, 2), (1, 0), (1, 1)], "<u4"),
        price_clocks=ro([(0, 0, 20)] * 5), price_revisions=ro([0] * 5, "<u8"),
        price_values=ro([1., 110., 1.01, 110., 110.], "<f8"), account_offsets=ro([0, 0, 1]),
        account_ids=ro([0], "<u4"), account_nav=ro([20_012.013516], "<f8"), account_valid=ro([True], "?"),
        position_offsets=ro([0, 0, 2]), position_keys=n.position_keys,
        position_lots=n.position_lots, position_basis=n.position_basis,
        position_value=ro([-1., np.nan], "<f8"), position_valid=ro([True, False], "?"))
    return request(), NS(native=n, exception=None, capture_errors=[])


def test_literal_complete_joint_account_reconciles_without_mutation():
    r, out = golden()
    original = out.native.posting_counts.tobytes()
    result = audit(r, out)
    assert result["financial_pass"] and result["status"] == "RECONCILED_SUPPORTED_SCOPE"
    assert not result["lifecycle_complete"]
    assert result["checks"]["lifecycle"]["expected_open_positions"] == ["account0/instrument0: open lots=-100"]
    assert result["checks"]["terminal_nav"]["nav"] == pytest.approx(20_012.013516)
    assert out.native.posting_counts.tobytes() == original
    assert out.native.bar_controller["audit"][0]["raw_stop_numerator"] == 1 << 95


@pytest.mark.parametrize("attack,match", (
    ("fee", "fill fee"), ("quantity", "cumulative fill quantity"),
    ("fx_mask", "FX/NAV validity"), ("ledger_gap", "before/after chain"),
    ("basis", "before basis"), ("realized", "lots/realized"),
    ("controller", "controller/report"), ("nav", "terminal NAV"),
    ("funding", "entitlement/payment trace"), ("conversion", "entitlement/payment trace"),
))
def test_forged_economic_witnesses_fail_closed(attack, match):
    r, out = golden()
    n, order = out.native, out.native.order_execution
    if attack == "fee":
        changed(order, "report_fee_counts", 0, 400_001)
    elif attack == "quantity":
        changed(order, "report_quantities", 4, 101)
    elif attack == "fx_mask":
        changed(n, "account_nav_valid", 0, False)
    elif attack == "ledger_gap":
        changed(n, "posting_counts", 0, 2_000_000_000_001)
    elif attack == "basis":
        changed(n, "position_posting_basis", 4, 99.)
    elif attack == "realized":
        changed(n, "position_realized_counts", 1, 100_000_001)
    elif attack == "controller":
        n.bar_controller["audit"][0]["order_id"] = 999
    elif attack == "nav":
        n.nav += 1
    elif attack == "funding":
        changed(n, "carry_trace", 4 * 9 + 6, 1_000_001)
    else:
        r = replace(r, carry_bundle=replace(r.carry_bundle, events=(
            replace(r.carry_bundle.events[0], rate="1.002"), *r.carry_bundle.events[1:])))
    with pytest.raises(AccountingMismatch, match=match):
        audit(r, out)


@pytest.mark.parametrize("field", ("exception", "capture_errors"))
def test_partial_or_capture_error_cannot_be_financial_pass(field):
    r, out = golden()
    setattr(out, field, {"message": "partial native output"} if field == "exception" else ["getter failed"])
    result = audit(r, out)
    assert not result["financial_pass"] and "partial/exception" in " ".join(result["missing"])


def test_outstanding_obligations_are_not_completion_pass():
    r, out = golden()
    out.native.carry_outstanding.append("unqualified debt claim")
    out.native.lifecycle_status = "OUTSTANDING_OR_CENSORED"
    result = audit(r, out)
    assert not result["financial_pass"]
    assert result["checks"]["lifecycle"]["status"] == "UNSUPPORTED"


def test_unsupported_units_return_explicit_partial_not_false_pass():
    r, out = golden()
    r = replace(r, instruments=(replace(r.instruments[0], quantity_quantum=".0001"), r.instruments[1]))
    result = audit(r, out)
    assert not result["financial_pass"] and "units differ" in result["checks"]["contract"]["reason"]


def test_mutable_or_wrong_dtype_storage_is_rejected():
    r, out = golden()
    out.native.posting_counts = out.native.posting_counts.copy()
    with pytest.raises(AccountingMismatch, match="immutable typed array"):
        audit(r, out)


def test_unavailable_terminal_price_cannot_be_forged_as_valid():
    r, out = golden()
    r = replace(r, fx=(*r.fx[:2], replace(r.fx[2], maximum_age_ns=19)))
    changed(out.native.observation_history, "price_clocks", 2 * 3 + 2, 19)
    with pytest.raises(AccountingMismatch, match="FX/NAV validity"):
        audit(r, out)


def test_stale_flat_instrument_mark_is_not_required_for_nav():
    r, out = golden()
    # TA is flat. Its retained mark is old but must still equal its source witness.
    r = replace(r, marks=(r.marks[0], replace(r.marks[1], maximum_age_ns=0)))
    changed(out.native.observation_history, "price_clocks", 4 * 3 + 2, 0)
    assert audit(r, out)["financial_pass"]


def test_typed_v2_audit_budget_cannot_hide_rows_or_use_bool():
    r, out = golden()
    out.native.bar_controller["audit_budget"]["maximum_rows"] = True
    with pytest.raises(AccountingMismatch, match="typed V2 audit budget"):
        audit(r, out)


def test_all_seven_opening_buckets_are_carried_without_netting_them():
    # Structural witness only: this does not certify a debt/claim lifecycle.
    r = replace(request(), opening_balances=((0, 0, (10, 20, 30, 40, 50, 60, 70)),))
    n = NS(posting_count=0, audit_posting_rows=0, posting_metadata=ro(), posting_counts=ro(),
           balance_keys=ro([(0, 0)], "<u4"), balance_counts=ro([(10, 20, 30, 40, 50, 60, 70)]))
    wallet, operations = _ledger(r, n)
    assert wallet[0] == [10, 20, 30, 40, 50, 60, 70] and not operations
    changed(n, "balance_counts", 6, 71)
    with pytest.raises(AccountingMismatch, match="terminal seven-bucket"):
        _ledger(r, n)


def test_invalid_fx_reconciles_accounting_without_claiming_available_nav():
    r, out = golden()
    r = replace(r, fx=(*r.fx[:2], replace(r.fx[2], maximum_age_ns=19)))
    n, h = out.native, out.native.observation_history
    changed(h, "price_clocks", 2 * 3 + 2, 19)
    changed(n, "account_nav_valid", 0, False)
    changed(n, "account_nav", 0, 0.)
    changed(h, "valid", 1, False)
    changed(h, "nav", 1, np.nan)
    changed(h, "account_valid", 0, False)
    changed(h, "account_nav", 0, np.nan)
    n.nav, n.status = None, "UNPRICEABLE"
    result = audit(r, out)
    assert result["financial_pass"]
    assert result["checks"]["terminal_nav"]["status"] == "RECONCILED_UNAVAILABLE"


def test_forged_flat_position_value_mask_fails():
    r, out = golden()
    changed(out.native.observation_history, "position_valid", 1, True)
    with pytest.raises(AccountingMismatch, match="position value mask"):
        audit(r, out)


def test_direct_operation_requires_source_oracle_but_keeps_ledger_check():
    r, out = golden()
    r = replace(r, operations=(FinancialOperation(701, 701, "fee", (0,), 16, 16,
                                                  fees=((0, 1, 901),)),))
    result = audit(r, out)
    assert not result["financial_pass"]
    assert result["checks"]["seven_bucket_ledger"]["status"] == "PASS"
    assert "direct financial operations" in " ".join(result["missing"])


def history_golden():
    r, out = golden()
    # time, USDT available, USDT locked, USD available, USD receivable, ETH,
    # perp lots, TA lots, independently hand-calculated NAV.
    samples = (
        (0, 2_000_000_000_000, 0, 0, 0, 0, 0, 0, 20_000.),
        (1, 1_900_000_000_000, 100_000_000_000, 0, 0, 0, 0, 0, 20_000.),
        (2, 1_900_000_000_000, 0, 0, 100_100_000_000, 0, 0, 0, 20_011.01),
        (3, 1_900_000_000_000, 0, 100_100_000_000, 0, 0, 0, 0, 20_011.01),
        (10, 1_898_999_600_000, 0, 100_100_000_000, 0, 10_000_000, 0, 0, 20_012.006),
        (11, 1_898_999_200_000, 0, 100_100_000_000, 0, 10_000_000, -100, 0, 20_011.002),
        (12, 1_898_999_200_000, 0, 100_099_600_000, 0, 10_000_000, -100, 100, 20_012.00796),
        (13, 1_898_999_200_000, 0, 100_099_600_000, 0, 10_000_000, -100, 100, 20_012.00796),
        (14, 1_899_000_200_000, 0, 100_099_600_000, 0, 10_000_000, -100, 100, 20_012.01796),
        (15, 1_899_000_200_000, 0, 100_199_160_000, 0, 10_000_000, -100, 0, 20_012.013516),
        (20, 1_899_000_200_000, 0, 100_199_160_000, 0, 10_000_000, -100, 0, 20_012.013516),
    )
    size, wallet, positions, offsets = len(samples), [], [], [0]
    for at, usdt, locked, usd, receivable, eth, perp, ta, _ in samples:
        wallet.extend(((usdt, 0, locked, 0, 0, 0, 0), (eth, 0, 0, 0, 0, 0, 0),
                       (usd, 0, 0, 0, 0, receivable, 0)))
        if at >= 11:
            positions.append(((0, 0), perp, 100., -1., True))
        if at >= 12:
            positions.append(((0, 1), ta, 100. if ta else 0., 1. if ta else np.nan, bool(ta)))
        offsets.append(len(positions))
    values = [v[-1] for v in samples]
    out.native.observation_history = NS(schema_version=1, complete=True, issues=[[] for _ in samples],
        clocks=ro([(v[0],) * 4 for v in samples]), identities=ro([(0, 0, 0)] * size, "<u8"),
        kinds=ro([0] + [4] * (size - 2) + [5], "u1"), flow_counts=ro([0] * size, "<u8"),
        nav=ro(values, "<f8"), valid=ro([True] * size, "?"),
        wallet_offsets=ro(list(range(0, size * 3 + 1, 3))),
        wallet_keys=ro([(0, 0), (0, 1), (0, 2)] * size, "<u4"), wallet_counts=ro(wallet),
        account_offsets=ro(list(range(size + 1))), account_ids=ro([0] * size, "<u4"),
        account_nav=ro(values, "<f8"), account_valid=ro([True] * size, "?"),
        position_offsets=ro(offsets), position_keys=ro([p[0] for p in positions], "<u4"),
        position_lots=ro([p[1] for p in positions]), position_basis=ro([p[2] for p in positions], "<f8"),
        position_value=ro([p[3] for p in positions], "<f8"), position_valid=ro([p[4] for p in positions], "?"),
        price_offsets=ro(list(range(0, size * 5 + 1, 5))),
        price_keys=ro([(0, 0), (0, 1), (0, 2), (1, 0), (1, 1)] * size, "<u4"),
        price_clocks=ro([(0, 0, 20)] * size * 5), price_revisions=ro([0] * size * 5, "<u8"),
        price_values=ro([1., 110., 1.01, 110., 110.] * size, "<f8"))
    r = replace(r, observation_plan=FinancialObservationPlan(opening_at=0,
        grid_times=tuple(v[0] for v in samples[1:-1]), capture_events=False, maximum_snapshots=128))
    return r, out


def test_requested_opening_grid_and_closing_nav_are_independent():
    r, out = history_golden()
    result = audit_history(r, out)
    assert result["financial_pass"] and result["valuation_complete"]
    assert result["snapshots_checked"] == 11 and result["valid_grids"] == 9


@pytest.mark.parametrize("attack,match", (("nav", "NAV snapshot 4"),
    ("wallet", "committed prefix"), ("price", "source price witness"),
    ("grid", "requested grid"), ("position_mask", "position value mask")))
def test_interim_forgery_is_not_hidden_by_correct_terminal_output(attack, match):
    r, out = history_golden()
    h = out.native.observation_history
    if attack == "nav":
        changed(h, "nav", 4, 20_013.)
    elif attack == "wallet":
        changed(h, "wallet_counts", 4 * 3 * 7, 1_898_999_600_001)
    elif attack == "price":
        changed(h, "price_values", 4 * 5 + 2, 1.)
    elif attack == "grid":
        r = replace(r, observation_plan=replace(r.observation_plan, grid_times=(1, 2, 3)))
    else:
        changed(h, "position_valid", 0, False)
    with pytest.raises(AccountingMismatch, match=match):
        audit_history(r, out)


def test_missing_source_event_observations_do_not_receive_history_pass():
    r, out = history_golden()
    r = replace(r, observation_plan=replace(r.observation_plan, capture_events=True))
    with pytest.raises(AccountingMismatch, match="missing source/controller event"):
        audit_history(r, out)


@pytest.mark.parametrize("kind,payload,economic,available,expected", (
    ("ta_bar_open_v1", (500, 0, 11_000, 0, 0, 1, 0), 0, 2_000_000, 110.),
    ("ta_bar_range_v1", (500, 0, 11_000, 12_000, 10_000, 11_500, 0),
     3_600_000_000_000, 3_600_001_000_000, 115.),
))
def test_controller_mark_uses_event_clocks_and_inherited_age_policy(kind, payload, economic, available, expected):
    # A cold typed fact checks the bridge mapping, not controller scheduling/matching.
    e = CarryEvent(901, kind, payload, economic, available, 19, 1, received_at=available)
    # Keep this mapping proof separate from the nanosecond-scale money fixture.
    from tools.q121_runtime.joint166_accounting import _update_source_price
    prices = {(1, 1): (0, 0, 9_000_000, 7, 100)}
    _update_source_price(prices, e)
    assert prices[1, 1][:4] == (economic, available, 9_000_000, 0)
    assert float(prices[1, 1][4]) == expected


def test_honest_invalid_history_reconciles_but_keeps_grid_support_unavailable():
    r, out = history_golden()
    r = replace(r, fx=(*r.fx[:2], replace(r.fx[2], maximum_age_ns=0)))
    n, h = out.native, out.native.observation_history
    for i in range(11):
        changed(h, "price_clocks", (i * 5 + 2) * 3 + 2, 0)
        if i >= 2:
            changed(h, "nav", i, np.nan)
            changed(h, "valid", i, False)
            changed(h, "account_nav", i, np.nan)
            changed(h, "account_valid", i, False)
            h.issues[i] = ["StaleFx(USD)"]
    n.nav, n.status = None, "UNPRICEABLE"
    changed(n, "account_nav", 0, 0.)
    changed(n, "account_nav_valid", 0, False)
    result = audit_history(r, out)
    assert result["financial_pass"] and result["history_pass"]
    assert not result["valuation_complete"] and result["status"] == "RECONCILED_UNAVAILABLE"
    assert result["valid_grids"] == 1 and len(result["unavailable"]) == 9


def test_controller_close_published_after_horizon_is_not_a_price_vintage():
    from tools.q121_runtime.joint166_accounting import _source_prices
    r = request()
    future = CarryEvent(901, "ta_bar_range_v1", (500, 0, 11_000, 12_000, 10_000, 11_500, 0),
                        3_600_000_000_000, 3_600_001_000_000, 19, 1, received_at=3_600_001_000_000)
    r = replace(r, carry_bundle=replace(r.carry_bundle, events=(*r.carry_bundle.events, future)))
    assert future not in _source_prices(r)


def test_equivalent_ledger_prefixes_certify_state_but_not_exact_commit_ordinal():
    from tools.q121_runtime.joint166_accounting import _equivalent_prefix
    first = (2, {0:[100, 0, 0, 0, 0, 0, 0]}, {0:[-1, 100., 0]})
    second = (4, {0:[100, 0, 0, 0, 0, 0, 0]}, {0:[-1, 100., 0]})
    selected, proof = _equivalent_prefix([first, second])
    assert selected is first and proof == dict(candidate_count=2, earliest_cursor=2,
        latest_cursor=4, exact_commit_ordinal_known=False)


@pytest.mark.parametrize("part", ("cash", "basis", "lots"))
def test_distinct_economic_states_cannot_hide_behind_prefix_ambiguity(part):
    from copy import deepcopy
    from tools.q121_runtime.joint166_accounting import _equivalent_prefix, UnsupportedAccounting
    first = (2, {0:[100, 0, 0, 0, 0, 0, 0]}, {0:[-1, 100., 0]})
    second = deepcopy((4, first[1], first[2]))
    if part == "cash": second[1][0][0] += 1
    if part == "basis": second[2][0][1] += 1e-10
    if part == "lots": second[2][0][0] -= 1
    with pytest.raises(UnsupportedAccounting, match="different economic states"):
        _equivalent_prefix([first, second])


@pytest.mark.parametrize("rows", ([], ["account0/instrument0: open lots=-101"],
                                 ["account0/instrument0: open lots=0"]))
def test_open_inventory_disclosure_must_match_independent_lots(rows):
    r, out = golden()
    out.native.carry_outstanding = rows
    with pytest.raises(AccountingMismatch, match="open-position outstanding disclosure"):
        audit(r, out)


def test_native_cannot_mark_open_inventory_as_flat_lifecycle():
    r, out = golden()
    out.native.lifecycle_status = "NO_OUTSTANDING_OBLIGATIONS"
    with pytest.raises(AccountingMismatch, match="native lifecycle disposition"):
        audit(r, out)


def test_pending_events_remain_unsupported_despite_valid_open_mtm_disclosure():
    r, out = golden()
    out.native.carry_pending_events = 1
    result = audit(r, out)
    assert not result["financial_pass"] and not result["lifecycle_complete"]
    assert result["checks"]["lifecycle"]["pending_events"] == 1
    assert result["checks"]["lifecycle"]["native_outstanding"] == out.native.carry_outstanding


def test_source_order_wrapper_passes_native_and_strict_reader(monkeypatch):
    import sys
    from tools.q121_runtime import joint166_accounting as subject
    seen, owner, r = {}, object(), request()
    def source_prices(request, native, *, read_array):
        seen.update(request=request, native=native, reader=read_array)
        return []
    monkeypatch.setitem(sys.modules, "tools.q121_runtime.joint166_price_order", NS(source_prices=source_prices))
    assert subject._source_prices(r, owner) == []
    assert seen == dict(request=r, native=owner, reader=subject._a)
