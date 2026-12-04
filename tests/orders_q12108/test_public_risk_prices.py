"""Bounded public synthetic risk-price witnesses for newly staged native wheels.

Literal oracles, not saved U04 inputs or a pilot rerun. Wheel/source qualification
and execution belong to the admitting harness; no skip or Python ledger fallback.
"""
from dataclasses import replace

import numpy as np
import pytest

from quantbt.core.financial_replay import (
    FinancialCurrency, FinancialInstrument, FinancialPrice, FinancialReplayRequest,
)
from quantbt.core.order_execution import (
    OrderExecutionBundle, OrderExecutionCommand, OrderExecutionFee,
    OrderExecutionInstrument, OrderExecutionOpportunity, OrderExecutionProfile,
    OrderExecutionScheduledCommand,
)
from quantbt.core.risk import (
    CollateralSchedule, CollateralTier, MarginParameters, RiskFrame, RiskProfile,
    RiskRequest, RiskScenario,
)
from test_public_financial_orders import endpoint


IM_REJECTION = "order risk initial deficit requires a nonreversing risk reduction"
WORKING = (1, 1, 0, 1, 1, 0, 0, 0)
REJECTED = (1, 0, 0, 0, 0, 0, 1, 0)


def _place(oid=100, **changes):
    fields = dict(command_id=oid, order_id=oid, action="place", task_id=oid,
        revision_id=1, account=0, symbol=0, side=-1, style="limit", price_ticks=10,
        tif="gtc", demand_unit="lots", demand_count=1, reduce_only=False,
        post_only=False)
    return OrderExecutionCommand(**(fields | changes))


def _scheduled(command, at):
    return OrderExecutionScheduledCommand(command=command,
        event_id=1000+command.command_id, source_id=2000+command.command_id,
        source_sequence=0, economic_at=at, available_at=at, received_at=at)


def _request(cash, *, fee_cash=0, fees=(), product="premium", lower=1,
             commands=None, opportunities=(), as_of=4):
    def price(value):
        return FinancialPrice(value, 0, 0, revision=1, maximum_age_ns=100)
    fx, marks = (price(1.0), price(1.0)), (price(10.0),)
    frame = RiskFrame(0, 0, fx, marks)
    risk = RiskRequest(frame=frame, profiles=(RiskProfile(account=0, profile_id=1,
        revision=1, effective_at=0, available_at=0, maximum_age_ns=100,
        method="scenario", collateral=tuple(CollateralSchedule(currency,
            (CollateralTier(None, 1.0),)) for currency in (0, 1)),
        margin=MarginParameters(1.0, 0.5)),), scenarios=(RiskScenario(1,
            replace(frame, marks=(price(30.0),)), (1.0, 1.0)),))
    binding = OrderExecutionInstrument(symbol=0, definition_revision=1,
        kind="position", instrument=0, price_quantum="1", quantity_quantum="1",
        minimum_lots=1, maximum_lots=10, minimum_quote_notional_count=0,
        lower_price_ticks=lower, upper_price_ticks=1000,
        maker_fees=fees, taker_fees=fees)
    bundle = OrderExecutionBundle(profile=OrderExecutionProfile(revision=1,
        maximum_orders=8, maximum_reports_per_order=16, maximum_commands_per_callback=8,
        submit_latency_ns=0, cancel_latency_ns=0, amend_latency_ns=0,
        feedback_latency_ns=0), instruments=(binding,), initial_risk=risk,
        scheduled_commands=(_scheduled(_place(), 1),) if commands is None else commands,
        opportunities=opportunities)
    return FinancialReplayRequest(accounts=(0,), currencies=(FinancialCurrency("0.01"),)*2,
        operations=(), as_of=as_of, reporting_currency=0, fx=fx, marks=marks,
        instruments=(FinancialInstrument(0, "1", product=product,
            price_domain="nonnegative"),), opening_balances=(
            (0, 0, (cash, 0, 0, 0, 0, 0, 0)),
            (0, 1, (fee_cash, 0, 0, 0, 0, 0, 0))),
        retention="audit", admission="model_proposal", order_bundle=bundle)


