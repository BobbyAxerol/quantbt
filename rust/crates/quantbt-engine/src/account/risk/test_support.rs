use super::*;
use crate::account::{carry::LiquidityPointV1, native_currency::*};
use quantbt_domain::{
    ids::{AccountId, CurrencyId, InstrumentId},
    quantity_contract::{DecimalQuantumV1, PriceDomain, RoundingMode},
};
use std::{collections::BTreeMap, sync::Arc};

pub(super) const A: AccountId = AccountId(0);
pub(super) const B: AccountId = AccountId(1);
pub(super) const USD: CurrencyId = CurrencyId(0);
pub(super) const ALT: CurrencyId = CurrencyId(1);

pub(super) fn account(
    balances: Vec<((AccountId, CurrencyId), NativeBalanceV1)>,
    positions: Vec<((AccountId, InstrumentId), i64)>,
) -> FinancialAccountV1 {
    let quantum = DecimalQuantumV1::new("1".parse().unwrap()).unwrap();
    let plan = Arc::new(FinancialPlanV1 {
        accounts: vec![A, B],
        currencies: vec![
            NativeCurrencySpecV1 {
                quantum,
                rounding: RoundingMode::HalfEven,
                principal_limit: 1000,
            };
            2
        ],
        instruments: [
            FinancialProductV1::Linear,
            FinancialProductV1::Linear,
            FinancialProductV1::Premium,
            FinancialProductV1::Inverse,
        ]
        .into_iter()
        .map(|product| FinancialInstrumentV1 {
            settlement: USD,
            quantity_quantum: quantum,
            multiplier: "1".parse().unwrap(),
            product,
            price_domain: PriceDomain::Positive,
        })
        .collect(),
        maximum_operations: 4096,
    });
    FinancialAccountV1::new(
        plan,
        FinancialStateV1 {
            balances: balances.into_iter().collect(),
            positions: positions
                .into_iter()
                .map(|(key, lots)| {
                    (
                        key,
                        FinancialPositionV1 {
                            lots,
                            average_entry: if lots == 0 { 0.0 } else { 100.0 },
                            realized_native_count: 0,
                        },
                    )
                })
                .collect(),
            reservations: BTreeMap::new(),
            transfer_claims: BTreeMap::new(),
        },
        FinancialRetentionV1::Audit,
    )
    .unwrap()
}

pub(super) fn cash(count: i64) -> NativeBalanceV1 {
    NativeBalanceV1 {
        available: count,
        ..NativeBalanceV1::default()
    }
}

pub(super) fn price(value: f64) -> Option<FinancialPriceV1> {
    Some(FinancialPriceV1 {
        value,
        economic_at: 100,
        available_at: 100,
        revision: 1,
        maximum_age_ns: 1000,
    })
}

pub(super) fn request() -> RiskRequestV1 {
    RiskRequestV1 {
        version: 1,
        frame: FinancialValuationFrameV1 {
            as_of: 100,
            reporting_currency: USD,
            fx_to_reporting: vec![price(1.0), price(2.0)],
            instrument_marks: vec![price(100.0), price(100.0), price(10.0), price(100.0)],
            collateral_haircuts: vec![1.0; 2],
            locked_collateral_eligible: vec![false; 2],
            profile_revision: 1,
        },
        profiles: [A, B]
            .into_iter()
            .map(|account| RiskProfileV1 {
                account,
                profile_id: 10 + u64::from(account.0),
                revision: 1,
                effective_at: 100,
                available_at: 100,
                maximum_age_ns: 1000,
                method: RiskMethodV1::Gross,
                collateral: [USD, ALT]
                    .into_iter()
                    .map(|currency| RiskCollateralScheduleV1 {
                        currency,
                        mode: RiskTierModeV1::Marginal,
                        tiers: vec![RiskCollateralTierV1 {
                            upper_bound: None,
                            factor: 1.0,
                        }],
                        locked_eligible: false,
                    })
                    .collect(),
                margin: RiskMarginParametersV1 {
                    initial_rate: 0.1,
                    maintenance_rate: 0.05,
                    initial_floor: 0.0,
                    maintenance_floor: 0.0,
                    initial_addon: 0.0,
                    maintenance_addon: 0.0,
                },
            })
            .collect(),
        scenarios: vec![],
        obligations: vec![],
        horizons: vec![100],
        commitments: vec![],
        planner: None,
        factor_bands: vec![],
    }
}

pub(super) fn operation(id: u64, kind: FinancialOperationKindV1) -> FinancialOperationV1 {
    FinancialOperationV1 {
        operation_id: id,
        source_event_id: id,
        causation_id: None,
        correlation_id: 0,
        economic_at: 100,
        available_at: 100,
        definition_revision: 1,
        revision: 0,
        kind,
        fees: vec![],
        reservation: None,
    }
}

pub(super) fn fill(id: u64, instrument: u32, lots: i64) -> FinancialOperationV1 {
    operation(
        id,
        FinancialOperationKindV1::PositionFill {
            account: A,
            instrument: InstrumentId(instrument),
            lots,
            price: "100".parse().unwrap(),
        },
    )
}

pub(super) fn scenario(request: &RiskRequestV1, id: u64, marks: [f64; 4]) -> RiskScenarioV1 {
    let mut frame = request.frame.clone();
    frame.instrument_marks = marks.into_iter().map(price).collect();
    RiskScenarioV1 {
        scenario_id: id,
        frame,
        collateral_factors: vec![1.0; 2],
    }
}

pub(super) fn near(actual: Option<f64>, expected: f64) {
    let actual = actual.expect("available expected value");
    assert!(
        (actual - expected).abs() <= 1e-8 + 1e-12 * expected.abs(),
        "{actual} != {expected}"
    );
}

pub(super) fn recalled(account: &FinancialAccountV1, currency: CurrencyId) -> LiquidityPointV1 {
    let b = account.state.balances[&(A, currency)];
    LiquidityPointV1 {
        account: A,
        currency,
        available: b.available,
        reserved: b.reserved,
        locked: b.locked,
        receivable: b.receivable,
        principal: b.principal,
        interest: b.interest,
        recalled: true,
        due_shortfall: 0,
        borrow_terms: None,
    }
}
