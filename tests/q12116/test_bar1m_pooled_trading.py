"""Public BAR1M pooled trade, shared depth and owned settlement oracles."""

from dataclasses import asdict, replace
import sys
from types import SimpleNamespace

import pytest

from quantbt.backends.bar1m_stream_adapter import Bar1MCloseStreamV1
from quantbt.contracts._shared import ContractError
from quantbt.contracts.bar1m import Bar1MFundingInputsV1
from quantbt.contracts.point_risk import PointRiskSourceBindingV1
from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_hedge import (
    BAR1M_CROSS_MARKET_CAPABILITY, funding_entitlement_by_side, hedge_order_sides, maintenance_by_side,
)
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.liquidity_execution import (
    BAR1M_THREE_TRADED_SETTLEMENT_CAPABILITY, BAR1M_TWO_TRADER_CROSS_POOL_CAPABILITY,
    MODELED_BAR_PATH_POOLED_MARKET_CAPABILITY,
)
from quantbt.core.order_execution import FEEDBACK_POLICIES
from quantbt.core.order_maintenance import BAR1M_DETECTION_KIND, BAR1M_OWNED_FUNDING_SCHEDULE_CAPABILITY
from quantbt.planning.bar1m import ACTIVE_MAINTENANCE_CONTRACT, prepare_bar1m_close
from tests.algorithms_q12110.test_q12110_public import reports
from tests.contracts.test_oma_minute_resolution import bundle

from .test_bar1m_pooled_composition import (
    _clock, _rows, cold_result, derivative_bundle, endpoint, facts, fills, ranked_shared_depth,
)
from .test_modeled_immediate_match_frontier import _command
from .test_oma_bar1m_coherent_cross_market import CrossActor, _trade_tape
from .test_oma_bar1m_cross_pool_delayed_maintenance import ARRIVAL_ORDER, C2, C5, END, MINUTE
from .test_oma_bar1m_cross_pool_funding import FIXING_AT, PAYMENT_AT, RECEIPT_AT


SECOND_PRIMARY = 81
THIRD_ORDER = 82
THIRD_MARK = 840
THIRD_FX = 850


def _third_market(data, market, balances, opening_commands, *, late_fx):
    third_id, base, quote = "SOL", "asset-sol", "asset-dai"
    orders = data.order_bundle
    initial = orders.initial_risk
    mark = data.marks[1]
    fx = (*data.fx, replace(data.fx[2], value=4.0))
    profiles = tuple(replace(profile, collateral=(*profile.collateral, replace(profile.collateral[-1], currency=3)))
                     for profile in initial.profiles)
    earlier = market.cross_market
    mark_rows, fx_rows = [], []
    for observed in earlier.mark_points.source.rows:
        item = observed.to_dict()
        group = mark_rows if item["kind"] == "mark" else fx_rows
        item["record_id"] = f"third-{item['record_id']}"
        item["instrument_id"] = third_id
        item["payload"]["value"] = str(100 if len(group) == 0 else 85) if item["kind"] == "mark" else "4"
        if late_fx and group is fx_rows and len(group) == 2:
            item["available_ns"] += 10_000_000_000
            item["received_ns"] += 10_000_000_000
        group.append(item)
    source = bundle("third-traded-points", (mark_rows, fx_rows))
    points = replace(earlier.mark_points, source=source, bindings=tuple(
        PointRiskSourceBindingV1(requirement=need, native_id=target, first_event_id=identity,
            first_revision=2, source_id=10_000 + identity)
        for need, target, identity in zip(source.request.requirements, (2, 3), (THIRD_MARK, THIRD_FX), strict=True)
    ))
    template = _trade_tape("third-traded-market", third_id, base, 3)
    tape = derivative_bundle("third-traded-wallet-bars", (tuple(item.to_dict() for item in template.rows),),
                             assets=(base, quote))
    third = replace(earlier, instrument_id=third_id, base_asset_id=base, quote_asset_id=quote,
                    execution_minutes=tape, mark_points=points)
    order = _command(THIRD_ORDER, C2 - 5, 1, 1, 6, 100)
    order = replace(order, command=replace(order.command, symbol=2))
    secondary = orders.instruments[1]
    fee, = secondary.maker_fees
    fee = replace(fee, currency=3)
    marks = (*data.marks, mark)
    initial = replace(initial, profiles=profiles, frame=replace(initial.frame, marks=marks, fx=fx))
    terminal = replace(data.risk_request, profiles=profiles,
                       frame=replace(data.risk_request.frame, marks=marks, fx=fx))
    data = replace(data, currencies=(*data.currencies, data.currencies[1]), fx=fx, marks=marks,
        instruments=(*data.instruments, replace(data.instruments[1], settlement=3)),
        opening_balances=(*balances, (1, 3, (40, 0, 0, 0, 0, 0, 0))), risk_request=terminal,
        order_bundle=replace(orders, initial_risk=initial, scheduled_commands=(*opening_commands, order),
            instruments=(*orders.instruments, replace(secondary, symbol=2, instrument=2, maker_fees=(fee,), taker_fees=(fee,)))))
    return data, third


