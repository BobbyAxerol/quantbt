"""Hand-calculated public package oracles; no independent-leg PnL engine."""
from dataclasses import replace

import numpy as np
import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.financial_replay import FinancialCurrency, FinancialPrice, FinancialReplayRequest
from quantbt.core.order_execution import (OrderExecutionBundle, OrderExecutionCommand,
    OrderExecutionFee, OrderExecutionInstrument, OrderExecutionOpportunity, OrderExecutionProfile)
from quantbt.core.package_execution import (PackageExecutionBundle, PackagePlan,
    PackageResource, PackageTrade)


def command(index, symbol, side, count, *, unit="lots", price=2, tif="gtc"):
    return OrderExecutionCommand(command_id=100_000*(index+1), order_id=100_000*(index+1),
        task_id=index+1, revision_id=1, action="place", account=0, symbol=symbol,
        side=side, style="limit", price_ticks=price, tif=tif, demand_unit=unit,
        demand_count=count, reduce_only=False, post_only=False)


def opportunity(index, symbol, side, at, price, lots):
    return OrderExecutionOpportunity(event_id=10_000+index,source_id=100+index,
        source_sequence=0,economic_at=at,available_at=at,received_at=at,
        liquidity_id=index+1,symbol=symbol,side=side,price_ticks=price,lots=lots,
        role="taker",maximum_age_ns=100)


def instrument(symbol, base, quote, fees=()):
    return OrderExecutionInstrument(symbol=symbol, definition_revision=1,
        kind="spot",base=base,quote=quote,price_quantum="1",quantity_quantum="0.0001",
        minimum_lots=1,maximum_lots=10_000_000,minimum_quote_notional_count=0,
        lower_price_ticks=1,upper_price_ticks=1000,maker_fees=fees,taker_fees=fees)


def request(plans, order_instruments, opportunities, *, balances=((0,0,(1_000_000,0,0,0,0,0,0)),), retention="audit", feedback=0, **changes):
    profile=OrderExecutionProfile(revision=1,maximum_orders=64,maximum_reports_per_order=64,
        maximum_commands_per_callback=64,submit_latency_ns=0,cancel_latency_ns=2,
        amend_latency_ns=0,feedback_latency_ns=feedback)
    bundle=OrderExecutionBundle(profile=profile,instruments=order_instruments,
        package_bundle=PackageExecutionBundle(plans=plans),opportunities=opportunities)
    price=lambda value:FinancialPrice(value,0,0,maximum_age_ns=1000)
    values=dict(accounts=(0,),currencies=tuple(FinancialCurrency("0.0001") for _ in range(3)),
        operations=(),as_of=100,reporting_currency=0,fx=(price(1),price(.5),price(1/6)),
        opening_balances=balances,retention=retention,admission="model_proposal",order_bundle=bundle)
    values.update(changes)
    return FinancialReplayRequest(**values)


def run(value):
    return QuantBTEndpoint.event_driven(input_mode="orders",backend="rust",
        profile={"audit":"audit","compact":"research","score":"optimize"}[value.retention],
        accounting_backend="native_currency_v1").simulate(financial_request=value)


def balances(result):
    return {tuple(map(int,k)):tuple(map(int,v)) for k,v in zip(
        result.native.balance_keys.reshape(-1,2),result.native.balance_counts.reshape(-1,7),strict=True)}


def rows(output, name):
    _,_,width,columns=next(v for v in output.array_schema if v[0]==name)
    return [dict(zip(columns,[x.item() for x in row],strict=True))
            for row in getattr(output,name).reshape(-1,width)]


def triangle(*, fees=True, partial=False, feedback=0):
    # A -> B -> C -> A; buy A/C at six avoids approximating the reciprocal price.
    fee=lambda c,b:() if not fees else (OrderExecutionFee(currency=c,rate="0.01",basis=b,minimum_count=0),)
    instruments=(instrument(0,0,1,fee(1,"quote_notional")),
        instrument(1,1,2,fee(2,"quote_notional")),instrument(2,0,2,fee(0,"base_quantity")))
    nodes=(PackageTrade(node_id=1,command=command(0,0,-1,1_000_000,price=2)),
        PackageTrade(node_id=2,command=command(1,1,-1,10_000_000,price=3),after=(1,),
            resource=PackageResource(from_node=1,account=0,currency=1,maximum_count=10_000_000)),
        PackageTrade(node_id=3,command=command(2,2,1,10_000_000,unit="quote_notional",price=6),after=(2,),
            resource=PackageResource(from_node=2,account=0,currency=2,maximum_count=3_000_000 if partial else 10_000_000)))
    plan=PackagePlan(package_id=1,profile_revision=1,account=0,starts_at=2,
        deadline_at=90,policy="sequential",nodes=nodes,sweep_currency=0)
    return request((plan,),instruments,(opportunity(0,0,-1,5,2,2_000_000),
        opportunity(1,1,-1,15,3,3_000_000),opportunity(2,2,1,25,6,3_000_000)),feedback=feedback)


