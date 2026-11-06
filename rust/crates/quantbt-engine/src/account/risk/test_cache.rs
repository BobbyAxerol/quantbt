use super::{test_support::*, *};
use crate::account::native_currency::*;
use quantbt_domain::ids::InstrumentId;

fn cached_oracle(cache: &mut RiskCacheV1, account: &FinancialAccountV1, request: &RiskRequestV1) {
    assert_eq!(
        cache.assess(account, request, &[]).unwrap(),
        assess_risk_v1(account, request, &[]).unwrap()
    );
}

#[test]
fn full_structural_cache_matches_oracle_across_relevant_state_and_request_changes() {
    let mut account = account(
        vec![((A, USD), cash(100)), ((A, ALT), cash(2))],
        vec![((A, InstrumentId(0)), 1)],
    );
    let mut request = request();
    let mut cache = RiskCacheV1::default();
    cached_oracle(&mut cache, &account, &request);
    cached_oracle(&mut cache, &account, &request);
    assert_eq!((cache.cache_hits, cache.recomputations), (1, 1));
    request.frame.instrument_marks[0] = price(110.0);
    cached_oracle(&mut cache, &account, &request);
    request.frame.fx_to_reporting[1] = price(3.0);
    cached_oracle(&mut cache, &account, &request);
    request.profiles[0].revision += 1;
    request.profiles[0].collateral[1].tiers[0].factor = 0.5;
    cached_oracle(&mut cache, &account, &request);
    // Same revision, changed content must still miss.
    request.profiles[0].margin.initial_rate = 0.2;
    cached_oracle(&mut cache, &account, &request);
    account
        .apply(
            &[operation(
                1,
                FinancialOperationKindV1::AccrueInterest {
                    account: A,
                    amount: ResourceAmountV1 {
                        currency: USD,
                        count: 2,
                    },
                },
            )],
            FinancialAdmissionV1::ModelProposal,
            FinancialFaultV1::None,
        )
        .unwrap();
    cached_oracle(&mut cache, &account, &request);
    account
        .apply(
            &[operation(
                2,
                FinancialOperationKindV1::Reserve(FinancialReservationV1 {
                    id: 2,
                    account: A,
                    parent_id: 0,
                    package_id: 0,
                    remaining: vec![ResourceAmountV1 {
                        currency: USD,
                        count: 10,
                    }],
                }),
            )],
            FinancialAdmissionV1::ModelProposal,
            FinancialFaultV1::None,
        )
        .unwrap();
    cached_oracle(&mut cache, &account, &request);
    request.obligations.push(RiskObligationV1 {
        obligation_id: 1,
        account: A,
        currency: ALT,
        count: 3,
        due_at: 100,
        available_at: 100,
        kind: RiskObligationKindV1::ExternalOutflow,
    });
    cached_oracle(&mut cache, &account, &request);
    request.commitments.push(RiskCommitmentV1 {
        commitment_id: 10,
        account: A,
        operations: vec![fill(10, 0, -1)],
        initial_charge: 1.0,
        maintenance_charge: 0.0,
    });
    cached_oracle(&mut cache, &account, &request);
    request.commitments[0].operations[0]
        .fees
        .push(FinancialFeeV1 {
            currency: USD,
            count: 1,
            source_id: 10,
        });
    cached_oracle(&mut cache, &account, &request);
    request
        .scenarios
        .push(scenario(&request, 1, [50.0, 50.0, 10.0, 100.0]));
    cached_oracle(&mut cache, &account, &request);
    request.scenarios[0].collateral_factors[0] = 0.5;
    cached_oracle(&mut cache, &account, &request);
    request.horizons.push(200);
    cached_oracle(&mut cache, &account, &request);
    request.frame.as_of = 101;
    request.scenarios[0].frame.as_of = 101;
    request.horizons[0] = 101;
    cached_oracle(&mut cache, &account, &request);
    assert_eq!(cache.recomputations, 14);
    assert_eq!(cache.cache_hits, 1);
}

#[test]
fn unchanged_balances_do_not_hide_operation_identity_or_external_cause_completion() {
    let mut account = account(vec![((A, USD), cash(100))], vec![((A, InstrumentId(0)), 1)]);
    let mut request = request();
    let mut cache = RiskCacheV1::default();
    cached_oracle(&mut cache, &account, &request);
    let before = account.state.clone();
    account
        .apply(
            &[operation(1, FinancialOperationKindV1::Fee { account: A })],
            FinancialAdmissionV1::ModelProposal,
            FinancialFaultV1::None,
        )
        .unwrap();
    assert_eq!(account.state, before);
    cached_oracle(&mut cache, &account, &request);
    assert_eq!(cache.recomputations, 2);
    let mut pending = fill(2, 0, -1);
    pending.causation_id = Some(99);
    request.commitments.push(RiskCommitmentV1 {
        commitment_id: 2,
        account: A,
        operations: vec![pending],
        initial_charge: 0.0,
        maintenance_charge: 0.0,
    });
    let rejected = cache.assess(&account, &request, &[]).unwrap();
    assert!(rejected.projected.rejection.is_some());
    account.complete_external_cause(99);
    let accepted = cache.assess(&account, &request, &[]).unwrap();
    assert!(accepted.projected.rejection.is_none());
    assert_eq!(cache.recomputations, 4);
    assert_eq!(cache.cache_hits, 0);
    assert_eq!(accepted, assess_risk_v1(&account, &request, &[]).unwrap());
}

#[test]
fn carry_recall_and_interest_identity_are_part_of_the_cache_key() {
    let account = account(
        vec![(
            (A, USD),
            NativeBalanceV1 {
                available: 5,
                principal: 10,
                interest: 2,
                ..NativeBalanceV1::default()
            },
        )],
        vec![],
    );
    let request = request();
    let mut cache = RiskCacheV1::default();
    let mut row = recalled(&account, USD);
    row.recalled = false;
    let no_recall = cache.assess(&account, &request, &[row.clone()]).unwrap();
    row.recalled = true;
    let recall = cache.assess(&account, &request, &[row.clone()]).unwrap();
    assert_eq!(no_recall.actual.units[0].liquidity[0].due_outflow_count, 0);
    assert_eq!(recall.actual.units[0].liquidity[0].due_outflow_count, 12);
    assert_eq!(cache.recomputations, 2);
    assert_eq!(recall, assess_risk_v1(&account, &request, &[row]).unwrap());
}