def _run(request):
    result = endpoint("orders").simulate(financial_request=request)
    assert result.metadata["backend"] == "rust"
    assert result.metadata["financial_contract"] == "native_currency_v1"
    assert result.metadata["callback_invocations"] == 0
    assert result.native.status == "COMPLETE"
    output = result.native.order_execution
    assert output.reports_available and not output.callback_failed
    for name, dtype, width, _columns in output.array_schema:
        array = getattr(output, name)
        if array is not None:
            assert str(array.dtype) == dtype and array.size % width == 0
            assert not array.flags.writeable
    return result


def _reports(result, expected):
    output = result.native.order_execution
    assert output.report_ids_valid.reshape(-1, 6)[:, :5].all()
    assert output.report_keys_valid.all() and output.report_quantities_valid.all()
    assert output.report_codes_valid.reshape(-1, 2)[:, 0].all()
    assert output.report_sides_valid.all()
    assert output.report_sides.tolist() == [-1]*len(expected)
    # Retained schema: order/command/revision, kind, three clocks, five counts.
    rows = [(int(ids[1]), int(ids[3]), int(ids[4]), int(code[0]),
        tuple(map(int, times)), tuple(map(int, quantities)), reason)
        for ids, code, times, quantities, reason in zip(
            output.report_ids.reshape(-1, 6), output.report_codes.reshape(-1, 2),
            output.report_times.reshape(-1, 3), output.report_quantities.reshape(-1, 5),
            output.report_reasons, strict=True)]
    assert rows == expected
    assert output.report_count == len(expected)
    assert output.original_fill_count == sum(row[3] == 3 for row in expected)
    assert output.rejected_count == sum(row[3] == 2 for row in expected)
    assert output.correction_count == 0


def _order(result, oid, quantities, *, terminal=None, count=1, unit=0, style=1):
    output = result.native.order_execution
    indices = np.flatnonzero(output.order_ids.reshape(-1, 6)[:, 0] == oid)
    assert len(indices) == 1
    index = int(indices[0])
    assert output.order_ids_valid.reshape(-1, 6)[index, :3].all()
    assert output.order_ids.reshape(-1, 6)[index, :3].tolist() == [oid, oid, 1]
    assert not output.order_ids_valid.reshape(-1, 6)[index, 4]
    assert output.order_quantities_valid.reshape(-1, 8)[index].all()
    assert tuple(map(int, output.order_quantities.reshape(-1, 8)[index])) == quantities
    codes = output.order_codes.reshape(-1, 6)[index]
    valid = output.order_codes_valid.reshape(-1, 6)[index]
    assert valid[:5].all()
    assert codes[:5].tolist() == [unit, style, 0, 2 if terminal is None else 4, 0]
    assert bool(valid[5]) is (terminal is not None)
    if terminal is not None:
        assert int(codes[5]) == terminal
    assert output.order_terms.reshape(-1, 2)[index].tolist() == [count, 10 if style else 0]
    assert output.order_terms_valid.reshape(-1, 2)[index].tolist() == [True, bool(style)]
    assert output.order_sides[index] == -1
    assert output.order_flags.reshape(-1, 2)[index].tolist() == [False, False]


def _account(result, cash, fee_cash, *, reserved_fee=0, lots=(), basis=(), nav):
    native = result.native
    balances = {tuple(map(int, key)): tuple(map(int, counts)) for key, counts in zip(
        native.balance_keys.reshape(-1, 2), native.balance_counts.reshape(-1, 7),
        strict=True)}
    assert balances == {(0, 0): (cash, 0, 0, 0, 0, 0, 0),
        (0, 1): (fee_cash, reserved_fee, 0, 0, 0, 0, 0)}
    assert native.position_keys.tolist() == ([0, 0] if lots else [])
    assert native.position_lots.tolist() == list(lots)
    assert native.position_basis.tolist() == list(basis)
    assert native.position_realized_counts.tolist() == [0]*len(lots)
    assert native.capital_flows.size == native.transfer_claims.size == 0
    assert result.nav == pytest.approx(nav, rel=1e-12, abs=1e-8)


def _no_reserve(result):
    output = result.native.order_execution
    assert output.reserve_ids.size == output.reserve_counts.size == 0
    assert not output.order_ids_valid.reshape(-1, 6)[:, 3].any()
    assert result.native.reservation_metadata_u64.size == 0
    assert result.native.reservation_resources.size == 0


