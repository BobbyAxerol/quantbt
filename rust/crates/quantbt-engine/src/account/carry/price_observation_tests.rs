//! Differential oracle: force the original cloned lifecycle path, with no
//! production switch and no second implementation of price economics.
#[path = "fx_invalidation_tests.rs"]
mod fx_invalidation_tests;
use super::*;
use crate::account::products::{ProductClaimV1, ProductKindV1, ProductProfileV1};
use quantbt_domain::{
    ids::InstrumentId,
    quantity_contract::{DecimalQuantumV1, PriceDomain, RoundingMode},
};
use std::sync::Arc;

const A: AccountId = AccountId(0);
const CASH: CurrencyId = CurrencyId(0);
const BASE: CurrencyId = CurrencyId(1);
const SHARE: CurrencyId = CurrencyId(2);
const I: InstrumentId = InstrumentId(0);
const RETENTIONS: [FinancialRetentionV1; 3] = [
    FinancialRetentionV1::Score,
    FinancialRetentionV1::Compact,
    FinancialRetentionV1::Audit,
];

fn price(value: f64) -> FinancialPriceV1 {
    FinancialPriceV1 {
        value,
        economic_at: 0,
        available_at: 0,
        revision: 0,
        maximum_age_ns: 1_000,
    }
}

fn session(retention: FinancialRetentionV1) -> CarrySessionV1 {
    session_with_carry(retention, Vec::new())
}

fn session_with_carry(
    retention: FinancialRetentionV1,
    events: Vec<CarryEventV1>,
) -> CarrySessionV1 {
    let quantum = DecimalQuantumV1::new("1".parse().unwrap()).unwrap();
    let currency = NativeCurrencySpecV1 {
        quantum,
        rounding: RoundingMode::HalfEven,
        principal_limit: 10_000,
    };
    let request = FinancialReplayRequestV1 {
        version: 1,
        plan: Arc::new(FinancialPlanV1 {
            accounts: vec![A],
            currencies: vec![currency; 3],
            instruments: vec![FinancialInstrumentV1 {
                settlement: CASH,
                quantity_quantum: quantum,
                multiplier: "1".parse().unwrap(),
                product: FinancialProductV1::Linear,
                price_domain: PriceDomain::Positive,
            }],
            maximum_operations: 1_024,
        }),
        opening: FinancialStateV1 {
            balances: BTreeMap::from([
                (
                    (A, CASH),
                    NativeBalanceV1 {
                        available: 10_000,
                        principal: 100,
                        interest: 5,
                        receivable: 9,
                        ..Default::default()
                    },
                ),
                (
                    (A, BASE),
                    NativeBalanceV1 {
                        available: 100,
                        receivable: 3,
                        ..Default::default()
                    },
                ),
                (
                    (A, SHARE),
                    NativeBalanceV1 {
                        available: 10,
                        locked: 4,
                        ..Default::default()
                    },
                ),
            ]),
            positions: BTreeMap::from([(
                (A, I),
                FinancialPositionV1 {
                    lots: 2,
                    average_entry: 100.0,
                    realized_native_count: 0,
                },
            )]),
            reservations: BTreeMap::new(),
            transfer_claims: BTreeMap::new(),
        },
        operations: vec![],
        admission: FinancialAdmissionV1::RecordedFact,
        retention,
        valuation: FinancialValuationFrameV1 {
            as_of: 100,
            reporting_currency: CASH,
            fx_to_reporting: vec![Some(price(1.0)), Some(price(100.0)), Some(price(125.0))],
            instrument_marks: vec![Some(price(100.0))],
            collateral_haircuts: vec![1.0; 3],
            locked_collateral_eligible: vec![false; 3],
            profile_revision: 1,
        },
    };
    let mut s = CarrySessionV1::new(
        request,
        CarryBundleV1 {
            version: CARRY_SCHEMA_V1,
            events,
            maximum_events: 1_024,
            max_events_per_timestamp: 64,
            max_microstep: 16,
        },
    )
    .unwrap();
    // Imported lifetime metadata backs the opening debt, claims and custody.
    for id in 1..=64 {
        s.state.entitlements.insert(
            id,
            FundingEntitlementV1 {
                account: A,
                instrument: I,
                lots: 2,
                requested_lots: 3,
                reference: "100".parse().unwrap(),
                paid: id < 64,
            },
        );
        if id < 64 {
            s.state.funding_payments.insert(
                100 + id,
                FundingPaymentStateV1 {
                    entitlement: id,
                    amount: -2,
                    revision: 0,
                },
            );
        }
    }
    s.state.borrow.insert(
        (A, CASH),
        BorrowStateV1 {
            terms: BorrowTermsV1 {
                rate: "0.01".parse().unwrap(),
                law: RateLawV1::PerPeriod,
                period_ns: 100,
                free_count: 0,
                capacity: 10_000,
                grace_until: 0,
                available_at: 0,
                maximum_age_ns: 1_000,
                minimum_accrual_count: 0,
            },
            accrued_through: 0,
            recalled: true,
        },
    );
    s.state.claims.insert(
        200,
        IncomeClaimV1 {
            account: A,
            currency: BASE,
            remaining: 3,
        },
    );
    s.state.redemptions.insert(
        201,
        RedemptionV1 {
            account: A,
            asset: SHARE,
            output: CASH,
            ratio: "1.25".parse().unwrap(),
            expires_at: 1_000,
            minimum: 1,
            requested: 10,
            locked: 4,
            pending: 7,
            paid: 0,
            capacity_remaining: 4,
            canceled: false,
        },
    );
    s.state.withdrawals.insert((A, SHARE), false);
    s.state
        .estimates
        .insert((A, I), (0, "0.01".parse().unwrap()));
    s.state
        .share_ratios
        .insert(SHARE, (BASE, "1.25".parse().unwrap(), 0, 3));
    s.state.products.managed.insert(I);
    s.state.products.profiles.insert(
        I,
        ProductProfileV1 {
            instrument: I,
            kind: ProductKindV1::LinearFuture,
            quote: CASH,
            settlement: CASH,
            strike: "0".parse().unwrap(),
            last_trade: 1_000,
            fixing_start: 1_000,
            fixing_end: 1_000,
            expires_at: 1_000,
            earliest_payment: 1_000,
            allow_early_termination: false,
        },
    );
    s.state.products.claims.insert(
        202,
        ProductClaimV1 {
            account: A,
            instrument: I,
            currency: CASH,
            remaining: 2,
            amount: 2,
            earliest_payment: 0,
            revision: 0,
        },
    );
    s.state.products.trade_basis.insert((A, I), 100.0);
    s
}

