use super::test_support::*;
use super::*;
use quantbt_domain::ids::InstrumentId;

#[test]
fn install_and_report_headroom_is_checked_together_before_financial_commit() {
    let (mut session, _) = fixture(20000, 0);
    let original = session.account.state().clone();
    session.order_execution.as_mut().unwrap().generation = u64::MAX - 2;
    assert_eq!(
        session.preflight_order_install(2, 3),
        Err(FinancialErrorV1::Overflow)
    );
    assert_eq!(session.preflight_order_install(1, 3), Ok(()));
    assert_eq!(session.account.state(), &original);
    assert_eq!(session.account.operation_count(), 0);
    session.order_execution.as_mut().unwrap().next_operation = (1 << 62) - 3;
    assert_eq!(
        session.preflight_order_install(1, 3),
        Err(FinancialErrorV1::Capacity)
    );
    assert_eq!(session.account.state(), &original);
}

#[test]
fn depth_risk_accepts_only_same_principal_side_with_legacy_guard_preserved() {
    let (session, _) = fixture(20000, 0);
    let candidate = working_order(40, 1, 5);
    let binding = session.order_binding(&candidate).unwrap();
    let operations = [
        fill_operation(
            binding,
            OrderLiquidityRoleV1::Taker,
            &session.account.plan,
            A,
            2,
            100,
            801,
            100,
        )
        .unwrap(),
        fill_operation(
            binding,
            OrderLiquidityRoleV1::Taker,
            &session.account.plan,
            A,
            3,
            101,
            802,
            100,
        )
        .unwrap(),
    ];
    assert!(
        session
            .check_order_risk(&candidate, &operations, 100)
            .is_err()
    );
    assert_eq!(
        session.check_depth_order_risk(&candidate, &operations, 100),
        Ok(())
    );
    let mut changed = operations.clone();
    if let FinancialOperationKindV1::PositionFill { ref mut lots, .. } = changed[1].kind {
        *lots = -3;
    }
    assert!(
        session
            .check_depth_order_risk(&candidate, &changed, 100)
            .is_err()
    );
    assert_eq!(session.account.operation_count(), 0);
}

#[test]
fn multi_price_close_cannot_reverse_without_risk_by_checking_each_old_position_again() {
    let (mut session, _) = fixture(20000, 5);
    session.order_execution.as_mut().unwrap().risk = None;
    let mut candidate = working_order(40, -1, 6);
    candidate.place.reduce_only = true;
    let binding = session.order_binding(&candidate).unwrap();
    let operations = [
        fill_operation(
            binding,
            OrderLiquidityRoleV1::Taker,
            &session.account.plan,
            A,
            -3,
            100,
            801,
            100,
        )
        .unwrap(),
        fill_operation(
            binding,
            OrderLiquidityRoleV1::Taker,
            &session.account.plan,
            A,
            -3,
            99,
            802,
            100,
        )
        .unwrap(),
    ];
    assert!(
        session
            .check_depth_order_risk(&candidate, &operations, 100)
            .is_err()
    );
    assert_eq!(
        session.account.state().positions[&(A, InstrumentId(0))].lots,
        5
    );
}

