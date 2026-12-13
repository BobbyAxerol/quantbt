"""Cross-policy, source frontier, exact budget and public-output controls."""
from dataclasses import asdict, replace
import json
import sys
from types import SimpleNamespace

import pytest

from quantbt.contracts._shared import ContractError
from quantbt.contracts.compatibility import BoundaryHandshakeV1
from quantbt.core.financial_replay import (
    DEPTH_DEFINITION_EPOCH_CAPABILITY, DEPTH_QUOTE_FOK_CAPABILITY,
    native_financial_module, FinancialInstrument, FinancialPrice,
)
from quantbt.core.order_execution_rules import OrderExecutionDefinition
from quantbt.core.order_execution import OrderExecutionFee
from quantbt.core.order_execution import OrderExecutionCommand
from quantbt.core.liquidity_execution import LiquidityExecutionEvent
from quantbt.core.order_algorithms import (
    AlgorithmBbo, AlgorithmBracket, AlgorithmChase, AlgorithmSlicing, AlgorithmTrailing,
    ExecutionAlgorithmBundle, TrailingDistance,
)
from test_q12110_public import (
    assert_finances, book, commands, fills, observation, reference, request, run, task, template,
    market_slicing, opportunity, reports, scheduled,
)


def task_rows(result):
    return result.summary()["algorithms"]["tasks"]


@pytest.mark.parametrize("locus", ["client", "native"])
def test_external_cancel_after_rejected_policy_child_keeps_zero_financial_execution(locus):
    spec=task(AlgorithmBbo(reference=reference()),locus=locus,
        place=template(demand_count=1001))
    cancel=OrderExecutionCommand(command_id=9000,order_id=100,action="cancel")
    result=run(request(spec,books=(book(1,1),),commands=(scheduled(cancel,10),)))
    assert fills(result)==[]
    assert result.nav==20000
    row=task_rows(result)[0]
    assert row["counts"]["actual_filled_count"]==0
    assert row["counts"]["original_target_count"]==1001
    assert row["actual_entry_task_status"]=="INCOMPLETE"


@pytest.mark.parametrize("kind", ["chase", "slicing"])
def test_native_initial_arrival_for_chase_and_slicing_includes_transport(kind):
    ref = reference(resolve="arrival")
    policy = (AlgorithmChase(reference=ref, cadence_ns=10, max_attempts=2, max_distance_ticks=20)
        if kind == "chase" else AlgorithmSlicing(reference=ref, child_count=5, minimum_child_count=1, cadence_ns=10, twap=False))
    result = run(request(task(policy, locus="native"), submit_latency=3,
        books=(book(1,1), book(2,4,bids=((109,10),),asks=((110,10),)))))
    assert fills(result)[0]["economic_at"] == 5
    assert fills(result)[0]["fill_price_ticks"] == 110
    assert commands(result)[0]["requested_at"] == 5


def test_two_native_parents_share_one_depleted_book_and_one_financial_account():
    first = task(AlgorithmBbo(reference=reference()), place=template(demand_count=3))
    second = replace(first, policy_id=2, command_id_base=2000,
        template=template(command_id=200,order_id=200,task_id=78,demand_count=3))
    value = request(first, books=(book(1,1,asks=((100,5),)),))
    value = replace(value, order_bundle=replace(value.order_bundle,
        algorithm_bundle=ExecutionAlgorithmBundle(tasks=(first,second))))
    result = run(value)
    assert sum(row["fill_delta_lots"] for row in fills(result)) == 5
    assert result.native.order_execution.liquidity.counters[3] == 5
    actual = {row["policy_id"]:row for row in task_rows(result)}
    assert actual[1]["counts"]["actual_filled_count"] == 3
    assert actual[2]["counts"]["actual_filled_count"] == 2
    assert actual[2]["actual_original_completion"] == pytest.approx(2/3)
    assert_finances(result, quote=19500, base=5)


