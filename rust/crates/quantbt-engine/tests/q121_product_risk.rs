//! Public synthetic fixed-state controls. Execution is deferred to the parent's
//! serial resource plan; supplied option samples are not a Rust pricing model.

use std::collections::BTreeMap;
use std::sync::Arc;

use quantbt_domain::ids::{AccountId, CurrencyId, InstrumentId};
use quantbt_domain::quantity_contract::{
    DecimalQuantumV1, ExactDecimalV1, PriceDomain, RoundingMode,
};
use quantbt_engine::account::native_currency::*;
use quantbt_engine::account::products::risk::*;

const A: AccountId = AccountId(7);
const B: AccountId = AccountId(11);
const QUOTE: CurrencyId = CurrencyId(0);
const BASE: CurrencyId = CurrencyId(1);

fn decimal(value: &str) -> ExactDecimalV1 {
    value.parse().unwrap()
}

fn quantum(value: &str) -> DecimalQuantumV1 {
    DecimalQuantumV1::new(decimal(value)).unwrap()
}

fn instrument(
    product: FinancialProductV1,
    settlement: CurrencyId,
    multiplier: &str,
    step: &str,
) -> FinancialInstrumentV1 {
    FinancialInstrumentV1 {
        settlement,
        quantity_quantum: quantum(step),
        multiplier: decimal(multiplier),
        product,
        price_domain: if product == FinancialProductV1::Premium {
            PriceDomain::Nonnegative
        } else {
            PriceDomain::Positive
        },
    }
}

fn opening() -> FinancialStateV1 {
    FinancialStateV1 {
        balances: BTreeMap::new(),
        positions: BTreeMap::new(),
        reservations: BTreeMap::new(),
        transfer_claims: BTreeMap::new(),
    }
}

fn account(instruments: Vec<FinancialInstrumentV1>, state: FinancialStateV1) -> FinancialAccountV1 {
    let currencies = ["0.01", "0.001", "0.01"]
        .into_iter()
        .map(|step| NativeCurrencySpecV1 {
            quantum: quantum(step),
            rounding: RoundingMode::HalfEven,
            principal_limit: 1_000_000,
        })
        .collect();
    FinancialAccountV1::new(
        Arc::new(FinancialPlanV1 {
            accounts: vec![A, B],
            currencies,
            instruments,
            maximum_operations: 64,
        }),
        state,
        FinancialRetentionV1::Audit,
    )
    .unwrap()
}

fn position(state: &mut FinancialStateV1, id: u32, lots: i64, entry: f64) {
    state.positions.insert(
        (A, InstrumentId(id)),
        FinancialPositionV1 {
            lots,
            average_entry: entry,
            realized_native_count: 123,
        },
    );
}

fn price(value: f64) -> FinancialPriceV1 {
    FinancialPriceV1 {
        value,
        economic_at: 0,
        available_at: 0,
        revision: 1,
        maximum_age_ns: 1_000,
    }
}

fn frame(marks: &[f64]) -> FinancialValuationFrameV1 {
    FinancialValuationFrameV1 {
        as_of: 100,
        reporting_currency: QUOTE,
        fx_to_reporting: vec![Some(price(1.0)), Some(price(100.0)), Some(price(2.0))],
        instrument_marks: marks.iter().map(|value| Some(price(*value))).collect(),
        collateral_haircuts: vec![0.2, 0.4, 0.6],
        locked_collateral_eligible: vec![false; 3],
        profile_revision: 1,
    }
}

fn factor(d1: &[f64], d2: &[f64]) -> ProductFactorV1 {
    ProductFactorV1 {
        factor_id: 17,
        unit: PRODUCT_FACTOR_UNIT_PRICE_V1,
        available_at: 0,
        economic_at: 0,
        maximum_age_ns: 1_000,
        smooth: true,
        fx_d1: vec![Some(0.0); 3],
        fx_d2: vec![Some(0.0); 3],
        mark_d1: d1.iter().copied().map(Some).collect(),
        mark_d2: d2.iter().copied().map(Some).collect(),
    }
}

fn request(factor: ProductFactorV1) -> ProductRiskRequestV1 {
    ProductRiskRequestV1 {
        factors: vec![factor],
        scenarios: Vec::new(),
    }
}

