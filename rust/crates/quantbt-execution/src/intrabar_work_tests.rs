use super::*;
use quantbt_domain::execution_work::{
    ExecutionWorkSnapshotV1, ExecutionWorkStatusV1, INTRABAR_SCORING_WORK_UNIT_V1,
};

const FLAT: [f64; 4] = [100.0; 4];
const RETENTIONS: [(IntrabarOutputProfileV1, usize); 5] = [
    (IntrabarOutputProfileV1::Score, 100),
    (IntrabarOutputProfileV1::Compact, 100),
    (IntrabarOutputProfileV1::Audit, 100),
    (IntrabarOutputProfileV1::Audit, 0),
    (IntrabarOutputProfileV1::Audit, 1),
];

fn fixture(rows: &[[f64; 4]], sides: &[i8]) -> IntrabarRequestV1 {
    let n = rows.len();
    // Same typed constructors and flat market shape as prepared_work_tests.
    IntrabarRequestV1::new(
        Arc::new(
            FullMarketData::new(
                (0..n).map(|bar| bar as i64).collect(),
                rows.iter().map(|row| row[0]).collect(),
                rows.iter().map(|row| row[1]).collect(),
                rows.iter().map(|row| row[2]).collect(),
                rows.iter().map(|row| row[3]).collect(),
                vec![1_000.0; n],
                vec![0.0; n],
                vec![false; n],
                1,
            )
            .unwrap(),
        ),
        IntrabarIntentV1::new(
            sides.to_vec(),
            vec![1.0; n],
            vec![f64::NAN; n],
            vec![f64::NAN; n],
            vec![f64::NAN; n],
            vec![false; n],
            vec![false; n],
            INTRABAR_LEVEL_ABSOLUTE_PRICE,
        )
        .unwrap(),
        IntrabarAccountConfigV1::new(
            1_000.0,
            1.0,
            0.005,
            0.0,
            1.0,
            0.0,
            0.0,
            INTRABAR_SIZING_UNITS,
            0.0,
            1.0,
            0.0,
            0.0,
            0.0,
            0.0,
            0.0,
        )
        .unwrap(),
        IntrabarContractConfigV1::new(
            INTRABAR_BAR_TIMESTAMP_CLOSE,
            INTRABAR_SAME_BAR_CONSERVATIVE,
            INTRABAR_TP_LIMIT_CONSERVATIVE,
            false,
        )
        .unwrap(),
        None,
        IntrabarOutputProfileV1::Audit,
        100,
    )
    .unwrap()
}

fn session(n: usize) -> IntrabarSessionConfigV1 {
    IntrabarSessionConfigV1::new(
        vec![1; n],
        vec![true; n],
        vec![false; n],
        INTRABAR_SESSION_ENTRY_CURRENT,
        INTRABAR_SESSION_COUNTER_FILLED,
        INTRABAR_SESSION_REENTRY_ALLOW,
        -1,
        -1,
        false,
        true,
    )
    .unwrap()
}

fn refresh(request: &mut IntrabarRequestV1) {
    request.fingerprint = intrabar_fingerprint(
        &request.market,
        &request.intent,
        request.account,
        request.contract,
        request.session.as_ref(),
        request.output,
        request.audit_detail_limit,
    );
}

fn assert_bits(expected: &[f64], actual: &[f64]) {
    assert_eq!(expected.len(), actual.len());
    for (index, (expected, actual)) in expected.iter().zip(actual).enumerate() {
        assert_eq!(expected.to_bits(), actual.to_bits(), "float index {index}");
    }
}

macro_rules! float_fields_equal {
    ($expected:expr, $actual:expr; $($field:ident),+ $(,)?) => {
        $(assert_eq!(
            $expected.$field.to_bits(), $actual.$field.to_bits(), stringify!($field)
        );)+
    };
}

macro_rules! fields_equal {
    ($expected:expr, $actual:expr; $($field:ident),+ $(,)?) => {
        $(assert_eq!($expected.$field, $actual.$field, stringify!($field));)+
    };
}