def test_cold_actual_completion_does_not_leak_through_actor_known_task_projection():
    value = request(task(AlgorithmBbo(reference=reference())), feedback_latency=10, books=(book(1,1),))
    result = run(replace(value, as_of=5))
    row = task_rows(result)[0]
    assert row["counts"]["actual_filled_count"] == 5
    assert row["counts"]["known_filled_count"] == 0
    assert row["counts"]["known_pending_count"] == 5
    assert row["actual_entry_task_status"] == "COMPLETE"
    assert row["actor_known_status"] != "Complete"
    assert row["clock_ns"]["known_at"] <= 5
    assert_finances(result, quote=19500, base=5)


@pytest.mark.parametrize("retention", ["score", "compact", "audit"])
def test_typed_buffers_schema_and_cold_summary_are_consistent_and_readonly(retention):
    result = run(request(task(AlgorithmBbo(reference=reference())), retention=retention, books=(book(1,1),)))
    output = result.native.order_execution.algorithms
    for name,dtype,width,columns in output.array_schema:
        values = getattr(output,name)
        if values is None:
            assert retention != "audit" and name.startswith(("trace", "child"))
        else:
            assert str(values.dtype) == dtype
            assert len(values) % width == 0 and len(columns) == width
            assert not values.flags.writeable
    data = result.summary()["algorithms"]
    assert data["tasks"][0]["counts"]["actual_filled_count"] == 5
    assert data["tasks"][0]["quantity_unit"] == "lots"
    assert (data["detail_status"] == "AVAILABLE") is (retention == "audit")
    assert json.loads(json.dumps(data, allow_nan=False)) == data


def test_old_policy_view_survives_later_runs_and_user_owned_copy_mutation():
    value = request(task(AlgorithmBbo(reference=reference())), books=(book(1,1),))
    first = run(value).native.order_execution.algorithms
    original = first.task_values.copy()
    modified = first.task_values.copy()
    modified[0] = -999
    run(value)
    assert (first.task_values == original).all()


@pytest.mark.parametrize("policy", [
    AlgorithmBbo(reference=reference()),
    AlgorithmChase(reference=reference(same_side=True),cadence_ns=10,max_attempts=3,max_distance_ticks=20),
    AlgorithmSlicing(child_count=2,minimum_child_count=1,cadence_ns=10,twap=True,random_seed=731),
    AlgorithmBracket(activation="incremental",oco="fill",source="last",stop_ticks=95,take_profits=()),
    AlgorithmTrailing(source="last",distance=TrailingDistance(kind="ticks",value=5)),
])
def test_unseen_suffix_mutation_does_not_change_native_policy_command_prefix(policy):
    spec = task(policy,place=template(style="market",price_ticks=None))
    value = request(spec, books=(book(1,1),book(2,40,bids=((94,10),),asks=((96,10),))),
        observations=(observation(1,10,100),observation(2,41,94)))
    changed = replace(value, order_bundle=replace(value.order_bundle,
        liquidity_bundle=replace(value.order_bundle.liquidity_bundle,
            events=(book(1,1),book(2,40,bids=((104,10),),asks=((106,10),)))),
        algorithm_bundle=replace(value.order_bundle.algorithm_bundle,
            observations=(observation(1,10,100),observation(2,41,104)))))
    prefix = lambda result: [row for row in commands(result) if row["requested_at"] < 30]
    assert prefix(run(value)) == prefix(run(changed))


@pytest.mark.parametrize("seed", [0,1,731,2**64-1])
def test_seeded_native_child_budget_is_repeatable_bounded_and_retention_independent(seed):
    policy = AlgorithmSlicing(child_count=3,minimum_child_count=1,cadence_ns=3,twap=True,random_seed=seed)
    value = request(task(policy,place=template(style="market",price_ticks=None,demand_count=11)),
        books=(book(1,1,asks=((100,100),)),))
    a,b = run(value),run(value)
    assert commands(a) == commands(b)
    assert sum(row["fill_delta_lots"] for row in fills(a)) == 11
    row = task_rows(a)[0]["counts"]
    assert row["actual_filled_count"] + row["actual_working_count"] + row["actual_pending_count"] + row["actual_unreleased_count"] + row["actual_terminal_unfilled_count"] == 11
    assert_finances(a,quote=18900,base=11)


