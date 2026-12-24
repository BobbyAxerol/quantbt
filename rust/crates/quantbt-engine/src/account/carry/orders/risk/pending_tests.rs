//! Source-only pending-completion witnesses; execution requires separate admission.
//! These check risk preflight, not matcher commits or depth-book consumption.

use super::{pending::PendingCompletion, test_support::*, *};
use crate::orders::{
    budget_v1::{OrderFeeBasisV1, OrderFeeRuleV1, OrderQuoteBudgetModeV1, OrderQuoteBudgetV1},
    execution_v1::financial::fill_math,
};
use quantbt_domain::{
    ids::{AccountId, InstrumentId},
    quantity_contract::DecimalQuantumV1,
};
use std::sync::Arc;

fn quote_order(id: u64, mode: OrderQuoteBudgetModeV1) -> NativeOrderV1 {
    let mut order = working_order(id, 1, 1000);
    order.place.symbol = 1;
    order.place.demand = OrderDemandV1::Quote { count: 1000, mode };
    order.quote_budget = Some(OrderQuoteBudgetV1 {
        target_count: 1000,
        spent_notional_count: 999,
        spent_quote_fee_debit_count: 0,
        mode,
    });
    order
}

fn dust(id: u64) -> NativeOrderV1 {
    quote_order(id, OrderQuoteBudgetModeV1::TradeNotional)
}

fn classify(session: &CarrySessionV1, order: &NativeOrderV1) -> FinancialResult<PendingCompletion> {
    let binding = session.effective_order_binding(order)?;
    let lots = session.demand_lots(
        order,
        order.reserve_price_ticks,
        OrderLiquidityRoleV1::Taker,
        binding.maximum_lots,
    )?;
    session.pending_completion(order, &binding, OrderLiquidityRoleV1::Taker, lots)
}

fn read_only<T>(session: &CarrySessionV1, check: impl FnOnce() -> T) -> T {
    let state = session.account.state().clone();
    let history = session.account.history.clone();
    let postings = session.account.postings().to_vec();
    let applied = session.account.applied.clone();
    let sources = session.account.source_applied.clone();
    let generation = session.account.generation;
    let before = session.order_execution.as_ref().unwrap().clone();
    let result = check();
    let after = session.order_execution.as_ref().unwrap();
    assert_eq!(session.account.state(), &state);
    assert_eq!(session.account.history, history);
    assert_eq!(session.account.postings(), postings.as_slice());
    assert_eq!(session.account.applied, applied);
    assert_eq!(session.account.source_applied, sources);
    assert_eq!(session.account.generation, generation);
    assert_eq!(session.account.operation_count(), history.len());
    assert_eq!(after.generation, before.generation);
    assert_eq!(after.next_operation, before.next_operation);
    assert_eq!(after.next_report, before.next_report);
    assert_eq!(after.next_event, before.next_event);
    assert_eq!(after.next_priority, before.next_priority);
    assert_eq!(after.orders.stats(), before.orders.stats());
    assert_eq!(after.received, before.received);
    assert_eq!(after.received_report_ids, before.received_report_ids);
    assert_eq!(after.liquidity, before.liquidity);
    assert_eq!(after.liquidity_queue, before.liquidity_queue);
    assert_eq!(after.risk, before.risk);
    assert_eq!(after.commands.len(), before.commands.len());
    assert_eq!(after.reports.len(), before.reports.len());
    let active =
        |orders: &OrderExecutionStateV1| orders.indexes.active_priority_iter().collect::<Vec<_>>();
    assert_eq!(active(after), active(&before));
    for (handle, old) in before.orders.iter() {
        let current = after.orders.get(handle).unwrap();
        assert_eq!(current.place, old.place);
        assert_eq!(current.lifecycle, old.lifecycle);
        assert_eq!(current.quote_budget, old.quote_budget);
        assert_eq!(current.actual_fill_lots, old.actual_fill_lots);
        assert_eq!(current.reservation_id, old.reservation_id);
        assert_eq!(current.reserve_price_ticks, old.reserve_price_ticks);
        assert_eq!(current.sequence, old.sequence);
        assert_eq!(current.last_command_id, old.last_command_id);
    }
    let volumes = |orders: &OrderExecutionStateV1| {
        orders
            .fee_rules
            .iter()
            .map(|(key, (_, volume))| (*key, volume.count(), volume.next_execution_ordinal()))
            .collect::<Vec<_>>()
    };
    assert_eq!(volumes(after), volumes(&before));
    result
}

