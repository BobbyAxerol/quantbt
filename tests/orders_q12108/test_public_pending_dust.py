"""Bounded public synthetic matcher witnesses, authored for exact native staging.

No saved market/pilot inputs, recorded fills, implicit borrowing or test skips.
The qualification harness owns wheel RECORD/origin checks and execution. These
tests alone do not certify an artifact or rehabilitate the five old pilot intents.
Opportunity and depth requests are separate: their public schemas forbid mixing.
"""
from dataclasses import replace

import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.financial_replay import (
    FinancialCurrency, FinancialOperation, FinancialPrice, FinancialReplayRequest,
)
from quantbt.core.liquidity_execution import (
    LiquidityExecutionBundle, LiquidityExecutionEvent, LiquidityExecutionLevel,
    LiquidityExecutionProfile,
)
from quantbt.core.order_execution import (
    OrderExecutionBundle, OrderExecutionCommand, OrderExecutionFee,
    OrderExecutionInstrument, OrderExecutionOpportunity, OrderExecutionProfile,
    OrderExecutionScheduledCommand,
)
from quantbt.core.order_execution_rules import (
    OrderExecutionDefinition, OrderExecutionFeeProfile, OrderExecutionFeeSchedule,
    OrderExecutionFeeTier,
)
from quantbt.core.risk import (
    CollateralSchedule, CollateralTier, MarginParameters, RiskFrame, RiskProfile,
    RiskRequest,
)


def _fees(rate):
    return (OrderExecutionFee(currency=0, basis="quote_notional", rate=rate,
        minimum_count=0),)


def _fee_profile(rate, later_rate=None):
    def schedule(revision, at, value):
        return OrderExecutionFeeSchedule(revision=revision, effective_at=at,
            available_at=at, tiers=(OrderExecutionFeeTier(minimum_committed_count=0,
                maker_fees=_fees(value), taker_fees=_fees(value)),))
    schedules = (schedule(1, 0, rate),)
    if later_rate is not None:
        schedules += (schedule(2, 25, later_rate),)
    return OrderExecutionFeeProfile(account=0, currency=0, opening_volume_count=17,
        schedules=schedules)


def _place(cid, oid, *, symbol=0, unit="lots", count=1):
    # Market GTC deliberately retains the frozen upper reserve price100 while
    # ordinary opportunities or fresh depth may execute at the lower price1.
    return OrderExecutionCommand(command_id=cid, order_id=oid, action="place",
        task_id=oid, revision_id=1, account=0, symbol=symbol, side=1,
        style="market", tif="gtc", demand_unit=unit, demand_count=count,
        reduce_only=False, post_only=False)


def _scheduled(command, at):
    return OrderExecutionScheduledCommand(command=command, event_id=100+command.command_id,
        source_id=100+command.command_id, source_sequence=0, economic_at=at,
        available_at=at, received_at=at)


def _opportunity(eid, at, symbol, price, lots):
    return OrderExecutionOpportunity(event_id=eid, source_id=200+eid, source_sequence=0,
        economic_at=at, available_at=at, received_at=at, liquidity_id=eid,
        symbol=symbol, side=1, price_ticks=price, lots=lots, role="taker",
        maximum_age_ns=0)


def _book(eid, at, symbol, price, lots, *, sequence=1, previous=None):
    return LiquidityExecutionEvent(event_id=eid, source_id=700+symbol,
        source_sequence=sequence, economic_at=at, available_at=at, received_at=at,
        symbol=symbol, epoch=1, sequence=sequence, previous_sequence=previous,
        kind="snapshot" if previous is None else "absolute",
        levels=(LiquidityExecutionLevel(side=-1, price_ticks=price, lots=lots),))


def _market_rows(matcher, first_lots, later_lots):
    if matcher == "opportunity":
        return (
            _opportunity(1001, 10, 0, 1, first_lots),
            _opportunity(1002, 20, 1, 100, 1),
            _opportunity(1003, 30, 0, 1, later_lots),
        ), None
    assert matcher == "depth"
    # Absolute quantity increases by exactly later_lots. A repeated snapshot
    # would NOT replenish the already consumed first_lots.
    events = (
        _book(1001, 10, 0, 1, first_lots),
        _book(1002, 20, 1, 100, 1),
        _book(1003, 30, 0, 1, first_lots+later_lots, sequence=2, previous=1),
    )
    return (), LiquidityExecutionBundle(profile=LiquidityExecutionProfile(
        revision=1, model_id=1, fidelity="synthetic", maximum_age_ns=100,
        maximum_levels=4), events=events)