def _funding(index, account, instrument, reference):
    identity, source = 950 + 2 * index, 19_000 + index
    fixing = CarryEvent(identity, "funding_entitlement", (account, instrument, 97), FIXING_AT, FIXING_AT, source, 0,
                        received_at=FIXING_AT + 1, reference=reference)
    payment = CarryEvent(identity + 1, "funding_payment", (identity,), PAYMENT_AT - 1, PAYMENT_AT, source, 1,
                        received_at=RECEIPT_AT + index, rate="0.01", causes=(identity,))
    return Bar1MFundingInputsV1(entitlement=fixing, payment=payment)


def pool_case(*, third_traded, funding=False, reverse=False, late_fx=False):
    request, market = ranked_shared_depth(depth=4, first_maximum_lots=2, reverse=reverse)
    data = request.financial
    orders = data.order_bundle
    (auxiliary,) = orders.scheduled_commands
    auxiliary = replace(auxiliary, command=replace(auxiliary.command, account=1))
    opening_commands = (auxiliary, _command(SECOND_PRIMARY, C2 - 5, 1, 1, 4, 100))
    balances = ((0, 1, (170, 0, 0, 0, 0, 0, 0)), (1, 1, (40, 0, 0, 0, 0, 0, 0)),
                (1, 2, (25, 0, 0, 0, 0, 0, 0)))
    if third_traded:
        data, third = _third_market(data, market, balances, opening_commands, late_fx=late_fx)
    else:
        data = replace(data, opening_balances=balances, order_bundle=replace(orders, scheduled_commands=opening_commands))
        third = None
    active = market.active_maintenance
    pairs = ()
    if funding:
        pairs = (_funding(0, 0, 0, "90"), _funding(1, 1, 1, "110"))
        if third_traded:
            pairs += (_funding(2, 1, 2, "100"),)
    checks = []
    for index, check in enumerate(active.checks):
        payload = (1, *check.payload[1:]) if index in (1, 3) else check.payload
        causes = check.causes
        if index >= 2:
            causes += tuple(pair.payment.event_id for pair in pairs)
        if third_traded:
            minute = 2 if index >= 2 else 1
            causes += (THIRD_MARK + minute, THIRD_FX + minute)
        checks.append(replace(check, payload=payload, causes=causes))
    active = replace(active, maintenance=checks[0], additional_checks=tuple(checks[1:]),
                     funding=pairs[0] if pairs else None, additional_funding=pairs[1:])
    market = replace(market, trading_accounts=(0, 1), third_market=third, active_maintenance=active)
    return FinancialExecutionRequestV1(financial=data), market


class PoolReader(CrossActor):
    def on_order_event(self, context):
        positions = [context.known_position_count(account, instrument) or 0
                     for account, instrument in ((0, 0), (1, 0), (1, 1), (1, 2))]
        self.views.append([context.received_at, *positions])


