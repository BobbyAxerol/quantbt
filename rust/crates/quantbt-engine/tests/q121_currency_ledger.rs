//! Bounded public-API controls with independent native-count and value witnesses.
//! Execution belongs to the parent's serial Q121-04 resource plan.

use std::collections::BTreeMap;
use std::sync::Arc;

use quantbt_domain::ids::{AccountId, CurrencyId, InstrumentId};
use quantbt_domain::quantity_contract::{
    DecimalQuantumV1, ExactDecimalV1, PriceDomain, RoundingMode,
};
use quantbt_engine::account::native_currency::*;

const A: AccountId = AccountId(7);
const B: AccountId = AccountId(11);
const QUOTE: CurrencyId = CurrencyId(0);
const BASE: CurrencyId = CurrencyId(1);
const TOKEN: CurrencyId = CurrencyId(2);
const LINEAR: InstrumentId = InstrumentId(0);

fn decimal(value: &str) -> ExactDecimalV1 {
    value.parse().unwrap()
}

fn quantum(value: &str) -> DecimalQuantumV1 {
    DecimalQuantumV1::new(decimal(value)).unwrap()
}

fn plan() -> SharedFinancialPlanV1 {
    Arc::new(FinancialPlanV1 {
        accounts: vec![A, B],
        currencies: vec![
            NativeCurrencySpecV1 {
                quantum: quantum("0.01"),
                rounding: RoundingMode::HalfEven,
                principal_limit: 100_000,
            },
            NativeCurrencySpecV1 {
                quantum: quantum("0.001"),
                rounding: RoundingMode::HalfEven,
                principal_limit: 10_000,
            },
            NativeCurrencySpecV1 {
                quantum: quantum("0.01"),
                rounding: RoundingMode::HalfEven,
                principal_limit: 0,
            },
        ],
        instruments: vec![
            FinancialInstrumentV1 {
                settlement: QUOTE,
                quantity_quantum: quantum("1"),
                multiplier: decimal("1"),
                product: FinancialProductV1::Linear,
                price_domain: PriceDomain::Positive,
            },
            FinancialInstrumentV1 {
                settlement: QUOTE,
                quantity_quantum: quantum("1"),
                multiplier: decimal("1"),
                product: FinancialProductV1::Premium,
                price_domain: PriceDomain::Nonnegative,
            },
        ],
        maximum_operations: 128,
    })
}

fn opening(a_quote: i64, b_quote: i64) -> FinancialStateV1 {
    let mut balances = BTreeMap::new();
    for account in [A, B] {
        for currency in [QUOTE, BASE, TOKEN] {
            balances.insert((account, currency), NativeBalanceV1::default());
        }
    }
    balances.get_mut(&(A, QUOTE)).unwrap().available = a_quote;
    balances.get_mut(&(B, QUOTE)).unwrap().available = b_quote;
    FinancialStateV1 {
        balances,
        positions: BTreeMap::new(),
        reservations: BTreeMap::new(),
        transfer_claims: BTreeMap::new(),
    }
}

fn account(a_quote: i64) -> FinancialAccountV1 {
    FinancialAccountV1::new(plan(), opening(a_quote, 0), FinancialRetentionV1::Audit).unwrap()
}

fn amount(currency: CurrencyId, count: i64) -> ResourceAmountV1 {
    ResourceAmountV1 { currency, count }
}

fn operation(id: u64, kind: FinancialOperationKindV1) -> FinancialOperationV1 {
    let time = i64::try_from(id).unwrap();
    FinancialOperationV1 {
        operation_id: id,
        source_event_id: 10_000 + id,
        causation_id: None,
        correlation_id: 99,
        economic_at: time,
        available_at: time,
        definition_revision: 1,
        revision: 0,
        kind,
        fees: vec![],
        reservation: None,
    }
}

fn spot(id: u64, base_count: i64, price: &str) -> FinancialOperationV1 {
    operation(
        id,
        FinancialOperationKindV1::SpotFill {
            account: A,
            base: BASE,
            quote: QUOTE,
            base_count,
            price: decimal(price),
        },
    )
}

fn position(id: u64, instrument: InstrumentId, lots: i64, price: &str) -> FinancialOperationV1 {
    operation(
        id,
        FinancialOperationKindV1::PositionFill {
            account: A,
            instrument,
            lots,
            price: decimal(price),
        },
    )
}

fn reserve(id: u64, reservation_id: u64, resources: Vec<ResourceAmountV1>) -> FinancialOperationV1 {
    operation(
        id,
        FinancialOperationKindV1::Reserve(FinancialReservationV1 {
            id: reservation_id,
            account: A,
            parent_id: reservation_id + 10,
            package_id: 900,
            remaining: resources,
        }),
    )
}

fn fee(currency: CurrencyId, count: i64, source_id: u64) -> FinancialFeeV1 {
    FinancialFeeV1 {
        currency,
        count,
        source_id,
    }
}

fn apply(account: &mut FinancialAccountV1, operation: FinancialOperationV1) -> FinancialCommitV1 {
    account
        .apply(
            &[operation],
            FinancialAdmissionV1::ModelProposal,
            FinancialFaultV1::None,
        )
        .unwrap()
}

