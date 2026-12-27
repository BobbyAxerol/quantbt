//! One unit of 1e-8 against billions, for every method with an exact margin.
//! The needed cash below is worked out by hand in whole units.
use super::{assess_risk_v1, test_support::*, *};
use crate::account::native_currency::*;
use quantbt_domain::{
    ids::{AccountId, InstrumentId},
    quantity_contract::DecimalQuantumV1,
};
use std::sync::Arc;

const UNIT: f64 = 1e-8;
const PER_UNIT: i64 = 100_000_000;

/// Each owner holds `lots` of `instrument` and half of 100 000 000 of the
/// second currency (rate 2, factor 0.95), so 95 000 000 of collateral.
fn large(
    owners: &[AccountId],
    instrument: u32,
    lots: i64,
    entry: f64,
    cash_units: i64,
) -> FinancialAccountV1 {
    let shape = account(vec![], vec![]);
    let mut plan = (*shape.plan).clone();
    for spec in &mut plan.currencies {
        spec.quantum = DecimalQuantumV1::new("0.00000001".parse().unwrap()).unwrap();
    }
    let mut state = shape.state.clone();
    for owner in owners {
        state.balances.insert((*owner, USD), cash(cash_units));
        state
            .balances
            .insert((*owner, ALT), cash(50_000_000 * PER_UNIT));
        state.positions.insert(
            (*owner, InstrumentId(instrument)),
            FinancialPositionV1 {
                lots,
                average_entry: entry,
                realized_native_count: 0,
            },
        );
    }
    FinancialAccountV1::new(Arc::new(plan), state, FinancialRetentionV1::Audit).unwrap()
}

fn terms(method: RiskMethodV1, instrument: usize, mark: f64) -> RiskRequestV1 {
    let mut request = request();
    request.frame.instrument_marks[instrument] = price(mark);
    if method.is_scenario() {
        let mut marks = [100.0, 100.0, 10.0, 100.0];
        marks[instrument] = 90.0;
        request.scenarios = vec![scenario(&request, 1, marks)];
    }
    for profile in &mut request.profiles {
        profile.method = method.clone();
        profile.collateral[1].tiers[0].factor = 0.95;
    }
    request
}

fn check(
    owners: &[AccountId],
    instrument: u32,
    lots: i64,
    prices: (f64, f64),
    method: RiskMethodV1,
    whole: i64,
) {
    let request = terms(method.clone(), instrument as usize, prices.1);
    for missing in [-1, 0, 1, 2] {
        let account = large(
            owners,
            instrument,
            lots,
            prices.0,
            whole * PER_UNIT - missing,
        );
        let report = assess_risk_v1(&account, &request, &[]).unwrap().actual;
        let exact = if method.pool_id().is_some() {
            report.pools[0].exact_margin.clone()
        } else {
            report.units[0].exact_margin.clone()
        };
        let exact = exact.unwrap_or_else(|| panic!("{method:?} has no exact margin"));
        let expected = missing as f64 * UNIT * owners.len() as f64;
        assert!(
            (exact.initial_gap() - expected).abs() < 1e-15,
            "{method:?} {missing} {exact:?}"
        );
        assert_eq!(exact.rounding(), 0.0);
        let reported = if method.pool_id().is_some() {
            report.pools[0].initial_shortfall
        } else {
            report.units[0].initial_shortfall
        };
        assert!((reported.unwrap() - expected.max(0.0)).abs() < 1e-15);
    }
}

#[test]
fn gross_margin_shows_one_unit_for_each_product() {
    // Linear: 9.91e8 margin + 0.9e8 loss - 0.95e8 of the second currency.
    check(
        &[A],
        0,
        PER_UNIT,
        (100.0, 99.1),
        RiskMethodV1::Gross,
        986_000_000,
    );
    // Premium: 9.91e8 margin - 99.1e8 value - 0.95e8, so cash is owed.
    check(
        &[A],
        2,
        PER_UNIT,
        (100.0, 99.1),
        RiskMethodV1::Gross,
        -9_014_000_000,
    );
    // Inverse from 125 to 100: 1e9 margin + 2e9 loss - 0.95e8.
    check(
        &[A],
        3,
        10_000 * PER_UNIT,
        (125.0, 100.0),
        RiskMethodV1::Gross,
        2_905_000_000,
    );
}

#[test]
fn scenario_margin_shows_one_unit() {
    // Loss 9.1e8 at a tenth, 0.9e8 already lost, less 0.95e8.
    check(
        &[A],
        0,
        PER_UNIT,
        (100.0, 99.1),
        RiskMethodV1::Scenario,
        86_000_000,
    );
}

#[test]
fn a_pool_adds_its_members_before_it_decides() {
    check(
        &[A, B],
        0,
        PER_UNIT,
        (100.0, 99.1),
        RiskMethodV1::CrossGross(7),
        986_000_000,
    );
    check(
        &[A, B],
        0,
        PER_UNIT,
        (100.0, 99.1),
        RiskMethodV1::CrossScenario(7),
        86_000_000,
    );
}