#[test]
fn reserve_covers_split_fee_rounding_when_one_lot_fee_rounds_to_zero() {
    let (mut session, _) = fixture(1000, 0);
    let fee = crate::orders::budget_v1::OrderFeeRuleV1 {
        currency: 0,
        basis: crate::orders::budget_v1::OrderFeeBasisV1::QuoteNotional,
        rate: "0.002".parse().unwrap(),
        minimum_count: 0,
    };
    let binding = session
        .order_execution
        .as_mut()
        .unwrap()
        .bindings
        .get_mut(&0)
        .unwrap();
    binding.maker_fees = vec![fee];
    binding.taker_fees = vec![fee];
    let binding = binding.clone();
    let order = working_order(777, 1, 30);
    let event = crate::account::carry::CarryEventV1 {
        event_id: 77,
        source_id: 1,
        source_sequence: 0,
        economic_at: 100,
        available_at: 100,
        received_at: 100,
        microstep: 0,
        revision: 0,
        causes: vec![],
        fees: vec![],
        action: crate::account::carry::CarryActionV1::Order(OrderActionV1::Decision {
            decision_id: 77,
        }),
    };
    let math = crate::orders::execution_v1::financial::fill_math(
        &binding,
        OrderLiquidityRoleV1::Taker,
        1,
        &session.account.plan,
    )
    .unwrap();
    let price = "100".parse().unwrap();
    assert_eq!(math.amounts(1, price).unwrap().fees, vec![(0, 0)]);
    assert_eq!(math.amounts(30, price).unwrap().fees, vec![(0, 6)]);
    // Ten3-lot fills each round0.6 to1 native count: total10, not6 or0.
    let actual_split_fee = 10 * math.amounts(3, price).unwrap().fees[0].1;
    assert_eq!(actual_split_fee, 10);
    let resources = session.order_required_resources(&order, &event).unwrap();
    assert!(
        resources
            .iter()
            .any(|r| r.currency == USD && r.count >= actual_split_fee),
        "reserve must cover the declared per-fill rounding, resources={resources:?}"
    );
    assert_eq!(session.account.operation_count(), 0);
}

#[test]
fn linear_sell_reserves_adverse_realized_loss_and_upper_price_fees() {
    use crate::orders::budget_v1::{OrderFeeBasisV1, OrderFeeRuleV1};

    let (mut session, _) = fixture(225, 4);
    let binding = session
        .order_execution
        .as_mut()
        .unwrap()
        .bindings
        .get_mut(&0)
        .unwrap();
    binding.upper_price_ticks = Some(1000);
    binding.maker_fees = vec![OrderFeeRuleV1 {
        currency: 0,
        basis: OrderFeeBasisV1::QuoteNotional,
        rate: "0.01".parse().unwrap(),
        minimum_count: 1,
    }];
    binding.taker_fees = vec![
        OrderFeeRuleV1 {
            currency: 0,
            basis: OrderFeeBasisV1::NativePerLot,
            rate: "1".parse().unwrap(),
            minimum_count: 0,
        },
        OrderFeeRuleV1 {
            currency: 1,
            basis: OrderFeeBasisV1::NativePerLot,
            rate: "3".parse().unwrap(),
            minimum_count: 0,
        },
    ];
    let mut order = working_order(777, -1, 1);
    order.place.style = OrderStyleV1::Limit { price_ticks: 60 };
    order.place.reduce_only = true;
    order.reserve_price_ticks = 1000;
    let resources = session
        .order_required_resources(&order, &reserve_event())
        .unwrap();
    assert_eq!(
        resources,
        vec![
            ResourceAmountV1 {
                currency: USD,
                count: 50
            },
            ResourceAmountV1 {
                currency: ALT,
                count: 3
            },
        ]
    );
    assert_eq!(session.account.operation_count(), 0);
}

#[test]
fn reduce_only_reserves_only_the_position_left_after_a_partial_fill() {
    let (session, _) = fixture(225, 3);
    let mut order = working_order(777, -1, 5);
    order.place.style = OrderStyleV1::Limit { price_ticks: 60 };
    order.place.reduce_only = true;
    let binding = session.order_binding(&order).unwrap();
    let prefix = [fill_operation(
        binding,
        OrderLiquidityRoleV1::Taker,
        &session.account.plan,
        A,
        -2,
        60,
        779,
        100,
    )
    .unwrap()];
    let reserve = session
        .order_required_resources_after(&order, &reserve_event(), &prefix)
        .unwrap();
    assert_eq!(
        reserve,
        vec![ResourceAmountV1 {
            currency: USD,
            count: 40
        }]
    );
    assert_eq!(
        session.account.state().positions[&(A, InstrumentId(0))].lots,
        3
    );
    assert_eq!(session.account.operation_count(), 0);
}

