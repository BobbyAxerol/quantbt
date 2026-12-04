use super::*;
use crate::account::risk::*;
use quantbt_domain::{
    ids::{AccountId, CurrencyId},
    quantity_contract::{DecimalQuantumV1, RoundingMode},
};
use std::{
    collections::{BTreeMap, BTreeSet},
    sync::Arc,
};

fn fixture() -> (SharedFinancialPlanV1, FinancialStateV1, RiskRequestV1) {
    let plan = Arc::new(FinancialPlanV1 {
        accounts: vec![AccountId(0)],
        currencies: vec![NativeCurrencySpecV1 {
            quantum: DecimalQuantumV1::new("1".parse().unwrap()).unwrap(),
            rounding: RoundingMode::HalfEven,
            principal_limit: 100,
        }],
        instruments: vec![],
        maximum_operations: 64,
    });
    let snapshot = FinancialStateV1 {
        balances: BTreeMap::from([(
            (AccountId(0), CurrencyId(0)),
            NativeBalanceV1 {
                available: 80,
                reserved: 20,
                principal: 10,
                ..Default::default()
            },
        )]),
        positions: BTreeMap::new(),
        reservations: BTreeMap::new(),
        transfer_claims: BTreeMap::new(),
    };
    let frame = FinancialValuationFrameV1 {
        as_of: 10,
        reporting_currency: CurrencyId(0),
        fx_to_reporting: vec![Some(FinancialPriceV1 {
            value: 1.,
            economic_at: 0,
            available_at: 0,
            revision: 1,
            maximum_age_ns: 100,
        })],
        instrument_marks: vec![],
        collateral_haircuts: vec![1.],
        locked_collateral_eligible: vec![false],
        profile_revision: 1,
    };
    let request = RiskRequestV1 {
        version: 1,
        frame,
        profiles: vec![RiskProfileV1 {
            account: AccountId(0),
            profile_id: 1,
            revision: 1,
            effective_at: 0,
            available_at: 0,
            maximum_age_ns: 100,
            method: RiskMethodV1::Gross,
            collateral: vec![RiskCollateralScheduleV1 {
                currency: CurrencyId(0),
                mode: RiskTierModeV1::Marginal,
                tiers: vec![RiskCollateralTierV1 {
                    upper_bound: None,
                    factor: 1.,
                }],
                locked_eligible: false,
            }],
            margin: RiskMarginParametersV1 {
                initial_rate: 0.,
                maintenance_rate: 0.,
                initial_floor: 0.,
                maintenance_floor: 0.,
                initial_addon: 0.,
                maintenance_addon: 0.,
            },
        }],
        scenarios: vec![],
        obligations: vec![],
        horizons: vec![],
        commitments: vec![],
        planner: None,
        factor_bands: vec![],
    };
    (plan, snapshot, request)
}

#[test]
fn received_view_preserves_aggregate_reserves_without_fabricating_tokens() {
    let (plan, snapshot, request) = fixture();
    assert!(matches!(
        FinancialAccountV1::new(plan.clone(), snapshot.clone(), FinancialRetentionV1::Score),
        Err(FinancialErrorV1::InvalidReservation)
    ));
    let view = FinancialObservedViewV1::new(plan, snapshot.clone(), 10).unwrap();
    let actual = view.actual_risk(&request, &BTreeSet::new()).unwrap();
    assert_eq!(actual.units[0].nav, Some(90.));
    assert_eq!(actual.units[0].liquidity[0].available_count, 80);
    assert_eq!(actual.units[0].liquidity[0].reserved_count, 20);
    assert_eq!(view.account.state(), &snapshot);
    assert_eq!(view.account.operation_count(), 0);
}

#[test]
fn only_received_recall_metadata_changes_known_recall_state() {
    let (plan, snapshot, request) = fixture();
    let view = FinancialObservedViewV1::new(plan, snapshot, 10).unwrap();
    let no_recall = view.actual_risk(&request, &BTreeSet::new()).unwrap();
    assert!(!no_recall.flags.borrow_recall_pending);
    let with_recall = view
        .actual_risk(&request, &BTreeSet::from([(AccountId(0), CurrencyId(0))]))
        .unwrap();
    assert!(with_recall.flags.borrow_recall_pending);
    assert_eq!(with_recall.units[0].liquidity[0].due_outflow_count, 10);
    assert_eq!(view.account.operation_count(), 0);
}

#[test]
fn observed_view_rejects_any_financial_preview_intent() {
    let (plan, snapshot, mut request) = fixture();
    let view = FinancialObservedViewV1::new(plan, snapshot, 10).unwrap();
    request.planner = Some(RiskPlannerRequestV1 {
        retry_budget: 1,
        actions: vec![],
        credit: vec![],
    });
    assert!(view.actual_risk(&request, &BTreeSet::new()).is_err());
    request.planner = None;
    request.commitments.push(RiskCommitmentV1 {
        commitment_id: 1,
        account: AccountId(0),
        operations: vec![],
        initial_charge: 0.,
        maintenance_charge: 0.,
    });
    assert!(view.actual_risk(&request, &BTreeSet::new()).is_err());
    assert_eq!(view.account.operation_count(), 0);
}
