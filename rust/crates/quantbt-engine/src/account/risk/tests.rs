use super::{test_support::*, *};
use crate::account::native_currency::*;
use quantbt_domain::ids::InstrumentId;

#[test]
fn same_symbol_hedge_uses_both_legs_in_gross_margin_and_one_cash_collateral() {
    let instrument = InstrumentId(0);
    let long = position_key_v1(A, instrument, PositionSideV1::Long).unwrap();
    let short = position_key_v1(A, instrument, PositionSideV1::Short).unwrap();
    let account = account(vec![((A, USD), cash(1000))], vec![(long, 2), (short, -2)]);
    let request = request();
    let report = assess_risk_v1(&account, &request, &[]).unwrap();
    let risk = &report.actual.units[0];
    assert_eq!(risk.position_lots, [(long.1, 2), (short.1, -2)]);
    near(risk.nav, 1000.0);
    near(risk.eligible_collateral, 1000.0);
    near(risk.gross_exposure, 400.0);
    near(risk.initial_margin, 40.0);
    near(risk.maintenance_margin, 20.0);
}

#[test]
fn independent_tier_boundaries_and_debt_weight_one() {
    let account = account(
        vec![(
            (A, USD),
            NativeBalanceV1 {
                available: 150,
                principal: 40,
                interest: 5,
                receivable: 20,
                payable: 10,
                ..NativeBalanceV1::default()
            },
        )],
        vec![],
    );
    let mut request = request();
    let tiers = vec![
        RiskCollateralTierV1 {
            upper_bound: Some(100.0),
            factor: 0.8,
        },
        RiskCollateralTierV1 {
            upper_bound: None,
            factor: 0.5,
        },
    ];
    request.profiles[0].collateral[0].tiers = tiers;
    let report = assess_risk_v1(&account, &request, &[]).unwrap();
    // NAV = 150+20-40-5-10 = 115; collateral = 100*4/5+50/2-55 = 50.
    near(report.actual.units[0].nav, 115.0);
    near(report.actual.units[0].eligible_collateral, 50.0);
    assert_eq!(
        report.actual.units[0].currency_exposures,
        vec![(USD, 115.0)]
    );
    request.profiles[0].collateral[0].mode = RiskTierModeV1::WholeBalance;
    near(
        assess_risk_v1(&account, &request, &[])
            .unwrap()
            .actual
            .units[0]
            .eligible_collateral,
        20.0,
    );
    let schedule = &request.profiles[0].collateral[0];
    near(super::assessment::tier_value(100.0, schedule).ok(), 80.0);
    near(super::assessment::tier_value(101.0, schedule).ok(), 50.5);
}

#[test]
fn negative_assets_and_separate_custody_are_not_net_haircut() {
    let mut account = account(vec![((A, USD), cash(100))], vec![]);
    account
        .apply(
            &[operation(
                1,
                FinancialOperationKindV1::Reserve(FinancialReservationV1 {
                    id: 1,
                    account: A,
                    parent_id: 0,
                    package_id: 0,
                    remaining: vec![ResourceAmountV1 {
                        currency: USD,
                        count: 80,
                    }],
                }),
            )],
            FinancialAdmissionV1::ModelProposal,
            FinancialFaultV1::None,
        )
        .unwrap();
    // A recorded debit can create a deficit; it remains a financial fact.
    let mut fee = operation(2, FinancialOperationKindV1::Fee { account: A });
    fee.fees.push(FinancialFeeV1 {
        currency: USD,
        count: 40,
        source_id: 2,
    });
    account
        .apply(
            &[fee],
            FinancialAdmissionV1::RecordedFact,
            FinancialFaultV1::None,
        )
        .unwrap();
    let mut request = request();
    request.profiles[0].collateral[0].tiers[0].factor = 0.5;
    let report = assess_risk_v1(&account, &request, &[]).unwrap();
    // +80 reserved at 1/2, -20 available at one: 20, not (80-20)/2 = 30.
    near(report.actual.units[0].nav, 60.0);
    near(report.actual.units[0].eligible_collateral, 20.0);
}