fn reserve_event() -> crate::account::carry::CarryEventV1 {
    crate::account::carry::CarryEventV1 {
        event_id: 77,
        source_id: 1,
        source_sequence: 0,
        economic_at: 100,
        available_at: 100,
        received_at: 100,
        microstep: 0,
        revision: 0,
        causes: vec![],
        fees: vec![],
        action: crate::account::carry::CarryActionV1::Order(OrderActionV1::Decision {
            decision_id: 77,
        }),
    }
}

#[test]
fn close_under_initial_deficit_uses_risk_numeraire_and_does_not_mutate() {
    let (session, candidate) = fixture(70, 10);
    let operation = proposed(&session, &candidate, 100);
    let state = session.account.state().clone();
    let next = session.order_execution.as_ref().unwrap().next_operation;
    assert_eq!(
        session.check_order_risk(&candidate, &[operation], 100),
        Ok(())
    );
    assert_eq!(session.account.state(), &state);
    assert_eq!(session.account.operation_count(), 0);
    assert_eq!(
        session.order_execution.as_ref().unwrap().next_operation,
        next
    );
}

#[test]
fn native_fee_cannot_worsen_maintenance_deficit() {
    let (session, candidate) = fixture(70, 10);
    let mut operation = proposed(&session, &candidate, 100);
    operation.fees.push(FinancialFeeV1 {
        currency: USD,
        count: 40,
        source_id: 0,
    });
    assert_eq!(
        session.check_order_risk(&candidate, &[operation], 100),
        invalid("order risk worsens maintenance deficit")
    );
}

#[test]
fn fee_cannot_create_a_due_currency_shortfall_even_when_margin_improves() {
    let (mut session, candidate) = fixture(70, 10);
    session
        .order_execution
        .as_mut()
        .unwrap()
        .risk
        .as_mut()
        .unwrap()
        .obligations
        .push(RiskObligationV1 {
            obligation_id: 1,
            account: A,
            currency: USD,
            count: 70,
            due_at: 100,
            available_at: 100,
            kind: RiskObligationKindV1::ExternalOutflow,
        });
    let mut operation = proposed(&session, &candidate, 100);
    operation.fees.push(FinancialFeeV1 {
        currency: USD,
        count: 1,
        source_id: 0,
    });
    assert_eq!(
        session.check_order_risk(&candidate, &[operation], 100),
        invalid("order risk introduces native currency shortfall")
    );
}

#[test]
fn initial_deficit_close_is_not_rejected_just_because_its_fee_increases_im_shortfall() {
    let (session, _) = fixture(70, 10);
    let candidate = working_order(100, -1, 1);
    let mut operation = proposed(&session, &candidate, 100);
    operation.fees.push(FinancialFeeV1 {
        currency: USD,
        count: 20,
        source_id: 0,
    });
    // IM deficit grows30 ->40, but MM stays covered and absolute lots fall10 ->9.
    assert_eq!(
        session.check_order_risk(&candidate, &[operation], 100),
        Ok(())
    );
}

#[test]
fn pending_and_candidate_are_checked_jointly_not_only_separately() {
    let (mut session, _) = fixture(120, 10);
    let candidate = working_order(100, 1, 1);
    let operation = proposed(&session, &candidate, 100);
    assert_eq!(
        session.check_order_risk(&candidate, std::slice::from_ref(&operation), 100),
        Ok(())
    );
    pending(&mut session, working_order(101, 1, 2));
    assert_eq!(
        session.check_order_risk(&candidate, &[operation], 100),
        invalid("order risk initial deficit requires a nonreversing risk reduction")
    );
}

#[test]
fn reversal_does_not_receive_the_deficit_reduction_exception() {
    let (session, _) = fixture(10, 10);
    let candidate = working_order(100, -1, 15);
    assert_eq!(
        session.check_order_risk(&candidate, &[proposed(&session, &candidate, 100)], 100),
        invalid("order risk initial deficit requires a nonreversing risk reduction")
    );
}