#[test]
fn a_small_member_does_not_hide_the_unit_of_a_large_pool() {
    // B holds one unit of cash and nothing else.
    for method in [RiskMethodV1::CrossGross(7), RiskMethodV1::CrossScenario(7)] {
        let whole = if method.is_scenario() {
            86_000_000
        } else {
            986_000_000
        };
        let request = terms(method, 0, 99.1);
        for missing in [-1, 0, 1, 2] {
            let mut account = large(&[A], 0, PER_UNIT, 100.0, whole * PER_UNIT - missing - 1);
            account.state.balances.insert((B, USD), cash(1));
            let report = assess_risk_v1(&account, &request, &[]).unwrap().actual;
            let exact = report.pools[0].exact_margin.as_ref().unwrap();
            assert!((exact.initial_gap() - missing as f64 * UNIT).abs() < 1e-15);
        }
    }
}

#[test]
fn a_maintenance_tier_shows_one_unit() {
    let schedule = RiskMaintenanceScheduleV1 {
        instrument: InstrumentId(0),
        basis: RiskMaintenanceBasisV1::SettlementNotional,
        tiers: vec![
            RiskMaintenanceTierV1 {
                upper_bound: 1e9,
                rate: 0.04,
                deduction: 0.0,
            },
            RiskMaintenanceTierV1 {
                upper_bound: 1e11,
                rate: 0.05,
                deduction: 1e7,
            },
        ],
        manifest_sha256: "a".repeat(64),
        resolved_sha256: "b".repeat(64),
    };
    let method = RiskMethodV1::TieredGross(Arc::new(schedule));
    let mut request = terms(method, 0, 99.1);
    request.profiles.iter_mut().for_each(|row| {
        row.margin.initial_rate = 0.01;
        row.margin.maintenance_rate = 0.0;
    });
    // 4.955e8 - 0.1e8 of margin, 0.9e8 lost, less 0.95e8.
    for missing in [-1, 0, 1] {
        let account = large(&[A], 0, PER_UNIT, 100.0, 480_500_000 * PER_UNIT - missing);
        let report = assess_risk_v1(&account, &request, &[]).unwrap().actual;
        let exact = report.units[0].exact_margin.as_ref().unwrap();
        assert!((exact.maintenance_gap() - missing as f64 * UNIT).abs() < 1e-15);
    }
}

#[test]
fn an_averaged_entry_reports_what_it_lost() {
    // 9.91e8 + 470e8 / 300 - 0.95e8 = 1 052 666 666.666..., to the next unit.
    let mut account = large(&[A], 0, PER_UNIT, 302.0 / 3.0, 0);
    let needed = cash(1_052_666_666 * PER_UNIT + 66_666_667);
    account.state.balances.insert((A, USD), needed);
    let report = assess_risk_v1(&account, &terms(RiskMethodV1::Gross, 0, 99.1), &[]).unwrap();
    let exact = report.actual.units[0].exact_margin.as_ref().unwrap();
    assert!(exact.rounding() > UNIT && exact.rounding() < 1e-4);
}

#[test]
fn a_thin_margin_on_a_large_position_is_exact() {
    // 1e6 lots at 100: 1e8 of exposure, 1e5 of margin at a tenth of a percent.
    // The balances alone would look too small to lose a unit.
    let mut request = terms(RiskMethodV1::Gross, 0, 100.0);
    for row in &mut request.profiles {
        row.margin.initial_rate = 0.001;
        row.margin.maintenance_rate = 0.0005;
    }
    let mut account = large(&[A], 0, 1_000_000, 100.0, 100_000 * PER_UNIT);
    account.state.balances.remove(&(A, ALT));
    let report = assess_risk_v1(&account, &request, &[]).unwrap().actual;
    let exact = report.units[0].exact_margin.as_ref().unwrap();
    assert_eq!(exact.initial_gap(), 0.0);
}

#[test]
fn an_averaged_entry_reports_what_it_lost_even_far_from_its_limit() {
    // Same 302/3 averaged position, but with huge excess cash so before-gap >> noise.
    // Reversing/closing can still inherit the averaged entry's rounding error.
    let mut account = large(&[A], 0, PER_UNIT, 302.0 / 3.0, 0);
    account
        .state
        .balances
        .insert((A, USD), cash(5_000_000_000 * PER_UNIT));
    let report = assess_risk_v1(&account, &terms(RiskMethodV1::Gross, 0, 99.1), &[]).unwrap();
    let exact = report.actual.units[0].exact_margin.as_ref().unwrap();
    assert!(exact.rounding() > UNIT && exact.rounding() < 1e-4);
}

#[test]
fn an_ordinary_account_keeps_the_plain_report() {
    let account = account(
        vec![((A, USD), cash(1000))],
        vec![((A, InstrumentId(0)), 100)],
    );
    let report = assess_risk_v1(&account, &request(), &[]).unwrap();
    assert_eq!(report.actual.units[0].exact_margin, None);
}