fn assert_equal(expected: &IntrabarExecutionResultV1, actual: &IntrabarExecutionResultV1) {
    float_fields_equal!(expected, actual;
        final_equity, final_position, total_fee, total_turnover, total_funding);
    fields_equal!(expected, actual;
        output_profile, fill_count, ambiguity_count, rejected_count, liquidated,
        liquidation_bar, execution_model_id, metric_contract,
        request_fingerprint, terminal_fingerprint);
    assert_eq!(actual.terminal_fingerprint, terminal_fingerprint(actual));
    assert_metrics_equal(&expected.metrics, &actual.metrics);
    match (&expected.paths, &actual.paths) {
        (Some(e), Some(a)) => {
            for (e, a) in [
                (&e.equity, &a.equity),
                (&e.position, &a.position),
                (&e.average_entry, &a.average_entry),
                (&e.active_stop, &a.active_stop),
                (&e.active_take_profit, &a.active_take_profit),
                (&e.fees, &a.fees),
                (&e.funding, &a.funding),
                (&e.initial_margin, &a.initial_margin),
                (&e.maintenance_margin, &a.maintenance_margin),
            ] {
                assert_bits(e, a);
            }
            assert_eq!(e.event_flags, a.event_flags);
        }
        (None, None) => {}
        _ => panic!("path retention changed"),
    }
    let e = &expected.audit;
    let a = &actual.audit;
    fields_equal!(e, a;
        ambiguity_bar, ambiguity_policy, retained_rows, dropped_rows, detail_limit);
    assert_eq!(e.fills.len(), a.fills.len());
    for (e, a) in e.fills.iter().zip(&a.fills) {
        fields_equal!(e, a; bar, sequence, side, reason, ambiguity, same_bar_policy);
        float_fields_equal!(e, a; qty, price, fee);
    }
    match (&expected.session, &actual.session) {
        (Some(e), Some(a)) => {
            fields_equal!(e, a;
                current_session_id, long_entry_count, short_entry_count,
                protective_exit_on_previous_bar, session_reset_count,
                session_forced_exit_count, entry_window_blocked_count,
                long_quota_blocked_count, short_quota_blocked_count,
                flat_only_blocked_count, stale_session_signal_count, reentry_suppressed_count);
        }
        (None, None) => {}
        _ => panic!("session observations changed"),
    }
}

fn assert_metrics_equal(e: &NativeMetricSnapshotV2, a: &NativeMetricSnapshotV2) {
    float_fields_equal!(e, a;
        final_equity, total_return, cagr, mean_return, variance, initial_mark_equity,
        sharpe, sortino, max_drawdown, calmar, omega, profit_factor,
        average_gross_exposure, turnover, total_fee, total_funding);
    fields_equal!(e, a;
        metric_contract_version, fill_count, event_count, rejected_count,
        canceled_count, sample_count, liquidated);
}

fn assert_complete(
    request: &IntrabarRequestV1,
    probe: &ExecutionWorkProbeV1,
    bars: u64,
    commands: u64,
    fills: u64,
) {
    let work = probe.snapshot();
    assert_eq!(work.status, ExecutionWorkStatusV1::Complete);
    assert_eq!(work.route, Some(ExecutionWorkRouteV1::Intrabar));
    assert_eq!(work.scoring_unit, Some(INTRABAR_SCORING_WORK_UNIT_V1));
    assert_eq!(work.request_fingerprint, request.fingerprint);
    assert_eq!(work.account_starts, Some(1));
    assert_eq!(work.entered_scoring_bars, Some(bars));
    assert_eq!(work.scored_bars, Some(bars));
    assert_eq!(work.opening_baseline_observations, Some(1));
    assert_eq!(work.commands, Some(commands));
    assert_eq!(work.fills, Some(fills));
    assert_eq!(work.last_entered_bar, Some(bars as usize - 1));
    assert_eq!(work.last_completed_bar, Some(bars as usize - 1));
    assert!(work.progress_valid);
    assert!(work.capture_complete);
}

fn off_on(
    mut request: IntrabarRequestV1,
    bars: u64,
    commands: u64,
    fills: u64,
) -> IntrabarExecutionResultV1 {
    refresh(&mut request);
    let expected = request.execute();
    let mut probe = ExecutionWorkProbeV1::new();
    let actual = request.execute_observed(&mut probe).unwrap();
    assert_equal(&expected, &actual);
    assert_complete(&request, &probe, bars, commands, fills);
    actual
}