fn near(actual: f64, expected: f64, tolerance: f64) {
    assert!(
        (actual - expected).abs() <= tolerance,
        "expected {expected}, got {actual}, tolerance {tolerance}"
    );
}

fn nav(account: &FinancialAccountV1, frame: &FinancialValuationFrameV1) -> f64 {
    account.full_valuation(frame).unwrap().nav.unwrap()
}

fn absent(result: &ProductFactorResultV1, status: u8) {
    assert_eq!(result.status, status);
    assert_eq!(result.delta, None);
    assert_eq!(result.gamma, None);
}

#[test]
fn native_amounts_claims_and_both_fx_chain_terms_match_three_bumps() {
    let mut state = opening();
    state.balances.insert(
        (A, QUOTE),
        NativeBalanceV1 {
            available: 5_000,
            ..NativeBalanceV1::default()
        },
    );
    state.balances.insert(
        (A, BASE),
        NativeBalanceV1 {
            available: 10_000,
            reserved: 2_000,
            locked: 3_000,
            principal: 4_000,
            interest: 500,
            receivable: 1_500,
            payable: 250,
        },
    );
    state.reservations.insert(
        1,
        FinancialReservationV1 {
            id: 1,
            account: A,
            parent_id: 1,
            package_id: 1,
            remaining: vec![ResourceAmountV1 {
                currency: BASE,
                count: 2_000,
            }],
        },
    );
    state.transfer_claims.insert(
        2,
        FinancialTransferClaimV1 {
            claim_id: 2,
            from: A,
            to: B,
            amount: ResourceAmountV1 {
                currency: BASE,
                count: 1_000,
            },
        },
    );
    position(&mut state, 0, 4, 10.0);
    let ledger = account(
        vec![instrument(FinancialProductV1::Linear, BASE, "3", "0.5")],
        state,
    );
    let before = ledger.state().clone();
    let mut prices = frame(&[12.0]);
    prices.fx_to_reporting[1] = Some(price(2.0));
    let mut source = factor(&[0.5], &[0.25]);
    source.fx_d1[1] = Some(0.1);
    source.fx_d2[1] = Some(0.02);
    let mut fx_only = factor(&[0.0], &[0.0]);
    fx_only.factor_id = 18;
    fx_only.unit = PRODUCT_FACTOR_UNIT_FX_V1;
    fx_only.fx_d1[1] = Some(1.0);
    let mut query = request(source);
    query.factors.push(fx_only);
    let mut fx_shock = prices.clone();
    fx_shock.fx_to_reporting[1] = Some(price(3.0));
    query.scenarios.push((91, fx_shock));
    let output = evaluate_product_risk_v1(&ledger, &prices, &query).unwrap();
    // Native wallet net is 11.75; 4 half-unit lots * multiplier 3 give 12 UPL.
    near(output.base_nav.unwrap(), 97.5, 1e-12);
    near(output.factors[0].delta.unwrap(), 8.375, 1e-12);
    near(output.factors[0].gamma.unwrap(), 4.075, 1e-12);
    near(output.factors[1].delta.unwrap(), 23.75, 1e-12);
    near(output.factors[1].gamma.unwrap(), 0.0, 1e-12);
    assert_eq!(output.scenarios, vec![(91, Some(121.25))]);
    let mut previous_error = f64::INFINITY;
    for h in [0.02, 0.01, 0.005] {
        // Explicit smooth factor mapping, not an option-pricing routine.
        let mut plus = prices.clone();
        let mut minus = prices.clone();
        plus.instrument_marks[0] = Some(price(12.0 + 0.5 * h + 0.125 * h * h));
        minus.instrument_marks[0] = Some(price(12.0 - 0.5 * h + 0.125 * h * h));
        plus.fx_to_reporting[1] = Some(price(2.0 + 0.1 * h + 0.01 * h * h));
        minus.fx_to_reporting[1] = Some(price(2.0 - 0.1 * h + 0.01 * h * h));
        let (up, down) = (nav(&ledger, &plus), nav(&ledger, &minus));
        let delta = (up - down) / (2.0 * h);
        let gamma = (up - 2.0 * output.base_nav.unwrap() + down) / (h * h);
        near(delta, output.factors[0].delta.unwrap(), 5e-5);
        near(gamma, output.factors[0].gamma.unwrap(), 1e-5);
        let error = (delta - output.factors[0].delta.unwrap()).abs();
        assert!(error < previous_error);
        previous_error = error;
    }
    assert_eq!(ledger.state(), &before);
}

