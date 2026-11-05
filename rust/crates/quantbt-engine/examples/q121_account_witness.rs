//! Fixed-operation account/valuation work, never an optimizer or WFO benchmark.
use quantbt_domain::{
    ids::{AccountId, CurrencyId},
    quantity_contract::{DecimalQuantumV1, RoundingMode},
};
use quantbt_engine::account::native_currency::*;
use std::{collections::BTreeMap, sync::Arc, time::Instant};

fn run(cached: bool) -> (f64, FinancialStateV1, f64, u64, u64, u64) {
    let quantum = DecimalQuantumV1::new("0.01".parse().unwrap()).unwrap();
    let plan = Arc::new(FinancialPlanV1 {
        accounts: (0..16).map(AccountId).collect(),
        currencies: vec![
            NativeCurrencySpecV1 {
                quantum,
                rounding: RoundingMode::HalfEven,
                principal_limit: 0
            };
            16
        ],
        instruments: vec![],
        maximum_operations: 10000,
    });
    let mut balances = BTreeMap::new();
    for physical in 0..16 {
        for asset in 0..16 {
            balances.insert(
                (AccountId(physical), CurrencyId(asset)),
                NativeBalanceV1 {
                    available: 10000,
                    ..Default::default()
                },
            );
        }
    }
    let mut account = FinancialAccountV1::new(
        plan,
        FinancialStateV1 {
            balances,
            positions: BTreeMap::new(),
            reservations: BTreeMap::new(),
            transfer_claims: BTreeMap::new(),
        },
        FinancialRetentionV1::Score,
    )
    .unwrap();
    let frame = FinancialValuationFrameV1 {
        as_of: 10000,
        reporting_currency: CurrencyId(0),
        fx_to_reporting: vec![
            Some(FinancialPriceV1 {
                value: 1.0,
                economic_at: 0,
                available_at: 0,
                revision: 0,
                maximum_age_ns: 10000
            });
            16
        ],
        instrument_marks: vec![],
        collateral_haircuts: vec![1.0; 16],
        locked_collateral_eligible: vec![false; 16],
        profile_revision: 0,
    };
    let mut cache = FinancialValuationCacheV1::default();
    let started = Instant::now();
    let mut nav = 0.0;
    for index in 0..10000_u64 {
        let operation = FinancialOperationV1 {
            operation_id: index,
            source_event_id: index,
            causation_id: None,
            correlation_id: 0,
            economic_at: index as i64,
            available_at: index as i64,
            definition_revision: 0,
            revision: 0,
            fees: vec![],
            reservation: None,
            kind: FinancialOperationKindV1::SettledCashflow {
                account: AccountId((index % 16) as u32),
                amount: ResourceAmountV1 {
                    currency: CurrencyId(((index / 16) % 16) as u16),
                    count: if (index / 256) % 2 == 0 { 1 } else { -1 },
                },
                channel: SettledCashflowChannelV1::Funding,
            },
        };
        account
            .apply(
                &[operation],
                FinancialAdmissionV1::RecordedFact,
                FinancialFaultV1::None,
            )
            .unwrap();
        if index % 32 == 31 || index == 9999 {
            let value = if cached {
                account.value(&frame, &mut cache).unwrap()
            } else {
                account.full_valuation(&frame).unwrap()
            };
            nav = value.nav.unwrap();
        }
    }
    let ms = started.elapsed().as_secs_f64() * 1000.0;
    assert!(account.postings().is_empty());
    (
        ms,
        account.state().clone(),
        nav,
        cache.cache_hits,
        cache.recomputations,
        account.posting_count(),
    )
}

fn main() {
    let mut cached_ms = Vec::new();
    let mut full_ms = Vec::new();
    let mut final_values = None;
    for repetition in 0..23 {
        let (cached, full) = if repetition % 2 == 0 {
            (run(true), run(false))
        } else {
            let full = run(false);
            (run(true), full)
        };
        assert_eq!(cached.1, full.1);
        assert_eq!(cached.2, full.2);
        assert_eq!(cached.5, 10000);
        // 19 complete +256/-256 cycles, then256 credits and16 debits.
        assert!((cached.2 - 25602.40).abs() < 1e-9);
        if repetition >= 3 {
            cached_ms.push(cached.0);
            full_ms.push(full.0);
        }
        final_values = Some((cached.2, cached.3, cached.4, cached.5));
    }
    let (nav, hits, recomputations, postings) = final_values.unwrap();
    println!(
        "Q121_ACCOUNT_BENCH={{\"schema\":\"quantbt.q12104.fixed_account_cost.v1\",\"operations_per_run\":10000,\"accounts\":16,\"currencies\":16,\"warmups\":3,\"paired_repetitions\":20,\"cached_ms\":{cached_ms:?},\"full_ms\":{full_ms:?},\"final_nav_quote\":{nav},\"cache_hits\":{hits},\"component_recomputations\":{recomputations},\"posting_count\":{postings},\"score_audit_rows\":0,\"scope\":\"RUST_FIXED_FINANCIAL_OPERATIONS_NOT_WFO_OR_CALLBACK_SPEEDUP\"}}"
    );
}
