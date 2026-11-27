//! Tiny supplied-financial-fact controls, not matching or strategy evidence.
//! Hand expectations are native counts. Execution belongs to the parent's
//! pinned resource plan; this file does not launch a test/build or read data.

use quantbt_domain::{
    ids::{AccountId, CurrencyId, InstrumentId},
    quantity_contract::{DecimalQuantumV1, ExactDecimalV1, PriceDomain, RoundingMode},
};
use quantbt_engine::account::carry::CarryActionV1 as C;
use quantbt_engine::account::native_currency::FinancialOperationKindV1 as F;
use quantbt_engine::account::products::ProductActionV1 as P;
use quantbt_engine::account::products::risk::*;
use quantbt_engine::account::{carry::*, native_currency::*, products::*};
use std::{collections::BTreeMap, sync::Arc};

const A: AccountId = AccountId(7);
const QUOTE: CurrencyId = CurrencyId(0);
const BASE: CurrencyId = CurrencyId(1);
const I: InstrumentId = InstrumentId(0);
const HEDGE: InstrumentId = InstrumentId(1);
const Q: i64 = 100;
const U: i64 = 1_000_000_000_000;

fn dec(value: &str) -> ExactDecimalV1 {
    value.parse().unwrap()
}
fn quantum(value: &str) -> DecimalQuantumV1 {
    DecimalQuantumV1::new(dec(value)).unwrap()
}
fn eid(sequence: u64) -> u64 {
    10_000 + sequence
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
fn definition(
    product: FinancialProductV1,
    settlement: CurrencyId,
    multiplier: &str,
) -> FinancialInstrumentV1 {
    FinancialInstrumentV1 {
        settlement,
        quantity_quantum: quantum("1"),
        multiplier: dec(multiplier),
        product,
        price_domain: if product == FinancialProductV1::Inverse {
            PriceDomain::Positive
        } else {
            PriceDomain::Nonnegative
        },
    }
}
fn profile(kind: ProductKindV1, settlement: CurrencyId) -> ProductProfileV1 {
    let option = !matches!(
        kind,
        ProductKindV1::LinearFuture | ProductKindV1::InverseFuture
    );
    ProductProfileV1 {
        instrument: I,
        kind,
        quote: QUOTE,
        settlement,
        strike: dec(if option { "100" } else { "0" }),
        last_trade: if option { 19 } else { 99 },
        fixing_start: if option { 20 } else { 100 },
        fixing_end: if option { 20 } else { 100 },
        expires_at: if option { 20 } else { 100 },
        earliest_payment: if option { 25 } else { 105 },
        allow_early_termination: false,
    }
}
fn opening(quote: i64, base: i64) -> FinancialStateV1 {
    FinancialStateV1 {
        balances: BTreeMap::from([
            (
                (A, QUOTE),
                NativeBalanceV1 {
                    available: quote,
                    ..Default::default()
                },
            ),
            (
                (A, BASE),
                NativeBalanceV1 {
                    available: base,
                    ..Default::default()
                },
            ),
        ]),
        positions: BTreeMap::new(),
        reservations: BTreeMap::new(),
        transfer_claims: BTreeMap::new(),
    }
}
fn operation(id: u64, time: i64, kind: F) -> FinancialOperationV1 {
    FinancialOperationV1 {
        operation_id: id,
        source_event_id: 1_000 + id,
        causation_id: None,
        correlation_id: id,
        economic_at: time,
        available_at: time,
        definition_revision: 1,
        revision: 0,
        kind,
        fees: vec![],
        reservation: None,
    }
}
fn fill(
    id: u64,
    time: i64,
    instrument: InstrumentId,
    lots: i64,
    value: &str,
) -> FinancialOperationV1 {
    operation(
        id,
        time,
        F::PositionFill {
            account: A,
            instrument,
            lots,
            price: dec(value),
        },
    )
}
fn event(sequence: u64, time: i64, action: C) -> CarryEventV1 {
    CarryEventV1 {
        event_id: eid(sequence),
        source_id: 7,
        source_sequence: sequence,
        economic_at: time,
        available_at: time,
        received_at: time,
        microstep: 0,
        revision: 0,
        causes: vec![],
        fees: vec![],
        action,
    }
}
fn product(sequence: u64, economic: i64, available: i64, action: P) -> CarryEventV1 {
    CarryEventV1 {
        available_at: available,
        received_at: available,
        ..event(sequence, economic, C::Product(action))
    }
}
fn fixing(
    sequence: u64,
    economic: i64,
    available: i64,
    value: &str,
    final_fixing: bool,
) -> CarryEventV1 {
    product(
        sequence,
        economic,
        available,
        P::Fixing {
            instrument: I,
            value: dec(value),
            window_start: economic,
            window_end: economic,
            final_fixing,
        },
    )
}
fn mark(sequence: u64, time: i64, instrument: InstrumentId, value: f64) -> CarryEventV1 {
    event(
        sequence,
        time,
        C::MarkObservation {
            instrument,
            value,
            maximum_age_ns: 1_000,
        },
    )
}
fn variation(
    sequence: u64,
    economic: i64,
    available: i64,
    fixing_sequence: u64,
    pending: bool,
) -> CarryEventV1 {
    product(
        sequence,
        economic,
        available,
        P::Variation {
            account: A,
            instrument: I,
            fixing: eid(fixing_sequence),
            pending,
        },
    )
}
fn payment(sequence: u64, time: i64, settlement_sequence: u64, count: i64) -> CarryEventV1 {
    product(
        sequence,
        time,
        time,
        P::Payment {
            settlement: eid(settlement_sequence),
            count,
        },
    )
}
fn session(
    definitions: Vec<FinancialInstrumentV1>,
    state: FinancialStateV1,
    operations: Vec<FinancialOperationV1>,
    marks: &[f64],
    events: Vec<CarryEventV1>,
    retention: FinancialRetentionV1,
) -> CarrySessionV1 {
    let currencies = ["0.01", "0.000000000001"]
        .into_iter()
        .map(|step| NativeCurrencySpecV1 {
            quantum: quantum(step),
            rounding: RoundingMode::HalfEven,
            principal_limit: 0,
        })
        .collect();
    CarrySessionV1::new(
        FinancialReplayRequestV1 {
            version: 1,
            plan: Arc::new(FinancialPlanV1 {
                accounts: vec![A],
                currencies,
                instruments: definitions,
                maximum_operations: 64,
            }),
            opening: state,
            operations,
            admission: FinancialAdmissionV1::ModelProposal,
            retention,
            valuation: FinancialValuationFrameV1 {
                as_of: 0,
                reporting_currency: QUOTE,
                fx_to_reporting: vec![Some(price(1.0)), Some(price(100.0))],
                instrument_marks: marks.iter().map(|v| Some(price(*v))).collect(),
                collateral_haircuts: vec![1.0; 2],
                locked_collateral_eligible: vec![false; 2],
                profile_revision: 1,
            },
        },
        CarryBundleV1 {
            version: CARRY_SCHEMA_V1,
            events,
            maximum_events: 128,
            max_events_per_timestamp: 32,
            max_microstep: 8,
        },
    )
    .unwrap()
}
fn linear(events: Vec<CarryEventV1>, operations: Vec<FinancialOperationV1>) -> CarrySessionV1 {
    session(
        vec![definition(FinancialProductV1::Linear, QUOTE, "1")],
        opening(1_000 * Q, 0),
        operations,
        &[100.0],
        events,
        FinancialRetentionV1::Audit,
    )
}
fn balance(s: &CarrySessionV1, currency: CurrencyId) -> NativeBalanceV1 {
    s.account().state().balances[&(A, currency)]
}
fn position(s: &CarrySessionV1, instrument: InstrumentId) -> FinancialPositionV1 {
    s.account()
        .state()
        .positions
        .get(&(A, instrument))
        .copied()
        .unwrap_or_default()
}
fn near(actual: f64, expected: f64, tolerance: f64) {
    assert!(
        (actual - expected).abs() <= tolerance,
        "expected {expected}, got {actual}, tolerance {tolerance}"
    );
}
fn nav(s: &CarrySessionV1, expected: f64) {
    near(s.valuation().unwrap().nav.unwrap(), expected, 1e-10);
}
fn define_future() -> CarryEventV1 {
    product(
        1,
        0,
        0,
        P::Define(profile(ProductKindV1::LinearFuture, QUOTE)),
    )
}

#[test]
fn linear_cash_and_pending_four_six_payments_preserve_nav_and_trade_basis() {
    for pending in [false, true] {
        let mut events = vec![
            define_future(),
            mark(2, 10, I, 110.0),
            fixing(3, 10, 10, "110", false),
            variation(4, 10, 10, 3, pending),
        ];
        if pending {
            events.extend([payment(5, 11, 4, 4 * Q), payment(6, 12, 4, 6 * Q)]);
        }
        events.push(mark(7, 15, I, 105.0));
        let mut s = linear(events, vec![fill(1, 1, I, 1, "100")]);
        s.advance_through(9).unwrap();
        nav(&s, 1_000.0);
        s.advance_through(10).unwrap();
        nav(&s, 1_010.0);
        assert_eq!(
            balance(&s, QUOTE).available,
            if pending { 1_000 * Q } else { 1_010 * Q }
        );
        assert_eq!(
            balance(&s, QUOTE).receivable,
            if pending { 10 * Q } else { 0 }
        );
        assert_eq!(position(&s, I).lots, 1);
        assert_eq!(position(&s, I).average_entry, 110.0);
        assert_eq!(position(&s, I).realized_native_count, 10 * Q);
        assert_eq!(s.carry_state().products.trade_basis[&(A, I)], 100.0);
        let row = s
            .report
            .product_trace
            .iter()
            .find(|r| r.event_id == eid(4))
            .unwrap();
        assert_eq!(
            (row.amount, row.quantity_before, row.quantity_after),
            (10 * Q, 1, 1)
        );
        assert_eq!((row.trade_basis, row.settlement_basis), (100.0, 110.0));
        if pending {
            s.advance_through(11).unwrap();
            nav(&s, 1_010.0);
            assert_eq!(
                (balance(&s, QUOTE).available, balance(&s, QUOTE).receivable),
                (1_004 * Q, 6 * Q)
            );
            assert_eq!(s.carry_state().products.claims[&eid(4)].remaining, 6 * Q);
            s.advance_through(12).unwrap();
            assert_eq!(
                (balance(&s, QUOTE).available, balance(&s, QUOTE).receivable),
                (1_010 * Q, 0)
            );
        }
        s.advance_through(15).unwrap();
        nav(&s, 1_005.0);
        assert_eq!(s.carry_state().products.claims[&eid(4)].remaining, 0);
        assert_eq!(s.account().operation_count(), if pending { 4 } else { 2 });
    }
}

#[test]
fn inverse_settlement_discloses_one_over_eleven_quantum_wallet_and_delta_residual() {
    let events = vec![
        product(
            1,
            0,
            0,
            P::Define(profile(ProductKindV1::InverseFuture, BASE)),
        ),
        mark(2, 10, I, 110.0),
        event(
            3,
            10,
            C::FxObservation {
                asset: BASE,
                value: 110.0,
                maximum_age_ns: 1_000,
            },
        ),
        fixing(4, 10, 10, "110", false),
        variation(5, 10, 10, 4, false),
    ];
    let mut s = session(
        vec![definition(FinancialProductV1::Inverse, BASE, "100")],
        opening(0, U),
        vec![fill(1, 1, I, -1, "100")],
        &[100.0],
        events,
        FinancialRetentionV1::Audit,
    );
    s.advance_through(9).unwrap();
    nav(&s, 100.0);
    s.advance_through(10).unwrap();
    assert_eq!(balance(&s, BASE).available, 909_090_909_091);
    assert_eq!(position(&s, I).realized_native_count, -90_909_090_909);
    assert_eq!(position(&s, I).average_entry, 110.0);
    assert_eq!(s.carry_state().products.trade_basis[&(A, I)], 100.0);
    // Half-even settlement leaves +1/(11*1e12) BASE versus ideal 10/11.
    let residual = 1.0 / (11.0 * U as f64);
    near(
        s.valuation().unwrap().nav.unwrap(),
        100.0 + 110.0 * residual,
        5e-13,
    );
    let risk_frame = FinancialValuationFrameV1 {
        as_of: 10,
        reporting_currency: QUOTE,
        fx_to_reporting: vec![Some(price(1.0)), Some(price(110.0))],
        instrument_marks: vec![Some(price(110.0))],
        collateral_haircuts: vec![1.0; 2],
        locked_collateral_eligible: vec![false; 2],
        profile_revision: 1,
    };
    let output = evaluate_product_risk_v1(
        s.account(),
        &risk_frame,
        &ProductRiskRequestV1 {
            factors: vec![ProductFactorV1 {
                factor_id: 1,
                unit: 0,
                available_at: 10,
                economic_at: 10,
                maximum_age_ns: 10,
                smooth: true,
                fx_d1: vec![Some(0.0), Some(1.0)],
                fx_d2: vec![Some(0.0); 2],
                mark_d1: vec![Some(1.0)],
                mark_d2: vec![Some(0.0)],
            }],
            scenarios: vec![],
        },
    )
    .unwrap();
    assert!(output.factors[0].delta.unwrap() > 0.0);
    near(output.factors[0].delta.unwrap(), residual, 3e-16);
    near(output.factors[0].gamma.unwrap(), 0.0, 1e-14);
}

#[test]
fn european_call_put_premium_futures_and_coin_payoffs_have_strict_long_short_zero_counts() {
    // entry, interim mark, ITM payoff and fixing are independent literal rows.
    for (
        kind,
        native,
        currency,
        entry,
        interim,
        fixing_value,
        entry_count,
        interim_count,
        payoff_count,
    ) in [
        (
            ProductKindV1::PremiumCall,
            FinancialProductV1::Premium,
            QUOTE,
            "4",
            6.0,
            "120",
            4 * Q,
            6 * Q,
            20 * Q,
        ),
        (
            ProductKindV1::PremiumPut,
            FinancialProductV1::Premium,
            QUOTE,
            "4",
            6.0,
            "80",
            4 * Q,
            6 * Q,
            20 * Q,
        ),
        (
            ProductKindV1::FuturesCall,
            FinancialProductV1::Linear,
            QUOTE,
            "4",
            6.0,
            "120",
            4 * Q,
            6 * Q,
            20 * Q,
        ),
        (
            ProductKindV1::FuturesPut,
            FinancialProductV1::Linear,
            QUOTE,
            "4",
            6.0,
            "80",
            4 * Q,
            6 * Q,
            20 * Q,
        ),
        (
            ProductKindV1::InverseCall,
            FinancialProductV1::Premium,
            BASE,
            "0.05",
            0.1,
            "125",
            U / 20,
            U / 10,
            U / 5,
        ),
        (
            ProductKindV1::InversePut,
            FinancialProductV1::Premium,
            BASE,
            "0.05",
            0.1,
            "80",
            U / 20,
            U / 10,
            U / 4,
        ),
        (
            ProductKindV1::InverseFuturesCall,
            FinancialProductV1::Linear,
            BASE,
            "0.05",
            0.1,
            "125",
            U / 20,
            U / 10,
            U / 5,
        ),
        (
            ProductKindV1::InverseFuturesPut,
            FinancialProductV1::Linear,
            BASE,
            "0.05",
            0.1,
            "80",
            U / 20,
            U / 10,
            U / 4,
        ),
    ] {
        for sign in [-1i64, 0, 1] {
            for zero_payoff in [false, true] {
                let premium = native == FinancialProductV1::Premium;
                let wallet = if currency == QUOTE { 1_000 * Q } else { U };
                let payoff = if zero_payoff { 0 } else { payoff_count };
                let settlement = sign * (payoff - if premium { 0 } else { interim_count });
                let mut events = vec![
                    product(1, 0, 0, P::Define(profile(kind, currency))),
                    mark(2, 10, I, interim),
                ];
                if !premium {
                    events.push(fixing(
                        3,
                        10,
                        10,
                        if currency == QUOTE { "6" } else { "0.1" },
                        false,
                    ));
                    events.push(variation(4, 10, 10, 3, false));
                }
                events.extend([
                    fixing(
                        5,
                        20,
                        21,
                        if zero_payoff { "100" } else { fixing_value },
                        true,
                    ),
                    product(
                        6,
                        20,
                        21,
                        P::Expiry {
                            account: A,
                            instrument: I,
                            fixing: eid(5),
                            pending: true,
                        },
                    ),
                ]);
                if settlement != 0 {
                    events.push(payment(7, 25, 6, settlement.abs()));
                }
                let operations = if sign == 0 {
                    vec![]
                } else {
                    vec![fill(1, 1, I, sign, entry)]
                };
                let initial = if currency == QUOTE {
                    opening(wallet, 0)
                } else {
                    opening(0, wallet)
                };
                let mut s = session(
                    vec![definition(native, currency, "1")],
                    initial,
                    operations,
                    &[entry.parse().unwrap()],
                    events,
                    FinancialRetentionV1::Audit,
                );
                s.advance_through(10).unwrap();
                let interim_cash = wallet
                    + if premium {
                        -sign * entry_count
                    } else {
                        sign * (interim_count - entry_count)
                    };
                assert_eq!(balance(&s, currency).available, interim_cash);
                assert_eq!(position(&s, I).lots, sign);
                if sign != 0 {
                    assert_eq!(
                        s.carry_state().products.trade_basis[&(A, I)],
                        entry.parse::<f64>().unwrap()
                    );
                    assert_eq!(
                        position(&s, I).average_entry,
                        if premium {
                            entry.parse().unwrap()
                        } else {
                            interim
                        }
                    );
                }
                s.advance_through(21).unwrap();
                let claim = &s.carry_state().products.claims[&eid(6)];
                assert_eq!(
                    (claim.amount, claim.remaining, claim.earliest_payment),
                    (settlement, settlement, 25)
                );
                assert_eq!(position(&s, I).lots, 0);
                assert_eq!(position(&s, I).average_entry, 0.0);
                assert_eq!(balance(&s, currency).receivable, settlement.max(0));
                assert_eq!(balance(&s, currency).payable, (-settlement).max(0));
                let pnl = sign * (payoff - entry_count);
                assert_eq!(position(&s, I).realized_native_count, pnl);
                s.advance_through(25).unwrap();
                assert_eq!(balance(&s, currency).available, wallet + pnl);
                assert_eq!(
                    (
                        balance(&s, currency).receivable,
                        balance(&s, currency).payable
                    ),
                    (0, 0)
                );
                assert_eq!(s.carry_state().products.claims[&eid(6)].remaining, 0);
            }
        }
    }
}

fn option_tape(
    fixing_value: &str,
    retention: FinancialRetentionV1,
    duplicate: bool,
) -> CarrySessionV1 {
    let mut events = vec![
        product(
            1,
            0,
            0,
            P::Define(profile(ProductKindV1::PremiumCall, QUOTE)),
        ),
        mark(2, 10, I, 8.0),
        mark(3, 10, HEDGE, 110.0),
        fixing(4, 20, 21, fixing_value, true),
        product(
            5,
            20,
            21,
            P::Expiry {
                account: A,
                instrument: I,
                fixing: eid(4),
                pending: true,
            },
        ),
        payment(6, 25, 5, 20 * Q),
        mark(7, 30, HEDGE, 120.0),
    ];
    if duplicate {
        events.push(events[3].clone());
    }
    session(
        vec![
            definition(FinancialProductV1::Premium, QUOTE, "1"),
            definition(FinancialProductV1::Linear, QUOTE, "1"),
        ],
        opening(1_000 * Q, 0),
        vec![fill(1, 1, I, 1, "5"), fill(2, 2, HEDGE, -1, "100")],
        &[5.0, 100.0],
        events,
        retention,
    )
}

#[test]
fn official_fixing_known_at_twenty_one_never_uses_last_mark_or_closes_hedge() {
    let mut s = option_tape("120", FinancialRetentionV1::Audit, false);
    s.advance_through(19).unwrap();
    nav(&s, 993.0);
    s.advance_through(20).unwrap();
    assert_eq!(s.valuation().unwrap().nav, None);
    assert!(s.carry_state().products.fixings.is_empty());
    assert!(s.carry_state().products.claims.is_empty());
    assert_eq!(position(&s, I).lots, 1);
    assert_eq!(balance(&s, QUOTE).available, 995 * Q);
    s.advance_through(21).unwrap();
    nav(&s, 1_005.0);
    assert_eq!(position(&s, I).lots, 0);
    assert_eq!(position(&s, HEDGE).lots, -1);
    assert_eq!(position(&s, HEDGE).average_entry, 100.0);
    assert_eq!(
        (balance(&s, QUOTE).available, balance(&s, QUOTE).receivable),
        (995 * Q, 20 * Q)
    );
    s.advance_through(24).unwrap();
    assert_eq!(balance(&s, QUOTE).available, 995 * Q);
    s.advance_through(25).unwrap();
    nav(&s, 1_005.0);
    assert_eq!(balance(&s, QUOTE).available, 1_015 * Q);
    s.advance_through(30).unwrap();
    nav(&s, 995.0);
    assert_eq!(position(&s, HEDGE).lots, -1);
}

#[test]
fn future_fixing_mutation_prefix_duplicates_retention_and_pending_checkpoint_are_equal() {
    let mut observed = option_tape("120", FinancialRetentionV1::Audit, false);
    let mut mutated = option_tape("140", FinancialRetentionV1::Audit, false);
    for cutoff in [19, 20] {
        observed.advance_through(cutoff).unwrap();
        mutated.advance_through(cutoff).unwrap();
        assert_eq!(observed.account().state(), mutated.account().state());
        assert_eq!(observed.carry_state(), mutated.carry_state());
        assert_eq!(observed.valuation().unwrap(), mutated.valuation().unwrap());
    }
    observed.advance_through(21).unwrap();
    mutated.advance_through(21).unwrap();
    assert_eq!(
        observed.carry_state().products.claims[&eid(5)].remaining,
        20 * Q
    );
    assert_eq!(
        mutated.carry_state().products.claims[&eid(5)].remaining,
        40 * Q
    );
    nav(&observed, 1_005.0);
    nav(&mutated, 1_025.0);
    let mut restored = observed.checkpoint().unwrap();
    observed.advance_through(30).unwrap();
    restored.advance_through(30).unwrap();
    assert_eq!(observed.account().state(), restored.account().state());
    assert_eq!(observed.carry_state(), restored.carry_state());
    assert_eq!(observed.finish_report(), restored.finish_report());
    for retention in [
        FinancialRetentionV1::Score,
        FinancialRetentionV1::Compact,
        FinancialRetentionV1::Audit,
    ] {
        let mut s = option_tape("120", retention, true);
        s.advance_through(21).unwrap();
        assert_eq!(
            s.finish_report().product_state.claims[&eid(5)].remaining,
            20 * Q
        );
        s.advance_through(30).unwrap();
        assert_eq!(s.account().state(), observed.account().state());
        assert_eq!(s.carry_state(), observed.carry_state());
        assert_eq!(s.valuation().unwrap(), observed.valuation().unwrap());
        let report = s.finish_report();
        assert_eq!((report.visited, report.duplicates), (7, 1));
        if retention == FinancialRetentionV1::Score {
            assert!(report.trace.is_empty());
            assert!(report.product_trace.is_empty());
        }
        if retention != FinancialRetentionV1::Audit {
            assert!(s.account().postings().is_empty());
        }
    }
}

#[test]
fn halt_rejects_supplied_fills_while_actual_funding_and_marks_continue() {
    let events = vec![
        define_future(),
        product(
            2,
            5,
            5,
            P::Halt {
                instrument: I,
                halted: true,
            },
        ),
        event(
            3,
            6,
            C::FundingEntitlement {
                account: A,
                instrument: I,
                requested_lots: 9,
                reference: dec("100"),
            },
        ),
        event(
            4,
            7,
            C::FundingPayment {
                entitlement: eid(3),
                rate: dec("0.01"),
            },
        ),
        mark(5, 8, I, 110.0),
    ];
    let mut s = linear(
        events,
        vec![fill(1, 1, I, 1, "100"), fill(2, 9, I, 1, "110")],
    );
    s.advance_through(8).unwrap();
    nav(&s, 1_009.0);
    assert_eq!(balance(&s, QUOTE).available, 999 * Q);
    assert_eq!(s.carry_state().funding_payments[&eid(4)].amount, -Q);
    assert_eq!(s.carry_state().entitlements[&eid(3)].lots, 1);
    let before = s.account().state().clone();
    assert_eq!(
        s.advance_through(9),
        Err(FinancialErrorV1::InvalidInput(
            "product is not tradable at this frontier"
        ))
    );
    assert_eq!(s.account().state(), &before);
}

#[test]
fn adjustments_append_only_after_full_payment_and_keep_original_amount() {
    let base = vec![
        define_future(),
        mark(2, 10, I, 110.0),
        fixing(3, 10, 10, "110", false),
        variation(4, 10, 10, 3, true),
    ];
    let mut unpaid_events = base.clone();
    let mut unpaid = product(
        5,
        11,
        11,
        P::Adjustment {
            settlement: eid(4),
            count: -2 * Q,
        },
    );
    unpaid.revision = 1;
    unpaid_events.push(unpaid);
    let mut rejected = linear(unpaid_events, vec![fill(1, 1, I, 1, "100")]);
    rejected.advance_through(10).unwrap();
    let before = rejected.account().state().clone();
    assert_eq!(
        rejected.advance_through(11),
        Err(FinancialErrorV1::UnsupportedCorrection)
    );
    assert_eq!(rejected.account().state(), &before);
    let mut events = base;
    events.extend([payment(5, 11, 4, 4 * Q), payment(6, 12, 4, 6 * Q)]);
    let mut debit = product(
        7,
        13,
        13,
        P::Adjustment {
            settlement: eid(4),
            count: -2 * Q,
        },
    );
    debit.revision = 1;
    let mut credit = product(
        8,
        14,
        14,
        P::Adjustment {
            settlement: eid(4),
            count: Q,
        },
    );
    credit.revision = 2;
    events.extend([debit, credit]);
    let mut s = linear(events, vec![fill(1, 1, I, 1, "100")]);
    s.advance_through(12).unwrap();
    let prefix = s.account().postings().to_vec();
    s.advance_through(13).unwrap();
    nav(&s, 1_008.0);
    s.advance_through(14).unwrap();
    nav(&s, 1_009.0);
    assert!(s.account().postings().starts_with(&prefix));
    let claim = &s.carry_state().products.claims[&eid(4)];
    assert_eq!(
        (claim.amount, claim.remaining, claim.revision),
        (10 * Q, 0, 2)
    );
    assert_eq!(position(&s, I).realized_native_count, 10 * Q);
}

#[test]
fn missing_fixing_unknown_profile_and_changed_economic_definition_fail_without_posting() {
    let mut missing = linear(
        vec![
            define_future(),
            mark(2, 9, I, 110.0),
            variation(3, 10, 10, 99, true),
        ],
        vec![fill(1, 1, I, 1, "100")],
    );
    missing.advance_through(9).unwrap();
    nav(&missing, 1_010.0);
    let before = missing.account().state().clone();
    assert_eq!(
        missing.advance_through(10),
        Err(FinancialErrorV1::InvalidInput("missing official fixing"))
    );
    assert_eq!(missing.account().state(), &before);
    let mut unknown = linear(vec![variation(1, 10, 10, 99, true)], vec![]);
    assert_eq!(
        unknown.advance_through(10),
        Err(FinancialErrorV1::InvalidInput(
            "settlement before product definition"
        ))
    );
    let mut later = product(
        1,
        2,
        2,
        P::Define(profile(ProductKindV1::LinearFuture, QUOTE)),
    );
    later.revision = 1;
    let mut premature_fill = linear(vec![later], vec![fill(1, 1, I, 1, "100")]);
    assert_eq!(
        premature_fill.advance_through(1),
        Err(FinancialErrorV1::InvalidInput(
            "fill before known product definition"
        ))
    );
    let p = profile(ProductKindV1::PremiumCall, QUOTE);
    let mut changed = p.clone();
    changed.strike = dec("101");
    let mut revision = product(2, 5, 5, P::Define(changed));
    revision.revision = 1;
    let mut s = session(
        vec![definition(FinancialProductV1::Premium, QUOTE, "1")],
        opening(1_000 * Q, 0),
        vec![fill(1, 1, I, 1, "5")],
        &[5.0],
        vec![product(1, 0, 0, P::Define(p.clone())), revision],
        FinancialRetentionV1::Audit,
    );
    s.advance_through(4).unwrap();
    let before = s.account().state().clone();
    assert_eq!(
        s.advance_through(5),
        Err(FinancialErrorV1::InvalidInput(
            "economic definition change needs qualified transformation"
        ))
    );
    assert_eq!(s.account().state(), &before);
    assert_eq!(s.carry_state().products.profiles[&I], p);
}

#[test]
fn generic_receivable_and_payable_payments_cannot_steal_product_claims() {
    for sign in [1i64, -1] {
        let mut state = opening(1_000 * Q, 0);
        if sign > 0 {
            state.balances.get_mut(&(A, QUOTE)).unwrap().receivable = 3 * Q;
        } else {
            state.balances.get_mut(&(A, QUOTE)).unwrap().payable = 3 * Q;
        }
        let kind = |count| {
            if sign > 0 {
                F::SettleReceivable {
                    account: A,
                    amount: ResourceAmountV1 {
                        currency: QUOTE,
                        count,
                    },
                }
            } else {
                F::SettlePayable {
                    account: A,
                    amount: ResourceAmountV1 {
                        currency: QUOTE,
                        count,
                    },
                }
            }
        };
        let events = vec![
            define_future(),
            mark(2, 10, I, 110.0),
            fixing(3, 10, 10, "110", false),
            variation(4, 10, 10, 3, true),
        ];
        let mut s = session(
            vec![definition(FinancialProductV1::Linear, QUOTE, "1")],
            state,
            vec![
                fill(1, 1, I, sign, "100"),
                operation(2, 11, kind(3 * Q)),
                operation(3, 12, kind(Q)),
            ],
            &[100.0],
            events,
            FinancialRetentionV1::Audit,
        );
        s.advance_through(11).unwrap();
        assert_eq!(balance(&s, QUOTE).available, 1_000 * Q + sign * 3 * Q);
        assert_eq!(
            s.carry_state().products.claims[&eid(4)].remaining,
            sign * 10 * Q
        );
        let before = s.account().state().clone();
        let expected = if sign > 0 {
            "lifecycle claim requires its payment event"
        } else {
            "product payable requires its settlement payment"
        };
        assert_eq!(
            s.advance_through(12),
            Err(FinancialErrorV1::InvalidInput(expected))
        );
        assert_eq!(s.account().state(), &before);
    }
}

#[test]
fn delayed_variation_keeps_mark_role_and_requires_unchanged_position_vintage() {
    let events = vec![
        define_future(),
        mark(2, 11, I, 120.0),
        fixing(3, 10, 12, "110", false),
        variation(4, 10, 12, 3, true),
    ];
    let mut unchanged = linear(events.clone(), vec![fill(1, 1, I, 1, "100")]);
    unchanged.advance_through(11).unwrap();
    nav(&unchanged, 1_020.0);
    unchanged.advance_through(12).unwrap();
    nav(&unchanged, 1_020.0);
    assert_eq!(position(&unchanged, I).average_entry, 110.0);
    assert_eq!(balance(&unchanged, QUOTE).receivable, 10 * Q);
    assert_eq!(balance(&unchanged, QUOTE).available, 1_000 * Q);
    // The valuation mark remains 120, never the official settlement reference 110.
    near(
        unchanged.valuation().unwrap().positions[0]
            .economic_value_native
            .unwrap(),
        10.0,
        1e-12,
    );
    for changed_at in [10, 11] {
        let mut s = linear(
            events.clone(),
            vec![fill(1, 1, I, 1, "100"), fill(2, changed_at, I, 1, "120")],
        );
        s.advance_through(11).unwrap();
        assert_eq!(
            (position(&s, I).lots, position(&s, I).average_entry),
            (2, 110.0)
        );
        let before = s.account().state().clone();
        // Same-economic-time fills do not prove the old boundary position.
        assert_eq!(
            s.advance_through(12),
            Err(FinancialErrorV1::InvalidInput(
                "late settlement requires unchanged qualified position vintage"
            )),
            "changed_at={changed_at}"
        );
        assert_eq!(s.account().state(), &before);
        assert!(s.carry_state().products.claims.is_empty());
    }
}

#[path = "product_fill_revision/mod.rs"]
mod fill_revision;

#[path = "pending_claim_revision/mod.rs"]
mod pending_claim_revision;

#[path = "modeled_settlement_reprice/mod.rs"]
mod modeled_settlement_reprice;