#[test]
fn inverse_wallet_plus_upl_has_nav_100_delta_zero_and_gamma_zero() {
    let mut state = opening();
    state.balances.insert(
        (A, BASE),
        NativeBalanceV1 {
            available: 1_000,
            ..NativeBalanceV1::default()
        },
    );
    position(&mut state, 0, -1, 100.0);
    let ledger = account(
        vec![instrument(FinancialProductV1::Inverse, BASE, "100", "1")],
        state,
    );
    let before = ledger.state().clone();
    let prices = frame(&[100.0]);
    let mut whole = factor(&[1.0], &[0.0]);
    whole.fx_d1[1] = Some(1.0);
    let mut native_only = factor(&[1.0], &[0.0]);
    native_only.factor_id = 18;
    let mut curved_mark = factor(&[2.0], &[0.4]);
    curved_mark.factor_id = 19;
    let mut query = request(whole);
    query.factors.extend([native_only, curved_mark]);
    for (id, spot) in [(23, 80.0), (11, 100.0), (7, 125.0)] {
        let mut shock = prices.clone();
        shock.instrument_marks[0] = Some(price(spot));
        shock.fx_to_reporting[1] = Some(price(spot));
        query.scenarios.push((id, shock));
    }
    let output = evaluate_product_risk_v1(&ledger, &prices, &query).unwrap();
    near(output.base_nav.unwrap(), 100.0, 1e-12);
    near(output.factors[0].delta.unwrap(), 0.0, 1e-12);
    near(output.factors[0].gamma.unwrap(), 0.0, 1e-12);
    near(output.factors[1].delta.unwrap(), -1.0, 1e-12);
    near(output.factors[1].gamma.unwrap(), 0.02, 1e-12);
    near(output.factors[2].delta.unwrap(), -2.0, 1e-12);
    near(output.factors[2].gamma.unwrap(), -0.32, 1e-12);
    assert_eq!(
        output.scenarios.iter().map(|row| row.0).collect::<Vec<_>>(),
        vec![23, 11, 7]
    );
    for (_, value) in output.scenarios {
        near(value.unwrap(), 100.0, 1e-12);
    }
    for h in [1.0, 0.1, 0.01] {
        let mut plus = prices.clone();
        let mut minus = prices.clone();
        plus.instrument_marks[0] = Some(price(100.0 + h));
        plus.fx_to_reporting[1] = Some(price(100.0 + h));
        minus.instrument_marks[0] = Some(price(100.0 - h));
        minus.fx_to_reporting[1] = Some(price(100.0 - h));
        let (up, down) = (nav(&ledger, &plus), nav(&ledger, &minus));
        near((up - down) / (2.0 * h), 0.0, 1e-9);
        near((up - 200.0 + down) / (h * h), 0.0, 1e-7);
    }
    assert_eq!(ledger.state(), &before);
}