def _no_posting(result):
    native, output = result.native, result.native.order_execution
    assert native.accepted_operations == native.posting_count == native.audit_posting_rows == 0
    assert native.posting_metadata.size == native.posting_counts.size == 0
    assert native.position_posting_keys.size == native.position_posting_lots.size == 0
    assert output.original_fill_count == 0
    assert not output.report_fill_delta_lots.any() and not output.report_fill_price_valid.any()
    assert output.report_fee_report_ids.size == output.report_fee_counts.size == 0
    assert output.fee_volume_keys.size == output.fee_volume_counts.size == 0


@pytest.mark.parametrize("cash,kind,quantities,reason", (
    (1900, 2, REJECTED, IM_REJECTION), (2000, 1, WORKING, None),
), ids=("cash19-reject", "cash20-admit"))
def test_premium_sell_limit10_band1_to1000_has_exact_admission_boundary(
        cash, kind, quantities, reason):
    # Independent units: premium10 - mark10 = 0 NAV change; shock30 loses20.
    # IM20/MM10 remain unchanged: cash19 has deficit1, cash20 has deficit0.
    result = _run(_request(cash))
    _reports(result, [(100, 100, 1, kind, (1, 1, 1),
        (0, 0, 0, 1, 0) if kind == 2 else (1, 0, 1, 0, 0), reason)])
    _order(result, 100, quantities, terminal=1 if kind == 2 else None)
    _account(result, cash, 0, nav=19 if kind == 2 else 20)
    _no_posting(result)
    _no_reserve(result)


@pytest.mark.parametrize("cash,kind,quantities,reason", (
    (3900, 2, REJECTED, IM_REJECTION), (4000, 1, WORKING, None),
), ids=("joint-cash39-reject", "joint-cash40-admit"))
def test_joint_pending_sells_use_lower_completion_price_not_upper_proceeds(
        cash, kind, quantities, reason):
    # Two premiums20 offset two marked liabilities20; scenario loss40, MM20.
    commands = (_scheduled(_place(), 1), _scheduled(_place(101), 2))
    result = _run(_request(cash, commands=commands))
    _reports(result, [(100, 100, 1, 1, (1, 1, 1), (1, 0, 1, 0, 0), None),
        (101, 101, 1, kind, (2, 2, 2),
            (0, 0, 0, 1, 0) if kind == 2 else (1, 0, 1, 0, 0), reason)])
    _order(result, 100, WORKING)
    _order(result, 101, quantities, terminal=1 if kind == 2 else None)
    _account(result, cash, 0, nav=39 if kind == 2 else 40)
    _no_posting(result)
    _no_reserve(result)


def test_rejected_total_amend_retains_revision_and_native_per_lot_fee_reserve():
    fee = OrderExecutionFee(currency=1, basis="native_per_lot", rate="0.05", minimum_count=0)
    amend = OrderExecutionCommand(command_id=101, order_id=100, action="amend",
        revision_id=2, demand_unit="lots", demand_count=2)
    request = _request(2000, fee_cash=10, fees=(fee,),
        commands=(_scheduled(_place(), 1), _scheduled(amend, 2)))
    before = _run(replace(request, as_of=1))
    after = _run(replace(request, as_of=2))
    accepted = (100, 100, 1, 1, (1, 1, 1), (1, 0, 1, 0, 0), None)
    _reports(before, [accepted])
    _reports(after, [accepted,
        (100, 101, 1, 2, (2, 2, 2), (1, 0, 1, 0, 0), IM_REJECTION)])
    # One fee costs5 native counts, not five USD. Two lots need IM40, not20.
    for result in (before, after):
        _order(result, 100, WORKING)
        _account(result, 2000, 5, reserved_fee=5, nav=20.10)
        output = result.native.order_execution
        assert output.reserve_ids_valid.tolist() == [True, True]
        token = int(output.reserve_ids.reshape(-1, 2)[0, 1])
        assert output.reserve_ids.reshape(-1, 2)[0, 0] == 100
        assert output.reserve_currencies.tolist() == [1]
        assert output.reserve_counts.tolist() == [5]
        assert output.order_ids_valid.reshape(-1, 6)[0, 3]
        assert int(output.order_ids.reshape(-1, 6)[0, 3]) == token
        assert result.native.reservation_metadata_u64.reshape(-1, 4).tolist() == [[token, 0, 100, 0]]
        assert result.native.reservation_resources.reshape(-1, 3).tolist() == [[token, 1, 5]]
        assert not output.report_fill_delta_lots.any()
        assert not output.report_fill_price_valid.any()
        assert output.report_fee_counts.size == output.fee_volume_counts.size == 0
    for name in ("balance_keys", "balance_counts", "position_keys", "position_lots",
            "position_basis", "reservation_metadata_u64", "reservation_resources",
            "posting_metadata", "posting_counts", "position_posting_keys"):
        np.testing.assert_array_equal(getattr(before.native, name), getattr(after.native, name))
    assert before.native.accepted_operations == after.native.accepted_operations == 1
    assert before.native.posting_count == after.native.posting_count
    for name in ("order_ids", "order_ids_valid", "order_terms", "order_quantities",
            "order_codes", "order_codes_valid", "reserve_ids", "reserve_counts"):
        np.testing.assert_array_equal(getattr(before.native.order_execution, name),
            getattr(after.native.order_execution, name))