fn event(id: u64, action: CarryActionV1) -> CarryEventV1 {
    CarryEventV1 {
        event_id: 10_000 + id,
        source_id: 1,
        source_sequence: id,
        economic_at: 20,
        available_at: 20,
        received_at: 20,
        microstep: 0,
        revision: id as u32,
        causes: vec![],
        fees: vec![],
        action,
    }
}

fn reference(s: &mut CarrySessionV1, event: &CarryEventV1) -> FinancialResult<()> {
    let state = s.state.clone();
    s.process_staged(event, Some(state))
}

fn same(a: &CarrySessionV1, b: &CarrySessionV1) {
    assert_eq!(a.state, b.state);
    assert_eq!(a.frame, b.frame);
    assert_eq!(a.report, b.report);
    assert_eq!(a.account.state(), b.account.state());
    assert_eq!(a.account.operation_count(), b.account.operation_count());
    assert_eq!(a.account.posting_count(), b.account.posting_count());
    assert_eq!(
        a.account.last_committed_operation(),
        b.account.last_committed_operation()
    );
    assert_eq!(a.account.postings(), b.account.postings());
    assert_eq!(a.account.position_postings(), b.account.position_postings());
    assert_eq!(a.account.flows(), b.account.flows());
    assert_eq!(a.account.discrepancies(), b.account.discrepancies());
    assert_eq!(a.valuation(), b.valuation());
    assert_eq!(a.liquidity_ladder(), b.liquidity_ladder());
    assert_eq!(a.finish_report(), b.finish_report());
    assert_eq!(a.frontier, b.frontier);
    assert_eq!(a.poisoned, b.poisoned);
    assert_eq!(a.clock.frontier(), b.clock.frontier());
    assert_eq!(a.clock.pending_len(), b.clock.pending_len());
}