fn reserve(session: &mut CarrySessionV1, owner: AccountId, id: u64) {
    let operation = FinancialOperationV1 {
        operation_id: id,
        source_event_id: id,
        causation_id: None,
        correlation_id: id,
        economic_at: 100,
        available_at: 100,
        definition_revision: 1,
        revision: 0,
        kind: FinancialOperationKindV1::Reserve(FinancialReservationV1 {
            id,
            account: owner,
            parent_id: 101,
            package_id: 0,
            remaining: vec![ResourceAmountV1 {
                currency: USD,
                count: 5,
            }],
        }),
        fees: vec![],
        reservation: None,
    };
    session
        .account
        .apply(
            &[operation],
            FinancialAdmissionV1::ModelProposal,
            FinancialFaultV1::None,
        )
        .unwrap();
}

fn eth_remainder() -> (CarrySessionV1, NativeOrderV1) {
    // Reconstruct saved sizing inputs, not the original account's fill history.
    let (mut session, _) = fixture(2_000_000_000_000, 0);
    let plan = Arc::make_mut(&mut session.account.plan);
    plan.currencies[0].quantum = DecimalQuantumV1::new("0.00000001".parse().unwrap()).unwrap();
    plan.currencies[1].quantum = DecimalQuantumV1::new("0.0001".parse().unwrap()).unwrap();
    let binding = session
        .order_execution
        .as_mut()
        .unwrap()
        .bindings
        .get_mut(&1)
        .unwrap();
    binding.price_quantum = DecimalQuantumV1::new("0.01".parse().unwrap()).unwrap();
    binding.quantity_quantum = plan.currencies[1].quantum;
    binding.maximum_lots = 1_000_000_000;
    binding.upper_price_ticks = Some(478_534);
    let fee = OrderFeeRuleV1 {
        currency: 0,
        basis: OrderFeeBasisV1::QuoteNotional,
        rate: "0.0004".parse().unwrap(),
        minimum_count: 0,
    };
    binding.maker_fees = vec![fee];
    binding.taker_fees = vec![fee];
    let mut order = working_order(101, 1, 200_000_000_000);
    order.place.symbol = 1;
    order.place.demand = OrderDemandV1::Quote {
        count: 200_000_000_000,
        mode: OrderQuoteBudgetModeV1::FeeInclusive,
    };
    order.place.style = OrderStyleV1::Limit {
        price_ticks: 478_534,
    };
    order.reserve_price_ticks = 478_534;
    order.quote_budget = Some(OrderQuoteBudgetV1 {
        target_count: 200_000_000_000,
        spent_notional_count: 199_907_145_300,
        spent_quote_fee_debit_count: 79_962_858,
        mode: OrderQuoteBudgetModeV1::FeeInclusive,
    });
    (session, order)
}

#[test]
fn exact_eth_remainder_is_noop_only_at_reserve_price() {
    let (session, order) = eth_remainder();
    let binding = session.effective_order_binding(&order).unwrap();
    let math = fill_math(
        &binding,
        OrderLiquidityRoleV1::Taker,
        1,
        &session.account.plan,
    )
    .unwrap();
    let fill = math
        .amounts(5251, binding.price_quantum.amount(380_703).unwrap())
        .unwrap();
    assert_eq!(fill.notional_count, 199_907_145_300);
    assert_eq!(fill.quote_fee_debit_count, 79_962_858);
    assert_eq!(fill.fees, vec![(0, 79_962_858)]);
    let budget = order.quote_budget.unwrap();
    assert_eq!(budget.consumed_by(&fill), Ok(199_987_108_158));
    assert_eq!(budget.remaining(), Ok(12_891_842));
    let first = math
        .amounts(1, binding.price_quantum.amount(478_534).unwrap())
        .unwrap();
    assert_eq!(first.notional_count, 47_853_400);
    assert_eq!(first.quote_fee_debit_count, 19_141);
    assert_eq!(budget.consumed_by(&first), Ok(47_872_541));
    assert_eq!(
        read_only(&session, || classify(&session, &order)),
        Ok(PendingCompletion::NoOpAtReservePrice)
    );
    assert_eq!(
        session.demand_lots(&order, 100_000, OrderLiquidityRoleV1::Taker, 1_000_000_000),
        Ok(1)
    );
    let repriced = math
        .amounts(1, binding.price_quantum.amount(100_000).unwrap())
        .unwrap();
    assert_eq!(budget.consumed_by(&repriced), Ok(10_004_000));
}