def _request(matcher, *, unit="quote_notional", fee=False, later_lots=1,
             risk_age=1000, operations=(), extra_commands=(), as_of=40):
    rate = "0.01" if fee else "0"
    first_lots = 989 if fee and unit == "quote_fee_inclusive" else 999
    opportunities, liquidity = _market_rows(matcher, first_lots, later_lots)
    fx = tuple(FinancialPrice(value, 0, 0, maximum_age_ns=1000)
        for value in (1.0, 1.0, 100.0))
    risk = RiskRequest(frame=RiskFrame(0, 0,
        tuple(replace(price, maximum_age_ns=risk_age) for price in fx), ()),
        profiles=(RiskProfile(account=0, profile_id=1, revision=1, effective_at=0,
            available_at=0, maximum_age_ns=1000, method="gross",
            collateral=tuple(CollateralSchedule(currency, (CollateralTier(None, 1.0),))
                for currency in (0, 1, 2)), margin=MarginParameters(0.1, 0.005)),))
    bindings = tuple(OrderExecutionInstrument(symbol=symbol, definition_revision=1,
        kind="spot", base=symbol+1, quote=0, price_quantum="1", quantity_quantum="1",
        minimum_lots=1, maximum_lots=10000, minimum_quote_notional_count=0,
        lower_price_ticks=1, upper_price_ticks=100,
        maker_fees=_fees(rate), taker_fees=_fees(rate)) for symbol in (0, 1))
    bundle = OrderExecutionBundle(profile=OrderExecutionProfile(revision=1,
        maximum_orders=8, maximum_reports_per_order=32, maximum_commands_per_callback=4,
        submit_latency_ns=0, cancel_latency_ns=2, amend_latency_ns=0, feedback_latency_ns=0),
        instruments=bindings, scheduled_commands=(
            _scheduled(_place(1, 1, unit=unit, count=1000), 0),
            _scheduled(_place(2, 2, symbol=1), 1),
        )+extra_commands, opportunities=opportunities, liquidity_bundle=liquidity,
        fee_profiles=(_fee_profile(rate),), initial_risk=risk)
    return FinancialReplayRequest(accounts=(0,),
        currencies=(FinancialCurrency("1"),)*3, operations=operations,
        as_of=as_of, reporting_currency=0, fx=fx, marks=(),
        opening_balances=((0, 0, (3000, 0, 0, 0, 0, 0, 0)),),
        retention="audit", admission="model_proposal", order_bundle=bundle)


def _run(request):
    endpoint = QuantBTEndpoint.event_driven(input_mode="orders", profile="audit",
        backend="rust", accounting_backend="native_currency_v1")
    result = endpoint.simulate(financial_request=request)
    assert result.metadata["backend"] == "rust"
    return result


def _fills(result):
    output = result.native.order_execution
    fees = {}
    for rid, currency, count in zip(output.report_fee_report_ids,
            output.report_fee_currencies, output.report_fee_counts, strict=True):
        assert int(currency) == 0
        fees[int(rid)] = fees.get(int(rid), 0)+int(count)
    return [(int(time[0]), int(ids[1]), int(price), int(lots), fees.get(int(ids[0]), 0))
        for ids, time, code, price, lots in zip(output.report_ids.reshape(-1, 6),
            output.report_times.reshape(-1, 3), output.report_codes.reshape(-1, 2),
            output.report_fill_price_ticks, output.report_fill_delta_lots, strict=True)
        if code[0] == 3]


def _quantity(result, oid):
    output = result.native.order_execution
    matches = [(row, valid) for ids, row, valid in zip(output.order_ids.reshape(-1, 6),
        output.order_quantities.reshape(-1, 8), output.order_quantities_valid.reshape(-1, 8),
        strict=True) if int(ids[0]) == oid]
    assert len(matches) == 1
    row, valid = matches[0]
    assert valid.all()
    return tuple(map(int, row))