#[test]
fn named_paths_resolve_unique_open_crossing_before_later_extrema() {
    let cases = [
        (
            1,
            112.0,
            113.0,
            94.0,
            95.0,
            108.0,
            INTRABAR_SAME_BAR_OLHC_PATH,
            INTRABAR_FILL_TAKE_PROFIT,
            108.0,
        ),
        (
            -1,
            88.0,
            106.0,
            87.0,
            105.0,
            92.0,
            INTRABAR_SAME_BAR_OHLC_PATH,
            INTRABAR_FILL_TAKE_PROFIT,
            92.0,
        ),
        (
            1,
            90.0,
            110.0,
            89.0,
            95.0,
            108.0,
            INTRABAR_SAME_BAR_OHLC_PATH,
            INTRABAR_FILL_STOP_LOSS,
            90.0,
        ),
        (
            -1,
            110.0,
            111.0,
            90.0,
            105.0,
            92.0,
            INTRABAR_SAME_BAR_OLHC_PATH,
            INTRABAR_FILL_STOP_LOSS,
            110.0,
        ),
    ];
    for (side, open, high, low, stop, tp, policy, reason, limit_price) in cases {
        for gap_policy in [
            INTRABAR_TP_LIMIT_CONSERVATIVE,
            INTRABAR_TP_OPEN_PRICE_IMPROVEMENT,
        ] {
            let mut request = fixture(
                &[FLAT, [100.0, 101.0, 99.0, 100.0], [open, high, low, 100.0]],
                &[side, 0, 0],
            );
            request.account.initial_capital = 20_000.0;
            request.account.leverage = 3.0;
            request.account.fee_rate = 0.0004;
            request.intent.stop_value[0] = stop;
            request.intent.take_profit_value[0] = tp;
            request.contract.same_bar_policy = policy;
            request.contract.take_profit_gap_policy = gap_policy;
            refresh(&mut request);
            let result = request.execute();
            let expected = if reason == INTRABAR_FILL_TAKE_PROFIT
                && gap_policy == INTRABAR_TP_OPEN_PRICE_IMPROVEMENT
            {
                open
            } else {
                limit_price
            };
            assert_eq!(result.fill_count, 2);
            let entry = &result.audit.fills[0];
            let exit = &result.audit.fills[1];
            assert_eq!((entry.bar, entry.price, entry.qty), (1, 100.0, 1.0));
            assert_eq!(
                (exit.bar, exit.side, exit.qty, exit.reason),
                (2, -side, 1.0, reason)
            );
            assert_eq!(exit.price, expected);
            assert!(exit.ambiguity);
            assert_eq!(result.ambiguity_count, 1);
            assert_eq!(result.final_position, 0.0);
            let fees = (100.0 + expected) * 0.0004;
            assert!((result.total_fee - fees).abs() <= 1e-12);
            assert!(
                (result.final_equity - (20_000.0 + f64::from(side) * (expected - 100.0) - fees))
                    .abs()
                    <= 1e-9
            );
        }
    }
}

#[test]
fn opening_only_and_flat_intraday_count_observations_not_return_samples_or_signals() {
    for (profile, limit) in RETENTIONS {
        let mut request = fixture(&[FLAT], &[1]);
        request.output = profile;
        request.audit_detail_limit = limit;
        request.contract.close_on_last_bar = true;
        let result = off_on(request, 1, 0, 0);
        assert_bits(
            &[1_000.0, 0.0],
            &[result.final_equity, result.final_position],
        );
        assert_eq!(result.metrics.sample_count, 0);
        assert_eq!(result.fill_count, 0);
        let mut request = fixture(&[FLAT; 4], &[0; 4]);
        request.output = profile;
        request.audit_detail_limit = limit;
        let result = off_on(request, 4, 0, 0);
        assert_eq!(result.metrics.sample_count, 0);
        assert_eq!(result.metrics.initial_mark_equity, 1_000.0);
        assert_metrics_equal(
            &NativeMetricSnapshotV2 {
                metric_contract_version: 2,
                final_equity: 1_000.0,
                initial_mark_equity: 1_000.0,
                profit_factor: f64::INFINITY,
                ..NativeMetricSnapshotV2::default()
            },
            &result.metrics,
        );
    }
}

