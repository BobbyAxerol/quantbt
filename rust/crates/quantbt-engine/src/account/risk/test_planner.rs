use super::{test_support::*, *};
use crate::account::{
    carry::{BorrowTermsV1, RateLawV1},
    native_currency::*,
};
use quantbt_domain::ids::InstrumentId;

fn candidate(id: u64, fee: i64) -> RiskActionPacketV1 {
    let mut operation = fill(100 + id, 0, -1);
    if fee != 0 {
        operation.fees.push(FinancialFeeV1 {
            currency: USD,
            count: fee,
            source_id: id,
        });
    }
    RiskActionPacketV1 {
        action_id: id,
        priority: 1,
        kind: RiskActionKindV1::Reduce,
        capacities: vec![RiskActionCapacityV1 {
            operation_id: operation.operation_id,
            maximum_abs_count: 1,
        }],
        operations: vec![operation],
    }
}

#[test]
fn ranking_uses_priority_then_deficit_then_currency_then_actual_fees_then_id() {
    let account = account(vec![((A, USD), cash(3))], vec![((A, InstrumentId(0)), 1)]);
    let mut request = request();
    let mut preferred = candidate(3, 2);
    preferred.priority = 0;
    request.planner = Some(RiskPlannerRequestV1 {
        retry_budget: 4,
        credit: vec![],
        actions: vec![candidate(4, 1), candidate(2, 1), candidate(1, 0), preferred],
    });
    let report = assess_risk_v1(&account, &request, &[]).unwrap();
    assert_eq!(report.planner.ranked_action_ids, vec![3, 1, 2, 4]);
    assert_eq!(report.planner.status, RiskPlannerStatusV1::Planned);
    for action in &report.planner.actions {
        near(action.maintenance_deficit_reduction, 2.0);
        near(action.currency_shortfall_reduction, 0.0);
    }
    assert_eq!(account.state.positions[&(A, InstrumentId(0))].lots, 1);
    let selected = &report.planner.actions[0];
    let packet = &request.planner.as_ref().unwrap().actions[3];
    let mut fork = account.fork_checkpoint().unwrap();
    fork.apply(
        &packet.operations,
        FinancialAdmissionV1::ModelProposal,
        FinancialFaultV1::None,
    )
    .unwrap();
    let recomputed = assess_risk_v1(&fork, &request, &[]).unwrap();
    assert_eq!(selected.preview.as_ref(), Some(&recomputed.actual));
}

#[test]
fn reducing_an_offset_hedge_is_rejected_when_joint_maintenance_worsens() {
    let account = account(
        vec![((A, USD), cash(5))],
        vec![((A, InstrumentId(0)), 1), ((A, InstrumentId(1)), -1)],
    );
    let mut request = request();
    request.profiles[0].method = RiskMethodV1::Scenario;
    request.profiles[0].margin.initial_rate = 1.0;
    request.profiles[0].margin.maintenance_rate = 1.0;
    request.scenarios = vec![scenario(&request, 1, [50.0, 50.0, 10.0, 100.0])];
    let close_hedge = fill(1, 1, 1);
    request.planner = Some(RiskPlannerRequestV1 {
        retry_budget: 1,
        credit: vec![],
        actions: vec![RiskActionPacketV1 {
            action_id: 1,
            priority: 0,
            kind: RiskActionKindV1::Reduce,
            operations: vec![close_hedge],
            capacities: vec![RiskActionCapacityV1 {
                operation_id: 1,
                maximum_abs_count: 1,
            }],
        }],
    });
    let report = assess_risk_v1(&account, &request, &[]).unwrap();
    near(report.actual.units[0].maintenance_margin, 0.0);
    let action = &report.planner.actions[0];
    assert_eq!(
        action.disposition,
        RiskActionDispositionV1::RejectedWorsensMaintenance
    );
    near(
        action.preview.as_ref().unwrap().units[0].maintenance_shortfall,
        45.0,
    );
}

#[test]
fn im_only_shortfall_restricts_without_forcing_liquidation() {
    let account = account(vec![((A, USD), cash(7))], vec![((A, InstrumentId(0)), 1)]);
    let mut request = request();
    request.commitments.push(RiskCommitmentV1 {
        commitment_id: 7,
        account: A,
        operations: vec![fill(10, 0, 1)],
        initial_charge: 0.0,
        maintenance_charge: 0.0,
    });
    request.planner = Some(RiskPlannerRequestV1 {
        retry_budget: 0,
        actions: vec![],
        credit: vec![],
    });
    let report = assess_risk_v1(&account, &request, &[]).unwrap();
    near(report.actual.units[0].initial_shortfall, 3.0);
    near(report.actual.units[0].maintenance_shortfall, 0.0);
    assert_eq!(report.planner.status, RiskPlannerStatusV1::NoActionRequired);
    assert_eq!(report.planner.restrict_new_risk, vec![A]);
    assert_eq!(report.planner.cancel_commitments, vec![7]);
}