def _side_bound_pool(request, market):
    component = request.financial
    orders = component.order_bundle
    task, = orders.algorithm_bundle.tasks
    bindings = {(0, 0): [(order_id, "long") for order_id in range(
        task.template.order_id, task.template.order_id + task.maximum_actions)]}
    for row in orders.scheduled_commands:
        command = row.command
        bindings[(command.account, command.symbol)] = [(command.order_id, "long" if command.side == 1 else "short")]
    active = market.active_maintenance
    checks = []
    for check in active.checks:
        bindings[check.payload[:2]].append((check.payload[2], "long"))
        checks.append(check if check.kind == BAR1M_DETECTION_KIND else maintenance_by_side(check, "long"))
    setup = tuple(hedge_order_sides(account=owner, symbol=symbol, started_at=orders.started_at,
        binding_index=index, sides=tuple(items)) for index, ((owner, symbol), items) in enumerate(bindings.items()))
    pairs = tuple(replace(pair, entitlement=funding_entitlement_by_side(
        pair.entitlement, bindings[pair.entitlement.payload[:2]][0][1])) for pair in active.funding_pairs)
    active = replace(active, maintenance=checks[0], additional_checks=tuple(checks[1:]),
                     funding=pairs[0], additional_funding=pairs[1:])
    return FinancialExecutionRequestV1(financial=replace(component, carry_bundle=CarryBundle(setup))), replace(
        market, active_maintenance=active)


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("third_traded", (False, True))
@pytest.mark.parametrize("reverse", (False, True))
@pytest.mark.parametrize("physical", (False, True), ids=("net", "physical"))
def test_two_traders_share_primary_ioc_depth_and_own_settlement_funding(feedback, third_traded, reverse, physical):
    request, market = pool_case(third_traded=third_traded, funding=True, reverse=reverse)
    if physical:
        request, market = _side_bound_pool(request, market)
    prepared = prepare_bar1m_close(request, market, feedback_policy=feedback)
    capabilities = set(prepared.request.handshake.required_capabilities)
    assert {MODELED_BAR_PATH_POOLED_MARKET_CAPABILITY, BAR1M_TWO_TRADER_CROSS_POOL_CAPABILITY,
            BAR1M_OWNED_FUNDING_SCHEDULE_CAPABILITY} <= capabilities
    assert (BAR1M_THREE_TRADED_SETTLEMENT_CAPABILITY in capabilities) is third_traded
    assert (BAR1M_CROSS_MARKET_CAPABILITY in capabilities) is physical
    actor = PoolReader()
    result = endpoint().simulate(financial_request=request, market_inputs=market, strategy=actor, feedback_policy=feedback)
    receipt = RECEIPT_AT + int(third_traded) + 1
    sales = [item for item in fills(result) if item["order_id"] in (ARRIVAL_ORDER, 302)]
    reductions = ((302, 3), (ARRIVAL_ORDER, 1)) if reverse else ((ARRIVAL_ORDER, 2), (302, 2))
    assert [(item["order_id"], item["fill_delta_lots"], item["fill_price_ticks"], _clock(item))
            for item in sales] == [(order, lots, 95, (C5, C5, receipt)) for order, lots in reductions]
    cancellation, = [item for item in reports(result) if item["reason"] == "MODELED_BAR_MAINTENANCE_CANCEL"]
    if reverse:
        assert sales[0]["report_id"] < cancellation["report_id"] < sales[1]["report_id"]
    else:
        assert cancellation["report_id"] < sales[0]["report_id"] < sales[1]["report_id"]
    expected_cash = {(0, 1): 152, (1, 1): 21, (1, 2): 34} if reverse else {(0, 1): 147, (1, 1): 26, (1, 2): 34}
    if third_traded:
        expected_cash[1, 3] = 32
    assert {(item["account"], item["currency"]): item["available"]
            for item in _rows(result, "account.terminal_balances")} == expected_cash
    entitlements = [(0, 0, 10), (1, 1, -10)] + ([(1, 2, 6)] if third_traded else [])
    assert [(item["account"], item["instrument"], item["lots"], item["requested_lots"], item["paid"])
            for item in _rows(result, "carry.entitlements")] == [(*row, 97, True) for row in entitlements]
    assert [item["amount"] for item in _rows(result, "carry.funding_payments")] == [-9, 11] + ([-6] if third_traded else [])
    if physical:
        sides = {(0, 0, "long"), (1, 0, "long"), (1, 1, "short")}
        if third_traded:
            sides.add((1, 2, "long"))
        assert {(item["account"], item["instrument"], item["position_side"])
                for item in _rows(result, "account.terminal_positions")} == sides
    assert [view[1:] for view in actor.views if view[0] == C5 + 19] == [[10, 4, -10, 6 if third_traded else 0]]
    primary = [9, 1] if reverse else [8, 2]
    assert actor.views[-1][1:] == [*primary, -10, 6 if third_traded else 0]
    pool, = result.native.risk_summary()["actual"]["margin_pools"]
    assert (pool["nav"], pool["gross_exposure"], pool["maintenance_margin"]) == pytest.approx(
        (-284, 7140, 71.4) if third_traded else (-52, 5100, 51))
    assert result.metadata[ACTIVE_MAINTENANCE_CONTRACT]["funding_ledger_attribution"] == "NATIVE_ACCOUNT_INSTRUMENT_SETTLEMENT"
    first_seal = C2 + MINUTE
    prefix = FIXING_AT + 5 if third_traded else first_seal + 20
    restored = cold_result(prepared, PoolReader, prefix, END)
    assert facts(restored) == facts(result)
    assert _rows(restored, "carry.funding_payments") == _rows(result, "carry.funding_payments")