@pytest.mark.parametrize("fees,expected",[(False,1_000_000),(True,970_299)])
def test_triangle_three_leg_actual_net_received(fees,expected):
    result=run(triangle(fees=fees))
    actual=balances(result)
    assert actual[(0,0)][0]==expected
    assert all(actual.get((0,c),(0,)*7)[0]==0 for c in (1,2))
    output=result.native.order_execution.packages
    assert rows(output,"package_flags")[0]["lifecycle_complete"]
    assert result.native.order_execution.original_fill_count==3
    assert result.summary()["packages"]["packages"][0]["quantity_complete"]


def test_triangle_partial_resource_is_leftover_not_swept_cash():
    result=run(triangle(partial=True))
    actual=balances(result)
    assert actual[(0,0)][0]==495_000
    assert actual[(0,2)][0]==2_880_600
    flags=rows(result.native.order_execution.packages,"package_flags")[0]
    assert not flags["lifecycle_complete"]
    assert not flags["sweep_complete"]
    assert actual[(0,0)][0]!=975_100  # Economic FX value is not available A.


@pytest.mark.parametrize("retention",["score","compact","audit"])
def test_retention_preserves_single_account_and_native_readonly_buffers(retention):
    result=run(replace(triangle(),retention=retention))
    assert balances(result)[(0,0)][0]==970_299
    output=result.native.order_execution.packages
    for name in ("package_ids","package_values","package_flags","package_risk","leg_ids","balance_counts"):
        array=getattr(output,name)
        assert not array.flags.writeable
        with pytest.raises(ValueError):array.flat[0]=0
    assert (output.trace_values is not None)==(retention=="audit")


def test_delayed_resource_receipt_cannot_fund_next_leg_early():
    value=triangle(feedback=10)
    # The first physical fill happens at 5; its dependent leg cannot arrive
    # before receipt at 15. A one-shot liquidity budget expires before then.
    opportunities=list(value.order_bundle.opportunities)
    opportunities[1]=replace(opportunities[1],economic_at=8,available_at=8,received_at=8,maximum_age_ns=0)
    result=run(replace(value,order_bundle=replace(value.order_bundle,opportunities=tuple(opportunities))))
    actual=balances(result)
    assert actual[(0,0)][0]==0
    assert actual[(0,1)][0]==1_980_000
    assert result.native.order_execution.original_fill_count==1


def test_concurrent_independent_fok_failure_preserves_committed_leg():
    nodes=(PackageTrade(node_id=1,command=command(0,0,1,10_000,price=2,tif="fok")),
        PackageTrade(node_id=2,command=command(1,1,1,10_000,price=3,tif="fok")))
    plan=PackagePlan(package_id=1,profile_revision=1,account=0,starts_at=10,deadline_at=90,
        policy="concurrent",nodes=nodes)
    result=run(request((plan,),(instrument(0,1,0),instrument(1,2,0)),
        (opportunity(0,0,1,5,2,10_000),opportunity(1,1,1,5,3,1))))
    actual=balances(result)
    assert actual[(0,1)][0]==10_000
    assert actual[(0,0)][0]==980_000
    assert not rows(result.native.order_execution.packages,"package_flags")[0]["quantity_complete"]


def test_unsorted_dag_is_topologically_executed_without_hidden_wallets():
    value=triangle()
    p=value.order_bundle.package_bundle.plans[0]
    p=replace(p,nodes=tuple(reversed(p.nodes)))
    result=run(replace(value,order_bundle=replace(value.order_bundle,package_bundle=PackageExecutionBundle(plans=(p,)))))
    assert balances(result)[(0,0)][0]==970_299


def test_declared_unwind_uses_actual_output_and_pays_real_native_fees():
    fee=OrderExecutionFee(currency=0,basis="quote_notional",rate="0.01",minimum_count=0)
    nodes=(PackageTrade(node_id=1,command=command(0,0,1,30_000,price=10)),
        PackageTrade(node_id=2,command=command(1,1,1,10_000,price=20,tif="fok"),after=(1,)),
        PackageTrade(node_id=3,command=command(2,0,-1,100_000,price=10),after=(1,2),recovery=True,
            resource=PackageResource(from_node=1,account=0,currency=1,maximum_count=100_000)))
    plan=PackagePlan(package_id=1,profile_revision=1,account=0,starts_at=2,deadline_at=90,
        policy="sequential",recovery_policy="unwind",nodes=nodes)
    value=request((plan,),(instrument(0,1,0,fees=(fee,)),instrument(1,2,0)),
        (opportunity(0,0,1,5,10,30_000),opportunity(1,1,1,8,20,1),
         opportunity(2,0,-1,15,10,30_000)))
    result=run(value)
    assert balances(result)[(0,0)][0]==994_000  # 100 - 30 - .30 + 30 - .30.
    assert balances(result)[(0,1)][0]==0
    assert result.native.order_execution.original_fill_count==2
    assert not rows(result.native.order_execution.packages,"package_flags")[0]["quantity_complete"]