def test_missing_new_native_capability_is_a_guard_not_a_callback_fallback(monkeypatch):
    old = SimpleNamespace(run_financial_account_v1=lambda _request: pytest.fail("must not execute"),
        ORDER_EXECUTION_SCHEMA_VERSION=1, LIQUIDITY_EXECUTION_SCHEMA_VERSION=1)
    monkeypatch.setitem(sys.modules,"_quantbt_native",old)
    value = request(task(AlgorithmBbo(reference=reference())),books=(book(1,1),))
    with pytest.raises(ContractError, match="SCHEMA_HANDSHAKE_REQUIRED"):
        native_financial_module(value)
    old.q121_boundary_descriptor = lambda: asdict(BoundaryHandshakeV1(required_capabilities=(
        DEPTH_DEFINITION_EPOCH_CAPABILITY, DEPTH_QUOTE_FOK_CAPABILITY,
        "order_spot_liquid_owned_reduction_v1",
    )))
    with pytest.raises(RuntimeError,match="order-algorithms schema"):
        native_financial_module(value)


@pytest.mark.parametrize("unit,target,child", [("quote_notional",200,100),("quote_fee_inclusive",202,101)])
def test_parent_quote_units_and_actual_per_fill_quote_fees_remain_distinct(unit,target,child):
    policy = AlgorithmSlicing(child_count=child,minimum_child_count=1,cadence_ns=3,twap=True)
    spec = task(policy,place=template(demand_unit=unit,demand_count=target))
    value = request(spec,books=(book(1,1),))
    binding = replace(value.order_bundle.instruments[0],taker_fees=(
        OrderExecutionFee(currency=0,basis="quote_notional",rate="0",minimum_count=1),))
    result = run(replace(value,order_bundle=replace(value.order_bundle,instruments=(binding,))))
    counts = task_rows(result)[0]["counts"]
    assert counts["actual_filled_count"] == target
    assert counts["actual_entry_fill_lots"] == 2
    assert_finances(result,quote=19798,base=2)
    assert sum(result.native.order_execution.report_fee_counts) == 2


def test_quote_fee_protection_uses_real_entry_and_exit_costs():
    spec = task(AlgorithmBracket(activation="incremental",oco="fill",source="last",stop_ticks=95,take_profits=()),
        place=template(demand_count=3))
    value = request(spec,books=(book(1,1),book(2,9,bids=((95,10),),asks=((96,10),))),
        observations=(observation(1,10,94),))
    fee = OrderExecutionFee(currency=0,basis="quote_notional",rate="0",minimum_count=1)
    binding = replace(value.order_bundle.instruments[0],maker_fees=(fee,),taker_fees=(fee,))
    result = run(replace(value,order_bundle=replace(value.order_bundle,instruments=(binding,))))
    assert sum(row["fill_delta_lots"] for row in fills(result,side=-1)) == 3
    assert_finances(result,quote=19983,base=0)


def test_spot_base_fee_protection_is_explicitly_rejected_not_gross_inventory_assumed():
    spec = task(AlgorithmBracket(activation="incremental",oco="fill",source="last",stop_ticks=95,take_profits=()))
    value = request(spec,books=(book(1,1),),observations=(observation(1,10,94),))
    binding = replace(value.order_bundle.instruments[0],taker_fees=(
        OrderExecutionFee(currency=1,basis="base_quantity",rate="0",minimum_count=1),))
    with pytest.raises(ValueError,match="base-denominated"):
        replace(value.order_bundle,instruments=(binding,))
    # Bypass Python cold construction deliberately: the native ingress must
    # independently reject before creating an executable financial session.
    import _quantbt_native
    object.__setattr__(value.order_bundle,"instruments",(binding,))
    with pytest.raises(ValueError,match="base-denominated"):
        _quantbt_native.run_financial_account_v1(value)