#[test]
fn common_joint_path_offsets_but_basis_and_short_option_losses_survive() {
    let account = account(
        vec![((A, USD), cash(1000))],
        vec![((A, InstrumentId(0)), 2), ((A, InstrumentId(1)), -2)],
    );
    let mut request = request();
    request.profiles[0].method = RiskMethodV1::Scenario;
    request.profiles[0].margin.initial_rate = 1.0;
    request.profiles[0].margin.maintenance_rate = 1.0;
    request.scenarios = vec![
        scenario(&request, 1, [80.0, 80.0, 10.0, 100.0]),
        scenario(&request, 2, [80.0, 90.0, 10.0, 100.0]),
    ];
    let report = assess_risk_v1(&account, &request, &[]).unwrap();
    near(report.actual.units[0].scenarios[0].loss, 0.0);
    near(report.actual.units[0].scenarios[1].loss, 20.0);
    near(report.actual.units[0].maintenance_margin, 20.0);
    let option = account_with_short_option();
    request.scenarios = vec![scenario(&request, 3, [100.0, 100.0, 30.0, 100.0])];
    let report = assess_risk_v1(&option, &request, &[]).unwrap();
    near(report.actual.units[0].nav, 980.0);
    near(report.actual.units[0].scenarios[0].nav, 940.0);
    near(report.actual.units[0].maintenance_margin, 40.0);
}

fn account_with_short_option() -> FinancialAccountV1 {
    account(
        vec![((A, USD), cash(1000))],
        vec![((A, InstrumentId(2)), -2)],
    )
}

#[test]
fn collateral_shock_is_separate_from_economic_nav_loss() {
    let account = account(vec![((A, USD), cash(100))], vec![]);
    let mut request = request();
    request.profiles[0].method = RiskMethodV1::Scenario;
    request.profiles[0].margin.initial_rate = 1.0;
    request.profiles[0].margin.maintenance_rate = 0.5;
    let mut shock = scenario(&request, 1, [100.0, 100.0, 10.0, 100.0]);
    shock.collateral_factors[0] = 0.6;
    request.scenarios.push(shock);
    let report = assess_risk_v1(&account, &request, &[]).unwrap();
    near(report.actual.units[0].scenarios[0].nav_loss, 0.0);
    near(report.actual.units[0].scenarios[0].collateral_loss, 40.0);
    near(report.actual.units[0].initial_margin, 40.0);
    near(report.actual.units[0].maintenance_margin, 20.0);
}

#[test]
fn actual_plus_two_projected_plus_one_and_charges_removed_only_on_completion() {
    let account = account(vec![((A, USD), cash(100))], vec![((A, InstrumentId(0)), 2)]);
    let mut request = request();
    request.commitments.push(RiskCommitmentV1 {
        commitment_id: 10,
        account: A,
        operations: vec![fill(1, 0, -1)],
        initial_charge: 7.0,
        maintenance_charge: 3.0,
    });
    let report = assess_risk_v1(&account, &request, &[]).unwrap();
    assert_eq!(
        report.actual.units[0].position_lots,
        vec![(InstrumentId(0), 2)]
    );
    near(report.actual.units[0].initial_margin, 27.0);
    near(report.actual.units[0].maintenance_margin, 13.0);
    let projected = &report.projected.snapshot.as_ref().unwrap().units[0];
    assert_eq!(projected.position_lots, vec![(InstrumentId(0), 1)]);
    near(projected.initial_margin, 10.0);
    near(projected.maintenance_margin, 5.0);
    near(report.adverse[0].maximum_initial_shortfall, 0.0);
    assert_eq!(account.state.positions[&(A, InstrumentId(0))].lots, 2);
}

