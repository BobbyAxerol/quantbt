use quantbt_domain::{
    ids::{AccountId, CurrencyId},
    quantity_contract::{DecimalQuantumV1, RoundingMode},
};
use quantbt_engine::account::native_currency::*;
use std::{collections::BTreeMap, sync::Arc};

fn account() -> FinancialAccountV1 {
    account_with_wallet(100000, false)
}
fn account_with_wallet(cash: i64, linear: bool) -> FinancialAccountV1 {
    let currency = |step: &str| NativeCurrencySpecV1 {
        quantum: DecimalQuantumV1::new(step.parse().unwrap()).unwrap(),
        rounding: RoundingMode::HalfEven,
        principal_limit: 0,
    };
    FinancialAccountV1::new(
        Arc::new(FinancialPlanV1 {
            accounts: vec![AccountId(0)],
            currencies: vec![currency("0.01"), currency("0.001")],
            instruments: if linear {
                vec![FinancialInstrumentV1 {
                    settlement: CurrencyId(0),
                    quantity_quantum: DecimalQuantumV1::new("1".parse().unwrap()).unwrap(),
                    multiplier: "1".parse().unwrap(),
                    product: FinancialProductV1::Linear,
                    price_domain: quantbt_domain::quantity_contract::PriceDomain::Positive,
                }]
            } else {
                vec![]
            },
            maximum_operations: 100,
        }),
        FinancialStateV1 {
            balances: BTreeMap::from([(
                (AccountId(0), CurrencyId(0)),
                NativeBalanceV1 {
                    available: cash,
                    ..Default::default()
                },
            )]),
            positions: BTreeMap::new(),
            reservations: BTreeMap::new(),
            transfer_claims: BTreeMap::new(),
        },
        FinancialRetentionV1::Audit,
    )
    .unwrap()
}
fn op(id: u64, kind: FinancialOperationKindV1) -> FinancialOperationV1 {
    FinancialOperationV1 {
        operation_id: id,
        source_event_id: 100 + id,
        causation_id: None,
        correlation_id: 1,
        economic_at: id as i64,
        available_at: id as i64,
        definition_revision: 0,
        revision: 0,
        kind,
        fees: vec![],
        reservation: None,
    }
}
fn fill(id: u64, price: &str) -> FinancialOperationV1 {
    op(
        id,
        FinancialOperationKindV1::SpotFill {
            account: AccountId(0),
            base: CurrencyId(1),
            quote: CurrencyId(0),
            base_count: 1000,
            price: price.parse().unwrap(),
        },
    )
}
fn reserve() -> FinancialOperationV1 {
    op(
        1,
        FinancialOperationKindV1::Reserve(FinancialReservationV1 {
            id: 7,
            account: AccountId(0),
            parent_id: 3,
            package_id: 4,
            remaining: vec![ResourceAmountV1 {
                currency: CurrencyId(0),
                count: 20000,
            }],
        }),
    )
}
fn reserved_fill(id: u64, remaining: i64) -> FinancialOperationV1 {
    let mut row = fill(id, "100");
    row.reservation = Some(ReservationUseV1 {
        id: 7,
        required_remainder: if remaining == 0 {
            vec![]
        } else {
            vec![ResourceAmountV1 {
                currency: CurrencyId(0),
                count: remaining,
            }]
        },
    });
    row
}
fn apply(account: &mut FinancialAccountV1, row: FinancialOperationV1) {
    account
        .apply(
            &[row],
            FinancialAdmissionV1::RecordedFact,
            FinancialFaultV1::None,
        )
        .unwrap();
}
fn corrected(
    id: u64,
    original: &FinancialOperationV1,
    price: &str,
    revision: u32,
    void: bool,
) -> FinancialOperationV1 {
    let mut replacement = original.clone();
    replacement.revision = revision;
    replacement.available_at = id as i64;
    replacement.kind = FinancialOperationKindV1::SpotFill {
        account: AccountId(0),
        base: CurrencyId(1),
        quote: CurrencyId(0),
        base_count: if void { 0 } else { 1000 },
        price: price.parse().unwrap(),
    };
    op(
        id,
        FinancialOperationKindV1::Correction {
            target: original.operation_id,
            replacement: Box::new(replacement),
        },
    )
}