fn compare(
    a: &mut CarrySessionV1,
    b: &mut CarrySessionV1,
    e: &CarryEventV1,
) -> FinancialResult<()> {
    let actual = a.process(e);
    assert_eq!(actual, reference(b, e), "event {}", e.event_id);
    same(a, b);
    actual
}

fn next(seed: &mut u64) -> u64 {
    *seed ^= *seed << 13;
    *seed ^= *seed >> 7;
    *seed ^= *seed << 17;
    *seed
}

#[test]
fn seeded_prices_match_cloned_processing_all_retentions() {
    let values = [
        1.0,
        110.0,
        -1.0,
        0.0,
        f64::NAN,
        f64::INFINITY,
        f64::NEG_INFINITY,
        f64::MAX,
        f64::MIN_POSITIVE,
    ];
    for retention in RETENTIONS {
        for mut seed in [1, 0x121163, 0xdeadbeef] {
            let (mut a, mut b) = (session(retention), session(retention));
            for id in 0..128 {
                let bits = next(&mut seed);
                let value = values[(bits as usize >> 3) % values.len()];
                let maximum_age_ns = [-1, 0, 80, 1_000][(bits as usize >> 8) % 4];
                let action = match bits % 5 {
                    0 | 1 => CarryActionV1::FxObservation {
                        asset: if bits.is_multiple_of(5) { BASE } else { SHARE },
                        value,
                        maximum_age_ns,
                    },
                    2 => CarryActionV1::MarkObservation {
                        instrument: I,
                        value,
                        maximum_age_ns,
                    },
                    3 => CarryActionV1::FxObservation {
                        asset: CurrencyId(99),
                        value,
                        maximum_age_ns,
                    },
                    _ => CarryActionV1::MarkObservation {
                        instrument: InstrumentId(99),
                        value,
                        maximum_age_ns,
                    },
                };
                let mut e = event(id, action);
                e.economic_at = [0, 20][(bits as usize >> 10) % 2];
                e.available_at = 20;
                e.received_at = [20, 30][(bits as usize >> 11) % 2];
                if bits & 16 != 0 {
                    e.fees.push(FinancialFeeV1 {
                        currency: CASH,
                        count: 3,
                        source_id: 1,
                    });
                }
                if id % 17 == 0 {
                    a.frame.fx_to_reporting[1] = None;
                    b.frame.fx_to_reporting[1] = None;
                }
                if id % 19 == 0 {
                    a.frame.instrument_marks[0] = None;
                    b.frame.instrument_marks[0] = None;
                }
                let state = a.state.clone();
                let frame = a.frame.clone();
                let report = a.report.clone();
                let result = compare(&mut a, &mut b, &e);
                assert_eq!(a.state, state);
                if result.is_err() {
                    assert_eq!(a.frame, frame);
                    assert_eq!(a.report, report);
                }
                assert_eq!(a.account.operation_count(), 0);
                assert_eq!(a.account.posting_count(), 0);
                if retention == FinancialRetentionV1::Score {
                    assert!(a.report.trace.is_empty());
                } else if result.is_ok() {
                    assert_eq!(a.report.trace.last().unwrap().account, None);
                }
            }
        }
    }
}

