//! Public synthetic Q121-05 controls. Execution belongs to the parent's serial
//! source-freeze qualification; this file does not launch Python or read data.
//!
//! Literal witnesses come from tests/carry_q12105/fixtures/{funding,debt_sparse,
//! yield_forms,pending_operations}.json. Differences in quantum, zero-fee terms,
//! or transfer fee representation are declared at the affected test.
//! The fixture's 1e-360 capitalization profile is ANALYTIC_ONLY / NATIVE_UNBOUND.
//! The supported native recipe below independently rounds EACH day to 1e-8.

use std::collections::BTreeMap;
use std::sync::Arc;

use quantbt_domain::ids::{AccountId, CurrencyId, InstrumentId};
use quantbt_domain::quantity_contract::{
    DecimalQuantumV1, ExactDecimalV1, PriceDomain, RoundingMode,
};
use quantbt_engine::account::carry::CarryActionV1 as C;
use quantbt_engine::account::carry::*;
use quantbt_engine::account::native_currency::FinancialOperationKindV1 as F;
use quantbt_engine::account::native_currency::*;

const A: AccountId = AccountId(7);
const B: AccountId = AccountId(11);
const QUOTE: CurrencyId = CurrencyId(0);
const BASE: CurrencyId = CurrencyId(1);
const RECEIPT: CurrencyId = CurrencyId(2);
const PERP_A: InstrumentId = InstrumentId(0);
const PERP_B: InstrumentId = InstrumentId(1);
const HEDGE: InstrumentId = InstrumentId(2);
const Q: i64 = 1_000_000; // Default QUOTE quantum: 1e-6 QUOTE/count.
const U: i64 = 100_000_000; // BASE and RECEIPT: 1e-8 native units/count.
const DAY: i64 = 86_400_000_000_000;
const YEAR: i64 = 365 * DAY;
const EVENT_BASE: u64 = 10_000; // Disjoint from supplied financial IDs 1..999.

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
                quantum: quantum("0.000001"),
                rounding: RoundingMode::HalfEven,
                principal_limit: 1_000 * Q,
            },
            NativeCurrencySpecV1 {
                quantum: quantum("0.00000001"),
                rounding: RoundingMode::HalfEven,
                principal_limit: 1_000 * U,
            },
            NativeCurrencySpecV1 {
                quantum: quantum("0.00000001"),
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
                multiplier: decimal("2"),
                product: FinancialProductV1::Linear,
                price_domain: PriceDomain::Positive,
            },
            FinancialInstrumentV1 {
                settlement: QUOTE,
                quantity_quantum: quantum("0.01"),
                multiplier: decimal("1"),
                product: FinancialProductV1::Linear,
                price_domain: PriceDomain::Positive,
            },
        ],
        maximum_operations: 1_024,
    })
}

fn opening(cash: i64, principal: i64) -> FinancialStateV1 {
    let mut balances = BTreeMap::new();
    for account in [A, B] {
        for currency in [QUOTE, BASE, RECEIPT] {
            balances.insert((account, currency), NativeBalanceV1::default());
        }
    }
    let balance = balances.get_mut(&(A, QUOTE)).unwrap();
    balance.available = cash;
    balance.principal = principal;
    FinancialStateV1 {
        balances,
        positions: BTreeMap::new(),
        reservations: BTreeMap::new(),
        transfer_claims: BTreeMap::new(),
    }
}

fn price(value: f64) -> FinancialPriceV1 {
    FinancialPriceV1 {
        value,
        economic_at: 0,
        available_at: 0,
        revision: 1,
        maximum_age_ns: 1_000 * DAY,
    }
}

fn request(
    opening: FinancialStateV1,
    operations: Vec<FinancialOperationV1>,
    retention: FinancialRetentionV1,
) -> FinancialReplayRequestV1 {
    FinancialReplayRequestV1 {
        version: 1,
        plan: plan(),
        opening,
        operations,
        admission: FinancialAdmissionV1::ModelProposal,
        retention,
        valuation: FinancialValuationFrameV1 {
            as_of: 0,
            reporting_currency: QUOTE,
            fx_to_reporting: vec![Some(price(1.0)), Some(price(100.0)), Some(price(100.0))],
            instrument_marks: vec![Some(price(100.0)), Some(price(50.0)), Some(price(100.0))],
            collateral_haircuts: vec![1.0; 3],
            locked_collateral_eligible: vec![false; 3],
            profile_revision: 1,
        },
    }
}

fn bundle(events: Vec<CarryEventV1>) -> CarryBundleV1 {
    CarryBundleV1 {
        version: CARRY_SCHEMA_V1,
        events,
        maximum_events: 512,
        max_events_per_timestamp: 64,
        max_microstep: 8,
    }
}

fn session(
    opening: FinancialStateV1,
    operations: Vec<FinancialOperationV1>,
    events: Vec<CarryEventV1>,
) -> CarrySessionV1 {
    CarrySessionV1::new(
        request(opening, operations, FinancialRetentionV1::Audit),
        bundle(events),
    )
    .unwrap()
}

fn event_id(sequence: u64) -> u64 {
    EVENT_BASE + sequence
}