#[test]
fn terminal_flatten_amends_the_last_metric_observation_and_funding_costs_stay_unchanged() {
    for (profile, limit) in RETENTIONS {
        let mut request = fixture(&[FLAT; 2], &[1, 0]);
        request.account.fee_rate = 0.01;
        request.contract.close_on_last_bar = true;
        request.output = profile;
        request.audit_detail_limit = limit;
        let result = off_on(request, 2, 2, 2);
        assert_bits(
            &[998.0, 2.0, 0.0, 0.002],
            &[
                result.final_equity,
                result.total_fee,
                result.metrics.average_gross_exposure,
                result.metrics.max_drawdown,
            ],
        );
        if let Some(paths) = result.paths {
            assert_bits(&[1_000.0, 998.0], &paths.equity);
            assert_bits(&[0.0, 0.0], &paths.position);
            assert_bits(&[0.0, 2.0], &paths.fees);
        }
    }
    let mut request = fixture(&[FLAT; 3], &[1, 0, 0]);
    request.account.slippage_rate = 0.125;
    request.contract.close_on_last_bar = true;
    let market = Arc::make_mut(&mut request.market);
    market.funding[1] = 0.01;
    market.funding_mask[1] = true;
    let result = off_on(request, 3, 2, 2);
    assert_bits(
        &[974.0, 200.0, 1.0],
        &[
            result.final_equity,
            result.total_turnover,
            result.total_funding,
        ],
    );
    assert_bits(&[1_000.0, 986.5, 974.0], &result.paths.unwrap().equity);
    assert_bits(
        &[112.5, 87.5],
        &result
            .audit
            .fills
            .iter()
            .map(|fill| fill.price)
            .collect::<Vec<_>>(),
    );
}

#[test]
fn reversal_technical_and_terminal_actions_keep_literal_finance_across_retention() {
    for (profile, limit, retained, dropped) in [
        (IntrabarOutputProfileV1::Score, 100, 0, 0),
        (IntrabarOutputProfileV1::Compact, 100, 0, 0),
        (IntrabarOutputProfileV1::Audit, 100, 6, 0),
        (IntrabarOutputProfileV1::Audit, 0, 0, 6),
        (IntrabarOutputProfileV1::Audit, 1, 1, 5),
    ] {
        let mut request = fixture(&[FLAT; 5], &[1, -1, 0, 1, 0]);
        request.intent.exit_short[2] = true;
        request.account.fee_rate = 0.01;
        request.contract.close_on_last_bar = true;
        request.output = profile;
        request.audit_detail_limit = limit;
        let result = off_on(request, 5, 6, 6);
        assert_bits(
            &[994.0, 0.0, 6.0, 600.0, 0.0],
            &[
                result.final_equity,
                result.final_position,
                result.total_fee,
                result.total_turnover,
                result.total_funding,
            ],
        );
        assert_eq!(result.fill_count, 6);
        assert_eq!(result.rejected_count, 0);
        assert_eq!(result.audit.retained_rows, retained);
        assert_eq!(result.audit.dropped_rows, dropped);
        assert_eq!(result.metrics.fill_count, 6);
        assert_eq!(result.metrics.event_count, 6);
        if let Some(paths) = &result.paths {
            assert_bits(&[1_000.0, 999.0, 997.0, 996.0, 994.0], &paths.equity);
            assert_bits(&[0.0, 1.0, -1.0, 0.0, 0.0], &paths.position);
            assert_bits(&[0.0, 100.0, 100.0, 0.0, 0.0], &paths.average_entry);
            assert_bits(&[0.0; 5], &paths.active_stop);
            assert_bits(&[0.0; 5], &paths.active_take_profit);
            assert_bits(&[0.0, 1.0, 2.0, 1.0, 2.0], &paths.fees);
            assert_bits(&[0.0; 5], &paths.funding);
            assert_bits(&[0.0, 100.0, 100.0, 0.0, 0.0], &paths.initial_margin);
            assert_bits(&[0.0, 0.5, 0.5, 0.0, 0.0], &paths.maintenance_margin);
            assert_eq!(paths.event_flags, [0, 1, 35, 18, 1]);
        }
        if retained == 6 {
            let rows: Vec<_> = result
                .audit
                .fills
                .iter()
                .map(|fill| (fill.bar, fill.sequence, fill.side, fill.reason))
                .collect();
            assert_eq!(
                rows,
                [
                    (1, 0, 1, INTRABAR_FILL_ENTRY),
                    (2, 0, -1, INTRABAR_FILL_REVERSAL_EXIT),
                    (2, 1, -1, INTRABAR_FILL_REVERSAL_ENTRY),
                    (3, 0, 1, INTRABAR_FILL_TECHNICAL_EXIT),
                    (4, 0, 1, INTRABAR_FILL_ENTRY),
                    (4, 99, -1, INTRABAR_FILL_FINAL_CLOSE),
                ]
            );
            for fill in &result.audit.fills {
                assert_bits(&[1.0, 100.0, 1.0], &[fill.qty, fill.price, fill.fee]);
            }
        }
    }
}