#[test]
fn both_quote_modes_allow_only_the_proved_affordability_zero() {
    let (session, _) = fixture(20_000, 0);
    for mode in [
        OrderQuoteBudgetModeV1::TradeNotional,
        OrderQuoteBudgetModeV1::FeeInclusive,
    ] {
        let order = quote_order(101, mode);
        assert_eq!(order.quote_budget.unwrap().remaining(), Ok(1));
        assert_eq!(
            read_only(&session, || classify(&session, &order)),
            Ok(PendingCompletion::NoOpAtReservePrice)
        );
    }
}

#[test]
fn positive_completion_keeps_its_lots_without_becoming_a_noop() {
    let (session, _) = fixture(20_000, 0);
    let order = working_order(101, 1, 7);
    assert_eq!(
        read_only(&session, || classify(&session, &order)),
        Ok(PendingCompletion::ExecutablePacket { lots: 7 })
    );
}

#[test]
fn zero_without_token_does_not_create_a_reservation_or_allocate_ids() {
    let (mut session, candidate) = fixture(20_000, 0);
    pending(&mut session, dust(101));
    assert_eq!(
        read_only(&session, || session.check_order_risk(
            &candidate,
            &[proposed(&session, &candidate, 100)],
            100
        )),
        Ok(())
    );
    assert!(session.account.state().reservations.is_empty());
    assert_eq!(session.account.operation_count(), 0);
}

#[test]
fn existing_zero_reservation_stays_physically_reserved_and_unchanged() {
    let (mut session, candidate) = fixture(20_000, 0);
    reserve(&mut session, A, 55);
    let mut order = dust(101);
    order.reservation_id = Some(55);
    pending(&mut session, order);
    assert_eq!(
        read_only(&session, || session.check_order_risk(
            &candidate,
            &[proposed(&session, &candidate, 100)],
            100
        )),
        Ok(())
    );
    assert_eq!(
        session.account.state().reservations[&55].remaining,
        vec![ResourceAmountV1 {
            currency: USD,
            count: 5
        }]
    );
    assert_eq!(session.account.state().balances[&(A, USD)].reserved, 5);
    assert_eq!(session.account.operation_count(), 1);
}

#[test]
fn zero_pending_cannot_borrow_candidate_provisional_token_semantics() {
    let (mut session, candidate) = fixture(20_000, 0);
    let mut order = dust(101);
    order.reservation_id = Some(55);
    pending(&mut session, order);
    assert_eq!(
        read_only(&session, || session.check_order_risk(
            &candidate,
            &[proposed(&session, &candidate, 100)],
            100
        )),
        Err(FinancialErrorV1::InvalidReservation)
    );
}

#[test]
fn another_legitimate_accounts_token_cannot_fund_a_zero_pending() {
    let (mut session, candidate) = fixture(20_000, 0);
    let other = AccountId(1);
    Arc::make_mut(&mut session.account.plan)
        .accounts
        .push(other);
    let balance = NativeBalanceV1 {
        available: 100,
        ..Default::default()
    };
    session.account.state.balances.insert((other, USD), balance);
    session
        .account
        .opening
        .balances
        .insert((other, USD), balance);
    reserve(&mut session, other, 55);
    let mut order = dust(101);
    order.reservation_id = Some(55);
    assert_eq!(
        read_only(&session, || classify(&session, &order)),
        Err(FinancialErrorV1::InvalidReservation)
    );
    order.place.account = other;
    assert_eq!(
        read_only(&session, || classify(&session, &order)),
        Ok(PendingCompletion::NoOpAtReservePrice)
    );
    order.place.account = A;
    pending(&mut session, order);
    assert_eq!(
        read_only(&session, || session.check_order_risk(
            &candidate,
            &[proposed(&session, &candidate, 100)],
            100
        )),
        Err(FinancialErrorV1::InvalidReservation)
    );
}

#[test]
fn seven_zero_pending_plus_candidate_fit_the_logical_capacity() {
    let (mut session, candidate) = fixture(20_000, 0);
    for id in 101..108 {
        pending(&mut session, dust(id));
    }
    assert_eq!(session.order_execution.as_ref().unwrap().orders.len(), 7);
    assert_eq!(
        read_only(&session, || session.check_order_risk(
            &candidate,
            &[proposed(&session, &candidate, 100)],
            100
        )),
        Ok(())
    );
}