#[test]
fn no_risk_allows_isolated_close_but_not_position_increase() {
    let (mut session, candidate) = fixture(70, 10);
    session.order_execution.as_mut().unwrap().risk = None;
    assert_eq!(
        session.check_order_risk(&candidate, &[proposed(&session, &candidate, 100)], 100),
        Ok(())
    );
    let increase = working_order(100, 1, 2);
    assert_eq!(
        session.check_order_risk(&increase, &[proposed(&session, &increase, 100)], 100),
        invalid("position-risk-increasing order requires configured risk")
    );
    pending(&mut session, working_order(101, -1, 2));
    assert_eq!(
        session.check_order_risk(&candidate, &[proposed(&session, &candidate, 100)], 100),
        invalid("pending position completion requires configured risk")
    );
}

#[test]
fn spot_without_risk_has_only_native_spendability_not_display_fx_credit() {
    let (mut session, _) = fixture(70, 0);
    session.order_execution.as_mut().unwrap().risk = None;
    let mut candidate = working_order(100, 1, 1);
    candidate.place.symbol = 1;
    assert_eq!(
        session.check_order_risk(&candidate, &[proposed(&session, &candidate, 100)], 100),
        Err(FinancialErrorV1::InsufficientSpendable)
    );
}

#[test]
fn unavailable_profile_and_stale_mark_are_explicit_errors() {
    let (mut session, candidate) = fixture(70, 10);
    session
        .order_execution
        .as_mut()
        .unwrap()
        .risk
        .as_mut()
        .unwrap()
        .profiles[0]
        .maximum_age_ns = 0;
    assert_eq!(
        session.check_order_risk(&candidate, &[proposed(&session, &candidate, 101)], 101),
        invalid("order risk valuation/profile unavailable")
    );
    let (mut session, candidate) = fixture(70, 10);
    session
        .order_execution
        .as_mut()
        .unwrap()
        .risk
        .as_mut()
        .unwrap()
        .frame
        .instrument_marks[0]
        .as_mut()
        .unwrap()
        .maximum_age_ns = 0;
    assert_eq!(
        session.check_order_risk(&candidate, &[proposed(&session, &candidate, 101)], 101),
        invalid("order risk valuation/profile unavailable")
    );
}

#[test]
fn frontier_advance_never_refreshes_observation_vintages() {
    let (session, _) = fixture(70, 10);
    let mut template = session
        .order_execution
        .as_ref()
        .unwrap()
        .risk
        .as_ref()
        .unwrap()
        .as_ref()
        .clone();
    template.scenarios.push(RiskScenarioV1 {
        scenario_id: 1,
        frame: template.frame.clone(),
        collateral_factors: vec![1.0; 2],
    });
    template.scenarios[0].frame.instrument_marks[0]
        .as_mut()
        .unwrap()
        .available_at = 150;
    let advanced = order_risk_request(&template, 110).unwrap();
    assert_eq!(advanced.frame.as_of, 110);
    assert_eq!(advanced.scenarios[0].frame.as_of, 110);
    assert_eq!(
        advanced.frame.instrument_marks,
        template.frame.instrument_marks
    );
    assert_eq!(
        advanced.frame.fx_to_reporting,
        template.frame.fx_to_reporting
    );
    assert_eq!(advanced.profiles, template.profiles);
    assert_eq!(
        advanced.scenarios[0].frame.instrument_marks,
        template.scenarios[0].frame.instrument_marks
    );
    assert_eq!(advanced.horizons, vec![110, 200]);
    assert_eq!(template.frame.as_of, 100);
}