#[test]
fn positive_entry_rejections_are_commands_but_nonpositive_and_same_side_are_not() {
    for (profile, limit) in RETENTIONS {
        for rejection in 0..3 {
            let mut request = fixture(&[FLAT; 4], &[1, 1, 1, 0]);
            match rejection {
                0 => request.account.min_qty = 2.0,
                1 => request.intent.entry_size.fill(11.0),
                _ => {
                    request.account.sizing_mode = INTRABAR_SIZING_RISK_PER_TRADE;
                    request.account.risk_fraction = 0.01;
                }
            }
            request.output = profile;
            request.audit_detail_limit = limit;
            let result = off_on(request, 4, 3, 0);
            assert_eq!(result.rejected_count, 3);
            assert_eq!(result.metrics.event_count, 3);
            assert_eq!(result.final_equity, 1_000.0);
        }
        let mut request = fixture(&[FLAT; 4], &[1, 1, 1, 0]);
        request.intent.entry_size[0] = 0.0;
        request.intent.entry_size[1] = -1.0;
        request.output = profile;
        request.audit_detail_limit = limit;
        assert_eq!(off_on(request, 4, 1, 1).final_position, 1.0);
        let mut request = fixture(&[FLAT; 4], &[1, 1, 1, 0]);
        request.output = profile;
        request.audit_detail_limit = limit;
        assert_eq!(off_on(request, 4, 1, 1).final_position, 1.0);
    }
    let mut conflict = fixture(&[FLAT; 3], &[1, 1, 0]);
    conflict.intent.exit_long[1] = true;
    let result = off_on(conflict, 3, 2, 2);
    assert_eq!(result.final_position, 0.0);
    assert_eq!(
        result.paths.unwrap().event_flags[2],
        INTRABAR_FLAG_EXIT_FILLED | INTRABAR_FLAG_TECH_EXIT | INTRABAR_FLAG_ENTRY_SUPPRESSED
    );
}

#[test]
fn triggered_protection_counts_one_action_and_ambiguity_retention_is_not_work() {
    for (policy, reason, equity) in [
        (
            INTRABAR_SAME_BAR_CONSERVATIVE,
            INTRABAR_FILL_STOP_LOSS,
            995.0,
        ),
        (INTRABAR_SAME_BAR_STOP_FIRST, INTRABAR_FILL_STOP_LOSS, 995.0),
        (
            INTRABAR_SAME_BAR_TP_FIRST,
            INTRABAR_FILL_TAKE_PROFIT,
            1_010.0,
        ),
        (
            INTRABAR_SAME_BAR_OHLC_PATH,
            INTRABAR_FILL_TAKE_PROFIT,
            1_010.0,
        ),
        (INTRABAR_SAME_BAR_OLHC_PATH, INTRABAR_FILL_STOP_LOSS, 995.0),
    ] {
        for (profile, limit) in RETENTIONS {
            let mut request = fixture(&[FLAT, [100.0, 111.0, 94.0, 100.0], FLAT], &[1, 0, 0]);
            request.intent.stop_value[0] = 95.0;
            request.intent.take_profit_value[0] = 110.0;
            request.contract.same_bar_policy = policy;
            request.output = profile;
            request.audit_detail_limit = limit;
            let result = off_on(request, 3, 2, 2);
            assert_eq!(result.final_equity, equity);
            assert_eq!(result.ambiguity_count, 1);
            if profile == IntrabarOutputProfileV1::Audit && limit == 100 {
                assert_eq!(result.audit.fills[1].reason, reason);
                assert_eq!(result.audit.ambiguity_bar, [1]);
                assert_eq!(result.audit.retained_rows, 3);
            }
            if profile == IntrabarOutputProfileV1::Audit && limit == 1 {
                assert_eq!(result.audit.fills.len(), 1);
                assert!(result.audit.ambiguity_bar.is_empty());
                assert_eq!(result.audit.dropped_rows, 2);
            }
        }
    }
}

#[test]
fn trailing_recalculations_and_untriggered_protection_are_not_submissions() {
    let mut request = fixture(
        &[
            FLAT,
            [100.0, 105.0, 99.0, 104.0],
            [104.0, 108.0, 103.0, 108.0],
        ],
        &[1, 1, 0],
    );
    request.intent.level_mode = INTRABAR_LEVEL_PRICE_DISTANCE;
    request.intent.trailing_value.fill(10.0);
    let result = off_on(request, 3, 1, 1);
    assert_eq!(result.final_equity, 1_008.0);
    assert_bits(&[0.0, 94.0, 98.0], &result.paths.unwrap().active_stop);
}