#[test]
fn eight_zero_pending_plus_candidate_still_exceed_the_logical_capacity() {
    let (mut session, candidate) = fixture(20_000, 0);
    for id in 101..109 {
        pending(&mut session, dust(id));
    }
    assert_eq!(
        read_only(&session, || session.check_order_risk(
            &candidate,
            &[proposed(&session, &candidate, 100)],
            100
        )),
        invalid("order risk completion envelope exceeds eight packets")
    );
}

#[test]
fn candidate_already_in_arena_is_not_counted_twice() {
    let (mut session, candidate) = fixture(20_000, 0);
    pending(&mut session, candidate.clone());
    for id in 101..108 {
        pending(&mut session, dust(id));
    }
    assert_eq!(session.order_execution.as_ref().unwrap().orders.len(), 8);
    assert_eq!(
        read_only(&session, || session.check_order_risk(
            &candidate,
            &[proposed(&session, &candidate, 100)],
            100
        )),
        Ok(())
    );
}

#[test]
fn interleaved_noops_preserve_dense_reduce_only_and_candidate_bits() {
    let (mut session, _) = fixture(10_000, 5);
    let mut candidate = working_order(100, -1, 1);
    candidate.place.reduce_only = true;
    let mut reduction = working_order(102, -1, 1);
    reduction.place.reduce_only = true;
    pending(&mut session, dust(101));
    pending(&mut session, reduction);
    pending(&mut session, dust(103));
    pending(&mut session, working_order(104, 1, 1));
    pending(&mut session, dust(105));
    assert_eq!(
        read_only(&session, || session.check_order_risk(
            &candidate,
            &[proposed(&session, &candidate, 100)],
            100
        )),
        Ok(())
    );
    assert_eq!(
        session.account.state().positions[&(A, InstrumentId(0))].lots,
        5
    );
}

#[test]
fn noops_do_not_hide_reduce_only_reversal_in_a_joint_subset() {
    let (mut session, _) = fixture(10_000, 3);
    let mut candidate = working_order(100, -1, 2);
    candidate.place.reduce_only = true;
    let mut reduction = working_order(102, -1, 2);
    reduction.place.reduce_only = true;
    pending(&mut session, dust(101));
    pending(&mut session, reduction);
    pending(&mut session, dust(103));
    assert_eq!(
        read_only(&session, || session.check_order_risk(
            &candidate,
            &[proposed(&session, &candidate, 100)],
            100
        )),
        invalid("pending reduce-only completion requires path-dependent sizing")
    );
}

#[test]
fn positive_pending_still_enforces_joint_initial_margin_after_a_noop() {
    let (mut session, _) = fixture(120, 10);
    let candidate = working_order(100, 1, 1);
    assert_eq!(
        session.check_order_risk(&candidate, &[proposed(&session, &candidate, 100)], 100),
        Ok(())
    );
    pending(&mut session, dust(101));
    pending(&mut session, working_order(102, 1, 2));
    pending(&mut session, dust(103));
    assert_eq!(
        read_only(&session, || session.check_order_risk(
            &candidate,
            &[proposed(&session, &candidate, 100)],
            100
        )),
        invalid("order risk initial deficit requires a nonreversing risk reduction")
    );
}

#[test]
fn noops_do_not_bypass_stale_risk_in_either_preflight() {
    let (mut session, candidate) = fixture(70, 10);
    pending(&mut session, dust(101));
    session
        .order_execution
        .as_mut()
        .unwrap()
        .risk
        .as_mut()
        .unwrap()
        .profiles[0]
        .maximum_age_ns = 0;
    let operations = [proposed(&session, &candidate, 101)];
    assert_eq!(
        read_only(&session, || session.check_order_risk(
            &candidate,
            &operations,
            101
        )),
        invalid("order risk valuation/profile unavailable")
    );
    assert_eq!(
        read_only(&session, || session.check_depth_order_risk(
            &candidate,
            &operations,
            101
        )),
        invalid("order risk valuation/profile unavailable")
    );
}

#[test]
fn noops_do_not_replace_missing_risk_marks_with_zero() {
    let (mut session, candidate) = fixture(70, 10);
    pending(&mut session, dust(101));
    session
        .order_execution
        .as_mut()
        .unwrap()
        .risk
        .as_mut()
        .unwrap()
        .frame
        .instrument_marks[0] = None;
    assert_eq!(
        read_only(&session, || session.check_order_risk(
            &candidate,
            &[proposed(&session, &candidate, 100)],
            100
        )),
        invalid("order risk valuation/profile unavailable")
    );
}