def test_chase_repriced_order_gets_a_real_maker_fill_and_actual_role_fee():
    policy = AlgorithmChase(reference=reference(same_side=True),cadence_ns=5,max_attempts=4,max_distance_ticks=20)
    trade = LiquidityExecutionEvent(event_id=10003,source_id=71,source_sequence=3,economic_at=10,
        available_at=10,received_at=10,symbol=0,epoch=1,sequence=3,previous_sequence=2,
        kind="trade",trade_id=1,aggressor_side=-1,price_ticks=100,lots=15)
    value = request(task(policy,place=template(post_only=True)),books=(
        book(1,1,asks=((101,10),)),book(2,6,bids=((100,10),),asks=((102,10),)),trade))
    binding = replace(value.order_bundle.instruments[0],maker_fees=(
        OrderExecutionFee(currency=0,basis="quote_notional",rate="0",minimum_count=1),),taker_fees=(
        OrderExecutionFee(currency=0,basis="quote_notional",rate="0",minimum_count=9),))
    result = run(replace(value,order_bundle=replace(value.order_bundle,instruments=(binding,))))
    actual = fills(result)
    assert [(row["economic_at"],row["fill_price_ticks"],row["fill_delta_lots"]) for row in actual] == [(10,100,5)]
    assert actual[0]["liquidity_role"] == 0
    assert list(result.native.order_execution.report_fee_counts) == [1]
    assert any(row["command_kind"] == 2 for row in commands(result))
    assert_finances(result,quote=19499,base=5)


def test_fill_exactly_at_cancel_effective_boundary_is_not_a_pre_cancel_fill():
    result = run(request(task(market_slicing()),cancel_latency=4,feedback_latency=2,
        opportunities=(opportunity(1,3,1),opportunity(2,14,1),opportunity(3,30,2),opportunity(4,50,1))))
    assert [(row["economic_at"],row["fill_delta_lots"]) for row in fills(result)] == [(3,1),(14,1),(50,1)]
    assert_finances(result,quote=19700,base=3)
    assert task_rows(result)[0]["actual_original_completion"] == .6


@pytest.mark.parametrize("locus", ["client", "native"])
def test_external_cancel_identity_accepts_a_real_fill_before_cancel_effective(locus):
    policy = AlgorithmSlicing(child_count=5,minimum_child_count=1,cadence_ns=100,twap=False)
    control = OrderExecutionCommand(command_id=9000,order_id=100,action="cancel")
    value = request(task(policy,locus=locus),cancel_latency=5,feedback_latency=2,
        commands=(scheduled(control,10),),opportunities=(opportunity(1,3,1),opportunity(2,12,1)))
    result = run(value)
    assert [(row["economic_at"],row["fill_delta_lots"]) for row in fills(result)] == [(3,1),(12,1)]
    # The child trades under its accepted PLACE both times. Only the
    # response at t15 belongs to the external cancel requested at t10.
    assert [(r["order_id"], r["command_id"], r["revision_id"]) for r in fills(result)] == [
        (100, 1000, 1), (100, 1000, 1)]
    ack, = [r for r in reports(result) if r["command_id"] == control.command_id]
    assert (ack["order_id"], ack["report_kind"], ack["economic_at"], ack["received_at"]) == (100, 7, 15, 17)
    assert (ack["filled_count"], ack["working_count"]) == (2, 0)
    assert_finances(result,quote=19800,base=2)
    assert task_rows(result)[0]["counts"]["known_filled_count"] == 2


def test_definition_cancellation_wakes_native_protection_without_another_market_tick():
    policy=AlgorithmBracket(activation="incremental",oco="fill",source="last",stop_ticks=95,
        stop_limit_ticks=94,take_profits=())
    spec=task(policy,locus="native",place=template(style="market",price_ticks=None))
    value=request(spec,books=(book(1,1),book(2,5,bids=((90,10),),asks=((91,10),))),
        observations=(observation(1,5,90),))
    updated=replace(value.order_bundle.instruments[0],definition_revision=2)
    definition=OrderExecutionDefinition(event_id=40002,source_id=90,source_sequence=0,
        economic_at=20,available_at=20,received_at=20,binding=updated,display_alias="RENAMED",
        price_tick_multiple=2)
    result=run(replace(value,as_of=50,order_bundle=replace(value.order_bundle,definition_events=(definition,))))
    assert any(row["command_kind"]==0 and row["side"]==-1 and row["requested_at"]==20 for row in commands(result))
    assert sum(row["fill_delta_lots"] for row in fills(result,side=-1))==0
    assert task_rows(result)[0]["counts"]["known_exit_committed_lots"]==5
    assert_finances(result,quote=19500,base=5)