#[test]
fn session_suppression_is_not_submission_but_an_already_executed_exit_is() {
    let mut request = fixture(&[FLAT; 3], &[1, 1, 0]);
    let mut config = session(3);
    config.entry_allowed_at_open.fill(false);
    request.session = Some(config);
    assert_eq!(
        off_on(request, 3, 0, 0)
            .session
            .unwrap()
            .entry_window_blocked_count,
        2
    );

    let mut request = fixture(&[FLAT; 3], &[1, 1, 0]);
    let mut config = session(3);
    config.session_id = vec![1, 2, 3].into_boxed_slice();
    config.cancel_pending_on_session_change = true;
    request.session = Some(config);
    let result = off_on(request, 3, 0, 0);
    let state = result.session.unwrap();
    assert_eq!(state.session_reset_count, 2);
    assert_eq!(state.stale_session_signal_count, 2);

    let mut request = fixture(&[FLAT; 3], &[1, -1, 0]);
    let mut config = session(3);
    config.entry_position_policy = INTRABAR_SESSION_ENTRY_FLAT_ONLY;
    request.session = Some(config);
    let result = off_on(request, 3, 1, 1);
    assert_eq!(result.final_position, 1.0);
    assert_eq!(result.session.unwrap().flat_only_blocked_count, 1);

    let mut request = fixture(&[FLAT; 3], &[1, -1, 0]);
    let mut config = session(3);
    config.entry_allowed_at_open[2] = false;
    request.session = Some(config);
    let result = off_on(request, 3, 2, 2);
    assert_eq!(result.final_position, 0.0);
    assert_eq!(result.audit.fills[1].reason, INTRABAR_FILL_REVERSAL_EXIT);
    assert_eq!(result.session.unwrap().entry_window_blocked_count, 1);

    for (side, counter) in [
        (1, INTRABAR_SESSION_COUNTER_FILLED),
        (-1, INTRABAR_SESSION_COUNTER_ACCEPTED),
    ] {
        let mut request = fixture(&[FLAT; 4], &[side, side, side, 0]);
        request.intent.exit_long[1] = side > 0;
        request.intent.exit_short[1] = side < 0;
        let mut config = session(4);
        config.counter_basis = counter;
        config.max_long_entries_per_session = 1;
        config.max_short_entries_per_session = 1;
        request.session = Some(config);
        let state = off_on(request, 4, 2, 2).session.unwrap();
        assert_eq!(
            (
                state.long_quota_blocked_count,
                state.short_quota_blocked_count
            ),
            if side > 0 { (2, 0) } else { (0, 2) }
        );
    }
}

#[test]
fn forced_exit_and_final_close_are_distinct_and_protective_reentry_is_suppressed() {
    for (profile, limit) in RETENTIONS {
        let mut request = fixture(&[FLAT; 4], &[1, 1, 1, 0]);
        let mut config = session(4);
        config.force_flat_at_open[2] = true;
        request.session = Some(config);
        request.contract.close_on_last_bar = true;
        request.output = profile;
        request.audit_detail_limit = limit;
        let result = off_on(request, 4, 4, 4);
        assert_eq!(result.final_equity, 1_000.0);
        assert_eq!(result.final_position, 0.0);
        assert_eq!(result.session.unwrap().session_forced_exit_count, 1);
        if profile == IntrabarOutputProfileV1::Audit && limit == 100 {
            assert_eq!(
                result
                    .audit
                    .fills
                    .iter()
                    .map(|fill| fill.reason)
                    .collect::<Vec<_>>(),
                [
                    INTRABAR_FILL_ENTRY,
                    INTRABAR_FILL_SESSION_FORCED_EXIT,
                    INTRABAR_FILL_ENTRY,
                    INTRABAR_FILL_FINAL_CLOSE,
                ]
            );
        }
    }
    let mut request = fixture(
        &[FLAT, [100.0, 100.0, 94.0, 100.0], FLAT, FLAT],
        &[1, 1, 1, 0],
    );
    request.intent.stop_value[0] = 95.0;
    let mut config = session(4);
    config.protective_reentry_policy = INTRABAR_SESSION_REENTRY_SUPPRESS_SIGNAL_BAR;
    request.session = Some(config);
    let result = off_on(request, 4, 3, 3);
    assert_eq!(result.final_equity, 995.0);
    assert_eq!(result.final_position, 1.0);
    assert_eq!(result.session.unwrap().reentry_suppressed_count, 1);
}