def _money(result, *, cash, base, other, fees, volume):
    rows = {tuple(map(int, key)): tuple(map(int, counts)) for key, counts in zip(
        result.native.balance_keys.reshape(-1, 2), result.native.balance_counts.reshape(-1, 7),
        strict=True)}
    for currency, expected in enumerate((cash, base, other)):
        assert rows.get((0, currency), (0,)*7) == (expected, 0, 0, 0, 0, 0, 0)
    assert set(rows) <= {(0, 0), (0, 1), (0, 2)}
    assert result.native.position_lots.size == 0
    assert result.native.reservation_resources.size == 0
    output = result.native.order_execution
    assert output.reserve_counts.size == 0
    assert output.fee_volume_keys.tolist() == [0, 0]
    assert output.fee_volume_counts.tolist() == [volume]
    assert sum(map(int, output.report_fee_counts)) == fees
    assert result.nav == cash+base+100*other
    assert output.original_fill_count == len(_fills(result))
    for name, _dtype, _width, _columns in output.array_schema:
        array = getattr(output, name)
        if array is not None:
            assert not array.flags.writeable


def _consumed(result):
    book = result.native.order_execution.liquidity
    return dict(zip(book.counter_names, map(int, book.counters), strict=True))["lots_consumed"]


def _remaining_base_depth(result):
    book = result.native.order_execution.liquidity
    rows = [int(values[3]) for key, side, values, valid in zip(
        book.level_keys.reshape(-1, 3), book.level_sides, book.level_values.reshape(-1, 5),
        book.level_valid, strict=True) if int(key[0]) == 0 and int(side) == -1
        and int(values[0]) == 1 and bool(valid)]
    assert len(rows) == 1
    return rows[0]


@pytest.mark.parametrize("matcher", ("opportunity", "depth"))
@pytest.mark.parametrize("unit", ("quote_notional", "quote_fee_inclusive"))
def test_pending_reserve_zero_does_not_block_other_fill_or_become_permanent_exemption(matcher, unit):
    result = _run(_request(matcher, unit=unit))
    # Independent USD/base integer oracle:999+100+1 spent; no credit/fee/rounding.
    assert _fills(result) == [(10, 1, 1, 999, 0), (20, 2, 100, 1, 0), (30, 1, 1, 1, 0)]
    assert _quantity(result, 1) == (1000, 1000, 1000, 0, 0, 0, 0, 1000)
    assert _quantity(result, 2) == (1, 1, 1, 0, 0, 0, 0, 1)
    assert result.native.order_execution.rejected_count == 0
    _money(result, cash=1900, base=1000, other=1, fees=0, volume=1117)
    if matcher == "depth":
        assert _consumed(result) == 1001
        assert _remaining_base_depth(result) == 0


@pytest.mark.parametrize("matcher", ("opportunity", "depth"))
@pytest.mark.parametrize("unit,first,cash,base,volume", (
    ("quote_notional", 999, 1889, 1000, 1117),
    ("quote_fee_inclusive", 989, 1899, 990, 1107),
))
def test_real_fees_and_populated_volume_keep_notional_and_fee_inclusive_budgets_distinct(
        matcher, unit, first, cash, base, volume):
    result = _run(_request(matcher, unit=unit, fee=True))
    # Half-even:999*.01->10;989*.01->10;100*.01->1;1*.01->0.
    assert _fills(result) == [(10, 1, 1, first, 10), (20, 2, 100, 1, 1), (30, 1, 1, 1, 0)]
    assert _quantity(result, 1) == (1000, 1000, 1000, 0, 0, 0, 0, base)
    _money(result, cash=cash, base=base, other=1, fees=11, volume=volume)
    assert result.nav == 2989
    if matcher == "depth":
        assert _consumed(result) == base+1