#[test]
fn unavailable_fee_currency_rejects_completion_without_fictional_fill() {
    let account = account(vec![((A, USD), cash(100))], vec![((A, InstrumentId(0)), 2)]);
    let mut request = request();
    let mut operation = fill(1, 0, -1);
    operation.fees.push(FinancialFeeV1 {
        currency: ALT,
        count: 1,
        source_id: 1,
    });
    request.commitments.push(RiskCommitmentV1 {
        commitment_id: 1,
        account: A,
        operations: vec![operation],
        initial_charge: 0.0,
        maintenance_charge: 0.0,
    });
    let report = assess_risk_v1(&account, &request, &[]).unwrap();
    assert_eq!(
        report.projected.rejection,
        Some(FinancialErrorV1::InsufficientSpendable)
    );
    assert!(report.projected.snapshot.is_none());
    assert_eq!(report.actual.units[0].position_lots[0].1, 2);
}

#[test]
fn recalls_and_payables_count_once_without_reservation_double_debit() {
    let mut account = account(
        vec![(
            (A, USD),
            NativeBalanceV1 {
                available: 60,
                principal: 30,
                interest: 5,
                payable: 10,
                receivable: 100,
                ..NativeBalanceV1::default()
            },
        )],
        vec![],
    );
    account
        .apply(
            &[operation(
                1,
                FinancialOperationKindV1::Reserve(FinancialReservationV1 {
                    id: 1,
                    account: A,
                    parent_id: 0,
                    package_id: 0,
                    remaining: vec![ResourceAmountV1 {
                        currency: USD,
                        count: 20,
                    }],
                }),
            )],
            FinancialAdmissionV1::ModelProposal,
            FinancialFaultV1::None,
        )
        .unwrap();
    let mut request = request();
    request.obligations = vec![
        RiskObligationV1 {
            obligation_id: 1,
            account: A,
            currency: USD,
            count: 10,
            due_at: 100,
            available_at: 100,
            kind: RiskObligationKindV1::Payable,
        },
        RiskObligationV1 {
            obligation_id: 2,
            account: A,
            currency: USD,
            count: 35,
            due_at: 100,
            available_at: 100,
            kind: RiskObligationKindV1::BorrowRecall,
        },
    ];
    request.horizons = vec![100, 200];
    let report = assess_risk_v1(&account, &request, &[recalled(&account, USD)]).unwrap();
    let unit = &report.actual.units[0];
    let row = &unit.liquidity[0];
    assert_eq!(
        (
            row.available_count,
            row.reserved_count,
            row.due_outflow_count,
            row.shortfall_count
        ),
        (40, 20, 45, 5)
    );
    near(unit.currency_shortfall_risk_value, 5.0);
    near(unit.nav, 115.0);
    near(unit.eligible_collateral, 15.0);
    assert_eq!(unit.status, RiskStatusV1::SolventButCurrencyShortfall);
    assert!(unit.flags.borrow_recall_pending && unit.flags.settlement_pending);
    request.obligations[0].count = 11;
    assert!(validate_risk_request_v1(&account, &request).is_err());
}

#[test]
fn local_currency_and_physical_partition_deficits_cannot_use_foreign_cash() {
    let account = account(vec![((A, USD), cash(100)), ((B, ALT), cash(100))], vec![]);
    let mut request = request();
    request.obligations.push(RiskObligationV1 {
        obligation_id: 1,
        account: A,
        currency: ALT,
        count: 3,
        due_at: 100,
        available_at: 100,
        kind: RiskObligationKindV1::ExternalOutflow,
    });
    let report = assess_risk_v1(&account, &request, &[]).unwrap();
    near(report.actual.units[0].nav, 100.0);
    near(report.actual.units[0].currency_shortfall_risk_value, 6.0);
    assert_eq!(
        report.actual.units[1].status,
        RiskStatusV1::SolventAndLiquid
    );
}

