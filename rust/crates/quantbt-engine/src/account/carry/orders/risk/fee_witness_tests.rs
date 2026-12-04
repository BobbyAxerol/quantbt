//! Source-only regressions for fixed-sequence, full-completion subsets.
//! No partial-partition, order-permutation, or eventual-completion guarantee.

use super::{test_support::*, *};
use crate::{
    account::carry::{CarryActionV1, CarryEventV1},
    orders::{
        budget_v1::{OrderFeeBasisV1, OrderFeeRuleV1},
        execution_v1::financial::fill_math,
    },
};
use quantbt_domain::{
    ids::InstrumentId,
    quantity_contract::{DecimalQuantumV1, RoundingMode},
};
use std::sync::Arc;

fn event() -> CarryEventV1 {
    CarryEventV1 {
        event_id: 77,
        source_id: 77,
        source_sequence: 0,
        economic_at: 100,
        available_at: 100,
        received_at: 100,
        microstep: 0,
        revision: 0,
        causes: vec![],
        fees: vec![],
        action: CarryActionV1::Order(OrderActionV1::Decision { decision_id: 77 }),
    }
}

fn fee(rate: &str, minimum_count: i64) -> OrderFeeRuleV1 {
    OrderFeeRuleV1 {
        currency: 0,
        basis: OrderFeeBasisV1::QuoteNotional,
        rate: rate.parse().unwrap(),
        minimum_count,
    }
}

fn linear(cash: i64, inventory: i64) -> (CarrySessionV1, NativeOrderV1) {
    let (mut session, _) = fixture(cash, inventory);
    session.account.complete_external_cause(77);
    session.economic.insert(77, event());
    Arc::make_mut(&mut session.account.plan).currencies[0].quantum =
        DecimalQuantumV1::new("0.01".parse().unwrap()).unwrap();
    let state = session.order_execution.as_mut().unwrap();
    let binding = state.bindings.get_mut(&0).unwrap();
    binding.lower_price_ticks = Some(100);
    binding.upper_price_ticks = Some(200);
    binding.maker_fees = vec![fee("0.01", 0)];
    binding.taker_fees = binding.maker_fees.clone();
    let mut order = working_order(100, -1, 2);
    order.reserve_price_ticks = 200;
    (session, order)
}

fn actual(
    session: &CarrySessionV1,
    order: &NativeOrderV1,
    role: OrderLiquidityRoleV1,
    ticks: i64,
) -> FinancialOperationV1 {
    let binding = session.effective_order_binding(order).unwrap();
    let plan = &session.account.plan;
    fill_operation(&binding, role, plan, A, -2, ticks, 1 << 61, 100).unwrap()
}

fn fork_apply(session: &CarrySessionV1, operations: &[FinancialOperationV1]) -> FinancialAccountV1 {
    let mut fork = session.account.fork_checkpoint().unwrap();
    fork.apply(
        operations,
        FinancialAdmissionV1::ModelProposal,
        FinancialFaultV1::None,
    )
    .unwrap();
    fork
}

fn assert_unposted(session: &CarrySessionV1, original: &FinancialStateV1) {
    assert_eq!(session.account.state(), original);
    assert_eq!(session.account.operation_count(), 0);
    assert!(session.account.postings().is_empty());
    assert!(session.account.position_postings().is_empty());
}

#[test]
fn linear_sell_proposal_mixes_lower_price_and_upper_fee_without_notional_credit() {
    let (session, order) = linear(100000, 0);
    let original = session.account.state().clone();
    let state = session.order_execution.as_ref().unwrap();
    let next_operation = state.next_operation;
    let binding = session.effective_order_binding(&order).unwrap();
    let witness = session
        .order_risk_completion_witness(&order, &binding, OrderLiquidityRoleV1::Taker, 2)
        .unwrap();
    assert_eq!(witness.price_ticks, 100);
    let preview = witness
        .preview_operation(
            &binding,
            OrderLiquidityRoleV1::Taker,
            &session.account.plan,
            A,
            -2,
            next_operation,
            100,
        )
        .unwrap();
    let operations = session.order_completion_proposal(&order, &event()).unwrap();
    assert_eq!(operations.len(), 1);
    let operation = &operations[0];
    assert_eq!(
        operation.kind,
        FinancialOperationKindV1::PositionFill {
            account: A,
            instrument: InstrumentId(0),
            lots: -2,
            price: "100".parse().unwrap(),
        }
    );
    assert_eq!(
        operation.fees,
        vec![FinancialFeeV1 {
            currency: USD,
            count: 400,
            source_id: 0,
        }]
    );
    assert_eq!(preview.kind, operation.kind);
    assert_eq!(preview.fees, operation.fees);
    assert_eq!(operation.causation_id, Some(77));
    assert_eq!(operation.correlation_id, order.place.order_id);
    assert_eq!(operation.source_event_id, operation.operation_id);
    assert_eq!((operation.economic_at, operation.available_at), (100, 100));
    assert_eq!(session.check_order_risk(&order, &operations, 100), Ok(()));
    // Mixed packets are applied only to disposable risk workspaces.
    let fork = fork_apply(&session, &operations);
    assert_eq!(fork.state().balances[&(A, USD)].available, 99600);
    assert_eq!(fork.state().positions[&(A, InstrumentId(0))].lots, -2);
    let value = fork
        .full_valuation(&state.risk.as_ref().unwrap().frame)
        .unwrap();
    assert_eq!(value.nav, Some(996.0));
    assert_eq!(value.collateral_adjusted_value, Some(996.0));
    assert_eq!(order.reserve_price_ticks, 200);
    assert_eq!(
        session.order_execution.as_ref().unwrap().next_operation,
        next_operation
    );
    assert_unposted(&session, &original);
}