#[test]
fn capacity_fee_scarcity_and_retry_limits_are_explicit() {
    let account = account(vec![((A, USD), cash(3))], vec![((A, InstrumentId(0)), 1)]);
    let mut request = request();
    let mut over_capacity = candidate(1, 0);
    over_capacity.capacities[0].maximum_abs_count = 0;
    let mut scarce_fee = candidate(2, 0);
    scarce_fee.operations[0].fees.push(FinancialFeeV1 {
        currency: ALT,
        count: 1,
        source_id: 2,
    });
    request.planner = Some(RiskPlannerRequestV1 {
        retry_budget: 2,
        credit: vec![],
        actions: vec![over_capacity, scarce_fee, candidate(3, 0)],
    });
    let report = assess_risk_v1(&account, &request, &[]).unwrap();
    assert_eq!(
        report
            .planner
            .actions
            .iter()
            .map(|a| a.disposition)
            .collect::<Vec<_>>(),
        vec![
            RiskActionDispositionV1::RejectedCapacity,
            RiskActionDispositionV1::RejectedFinancialApply,
            RiskActionDispositionV1::RetryBudgetExhausted,
        ]
    );
    assert_eq!(report.planner.attempted, 2);
    assert_eq!(report.planner.status, RiskPlannerStatusV1::Stalled);
}

#[test]
fn reduce_label_cannot_increase_reverse_or_sell_borrowed_spot_inventory() {
    let account = account(
        vec![
            ((A, USD), cash(1000)),
            (
                (A, ALT),
                NativeBalanceV1 {
                    available: 10,
                    principal: 10,
                    ..NativeBalanceV1::default()
                },
            ),
        ],
        vec![((A, InstrumentId(0)), 1)],
    );
    let mut request = request();
    let mut increase = candidate(1, 0);
    increase.operations[0] = fill(101, 0, 1);
    let mut reverse = candidate(2, 0);
    reverse.operations[0] = fill(102, 0, -2);
    reverse.capacities[0].maximum_abs_count = 2;
    let spot = RiskActionPacketV1 {
        action_id: 3,
        priority: 1,
        kind: RiskActionKindV1::PartialLiquidation,
        operations: vec![operation(
            103,
            FinancialOperationKindV1::SpotFill {
                account: A,
                base: ALT,
                quote: USD,
                base_count: -1,
                price: "2".parse().unwrap(),
            },
        )],
        capacities: vec![RiskActionCapacityV1 {
            operation_id: 103,
            maximum_abs_count: 1,
        }],
    };
    request.planner = Some(RiskPlannerRequestV1 {
        retry_budget: 3,
        credit: vec![],
        actions: vec![increase, reverse, spot],
    });
    let report = assess_risk_v1(&account, &request, &[]).unwrap();
    assert!(
        report
            .planner
            .actions
            .iter()
            .all(|a| a.disposition == RiskActionDispositionV1::RejectedOperation)
    );
}

#[test]
fn borrowing_uses_dated_carry_authority_and_bounded_capacity() {
    let account = account(vec![((A, USD), cash(0)), ((A, ALT), cash(100))], vec![]);
    let mut request = request();
    request.obligations.push(RiskObligationV1 {
        obligation_id: 1,
        account: A,
        currency: USD,
        count: 5,
        due_at: 100,
        available_at: 100,
        kind: RiskObligationKindV1::ExternalOutflow,
    });
    let terms = BorrowTermsV1 {
        rate: "0".parse().unwrap(),
        law: RateLawV1::PerPeriod,
        period_ns: 1,
        free_count: 0,
        capacity: 10,
        grace_until: 0,
        available_at: 100,
        maximum_age_ns: 1000,
        minimum_accrual_count: 0,
    };
    request.planner = Some(RiskPlannerRequestV1 {
        retry_budget: 1,
        credit: vec![RiskCreditV1 {
            account: A,
            currency: USD,
            terms: terms.clone(),
        }],
        actions: vec![RiskActionPacketV1 {
            action_id: 1,
            priority: 0,
            kind: RiskActionKindV1::Borrow,
            operations: vec![operation(
                1,
                FinancialOperationKindV1::Borrow {
                    account: A,
                    amount: ResourceAmountV1 {
                        currency: USD,
                        count: 5,
                    },
                },
            )],
            capacities: vec![RiskActionCapacityV1 {
                operation_id: 1,
                maximum_abs_count: 5,
            }],
        }],
    });
    let mut ladder = recalled(&account, USD);
    ladder.recalled = false;
    ladder.borrow_terms = Some(terms);
    let report = assess_risk_v1(&account, &request, &[ladder.clone()]).unwrap();
    assert_eq!(report.planner.ranked_action_ids, vec![1]);
    near(report.planner.actions[0].currency_shortfall_reduction, 5.0);
    near(
        report.planner.actions[0].preview.as_ref().unwrap().units[0].nav,
        200.0,
    );
    request.planner.as_mut().unwrap().credit[0].terms.capacity = 20;
    assert_eq!(
        assess_risk_v1(&account, &request, &[ladder.clone()])
            .unwrap()
            .planner
            .actions[0]
            .disposition,
        RiskActionDispositionV1::RejectedCredit
    );
    request.planner.as_mut().unwrap().credit[0].terms.capacity = 10;
    ladder.recalled = true;
    assert_eq!(
        assess_risk_v1(&account, &request, &[ladder])
            .unwrap()
            .planner
            .actions[0]
            .disposition,
        RiskActionDispositionV1::RejectedCredit
    );
}