#[test]
fn repriced_eth_remainder_is_checked_as_a_fresh_candidate_not_cached_noop() {
    let (mut session, candidate) = eth_remainder();
    pending(&mut session, candidate.clone());
    assert_eq!(
        classify(&session, &candidate),
        Ok(PendingCompletion::NoOpAtReservePrice)
    );
    let binding = session.effective_order_binding(&candidate).unwrap();
    let operation = fill_operation(
        &binding,
        OrderLiquidityRoleV1::Taker,
        &session.account.plan,
        A,
        1,
        100_000,
        1 << 61,
        101,
    )
    .unwrap();
    assert_eq!(operation.fees[0].count, 4000);
    assert_eq!(
        read_only(&session, || session.check_order_risk(
            &candidate,
            std::slice::from_ref(&operation),
            101
        )),
        Ok(())
    );
    session
        .account
        .state
        .balances
        .get_mut(&(A, USD))
        .unwrap()
        .available = 9_000_000;
    session
        .account
        .opening
        .balances
        .get_mut(&(A, USD))
        .unwrap()
        .available = 9_000_000;
    assert_eq!(
        read_only(&session, || session.check_order_risk(
            &candidate,
            &[operation],
            101
        )),
        Err(FinancialErrorV1::InsufficientSpendable)
    );
}

#[test]
fn repriced_candidate_still_needs_current_risk_observations() {
    let (mut session, candidate) = eth_remainder();
    pending(&mut session, candidate.clone());
    assert_eq!(
        classify(&session, &candidate),
        Ok(PendingCompletion::NoOpAtReservePrice)
    );
    session
        .order_execution
        .as_mut()
        .unwrap()
        .risk
        .as_mut()
        .unwrap()
        .profiles[0]
        .maximum_age_ns = 0;
    let binding = session.effective_order_binding(&candidate).unwrap();
    let operation = fill_operation(
        &binding,
        OrderLiquidityRoleV1::Taker,
        &session.account.plan,
        A,
        1,
        100_000,
        1 << 61,
        101,
    )
    .unwrap();
    assert_eq!(
        read_only(&session, || session.check_order_risk(
            &candidate,
            &[operation],
            101
        )),
        invalid("order risk valuation/profile unavailable")
    );
}

#[test]
fn repriced_multi_price_packet_uses_depth_preflight_without_claiming_book_consumption() {
    let (mut session, _) = fixture(20_000, 0);
    let mut candidate = dust(100);
    candidate
        .quote_budget
        .as_mut()
        .unwrap()
        .spent_notional_count = 997;
    pending(&mut session, candidate.clone());
    pending(&mut session, dust(101));
    assert_eq!(
        classify(&session, &candidate),
        Ok(PendingCompletion::NoOpAtReservePrice)
    );
    assert_eq!(
        session.demand_lots(&candidate, 1, OrderLiquidityRoleV1::Taker, 100),
        Ok(3)
    );
    let binding = session.effective_order_binding(&candidate).unwrap();
    let operations = [
        fill_operation(
            &binding,
            OrderLiquidityRoleV1::Taker,
            &session.account.plan,
            A,
            1,
            1,
            801,
            101,
        )
        .unwrap(),
        fill_operation(
            &binding,
            OrderLiquidityRoleV1::Taker,
            &session.account.plan,
            A,
            1,
            2,
            802,
            101,
        )
        .unwrap(),
    ];
    assert_eq!(
        read_only(&session, || session.check_order_risk(
            &candidate,
            &operations,
            101
        )),
        invalid("order risk packet needs one same-side principal across price levels")
    );
    assert_eq!(
        read_only(&session, || session.check_depth_order_risk(
            &candidate,
            &operations,
            101
        )),
        Ok(())
    );
    session
        .account
        .state
        .balances
        .get_mut(&(A, USD))
        .unwrap()
        .available = 2;
    session
        .account
        .opening
        .balances
        .get_mut(&(A, USD))
        .unwrap()
        .available = 2;
    assert_eq!(
        read_only(&session, || session.check_depth_order_risk(
            &candidate,
            &operations,
            101
        )),
        Err(FinancialErrorV1::InsufficientSpendable)
    );
}