@pytest.mark.parametrize("matcher", ("opportunity", "depth"))
def test_first_fill_releases_only_its_reserve_and_preserves_the_other_orders_token(matcher):
    request = _request(matcher)
    accepted = _run(replace(request, as_of=5))
    partial = _run(replace(request, as_of=15))
    for result, cash_counts, reserves, volume in (
            (accepted, (1900, 1100, 0, 0, 0, 0, 0), {1: 1000, 2: 100}, 17),
            (partial, (1901, 100, 0, 0, 0, 0, 0), {2: 100}, 1016)):
        output = result.native.order_execution
        balances = {tuple(map(int, key)): tuple(map(int, row)) for key, row in zip(
            result.native.balance_keys.reshape(-1, 2), result.native.balance_counts.reshape(-1, 7),
            strict=True)}
        assert balances[(0, 0)] == cash_counts
        actual_reserves = {int(ids[0]): int(count) for ids, currency, count in zip(
            output.reserve_ids.reshape(-1, 2), output.reserve_currencies,
            output.reserve_counts, strict=True) if int(currency) == 0}
        assert actual_reserves == reserves
        assert output.fee_volume_counts.tolist() == [volume]
        assert all(row[3:] == (0, 0, 0, 0) for row in balances.values())
    token = lambda result: next(int(ids[1]) for ids in
        result.native.order_execution.reserve_ids.reshape(-1, 2) if int(ids[0]) == 2)
    assert token(accepted) == token(partial)
    assert _fills(accepted) == []
    assert _fills(partial) == [(10, 1, 1, 999, 0)]
    assert _quantity(partial, 1) == (1000, 1000, 999, 1, 1, 0, 0, 999)
    assert partial.native.order_execution.rejected_count == 0
    if matcher == "depth":
        assert _consumed(partial) == 999


@pytest.mark.parametrize("matcher", ("opportunity", "depth"))
def test_dust_is_working_without_a_fabricated_reserve_and_cancel_clock_remains_real(matcher):
    cancel = _scheduled(OrderExecutionCommand(command_id=3, order_id=1, action="cancel"), 25)
    request = _request(matcher, extra_commands=(cancel,))
    pending = _run(replace(request, as_of=26))
    assert _quantity(pending, 1) == (1000, 1000, 999, 1, 1, 0, 0, 999)
    _money(pending, cash=1901, base=999, other=1, fees=0, volume=1116)
    result = _run(request)
    assert _fills(result) == [(10, 1, 1, 999, 0), (20, 2, 100, 1, 0)]
    assert _quantity(result, 1) == (1000, 1000, 999, 1, 0, 0, 1, 999)
    output = result.native.order_execution
    canceled = [tuple(map(int, time)) for ids, code, time in zip(
        output.report_ids.reshape(-1, 6), output.report_codes.reshape(-1, 2),
        output.report_times.reshape(-1, 3), strict=True) if ids[1] == 1 and code[0] == 7]
    assert canceled == [(27, 27, 27)]
    _money(result, cash=1901, base=999, other=1, fees=0, volume=1116)
    if matcher == "depth":
        assert _consumed(result) == 1000


@pytest.mark.parametrize("matcher", ("opportunity", "depth"))
def test_amend_total_rechecks_and_reserves_new_work_not_the_old_dust_budget(matcher):
    amend = _scheduled(OrderExecutionCommand(command_id=3, order_id=1, action="amend",
        revision_id=2, demand_unit="quote_notional", demand_count=2000), 25)
    request = _request(matcher, extra_commands=(amend,), later_lots=1001)
    pending = _run(replace(request, as_of=26))
    assert _quantity(pending, 1) == (1000, 2000, 999, 1001, 1001, 0, 0, 999)
    assert pending.native.order_execution.reserve_counts.tolist() == [1000]
    assert pending.native.order_execution.reserve_currencies.tolist() == [0]
    result = _run(request)
    assert _fills(result) == [(10, 1, 1, 999, 0), (20, 2, 100, 1, 0), (30, 1, 1, 1001, 0)]
    assert _quantity(result, 1) == (1000, 2000, 2000, 0, 0, 0, 0, 2000)
    _money(result, cash=900, base=2000, other=1, fees=0, volume=2117)
    if matcher == "depth":
        assert _consumed(result) == 2001