#[test]
fn future_profiles_marks_obligations_and_venue_claims_fail_closed() {
    let account = account(vec![((A, USD), cash(100))], vec![((A, InstrumentId(0)), 1)]);
    let mut request = request();
    request.profiles[0].effective_at = 101;
    assert_eq!(
        assess_risk_v1(&account, &request, &[])
            .unwrap()
            .actual
            .units[0]
            .status,
        RiskStatusV1::Unavailable
    );
    request.profiles[0].effective_at = 100;
    request.profiles[0].method = RiskMethodV1::VenueExact;
    assert_eq!(
        assess_risk_v1(&account, &request, &[])
            .unwrap()
            .actual
            .units[0]
            .issues,
        vec![RiskIssueV1::UnsupportedVenueExact(A)]
    );
    request.profiles[0].method = RiskMethodV1::Gross;
    request.frame.instrument_marks[0]
        .as_mut()
        .unwrap()
        .available_at = 101;
    assert_eq!(
        assess_risk_v1(&account, &request, &[])
            .unwrap()
            .actual
            .status,
        RiskStatusV1::Unavailable
    );
    request.obligations.push(RiskObligationV1 {
        obligation_id: 1,
        account: A,
        currency: USD,
        count: 100,
        due_at: 100,
        available_at: 101,
        kind: RiskObligationKindV1::ExternalOutflow,
    });
    assert!(validate_risk_request_v1(&account, &request).is_err());
}

#[test]
fn negative_nav_and_status_flags_are_preserved() {
    let account = account(vec![((A, USD), cash(-7))], vec![]);
    let mut request = request();
    request.planner = Some(RiskPlannerRequestV1 {
        retry_budget: 0,
        actions: vec![],
        credit: vec![],
    });
    let report = assess_risk_v1(&account, &request, &[]).unwrap();
    near(report.actual.units[0].nav, -7.0);
    near(report.actual.units[0].eligible_collateral, -7.0);
    assert_eq!(
        report.actual.status,
        RiskStatusV1::BankruptOrUnresolvedDeficit
    );
    assert!(
        report.actual.flags.negative_nav
            && report.actual.flags.margin_breach
            && report.actual.flags.currency_shortfall
    );
    assert_eq!(report.planner.status, RiskPlannerStatusV1::Stalled);
    assert!(report.execution_integration_pending);
}

#[test]
fn per_account_factor_bands_preserve_actual_and_projected_and_missing_status() {
    use crate::account::products::risk::*;
    let account = account(
        vec![((A, USD), cash(100)), ((B, USD), cash(100))],
        vec![((A, InstrumentId(0)), 2), ((B, InstrumentId(0)), -9)],
    );
    let mut request = request();
    request.factor_bands.push(RiskFactorBandV1 {
        account: A,
        target: 0.0,
        tolerance: 1.5,
        factor: ProductFactorV1 {
            factor_id: 1,
            unit: PRODUCT_FACTOR_UNIT_PRICE_V1,
            available_at: 100,
            economic_at: 100,
            maximum_age_ns: 1000,
            smooth: true,
            fx_d1: vec![Some(0.0); 2],
            fx_d2: vec![Some(0.0); 2],
            mark_d1: vec![Some(1.0), Some(0.0), Some(0.0), Some(0.0)],
            mark_d2: vec![Some(0.0); 4],
        },
    });
    request.commitments.push(RiskCommitmentV1 {
        commitment_id: 1,
        account: A,
        operations: vec![fill(1, 0, -1)],
        initial_charge: 0.0,
        maintenance_charge: 0.0,
    });
    let report = assess_risk_v1(&account, &request, &[]).unwrap();
    let actual = &report.actual.units[0].factors[0];
    let projected = &report.projected.snapshot.as_ref().unwrap().units[0].factors[0];
    near(actual.delta, 2.0);
    near(actual.gamma, 0.0);
    assert_eq!(actual.above_band, Some(true));
    near(projected.delta, 1.0);
    assert_eq!(projected.above_band, Some(false));
    assert_eq!(actual.status, PRODUCT_RISK_STATUS_OK_V1);
    assert!(report.actual.units[1].factors.is_empty());
    request.factor_bands[0].factor.mark_d1[0] = None;
    let missing = assess_risk_v1(&account, &request, &[]).unwrap();
    let residual = &missing.actual.units[0].factors[0];
    assert_eq!(residual.delta, None);
    assert_eq!(residual.above_band, None);
    assert_eq!(residual.status, PRODUCT_RISK_STATUS_MISSING_V1);
}