def test_common_premium_quote_fee_uses_completion10_then_actual12_and_charges_once():
    fee = OrderExecutionFee(currency=0, basis="quote_notional", rate="0.01", minimum_count=0)
    opportunity = OrderExecutionOpportunity(event_id=9000, source_id=9000,
        source_sequence=0, economic_at=3, available_at=3, received_at=3,
        liquidity_id=9000, symbol=0, side=-1, price_ticks=12, lots=1,
        role="taker", maximum_age_ns=0)
    request = _request(2010, fees=(fee,), opportunities=(opportunity,))
    before = _run(replace(request, as_of=1))
    accepted = (100, 100, 1, 1, (1, 1, 1), (1, 0, 1, 0, 0), None)
    _reports(before, [accepted])
    _order(before, 100, WORKING)
    _account(before, 2010, 0, nav=20.10)
    _no_posting(before)
    _no_reserve(before)
    # Completion10: cash20.10 +10 -.10 -mark10 =20, exactly IM20/MM10.
    # Upper1000 bounds fee10 but its proceeds offset it; no cash token is due.
    risk = request.order_bundle.initial_risk
    terminal_risk = replace(risk, frame=replace(risk.frame, as_of=4),
        scenarios=tuple(replace(row, frame=replace(row.frame, as_of=4)) for row in risk.scenarios))
    result = _run(replace(request, risk_request=terminal_risk))
    _reports(result, [accepted,
        (100, 100, 1, 3, (3, 3, 3), (1, 1, 0, 0, 1), None)])
    _order(result, 100, (1, 1, 1, 0, 0, 0, 0, 1), terminal=0)
    _account(result, 3198, 0, lots=(-1,), basis=(12.0,), nav=21.98)
    _no_reserve(result)
    output, native = result.native.order_execution, result.native
    assert output.report_fill_delta_lots.tolist() == [0, 1]
    assert output.report_fill_price_valid.tolist() == [False, True]
    assert output.report_fill_price_ticks.tolist() == [0, 12]
    assert output.report_fee_report_ids.tolist() == [int(output.report_ids.reshape(-1, 6)[1, 0])]
    assert output.report_fee_currencies.tolist() == [0]
    assert output.report_fee_counts.tolist() == [12]
    assert output.fee_volume_counts.size == 0
    assert native.accepted_operations == 1
    assert native.posting_metadata.reshape(-1, 7)[:, 2:].tolist() == [[3, 3, 0, 0, 0]]*2
    assert native.posting_counts.reshape(-1, 2).tolist() == [[2010, 3210], [3210, 3198]]
    assert native.position_posting_lots.tolist() == [0, -1]
    assert native.position_posting_basis.tolist() == [0.0, 12.0]
    assert native.risk_unit_keys.tolist() == [0] and native.risk_unit_valid.all()
    assert native.risk_unit_values.tolist() == pytest.approx(
        [21.98, 21.98, 10, 20, 10, 0, 0, 0], rel=1e-12, abs=1e-8)