def test_pool_refuses_unauthorized_openings_and_duplicate_wallet_funding():
    request, market = pool_case(third_traded=True, funding=True)
    orders = request.financial.order_bundle
    first, *tail = orders.scheduled_commands
    late = replace(first, economic_at=C2, available_at=C2, received_at=C2)
    wrong = replace(request.financial, order_bundle=replace(orders, scheduled_commands=(late, *tail)))
    with pytest.raises(ValueError, match="strictly before the first Open"):
        prepare_bar1m_close(FinancialExecutionRequestV1(financial=wrong), market, feedback_policy=FEEDBACK_POLICIES[0])
    with pytest.raises(ValueError, match="first two accounts"):
        prepare_bar1m_close(request, replace(market, trading_accounts=(1, 0)), feedback_policy=FEEDBACK_POLICIES[0])
    oversized = replace(first, command=replace(first.command, demand_count=21))
    wrong = replace(request.financial, order_bundle=replace(orders, scheduled_commands=(oversized, *tail)))
    with pytest.raises(ValueError, match="qualified opening depth"):
        prepare_bar1m_close(FinancialExecutionRequestV1(financial=wrong), market, feedback_policy=FEEDBACK_POLICIES[0])
    active = market.active_maintenance
    duplicate = _funding(3, 1, 1, "110")
    with pytest.raises(ValueError, match="one complete owned pair per wallet"):
        prepare_bar1m_close(request, replace(market, active_maintenance=replace(
            active, additional_funding=(*active.additional_funding, duplicate))), feedback_policy=FEEDBACK_POLICIES[0])


def test_pool_requires_third_settlement_fx_at_the_risk_cursor():
    request, market = pool_case(third_traded=True, late_fx=True)
    with pytest.raises(ValueError, match="BAR1M_RISK_CAUSAL_ORDER"):
        prepare_bar1m_close(request, market, feedback_policy=FEEDBACK_POLICIES[0])


def test_pool_negotiates_two_trader_authority_before_native_session(monkeypatch):
    prepared = prepare_bar1m_close(*pool_case(third_traded=True, funding=True), feedback_policy=FEEDBACK_POLICIES[0])
    handshake = prepared.request.handshake
    capabilities = tuple(capability for capability in handshake.required_capabilities
                         if capability != BAR1M_TWO_TRADER_CROSS_POOL_CAPABILITY)
    descriptor = asdict(replace(handshake, required_capabilities=capabilities))
    monkeypatch.setitem(sys.modules, "_quantbt_native", SimpleNamespace(q121_boundary_descriptor=lambda: descriptor))
    with pytest.raises(ContractError, match=f"MISSING_NATIVE_CAPABILITY.*{BAR1M_TWO_TRADER_CROSS_POOL_CAPABILITY}"):
        Bar1MCloseStreamV1(prepared, horizon=C2)