def test_spot_short_protection_cannot_be_misrepresented_as_negative_spot_inventory():
    policy=AlgorithmBracket(activation="incremental",oco="fill",source="last",stop_ticks=105,take_profits=())
    valid=task(policy)
    value=request(valid,books=(book(1,1),),base=5)
    short=replace(valid,template=template(side=-1))
    algorithms=ExecutionAlgorithmBundle(tasks=(short,))
    with pytest.raises(ValueError,match="spot protection is long-only"):
        replace(value.order_bundle,algorithm_bundle=algorithms)
    import _quantbt_native
    object.__setattr__(value.order_bundle,"algorithm_bundle",algorithms)
    with pytest.raises(ValueError,match="spot protection is long-only"):
        _quantbt_native.run_financial_account_v1(value)


@pytest.mark.parametrize("locus",["client","native"])
def test_short_bracket_uses_actual_position_contract_and_closes_on_correct_side(locus):
    policy=AlgorithmBracket(activation="incremental",oco="fill",source="last",stop_ticks=105,take_profits=())
    base=request(task(AlgorithmBbo(reference=reference())),books=(book(1,1),))
    binding=replace(base.order_bundle.instruments[0],kind="position",base=None,quote=None,instrument=0)
    spec=task(policy,locus=locus,place=template(side=-1,style="market",price_ticks=None))
    from quantbt.core.liquidity_execution import LiquidityExecutionBundle
    from quantbt.core.risk import CollateralSchedule, CollateralTier, MarginParameters, RiskFrame, RiskProfile, RiskRequest
    marks=(FinancialPrice(100.0,0,0,maximum_age_ns=1000),)
    risk=RiskRequest(frame=RiskFrame(0,0,base.fx,marks),profiles=(RiskProfile(
        account=0,profile_id=1,revision=1,effective_at=0,available_at=0,maximum_age_ns=1000,
        method="gross",collateral=tuple(CollateralSchedule(c,(CollateralTier(None,1.0),)) for c in (0,1)),
        margin=MarginParameters(0.1,0.005)),))
    value=replace(base,instruments=(FinancialInstrument(0,"1"),),marks=marks,
        order_bundle=replace(base.order_bundle,instruments=(binding,),initial_risk=risk,
            algorithm_bundle=ExecutionAlgorithmBundle(tasks=(spec,),observations=(observation(1,5,106),)),
            liquidity_bundle=LiquidityExecutionBundle(profile=base.order_bundle.liquidity_bundle.profile,events=(
                book(1,1,bids=((100,10),),asks=((101,10),)),book(2,5,bids=((105,10),),asks=((106,10),))))))
    result=run(value)
    assert [(row["side"],row["fill_price_ticks"],row["fill_delta_lots"]) for row in fills(result)]==[(-1,100,5),(1,106,5)]
    assert result.nav==19970
    assert task_rows(result)[0]["counts"]["actual_exit_fill_lots"]==5


def test_ppm_trailing_distance_rounds_up_without_premature_trigger():
    spec=task(AlgorithmTrailing(source="last",distance=TrailingDistance(kind="ppm",value=50000)),
        place=template(style="market",price_ticks=None))
    result=run(request(spec,books=(book(1,1),book(2,10,bids=((109,10),),asks=((110,10),)),
        book(3,11,bids=((103,10),),asks=((104,10),))),observations=(
            observation(1,10,110),observation(2,11,105),observation(3,12,104))))
    # ceil(110 * .05) = 6 ticks, so stop104, not105.
    assert [(row["economic_at"],row["fill_price_ticks"],row["fill_delta_lots"]) for row in fills(result,side=-1)]==[(12,103,5)]
    assert_finances(result,quote=20015,base=0)