#[test]
fn actual_fill_recheck_keeps_canonical_fees_at_100_105_and_200() {
    let (session, order) = linear(100000, 0);
    let original = session.account.state().clone();
    let risk = session
        .order_execution
        .as_ref()
        .unwrap()
        .risk
        .as_ref()
        .unwrap();
    for (ticks, fee_count, cash, nav) in [
        (100, 200, 99800, 998.0),
        (105, 210, 99790, 1007.9),
        (200, 400, 99600, 1196.0),
    ] {
        let operation = actual(&session, &order, OrderLiquidityRoleV1::Taker, ticks);
        assert_eq!(operation.fees[0].count, fee_count);
        let operations = [operation];
        assert_eq!(session.check_order_risk(&order, &operations, 100), Ok(()));
        assert_eq!(operations[0].fees[0].count, fee_count);
        let fork = fork_apply(&session, &operations);
        assert_eq!(fork.state().balances[&(A, USD)].available, cash);
        let value = fork.full_valuation(&risk.frame).unwrap();
        assert!((value.nav.unwrap() - nav).abs() < 1e-9);
    }
    assert_unposted(&session, &original);
}

#[test]
fn every_actual_tick_dominates_projection_for_open_increase_reduce_close_and_reverse() {
    for (inventory, im, mm) in [
        (3, 10.0, 5.0),
        (-3, 50.0, 25.0),
        (0, 20.0, 10.0),
        (2, 0.0, 0.0),
        (1, 10.0, 5.0),
    ] {
        let (session, order) = linear(100000, inventory);
        let original = session.account.state().clone();
        let risk = session
            .order_execution
            .as_ref()
            .unwrap()
            .risk
            .as_ref()
            .unwrap();
        let profile = &risk.profiles[0];
        assert_eq!(profile.method, RiskMethodV1::Gross);
        assert_eq!(
            (profile.margin.initial_rate, profile.margin.maintenance_rate),
            (0.1, 0.05)
        );
        let mark = risk.frame.instrument_marks[0].unwrap().value;
        assert_eq!(mark, 100.0);
        assert_eq!(risk.frame.fx_to_reporting[0].unwrap().value, 1.0);
        assert_ne!(session.frame.instrument_marks[0].unwrap().value, mark);
        let operations = session.order_completion_proposal(&order, &event()).unwrap();
        let projected = fork_apply(&session, &operations);
        let bound = projected.full_valuation(&risk.frame).unwrap();
        assert!(bound.issues.is_empty());
        assert_eq!(projected.state().balances[&(A, USD)].available, 99600);
        let bound_gross = bound
            .positions
            .iter()
            .map(|position| position.multiplier_units.abs() * mark)
            .sum::<f64>();
        assert_eq!((bound_gross * 0.1, bound_gross * 0.05), (im, mm));
        // Actuals are built independently by the canonical fill constructor.
        for ticks in 100..=200 {
            let operation = actual(&session, &order, OrderLiquidityRoleV1::Taker, ticks);
            assert_eq!(operation.fees[0].count, 2 * ticks);
            let completed = fork_apply(&session, &[operation]);
            let value = completed.full_valuation(&risk.frame).unwrap();
            assert!(value.issues.is_empty());
            assert!(
                projected.state().balances[&(A, USD)].available
                    <= completed.state().balances[&(A, USD)].available
            );
            assert!(
                bound.nav.unwrap() <= value.nav.unwrap() + 1e-9,
                "inventory={inventory}, ticks={ticks}"
            );
            assert!(
                bound.collateral_adjusted_value.unwrap()
                    <= value.collateral_adjusted_value.unwrap() + 1e-9,
                "inventory={inventory}, ticks={ticks}"
            );
            assert_eq!(
                completed.state().positions[&(A, InstrumentId(0))].lots,
                inventory - 2
            );
            assert_eq!(
                value
                    .positions
                    .iter()
                    .map(|p| (p.quantity, p.multiplier_units))
                    .collect::<Vec<_>>(),
                bound
                    .positions
                    .iter()
                    .map(|p| (p.quantity, p.multiplier_units))
                    .collect::<Vec<_>>()
            );
            let actual_gross = value
                .positions
                .iter()
                .map(|position| position.multiplier_units.abs() * mark)
                .sum::<f64>();
            assert_eq!((actual_gross * 0.1, actual_gross * 0.05), (im, mm));
        }
        assert_unposted(&session, &original);
    }
}