@pytest.mark.parametrize("matcher", ("opportunity", "depth"))
@pytest.mark.parametrize("failure", ("stale_risk", "cash"))
def test_repriced_dust_still_needs_current_risk_and_cash_without_ghost_fill_or_depth(matcher, failure):
    # The committed withdrawal is explicit, not invented credit or a fake fill:
    # after999+100 spent, withdraw the remaining1901 before the new opportunity.
    withdrawal = FinancialOperation(8000, 8000, "capital", (0, -1, 0, 1901), 25, 25)
    request = _request(matcher, risk_age=25 if failure == "stale_risk" else 1000,
        operations=(withdrawal,) if failure == "cash" else ())
    result = _run(request)
    assert _fills(result) == [(10, 1, 1, 999, 0), (20, 2, 100, 1, 0)]
    assert _quantity(result, 1) == (1000, 1000, 999, 1, 0, 0, 1, 999)
    reasons = result.native.order_execution.report_reasons
    if failure == "stale_risk":
        assert "order risk valuation/profile unavailable" in reasons
    else:
        assert ("INSUFFICIENT_NATIVE_CURRENCY" in reasons
            or "order risk introduces native currency shortfall" in reasons)
    _money(result, cash=0 if failure == "cash" else 1901,
        base=999, other=1, fees=0, volume=1116)
    if matcher == "depth":
        assert _consumed(result) == 1000  # New one-lot book increment is NOT consumed.
        assert _remaining_base_depth(result) == 1


@pytest.mark.parametrize("matcher", ("opportunity", "depth"))
def test_changed_fee_schedule_is_reselected_and_failed_dust_never_earns_fee_volume(matcher):
    request = _request(matcher, unit="quote_fee_inclusive", fee=True,
        extra_commands=(_scheduled(_place(3, 3, symbol=1), 26),))
    bundle = replace(request.order_bundle, fee_profiles=(_fee_profile("0.01", "1"),))
    if matcher == "opportunity":
        bundle = replace(bundle, opportunities=bundle.opportunities+(
            _opportunity(1004, 35, 1, 100, 1),))
    else:
        liquidity = bundle.liquidity_bundle
        bundle = replace(bundle, liquidity_bundle=replace(liquidity,
            events=liquidity.events+(_book(1004, 35, 1, 100, 2, sequence=2, previous=1),)))
    result = _run(replace(request, order_bundle=bundle))
    #989+10 consumes999; one remaining count cannot pay1 principal+1 NEW fee.
    assert _fills(result) == [(10, 1, 1, 989, 10), (20, 2, 100, 1, 1), (35, 3, 100, 1, 100)]
    assert _quantity(result, 1) == (1000, 1000, 999, 1, 1, 0, 0, 989)
    _money(result, cash=1700, base=989, other=2, fees=111, volume=1206)
    if matcher == "depth":
        assert _consumed(result) == 991
        assert _remaining_base_depth(result) == 1


def test_definition_change_cancels_dust_then_new_order_uses_current_tick_without_ghost_replay():
    request = _request("opportunity")
    binding = request.order_bundle.instruments[0]
    definition = OrderExecutionDefinition(event_id=3000, source_id=3000, source_sequence=0,
        economic_at=25, available_at=25, received_at=25,
        binding=replace(binding, definition_revision=2), display_alias="SYNTHETIC_BASE_V2",
        price_tick_multiple=2)
    bundle = request.order_bundle
    bundle = replace(bundle, definition_events=(definition,),
        scheduled_commands=bundle.scheduled_commands+(_scheduled(_place(3, 3), 28),),
        opportunities=bundle.opportunities[:2]+(_opportunity(1003, 30, 0, 2, 1),))
    result = _run(replace(request, order_bundle=bundle))
    assert _fills(result) == [(10, 1, 1, 999, 0), (20, 2, 100, 1, 0), (30, 3, 2, 1, 0)]
    assert _quantity(result, 1) == (1000, 1000, 999, 1, 0, 0, 1, 999)
    assert "DEFINITION_CHANGED_CANCEL_ALL" in result.native.order_execution.report_reasons
    _money(result, cash=1899, base=1000, other=1, fees=0, volume=1118)
