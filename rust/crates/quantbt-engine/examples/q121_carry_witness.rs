//! Registered sparse120-day work; no bar downsampling or optimizer run.
use quantbt_domain::{
    ids::{AccountId, CurrencyId},
    quantity_contract::{DecimalQuantumV1, RoundingMode},
};
use quantbt_engine::account::{carry::*, native_currency::*};
use std::{collections::BTreeMap, sync::Arc, time::Instant};
const DAY: i64 = 86_400_000_000_000;
const Q: i64 = 100_000_000;

fn inputs(retention: FinancialRetentionV1) -> (FinancialReplayRequestV1, CarryBundleV1) {
    let plan = Arc::new(FinancialPlanV1 {
        accounts: vec![AccountId(0)],
        currencies: vec![NativeCurrencySpecV1 {
            quantum: DecimalQuantumV1::new("0.00000001".parse().unwrap()).unwrap(),
            rounding: RoundingMode::HalfEven,
            principal_limit: 200 * Q,
        }],
        instruments: vec![],
        maximum_operations: 1024,
    });
    let opening = FinancialStateV1 {
        balances: BTreeMap::from([(
            (AccountId(0), CurrencyId(0)),
            NativeBalanceV1 {
                available: 150 * Q,
                principal: 100 * Q,
                ..Default::default()
            },
        )]),
        positions: BTreeMap::new(),
        reservations: BTreeMap::new(),
        transfer_claims: BTreeMap::new(),
    };
    let request = FinancialReplayRequestV1 {
        version: 1,
        plan,
        opening,
        operations: vec![],
        admission: FinancialAdmissionV1::RecordedFact,
        retention,
        valuation: FinancialValuationFrameV1 {
            as_of: 120 * DAY,
            reporting_currency: CurrencyId(0),
            fx_to_reporting: vec![Some(FinancialPriceV1 {
                value: 1.0,
                economic_at: 0,
                available_at: 0,
                revision: 0,
                maximum_age_ns: 365 * DAY,
            })],
            instrument_marks: vec![],
            collateral_haircuts: vec![1.0],
            locked_collateral_eligible: vec![false],
            profile_revision: 0,
        },
    };
    let events = (0..=120)
        .map(|day| CarryEventV1 {
            event_id: 1000 + day as u64,
            source_id: 1,
            source_sequence: day as u64,
            economic_at: day * DAY,
            available_at: day * DAY,
            received_at: day * DAY,
            microstep: 0,
            revision: 0,
            causes: vec![],
            fees: vec![],
            action: if day == 0 {
                CarryActionV1::BorrowTerms {
                    account: AccountId(0),
                    currency: CurrencyId(0),
                    terms: BorrowTermsV1 {
                        rate: "0.001".parse().unwrap(),
                        law: RateLawV1::PerPeriod,
                        period_ns: DAY,
                        free_count: 0,
                        capacity: 200 * Q,
                        grace_until: 0,
                        available_at: 0,
                        maximum_age_ns: 365 * DAY,
                        minimum_accrual_count: 0,
                    },
                }
            } else {
                CarryActionV1::Accrue {
                    account: AccountId(0),
                    currency: CurrencyId(0),
                    capitalize: true,
                }
            },
        })
        .collect();
    (
        request,
        CarryBundleV1 {
            version: 1,
            events,
            maximum_events: 1024,
            max_events_per_timestamp: 32,
            max_microstep: 8,
        },
    )
}

fn run(
    retention: FinancialRetentionV1,
    checkpoint: bool,
) -> (f64, FinancialStateV1, usize, u64, usize) {
    let (request, bundle) = inputs(retention);
    let start = Instant::now();
    let mut session = CarrySessionV1::new(request, bundle).unwrap();
    if checkpoint {
        session.advance_through(60 * DAY).unwrap();
        session = session.checkpoint().unwrap();
    }
    session.advance_through(120 * DAY).unwrap();
    let elapsed = start.elapsed().as_secs_f64() * 1000.0;
    let balance = session.account().state().balances[&(AccountId(0), CurrencyId(0))];
    assert_eq!(balance.principal, 11_274_292_487);
    assert_eq!(balance.interest, 0);
    assert_eq!(balance.available, 150 * Q);
    assert_eq!(session.report.visited, 121);
    assert_eq!(session.finish_report().pending_events, 0);
    assert!((session.valuation().unwrap().nav.unwrap() - 37.25707513).abs() < 1e-9);
    (
        elapsed,
        session.account().state().clone(),
        session.account().postings().len(),
        session.account().posting_count(),
        session.report.trace.len(),
    )
}

fn main() {
    let mut score_ms = Vec::new();
    let mut audit_ms = Vec::new();
    let mut checkpoint_ms = Vec::new();
    for repetition in 0..23 {
        let (score, audit) = if repetition % 2 == 0 {
            (
                run(FinancialRetentionV1::Score, false),
                run(FinancialRetentionV1::Audit, false),
            )
        } else {
            let audit = run(FinancialRetentionV1::Audit, false);
            (run(FinancialRetentionV1::Score, false), audit)
        };
        let resumed = run(FinancialRetentionV1::Score, true);
        assert_eq!(score.1, audit.1);
        assert_eq!(score.1, resumed.1);
        assert_eq!(score.2, 0);
        assert_eq!(audit.2, 360);
        assert_eq!(score.3, audit.3);
        assert_eq!(score.4, 0);
        assert_eq!(audit.4, 121);
        if repetition >= 3 {
            score_ms.push(score.0);
            audit_ms.push(audit.0);
            checkpoint_ms.push(resumed.0);
        }
    }
    println!(
        "Q121_CARRY_BENCH={{\"schema\":\"quantbt.q12105.sparse_cost.v1\",\"simulated_days\":120,\"economic_events\":121,\"financial_operations\":240,\"postings\":360,\"warmups\":3,\"repetitions\":20,\"score_ms\":{score_ms:?},\"audit_ms\":{audit_ms:?},\"checkpoint_ms\":{checkpoint_ms:?},\"score_audit_rows\":0,\"audit_posting_rows\":360,\"audit_carry_rows\":121,\"final_principal_counts\":11274292487,\"final_nav_quote\":37.25707513,\"financial_equal\":true,\"scope\":\"SPARSE_NATIVE_RUNTIME_EXCLUDES_FIXTURE_CONSTRUCTION_FFI_AND_REPORTING_NOT_WFO_SPEEDUP\"}}"
    );
}