#[test]
fn pending_sell_two_and_candidate_sell_two_require_48_not_47_99() {
    for (cash, expected) in [
        (4800, Ok(())),
        (
            4799,
            invalid("order risk initial deficit requires a nonreversing risk reduction"),
        ),
    ] {
        let (mut session, candidate) = linear(cash, 0);
        let original = session.account.state().clone();
        let operations = session
            .order_completion_proposal(&candidate, &event())
            .unwrap();
        assert_eq!(operations[0].fees[0].count, 400);
        assert_eq!(
            session.check_order_risk(&candidate, &operations, 100),
            Ok(())
        );
        let mut other = working_order(101, -1, 2);
        other.reserve_price_ticks = 200;
        let pending_operations = session.order_completion_proposal(&other, &event()).unwrap();
        assert_eq!(pending_operations[0].fees[0].count, 400);
        assert_eq!(
            session.check_order_risk(&other, &pending_operations, 100),
            Ok(())
        );
        pending(&mut session, other);
        // Each one-fill baseline is solvent; jointly cash - 8 must cover IM 40.
        assert_eq!(
            session.check_order_risk(&candidate, &operations, 100),
            expected
        );
        assert_unposted(&session, &original);
    }
}

#[test]
fn fee_bound_uses_canonical_signed_max_with_rounding_minima_and_rebates() {
    let (mut session, order) = linear(100000, 0);
    let original = session.account.state().clone();
    let state = session.order_execution.as_mut().unwrap();
    let binding = state.bindings.get_mut(&0).unwrap();
    let mut per_lot = fee("0.25", 0);
    per_lot.basis = OrderFeeBasisV1::NativePerLot;
    binding.taker_fees = vec![
        fee("0.010025", 0),
        fee("0.01", 350),
        fee("0.001", 50),
        fee("-0.01", 0),
        fee("-0.001", 30),
        fee("0", 25),
        per_lot,
    ];
    let lower = actual(&session, &order, OrderLiquidityRoleV1::Taker, 100);
    let upper = actual(&session, &order, OrderLiquidityRoleV1::Taker, 200);
    let operations = session.order_completion_proposal(&order, &event()).unwrap();
    let low_counts = [200, 350, 50, -200, -30, 25, 50];
    let high_counts = [401, 400, 50, -400, -40, 25, 50];
    let expected = [401, 400, 50, -200, -30, 25, 50];
    assert_eq!(operations[0].fees.len(), expected.len());
    for (i, &count) in expected.iter().enumerate() {
        assert_eq!(lower.fees[i].count, low_counts[i]);
        assert_eq!(upper.fees[i].count, high_counts[i]);
        assert_eq!(count, low_counts[i].max(high_counts[i]));
        assert_eq!(
            operations[0].fees[i],
            FinancialFeeV1 {
                currency: USD,
                count,
                source_id: i as u64,
            }
        );
    }
    assert_unposted(&session, &original);
}

#[test]
fn completion_fee_bound_preserves_the_selected_maker_or_taker_role() {
    let (mut session, mut order) = linear(100000, 0);
    let original = session.account.state().clone();
    session
        .order_execution
        .as_mut()
        .unwrap()
        .bindings
        .get_mut(&0)
        .unwrap()
        .maker_fees = vec![fee("0.005", 0)];
    for (post_only, role, count) in [
        (false, OrderLiquidityRoleV1::Taker, 400),
        (true, OrderLiquidityRoleV1::Maker, 200),
    ] {
        order.place.post_only = post_only;
        let operations = session.order_completion_proposal(&order, &event()).unwrap();
        assert_eq!(operations[0].fees[0].count, count);
        assert_eq!(operations[0].fees, actual(&session, &order, role, 200).fees);
        assert_eq!(session.check_order_risk(&order, &operations, 100), Ok(()));
    }
    assert_unposted(&session, &original);
}