#[test]
fn both_liquidation_fill_sites_and_post_liquidation_observations_are_retention_independent() {
    for (profile, limit) in RETENTIONS {
        for gap in [false, true] {
            let rows = if gap {
                [FLAT, FLAT, [49.0; 4], FLAT, FLAT]
            } else {
                [FLAT, [100.0, 100.0, 49.0, 100.0], FLAT, FLAT, FLAT]
            };
            let mut request = fixture(&rows, &[1; 5]);
            request.intent.entry_size.fill(20.0);
            request.account.leverage = 2.0;
            request.contract.close_on_last_bar = true;
            request.output = profile;
            request.audit_detail_limit = limit;
            let result = off_on(request, 5, 1, 2);
            assert!(result.liquidated);
            assert_eq!(result.liquidation_bar, if gap { 2 } else { 1 });
            assert_bits(
                &[0.0, 0.0, 2_980.0],
                &[
                    result.final_equity,
                    result.final_position,
                    result.total_turnover,
                ],
            );
            assert_eq!(result.metrics.max_drawdown, 1.0);
            if let Some(paths) = &result.paths {
                assert_bits(
                    if gap {
                        &[1_000.0, 1_000.0, 0.0, 0.0, 0.0]
                    } else {
                        &[1_000.0, 0.0, 0.0, 0.0, 0.0]
                    },
                    &paths.equity,
                );
            }
            if profile == IntrabarOutputProfileV1::Audit && limit == 100 {
                assert_eq!(result.audit.fills[1].reason, INTRABAR_FILL_LIQUIDATION);
                assert_eq!(result.audit.fills[1].price, 49.0);
            }
        }
    }
}

fn assert_failed(
    probe: &ExecutionWorkProbeV1,
    entered: u64,
    scored: u64,
    commands: u64,
    fills: u64,
) -> ExecutionWorkSnapshotV1 {
    let work = probe.snapshot();
    assert_eq!(work.status, ExecutionWorkStatusV1::Failed);
    assert_eq!(work.route, Some(ExecutionWorkRouteV1::Intrabar));
    assert_eq!(work.scoring_unit, Some(INTRABAR_SCORING_WORK_UNIT_V1));
    assert_eq!(work.account_starts, Some(1));
    assert_eq!(work.entered_scoring_bars, Some(entered));
    assert_eq!(work.scored_bars, Some(scored));
    assert_eq!(
        work.opening_baseline_observations,
        Some(u64::from(scored > 0))
    );
    assert_eq!(work.commands, Some(commands));
    assert_eq!(work.fills, Some(fills));
    assert_eq!(
        work.last_entered_bar,
        entered.checked_sub(1).map(|bar| bar as usize)
    );
    assert_eq!(
        work.last_completed_bar,
        scored.checked_sub(1).map(|bar| bar as usize)
    );
    assert!(work.progress_valid);
    assert!(work.capture_complete);
    work
}

#[test]
fn delayed_and_final_reducer_errors_preserve_only_the_visited_prefix() {
    for (profile, limit) in RETENTIONS {
        for final_failure in [false, true] {
            let mut request = if final_failure {
                fixture(&[FLAT; 3], &[1, -1, 0])
            } else {
                fixture(&[FLAT; 4], &[1, -1, 1, 0])
            };
            Arc::make_mut(&mut request.market).timestamps_ns[1] = 2;
            Arc::make_mut(&mut request.market).timestamps_ns[2] = 1;
            request.contract.close_on_last_bar = final_failure;
            request.output = profile;
            request.audit_detail_limit = limit;
            refresh(&mut request);
            let mut probe = ExecutionWorkProbeV1::new();
            assert_eq!(
                request.execute_observed(&mut probe).err(),
                Some("native metric timestamps must be monotonic".to_owned())
            );
            if final_failure {
                assert_failed(&probe, 3, 2, 4, 4);
            } else {
                assert_failed(&probe, 3, 2, 3, 3);
            }
            assert_eq!(probe.snapshot().request_fingerprint, request.fingerprint);
        }
    }
    let mut request = fixture(&[FLAT; 4], &[1, 0, 0, 0]);
    let market = Arc::make_mut(&mut request.market);
    market.funding[1] = 20.0;
    market.funding_mask[1] = true;
    refresh(&mut request);
    let mut probe = ExecutionWorkProbeV1::new();
    assert_eq!(
        request.execute_observed(&mut probe).err(),
        Some("native metric observation must be finite and non-negative".to_owned())
    );
    assert_failed(&probe, 2, 1, 1, 1);

    let mut request = fixture(&[FLAT; 3], &[1, 0, 0]);
    Arc::make_mut(&mut request.market).closes[0] = f64::NAN;
    refresh(&mut request);
    let mut probe = ExecutionWorkProbeV1::new();
    assert_eq!(
        request.execute_observed(&mut probe).err(),
        Some("native metric observation must be finite and non-negative".to_owned())
    );
    assert_failed(&probe, 1, 0, 0, 0);
}