#[test]
fn a_new_revision_requires_explicit_correction_not_another_fill() {
    let mut ledger = account();
    let first = fill(1, "100");
    apply(&mut ledger, first.clone());
    let before = ledger.state().clone();
    let mut second = first;
    second.operation_id = 2;
    second.available_at = 2;
    second.revision = 1;
    assert_eq!(
        ledger.apply(
            &[second],
            FinancialAdmissionV1::RecordedFact,
            FinancialFaultV1::None
        ),
        Err(FinancialErrorV1::DuplicateConflict)
    );
    assert_eq!(&before, ledger.state());
}
#[test]
fn a_correction_cannot_erase_later_fills_after_the_budget_is_exhausted() {
    let mut ledger = account();
    apply(&mut ledger, reserve());
    let first = reserved_fill(2, 10000);
    apply(&mut ledger, first.clone());
    apply(&mut ledger, reserved_fill(3, 0));
    apply(&mut ledger, corrected(4, &first, "200", 1, false));
    assert_eq!(
        ledger.state().balances[&(AccountId(0), CurrencyId(0))].fields(),
        [70000, 0, 0, 0, 0, 0, 0]
    );
    assert_eq!(
        ledger.state().balances[&(AccountId(0), CurrencyId(1))].available,
        2000
    );
    assert!(ledger.state().reservations.is_empty());
    assert!(!ledger.discrepancies().is_empty());
    ledger.assert_reservations().unwrap();
}
#[test]
fn later_facts_caused_by_a_prior_correction_survive_the_next_restatement() {
    let mut ledger = account();
    let first = fill(1, "100");
    apply(&mut ledger, first.clone());
    apply(&mut ledger, corrected(2, &first, "120", 1, false));
    let mut later = fill(3, "100");
    later.causation_id = Some(2);
    apply(&mut ledger, later);
    apply(&mut ledger, corrected(4, &first, "130", 2, false));
    assert_eq!(
        ledger.state().balances[&(AccountId(0), CurrencyId(0))].available,
        77000
    );
    assert_eq!(
        ledger.state().balances[&(AccountId(0), CurrencyId(1))].available,
        2000
    );
}
#[test]
fn void_preserves_terminal_remainder_and_never_resurrects_reserved_cash() {
    let mut ledger = account();
    apply(&mut ledger, reserve());
    let first = reserved_fill(2, 0);
    apply(&mut ledger, first.clone());
    apply(&mut ledger, corrected(3, &first, "100", 1, true));
    assert_eq!(
        ledger.state().balances[&(AccountId(0), CurrencyId(0))].fields(),
        [100000, 0, 0, 0, 0, 0, 0]
    );
    assert_eq!(
        ledger
            .state()
            .balances
            .get(&(AccountId(0), CurrencyId(1)))
            .map_or(0, |v| v.available),
        0
    );
    assert!(ledger.state().reservations.is_empty());
    ledger.assert_reservations().unwrap();
}

#[test]
fn linear_zero_cash_fill_uses_reserved_fee_not_a_nonexistent_output_credit() {
    let mut ledger = account_with_wallet(2000, true);
    let mut budget = reserve();
    if let FinancialOperationKindV1::Reserve(ref mut r) = budget.kind {
        r.remaining[0].count = 2000;
    }
    apply(&mut ledger, budget);
    let mut fill = op(
        2,
        FinancialOperationKindV1::PositionFill {
            account: AccountId(0),
            instrument: quantbt_domain::ids::InstrumentId(0),
            lots: 1,
            price: "100".parse().unwrap(),
        },
    );
    fill.fees = vec![FinancialFeeV1 {
        currency: CurrencyId(0),
        count: 1000,
        source_id: 1000,
    }];
    fill.reservation = Some(ReservationUseV1 {
        id: 7,
        required_remainder: vec![ResourceAmountV1 {
            currency: CurrencyId(0),
            count: 1000,
        }],
    });
    ledger
        .apply(
            &[fill],
            FinancialAdmissionV1::ModelProposal,
            FinancialFaultV1::None,
        )
        .unwrap();
    assert_eq!(
        ledger.state().balances[&(AccountId(0), CurrencyId(0))].fields(),
        [0, 1000, 0, 0, 0, 0, 0]
    );
    assert!(ledger.discrepancies().is_empty());
}