#[test]
fn zero_pending_never_makes_an_empty_candidate_packet_valid() {
    let (mut session, candidate) = fixture(20_000, 0);
    pending(&mut session, dust(101));
    assert_eq!(
        read_only(&session, || session.check_order_risk(&candidate, &[], 100)),
        Err(FinancialErrorV1::Capacity)
    );
    assert_eq!(
        read_only(&session, || session.check_depth_order_risk(
            &candidate,
            &[],
            100
        )),
        Err(FinancialErrorV1::Capacity)
    );
}

#[test]
fn quote_completion_cannot_reuse_the_filled_lots_after_repricing() {
    let (session, _) = fixture(20_000, 0);
    for mode in [
        OrderQuoteBudgetModeV1::TradeNotional,
        OrderQuoteBudgetModeV1::FeeInclusive,
    ] {
        let mut order = quote_order(101, mode);
        let mut binding = session.effective_order_binding(&order).unwrap();
        binding.maximum_lots = 5;
        order.quote_budget.as_mut().unwrap().spent_notional_count = 300;
        order.actual_fill_lots = 3;
        for ticks in [80, 100] {
            for (available, expected) in [(1, 1), (2, 2), (7, 2)] {
                assert_eq!(
                    session.demand_lots_with_binding(
                        &order,
                        &binding,
                        ticks,
                        OrderLiquidityRoleV1::Maker,
                        available
                    ),
                    Ok(expected)
                );
            }
        }
    }
}

#[test]
fn clipped_pending_still_blocks_another_fill_on_the_same_key_even_at_zero() {
    for held in [0, 3] {
        let (mut session, _) = fixture(10_000, held);
        let candidate = working_order(100, 1, 2);
        let mut reduction = working_order(102, -1, 4);
        reduction.place.reduce_only = true;
        pending(&mut session, reduction);
        assert_eq!(
            read_only(&session, || session.check_order_risk(
                &candidate,
                &[proposed(&session, &candidate, 100)],
                100
            )),
            invalid("pending reduce-only completion requires path-dependent sizing")
        );
    }
}

#[test]
fn clipped_pending_uses_real_lots_and_a_dense_mask_without_consuming_spot_cash_twice() {
    for held in [0, 3] {
        for reduction_first in [true, false] {
            let (mut session, _) = fixture(10_000, held);
            let mut reduction = working_order(if reduction_first { 101 } else { 103 }, -1, 4);
            reduction.place.reduce_only = true;
            let mut spot = working_order(102, 1, 1);
            spot.place.symbol = 1;
            pending(&mut session, reduction);
            pending(&mut session, spot);
            let template = session
                .order_execution
                .as_ref()
                .unwrap()
                .risk
                .as_ref()
                .unwrap();
            let mut request = session.current_order_risk_request(template, 100).unwrap();
            let (reductions, _) = read_only(&session, || {
                session.pending_order_risk(&mut request, None, &[], true, None, |_| true)
            })
            .unwrap();
            assert_eq!(request.commitments.len(), 1 + usize::from(held > 0));
            assert_eq!(reductions.len(), usize::from(held > 0));
            if held > 0 {
                let index = usize::from(!reduction_first);
                assert_eq!(reductions[0].bit, 1 << index);
                let fill = request.commitments[index].operations.last().unwrap();
                assert_eq!(fill.kind.position_fill().unwrap().3, -held);
            }
            let other = request
                .commitments
                .iter()
                .find(|p| p.commitment_id == 102)
                .unwrap();
            assert_eq!(other.operations.len(), 1);
        }
    }
}

#[test]
fn an_unposted_maker_rebate_never_funds_another_order() {
    // Four pending lots, five requested, 10 margin per lot: 90 is needed.
    for currency in [USD, ALT] {
        for side in [1, -1] {
            for (cash, accepted) in [(89, false), (90, true)] {
                let (mut session, _) = fixture(cash, 0);
                let state = session.order_execution.as_mut().unwrap();
                state.bindings.get_mut(&0).unwrap().maker_fees = vec![OrderFeeRuleV1 {
                    currency: u32::from(currency.0),
                    basis: OrderFeeBasisV1::NativePerLot,
                    rate: "-2".parse().unwrap(),
                    minimum_count: 0,
                }];
                let mut maker = working_order(101, side, 4);
                maker.place.post_only = true;
                pending(&mut session, maker);
                let taker = working_order(100, side, 5);
                let fill = proposed(&session, &taker, 100);
                let result = read_only(&session, || session.check_order_risk(&taker, &[fill], 100));
                assert_eq!(
                    result.is_ok(),
                    accepted,
                    "{currency:?} {side} {cash} {result:?}"
                );
            }
        }
    }
}