#[test]
fn native_gross_inverse_and_premium_use_declared_contract_value_once() {
    let account = account(
        vec![((A, USD), cash(1000))],
        vec![((A, InstrumentId(2)), 2), ((A, InstrumentId(3)), 2)],
    );
    let mut request = request();
    request.frame.instrument_marks[3] = price(200.0);
    let report = assess_risk_v1(&account, &request, &[]).unwrap();
    // Premium value = 20. Inverse PnL = 2*(1/100-1/200) = 1/100.
    near(report.actual.units[0].nav, 1020.01);
    near(report.actual.units[0].eligible_collateral, 1020.01);
    near(report.actual.units[0].gross_exposure, 20.01);
    near(report.actual.units[0].initial_margin, 2.001);
}

#[test]
fn all_eight_commitments_are_enumerated_and_the_ninth_is_rejected() {
    let account = account(
        vec![((A, USD), cash(1000))],
        vec![((A, InstrumentId(0)), 8)],
    );
    let mut request = request();
    for id in 1..=8 {
        request.commitments.push(RiskCommitmentV1 {
            commitment_id: id,
            account: A,
            operations: vec![fill(id, 0, -1)],
            initial_charge: 0.0,
            maintenance_charge: 0.0,
        });
    }
    let report = assess_risk_v1(&account, &request, &[]).unwrap();
    assert_eq!(report.completion_paths.len(), 256);
    assert_eq!(report.projected.completed_mask, 255);
    assert_eq!(
        report.projected.snapshot.as_ref().unwrap().units[0].position_lots[0].1,
        0
    );
    request.commitments.push(RiskCommitmentV1 {
        commitment_id: 9,
        account: A,
        operations: vec![fill(9, 0, -1)],
        initial_charge: 0.0,
        maintenance_charge: 0.0,
    });
    assert_eq!(
        validate_risk_request_v1(&account, &request),
        Err(FinancialErrorV1::Capacity)
    );
}

#[test]
fn only_native_order_accrual_with_a_matching_draw_is_a_risk_commitment() {
    let account = account(vec![((A, USD), cash(1000))], vec![]);
    let mut request = request();
    let amount = ResourceAmountV1 {
        currency: USD,
        count: 3,
    };
    let mut accrual = operation(
        1,
        FinancialOperationKindV1::AccrueInterest { account: A, amount },
    );
    let mut draw = operation(2, FinancialOperationKindV1::Borrow { account: A, amount });
    accrual.causation_id = Some(90);
    draw.causation_id = Some(90);
    request.commitments.push(RiskCommitmentV1 {
        commitment_id: 7,
        account: A,
        operations: vec![accrual, draw],
        initial_charge: 0.0,
        maintenance_charge: 0.0,
    });
    let error = Err(FinancialErrorV1::InvalidInput(
        "unsupported risk commitment operation; lifecycle authority required",
    ));
    assert_eq!(validate_risk_request_v1(&account, &request), error);
    assert_eq!(
        super::validation::validate_risk_request_through(&account, &request, 100, Some(0)),
        Ok(())
    );
    assert_eq!(
        super::validation::validate_risk_request_through(&account, &request, 100, Some(1)),
        error
    );
    request.commitments[0].operations[1].causation_id = Some(91);
    assert_eq!(
        super::validation::validate_risk_request_through(&account, &request, 100, Some(0)),
        error
    );
    for operation in &mut request.commitments[0].operations {
        operation.causation_id = None;
    }
    assert_eq!(validate_risk_request_v1(&account, &request), error);
    assert_eq!(
        super::validation::validate_risk_request_through(&account, &request, 100, Some(0)),
        Ok(())
    );
}
