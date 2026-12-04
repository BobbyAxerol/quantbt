use super::{test_support::*, *};
use crate::account::native_currency::*;

#[test]
fn zero_cash_position_fill_cannot_release_another_accounts_reservation() {
    for mode in [
        FinancialAdmissionV1::ModelProposal,
        FinancialAdmissionV1::RecordedFact,
    ] {
        let mut account = account(vec![((A, USD), cash(100)), ((B, USD), cash(10))], vec![]);
        account
            .apply(
                &[operation(
                    1,
                    FinancialOperationKindV1::Reserve(FinancialReservationV1 {
                        id: 7,
                        account: B,
                        parent_id: 7,
                        package_id: 7,
                        remaining: vec![ResourceAmountV1 {
                            currency: USD,
                            count: 10,
                        }],
                    }),
                )],
                mode,
                FinancialFaultV1::None,
            )
            .unwrap();
        let before = account.state().clone();
        let mut proposed = fill(2, 0, 1);
        proposed.reservation = Some(ReservationUseV1 {
            id: 7,
            required_remainder: vec![],
        });
        assert_eq!(
            account.apply(&[proposed], mode, FinancialFaultV1::None),
            Err(FinancialErrorV1::InvalidReservation)
        );
        assert_eq!(account.state(), &before);
        assert_eq!(account.operation_count(), 1);
    }
}

#[test]
fn rebate_only_packet_is_not_a_zero_capacity_hedge() {
    let account = account(vec![((A, USD), cash(0))], vec![]);
    let mut request = request();
    request.obligations.push(RiskObligationV1 {
        obligation_id: 1,
        account: A,
        currency: USD,
        count: 10,
        due_at: 100,
        available_at: 100,
        kind: RiskObligationKindV1::ExternalOutflow,
    });
    let mut rebate = operation(1, FinancialOperationKindV1::Fee { account: A });
    rebate.fees.push(FinancialFeeV1 {
        currency: USD,
        count: -10,
        source_id: 1,
    });
    request.planner = Some(RiskPlannerRequestV1 {
        retry_budget: 1,
        credit: vec![],
        actions: vec![RiskActionPacketV1 {
            action_id: 1,
            priority: 0,
            kind: RiskActionKindV1::Hedge,
            operations: vec![rebate],
            capacities: vec![RiskActionCapacityV1 {
                operation_id: 1,
                maximum_abs_count: 0,
            }],
        }],
    });
    let result = assess_risk_v1(&account, &request, &[]).unwrap();
    assert_eq!(result.planner.status, RiskPlannerStatusV1::Stalled);
    assert_eq!(
        result.planner.actions[0].disposition,
        RiskActionDispositionV1::RejectedOperation
    );
    assert!(result.planner.ranked_action_ids.is_empty());
    assert_eq!(account.state().balances[&(A, USD)].available, 0);
}