fn balance(
    account: &FinancialAccountV1,
    physical: AccountId,
    currency: CurrencyId,
) -> NativeBalanceV1 {
    account.state().balances[&(physical, currency)]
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

fn frame() -> FinancialValuationFrameV1 {
    FinancialValuationFrameV1 {
        as_of: 100,
        reporting_currency: QUOTE,
        fx_to_reporting: vec![Some(price(1.0)), Some(price(100.0)), Some(price(2.0))],
        instrument_marks: vec![Some(price(100.0)), Some(price(5.0))],
        collateral_haircuts: vec![1.0; 3],
        locked_collateral_eligible: vec![false; 3],
        profile_revision: 1,
    }
}

fn near(actual: f64, expected: f64) {
    assert!(
        (actual - expected).abs() <= 1e-9 + 1e-12 * expected.abs(),
        "expected {expected}, got {actual}"
    );
}

fn nav(account: &FinancialAccountV1, expected: f64) {
    near(
        account.full_valuation(&frame()).unwrap().nav.unwrap(),
        expected,
    );
}

fn cached(
    account: &FinancialAccountV1,
    frame: &FinancialValuationFrameV1,
    cache: &mut FinancialValuationCacheV1,
    expected_nav: f64,
    expected_collateral: f64,
) -> FinancialValuationV1 {
    let actual = account.value(frame, cache).unwrap();
    assert_eq!(actual, account.full_valuation(frame).unwrap());
    near(actual.nav.unwrap(), expected_nav);
    near(
        actual.collateral_adjusted_value.unwrap(),
        expected_collateral,
    );
    actual
}

#[test]
fn borrow_accrue_pay_capitalize_and_repay_have_exact_intermediate_counts() {
    let mut ledger = account(10_000);
    let borrow = operation(
        1,
        FinancialOperationKindV1::Borrow {
            account: A,
            amount: amount(QUOTE, 10_000),
        },
    );
    apply(&mut ledger, borrow);
    assert_eq!(
        balance(&ledger, A, QUOTE).fields(),
        [20_000, 0, 0, 10_000, 0, 0, 0]
    );
    nav(&ledger, 100.0);

    apply(
        &mut ledger,
        operation(
            2,
            FinancialOperationKindV1::AccrueInterest {
                account: A,
                amount: amount(QUOTE, 500),
            },
        ),
    );
    assert_eq!(balance(&ledger, A, QUOTE).interest, 500);
    nav(&ledger, 95.0);
    apply(
        &mut ledger,
        operation(
            3,
            FinancialOperationKindV1::PayInterest {
                account: A,
                amount: amount(QUOTE, 200),
            },
        ),
    );
    assert_eq!(
        balance(&ledger, A, QUOTE).fields(),
        [19_800, 0, 0, 10_000, 300, 0, 0]
    );
    nav(&ledger, 95.0);
    apply(
        &mut ledger,
        operation(
            4,
            FinancialOperationKindV1::CapitalizeInterest {
                account: A,
                amount: amount(QUOTE, 300),
            },
        ),
    );
    assert_eq!(
        balance(&ledger, A, QUOTE).fields(),
        [19_800, 0, 0, 10_300, 0, 0, 0]
    );
    nav(&ledger, 95.0);
    let repay = operation(
        5,
        FinancialOperationKindV1::Repay {
            account: A,
            amount: amount(QUOTE, 3_000),
        },
    );
    apply(&mut ledger, repay.clone());
    assert_eq!(
        balance(&ledger, A, QUOTE).fields(),
        [16_800, 0, 0, 7_300, 0, 0, 0]
    );
    nav(&ledger, 95.0);

    let postings = ledger.postings().to_vec();
    let duplicate = apply(&mut ledger, repay);
    assert_eq!(duplicate.applied_operations, 0);
    assert_eq!(ledger.postings(), postings);
    assert_eq!(balance(&ledger, A, QUOTE).available, 16_800);
    let borrow_postings: Vec<_> = postings
        .iter()
        .filter(|p| p.operation_id == 1)
        .map(|p| (p.bucket, p.before_count, p.after_count))
        .collect();
    assert_eq!(
        borrow_postings,
        vec![
            (BalanceBucketV1::Available, 10_000, 20_000),
            (BalanceBucketV1::Principal, 0, 10_000),
        ]
    );
}

#[test]
fn disabled_or_exhausted_credit_and_over_repayment_have_no_postings() {
    let mut ledger = account(10_000);
    let original = ledger.state().clone();
    for (id, kind, error) in [
        (
            1,
            FinancialOperationKindV1::Borrow {
                account: A,
                amount: amount(TOKEN, 1),
            },
            FinancialErrorV1::BorrowCapacity,
        ),
        (
            2,
            FinancialOperationKindV1::Borrow {
                account: A,
                amount: amount(QUOTE, 100_001),
            },
            FinancialErrorV1::BorrowCapacity,
        ),
        (
            3,
            FinancialOperationKindV1::Repay {
                account: A,
                amount: amount(QUOTE, 1),
            },
            FinancialErrorV1::InsufficientLiability,
        ),
        (
            4,
            FinancialOperationKindV1::PayInterest {
                account: A,
                amount: amount(QUOTE, 1),
            },
            FinancialErrorV1::InsufficientLiability,
        ),
    ] {
        assert_eq!(
            ledger.apply(
                &[operation(id, kind)],
                FinancialAdmissionV1::ModelProposal,
                FinancialFaultV1::None
            ),
            Err(error)
        );
        assert_eq!(ledger.state(), &original);
        assert!(ledger.postings().is_empty());
        assert_eq!(ledger.last_committed_operation(), None);
        nav(&ledger, 100.0);
    }
}

#[test]
fn marked_claims_pay_without_second_income_and_locked_assets_stay_unspendable() {
    let mut ledger = account(10_000);
    apply(
        &mut ledger,
        operation(
            1,
            FinancialOperationKindV1::AccrueReceivable {
                account: A,
                amount: amount(QUOTE, 500),
            },
        ),
    );
    nav(&ledger, 105.0);
    let before = ledger.state().clone();
    let withdrawal = operation(
        2,
        FinancialOperationKindV1::Capital {
            from: Some(A),
            to: None,
            amount: amount(QUOTE, 10_001),
        },
    );
    assert_eq!(
        ledger.apply(
            &[withdrawal],
            FinancialAdmissionV1::ModelProposal,
            FinancialFaultV1::None
        ),
        Err(FinancialErrorV1::InsufficientSpendable)
    );
    assert_eq!(ledger.state(), &before);

    apply(
        &mut ledger,
        operation(
            3,
            FinancialOperationKindV1::Lock {
                account: A,
                amount: amount(QUOTE, 10_000),
            },
        ),
    );
    assert_eq!(
        balance(&ledger, A, QUOTE).fields(),
        [0, 0, 10_000, 0, 0, 500, 0]
    );
    nav(&ledger, 105.0);
    apply(
        &mut ledger,
        operation(
            4,
            FinancialOperationKindV1::SettleReceivable {
                account: A,
                amount: amount(QUOTE, 200),
            },
        ),
    );
    assert_eq!(
        balance(&ledger, A, QUOTE).fields(),
        [200, 0, 10_000, 0, 0, 300, 0]
    );
    nav(&ledger, 105.0);
    apply(
        &mut ledger,
        operation(
            5,
            FinancialOperationKindV1::SettleReceivable {
                account: A,
                amount: amount(QUOTE, 300),
            },
        ),
    );
    apply(
        &mut ledger,
        operation(
            6,
            FinancialOperationKindV1::AccruePayable {
                account: A,
                amount: amount(QUOTE, 400),
            },
        ),
    );
    nav(&ledger, 101.0);
    apply(
        &mut ledger,
        operation(
            7,
            FinancialOperationKindV1::SettlePayable {
                account: A,
                amount: amount(QUOTE, 150),
            },
        ),
    );
    apply(
        &mut ledger,
        operation(
            8,
            FinancialOperationKindV1::Unlock {
                account: A,
                amount: amount(QUOTE, 1_000),
            },
        ),
    );
    assert_eq!(
        balance(&ledger, A, QUOTE).fields(),
        [1_350, 0, 9_000, 0, 0, 0, 250]
    );
    nav(&ledger, 101.0);
}

#[test]
fn native_fx_haircut_claim_interest_and_reservation_changes_match_full_values() {
    let mut initial = opening(10_000, 2_000);
    initial.balances.insert(
        (A, BASE),
        NativeBalanceV1 {
            available: 2_000,
            locked: 1_000,
            principal: 500,
            interest: 100,
            receivable: 200,
            payable: 100,
            ..NativeBalanceV1::default()
        },
    );
    let mut ledger = FinancialAccountV1::new(plan(), initial, FinancialRetentionV1::Audit).unwrap();
    let mut prices = frame();
    prices.collateral_haircuts[1] = 0.8;
    let mut cache = FinancialValuationCacheV1::default();
    let first = cached(&ledger, &prices, &mut cache, 370.0, 210.0);
    near(first.accounts[&A].unwrap(), 350.0);
    near(first.accounts[&B].unwrap(), 20.0);
    let recomputations = cache.recomputations;
    cached(&ledger, &prices, &mut cache, 370.0, 210.0);
    assert_eq!(cache.recomputations, recomputations);
    assert!(cache.cache_hits > 0);

    prices.fx_to_reporting[1] = Some(FinancialPriceV1 {
        value: 110.0,
        revision: 2,
        ..price(100.0)
    });
    cached(&ledger, &prices, &mut cache, 395.0, 219.0);
    prices.collateral_haircuts[1] = 0.5;
    prices.profile_revision = 2;
    cached(&ledger, &prices, &mut cache, 395.0, 153.0);
    prices.locked_collateral_eligible[1] = true;
    prices.profile_revision = 3;
    cached(&ledger, &prices, &mut cache, 395.0, 208.0);
    apply(
        &mut ledger,
        operation(
            1,
            FinancialOperationKindV1::AccrueInterest {
                account: A,
                amount: amount(BASE, 100),
            },
        ),
    );
    cached(&ledger, &prices, &mut cache, 384.0, 197.0);
    apply(
        &mut ledger,
        operation(
            2,
            FinancialOperationKindV1::AccrueReceivable {
                account: A,
                amount: amount(BASE, 100),
            },
        ),
    );
    cached(&ledger, &prices, &mut cache, 395.0, 197.0);
    apply(
        &mut ledger,
        operation(
            3,
            FinancialOperationKindV1::Lock {
                account: A,
                amount: amount(BASE, 500),
            },
        ),
    );
    cached(&ledger, &prices, &mut cache, 395.0, 197.0);
    prices.locked_collateral_eligible[1] = false;
    prices.profile_revision = 4;
    cached(&ledger, &prices, &mut cache, 395.0, 114.5);
    let before_reserve = cache.recomputations;
    apply(&mut ledger, reserve(4, 700, vec![amount(BASE, 500)]));
    let view = cached(&ledger, &prices, &mut cache, 395.0, 114.5);
    assert!(cache.recomputations > before_reserve);
    assert_eq!(
        balance(&ledger, A, BASE).fields(),
        [1_000, 500, 1_500, 500, 200, 300, 100]
    );
    let base = view
        .exposures
        .iter()
        .find(|e| e.account == A && e.currency == BASE)
        .unwrap();
    near(base.net_actual, 2.5);
    near(base.available, 1.0);
    near(base.reserved, 0.5);
    near(base.locked, 1.5);
}

#[test]
fn partial_quote_fee_budget_retains_only_required_remainder_and_shared_dust() {
    let mut ledger = account(10_000);
    apply(&mut ledger, reserve(1, 700, vec![amount(QUOTE, 10_000)]));
    let reserved = ledger.state().clone();
    assert_eq!(
        ledger.apply(
            &[reserve(2, 800, vec![amount(QUOTE, 1)])],
            FinancialAdmissionV1::ModelProposal,
            FinancialFaultV1::None
        ),
        Err(FinancialErrorV1::InsufficientSpendable)
    );
    assert_eq!(ledger.state(), &reserved);
    let mut partial = spot(3, 400, "100");
    partial.fees = vec![fee(QUOTE, 40, 30_003)];
    partial.reservation = Some(ReservationUseV1 {
        id: 700,
        required_remainder: vec![amount(QUOTE, 5_959)],
    });
    apply(&mut ledger, partial);
    assert_eq!(
        balance(&ledger, A, QUOTE).fields(),
        [1, 5_959, 0, 0, 0, 0, 0]
    );
    assert_eq!(balance(&ledger, A, BASE).available, 400);
    assert_eq!(
        ledger.state().reservations[&700].remaining,
        vec![amount(QUOTE, 5_959)]
    );
    nav(&ledger, 99.6);
    let before = ledger.state().clone();
    assert_eq!(
        ledger.apply(
            &[reserve(4, 800, vec![amount(QUOTE, 2)])],
            FinancialAdmissionV1::ModelProposal,
            FinancialFaultV1::None
        ),
        Err(FinancialErrorV1::InsufficientSpendable)
    );
    assert_eq!(ledger.state(), &before);
    apply(&mut ledger, reserve(5, 800, vec![amount(QUOTE, 1)]));
    let mut final_fill = spot(6, 590, "100");
    final_fill.fees = vec![fee(QUOTE, 59, 30_006)];
    final_fill.reservation = Some(ReservationUseV1 {
        id: 700,
        required_remainder: vec![],
    });
    apply(&mut ledger, final_fill);
    assert!(!ledger.state().reservations.contains_key(&700));
    assert_eq!(balance(&ledger, A, QUOTE).fields(), [0, 1, 0, 0, 0, 0, 0]);
    assert_eq!(balance(&ledger, A, BASE).available, 990);
    nav(&ledger, 99.01);
    apply(
        &mut ledger,
        operation(7, FinancialOperationKindV1::Release { id: 800 }),
    );
    assert_eq!(balance(&ledger, A, QUOTE).available, 1);
    assert!(ledger.state().reservations.is_empty());
    ledger.assert_reservations().unwrap();
    nav(&ledger, 99.01);
}

#[test]
fn acquired_base_quote_and_third_asset_fees_debit_only_the_actual_currency() {
    for (currency, fee_count, quote_after, base_after, token_after, expected_nav) in [
        (BASE, 2, 80_000, 1_998, 100, 1_001.8),
        (QUOTE, 100, 79_900, 2_000, 100, 1_001.0),
        (TOKEN, 50, 80_000, 2_000, 50, 1_001.0),
    ] {
        let mut initial = opening(100_000, 0);
        initial.balances.get_mut(&(A, TOKEN)).unwrap().available = 100;
        let mut ledger =
            FinancialAccountV1::new(plan(), initial, FinancialRetentionV1::Audit).unwrap();
        let mut resources = vec![amount(
            QUOTE,
            if currency == QUOTE { 20_100 } else { 20_000 },
        )];
        if currency == TOKEN {
            resources.push(amount(TOKEN, 50));
        }
        apply(&mut ledger, reserve(1, 700, resources));
        let mut fill = spot(2, 2_000, "100");
        fill.fees = vec![fee(currency, fee_count, 30_002)];
        fill.reservation = Some(ReservationUseV1 {
            id: 700,
            required_remainder: vec![],
        });
        apply(&mut ledger, fill);
        assert_eq!(balance(&ledger, A, QUOTE).available, quote_after);
        assert_eq!(balance(&ledger, A, BASE).available, base_after);
        assert_eq!(balance(&ledger, A, TOKEN).available, token_after);
        assert!(ledger.state().reservations.is_empty());
        assert!(ledger.discrepancies().is_empty());
        ledger.assert_reservations().unwrap();
        nav(&ledger, expected_nav);
    }
}

#[test]
fn missing_stale_and_future_prices_invalidate_cached_values_not_native_facts() {
    let mut initial = opening(10_000, 2_000);
    initial.balances.get_mut(&(B, BASE)).unwrap().available = 1_000;
    let mut ledger = FinancialAccountV1::new(plan(), initial, FinancialRetentionV1::Audit).unwrap();
    apply(&mut ledger, position(1, LINEAR, 1, "100"));
    let original = ledger.state().clone();
    let mut prices = frame();
    prices.instrument_marks[0] = Some(price(110.0));
    let mut cache = FinancialValuationCacheV1::default();
    cached(&ledger, &prices, &mut cache, 230.0, 230.0);

    for (fx, as_of, expected_issue) in [
        (None, 100, FinancialValuationIssueV1::MissingFx(BASE)),
        (
            Some(FinancialPriceV1 {
                maximum_age_ns: 99,
                ..price(100.0)
            }),
            100,
            FinancialValuationIssueV1::StaleFx(BASE),
        ),
        (
            Some(FinancialPriceV1 {
                maximum_age_ns: 100,
                ..price(100.0)
            }),
            101,
            FinancialValuationIssueV1::StaleFx(BASE),
        ),
        (
            Some(FinancialPriceV1 {
                available_at: 102,
                ..price(100.0)
            }),
            101,
            FinancialValuationIssueV1::UnavailableFx(BASE),
        ),
        (
            Some(FinancialPriceV1 {
                economic_at: 102,
                ..price(100.0)
            }),
            101,
            FinancialValuationIssueV1::UnavailableFx(BASE),
        ),
    ] {
        prices.fx_to_reporting[1] = fx;
        prices.as_of = as_of;
        let view = ledger.value(&prices, &mut cache).unwrap();
        assert_eq!(view, ledger.full_valuation(&prices).unwrap());
        assert_eq!(view.nav, None);
        assert_eq!(view.collateral_adjusted_value, None);
        assert_eq!(view.accounts[&B], None);
        near(view.accounts[&A].unwrap(), 110.0);
        assert!(view.issues.contains(&expected_issue));
        let base = view
            .exposures
            .iter()
            .find(|e| e.account == B && e.currency == BASE)
            .unwrap();
        near(base.net_actual, 1.0);
        assert_eq!(ledger.state(), &original);
    }

    prices = frame();
    prices.fx_to_reporting[1] = Some(FinancialPriceV1 {
        maximum_age_ns: 100,
        ..price(100.0)
    });
    prices.instrument_marks[0] = Some(price(110.0));
    cached(&ledger, &prices, &mut cache, 230.0, 230.0);
    for (mark, expected_issue) in [
        (None, FinancialValuationIssueV1::MissingMark(LINEAR)),
        (
            Some(FinancialPriceV1 {
                maximum_age_ns: 99,
                ..price(110.0)
            }),
            FinancialValuationIssueV1::StaleMark(LINEAR),
        ),
        (
            Some(FinancialPriceV1 {
                available_at: 101,
                ..price(110.0)
            }),
            FinancialValuationIssueV1::UnavailableMark(LINEAR),
        ),
    ] {
        prices.instrument_marks[0] = mark;
        let view = ledger.value(&prices, &mut cache).unwrap();
        assert_eq!(view, ledger.full_valuation(&prices).unwrap());
        assert_eq!(view.accounts[&A], None);
        near(view.accounts[&B].unwrap(), 120.0);
        assert_eq!(view.nav, None);
        assert!(view.issues.contains(&expected_issue));
        near(view.positions[0].quantity, 1.0);
        assert_eq!(view.positions[0].economic_value_native, None);
    }
    prices.instrument_marks[0] = Some(price(120.0));
    cached(&ledger, &prices, &mut cache, 240.0, 240.0);
    assert_eq!(ledger.state(), &original);
}

#[test]
fn physical_accounts_cannot_spend_aggregate_cash_and_transfer_fee_is_not_capital() {
    let mut ledger = account(10_000);
    let original = ledger.state().clone();
    let unfunded = operation(
        1,
        FinancialOperationKindV1::Capital {
            from: Some(B),
            to: None,
            amount: amount(QUOTE, 1),
        },
    );
    assert_eq!(
        ledger.apply(
            &[unfunded],
            FinancialAdmissionV1::ModelProposal,
            FinancialFaultV1::None
        ),
        Err(FinancialErrorV1::InsufficientSpendable)
    );
    assert_eq!(ledger.state(), &original);
    let mut transfer = operation(
        2,
        FinancialOperationKindV1::Capital {
            from: Some(A),
            to: Some(B),
            amount: amount(QUOTE, 3_000),
        },
    );
    transfer.fees = vec![fee(QUOTE, 100, 30_002)];
    apply(&mut ledger, transfer);
    assert_eq!(balance(&ledger, A, QUOTE).available, 6_900);
    assert_eq!(balance(&ledger, B, QUOTE).available, 3_000);
    nav(&ledger, 99.0);
    assert_eq!(
        ledger.flows(),
        &[CapitalFlowV1 {
            operation_id: 2,
            economic_at: 2,
            from: Some(A),
            to: Some(B),
            amount: amount(QUOTE, 3_000),
        }]
    );
    let values = ledger.full_valuation(&frame()).unwrap();
    near(values.accounts[&A].unwrap(), 69.0);
    near(values.accounts[&B].unwrap(), 30.0);
}

fn financial_packet() -> Vec<FinancialOperationV1> {
    let mut buy = spot(3, 2_000, "100");
    buy.fees = vec![fee(BASE, 2, 30_003)];
    let mut hedge = position(4, LINEAR, -2, "100");
    hedge.fees = vec![fee(QUOTE, 25, 30_004)];
    vec![
        operation(
            1,
            FinancialOperationKindV1::Borrow {
                account: A,
                amount: amount(QUOTE, 5_000),
            },
        ),
        operation(
            2,
            FinancialOperationKindV1::AccrueInterest {
                account: A,
                amount: amount(QUOTE, 100),
            },
        ),
        buy,
        hedge,
        operation(
            5,
            FinancialOperationKindV1::AccrueReceivable {
                account: A,
                amount: amount(QUOTE, 500),
            },
        ),
        operation(
            6,
            FinancialOperationKindV1::SettleReceivable {
                account: A,
                amount: amount(QUOTE, 500),
            },
        ),
        operation(
            7,
            FinancialOperationKindV1::Repay {
                account: A,
                amount: amount(QUOTE, 1_000),
            },
        ),
        operation(
            8,
            FinancialOperationKindV1::Capital {
                from: Some(A),
                to: Some(B),
                amount: amount(QUOTE, 1_000),
            },
        ),
    ]
}

#[test]
fn admissible_recorded_facts_and_proposals_match_at_each_financial_boundary() {
    let mut proposed = account(100_000);
    let mut recorded = account(100_000);
    let expected = [
        1_000.0, 999.0, 998.8, 998.55, 1_003.55, 1_003.55, 1_003.55, 1_003.55,
    ];
    for (op, expected_nav) in financial_packet().into_iter().zip(expected) {
        apply(&mut proposed, op.clone());
        recorded
            .apply(
                &[op],
                FinancialAdmissionV1::RecordedFact,
                FinancialFaultV1::None,
            )
            .unwrap();
        assert_eq!(proposed.state(), recorded.state());
        assert_eq!(proposed.postings(), recorded.postings());
        assert_eq!(proposed.position_postings(), recorded.position_postings());
        assert_eq!(proposed.flows(), recorded.flows());
        assert!(recorded.discrepancies().is_empty());
        nav(&proposed, expected_nav);
        nav(&recorded, expected_nav);
    }
    assert_eq!(
        balance(&recorded, A, QUOTE).fields(),
        [83_475, 0, 0, 4_000, 100, 0, 0]
    );
    assert_eq!(balance(&recorded, B, QUOTE).available, 1_000);
    assert_eq!(balance(&recorded, A, BASE).available, 1_998);
    let mut prices = frame();
    prices.fx_to_reporting[1] = Some(price(110.0));
    prices.instrument_marks[0] = Some(price(110.0));
    let values = recorded.full_valuation(&prices).unwrap();
    near(values.nav.unwrap(), 1_003.53);
    near(values.accounts[&A].unwrap(), 993.53);
    near(values.accounts[&B].unwrap(), 10.0);
}

#[test]
fn recorded_reservation_overrun_preserves_fill_and_deficit_not_fictitious_debt() {
    let mut proposed = account(10_000);
    let mut recorded = account(10_000);
    for ledger in [&mut proposed, &mut recorded] {
        apply(ledger, reserve(1, 700, vec![amount(QUOTE, 10_000)]));
    }
    let mut fill = spot(2, 2_000, "100");
    fill.fees = vec![fee(BASE, 2, 30_002)];
    fill.reservation = Some(ReservationUseV1 {
        id: 700,
        required_remainder: vec![],
    });
    let before = proposed.state().clone();
    assert_eq!(
        proposed.apply(
            &[fill.clone()],
            FinancialAdmissionV1::ModelProposal,
            FinancialFaultV1::None
        ),
        Err(FinancialErrorV1::InvalidReservation)
    );
    assert_eq!(proposed.state(), &before);
    nav(&proposed, 100.0);
    recorded
        .apply(
            &[fill.clone()],
            FinancialAdmissionV1::RecordedFact,
            FinancialFaultV1::None,
        )
        .unwrap();
    assert_eq!(
        balance(&recorded, A, QUOTE).fields(),
        [-10_000, 0, 0, 0, 0, 0, 0]
    );
    assert_eq!(balance(&recorded, A, BASE).available, 1_998);
    assert!(recorded.state().reservations.is_empty());
    assert!(
        recorded
            .discrepancies()
            .contains(&FinancialDiscrepancyV1::ReservationOverrun(700))
    );
    assert!(
        recorded
            .discrepancies()
            .contains(&FinancialDiscrepancyV1::CurrencyShortfall((A, QUOTE)))
    );
    nav(&recorded, 99.8);
    let state = recorded.state().clone();
    let postings = recorded.postings().to_vec();
    recorded
        .apply(
            &[fill],
            FinancialAdmissionV1::RecordedFact,
            FinancialFaultV1::None,
        )
        .unwrap();
    assert_eq!(recorded.state(), &state);
    assert_eq!(recorded.postings(), postings);
    let borrow = operation(
        3,
        FinancialOperationKindV1::Borrow {
            account: A,
            amount: amount(QUOTE, 100_001),
        },
    );
    recorded
        .apply(
            &[borrow],
            FinancialAdmissionV1::RecordedFact,
            FinancialFaultV1::None,
        )
        .unwrap();
    assert_eq!(
        balance(&recorded, A, QUOTE).fields(),
        [90_001, 0, 0, 100_001, 0, 0, 0]
    );
    assert!(
        recorded
            .discrepancies()
            .contains(&FinancialDiscrepancyV1::BorrowLimit((A, QUOTE)))
    );
    nav(&recorded, 99.8);
}

fn correction(
    id: u64,
    original: &FinancialOperationV1,
    revision: u32,
    kind: FinancialOperationKindV1,
) -> FinancialOperationV1 {
    let mut replacement = original.clone();
    replacement.kind = kind;
    replacement.revision = revision;
    replacement.available_at = i64::try_from(id).unwrap();
    operation(
        id,
        FinancialOperationKindV1::Correction {
            target: original.operation_id,
            replacement: Box::new(replacement),
        },
    )
}

#[test]
fn correction_revalues_later_reversal_basis_and_keeps_independent_interest() {
    let mut ledger = account(100_000);
    let original = position(1, LINEAR, 2, "100");
    apply(&mut ledger, original.clone());
    let mut reversal = position(2, LINEAR, -3, "110");
    reversal.causation_id = Some(1);
    apply(&mut ledger, reversal);
    // This amount is an independent supplied source fact, not modeled entitlement.
    apply(
        &mut ledger,
        operation(
            3,
            FinancialOperationKindV1::AccrueInterest {
                account: A,
                amount: amount(QUOTE, 100),
            },
        ),
    );
    let mut prices = frame();
    prices.instrument_marks[0] = Some(price(120.0));
    near(
        ledger.full_valuation(&prices).unwrap().nav.unwrap(),
        1_009.0,
    );
    assert_eq!(balance(&ledger, A, QUOTE).available, 102_000);
    assert_eq!(ledger.state().positions[&(A, LINEAR)].lots, -1);
    let original_postings = ledger.postings().to_vec();
    let original_positions = ledger.position_postings().to_vec();
    let mut cache = FinancialValuationCacheV1::default();
    cached(&ledger, &prices, &mut cache, 1_009.0, 1_009.0);

    let corrected_kind = FinancialOperationKindV1::PositionFill {
        account: A,
        instrument: LINEAR,
        lots: 1,
        price: decimal("100"),
    };
    let revise = correction(4, &original, 1, corrected_kind);
    apply(&mut ledger, revise.clone());
    assert_eq!(
        balance(&ledger, A, QUOTE).fields(),
        [101_000, 0, 0, 0, 100, 0, 0]
    );
    let restated = ledger.state().positions[&(A, LINEAR)];
    assert_eq!(restated.lots, -2);
    near(restated.average_entry, 110.0);
    assert_eq!(restated.realized_native_count, 1_000);
    cached(&ledger, &prices, &mut cache, 989.0, 989.0);
    assert!(ledger.postings().starts_with(&original_postings));
    assert!(ledger.position_postings().starts_with(&original_positions));
    let compensation: Vec<_> = ledger
        .postings()
        .iter()
        .filter(|p| p.operation_id == 4)
        .map(|p| (p.bucket, p.before_count, p.after_count))
        .collect();
    assert_eq!(
        compensation,
        vec![(BalanceBucketV1::Available, 102_000, 101_000)]
    );
    let before_duplicate = ledger.state().clone();
    let postings = ledger.postings().to_vec();
    apply(&mut ledger, revise);
    assert_eq!(ledger.state(), &before_duplicate);
    assert_eq!(ledger.postings(), postings);

    let second_kind = FinancialOperationKindV1::PositionFill {
        account: A,
        instrument: LINEAR,
        lots: 3,
        price: decimal("100"),
    };
    apply(&mut ledger, correction(5, &original, 2, second_kind));
    assert_eq!(
        balance(&ledger, A, QUOTE).fields(),
        [103_000, 0, 0, 0, 100, 0, 0]
    );
    let closed = ledger.state().positions[&(A, LINEAR)];
    assert_eq!(closed.lots, 0);
    near(closed.average_entry, 0.0);
    assert_eq!(closed.realized_native_count, 3_000);
    cached(&ledger, &prices, &mut cache, 1_029.0, 1_029.0);
}

#[test]
fn correcting_spot_already_sold_preserves_later_sale_and_explicit_native_deficit() {
    let mut ledger = account(100_000);
    let original = spot(1, 2_000, "100");
    apply(&mut ledger, original.clone());
    let mut sale = spot(2, -2_000, "110");
    sale.causation_id = Some(1);
    apply(&mut ledger, sale);
    assert_eq!(balance(&ledger, A, QUOTE).available, 102_000);
    assert_eq!(balance(&ledger, A, BASE).available, 0);
    let original_postings = ledger.postings().to_vec();
    let revised = FinancialOperationKindV1::SpotFill {
        account: A,
        base: BASE,
        quote: QUOTE,
        base_count: 1_000,
        price: decimal("100"),
    };
    apply(&mut ledger, correction(3, &original, 1, revised));
    assert_eq!(balance(&ledger, A, QUOTE).available, 112_000);
    assert_eq!(
        balance(&ledger, A, BASE).fields(),
        [-1_000, 0, 0, 0, 0, 0, 0]
    );
    assert!(ledger.postings().starts_with(&original_postings));
    assert!(
        ledger
            .discrepancies()
            .contains(&FinancialDiscrepancyV1::CurrencyShortfall((A, BASE)))
    );
    let mut prices = frame();
    prices.fx_to_reporting[1] = Some(price(110.0));
    near(
        ledger.full_valuation(&prices).unwrap().nav.unwrap(),
        1_010.0,
    );
    prices.fx_to_reporting[1] = Some(price(120.0));
    near(
        ledger.full_valuation(&prices).unwrap().nav.unwrap(),
        1_000.0,
    );
}

fn replay_request(
    operations: Vec<FinancialOperationV1>,
    retention: FinancialRetentionV1,
) -> FinancialReplayRequestV1 {
    FinancialReplayRequestV1 {
        version: 1,
        plan: plan(),
        opening: opening(100_000, 0),
        operations,
        admission: FinancialAdmissionV1::RecordedFact,
        retention,
        valuation: frame(),
    }
}

#[test]
fn score_compact_and_audit_replay_keep_identical_financials_and_duplicate_watermarks() {
    let mut operations = financial_packet();
    operations.push(operations[2].clone());
    let mut audit_request = replay_request(operations.clone(), FinancialRetentionV1::Audit);
    audit_request.valuation.fx_to_reporting[1] = Some(price(110.0));
    audit_request.valuation.instrument_marks[0] = Some(price(110.0));
    let audit = run_financial_replay_v1(audit_request).unwrap();
    assert_eq!(audit.accepted_operations, 8);
    assert_eq!(audit.duplicate_operations, 1);
    assert_eq!(audit.account.last_committed_operation(), Some(8));
    assert!(!audit.account.postings().is_empty());
    assert!(!audit.account.position_postings().is_empty());
    near(audit.valuation.nav.unwrap(), 1_003.53);
    for retention in [FinancialRetentionV1::Score, FinancialRetentionV1::Compact] {
        let mut request = replay_request(operations.clone(), retention);
        request.valuation.fx_to_reporting[1] = Some(price(110.0));
        request.valuation.instrument_marks[0] = Some(price(110.0));
        let output = run_financial_replay_v1(request).unwrap();
        assert_eq!(output.account.state(), audit.account.state());
        assert_eq!(output.valuation, audit.valuation);
        assert_eq!(output.account.flows(), audit.account.flows());
        assert_eq!(
            output.account.discrepancies(),
            audit.account.discrepancies()
        );
        assert_eq!(
            output.account.posting_count(),
            audit.account.posting_count()
        );
        assert_eq!(output.account.last_committed_operation(), Some(8));
        assert_eq!(output.accepted_operations, 8);
        assert_eq!(output.duplicate_operations, 1);
        assert!(output.account.postings().is_empty());
        assert!(output.account.position_postings().is_empty());
        assert_eq!(
            balance(&output.account, A, QUOTE).fields(),
            [83_475, 0, 0, 4_000, 100, 0, 0]
        );
        assert_eq!(balance(&output.account, A, BASE).available, 1_998);
        near(output.valuation.nav.unwrap(), 1_003.53);
    }
}

#[test]
fn all_declared_precommit_faults_leave_no_reservation_fee_position_or_fill() {
    let mut fill = spot(2, 2_000, "100");
    fill.fees = vec![fee(QUOTE, 100, 30_002)];
    fill.reservation = Some(ReservationUseV1 {
        id: 700,
        required_remainder: vec![],
    });
    let batch = vec![
        reserve(1, 700, vec![amount(QUOTE, 20_100)]),
        fill,
        position(3, LINEAR, 1, "100"),
    ];
    for fault in [
        FinancialFaultV1::AfterValidate,
        FinancialFaultV1::AfterReserve,
        FinancialFaultV1::AfterRiskPreview,
        FinancialFaultV1::AfterPostings,
        FinancialFaultV1::BeforeCommit,
    ] {
        let mut ledger = account(100_000);
        let before = ledger.state().clone();
        assert_eq!(
            ledger.apply(&batch, FinancialAdmissionV1::ModelProposal, fault),
            Err(FinancialErrorV1::InjectedPrecommit),
            "{fault:?}"
        );
        assert_eq!(ledger.state(), &before, "{fault:?}");
        assert!(ledger.postings().is_empty());
        assert!(ledger.position_postings().is_empty());
        assert!(ledger.flows().is_empty());
        assert!(ledger.discrepancies().is_empty());
        assert_eq!(ledger.posting_count(), 0);
        assert_eq!(ledger.last_committed_operation(), None);
        assert!(!ledger.poisoned());
        nav(&ledger, 1_000.0);
        ledger
            .apply(
                &batch,
                FinancialAdmissionV1::ModelProposal,
                FinancialFaultV1::None,
            )
            .unwrap();
        assert_eq!(balance(&ledger, A, QUOTE).available, 79_900);
        assert_eq!(balance(&ledger, A, BASE).available, 2_000);
        assert_eq!(ledger.state().positions[&(A, LINEAR)].lots, 1);
        assert!(ledger.state().reservations.is_empty());
        ledger.assert_reservations().unwrap();
        nav(&ledger, 999.0);
    }
}

#[test]
fn last_operation_failure_discards_all_staged_debt_claim_position_and_flow_deltas() {
    let mut ledger = account(10_000);
    let mut charge = operation(5, FinancialOperationKindV1::Fee { account: A });
    charge.fees = vec![fee(QUOTE, 50, 30_005)];
    let mut bad_fill = spot(8, 2_000, "100");
    bad_fill.reservation = Some(ReservationUseV1 {
        id: 700,
        required_remainder: vec![],
    });
    let batch = vec![
        operation(
            1,
            FinancialOperationKindV1::Borrow {
                account: A,
                amount: amount(QUOTE, 5_000),
            },
        ),
        operation(
            2,
            FinancialOperationKindV1::AccrueInterest {
                account: A,
                amount: amount(QUOTE, 100),
            },
        ),
        operation(
            3,
            FinancialOperationKindV1::AccrueReceivable {
                account: A,
                amount: amount(QUOTE, 200),
            },
        ),
        position(4, LINEAR, 2, "100"),
        charge,
        operation(
            6,
            FinancialOperationKindV1::Capital {
                from: Some(A),
                to: Some(B),
                amount: amount(QUOTE, 1_000),
            },
        ),
        reserve(7, 700, vec![amount(QUOTE, 1_000)]),
        bad_fill,
    ];
    let before = ledger.state().clone();
    assert_eq!(
        ledger.apply(
            &batch,
            FinancialAdmissionV1::ModelProposal,
            FinancialFaultV1::None
        ),
        Err(FinancialErrorV1::InvalidReservation)
    );
    assert_eq!(ledger.state(), &before);
    assert!(ledger.postings().is_empty());
    assert!(ledger.position_postings().is_empty());
    assert!(ledger.flows().is_empty());
    assert_eq!(ledger.last_committed_operation(), None);
    nav(&ledger, 100.0);
    ledger
        .apply(
            &batch[..7],
            FinancialAdmissionV1::ModelProposal,
            FinancialFaultV1::None,
        )
        .unwrap();
    assert_eq!(
        balance(&ledger, A, QUOTE).fields(),
        [12_950, 1_000, 0, 5_000, 100, 200, 0]
    );
    assert_eq!(balance(&ledger, B, QUOTE).available, 1_000);
    assert_eq!(ledger.state().positions[&(A, LINEAR)].lots, 2);
    ledger.assert_reservations().unwrap();
    nav(&ledger, 100.5);
}

#[test]
fn postcommit_failures_preserve_exact_fill_watermark_and_poison_retry_in_each_retention() {
    let mut fill = spot(2, 2_000, "100");
    fill.fees = vec![fee(BASE, 2, 30_002)];
    let batch = vec![
        operation(
            1,
            FinancialOperationKindV1::Borrow {
                account: A,
                amount: amount(QUOTE, 10_000),
            },
        ),
        fill,
    ];
    for retention in [FinancialRetentionV1::Score, FinancialRetentionV1::Audit] {
        for fault in [
            FinancialFaultV1::AfterCommit,
            FinancialFaultV1::RequiredOutput,
        ] {
            let mut ledger =
                FinancialAccountV1::new(plan(), opening(10_000, 0), retention).unwrap();
            assert_eq!(
                ledger.apply(&batch, FinancialAdmissionV1::ModelProposal, fault),
                Err(FinancialErrorV1::CommittedOutputIncomplete)
            );
            assert_eq!(
                balance(&ledger, A, QUOTE).fields(),
                [0, 0, 0, 10_000, 0, 0, 0]
            );
            assert_eq!(balance(&ledger, A, BASE).available, 1_998);
            assert_eq!(ledger.last_committed_operation(), Some(2));
            assert!(ledger.poisoned());
            nav(&ledger, 99.8);
            let state = ledger.state().clone();
            let postings = ledger.postings().to_vec();
            let count = ledger.posting_count();
            assert_eq!(
                ledger.apply(
                    &batch,
                    FinancialAdmissionV1::ModelProposal,
                    FinancialFaultV1::None
                ),
                Err(FinancialErrorV1::Poisoned)
            );
            assert_eq!(ledger.state(), &state);
            assert_eq!(ledger.postings(), postings);
            assert_eq!(ledger.posting_count(), count);
            nav(&ledger, 99.8);
        }
    }
}

#[test]
fn speculative_or_divergent_suffixes_do_not_change_committed_prefix_or_other_owner() {
    let shared = plan();
    let mut left = FinancialAccountV1::new(
        Arc::clone(&shared),
        opening(100_000, 0),
        FinancialRetentionV1::Audit,
    )
    .unwrap();
    let mut right =
        FinancialAccountV1::new(shared, opening(100_000, 0), FinancialRetentionV1::Audit).unwrap();
    let prefix = vec![spot(1, 1_000, "100"), position(2, LINEAR, -1, "100")];
    for ledger in [&mut left, &mut right] {
        ledger
            .apply(
                &prefix,
                FinancialAdmissionV1::ModelProposal,
                FinancialFaultV1::None,
            )
            .unwrap();
    }
    let prefix_state = left.state().clone();
    let prefix_postings = left.postings().to_vec();
    let prefix_value = left.full_valuation(&frame()).unwrap();
    assert_eq!(right.state(), &prefix_state);
    assert_eq!(balance(&left, A, QUOTE).available, 90_000);
    assert_eq!(balance(&left, A, BASE).available, 1_000);
    near(prefix_value.nav.unwrap(), 1_000.0);
    let preview = left
        .preview_batch(
            &[position(3, LINEAR, 1, "120")],
            FinancialAdmissionV1::ModelProposal,
            FinancialFaultV1::None,
        )
        .unwrap();
    assert_eq!(left.state(), &prefix_state);
    assert_eq!(left.postings(), prefix_postings);
    let mut charge = operation(3, FinancialOperationKindV1::Fee { account: A });
    charge.fees = vec![fee(QUOTE, 500, 30_003)];
    apply(&mut right, charge);
    assert_eq!(left.state(), &prefix_state);
    left.commit(preview, FinancialFaultV1::None).unwrap();
    let mut prices = frame();
    prices.fx_to_reporting[1] = Some(price(120.0));
    prices.instrument_marks[0] = Some(price(120.0));
    near(left.full_valuation(&prices).unwrap().nav.unwrap(), 1_000.0);
    near(right.full_valuation(&prices).unwrap().nav.unwrap(), 995.0);
    assert_eq!(left.state().positions[&(A, LINEAR)].lots, 0);
    assert_eq!(right.state().positions[&(A, LINEAR)].lots, -1);
    assert!(left.postings().starts_with(&prefix_postings));
    assert!(right.postings().starts_with(&prefix_postings));
    near(prefix_value.nav.unwrap(), 1_000.0);
    assert_eq!(prefix_state.balances[&(A, QUOTE)].available, 90_000);
}

#[test]
fn stale_generation_foreign_owner_and_reset_aba_previews_cannot_commit() {
    let mut ledger = account(10_000);
    let mut foreign = account(10_000);
    let borrow = operation(
        1,
        FinancialOperationKindV1::Borrow {
            account: A,
            amount: amount(QUOTE, 1_000),
        },
    );
    let alien = ledger
        .preview_batch(
            std::slice::from_ref(&borrow),
            FinancialAdmissionV1::ModelProposal,
            FinancialFaultV1::None,
        )
        .unwrap();
    assert_eq!(
        foreign.commit(alien, FinancialFaultV1::None),
        Err(FinancialErrorV1::StalePreview)
    );
    nav(&foreign, 100.0);
    let old = ledger
        .preview_batch(
            std::slice::from_ref(&borrow),
            FinancialAdmissionV1::ModelProposal,
            FinancialFaultV1::None,
        )
        .unwrap();
    let mut charge = operation(2, FinancialOperationKindV1::Fee { account: A });
    charge.fees = vec![fee(QUOTE, 100, 30_002)];
    apply(&mut ledger, charge);
    let current = ledger.state().clone();
    assert_eq!(
        ledger.commit(old, FinancialFaultV1::None),
        Err(FinancialErrorV1::StalePreview)
    );
    assert_eq!(ledger.state(), &current);
    let mut cache = FinancialValuationCacheV1::default();
    cached(&ledger, &frame(), &mut cache, 99.0, 99.0);
    let before_reset = ledger
        .preview_batch(
            &[operation(
                3,
                FinancialOperationKindV1::Borrow {
                    account: A,
                    amount: amount(QUOTE, 1_000),
                },
            )],
            FinancialAdmissionV1::ModelProposal,
            FinancialFaultV1::None,
        )
        .unwrap();
    ledger.reset().unwrap();
    assert_eq!(
        ledger.commit(before_reset, FinancialFaultV1::None),
        Err(FinancialErrorV1::StalePreview)
    );
    cached(&ledger, &frame(), &mut cache, 100.0, 100.0);
    let generation_zero = ledger
        .preview_batch(
            std::slice::from_ref(&borrow),
            FinancialAdmissionV1::ModelProposal,
            FinancialFaultV1::None,
        )
        .unwrap();
    ledger.reset().unwrap();
    assert_eq!(
        ledger.commit(generation_zero, FinancialFaultV1::None),
        Err(FinancialErrorV1::StalePreview)
    );
    assert_eq!(ledger.state(), foreign.state());
    assert!(ledger.postings().is_empty());
    assert_eq!(ledger.last_committed_operation(), None);
    apply(&mut ledger, borrow.clone());
    apply(&mut foreign, borrow);
    let interest = operation(
        2,
        FinancialOperationKindV1::AccrueInterest {
            account: A,
            amount: amount(QUOTE, 100),
        },
    );
    apply(&mut ledger, interest.clone());
    apply(&mut foreign, interest);
    assert_eq!(ledger.state(), foreign.state());
    assert_eq!(ledger.postings(), foreign.postings());
    assert_eq!(
        balance(&ledger, A, QUOTE).fields(),
        [11_000, 0, 0, 1_000, 100, 0, 0]
    );
    cached(&ledger, &frame(), &mut cache, 99.0, 99.0);
    cached(&foreign, &frame(), &mut cache, 99.0, 99.0);
}

#[test]
fn replay_failures_return_exact_committed_prefix_and_identify_uncommitted_operation() {
    let prefix = operation(
        1,
        FinancialOperationKindV1::Borrow {
            account: A,
            amount: amount(QUOTE, 5_000),
        },
    );
    let mut conflicting = prefix.clone();
    conflicting.kind = FinancialOperationKindV1::Borrow {
        account: A,
        amount: amount(QUOTE, 6_000),
    };
    let mut future = spot(3, 1_000, "100");
    future.economic_at = 101;
    future.available_at = 101;
    for (bad, admission, expected_error, expected_id) in [
        (
            spot(2, 20_000, "100"),
            FinancialAdmissionV1::ModelProposal,
            FinancialErrorV1::InsufficientSpendable,
            2,
        ),
        (
            future,
            FinancialAdmissionV1::RecordedFact,
            FinancialErrorV1::InvalidInput("replay beyond requested frontier"),
            3,
        ),
        (
            conflicting,
            FinancialAdmissionV1::RecordedFact,
            FinancialErrorV1::DuplicateConflict,
            1,
        ),
    ] {
        let mut request = replay_request(vec![prefix.clone(), bad], FinancialRetentionV1::Audit);
        request.admission = admission;
        let failure = run_financial_replay_v1(request).unwrap_err();
        assert_eq!(failure.error, expected_error);
        assert_eq!(failure.failed_operation, Some(expected_id));
        assert_eq!(failure.uncertain_operation, None);
        let ledger = failure
            .account
            .expect("operation failure must preserve its committed prefix");
        assert_eq!(ledger.last_committed_operation(), Some(1));
        assert!(!ledger.poisoned());
        assert_eq!(
            balance(&ledger, A, QUOTE).fields(),
            [105_000, 0, 0, 5_000, 0, 0, 0]
        );
        assert_eq!(balance(&ledger, A, BASE).available, 0);
        assert!(ledger.state().positions.is_empty());
        assert!(ledger.postings().iter().all(|p| p.operation_id == 1));
        nav(&ledger, 1_000.0);
    }
}

#[test]
fn valuation_failure_preserves_all_committed_facts_and_bad_protocol_has_no_account() {
    let mut request = replay_request(financial_packet(), FinancialRetentionV1::Audit);
    request.valuation.collateral_haircuts[0] = 1.1;
    let failure = run_financial_replay_v1(request).unwrap_err();
    assert_eq!(
        failure.error,
        FinancialErrorV1::InvalidInput("valuation dimensions/profile")
    );
    assert_eq!(failure.failed_operation, None);
    assert_eq!(failure.uncertain_operation, None);
    let ledger = failure
        .account
        .expect("valuation failure must preserve committed facts");
    assert_eq!(ledger.last_committed_operation(), Some(8));
    assert_eq!(
        balance(&ledger, A, QUOTE).fields(),
        [83_475, 0, 0, 4_000, 100, 0, 0]
    );
    assert_eq!(balance(&ledger, A, BASE).available, 1_998);
    nav(&ledger, 1_003.55);
    let mut request = replay_request(vec![], FinancialRetentionV1::Audit);
    request.version = 2;
    let failure = run_financial_replay_v1(request).unwrap_err();
    assert_eq!(
        failure.error,
        FinancialErrorV1::InvalidInput("financial replay version")
    );
    assert!(failure.account.is_none());
    assert_eq!(failure.failed_operation, None);
    assert_eq!(failure.uncertain_operation, None);
}
