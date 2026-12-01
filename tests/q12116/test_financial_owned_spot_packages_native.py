"""Original native fills, account cash and independent package receipt authority."""
from dataclasses import replace

import pytest

from quantbt import FinancialActionPlanV4, FinancialActionScopeV1, QuantBTEndpoint
from quantbt.core.carry import CarryBundle
from quantbt.core.financial_audit import FinancialAuditPlanV1, FinancialAuditedReplayRequestV2
from quantbt.core.financial_replay import FinancialCurrency, FinancialPrice, FinancialReplayRequest
from quantbt.core.order_execution import (
    OrderExecutionBundle, OrderExecutionCommand, OrderExecutionFee,
    OrderExecutionInstrument, OrderExecutionOpportunity, OrderExecutionProfile,
)
from quantbt.core.package_execution import (
    PackageCashBudgetV1, PackageExecutionBundle, PackageExecutionBundleV3, PackagePlan, PackageTrade,
)


def request(shared=True, as_of=35):
    fees=(OrderExecutionFee(currency=0,basis="native_per_lot",rate="0",minimum_count=1),)
    plans,bindings,opportunities=[],[],[]
    for offset,(sell,exit_at) in enumerate(((110,15),(90,21))):
        account=7 if shared else 7+offset
        nodes=[]
        for step, side, price, at in ((1,1,100,5+offset),(2,-1,sell,exit_at)):
            identity=10000*(offset+1)+1000*step
            command=OrderExecutionCommand(command_id=identity, order_id=identity,task_id=identity,
                revision_id=1, action="place", account=account, symbol=offset, side=side,
                style="limit", price_ticks=price, tif="gtc", demand_unit="lots", demand_count=2,
                reduce_only=False, post_only=False)
            nodes.append(PackageTrade(node_id=step,command=command,after=() if step==1 else (1,)))
            if at<=as_of:
                event=50000+100*offset+step
                opportunities.append(OrderExecutionOpportunity(event_id=event,source_id=event,
                    source_sequence=0,economic_at=at,available_at=at,received_at=at,liquidity_id=event,
                    symbol=offset,side=side,price_ticks=price,lots=2,role="taker",maximum_age_ns=0))
        plans.append(PackagePlan(package_id=91+offset,profile_revision=1,account=account,
            starts_at=2,deadline_at=50,policy="sequential",nodes=tuple(nodes),sweep_currency=0))
        bindings.append(OrderExecutionInstrument(symbol=offset,definition_revision=1,kind="spot",
            base=1,quote=0,price_quantum="1",quantity_quantum="1",minimum_lots=1,maximum_lots=20,
            minimum_quote_notional_count=0,lower_price_ticks=1,upper_price_ticks=1000,
            maker_fees=fees,taker_fees=fees))
    profile=OrderExecutionProfile(revision=1,maximum_orders=16,maximum_reports_per_order=16,
        maximum_commands_per_callback=8,submit_latency_ns=0,cancel_latency_ns=0,
        amend_latency_ns=0,feedback_latency_ns=3)
    accounts=(7,) if shared else (7,8)
    orders=OrderExecutionBundle(profile=profile,instruments=tuple(bindings),
        opportunities=tuple(opportunities),package_bundle=PackageExecutionBundle(plans=tuple(plans)))
    financial=FinancialReplayRequest(accounts=accounts,currencies=(FinancialCurrency("1"),FinancialCurrency("1")),
        operations=(),as_of=as_of,reporting_currency=0,
        fx=tuple(FinancialPrice(value,0,0,revision=1,maximum_age_ns=1000) for value in (1.,100.)),
        opening_balances=tuple((account,0,(2000//len(accounts),0,0,0,0,0,0)) for account in accounts),
        order_bundle=orders,carry_bundle=CarryBundle(()),retention="audit",admission="model_proposal")
    return FinancialAuditedReplayRequestV2.from_financial(financial,audit_plan=FinancialAuditPlanV1(
        opening_at=0,maximum_operations=256,maximum_cash_postings=1024,
        maximum_position_postings=256,maximum_state_cells=1024,maximum_auxiliary_rows=2048))


def simulate(request):
    endpoint = QuantBTEndpoint.event_driven(
        input_mode="orders", backend="rust", profile="audit", accounting_backend="native_currency_v1")
    plan = FinancialActionPlanV4(reporting_currency=0, actions=tuple(
        FinancialActionScopeV1(action_id=str(package.package_id),
                               accounts=(package.account,), package_id=package.package_id)
        for package in request.order_bundle.package_bundle.plans))
    return endpoint.simulate(financial_request=request, outcome_plan=plan)


def filled(native):
    return native.order_execution.original_fill_count


def actions_and_metrics(result):
    report = result.closed_outcomes()["closed_action"]
    assert report["status"] == "available", report.get("reason")
    actions = {entry["package_id"]: entry for entry in report["source"]["actions"]}
    metrics = {entry["metric_id"].rsplit(".", 1)[-1]: entry["value"] for entry in report["metrics"]}
    return actions, metrics


@pytest.mark.parametrize("shared", (True, False))
@pytest.mark.parametrize("horizon,expected", ((17, (None, None)), (19, (18, None)), (22, (18, None)), (24, (18, -22))))
def test_package_close_uses_original_receipts_and_its_own_cash(shared, horizon, expected):
    result = simulate(request(shared, horizon))
    assert filled(result.native) == (4 if horizon >= 21 else 3)
    actions, metrics = actions_and_metrics(result)
    assert tuple(actions[p]["reporting_net_count"] for p in (91, 92)) == expected
    assert tuple(actions[p]["completion"]["terminal_at_ns"] for p in (91, 92)) == (
        18 if horizon >= 18 else None, 24 if horizon >= 24 else None)
    wins = sum(net is not None and net > 0 for net in expected)
    closed = sum(net is not None for net in expected)
    assert (metrics["closed_count"], metrics["allocated_fee"]) == (closed, closed * 2)
    assert metrics["win_rate"] == (wins / closed if closed else None)


def _change_opportunity(opportunity, *, at, **changes):
    return replace(opportunity, economic_at=at, available_at=at, received_at=at, **changes)


@pytest.mark.parametrize("horizon,expected", ((22, None), (26, None), (28, -9)))
def test_partial_price_improvement_only_closes_after_terminal_receipt(horizon, expected):
    original = request(True, horizon)
    bundle = original.order_bundle
    last = bundle.opportunities[-1]
    first = replace(last, lots=1)
    second = _change_opportunity(last, at=25, price_ticks=104, lots=1,
                                 event_id=50201, source_id=50201, liquidity_id=50201)
    opportunities = (*bundle.opportunities[:-1], first, *((second,) if horizon >= 25 else ()))
    result = simulate(replace(original, order_bundle=replace(bundle, opportunities=opportunities)))
    assert filled(result.native) == (5 if horizon >= 25 else 4)
    actions, metrics = actions_and_metrics(result)
    assert actions[91]["reporting_net_count"] == 18
    assert actions[92]["reporting_net_count"] == expected
    end = actions[92]["completion"]
    assert end["terminal_at_ns"] == (28 if expected is not None else None)
    if horizon == 22:
        assert "package-inventory:1" in end["pending_obligation_ids"]
    if horizon == 26:
        assert any(reason.startswith("fill-receipt:") for reason in end["pending_obligation_ids"])
    order_reports = result.native.order_execution
    assert list(order_reports.report_fill_price_ticks[order_reports.report_fill_price_valid]) == (
        [100, 100, 110, 90, 104] if horizon >= 25 else [100, 100, 110, 90])
    assert metrics["allocated_fee"] == (5 if expected is not None else 2)


def test_fill_from_another_packages_inventory_does_not_qualify_for_local_pnl():
    original = request(True, 40)
    bundle = original.order_bundle
    a, b = bundle.package_bundle.plans
    a_buy, a_sell = a.nodes
    b_first, b_second = b.nodes
    a = replace(a, nodes=(a_buy, replace(a_sell, not_before=30)))
    b = replace(b, starts_at=10, nodes=(
        replace(b_first, command=replace(b_first.command, side=-1, price_ticks=90)),
        replace(b_second, command=replace(b_second.command, side=1, price_ticks=99)),
    ))
    buy_a, sell_a, buy_b, sell_b = bundle.opportunities
    opportunities = (buy_a, _change_opportunity(buy_b, at=12, side=-1, price_ticks=90),
                     _change_opportunity(sell_b, at=20, side=1, price_ticks=99),
                     _change_opportunity(sell_a, at=34))
    package_bundle = replace(bundle.package_bundle, plans=(a, b))
    result = simulate(replace(original, order_bundle=replace(
        bundle, package_bundle=package_bundle, opportunities=opportunities)))
    assert filled(result.native) == 4
    cash = result.native.financial_audit_page_v1("account.terminal_balances", 0, 8, 32)["rows"]
    assert [(r["available"], r["reserved"]) for r in cash if r["currency"] == 0] == [(1998, 0)]
    report = result.closed_outcomes()["closed_action"]
    assert report["status"] == "unavailable"
    assert "sold another action" in report["reason"]


def test_capped_shared_account_keeps_rejected_package_in_authoritative_readback():
    base = request()
    orders = base.order_bundle
    policy = PackageCashBudgetV1(
        scope_id=9, account=7, currency=0, maximum_count=300, package_ids=(91, 92),
    )
    packages = PackageExecutionBundleV3(plans=orders.package_bundle.plans, cash_budgets=(policy,))
    result = simulate(replace(base, order_bundle=replace(orders, package_bundle=packages)))

    assert filled(result.native) == 2
    assert "PACKAGE_INTERNAL_CASH_LIMIT" in result.native.order_execution.report_reasons
    actions, metrics = actions_and_metrics(result)
    assert tuple(actions[p]["reporting_net_count"] for p in (91, 92)) == (18, None)
    assert actions[91]["completion"]["terminal_at_ns"] == 18
    assert actions[92]["completion"]["terminal_at_ns"] is None
    assert (metrics["closed_count"], metrics["allocated_fee"]) == (1, 2)
    cash = result.native.financial_audit_page_v1("account.terminal_balances", 0, 8, 32)["rows"]
    assert [(row["available"], row["reserved"]) for row in cash if row["currency"] == 0] == [(2018, 0)]
    assert actions_and_metrics(result) == (actions, metrics)