#[test]
fn unsupported_linear_fee_proofs_fail_closed_before_preview() {
    for (case, message) in [
        (
            0,
            "linear fee witness requires linear unit quote collateral",
        ),
        (1, "linear fee witness requires configured gross risk"),
        (
            2,
            "SELL risk repricing with price-dependent third-currency fees unsupported",
        ),
        (3, "linear fee witness requires configured gross risk"),
    ] {
        let (mut session, order) = linear(100000, 0);
        let original = session.account.state().clone();
        let state = session.order_execution.as_mut().unwrap();
        match case {
            0 => state.risk.as_mut().unwrap().profiles[0].collateral[0].tiers[0].factor = 0.9,
            1 => state.risk.as_mut().unwrap().profiles[0].method = RiskMethodV1::Scenario,
            2 => state.bindings.get_mut(&0).unwrap().taker_fees[0].currency = u32::from(ALT.0),
            _ => state.risk = None,
        }
        let error = session
            .order_completion_proposal(&order, &event())
            .unwrap_err();
        assert_eq!(error, FinancialErrorV1::InvalidInput(message));
        assert!(risk_price_rejection(&error));
        assert_unposted(&session, &original);
    }
}

#[test]
fn mixed_fee_witness_does_not_refresh_future_or_stale_marks_or_profiles() {
    for (profile, future) in [(false, false), (false, true), (true, false), (true, true)] {
        let (mut session, order) = linear(100000, 0);
        let original = session.account.state().clone();
        let risk = session
            .order_execution
            .as_mut()
            .unwrap()
            .risk
            .as_mut()
            .unwrap();
        if profile {
            risk.profiles[0].available_at = if future { 102 } else { 100 };
            risk.profiles[0].maximum_age_ns = if future { 1000 } else { 0 };
        } else {
            let mark = risk.frame.instrument_marks[0].as_mut().unwrap();
            mark.available_at = if future { 102 } else { 100 };
            mark.maximum_age_ns = if future { 1000 } else { 0 };
        }
        let unchanged = risk.clone();
        let mut frontier = event();
        frontier.economic_at = 101;
        frontier.available_at = 101;
        frontier.received_at = 101;
        let operations = session
            .order_completion_proposal(&order, &frontier)
            .unwrap();
        assert_eq!(operations[0].fees[0].count, 400);
        assert_eq!(
            session.check_order_risk(&order, &operations, 101),
            invalid("order risk valuation/profile unavailable")
        );
        assert_eq!(
            session
                .order_execution
                .as_ref()
                .unwrap()
                .risk
                .as_ref()
                .unwrap(),
            &unchanged
        );
        assert_unposted(&session, &original);
    }
}

#[test]
fn ceiling_aggregate_fee_does_not_replace_split_fee_reservation_or_actual_recheck() {
    let (mut session, mut order) = linear(100000, 0);
    let original = session.account.state().clone();
    let currency = &mut Arc::make_mut(&mut session.account.plan).currencies[0];
    currency.quantum = DecimalQuantumV1::new("1".parse().unwrap()).unwrap();
    currency.rounding = RoundingMode::Ceiling;
    let state = session.order_execution.as_mut().unwrap();
    let binding = state.bindings.get_mut(&0).unwrap();
    binding.lower_price_ticks = Some(10);
    binding.upper_price_ticks = Some(11);
    order.place.style = OrderStyleV1::Limit { price_ticks: 10 };
    order.reserve_price_ticks = 11;
    let binding = session.effective_order_binding(&order).unwrap();
    let math = fill_math(
        &binding,
        OrderLiquidityRoleV1::Taker,
        -1,
        &session.account.plan,
    )
    .unwrap();
    for ticks in [10, 11] {
        let aggregate = actual(&session, &order, OrderLiquidityRoleV1::Taker, ticks);
        let singles = [1_u64, 2].map(|offset| {
            fill_operation(
                &binding,
                OrderLiquidityRoleV1::Taker,
                &session.account.plan,
                A,
                -1,
                ticks,
                (1 << 61) + offset,
                100,
            )
            .unwrap()
        });
        assert_eq!(aggregate.fees[0].count, 1);
        assert_eq!(singles[0].fees[0].count, 1);
        assert_eq!(singles[1].fees[0].count, 1);
        assert_eq!(
            singles.iter().map(|fill| fill.fees[0].count).sum::<i64>(),
            2
        );
        assert_eq!(
            math.split_fee_debit_bounds(2, binding.price_quantum.amount(ticks).unwrap())
                .unwrap(),
            vec![(0, 2)]
        );
        // Recheck this actual packet unchanged, not every eventual fill partition.
        let operations = [aggregate];
        assert_eq!(session.check_order_risk(&order, &operations, 100), Ok(()));
        assert_eq!(operations[0].fees[0].count, 1);
    }
    assert_unposted(&session, &original);
}
