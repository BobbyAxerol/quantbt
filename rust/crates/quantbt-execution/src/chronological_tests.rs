//! Pure preparation checks and tiny RAW-step witnesses for the V2 owner.

use super::*;
use crate::{ExecutionContractV1, NativeExecutionTemplateV1};
use quantbt_domain::enums::{ActivationPolicy, CommandAction, OrderType, Side, TimeInForce};
use quantbt_engine::session::chronology::{
    CHRONOLOGICAL_CONTRACT_CODE_V1, ChronologyPhaseV1, ChronologyRecordV1,
};
use quantbt_engine::{
    CODE_WIDTH, EVENT_EXPIRE, EVENT_FILL, EVENT_REJECT, FullStepResult, LIQ_INTRABAR, LIQ_NONE,
    OUTPUT_ALL, VALUE_WIDTH,
};

type Command = ([i64; CODE_WIDTH], [f64; VALUE_WIDTH], i64);
type MarketMutation = (&'static str, fn(&mut FullMarketData));

// These are the RAW compatibility statuses, not the domain OrderStatus values.
const RAW_STATUS_FILLED: i64 = 1;
const RAW_STATUS_CANCELED: i64 = 2;

fn market(bars: &[[f64; 4]]) -> FullMarketData {
    FullMarketData::new(
        (1..=bars.len() as i64).map(|bar| bar * 10).collect(),
        bars.iter().map(|bar| bar[0]).collect(),
        bars.iter().map(|bar| bar[1]).collect(),
        bars.iter().map(|bar| bar[2]).collect(),
        bars.iter().map(|bar| bar[3]).collect(),
        vec![1.0; bars.len()],
        vec![0.0; bars.len()],
        vec![false; bars.len()],
        1,
    )
    .unwrap()
}

fn profile(count: usize, path: ModeledPathV1) -> ChronologicalOHLCV1 {
    ChronologicalOHLCV1::new((0..count as i64).map(|bar| bar * 10).collect(), path)
}

fn instruments() -> InstrumentTableV1 {
    InstrumentTableV1::sequential(vec![1.0], vec![2.0], vec![0.0004]).unwrap()
}

fn account() -> AccountModelV1 {
    AccountModelV1::new(1000.0, 0.005, 0.0, true).unwrap()
}

fn prepare(
    data: Arc<FullMarketData>,
    clock: ChronologicalOHLCV1,
) -> Result<NativeChronologicalTemplateV2, String> {
    NativeChronologicalTemplateV2::new(data, instruments(), account(), clock, vec![0.0])
}

fn template(bars: &[[f64; 4]], path: ModeledPathV1) -> NativeChronologicalTemplateV2 {
    prepare(Arc::new(market(bars)), profile(bars.len(), path)).unwrap()
}

fn close(actual: f64, expected: f64) {
    assert!(
        (actual - expected).abs() < 1e-9,
        "actual={actual}, expected={expected}"
    );
}

fn place(id: i64, side: Side, quantity: f64) -> Command {
    let mut code = [0; CODE_WIDTH];
    code[0] = CommandAction::Place as i64;
    code[2] = side as i64;
    code[3] = OrderType::Market as i64;
    code[4] = TimeInForce::Gtc as i64;
    code[6] = id;
    code[7] = -1;
    code[8] = -1;
    code[9] = -1;
    code[10] = -1;
    code[11] = ActivationPolicy::Immediate as i64;
    let mut value = [0.0; VALUE_WIDTH];
    value[0] = quantity;
    (code, value, -1)
}

fn reduce(mut command: Command) -> Command {
    command.0[5] = 1;
    command
}

fn opposite(side: Side) -> Side {
    match side {
        Side::Buy => Side::Sell,
        Side::Sell => Side::Buy,
    }
}

fn step(owner: &mut FullSession, bar: usize, commands: &[Command]) -> FullStepResult {
    let codes: Vec<_> = commands.iter().flat_map(|row| row.0).collect();
    let values: Vec<_> = commands.iter().flat_map(|row| row.1).collect();
    let expiry_ns: Vec<_> = commands.iter().map(|row| row.2).collect();
    let result = owner
        .step_with_mask(bar, &codes, &values, &expiry_ns, commands.len(), OUTPUT_ALL)
        .unwrap();
    owner.validate_lifecycle_indexes().unwrap();
    result
}

fn assert_fill(result: &FullStepResult, id: i64, side: Side, qty: f64, price: f64, fee: f64) {
    assert_eq!(result.fill_count, 1);
    assert_eq!(result.fills.len(), 1);
    assert_eq!(&result.fills[0][..3], &[id as f64, 0.0, side as i64 as f64]);
    close(result.fills[0][3], qty);
    close(result.fills[0][4], price);
    close(result.fills[0][5], fee);
    close(result.fee, fee);
    assert_eq!(result.rejected_count, 0);
    assert!(result.events.iter().any(|event| {
        event[0] == EVENT_FILL && event[1] == RAW_STATUS_FILLED && event[2] == id
    }));
}

fn assert_same_step(actual: &FullStepResult, expected: &FullStepResult) {
    assert_eq!(actual.positions, expected.positions);
    assert_eq!(actual.fills, expected.fills);
    assert_eq!(actual.events, expected.events);
    assert_eq!(actual.active_orders, expected.active_orders);
    assert_eq!(
        (
            actual.equity,
            actual.fee,
            actual.turnover,
            actual.funding,
            actual.initial_margin,
            actual.maintenance_margin,
        ),
        (
            expected.equity,
            expected.fee,
            expected.turnover,
            expected.funding,
            expected.initial_margin,
            expected.maintenance_margin,
        )
    );
    assert_eq!(
        (
            actual.liquidated,
            actual.liquidation_bar,
            actual.liquidation_reason
        ),
        (
            expected.liquidated,
            expected.liquidation_bar,
            expected.liquidation_reason
        )
    );
    assert_eq!(
        (
            actual.rejected_count,
            actual.canceled_count,
            actual.canceled_event_count,
            actual.fill_count,
            actual.event_count,
            actual.replace_count,
        ),
        (
            expected.rejected_count,
            expected.canceled_count,
            expected.canceled_event_count,
            expected.fill_count,
            expected.event_count,
            expected.replace_count,
        )
    );
}

fn round_trip(prepared: &NativeChronologicalTemplateV2, side: Side) -> Vec<FullStepResult> {
    let mut owner = prepared.fresh_session().unwrap();
    vec![
        step(&mut owner, 0, &[]),
        step(&mut owner, 1, &[place(1, side, 19.0)]),
        step(&mut owner, 2, &[reduce(place(2, opposite(side), 19.0))]),
    ]
}

#[test]
fn v2_windows_share_storage_and_use_local_nested_source_ranges() {
    let data = Arc::new(market(&[[100.0; 4]; 6]));
    let clock = profile(6, ModeledPathV1::OLHC);
    let prepared = prepare(Arc::clone(&data), clock.clone()).unwrap();
    let window = prepared.window(1, 5).unwrap();
    let nested = window.window(1, 3).unwrap();
    let direct = NativeChronologicalTemplateV2::new_window(
        Arc::clone(&data),
        2,
        4,
        instruments(),
        account(),
        clock.window(2, 4).unwrap(),
        vec![0.0],
    )
    .unwrap();

    assert_eq!(prepared.market_range(), (0, 6));
    assert_eq!(window.market_range(), (1, 5));
    assert_eq!(nested.market_range(), (2, 4));
    assert_eq!(nested.bar_count(), 2);
    assert_eq!(nested.profile().opening_ns(), &[20, 30]);
    assert_eq!(nested.profile().path(), ModeledPathV1::OLHC);
    assert_eq!(nested.profile(), direct.profile());
    assert_eq!(nested.fingerprint(), direct.fingerprint());
    assert_eq!(nested.account(), account());
    assert_eq!(nested.instruments(), &instruments());
    assert_eq!(nested.minimum_notionals(), &[0.0]);
    assert_eq!(
        prepared.profile().opening_ns().as_ptr(),
        clock.opening_ns().as_ptr()
    );
    for view in [&prepared, &window, &nested] {
        assert!(Arc::ptr_eq(view.market(), &data));
        assert!(std::ptr::eq(view.instruments(), prepared.instruments()));
        assert_eq!(
            view.minimum_notionals().as_ptr(),
            prepared.minimum_notionals().as_ptr()
        );
        assert_eq!(
            view.profile().opening_ns().as_ptr(),
            clock.opening_ns()[view.market_range().0..].as_ptr()
        );
        assert_eq!(view.policy_fingerprint(), prepared.policy_fingerprint());
    }
    let cloned = nested.clone();
    assert!(Arc::ptr_eq(cloned.market(), nested.market()));
    assert!(std::ptr::eq(cloned.instruments(), nested.instruments()));
    assert_eq!(
        cloned.minimum_notionals().as_ptr(),
        nested.minimum_notionals().as_ptr()
    );
    assert_eq!(
        cloned.profile().opening_ns().as_ptr(),
        nested.profile().opening_ns().as_ptr()
    );
    assert!(std::ptr::eq(cloned.profile(), nested.profile()));
    assert_eq!(cloned.fingerprint(), nested.fingerprint());
    assert_ne!(prepared.fingerprint(), window.fingerprint());
    assert_ne!(window.fingerprint(), nested.fingerprint());

    // Equal visible contents do not imply the same absolute source provenance.
    let rebased = prepare(
        Arc::new(data.window(2, 4).unwrap()),
        clock.window(2, 4).unwrap(),
    )
    .unwrap();
    assert_eq!(rebased.profile(), nested.profile());
    assert_eq!(rebased.policy_fingerprint(), nested.policy_fingerprint());
    assert_ne!(rebased.fingerprint(), nested.fingerprint());
    assert_eq!(nested.fingerprint_hex().len(), 64);
}

#[test]
fn v2_clock_views_compare_visible_contents_and_reject_invalid_local_ranges() {
    let clock = profile(6, ModeledPathV1::OHLC);
    let nested = clock.window(1, 5).unwrap().window(1, 3).unwrap();
    assert_eq!(
        nested,
        ChronologicalOHLCV1::new(vec![20, 30], ModeledPathV1::OHLC)
    );
    assert_ne!(
        nested,
        ChronologicalOHLCV1::new(vec![20, 30], ModeledPathV1::OLHC)
    );
    assert_eq!(
        nested.opening_ns().as_ptr(),
        clock.opening_ns()[2..].as_ptr()
    );
    let prepared = template(&[[100.0; 4]; 6], ModeledPathV1::OHLC)
        .window(1, 5)
        .unwrap();
    for (start, end) in [
        (0, 0),
        (2, 2),
        (3, 2),
        (0, 5),
        (4, 5),
        (0, usize::MAX),
        (usize::MAX, usize::MAX),
    ] {
        assert!(
            prepared.window(start, end).is_err(),
            "template range {start}..{end}"
        );
        assert!(
            clock.window(1, 5).unwrap().window(start, end).is_err(),
            "clock range {start}..{end}"
        );
    }
}

#[test]
fn v2_identity_covers_interior_clocks_and_every_visible_market_field() {
    let data = market(&[[100.0, 110.0, 90.0, 100.0]; 4]);
    let clock = profile(4, ModeledPathV1::OHLC);
    let baseline = prepare(Arc::new(data.clone()), clock.clone()).unwrap();
    let same = prepare(Arc::new(data.clone()), clock.clone()).unwrap();
    assert_eq!(baseline.fingerprint(), same.fingerprint());

    let mut openings = clock.opening_ns().to_vec();
    openings[1] += 1;
    let changed = prepare(
        Arc::new(data.clone()),
        ChronologicalOHLCV1::new(openings, clock.path()),
    )
    .unwrap();
    assert_eq!(changed.policy_fingerprint(), baseline.policy_fingerprint());
    assert_ne!(changed.fingerprint(), baseline.fingerprint());

    let mutations: [MarketMutation; 8] = [
        ("interior close clock", |m| m.timestamps_ns[1] -= 1),
        ("open", |m| m.opens[1] = 101.0),
        ("high", |m| m.highs[1] = 111.0),
        ("low", |m| m.lows[1] = 89.0),
        ("close", |m| m.closes[1] = 101.0),
        ("volume", |m| m.volumes[1] = 2.0),
        ("funding rate", |m| m.funding[1] = 0.001),
        ("funding mask", |m| m.funding_mask[1] = true),
    ];
    for (name, mutate) in mutations {
        let mut changed = data.clone();
        mutate(&mut changed);
        let changed = prepare(Arc::new(changed), clock.clone()).unwrap();
        assert_eq!(
            changed.policy_fingerprint(),
            baseline.policy_fingerprint(),
            "{name}"
        );
        assert_ne!(changed.fingerprint(), baseline.fingerprint(), "{name}");
    }
}

#[test]
fn v2_policy_and_view_identity_cover_path_account_instruments_and_minima() {
    let data = Arc::new(market(&[[100.0; 4]; 4]));
    let clock = profile(4, ModeledPathV1::OHLC);
    let baseline = prepare(Arc::clone(&data), clock.clone()).unwrap();
    let accounts = [
        AccountModelV1 {
            initial_capital: 1001.0,
            ..account()
        },
        AccountModelV1 {
            maintenance_ratio: 0.006,
            ..account()
        },
        AccountModelV1 {
            slippage_rate: 0.001,
            ..account()
        },
        AccountModelV1 {
            use_funding: false,
            ..account()
        },
    ];
    for changed_account in accounts {
        let changed = NativeChronologicalTemplateV2::new(
            Arc::clone(&data),
            instruments(),
            changed_account,
            clock.clone(),
            vec![0.0],
        )
        .unwrap();
        assert_ne!(changed.policy_fingerprint(), baseline.policy_fingerprint());
        assert_ne!(changed.fingerprint(), baseline.fingerprint());
    }
    for (multiplier, leverage, fee) in [(2.0, 2.0, 0.0004), (1.0, 3.0, 0.0004), (1.0, 2.0, 0.0005)]
    {
        let changed = NativeChronologicalTemplateV2::new(
            Arc::clone(&data),
            InstrumentTableV1::sequential(vec![multiplier], vec![leverage], vec![fee]).unwrap(),
            account(),
            clock.clone(),
            vec![0.0],
        )
        .unwrap();
        assert_ne!(changed.policy_fingerprint(), baseline.policy_fingerprint());
        assert_ne!(changed.fingerprint(), baseline.fingerprint());
    }
    for (path, minimum) in [(ModeledPathV1::OLHC, 0.0), (ModeledPathV1::OHLC, 1.0)] {
        let changed = NativeChronologicalTemplateV2::new(
            Arc::clone(&data),
            instruments(),
            account(),
            profile(4, path),
            vec![minimum],
        )
        .unwrap();
        assert_ne!(changed.policy_fingerprint(), baseline.policy_fingerprint());
        assert_ne!(changed.fingerprint(), baseline.fingerprint());
    }
    assert_ne!(baseline.policy_fingerprint(), baseline.fingerprint());
}

#[test]
fn v2_constructor_rejects_malformed_accounts_minima_instruments_and_ranges() {
    let data = Arc::new(market(&[[100.0; 4]; 4]));
    let clock = profile(4, ModeledPathV1::OHLC);
    for value in [f64::NAN, f64::INFINITY, f64::NEG_INFINITY, -1.0] {
        for malformed in [
            AccountModelV1 {
                initial_capital: value,
                ..account()
            },
            AccountModelV1 {
                maintenance_ratio: value,
                ..account()
            },
            AccountModelV1 {
                slippage_rate: value,
                ..account()
            },
        ] {
            assert!(
                NativeChronologicalTemplateV2::new(
                    Arc::clone(&data),
                    instruments(),
                    malformed,
                    clock.clone(),
                    vec![0.0],
                )
                .is_err()
            );
        }
    }
    for malformed in [
        AccountModelV1 {
            initial_capital: 0.0,
            ..account()
        },
        AccountModelV1 {
            slippage_rate: 1.0,
            ..account()
        },
        AccountModelV1 {
            slippage_rate: f64::MAX,
            ..account()
        },
    ] {
        assert!(
            NativeChronologicalTemplateV2::new(
                Arc::clone(&data),
                instruments(),
                malformed,
                clock.clone(),
                vec![0.0],
            )
            .is_err()
        );
    }
    for minima in [
        vec![],
        vec![0.0, 0.0],
        vec![-1.0],
        vec![f64::NAN],
        vec![f64::INFINITY],
        vec![f64::NEG_INFINITY],
    ] {
        assert!(
            NativeChronologicalTemplateV2::new(
                Arc::clone(&data),
                instruments(),
                account(),
                clock.clone(),
                minima,
            )
            .is_err()
        );
    }
    let mismatched =
        InstrumentTableV1::sequential(vec![1.0; 2], vec![2.0; 2], vec![0.0004; 2]).unwrap();
    assert!(
        NativeChronologicalTemplateV2::new(
            Arc::clone(&data),
            mismatched,
            account(),
            clock.clone(),
            vec![0.0],
        )
        .is_err()
    );
    assert!(
        NativeChronologicalTemplateV2::new_window(
            Arc::clone(&data),
            1,
            3,
            instruments(),
            account(),
            clock.clone(),
            vec![0.0],
        )
        .is_err()
    );
    let mut overflow = (*data).clone();
    overflow.n_bars = usize::MAX;
    overflow.n_symbols = 2;
    assert!(
        NativeChronologicalTemplateV2::new_window(
            Arc::new(overflow),
            0,
            1,
            InstrumentTableV1::sequential(vec![1.0; 2], vec![2.0; 2], vec![0.0004; 2]).unwrap(),
            account(),
            profile(1, ModeledPathV1::OHLC),
            vec![0.0; 2],
        )
        .is_err()
    );
    for (start, end) in [
        (0, 0),
        (2, 2),
        (3, 2),
        (0, 5),
        (4, 5),
        (0, usize::MAX),
        (usize::MAX, usize::MAX),
    ] {
        assert!(
            NativeChronologicalTemplateV2::new_window(
                Arc::clone(&data),
                start,
                end,
                instruments(),
                account(),
                clock.clone(),
                vec![0.0],
            )
            .is_err(),
            "source range {start}..{end}"
        );
    }
}

#[test]
fn v2_constructor_rejects_malformed_clocks_ohlc_funding_volumes_and_shapes() {
    let data = market(&[[100.0; 4]; 4]);
    for openings in [
        vec![],
        vec![0],
        vec![0; 5],
        vec![i64::MIN, 10, 20, 30],
        vec![0, 20, 20, 30],
        vec![0, 10, 19, 30],
    ] {
        assert!(
            prepare(
                Arc::new(data.clone()),
                ChronologicalOHLCV1::new(openings.clone(), ModeledPathV1::OHLC),
            )
            .is_err(),
            "openings {openings:?}"
        );
    }
    let mutations: [MarketMutation; 8] = [
        ("duplicate close", |m| m.timestamps_ns[1] = 10),
        ("reversed close", |m| m.timestamps_ns[1] = 9),
        ("missing open", |m| {
            m.opens = vec![100.0; 3].into_boxed_slice()
        }),
        ("missing close clock", |m| {
            m.timestamps_ns = vec![10; 3].into_boxed_slice()
        }),
        ("missing volume", |m| {
            m.volumes = vec![1.0; 3].into_boxed_slice()
        }),
        ("missing funding", |m| {
            m.funding = vec![0.0; 3].into_boxed_slice()
        }),
        ("missing funding mask", |m| {
            m.funding_mask = vec![false; 3].into_boxed_slice()
        }),
        ("invalid envelope", |m| {
            m.highs[1] = 99.0;
            m.lows[1] = 101.0;
        }),
    ];
    for (name, mutate) in mutations {
        let mut malformed = data.clone();
        mutate(&mut malformed);
        assert!(
            prepare(Arc::new(malformed), profile(4, ModeledPathV1::OHLC)).is_err(),
            "{name}"
        );
    }
    for value in [f64::NAN, f64::INFINITY, f64::NEG_INFINITY, 0.0, -1.0] {
        for field in 0..4 {
            let mut malformed = data.clone();
            match field {
                0 => malformed.opens[1] = value,
                1 => malformed.highs[1] = value,
                2 => malformed.lows[1] = value,
                _ => malformed.closes[1] = value,
            }
            assert!(
                prepare(Arc::new(malformed), profile(4, ModeledPathV1::OHLC)).is_err(),
                "OHLC field {field}, {value}"
            );
        }
    }
    for value in [f64::NAN, f64::INFINITY, f64::NEG_INFINITY] {
        let mut malformed = data.clone();
        malformed.funding[1] = value;
        assert!(prepare(Arc::new(malformed), profile(4, ModeledPathV1::OHLC)).is_err());
    }
    for value in [f64::NAN, f64::INFINITY, f64::NEG_INFINITY, -1.0] {
        let mut malformed = data.clone();
        malformed.volumes[1] = value;
        assert!(prepare(Arc::new(malformed), profile(4, ModeledPathV1::OHLC)).is_err());
    }
    let mut zero_volume = data;
    zero_volume.volumes.fill(0.0);
    assert!(prepare(Arc::new(zero_volume), profile(4, ModeledPathV1::OHLC)).is_ok());
}

#[test]
fn v2_outside_view_mutations_cannot_change_admission_identity_or_prior_financial_facts() {
    let data = market(&[[100.0; 4]; 6]);
    let clock = profile(6, ModeledPathV1::OHLC);
    let make_view = |data, clock| {
        NativeChronologicalTemplateV2::new_window(
            Arc::new(data),
            1,
            4,
            instruments(),
            account(),
            clock,
            vec![0.0],
        )
    };
    let baseline = make_view(data.clone(), clock.window(1, 4).unwrap()).unwrap();
    let expected = round_trip(&baseline, Side::Buy);
    close(expected[2].equity, 998.48);
    let mutations: [MarketMutation; 9] = [
        ("past OHLC", |m| {
            m.opens[0] = 1.0;
            m.highs[0] = 2.0;
            m.lows[0] = 0.5;
            m.closes[0] = 1.0;
        }),
        ("future OHLC", |m| {
            m.opens[5] = 500.0;
            m.highs[5] = 600.0;
            m.lows[5] = 400.0;
            m.closes[5] = 500.0;
        }),
        ("invalid future OHLC", |m| {
            m.opens[5] = f64::NAN;
            m.highs[5] = -1.0;
        }),
        ("invalid past OHLC", |m| m.closes[0] = f64::INFINITY),
        ("invalid future funding", |m| {
            m.funding[5] = f64::NAN;
            m.funding_mask[5] = true;
        }),
        ("past funding", |m| {
            m.funding[0] = 0.5;
            m.funding_mask[0] = true;
        }),
        ("future volume NaN", |m| m.volumes[5] = f64::NAN),
        ("past volume NaN", |m| m.volumes[0] = f64::NAN),
        ("outside close clocks", |m| {
            m.timestamps_ns[0] = i64::MAX;
            m.timestamps_ns[5] = i64::MIN;
        }),
    ];
    for (name, mutate) in mutations {
        let mut changed = data.clone();
        mutate(&mut changed);
        let mut openings = clock.opening_ns().to_vec();
        openings[0] = i64::MIN;
        openings[5] = i64::MIN;
        let selected_clock = ChronologicalOHLCV1::new(openings, clock.path())
            .window(1, 4)
            .unwrap();
        let changed =
            make_view(changed, selected_clock).unwrap_or_else(|error| panic!("{name}: {error}"));
        assert_eq!(changed.market_range(), baseline.market_range());
        assert_eq!(changed.profile(), baseline.profile());
        assert_eq!(
            changed.policy_fingerprint(),
            baseline.policy_fingerprint(),
            "{name}"
        );
        assert_eq!(changed.fingerprint(), baseline.fingerprint(), "{name}");
        for (actual, expected) in round_trip(&changed, Side::Buy).iter().zip(&expected) {
            assert_same_step(actual, expected);
        }
    }
}

#[test]
fn v2_fresh_sessions_share_preparation_but_accounts_orders_and_reset_are_independent() {
    let prepared = template(&[[100.0; 4]; 6], ModeledPathV1::OLHC)
        .window(1, 5)
        .unwrap();
    let identity = prepared.fingerprint();
    let mut first = prepared.fresh_session().unwrap();
    let mut second = prepared.fresh_session().unwrap();
    for owner in [&first, &second] {
        assert!(Arc::ptr_eq(&owner.market, prepared.market()));
        assert_eq!(owner.market_range(), (1, 5));
        assert_eq!(owner.n_bars(), 4);
        assert_eq!(owner.chronological_profile(), Some(prepared.profile()));
        assert!(std::ptr::eq(
            owner.chronological_profile().unwrap(),
            prepared.profile()
        ));
        assert_eq!(
            owner.chronological_profile().unwrap().opening_ns().as_ptr(),
            prepared.profile().opening_ns().as_ptr()
        );
        assert_eq!(
            owner.chronological_minimum_notionals().unwrap().as_ptr(),
            prepared.minimum_notionals().as_ptr()
        );
        assert_eq!(
            owner.contract_sizes.as_ref(),
            prepared.instruments().contract_sizes()
        );
        assert_eq!(owner.leverages.as_ref(), prepared.instruments().leverages());
        assert_eq!(owner.fee_rates.as_ref(), prepared.instruments().fee_rates());
        assert_eq!(owner.initial_capital, prepared.account().initial_capital);
        assert_eq!(
            owner.maintenance_ratio,
            prepared.account().maintenance_ratio
        );
        assert_eq!(owner.slippage, prepared.account().slippage_rate);
        assert_eq!(owner.use_funding, prepared.account().use_funding);
        assert_eq!(owner.event_contract_code, CHRONOLOGICAL_CONTRACT_CODE_V1);
    }
    assert_ne!(first.positions.as_ptr(), second.positions.as_ptr());
    let initial = step(&mut first, 0, &[]);
    assert_same_step(&step(&mut second, 0, &[]), &initial);
    let mut resting = place(2, Side::Buy, 0.1);
    resting.0[3] = OrderType::Limit as i64;
    resting.1[1] = 50.0;
    let entry = step(&mut first, 1, &[place(1, Side::Buy, 19.0), resting]);
    assert_fill(&entry, 1, Side::Buy, 19.0, 100.0, 0.76);
    assert_eq!(first.chronological_active_orders().order_id, vec![2]);
    let untouched = step(&mut second, 1, &[]);
    assert_eq!(untouched.positions, vec![0.0]);
    close(untouched.equity, 1000.0);
    assert_eq!(untouched.fill_count, 0);
    assert!(second.chronological_active_orders().order_id.is_empty());
    first.reset();
    assert_eq!(first.next_bar(), 0);
    assert_eq!(first.market_range(), prepared.market_range());
    assert_eq!(first.chronological_profile(), Some(prepared.profile()));
    assert!(std::ptr::eq(
        first.chronological_profile().unwrap(),
        prepared.profile()
    ));
    assert_eq!(
        first.chronological_minimum_notionals().unwrap().as_ptr(),
        prepared.minimum_notionals().as_ptr()
    );
    assert!(first.chronological_active_orders().order_id.is_empty());
    assert!(first.chronological_records().is_empty());
    assert!(first.chronological_liquidation().is_none());
    assert_eq!(first.positions, vec![0.0]);
    close(first.equity, 1000.0);
    assert_same_step(&step(&mut first, 0, &[]), &initial);
    assert_same_step(
        &step(&mut first, 1, &[place(1, Side::Buy, 19.0), resting]),
        &entry,
    );
    assert_eq!(second.positions, vec![0.0]);
    assert_eq!(second.next_bar(), 2);
    assert_eq!(prepared.fingerprint(), identity);
}

#[test]
fn v2_solvent_next_open_exit_precedes_adverse_wick_for_both_paths_and_sides() {
    for path in [ModeledPathV1::OHLC, ModeledPathV1::OLHC] {
        for side in [Side::Buy, Side::Sell] {
            let prepared = template(&[[100.0; 4], [100.0; 4], [100.0, 160.0, 40.0, 100.0]], path);
            let results = round_trip(&prepared, side);
            let (entry, exit) = (&results[1], &results[2]);
            assert_fill(entry, 1, side, 19.0, 100.0, 0.76);
            assert_eq!(entry.positions, vec![side as i64 as f64 * 19.0]);
            close(entry.equity, 999.24);
            assert_fill(exit, 2, opposite(side), 19.0, 100.0, 0.76);
            close(exit.equity, 998.48);
            close(entry.fee + exit.fee, 1.52);
            assert_eq!(exit.positions, vec![0.0]);
            assert_eq!(
                (
                    exit.liquidated,
                    exit.liquidation_bar,
                    exit.liquidation_reason
                ),
                (false, -1, LIQ_NONE)
            );
            assert!(exit.active_orders.is_empty());
            close(exit.initial_margin, 0.0);
            close(exit.maintenance_margin, 0.0);
            close(exit.funding, 0.0);
        }
    }
}

#[test]
fn v2_solvent_long_and_short_gaps_allow_reduce_only_below_initial_margin() {
    for path in [ModeledPathV1::OHLC, ModeledPathV1::OLHC] {
        for (side, opening, equity, total_fees) in [
            (Side::Buy, 80.0, 618.632, 1.368),
            (Side::Sell, 120.0, 618.328, 1.672),
        ] {
            let prepared = template(&[[100.0; 4], [100.0; 4], [opening; 4]], path);
            let mut owner = prepared.fresh_session().unwrap();
            step(&mut owner, 0, &[]);
            let entry = step(&mut owner, 1, &[place(1, side, 19.0)]);
            assert_fill(&entry, 1, side, 19.0, 100.0, 0.76);
            let opening_account = owner.project_pre_command_account_v1(2).unwrap();
            close(opening_account.equity, 619.24);
            assert!(opening_account.equity < opening_account.initial_margin);
            assert!(opening_account.equity > opening_account.maintenance_margin);
            let exit = step(&mut owner, 2, &[reduce(place(2, opposite(side), 19.0))]);
            assert_fill(&exit, 2, opposite(side), 19.0, opening, total_fees - 0.76);
            close(exit.equity, equity);
            close(entry.fee + exit.fee, total_fees);
            assert_eq!(exit.positions, vec![0.0]);
            assert_eq!(
                (exit.liquidated, exit.liquidation_reason),
                (false, LIQ_NONE)
            );
            assert_eq!(exit.canceled_count, 0);
            assert!(exit.active_orders.is_empty());
        }
    }
}

#[test]
fn v2_genuine_opening_maintenance_failure_liquidates_before_submitted_exit() {
    for path in [ModeledPathV1::OHLC, ModeledPathV1::OLHC] {
        for (side, opening, pre_zero_equity) in [
            (Side::Buy, 47.6, 3.64),
            (Side::Sell, 151.9, 13.14),
            (Side::Buy, 40.0, -140.76),
            (Side::Sell, 160.0, -140.76),
        ] {
            let prepared = template(&[[100.0; 4], [100.0; 4], [opening; 4]], path);
            let mut owner = prepared.fresh_session().unwrap();
            step(&mut owner, 0, &[]);
            let entry = step(&mut owner, 1, &[place(1, side, 19.0)]);
            assert_fill(&entry, 1, side, 19.0, 100.0, 0.76);
            let exit = step(&mut owner, 2, &[reduce(place(2, opposite(side), 19.0))]);
            assert_eq!(
                (
                    exit.liquidated,
                    exit.liquidation_bar,
                    exit.liquidation_reason
                ),
                (true, 2, LIQ_INTRABAR)
            );
            assert_eq!(exit.fill_count, 0);
            assert!(exit.fills.is_empty());
            assert!(exit.active_orders.is_empty());
            assert_eq!(exit.positions, vec![0.0]);
            close(exit.equity, 0.0);
            close(exit.fee, 0.0);
            let witness = owner.chronological_liquidation().unwrap();
            close(witness.equity, pre_zero_equity);
            close(witness.maintenance_margin, 19.0 * opening * 0.005);
            assert!(witness.equity <= witness.maintenance_margin);
            assert_eq!(witness.positions, vec![side as i64 as f64 * 19.0]);
            assert_eq!(witness.prices, vec![opening]);
            assert_eq!(witness.point.phase, ChronologyPhaseV1::Open);
            assert_eq!(
                (witness.point.opening_ns, witness.point.closing_ns),
                (20, 30)
            );
        }
    }
}

#[test]
fn v2_minimum_notional_admission_uses_opening_fill_not_future_close() {
    for path in [ModeledPathV1::OHLC, ModeledPathV1::OLHC] {
        for ending in [50.0, 200.0] {
            for minimum in [90.0, 150.0] {
                let prepared = NativeChronologicalTemplateV2::new(
                    Arc::new(market(&[[100.0; 4], [100.0, 200.0, 50.0, ending]])),
                    instruments(),
                    account(),
                    profile(2, path),
                    vec![minimum],
                )
                .unwrap();
                let mut owner = prepared.fresh_session().unwrap();
                step(&mut owner, 0, &[]);
                let result = step(&mut owner, 1, &[place(1, Side::Buy, 1.0)]);
                assert!(!result.liquidated);
                assert!(result.active_orders.is_empty());
                if minimum == 90.0 {
                    assert_fill(&result, 1, Side::Buy, 1.0, 100.0, 0.04);
                    assert_eq!(result.positions, vec![1.0]);
                    close(result.equity, 1000.0 + ending - 100.0 - 0.04);
                } else {
                    assert_eq!(result.rejected_count, 1);
                    assert_eq!(result.fill_count, 0);
                    assert!(result.fills.is_empty());
                    assert_eq!(result.positions, vec![0.0]);
                    close(result.fee, 0.0);
                    close(result.equity, 1000.0);
                    assert!(
                        result.events.iter().any(|event| event[0] == EVENT_REJECT
                            && event[2] == 1
                            && event[5] == 8)
                    );
                }
            }
        }
    }
}

#[test]
fn v2_parent_activation_cannot_reuse_a_high_before_parent_fill() {
    let prepared = template(
        &[[100.0; 4], [100.0, 120.0, 90.0, 100.0], [116.0; 4]],
        ModeledPathV1::OHLC,
    );
    let mut owner = prepared.fresh_session().unwrap();
    step(&mut owner, 0, &[]);
    let mut parent = place(1, Side::Buy, 1.0);
    parent.0[3] = OrderType::Limit as i64;
    parent.1[1] = 95.0;
    let mut child = reduce(place(2, Side::Sell, 1.0));
    child.0[3] = OrderType::Limit as i64;
    child.0[8] = 1;
    child.0[11] = ActivationPolicy::OnParentFirstFill as i64;
    child.1[1] = 115.0;
    let entry = step(&mut owner, 1, &[parent, child]);
    assert_fill(&entry, 1, Side::Buy, 1.0, 95.0, 95.0 * 0.0004);
    assert_eq!(entry.positions, vec![1.0]);
    assert_eq!(owner.chronological_active_orders().order_id, vec![2]);
    let exit = step(&mut owner, 2, &[]);
    assert_fill(&exit, 2, Side::Sell, 1.0, 116.0, 116.0 * 0.0004);
    assert_eq!(exit.positions, vec![0.0]);
    close(exit.equity, 1000.0 + 21.0 - (95.0 + 116.0) * 0.0004);
    assert!(!exit.liquidated);
    assert!(exit.active_orders.is_empty());
}

#[test]
fn v2_exact_raw_open_and_close_expiry_precede_matching_with_funding_control() {
    for use_funding in [false, true] {
        let mut data = market(&[[100.0; 4], [100.0; 4], [100.0, 120.0, 90.0, 100.0]]);
        data.funding[2] = 0.1;
        data.funding_mask[2] = true;
        let prepared = NativeChronologicalTemplateV2::new(
            Arc::new(data),
            InstrumentTableV1::sequential(vec![1.0], vec![2.0], vec![0.0]).unwrap(),
            AccountModelV1 {
                use_funding,
                ..account()
            },
            profile(3, ModeledPathV1::OLHC),
            vec![0.0],
        )
        .unwrap();
        for expiry_ns in [-1, 20, 30] {
            let mut owner = prepared.fresh_session().unwrap();
            step(&mut owner, 0, &[]);
            let entry = step(&mut owner, 1, &[place(1, Side::Buy, 1.0)]);
            assert_fill(&entry, 1, Side::Buy, 1.0, 100.0, 0.0);
            let mut stop = place(2, Side::Buy, 1.0);
            stop.0[3] = OrderType::StopLimit as i64;
            stop.1[1] = 100.0;
            stop.1[2] = 115.0;
            stop.2 = expiry_ns;
            if expiry_ns != -1 {
                stop.0[4] = TimeInForce::Gtd as i64;
            }
            let result = step(&mut owner, 2, &[stop]);
            close(result.funding, if use_funding { 10.0 } else { 0.0 });
            close(result.equity, if use_funding { 990.0 } else { 1000.0 });
            close(result.fee, 0.0);
            assert!(!result.liquidated);
            assert_eq!(result.rejected_count, 0);
            assert!(result.active_orders.is_empty());
            if expiry_ns == -1 {
                assert_fill(&result, 2, Side::Buy, 1.0, 100.0, 0.0);
                assert_eq!(result.positions, vec![2.0]);
                assert_eq!(result.canceled_count, 0);
            } else {
                assert_eq!(result.fill_count, 0);
                assert!(result.fills.is_empty());
                assert_eq!(result.positions, vec![1.0]);
                assert_eq!(result.canceled_count, 1);
                let (offset, event) = result
                    .events
                    .iter()
                    .enumerate()
                    .find(|(_, event)| event[0] == EVENT_EXPIRE)
                    .unwrap();
                assert_eq!((event[1], event[2]), (RAW_STATUS_CANCELED, 2));
                let phases: Vec<_> = owner
                    .chronological_records()
                    .iter()
                    .filter_map(|record| match record {
                        ChronologyRecordV1::PhaseSpan {
                            point,
                            event_start,
                            event_end,
                            ..
                        } if *event_start <= offset as i64 && (offset as i64) < *event_end => {
                            Some(point.phase)
                        }
                        _ => None,
                    })
                    .collect();
                assert_eq!(
                    phases,
                    vec![if expiry_ns == 20 {
                        ChronologyPhaseV1::Open
                    } else {
                        ChronologyPhaseV1::Close
                    }]
                );
            }
            let funding_positions: Vec<_> = owner
                .chronological_records()
                .iter()
                .filter_map(|record| match record {
                    ChronologyRecordV1::Funding {
                        positions,
                        amount,
                        point,
                        ..
                    } => Some((positions.clone(), *amount, point.phase)),
                    _ => None,
                })
                .collect();
            assert_eq!(
                funding_positions,
                if use_funding {
                    vec![(vec![1.0], 10.0, ChronologyPhaseV1::Close)]
                } else {
                    vec![]
                }
            );
        }
    }
}

#[test]
fn v2_preparation_and_raw_use_leave_v1_contract_admission_and_fingerprints_frozen() {
    let data = Arc::new(market(&[[100.0; 4]; 4]));
    let contracts = [
        quantbt_domain::generated_contracts::CONTRACT_EVENT_LIFECYCLE_V2_NEXT_BAR_CLOSE,
        quantbt_domain::generated_contracts::CONTRACT_EVENT_LIFECYCLE_V3_NEXT_OPEN,
    ];
    assert_eq!(CHRONOLOGICAL_CONTRACT_CODE_V1, 4);
    assert!(ExecutionContractV1::new(CHRONOLOGICAL_CONTRACT_CODE_V1).is_err());
    let legacy: Vec<_> = contracts
        .iter()
        .map(|&code| {
            NativeExecutionTemplateV1::new(
                Arc::clone(&data),
                instruments(),
                account(),
                ExecutionContractV1::new(code).unwrap(),
            )
            .unwrap()
        })
        .collect();
    let before: Vec<_> = legacy
        .iter()
        .map(|template| {
            (
                template.fingerprint(),
                template.window(1, 4).unwrap().fingerprint(),
            )
        })
        .collect();
    assert_ne!(before[0].0, before[1].0);

    let prepared = prepare(Arc::clone(&data), profile(4, ModeledPathV1::OHLC)).unwrap();
    let policy = prepared.policy_fingerprint();
    let identity = prepared.fingerprint();
    let window = prepared.window(1, 4).unwrap();
    for side in [Side::Buy, Side::Sell] {
        close(round_trip(&window, side)[2].equity, 998.48);
    }
    let mut owner = prepared.fresh_session().unwrap();
    step(&mut owner, 0, &[]);
    step(&mut owner, 1, &[place(1, Side::Buy, 19.0)]);
    owner.reset();
    assert_eq!(prepared.policy_fingerprint(), policy);
    assert_eq!(prepared.fingerprint(), identity);
    assert!(ExecutionContractV1::new(4).is_err());
    for (index, (&code, original)) in contracts.iter().zip(&legacy).enumerate() {
        let reconstructed = NativeExecutionTemplateV1::new(
            Arc::clone(&data),
            instruments(),
            account(),
            ExecutionContractV1::new(code).unwrap(),
        )
        .unwrap();
        assert_eq!(original.fingerprint(), before[index].0);
        assert_eq!(reconstructed.fingerprint(), before[index].0);
        assert_eq!(
            reconstructed.window(1, 4).unwrap().fingerprint(),
            before[index].1
        );
        assert_ne!(prepared.fingerprint(), reconstructed.fingerprint());
        assert_ne!(window.fingerprint(), before[index].1);
    }
}