#[test]
fn share_metadata_missing_stale_and_overflow_match_reference() {
    for retention in RETENTIONS {
        let (mut a, mut b) = (session(retention), session(retention));
        for (id, value, age) in [(1, 120.0, 1_000), (2, 121.0, 0), (3, f64::MAX, 1_000)] {
            compare(
                &mut a,
                &mut b,
                &event(
                    id,
                    CarryActionV1::FxObservation {
                        asset: BASE,
                        value,
                        maximum_age_ns: age,
                    },
                ),
            )
            .unwrap();
            let underlying = a.frame.fx_to_reporting[1].unwrap();
            let share = a.frame.fx_to_reporting[2].unwrap();
            assert_eq!(share.value, underlying.value * 1.25);
            assert_eq!(share.economic_at, underlying.economic_at);
            assert_eq!(share.available_at, underlying.available_at);
            assert_eq!(share.maximum_age_ns, underlying.maximum_age_ns);
            assert_eq!(share.revision, underlying.revision ^ 3);
            if age == 0 {
                assert!(
                    a.valuation()
                        .unwrap()
                        .issues
                        .contains(&FinancialValuationIssueV1::StaleFx(SHARE))
                );
            }
        }
        assert!(a.frame.fx_to_reporting[2].unwrap().value.is_infinite());
        assert_eq!(
            a.valuation(),
            Err(FinancialErrorV1::InvalidInput("valuation price"))
        );
        a.frame.fx_to_reporting[1] = None;
        b.frame.fx_to_reporting[1] = None;
        compare(
            &mut a,
            &mut b,
            &event(
                4,
                CarryActionV1::ShareRatio {
                    asset: SHARE,
                    underlying: BASE,
                    ratio: "1.5".parse().unwrap(),
                },
            ),
        )
        .unwrap();
        assert_eq!(a.frame.fx_to_reporting[2], None);
        assert!(
            a.valuation()
                .unwrap()
                .issues
                .contains(&FinancialValuationIssueV1::MissingFx(SHARE))
        );
    }
}

#[test]
fn failed_share_validation_rolls_back_price_before_fee_rejection() {
    for retention in RETENTIONS {
        let (mut a, mut b) = (session(retention), session(retention));
        for s in [&mut a, &mut b] {
            s.state
                .share_ratios
                .insert(BASE, (SHARE, "1".parse().unwrap(), 0, 0));
        }
        let frame = a.frame.clone();
        let report = a.report.clone();
        let mut e = event(
            1,
            CarryActionV1::FxObservation {
                asset: BASE,
                value: 110.0,
                maximum_age_ns: 1_000,
            },
        );
        e.fees.push(FinancialFeeV1 {
            currency: CASH,
            count: 3,
            source_id: 1,
        });
        assert_eq!(
            compare(&mut a, &mut b, &e),
            Err(FinancialErrorV1::InvalidInput(
                "nested/cyclic share ratio unsupported",
            ))
        );
        assert_eq!(a.frame, frame);
        assert_eq!(a.report, report);
        e.action = CarryActionV1::MarkObservation {
            instrument: I,
            value: 110.0,
            maximum_age_ns: 1_000,
        };
        assert_eq!(
            compare(&mut a, &mut b, &e),
            Err(FinancialErrorV1::InvalidInput(
                "fee has no financial account",
            ))
        );
        assert_eq!(a.frame, frame);
        assert_eq!(a.report, report);
    }
}

#[test]
fn funding_continuation_after_prices_still_posts_once() {
    for retention in RETENTIONS {
        let mut fixing = event(
            0,
            CarryActionV1::FundingEntitlement {
                account: A,
                instrument: I,
                requested_lots: 3,
                reference: "100".parse().unwrap(),
            },
        );
        fixing.economic_at = 19;
        fixing.available_at = 19;
        fixing.received_at = 19;
        let mut a = session_with_carry(retention, vec![fixing.clone()]);
        let mut b = session_with_carry(retention, vec![fixing.clone()]);
        a.advance_through(fixing.available_at).unwrap();
        b.advance_through(fixing.available_at).unwrap();
        compare(
            &mut a,
            &mut b,
            &event(
                1,
                CarryActionV1::MarkObservation {
                    instrument: I,
                    value: 110.0,
                    maximum_age_ns: 1_000,
                },
            ),
        )
        .unwrap();
        let mut payment = event(
            2,
            CarryActionV1::FundingPayment {
                entitlement: fixing.event_id,
                rate: "0.01".parse().unwrap(),
            },
        );
        payment.fees.push(FinancialFeeV1 {
            currency: CASH,
            count: 3,
            source_id: 1,
        });
        compare(&mut a, &mut b, &payment).unwrap();
        assert!(a.state.entitlements[&fixing.event_id].paid);
        assert_eq!(a.state.funding_payments[&payment.event_id].amount, -2);
        assert_eq!(a.account.state().balances[&(A, CASH)].available, 9_995);
        assert_eq!(a.account.operation_count(), 2);
        assert_eq!(
            compare(&mut a, &mut b, &payment),
            Err(FinancialErrorV1::DuplicateConflict)
        );
        assert_eq!(a.account.state().balances[&(A, CASH)].available, 9_995);
    }
}