#[test]
fn supplied_option_gamma_survives_local_delta_hedge_and_finite_shock() {
    let mut state = opening();
    state.balances.insert(
        (A, QUOTE),
        NativeBalanceV1 {
            available: 100_000,
            ..NativeBalanceV1::default()
        },
    );
    position(&mut state, 0, 2, 4.0);
    position(&mut state, 1, -3, 100.0);
    let ledger = account(
        vec![
            instrument(FinancialProductV1::Premium, QUOTE, "3", "1"),
            instrument(FinancialProductV1::Linear, QUOTE, "1", "1"),
        ],
        state,
    );
    let before = ledger.state().clone();
    let prices = frame(&[5.0, 100.0]);
    let mut query = request(factor(&[0.5, 1.0], &[0.0625, 0.0]));
    let mut vega = factor(&[4.0, 0.0], &[0.25, 0.0]);
    vega.factor_id = 18;
    vega.unit = PRODUCT_FACTOR_UNIT_VOLATILITY_V1;
    let mut theta = factor(&[-2.0, 0.0], &[0.0, 0.0]);
    theta.factor_id = 19;
    theta.unit = PRODUCT_FACTOR_UNIT_TIME_YEAR_V1;
    query.factors.extend([vega, theta]);
    // These are literal source rows, not calibrated/venue or Black76 claims.
    let mut shock = prices.clone();
    shock.instrument_marks = vec![Some(price(27.5)), Some(price(120.0))];
    query.scenarios.push((55, shock));
    let output = evaluate_product_risk_v1(&ledger, &prices, &query).unwrap();
    near(output.base_nav.unwrap(), 1_030.0, 1e-12);
    near(output.factors[0].delta.unwrap(), 0.0, 1e-12);
    near(output.factors[0].gamma.unwrap(), 0.375, 1e-12);
    near(output.factors[1].delta.unwrap(), 24.0, 1e-12);
    near(output.factors[1].gamma.unwrap(), 1.5, 1e-12);
    assert_eq!(output.factors[1].unit, PRODUCT_FACTOR_UNIT_VOLATILITY_V1);
    near(output.factors[2].delta.unwrap(), -12.0, 1e-12);
    assert_eq!(output.factors[2].unit, PRODUCT_FACTOR_UNIT_TIME_YEAR_V1);
    assert_eq!(output.scenarios, vec![(55, Some(1_105.0))]);
    near(
        output.scenarios[0].1.unwrap() - output.base_nav.unwrap(),
        75.0,
        1e-12,
    );
    for (h, low_mark, high_mark) in [
        (2.0, 4.125, 6.125),
        (1.0, 4.53125, 5.53125),
        (0.5, 4.7578125, 5.2578125),
    ] {
        let plus = frame(&[high_mark, 100.0 + h]);
        let minus = frame(&[low_mark, 100.0 - h]);
        let (up, down) = (nav(&ledger, &plus), nav(&ledger, &minus));
        near((up - down) / (2.0 * h), 0.0, 1e-12);
        near((up - 2_060.0 + down) / (h * h), 0.375, 1e-12);
    }
    assert_eq!(ledger.state(), &before);
}

fn linear_fixture() -> (
    FinancialAccountV1,
    FinancialValuationFrameV1,
    ProductRiskRequestV1,
) {
    let mut state = opening();
    state.balances.insert(
        (A, BASE),
        NativeBalanceV1 {
            available: 1_000,
            ..NativeBalanceV1::default()
        },
    );
    position(&mut state, 0, 1, 90.0);
    let ledger = account(
        vec![instrument(FinancialProductV1::Linear, BASE, "1", "1")],
        state,
    );
    (ledger, frame(&[100.0]), request(factor(&[1.0], &[0.0])))
}