#[test]
fn template_commitments_are_not_silently_duplicated_or_dropped() {
    let (mut session, candidate) = fixture(70, 10);
    let operation = proposed(&session, &candidate, 100);
    session
        .order_execution
        .as_mut()
        .unwrap()
        .risk
        .as_mut()
        .unwrap()
        .commitments
        .push(RiskCommitmentV1 {
            commitment_id: 7,
            account: A,
            operations: vec![operation.clone()],
            initial_charge: 1.0,
            maintenance_charge: 0.5,
        });
    assert_eq!(
        session.check_order_risk(&candidate, &[operation], 100),
        invalid("order risk template commitments lack accepted-order identity mapping")
    );
}

#[test]
fn eight_pending_packets_plus_candidate_are_explicitly_unsupported() {
    let (mut session, candidate) = fixture(10000, 10);
    for id in 101..109 {
        pending(&mut session, working_order(id, 1, 1));
    }
    assert_eq!(
        session.check_order_risk(&candidate, &[proposed(&session, &candidate, 100)], 100),
        invalid("order risk completion envelope exceeds eight packets")
    );
}

#[test]
fn pending_reduce_only_demand_above_inventory_is_explicitly_unqualified() {
    let (mut session, candidate) = fixture(1000, 3);
    let mut order = working_order(101, -1, 10);
    order.place.reduce_only = true;
    pending(&mut session, order);
    assert_eq!(
        session.check_order_risk(&candidate, &[proposed(&session, &candidate, 100)], 100),
        invalid("pending reduce-only completion requires path-dependent sizing")
    );
}

#[test]
fn individually_reducible_orders_cannot_reverse_in_a_completion_combination() {
    let (mut session, mut candidate) = fixture(1000, 3);
    candidate.place.reduce_only = true;
    let mut order = working_order(101, -1, 2);
    order.place.reduce_only = true;
    pending(&mut session, order);
    assert_eq!(
        session.check_order_risk(&candidate, &[proposed(&session, &candidate, 100)], 100),
        invalid("pending reduce-only completion requires path-dependent sizing")
    );
}

#[test]
fn candidate_is_excluded_and_live_reservation_remainder_is_preserved() {
    let (mut session, mut candidate) = fixture(70, 10);
    let mut reserve = proposed(&session, &candidate, 100);
    reserve.operation_id = 1;
    reserve.source_event_id = 1;
    reserve.kind = FinancialOperationKindV1::Reserve(FinancialReservationV1 {
        id: 55,
        account: A,
        parent_id: 100,
        package_id: 0,
        remaining: vec![ResourceAmountV1 {
            currency: USD,
            count: 5,
        }],
    });
    session
        .account
        .apply(
            &[reserve],
            FinancialAdmissionV1::ModelProposal,
            FinancialFaultV1::None,
        )
        .unwrap();
    candidate.reservation_id = Some(55);
    pending(&mut session, candidate.clone());
    let mut operation = proposed(&session, &candidate, 100);
    operation.fees.push(FinancialFeeV1 {
        currency: USD,
        count: 3,
        source_id: 0,
    });
    operation.reservation = Some(ReservationUseV1 {
        id: 55,
        required_remainder: vec![ResourceAmountV1 {
            currency: USD,
            count: 1,
        }],
    });
    let state = session.account.state().clone();
    assert_eq!(
        session.check_order_risk(&candidate, &[operation], 100),
        Ok(())
    );
    assert_eq!(session.account.state(), &state);
}

#[test]
fn provisional_token_is_not_treated_as_funded_money() {
    let (session, mut candidate) = fixture(70, 10);
    candidate.reservation_id = Some(55);
    let mut operation = proposed(&session, &candidate, 100);
    operation.reservation = Some(ReservationUseV1 {
        id: 55,
        required_remainder: vec![],
    });
    assert_eq!(
        session.check_order_risk(&candidate, &[operation.clone()], 100),
        Ok(())
    );
    operation.fees.push(FinancialFeeV1 {
        currency: ALT,
        count: 1,
        source_id: 0,
    });
    assert_eq!(
        session.check_order_risk(&candidate, &[operation], 100),
        Err(FinancialErrorV1::InsufficientSpendable)
    );
}