#[test]
fn small_realized_credit_and_reserved_fee_budget_can_pay_one_fee_together() {
    let mut ledger = account_with_wallet(2000, true);
    let mut budget = reserve();
    if let FinancialOperationKindV1::Reserve(ref mut r) = budget.kind {
        r.remaining[0].count = 2000;
    }
    apply(&mut ledger, budget);
    let mut entry = op(
        2,
        FinancialOperationKindV1::PositionFill {
            account: AccountId(0),
            instrument: quantbt_domain::ids::InstrumentId(0),
            lots: 1,
            price: "100".parse().unwrap(),
        },
    );
    entry.reservation = Some(ReservationUseV1 {
        id: 7,
        required_remainder: vec![ResourceAmountV1 {
            currency: CurrencyId(0),
            count: 2000,
        }],
    });
    apply(&mut ledger, entry);
    let mut exit = op(
        3,
        FinancialOperationKindV1::PositionFill {
            account: AccountId(0),
            instrument: quantbt_domain::ids::InstrumentId(0),
            lots: -1,
            price: "101".parse().unwrap(),
        },
    );
    exit.fees = vec![FinancialFeeV1 {
        currency: CurrencyId(0),
        count: 1000,
        source_id: 1000,
    }];
    exit.reservation = Some(ReservationUseV1 {
        id: 7,
        required_remainder: vec![ResourceAmountV1 {
            currency: CurrencyId(0),
            count: 1000,
        }],
    });
    ledger
        .apply(
            &[exit],
            FinancialAdmissionV1::ModelProposal,
            FinancialFaultV1::None,
        )
        .unwrap();
    assert_eq!(
        ledger.state().balances[&(AccountId(0), CurrencyId(0))].fields(),
        [100, 1000, 0, 0, 0, 0, 0]
    );
    assert!(ledger.discrepancies().is_empty());
}

#[test]
fn bust_after_exhaustion_does_not_require_a_missing_fee_reservation() {
    let mut ledger = account();
    apply(&mut ledger, reserve());
    let a = reserved_fill(2, 10000);
    let b = reserved_fill(3, 0);
    apply(&mut ledger, a.clone());
    apply(&mut ledger, b.clone());
    apply(&mut ledger, corrected(4, &a, "200", 1, false));
    apply(&mut ledger, corrected(5, &b, "100", 1, true));
    assert_eq!(
        ledger.state().balances[&(AccountId(0), CurrencyId(0))].fields(),
        [80000, 0, 0, 0, 0, 0, 0]
    );
    assert_eq!(
        ledger.state().balances[&(AccountId(0), CurrencyId(1))].available,
        1000
    );
    ledger.assert_reservations().unwrap();
}

#[test]
fn historical_release_after_a_corrected_exhaustion_is_a_zero_refund() {
    let mut ledger = account();
    apply(&mut ledger, reserve());
    let first = reserved_fill(2, 10000);
    apply(&mut ledger, first.clone());
    apply(
        &mut ledger,
        op(3, FinancialOperationKindV1::Release { id: 7 }),
    );
    apply(&mut ledger, corrected(4, &first, "200", 1, false));
    assert_eq!(
        ledger.state().balances[&(AccountId(0), CurrencyId(0))].fields(),
        [80000, 0, 0, 0, 0, 0, 0]
    );
    assert!(ledger.state().reservations.is_empty());
    ledger.assert_reservations().unwrap();
}

#[test]
fn exact_product_rounds_only_once_even_below_the_ingress_decimal_scale() {
    let cent = DecimalQuantumV1::new("0.01".parse().unwrap()).unwrap();
    let factors = [
        "0.001".parse().unwrap(),
        "0.000000000000000001".parse().unwrap(),
    ];
    assert_eq!(
        cent.product_count(&factors, RoundingMode::HalfEven)
            .unwrap(),
        0
    );
    assert_eq!(
        cent.product_count(&factors, RoundingMode::Ceiling).unwrap(),
        1
    );
    let negative = [
        "-0.001".parse().unwrap(),
        "0.000000000000000001".parse().unwrap(),
    ];
    assert_eq!(
        cent.product_count(&negative, RoundingMode::Floor).unwrap(),
        -1
    );
    let tiny = ["0.000000000000000001".parse().unwrap(); 3];
    assert_eq!(
        cent.product_count(&tiny, RoundingMode::HalfEven).unwrap(),
        0
    );
    assert_eq!(cent.product_count(&tiny, RoundingMode::Ceiling).unwrap(), 1);
    assert!(cent.product_count(&tiny, RoundingMode::Exact).is_err());
    assert_eq!(
        cent.product_count(
            &["0.005".parse().unwrap(), "1".parse().unwrap()],
            RoundingMode::HalfEven
        )
        .unwrap(),
        0
    );
    assert_eq!(
        cent.product_count(
            &["0.015".parse().unwrap(), "1".parse().unwrap()],
            RoundingMode::HalfEven
        )
        .unwrap(),
        2
    );
}