#[test]
fn missing_stale_unavailable_and_nonsmooth_are_not_zero_greeks() {
    let (ledger, prices, query) = linear_fixture();
    let mut rows = Vec::new();
    let mut missing = query.factors[0].clone();
    missing.factor_id = 1;
    missing.mark_d2[0] = None;
    rows.push((missing, PRODUCT_RISK_STATUS_MISSING_V1));
    let mut missing_fx = query.factors[0].clone();
    missing_fx.factor_id = 2;
    missing_fx.fx_d1[1] = None;
    rows.push((missing_fx, PRODUCT_RISK_STATUS_MISSING_V1));
    let mut stale = query.factors[0].clone();
    stale.factor_id = 3;
    stale.maximum_age_ns = 99;
    rows.push((stale, PRODUCT_RISK_STATUS_STALE_V1));
    let mut future = query.factors[0].clone();
    future.factor_id = 4;
    future.available_at = 101;
    rows.push((future, PRODUCT_RISK_STATUS_UNAVAILABLE_V1));
    let mut kink = query.factors[0].clone();
    kink.factor_id = 5;
    kink.smooth = false;
    rows.push((kink, PRODUCT_RISK_STATUS_NONDIFFERENTIABLE_V1));
    let mut future_economic = query.factors[0].clone();
    future_economic.factor_id = 6;
    future_economic.economic_at = 101;
    future_economic.available_at = 101;
    rows.push((future_economic, PRODUCT_RISK_STATUS_UNAVAILABLE_V1));
    let mut ancient = query.factors[0].clone();
    ancient.factor_id = 7;
    ancient.economic_at = i64::MIN;
    ancient.available_at = i64::MIN;
    ancient.maximum_age_ns = i64::MAX;
    rows.push((ancient, PRODUCT_RISK_STATUS_STALE_V1));
    for (source, status) in rows {
        let output = evaluate_product_risk_v1(&ledger, &prices, &request(source)).unwrap();
        assert!(output.base_nav.is_some());
        absent(&output.factors[0], status);
    }
    let mut exact_boundary = query.clone();
    exact_boundary.factors[0].maximum_age_ns = 100;
    exact_boundary.factors[0].fx_d1[2] = None;
    exact_boundary.factors[0].fx_d2[2] = None;
    assert_eq!(
        evaluate_product_risk_v1(&ledger, &prices, &exact_boundary)
            .unwrap()
            .factors[0]
            .status,
        PRODUCT_RISK_STATUS_OK_V1
    );
    for (kind, status) in [
        (0, PRODUCT_RISK_STATUS_MISSING_V1),
        (1, PRODUCT_RISK_STATUS_UNAVAILABLE_V1),
        (2, PRODUCT_RISK_STATUS_STALE_V1),
        (3, PRODUCT_RISK_STATUS_UNAVAILABLE_V1),
    ] {
        let mut bad = prices.clone();
        match kind {
            0 => bad.instrument_marks[0] = None,
            1 => bad.instrument_marks[0].as_mut().unwrap().available_at = 101,
            2 => bad.fx_to_reporting[1].as_mut().unwrap().maximum_age_ns = 99,
            _ => bad.instrument_marks[0].as_mut().unwrap().economic_at = 101,
        }
        let mut scenarios = query.clone();
        scenarios.scenarios = vec![(1, bad.clone()), (2, prices.clone())];
        let output = evaluate_product_risk_v1(&ledger, &bad, &scenarios).unwrap();
        assert_eq!(output.base_nav, None);
        absent(&output.factors[0], status);
        assert_eq!(output.scenarios[0], (1, None));
        assert_eq!(output.scenarios[1].1, Some(nav(&ledger, &prices)));
    }
}

#[test]
fn fx_and_knowledge_changes_are_observed_even_with_same_revisions() {
    let (ledger, mut prices, query) = linear_fixture();
    let first = evaluate_product_risk_v1(&ledger, &prices, &query).unwrap();
    near(first.base_nav.unwrap(), 1_100.0, 1e-12);
    prices.fx_to_reporting[1].as_mut().unwrap().value = 125.0;
    let changed_fx = evaluate_product_risk_v1(&ledger, &prices, &query).unwrap();
    near(changed_fx.base_nav.unwrap(), 1_375.0, 1e-12);
    near(changed_fx.factors[0].delta.unwrap(), 125.0, 1e-12);
    prices.instrument_marks[0].as_mut().unwrap().available_at = 101;
    let future = evaluate_product_risk_v1(&ledger, &prices, &query).unwrap();
    assert_eq!(future.base_nav, None);
    absent(&future.factors[0], PRODUCT_RISK_STATUS_UNAVAILABLE_V1);
    prices.as_of = 101;
    let known = evaluate_product_risk_v1(&ledger, &prices, &query).unwrap();
    assert_eq!(known.base_nav, changed_fx.base_nav);
    prices.fx_to_reporting[1].as_mut().unwrap().maximum_age_ns = 100;
    let stale = evaluate_product_risk_v1(&ledger, &prices, &query).unwrap();
    assert_eq!(stale.base_nav, None);
    absent(&stale.factors[0], PRODUCT_RISK_STATUS_STALE_V1);
}