#[test]
fn reuse_rejects_before_account_start_and_fresh_replacement_cannot_inherit_counts() {
    let mut request = fixture(&[FLAT; 3], &[1, -1, 0]);
    refresh(&mut request);
    let mut probe = ExecutionWorkProbeV1::new();
    let first = request.execute_observed(&mut probe).unwrap();
    assert_complete(&request, &probe, 3, 3, 3);
    let frozen = probe.snapshot();
    let mut invalid = request.clone();
    invalid.account.initial_capital = -1.0;
    refresh(&mut invalid);
    assert_eq!(
        invalid.execute_observed(&mut probe).err(),
        Some("execution work requires a fresh invocation probe".to_owned())
    );
    assert_eq!(probe.snapshot(), frozen);
    let mut fresh = ExecutionWorkProbeV1::new();
    assert_eq!(
        invalid.execute_observed(&mut fresh).err(),
        Some("native metric reducer needs positive finite initial equity".to_owned())
    );
    let failed = fresh.snapshot();
    assert_eq!(failed.status, ExecutionWorkStatusV1::Failed);
    assert_eq!(failed.account_starts, Some(1));
    assert_eq!(failed.entered_scoring_bars, Some(0));
    assert_eq!(failed.scored_bars, Some(0));
    assert_eq!(failed.commands, Some(0));
    assert_eq!(failed.fills, Some(0));
    assert_eq!(
        request.execute_observed(&mut fresh).err(),
        Some("execution work requires a fresh invocation probe".to_owned())
    );
    assert_eq!(fresh.snapshot(), failed);
    fresh = ExecutionWorkProbeV1::new();
    assert_equal(&first, &request.execute_observed(&mut fresh).unwrap());
    assert_complete(&request, &fresh, 3, 3, 3);
    assert_eq!(probe.snapshot(), frozen);
    probe = ExecutionWorkProbeV1::new();
    let flat = fixture(&[FLAT], &[1]);
    flat.execute_observed(&mut probe).unwrap();
    assert_complete(&flat, &probe, 1, 0, 0);
    assert_eq!(frozen.commands, Some(3));
}

#[test]
fn legacy_metric_failure_still_panics_and_raii_keeps_unwound_prefix() {
    use std::panic::{AssertUnwindSafe, catch_unwind};

    let mut request = fixture(&[FLAT; 3], &[1, -1, 0]);
    Arc::make_mut(&mut request.market).timestamps_ns[1] = 2;
    Arc::make_mut(&mut request.market).timestamps_ns[2] = 1;
    refresh(&mut request);
    assert!(catch_unwind(AssertUnwindSafe(|| request.execute())).is_err());

    let mut request = fixture(&[FLAT; 3], &[1, 0, 0]);
    request.intent.entry_size = Vec::new().into_boxed_slice();
    refresh(&mut request);
    let mut probe = ExecutionWorkProbeV1::new();
    assert!(catch_unwind(AssertUnwindSafe(|| request.execute_observed(&mut probe))).is_err());
    let frozen = probe.snapshot();
    assert_eq!(frozen.status, ExecutionWorkStatusV1::Unwound);
    assert_eq!(frozen.account_starts, Some(1));
    assert_eq!(frozen.entered_scoring_bars, Some(1));
    assert_eq!(frozen.scored_bars, Some(1));
    assert_eq!(frozen.commands, Some(0));
    assert_eq!(frozen.fills, Some(0));
    assert!(!frozen.capture_complete);
    assert_eq!(
        request.execute_observed(&mut probe).err(),
        Some("execution work requires a fresh invocation probe".to_owned())
    );
    assert_eq!(probe.snapshot(), frozen);
}