@pytest.mark.parametrize("case,reason", (
    ("third_currency_notional", "SELL risk repricing with price-dependent third-currency fees unsupported"),
    ("linear_notional", "linear fee witness requires configured gross risk"),
    ("market_missing_lower", "UNBOUNDED_SELL_RISK_PRICE"),
    ("quote_sell", "SELL risk repricing requires fixed-lot demand"),
))
def test_unsupported_sell_repricing_rejects_explicitly_before_commitment(case, reason):
    changes, fees, product, lower, count, unit, style = {}, (), "premium", 1, 1, 0, 1
    if case in ("third_currency_notional", "linear_notional"):
        fees = (OrderExecutionFee(currency=1 if case == "third_currency_notional" else 0,
            basis="quote_notional", rate="0.01", minimum_count=0),)
        if case == "linear_notional":
            # This fixture deliberately uses Scenario, not the newly proved
            # Gross/unit-collateral linear fee envelope. Keep it unsupported.
            product = "linear"
    elif case == "market_missing_lower":
        changes, lower, style = dict(style="market", price_ticks=None), None, 0
    else:
        assert case == "quote_sell"
        count, unit = 100000, 1  # USD1000 sizes to one lot at upper1000.
        changes = dict(demand_unit="quote_notional", demand_count=count)
    # Ample funded currencies prevent a liquidity failure from masking support.
    result = _run(_request(10000, fee_cash=100000, fees=fees, product=product,
        lower=lower, commands=(_scheduled(_place(**changes), 1),)))
    _reports(result, [(100, 100, 1, 2, (1, 1, 1), (0, 0, 0, count, 0), reason)])
    _order(result, 100, (count, 0, 0, 0, 0, 0, count, 0), terminal=1,
        count=count, unit=unit, style=style)
    _account(result, 10000, 100000, nav=1100)
    _no_posting(result)
    _no_reserve(result)


def _linear_gross_fee_request(cash, *, opportunities=()):
    fee = OrderExecutionFee(currency=0, basis="quote_notional", rate="0.01", minimum_count=0)
    request = _request(cash, fees=(fee,), product="linear", opportunities=opportunities)
    initial = request.order_bundle.initial_risk
    gross = replace(initial, profiles=(replace(initial.profiles[0], method="gross"),),
        scenarios=())
    return replace(request, order_bundle=replace(request.order_bundle, initial_risk=gross),
        risk_request=replace(gross, frame=replace(gross.frame, as_of=4)))


def test_linear_gross_fee_projection_rejects_below_joint_price_fee_boundary():
    # SELL1@10 has gross IM10; upper1000 bounds fee10, without notional cash.
    # Cash19.99 - fee10 leaves9.99, so a lower-price fee0.10 is not sufficient.
    result = _run(_linear_gross_fee_request(1999))
    _reports(result, [(100, 100, 1, 2, (1, 1, 1), (0, 0, 0, 1, 0), IM_REJECTION)])
    _order(result, 100, REJECTED, terminal=1)
    _account(result, 1999, 0, nav=19.99)
    _no_posting(result)
    _no_reserve(result)


def test_linear_gross_fee_projection_never_becomes_a_posted_or_reported_fee():
    opportunity = OrderExecutionOpportunity(event_id=9001, source_id=9001,
        source_sequence=0, economic_at=3, available_at=3, received_at=3,
        liquidity_id=9001, symbol=0, side=-1, price_ticks=12, lots=1,
        role="taker", maximum_age_ns=0)
    result = _run(_linear_gross_fee_request(2000, opportunities=(opportunity,)))
    _reports(result, [(100, 100, 1, 1, (1, 1, 1), (1, 0, 1, 0, 0), None),
        (100, 100, 1, 3, (3, 3, 3), (1, 1, 0, 0, 1), None)])
    _order(result, 100, (1, 1, 1, 0, 0, 0, 0, 1), terminal=0)
    # Only actual12 posts fee0.12: cash19.88 + UPL(12-10)=21.88.
    _account(result, 1988, 0, lots=(-1,), basis=(12.0,), nav=21.88)
    _no_reserve(result)
    output = result.native.order_execution
    assert output.report_fill_price_ticks.tolist() == [0, 12]
    assert output.report_fee_counts.tolist() == [12]
    assert output.report_fee_currencies.tolist() == [0]
    assert output.fee_volume_counts.size == 0
    assert result.native.risk_unit_values.tolist() == pytest.approx(
        [21.88, 21.88, 10, 10, 5, 0, 0, 0], rel=1e-12, abs=1e-8)