fn event(sequence: u64, time: i64, action: C) -> CarryEventV1 {
    CarryEventV1 {
        event_id: event_id(sequence),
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

fn caused(mut event: CarryEventV1, microstep: u32, causes: &[u64]) -> CarryEventV1 {
    event.microstep = microstep;
    event.causes = causes.to_vec();
    event
}

fn operation(id: u64, time: i64, kind: F) -> FinancialOperationV1 {
    assert!((1..1_000).contains(&id));
    assert!(id < CARRY_OPERATION_BASE && 1_000 + id < CARRY_OPERATION_BASE);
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

fn terms(rate: &str, time: i64) -> BorrowTermsV1 {
    BorrowTermsV1 {
        rate: decimal(rate),
        law: RateLawV1::PerPeriod,
        period_ns: DAY,
        free_count: 0,
        capacity: 200 * Q,
        grace_until: 0,
        available_at: time,
        maximum_age_ns: 1_000 * DAY,
        minimum_accrual_count: 0,
    }
}

fn terms_event(sequence: u64, time: i64, terms: BorrowTermsV1) -> CarryEventV1 {
    event(
        sequence,
        time,
        C::BorrowTerms {
            account: A,
            currency: QUOTE,
            terms,
        },
    )
}

fn accrue(sequence: u64, time: i64, capitalize: bool) -> CarryEventV1 {
    event(
        sequence,
        time,
        C::Accrue {
            account: A,
            currency: QUOTE,
            capitalize,
        },
    )
}

fn repay(sequence: u64, time: i64, budget: i64) -> CarryEventV1 {
    event(
        sequence,
        time,
        C::Repay {
            account: A,
            currency: QUOTE,
            budget,
            interest_first: true,
            partial: false,
        },
    )
}

fn balance(session: &CarrySessionV1, account: AccountId, currency: CurrencyId) -> NativeBalanceV1 {
    session.account().state().balances[&(account, currency)]
}

fn trace(session: &CarrySessionV1, sequence: u64) -> &CarryTraceV1 {
    session
        .report
        .trace
        .iter()
        .find(|row| row.event_id == event_id(sequence))
        .unwrap()
}

fn liquidity(
    session: &CarrySessionV1,
    account: AccountId,
    currency: CurrencyId,
) -> LiquidityPointV1 {
    session
        .liquidity_ladder()
        .unwrap()
        .into_iter()
        .find(|row| row.account == account && row.currency == currency)
        .unwrap()
}

fn near(actual: f64, expected: f64) {
    assert!(
        (actual - expected).abs() <= 1e-9 + 1e-12 * expected.abs(),
        "expected {expected}, got {actual}"
    );
}

fn nav(session: &CarrySessionV1, expected: f64) {
    let valuation = session.valuation().unwrap();
    assert!(valuation.issues.is_empty(), "{:?}", valuation.issues);
    near(valuation.nav.unwrap(), expected);
}

fn same_finances(left: &CarrySessionV1, right: &CarrySessionV1) {
    assert_eq!(left.account().state(), right.account().state());
    assert_eq!(left.carry_state(), right.carry_state());
    assert_eq!(
        left.account().operation_count(),
        right.account().operation_count()
    );
    assert_eq!(
        left.account().posting_count(),
        right.account().posting_count()
    );
    assert_eq!(left.valuation().unwrap(), right.valuation().unwrap());
    assert_eq!(
        left.liquidity_ladder().unwrap(),
        right.liquidity_ladder().unwrap()
    );
}

#[test]
fn simple_daily_120_days_retains_principal_and_unpaid_interest() {
    let mut events = vec![terms_event(0, 0, terms("0.001", 0))];
    for day in 1..=120 {
        events.push(accrue(day as u64, day * DAY, false));
    }
    let mut carry = session(opening(150 * Q, 100 * Q), vec![], events);
    for day in 1..=120 {
        carry.advance_through(day * DAY).unwrap();
        assert_eq!(
            balance(&carry, A, QUOTE).fields(),
            [150 * Q, 0, 0, 100 * Q, day * 100_000, 0, 0]
        );
        assert_eq!(trace(&carry, day as u64).amount_count, 100_000);
    }
    nav(&carry, 38.0);
    assert_eq!(carry.account().operation_count(), 120);
    assert_eq!(carry.report.visited, 121);
    assert_eq!(carry.finish_report().pending_events, 0);
    assert!(!carry.finish_report().outstanding.is_empty());
    carry.advance_through(120 * DAY).unwrap();
    assert_eq!(carry.account().operation_count(), 120); // Repeated frontier is not payment.
}

#[test]
fn native_daily_capitalization_120_days_uses_independent_1e8_count_goldens() {
    // Decimal precision50, p=Decimal("100"), q=Decimal("0.00000001"):
    // i=(p*Decimal("0.001")).quantize(q, ROUND_HALF_EVEN); p+=i EACH day.
    // Transcribed before Rust execution; no native helper generates these values.
    const INTEREST: [i64; 120] = [
        10_000_000, 10_010_000, 10_020_010, 10_030_030, 10_040_060, 10_050_100, 10_060_150,
        10_070_210, 10_080_281, 10_090_361, 10_100_451, 10_110_552, 10_120_662, 10_130_783,
        10_140_914, 10_151_055, 10_161_206, 10_171_367, 10_181_538, 10_191_720, 10_201_911,
        10_212_113, 10_222_325, 10_232_548, 10_242_780, 10_253_023, 10_263_276, 10_273_539,
        10_283_813, 10_294_097, 10_304_391, 10_314_695, 10_325_010, 10_335_335, 10_345_670,
        10_356_016, 10_366_372, 10_376_738, 10_387_115, 10_397_502, 10_407_900, 10_418_308,
        10_428_726, 10_439_155, 10_449_594, 10_460_043, 10_470_503, 10_480_974, 10_491_455,
        10_501_946, 10_512_448, 10_522_961, 10_533_484, 10_544_017, 10_554_561, 10_565_116,
        10_575_681, 10_586_257, 10_596_843, 10_607_440, 10_618_047, 10_628_665, 10_639_294,
        10_649_933, 10_660_583, 10_671_244, 10_681_915, 10_692_597, 10_703_289, 10_713_993,
        10_724_707, 10_735_431, 10_746_167, 10_756_913, 10_767_670, 10_778_438, 10_789_216,
        10_800_005, 10_810_805, 10_821_616, 10_832_438, 10_843_270, 10_854_113, 10_864_967,
        10_875_832, 10_886_708, 10_897_595, 10_908_493, 10_919_401, 10_930_320, 10_941_251,
        10_952_192, 10_963_144, 10_974_107, 10_985_081, 10_996_067, 11_007_063, 11_018_070,
        11_029_088, 11_040_117, 11_051_157, 11_062_208, 11_073_270, 11_084_344, 11_095_428,
        11_106_523, 11_117_630, 11_128_748, 11_139_876, 11_151_016, 11_162_167, 11_173_329,
        11_184_503, 11_195_687, 11_206_883, 11_218_090, 11_229_308, 11_240_537, 11_251_778,
        11_263_029,
    ];
    let mut native_plan = (*plan()).clone();
    native_plan.currencies[0].quantum = quantum("0.00000001");
    native_plan.currencies[0].principal_limit = 1_000 * U;
    let mut request = request(
        opening(150 * U, 100 * U),
        vec![],
        FinancialRetentionV1::Audit,
    );
    request.plan = Arc::new(native_plan);
    let mut loan = terms("0.001", 0);
    loan.capacity = 200 * U;
    let mut events = vec![terms_event(0, 0, loan)];
    for day in 1..=120 {
        events.push(accrue(day as u64, day * DAY, true));
    }
    let mut carry = CarrySessionV1::new(request, bundle(events)).unwrap();
    let mut expected_principal = 100 * U;
    for (index, interest) in INTEREST.into_iter().enumerate() {
        let day = index as i64 + 1;
        carry.advance_through(day * DAY).unwrap();
        expected_principal += interest;
        assert_eq!(
            trace(&carry, day as u64).amount_count,
            interest,
            "day {day}"
        );
        assert_eq!(
            balance(&carry, A, QUOTE).fields(),
            [150 * U, 0, 0, expected_principal, 0, 0, 0],
            "day {day}"
        );
        let daily: Vec<_> = carry
            .account()
            .postings()
            .iter()
            .filter(|posting| posting.economic_at == day * DAY)
            .collect();
        assert_eq!(daily.len(), 3); // Accrual plus two reclassifications; no cash debit.
        assert_eq!(daily[0].bucket, BalanceBucketV1::Interest);
        assert_eq!((daily[0].before_count, daily[0].after_count), (0, interest));
        assert!(
            daily
                .iter()
                .all(|posting| posting.bucket != BalanceBucketV1::Available)
        );
    }
    assert_eq!(expected_principal, 11_274_292_487);
    assert_eq!(INTEREST.iter().sum::<i64>(), 1_274_292_487);
    assert_eq!(balance(&carry, A, QUOTE).net().unwrap(), 3_725_707_513);
    assert_ne!(expected_principal, 112 * U);
    nav(&carry, 37.25707513);
    assert_eq!(carry.account().operation_count(), 240);
    assert_eq!(carry.account().posting_count(), 360);
}

#[test]
fn rate_change_and_partial_repayments_recognize_16_point_2_expense_once() {
    let events = vec![
        terms_event(0, 0, terms("0.001", 0)),
        accrue(1, 30 * DAY, false),
        repay(2, 30 * DAY, 2 * Q),
        repay(3, 30 * DAY, 21 * Q),
        terms_event(4, 30 * DAY, terms("0.002", 30 * DAY)),
        accrue(5, 60 * DAY, false),
        repay(6, 60 * DAY, 14_800_000),
        accrue(7, 120 * DAY, false),
    ];
    let mut carry = session(opening(150 * Q, 100 * Q), vec![], events);
    carry.advance_through(30 * DAY).unwrap();
    assert_eq!(
        balance(&carry, A, QUOTE).fields(),
        [127 * Q, 0, 0, 80 * Q, 0, 0, 0]
    );
    assert_eq!(trace(&carry, 1).amount_count, 3 * Q);
    assert_eq!(trace(&carry, 4).amount_count, 0);
    nav(&carry, 47.0);
    carry.advance_through(60 * DAY).unwrap();
    assert_eq!(
        balance(&carry, A, QUOTE).fields(),
        [112_200_000, 0, 0, 70 * Q, 0, 0, 0]
    );
    assert_eq!(trace(&carry, 5).amount_count, 4_800_000);
    nav(&carry, 42.2);
    carry.advance_through(120 * DAY).unwrap();
    assert_eq!(
        balance(&carry, A, QUOTE).fields(),
        [112_200_000, 0, 0, 70 * Q, 8_400_000, 0, 0]
    );
    assert_eq!(trace(&carry, 7).amount_count, 8_400_000);
    assert_eq!(
        [1, 5, 7]
            .iter()
            .map(|&id| trace(&carry, id).amount_count)
            .sum::<i64>(),
        16_200_000
    );
    nav(&carry, 33.8);
    assert_eq!(carry.account().operation_count(), 8);
}

#[test]
fn bounded_borrow_grace_free_quota_and_recall_preserve_currency_shortfall() {
    let mut loan = terms("0.001", 0);
    loan.capacity = 100 * Q;
    loan.free_count = 20 * Q;
    loan.grace_until = 2 * DAY;
    let events = vec![
        terms_event(0, 0, loan),
        caused(
            event(
                1,
                0,
                C::Borrow {
                    account: A,
                    currency: QUOTE,
                    count: 100 * Q,
                },
            ),
            1,
            &[event_id(0)],
        ),
        event(
            2,
            DAY,
            C::Borrow {
                account: A,
                currency: QUOTE,
                count: Q,
            },
        ),
        accrue(3, 2 * DAY, false),
        accrue(4, 3 * DAY, false),
        event(
            5,
            3 * DAY,
            C::Recall {
                account: A,
                currency: QUOTE,
            },
        ),
    ];
    let buy = operation(
        1,
        2 * DAY,
        F::SpotFill {
            account: A,
            base: BASE,
            quote: QUOTE,
            base_count: U,
            price: decimal("100"),
        },
    );
    let mut carry = session(opening(50 * Q, 0), vec![buy], events);
    carry.advance_through(DAY).unwrap();
    assert_eq!(trace(&carry, 2).disposition, CarryDispositionV1::Rejected);
    assert_eq!(balance(&carry, A, QUOTE).principal, 100 * Q);
    nav(&carry, 50.0); // Borrow principal is not profit.
    carry.advance_through(2 * DAY).unwrap();
    assert_eq!(trace(&carry, 3).amount_count, 0);
    carry.advance_through(3 * DAY).unwrap();
    // Only (100-20)*.001*1 day=.08 QUOTE accrues after grace.
    assert_eq!(
        balance(&carry, A, QUOTE).fields(),
        [50 * Q, 0, 0, 100 * Q, 80_000, 0, 0]
    );
    assert_eq!(trace(&carry, 4).amount_count, 80_000);
    let ladder = liquidity(&carry, A, QUOTE);
    assert!(ladder.recalled);
    assert_eq!(ladder.due_shortfall, 50_080_000);
    assert_eq!(trace(&carry, 5).disposition, CarryDispositionV1::Shortfall);
    nav(&carry, 49.92); // Solvent model NAV, not enough due QUOTE.
}

#[test]
fn nominal_apr_and_effective_apy_have_different_half_year_counts() {
    // APR .21/2*100=10.5; APY (sqrt(1.21)-1)*100=10, not synonyms.
    for (law, expected) in [
        (RateLawV1::NominalApr, 10_500_000),
        (RateLawV1::EffectiveApy, 10_000_000),
    ] {
        let mut loan = terms("0.21", 0);
        loan.law = law;
        loan.period_ns = YEAR;
        let mut carry = session(
            opening(150 * Q, 100 * Q),
            vec![],
            vec![terms_event(0, 0, loan), accrue(1, YEAR / 2, false)],
        );
        carry.advance_through(YEAR / 2).unwrap();
        assert_eq!(balance(&carry, A, QUOTE).interest, expected, "{law:?}");
        assert_eq!(trace(&carry, 1).amount_count, expected);
        assert_eq!(balance(&carry, A, QUOTE).principal, 100 * Q);
        nav(
            &carry,
            if law == RateLawV1::NominalApr {
                39.5
            } else {
                40.0
            },
        );
    }
}

#[test]
fn missing_and_stale_rates_fail_while_explicit_zero_is_valid() {
    let mut missing = session(
        opening(150 * Q, 100 * Q),
        vec![],
        vec![accrue(0, DAY, false)],
    );
    assert_eq!(
        missing.advance_through(DAY).unwrap_err(),
        FinancialErrorV1::InvalidInput("missing borrow terms")
    );
    assert_eq!(balance(&missing, A, QUOTE).interest, 0);
    assert!(matches!(
        missing.checkpoint(),
        Err(FinancialErrorV1::Poisoned)
    ));
    let mut loan = terms("0.001", 0);
    loan.maximum_age_ns = DAY;
    let mut stale = session(
        opening(150 * Q, 100 * Q),
        vec![],
        vec![
            terms_event(0, 0, loan),
            accrue(1, DAY, false),
            accrue(2, DAY + 1, false),
        ],
    );
    stale.advance_through(DAY).unwrap();
    assert_eq!(balance(&stale, A, QUOTE).interest, 100_000);
    let certified_prefix = stale.account().state().clone();
    assert_eq!(
        stale.advance_through(DAY + 1).unwrap_err(),
        FinancialErrorV1::InvalidInput("stale borrow rate")
    );
    assert_eq!(stale.account().state(), &certified_prefix);
    assert_eq!(
        stale.advance_through(2 * DAY).unwrap_err(),
        FinancialErrorV1::Poisoned
    );
    let mut zero = session(
        opening(150 * Q, 100 * Q),
        vec![],
        vec![terms_event(0, 0, terms("0", 0)), accrue(1, DAY, false)],
    );
    zero.advance_through(DAY).unwrap();
    assert_eq!(trace(&zero, 1).amount_count, 0);
    assert_eq!(zero.account().operation_count(), 0);
    nav(&zero, 50.0);
}

#[test]
fn funding_snapshots_before_after_partial_fill_and_two_instruments_are_distinct() {
    let mut state = opening(100 * Q, 0);
    state.positions.insert(
        (A, PERP_A),
        FinancialPositionV1 {
            lots: -3,
            average_entry: 100.0,
            realized_native_count: 0,
        },
    );
    state.positions.insert(
        (A, PERP_B),
        FinancialPositionV1 {
            lots: -2,
            average_entry: 50.0,
            realized_native_count: 0,
        },
    );
    let fill = operation(
        1,
        10,
        F::PositionFill {
            account: A,
            instrument: PERP_A,
            lots: -2,
            price: decimal("100"),
        },
    );
    let mut events = vec![
        event(
            0,
            10,
            C::FundingEntitlement {
                account: A,
                instrument: PERP_A,
                requested_lots: -10,
                reference: decimal("100"),
            },
        ),
        event(
            1,
            10,
            C::FundingEntitlement {
                account: A,
                instrument: PERP_B,
                requested_lots: -2,
                reference: decimal("50"),
            },
        ),
        caused(
            event(
                2,
                10,
                C::FundingEntitlement {
                    account: A,
                    instrument: PERP_A,
                    requested_lots: -10,
                    reference: decimal("100"),
                },
            ),
            1,
            &[1],
        ),
        caused(
            event(
                3,
                10,
                C::FundingPayment {
                    entitlement: event_id(0),
                    rate: decimal("0.001"),
                },
            ),
            2,
            &[event_id(0)],
        ),
        caused(
            event(
                4,
                10,
                C::FundingPayment {
                    entitlement: event_id(1),
                    rate: decimal("-0.002"),
                },
            ),
            2,
            &[event_id(1)],
        ),
        caused(
            event(
                5,
                10,
                C::FundingPayment {
                    entitlement: event_id(2),
                    rate: decimal("0.001"),
                },
            ),
            2,
            &[event_id(2)],
        ),
    ];
    events.push(events[3].clone()); // Identical delivery, not another entitlement.
    let mut carry = session(state, vec![fill], events);
    carry.advance_through(9).unwrap();
    assert!(carry.carry_state().entitlements.is_empty());
    nav(&carry, 100.0);
    carry.advance_through(10).unwrap();
    assert_eq!(
        (
            trace(&carry, 0).eligible_count,
            trace(&carry, 1).eligible_count,
            trace(&carry, 2).eligible_count
        ),
        (-3, -2, -5)
    );
    assert_eq!(
        (
            trace(&carry, 3).amount_count,
            trace(&carry, 4).amount_count,
            trace(&carry, 5).amount_count
        ),
        (300_000, -400_000, 500_000)
    );
    assert_eq!(trace(&carry, 3).requested_count, -10);
    assert_eq!(carry.account().state().positions[&(A, PERP_A)].lots, -5);
    assert_eq!(balance(&carry, A, QUOTE).available, 100_400_000);
    assert_eq!(carry.carry_state().entitlements.len(), 3);
    assert!(
        carry
            .carry_state()
            .entitlements
            .values()
            .all(|source| source.paid)
    );
    assert_eq!(carry.report.duplicates, 1);
    assert_eq!(carry.report.visited, 6);
    assert_eq!(carry.account().operation_count(), 4);
    nav(&carry, 100.4);
}

#[test]
fn funding_estimate_never_posts_and_unavailable_final_rate_cannot_change_prefix() {
    let build = |final_rate: &str| {
        let mut state = opening(100 * Q, 0);
        state.positions.insert(
            (A, PERP_A),
            FinancialPositionV1 {
                lots: -3,
                average_entry: 100.0,
                realized_native_count: 0,
            },
        );
        let mut final_payment = event(
            2,
            20,
            C::FundingPayment {
                entitlement: event_id(1),
                rate: decimal(final_rate),
            },
        );
        final_payment.economic_at = 10;
        final_payment.causes = vec![event_id(1)];
        session(
            state,
            vec![],
            vec![
                event(
                    0,
                    5,
                    C::FundingEstimate {
                        account: A,
                        instrument: PERP_A,
                        rate: decimal("0.009"),
                    },
                ),
                event(
                    1,
                    10,
                    C::FundingEntitlement {
                        account: A,
                        instrument: PERP_A,
                        requested_lots: -10,
                        reference: decimal("100"),
                    },
                ),
                final_payment,
            ],
        )
    };
    let mut positive = build("0.001");
    let mut negative = build("-0.002");
    for carry in [&mut positive, &mut negative] {
        carry.advance_through(19).unwrap();
        assert_eq!(balance(carry, A, QUOTE).available, 100 * Q);
        assert_eq!(
            carry.carry_state().estimates[&(A, PERP_A)],
            (5, decimal("0.009"))
        );
        assert!(!carry.carry_state().entitlements[&event_id(1)].paid);
        assert_eq!(carry.finish_report().pending_events, 1);
    }
    same_finances(&positive, &negative);
    assert_eq!(positive.report, negative.report);
    positive.advance_through(20).unwrap();
    negative.advance_through(20).unwrap();
    assert_eq!(balance(&positive, A, QUOTE).available, 100_300_000);
    assert_eq!(balance(&negative, A, QUOTE).available, 99_400_000);
    assert_eq!(trace(&positive, 2).amount_count, 300_000);
    assert_eq!(trace(&negative, 2).amount_count, -600_000);
}

fn yield_opening() -> FinancialStateV1 {
    let mut state = opening(0, 0);
    state.balances.get_mut(&(A, RECEIPT)).unwrap().available = 10 * U;
    let base = state.balances.get_mut(&(A, BASE)).unwrap();
    base.available = 3_000_000; // .03 BASE, not .03 QUOTE.
    base.principal = 805_000_000; // 8.05 BASE liability.
    state.positions.insert(
        (A, HEDGE),
        FinancialPositionV1 {
            lots: -215,
            average_entry: 100.0,
            realized_native_count: 0,
        },
    );
    state
}

fn receipt_delta(carry: &CarrySessionV1, base_per_receipt: f64) -> f64 {
    let value = carry.valuation().unwrap();
    let base = value
        .exposures
        .iter()
        .find(|row| row.account == A && row.currency == BASE)
        .unwrap();
    let receipt = value
        .exposures
        .iter()
        .find(|row| row.account == A && row.currency == RECEIPT)
        .unwrap();
    base.net_actual
        + receipt.net_actual * base_per_receipt
        + value
            .positions
            .iter()
            .map(|row| row.multiplier_units)
            .sum::<f64>()
}

#[test]
fn distribution_payment_rebase_and_fixed_share_units_have_equal_economics() {
    let mut distribution = session(
        yield_opening(),
        vec![],
        vec![
            event(
                0,
                DAY,
                C::YieldAccrual {
                    holder: A,
                    asset: RECEIPT,
                    recipient: A,
                    reward: BASE,
                    per_unit: decimal("0.02"),
                    include_locked: false,
                    include_reserved: false,
                },
            ),
            event(
                1,
                2 * DAY,
                C::ClaimPayment {
                    claim: event_id(0),
                    count: 8_000_000,
                },
            ),
            event(
                2,
                3 * DAY,
                C::ClaimPayment {
                    claim: event_id(0),
                    count: 12_000_000,
                },
            ),
        ],
    );
    let mut rebase = session(
        yield_opening(),
        vec![],
        vec![event(
            0,
            DAY,
            C::Rebase {
                account: A,
                asset: RECEIPT,
                ratio: decimal("1.02"),
                include_locked: false,
            },
        )],
    );
    let mut share = session(
        yield_opening(),
        vec![],
        vec![
            event(
                0,
                DAY,
                C::ShareRatio {
                    asset: RECEIPT,
                    underlying: BASE,
                    ratio: decimal("1.02"),
                },
            ),
            event(
                1,
                2 * DAY,
                C::ShareRatio {
                    asset: RECEIPT,
                    underlying: BASE,
                    ratio: decimal("1.03"),
                },
            ),
        ],
    );
    nav(&distribution, 198.0);
    for carry in [&mut distribution, &mut rebase, &mut share] {
        carry.advance_through(DAY).unwrap();
        nav(carry, 218.0);
    }
    assert_eq!(balance(&distribution, A, BASE).receivable, 20_000_000);
    assert_eq!(balance(&distribution, A, BASE).available, 3_000_000);
    assert_eq!(balance(&rebase, A, RECEIPT).available, 1_020_000_000);
    assert_eq!(balance(&rebase, A, BASE).receivable, 0);
    assert_eq!(balance(&share, A, RECEIPT).available, 10 * U);
    assert_eq!(balance(&share, A, BASE).receivable, 0);
    near(receipt_delta(&distribution, 1.0), 0.03);
    near(receipt_delta(&rebase, 1.0), 0.03);
    near(receipt_delta(&share, 1.02), 0.03);
    distribution.advance_through(2 * DAY).unwrap();
    assert_eq!(balance(&distribution, A, BASE).available, 11_000_000);
    assert_eq!(balance(&distribution, A, BASE).receivable, 12_000_000);
    nav(&distribution, 218.0);
    distribution.advance_through(3 * DAY).unwrap();
    assert_eq!(balance(&distribution, A, BASE).available, 23_000_000);
    assert_eq!(balance(&distribution, A, BASE).receivable, 0);
    assert_eq!(distribution.carry_state().claims[&event_id(0)].remaining, 0);
    nav(&distribution, 218.0);
    near(receipt_delta(&distribution, 1.0), 0.03);
    share.advance_through(2 * DAY).unwrap();
    assert_eq!(
        share.carry_state().share_ratios[&RECEIPT].1,
        decimal("1.03")
    );
    assert_eq!(share.carry_state().share_ratios[&RECEIPT].2, 2 * DAY);
    nav(&share, 228.0);
    near(receipt_delta(&share, 1.03), 0.13);
}

fn redeem_request(sequence: u64, time: i64, capacity: i64, expires_at: i64) -> CarryEventV1 {
    event(
        sequence,
        time,
        C::RedeemRequest {
            account: A,
            asset: RECEIPT,
            output: BASE,
            count: 6 * U,
            ratio: decimal("1.02"),
            expires_at,
            capacity,
            minimum: U,
        },
    )
}

fn redemption_session(events: Vec<CarryEventV1>) -> CarrySessionV1 {
    let mut state = opening(0, 0);
    state.balances.get_mut(&(A, RECEIPT)).unwrap().available = 10 * U;
    let mut request = request(state, vec![], FinancialRetentionV1::Audit);
    request.valuation.fx_to_reporting[2] = Some(price(102.0));
    CarrySessionV1::new(request, bundle(events)).unwrap()
}

#[test]
fn redemption_partial_accept_payment_cancel_preserves_pending_nav_not_spendability() {
    // Zero-fee variant: 6 receipts -> 6.12 BASE, not the fixture's net-fee6.10.
    let mut carry = redemption_session(vec![
        redeem_request(0, 10, 4 * U, 100),
        event(
            1,
            20,
            C::RedeemAccept {
                request: event_id(0),
                input_count: 4 * U,
            },
        ),
        event(
            2,
            25,
            C::TransferRequest {
                from: A,
                to: B,
                currency: BASE,
                count: U,
            },
        ),
        event(
            3,
            30,
            C::RedeemPayment {
                request: event_id(0),
                output_count: 2 * U,
            },
        ),
        event(
            4,
            40,
            C::RedeemCancel {
                request: event_id(0),
            },
        ),
        event(
            5,
            50,
            C::RedeemAccept {
                request: event_id(0),
                input_count: U,
            },
        ),
    ]);
    carry.advance_through(10).unwrap();
    assert_eq!(
        balance(&carry, A, RECEIPT).fields(),
        [4 * U, 0, 6 * U, 0, 0, 0, 0]
    );
    assert_eq!(liquidity(&carry, A, BASE).available, 0);
    nav(&carry, 1_020.0);
    carry.advance_through(20).unwrap();
    assert_eq!(
        balance(&carry, A, RECEIPT).fields(),
        [4 * U, 0, 2 * U, 0, 0, 0, 0]
    );
    assert_eq!(balance(&carry, A, BASE).receivable, 408_000_000);
    nav(&carry, 1_020.0); // Locked receipt and replacement claim are disjoint.
    carry.advance_through(30).unwrap();
    assert_eq!(trace(&carry, 2).disposition, CarryDispositionV1::Rejected);
    assert_eq!(balance(&carry, B, BASE).available, 0);
    assert_eq!(
        balance(&carry, A, BASE).fields(),
        [2 * U, 0, 0, 0, 0, 208_000_000, 0]
    );
    nav(&carry, 1_020.0);
    carry.advance_through(50).unwrap();
    assert_eq!(balance(&carry, A, RECEIPT).available, 6 * U);
    assert_eq!(balance(&carry, A, RECEIPT).locked, 0);
    let redemption = &carry.carry_state().redemptions[&event_id(0)];
    assert!(redemption.canceled);
    assert_eq!(
        (redemption.locked, redemption.pending, redemption.paid),
        (0, 208_000_000, 2 * U)
    );
    assert_eq!(trace(&carry, 5).disposition, CarryDispositionV1::Rejected);
    assert_eq!(carry.account().operation_count(), 4);
    assert!(!carry.finish_report().outstanding.is_empty());
    assert_eq!(carry.finish_report().pending_events, 0);
    nav(&carry, 1_020.0);
}

#[test]
fn redemption_capacity_and_expired_acceptance_leave_lock_until_explicit_cancel() {
    let mut carry = redemption_session(vec![
        redeem_request(0, 10, 4 * U, 20),
        event(
            1,
            15,
            C::RedeemAccept {
                request: event_id(0),
                input_count: 5 * U,
            },
        ),
        event(
            2,
            21,
            C::RedeemAccept {
                request: event_id(0),
                input_count: 4 * U,
            },
        ),
        event(
            3,
            30,
            C::RedeemCancel {
                request: event_id(0),
            },
        ),
    ]);
    carry.advance_through(21).unwrap();
    assert_eq!(trace(&carry, 1).disposition, CarryDispositionV1::Rejected);
    assert_eq!(trace(&carry, 2).disposition, CarryDispositionV1::Rejected);
    assert_eq!(balance(&carry, A, RECEIPT).locked, 6 * U);
    assert_eq!(balance(&carry, A, BASE).receivable, 0);
    assert_eq!(
        carry.carry_state().redemptions[&event_id(0)].capacity_remaining,
        4 * U
    );
    nav(&carry, 1_020.0);
    carry.advance_through(30).unwrap();
    assert_eq!(balance(&carry, A, RECEIPT).available, 10 * U);
    assert_eq!(balance(&carry, A, RECEIPT).locked, 0);
    assert_eq!(carry.account().operation_count(), 2);
}

#[test]
fn transfer_claim_partial_credit_refund_and_withdrawal_block_do_not_reuse_money() {
    // Rename the fixture's price1 transfer unit to QUOTE. Request38 net plus
    // actual fee2 consumes gross40; the native API does not net fees from claims.
    let mut submit = event(
        0,
        10,
        C::TransferRequest {
            from: A,
            to: B,
            currency: QUOTE,
            count: 38 * Q,
        },
    );
    submit.fees.push(FinancialFeeV1 {
        currency: QUOTE,
        count: 2 * Q,
        source_id: 90_001,
    });
    let mut carry = session(
        opening(100 * Q, 0),
        vec![],
        vec![
            submit,
            event(
                1,
                20,
                C::TransferCredit {
                    request: event_id(0),
                    count: 15 * Q,
                },
            ),
            event(
                2,
                30,
                C::WithdrawalPermission {
                    account: A,
                    currency: QUOTE,
                    enabled: false,
                },
            ),
            event(
                3,
                40,
                C::TransferRequest {
                    from: A,
                    to: B,
                    currency: QUOTE,
                    count: Q,
                },
            ),
            event(
                4,
                50,
                C::TransferRequest {
                    from: B,
                    to: A,
                    currency: QUOTE,
                    count: 20 * Q,
                },
            ),
            event(
                5,
                60,
                C::TransferReturn {
                    request: event_id(0),
                    count: 23 * Q,
                },
            ),
        ],
    );
    carry.advance_through(10).unwrap();
    assert_eq!(
        balance(&carry, A, QUOTE).fields(),
        [60 * Q, 0, 0, 0, 0, 38 * Q, 0]
    );
    assert_eq!(balance(&carry, B, QUOTE).available, 0);
    nav(&carry, 98.0);
    carry.advance_through(20).unwrap();
    assert_eq!(balance(&carry, A, QUOTE).receivable, 23 * Q);
    assert_eq!(balance(&carry, B, QUOTE).available, 15 * Q);
    assert_eq!(
        carry.account().state().transfer_claims[&event_id(0)]
            .amount
            .count,
        23 * Q
    );
    nav(&carry, 98.0);
    carry.advance_through(50).unwrap();
    assert_eq!(trace(&carry, 3).disposition, CarryDispositionV1::Rejected);
    assert_eq!(trace(&carry, 4).disposition, CarryDispositionV1::Rejected);
    assert_eq!(carry.report.rejected, 2);
    assert_eq!(balance(&carry, B, QUOTE).available, 15 * Q);
    carry.advance_through(60).unwrap();
    assert_eq!(balance(&carry, A, QUOTE).available, 83 * Q);
    assert_eq!(balance(&carry, A, QUOTE).receivable, 0);
    assert!(carry.account().state().transfer_claims.is_empty());
    assert_eq!(carry.account().operation_count(), 4);
    nav(&carry, 98.0); // Failure refunded only23; fee2 was paid exactly once.
}

fn checkpoint_packet(retention: FinancialRetentionV1) -> CarrySessionV1 {
    let mut state = opening(150 * Q, 100 * Q);
    state.balances.get_mut(&(A, RECEIPT)).unwrap().available = 10 * U;
    let mut request = request(state, vec![], retention);
    request.valuation.fx_to_reporting[2] = Some(price(102.0));
    CarrySessionV1::new(
        request,
        bundle(vec![
            terms_event(0, 0, terms("0.001", 0)),
            redeem_request(1, DAY / 2, 6 * U, 10 * DAY),
            event(
                2,
                DAY / 2 + 1,
                C::RedeemAccept {
                    request: event_id(1),
                    input_count: 6 * U,
                },
            ),
            accrue(3, DAY, false),
            repay(4, DAY + 1, 100_000),
            event(
                5,
                2 * DAY,
                C::RedeemPayment {
                    request: event_id(1),
                    output_count: 2 * U,
                },
            ),
        ]),
    )
    .unwrap()
}

#[test]
fn checkpoints_before_accrual_after_accrual_and_pending_redemption_match_one_shot() {
    let mut one_shot = checkpoint_packet(FinancialRetentionV1::Audit);
    one_shot.advance_through(2 * DAY).unwrap();
    assert_eq!(
        balance(&one_shot, A, QUOTE).fields(),
        [149_900_000, 0, 0, 100 * Q, 0, 0, 0]
    );
    assert_eq!(
        balance(&one_shot, A, BASE).fields(),
        [2 * U, 0, 0, 0, 0, 412_000_000, 0]
    );
    assert_eq!(one_shot.account().operation_count(), 5);
    nav(&one_shot, 1_069.9);
    for cutoff in [0, DAY / 2 + 1, DAY] {
        let mut prefix = checkpoint_packet(FinancialRetentionV1::Audit);
        prefix.advance_through(cutoff).unwrap();
        let before = prefix.account().state().clone();
        if cutoff == DAY {
            assert_eq!(balance(&prefix, A, QUOTE).interest, 100_000);
            assert_eq!(balance(&prefix, A, QUOTE).available, 150 * Q);
        }
        if cutoff == DAY / 2 + 1 {
            assert_eq!(balance(&prefix, A, BASE).receivable, 612_000_000);
            assert_eq!(balance(&prefix, A, BASE).available, 0);
        }
        let mut restored = prefix.checkpoint().unwrap();
        restored.advance_through(2 * DAY).unwrap();
        assert_eq!(prefix.account().state(), &before); // Fork cannot mutate parent.
        prefix.advance_through(2 * DAY).unwrap();
        same_finances(&restored, &one_shot);
        same_finances(&prefix, &one_shot);
        assert_eq!(restored.account().postings(), one_shot.account().postings());
        assert_eq!(restored.finish_report(), one_shot.finish_report());
        assert_eq!(prefix.finish_report(), one_shot.finish_report());
    }
}

#[test]
fn score_and_audit_retention_keep_identical_financial_and_liquidity_results() {
    let mut score = checkpoint_packet(FinancialRetentionV1::Score);
    let mut audit = checkpoint_packet(FinancialRetentionV1::Audit);
    score.advance_through(2 * DAY).unwrap();
    audit.advance_through(2 * DAY).unwrap();
    same_finances(&score, &audit);
    assert!(score.report.trace.is_empty());
    assert_eq!(audit.report.trace.len(), 6);
    assert!(score.account().postings().is_empty());
    assert!(!audit.account().postings().is_empty());
    let score_report = score.finish_report();
    let audit_report = audit.finish_report();
    assert_eq!(score_report.visited, audit_report.visited);
    assert_eq!(score_report.outstanding, audit_report.outstanding);
    assert_eq!(score_report.pending_events, audit_report.pending_events);
    assert_eq!(score_report.last_event, audit_report.last_event);
    nav(&score, 1_069.9);
}

#[test]
fn future_rate_ratio_and_financial_fill_mutations_leave_same_replay_prefix() {
    let build = |future_rate: &str, future_ratio: &str, future_lots: i64| {
        let mut state = opening(150 * Q, 100 * Q);
        state.balances.get_mut(&(A, RECEIPT)).unwrap().available = 10 * U;
        let fill = operation(
            1,
            3 * DAY,
            F::PositionFill {
                account: A,
                instrument: PERP_A,
                lots: future_lots,
                price: decimal("100"),
            },
        );
        session(
            state,
            vec![fill],
            vec![
                terms_event(0, 0, terms("0.001", 0)),
                event(
                    1,
                    0,
                    C::ShareRatio {
                        asset: RECEIPT,
                        underlying: BASE,
                        ratio: decimal("1"),
                    },
                ),
                accrue(2, DAY, false),
                terms_event(3, 2 * DAY, terms(future_rate, 2 * DAY)),
                event(
                    4,
                    2 * DAY,
                    C::ShareRatio {
                        asset: RECEIPT,
                        underlying: BASE,
                        ratio: decimal(future_ratio),
                    },
                ),
                accrue(5, 3 * DAY, false),
            ],
        )
    };
    let mut left = build("0.002", "1.02", -3);
    let mut right = build("0.009", "1.50", -10);
    left.advance_through(DAY).unwrap();
    right.advance_through(DAY).unwrap();
    same_finances(&left, &right);
    assert_eq!(left.report, right.report);
    assert_eq!(left.finish_report().pending_events, 4); // Three carry rows + one fill.
    assert_eq!(balance(&left, A, QUOTE).interest, 100_000);
    assert_eq!(left.carry_state().share_ratios[&RECEIPT].1, decimal("1"));
    assert!(left.account().state().positions.is_empty());
    nav(&left, 1_049.9);
    left.advance_through(3 * DAY).unwrap();
    right.advance_through(3 * DAY).unwrap();
    assert_eq!(balance(&left, A, QUOTE).interest, 400_000);
    assert_eq!(balance(&right, A, QUOTE).interest, 1_100_000);
    assert_eq!(left.account().state().positions[&(A, PERP_A)].lots, -3);
    assert_eq!(right.account().state().positions[&(A, PERP_A)].lots, -10);
    nav(&left, 1_069.6);
    nav(&right, 1_548.9);
}

#[test]
fn locked_rebase_must_not_strand_units_when_redemption_is_canceled() {
    // include_locked=true explicitly transforms the locked receipt units. A
    // runtime accepting this profile must transform the lifecycle quantity too.
    let mut state = opening(0, 0);
    state.balances.get_mut(&(A, RECEIPT)).unwrap().available = 10 * U;
    let mut carry = session(
        state,
        vec![],
        vec![
            redeem_request(0, 10, 6 * U, 100),
            event(
                1,
                20,
                C::Rebase {
                    account: A,
                    asset: RECEIPT,
                    ratio: decimal("1.02"),
                    include_locked: true,
                },
            ),
            event(
                2,
                30,
                C::RedeemCancel {
                    request: event_id(0),
                },
            ),
        ],
    );
    carry.advance_through(20).unwrap();
    assert_eq!(balance(&carry, A, RECEIPT).available, 408_000_000);
    assert_eq!(balance(&carry, A, RECEIPT).locked, 612_000_000);
    // Known source-review concern: InventoryTransform alone leaves metadata6.0.
    assert_eq!(
        carry.carry_state().redemptions[&event_id(0)].locked,
        612_000_000,
        "locked lifecycle quantity must match the accepted rebase before cancel"
    );
    carry.advance_through(30).unwrap();
    assert_eq!(balance(&carry, A, RECEIPT).available, 1_020_000_000);
    assert_eq!(balance(&carry, A, RECEIPT).locked, 0);
    assert_eq!(carry.carry_state().redemptions[&event_id(0)].locked, 0);
    assert!(carry.finish_report().outstanding.is_empty());
    nav(&carry, 1_020.0);
}