#[test]
fn malformed_rows_and_nonfinite_inputs_fail_instead_of_becoming_missing() {
    let (ledger, prices, query) = linear_fixture();
    for slot in 0..4 {
        let mut bad = query.clone();
        match slot {
            0 => {
                bad.factors[0].fx_d1.pop();
            }
            1 => {
                bad.factors[0].fx_d2.pop();
            }
            2 => {
                bad.factors[0].mark_d1.pop();
            }
            _ => {
                bad.factors[0].mark_d2.pop();
            }
        }
        assert!(matches!(
            evaluate_product_risk_v1(&ledger, &prices, &bad),
            Err(FinancialErrorV1::InvalidInput(_))
        ));
        for value in [f64::NAN, f64::INFINITY, f64::NEG_INFINITY] {
            let mut bad = query.clone();
            match slot {
                0 => bad.factors[0].fx_d1[1] = Some(value),
                1 => bad.factors[0].fx_d2[1] = Some(value),
                2 => bad.factors[0].mark_d1[0] = Some(value),
                _ => bad.factors[0].mark_d2[0] = Some(value),
            }
            assert_eq!(
                evaluate_product_risk_v1(&ledger, &prices, &bad),
                Err(FinancialErrorV1::InvalidInput("risk factor derivative"))
            );
        }
    }
    for kind in 0..4 {
        let mut bad = query.clone();
        match kind {
            0 => bad.factors[0].unit = 4,
            1 => bad.factors[0].maximum_age_ns = -1,
            2 => bad.factors[0].fx_d1[0] = Some(1.0),
            _ => bad.factors[0].fx_d2[0] = Some(1.0),
        }
        assert!(matches!(
            evaluate_product_risk_v1(&ledger, &prices, &bad),
            Err(FinancialErrorV1::InvalidInput(_))
        ));
    }
    let mut bad = query.clone();
    bad.factors.push(bad.factors[0].clone());
    assert_eq!(
        evaluate_product_risk_v1(&ledger, &prices, &bad),
        Err(FinancialErrorV1::InvalidInput("duplicate risk factor ID"))
    );
    let mut overflow = query.clone();
    overflow.factors[0].mark_d1[0] = Some(f64::MAX);
    assert_eq!(
        evaluate_product_risk_v1(&ledger, &prices, &overflow),
        Err(FinancialErrorV1::Overflow)
    );
    let mut nonfinite_frame = prices.clone();
    nonfinite_frame.instrument_marks[0].as_mut().unwrap().value = f64::NAN;
    assert!(matches!(
        evaluate_product_risk_v1(&ledger, &nonfinite_frame, &query),
        Err(FinancialErrorV1::InvalidInput(_))
    ));
}

#[test]
fn scenario_ids_shapes_numeraire_and_timestamps_are_validated() {
    let (ledger, prices, query) = linear_fixture();
    let mut duplicate = query.clone();
    duplicate.scenarios = vec![(1, prices.clone()), (1, prices.clone())];
    assert_eq!(
        evaluate_product_risk_v1(&ledger, &prices, &duplicate),
        Err(FinancialErrorV1::InvalidInput("duplicate risk scenario ID"))
    );
    for kind in 0..6 {
        let mut shock = prices.clone();
        match kind {
            0 => {
                shock.fx_to_reporting.pop();
            }
            1 => shock.reporting_currency = BASE,
            2 => shock.instrument_marks[0].as_mut().unwrap().maximum_age_ns = -1,
            3 => shock.collateral_haircuts[1] = f64::NAN,
            4 => shock.fx_to_reporting[1].as_mut().unwrap().value = f64::INFINITY,
            _ => shock.fx_to_reporting[1].as_mut().unwrap().value = 0.0,
        }
        let mut bad = query.clone();
        bad.scenarios.push((1, shock));
        assert!(matches!(
            evaluate_product_risk_v1(&ledger, &prices, &bad),
            Err(FinancialErrorV1::InvalidInput(_))
        ));
    }
}

#[test]
fn request_capacity_is_inclusive_and_ids_are_local_to_each_kind() {
    let ledger = account(Vec::new(), opening());
    let prices = frame(&[]);
    let template = factor(&[], &[]);
    let mut query = ProductRiskRequestV1 {
        factors: (0..64)
            .map(|id| ProductFactorV1 {
                factor_id: id,
                ..template.clone()
            })
            .collect(),
        scenarios: (0..1024).map(|id| (id, prices.clone())).collect(),
    };
    let output = evaluate_product_risk_v1(&ledger, &prices, &query).unwrap();
    assert_eq!(output.factors.len(), 64);
    assert_eq!(output.scenarios.len(), 1024);
    assert_eq!(output.base_nav, Some(0.0));
    query.factors.push(ProductFactorV1 {
        factor_id: 64,
        ..template
    });
    assert_eq!(
        evaluate_product_risk_v1(&ledger, &prices, &query),
        Err(FinancialErrorV1::Capacity)
    );
    query.factors.pop();
    query.scenarios.push((1024, prices));
    assert_eq!(
        evaluate_product_risk_v1(&ledger, &frame(&[]), &query),
        Err(FinancialErrorV1::Capacity)
    );
}
