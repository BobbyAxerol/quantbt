use super::*;
use crate::legacy_event_score::ReactiveOnlineScoreV1;
use crate::{FullSession, MetricContractV2, ZeroBaseReturnPolicyV1};

const DAY: i64 = 86_400_000_000_000;
const HOUR: i64 = 3_600_000_000_000;

fn close(actual: f64, expected: f64) {
    assert!((actual - expected).abs() < 1e-9, "{actual} != {expected}");
}

fn score(
    clocks: &[i64],
    equity: &[f64],
    positions: &[&[f64]],
    days: i64,
) -> PublicEventScoreOutputV1 {
    let policy = PublicEventScorePolicyV1::from_timestamps(clocks, days).unwrap();
    let mut reducer = policy.fresh_reducer(equity[0], positions[0].len()).unwrap();
    for ((&time, &value), position) in clocks.iter().zip(equity).zip(positions) {
        reducer.observe(time, value, position, 0.0, 0.0).unwrap();
    }
    policy.finish(&mut reducer).unwrap()
}

#[test]
fn intraday_fallback_keeps_actual_first_zero_and_legacy_side_activity() {
    let output = score(
        &[0, HOUR, 2 * HOUR],
        &[100.0, 110.0, 99.0],
        &[&[0.0], &[1.0], &[0.0]],
        365,
    );
    assert_eq!(output.work.selected_population, Some("bar_returns"));
    assert_eq!(output.work.selected_samples, Some(3));
    close(output.policy.bar_annualization(), 8766.0);
    close(output.metrics.sharpe, 0.0);
    close(output.metrics.sortino, 0.0);
    close(output.metrics.omega, 1.0);
    close(output.metrics.cagr_pct, -1.0);
    close(output.metrics.calmar, -0.1);
    close(output.metrics.max_drawdown_pct, 10.0);
    close(output.metrics.long_hitrate_pct, 100.0);
    close(output.metrics.short_hitrate_pct, 0.0);
    close(output.metrics.avg_win_pct, 10.0);
    close(output.metrics.avg_loss_pct, -10.0);
    assert_eq!(output.metrics.num_trades, 3);
}

#[test]
fn daily_downside_uses_negative_samples_and_callers_trading_days() {
    let output = score(
        &[0, DAY, 2 * DAY, 3 * DAY],
        &[100.0, 110.0, 99.0, 118.8],
        &[&[0.0], &[1.0], &[1.0], &[0.0]],
        252,
    );
    assert_eq!(output.work.selected_population, Some("daily_returns"));
    assert_eq!(output.work.selected_samples, Some(3));
    assert_eq!(output.work.completed_marks, 4);
    close(output.metrics.sortino, (0.2 / 3.0) / 0.1 * 252.0_f64.sqrt());
    close(output.metrics.omega, 3.0);
    close(output.metrics.avg_win_pct, 15.0);
    close(output.metrics.avg_loss_pct, -10.0);
}

#[test]
fn no_loss_and_flat_series_keep_existing_infinities_not_native_v2_zero() {
    let positive = score(
        &[0, DAY, 2 * DAY],
        &[100.0, 110.0, 121.0],
        &[&[0.0][..]; 3],
        365,
    );
    assert!(positive.metrics.sortino.is_infinite());
    assert!(positive.metrics.omega.is_infinite());
    assert!(positive.metrics.profit_factor.is_infinite());
    let flat = score(&[0, DAY, 2 * DAY], &[100.0; 3], &[&[0.0, 0.0][..]; 3], 365);
    assert_eq!(flat.metrics.sharpe, 0.0);
    assert_eq!(flat.metrics.sortino, 0.0);
    assert!(flat.metrics.omega.is_infinite());
    assert!(flat.metrics.profit_factor.is_infinite());
    assert_eq!(flat.metrics.num_trades, 2); // Historical initial states, not closed trades.
}

#[test]
fn bankruptcy_tail_zero_returns_are_retained_and_cagr_is_minus_one() {
    let output = score(
        &[0, DAY, 2 * DAY, 3 * DAY],
        &[100.0, 0.0, 0.0, 0.0],
        &[&[0.0][..]; 4],
        365,
    );
    assert_eq!(output.work.daily_samples, 3);
    close(output.metrics.sharpe, -365.0_f64.sqrt() / 3.0_f64.sqrt());
    close(output.metrics.sortino, -365.0_f64.sqrt() / 3.0);
    close(output.metrics.cagr_pct, -100.0);
    close(output.metrics.max_drawdown_pct, 100.0);
    assert_eq!(output.metrics.max_dd_duration_days, 3);
}

#[test]
fn duration_counts_observed_daily_closes_not_missing_calendar_days() {
    let output = score(
        &[0, 10 * DAY, 11 * DAY],
        &[100.0, 90.0, 100.0],
        &[&[0.0][..]; 3],
        365,
    );
    assert_eq!(output.work.daily_samples, 2);
    assert_eq!(output.metrics.max_dd_duration_days, 1);
    assert_eq!(output.metrics.avg_dd_duration_days, 1);
}

#[test]
fn negative_epoch_days_use_floor_buckets_and_flush_terminal_day() {
    let output = score(&[-DAY, -1, 0], &[100.0, 110.0, 99.0], &[&[0.0][..]; 3], 365);
    assert_eq!(output.work.selected_population, Some("daily_returns"));
    assert_eq!(output.work.selected_samples, Some(1));
    close(output.metrics.sortino, -365.0_f64.sqrt());
}

#[test]
fn public_submicrosecond_elapsed_is_distinct_from_existing_native_reactive_default() {
    let output = score(&[0, 999], &[100.0, 110.0], &[&[0.0][..]; 2], 365);
    assert_eq!(output.policy.elapsed_days(), 0.0);
    assert_eq!(output.metrics.cagr_pct, 0.0);
    let mut legacy =
        ReactiveOnlineScoreV1::new(100.0, 1, 365, output.policy.bar_annualization(), 0, 999)
            .unwrap();
    legacy.observe(0, 100.0, &[0.0], 0.0, 0.0).unwrap();
    legacy.observe(999, 110.0, &[0.0], 0.0, 0.0).unwrap();
    close(legacy.finish().cagr_pct, 10.0);
    let policy = PublicEventScorePolicyV1::from_timestamps(&[-2, 1_997], 365).unwrap();
    assert_eq!(policy.elapsed_days(), 0.000001 / 86_400.0);
}

#[test]
fn annualization_uses_prepared_median_positive_delta_once_for_the_window() {
    let policy =
        PublicEventScorePolicyV1::from_timestamps(&[0, HOUR, 4 * HOUR, 6 * HOUR, 10 * HOUR], 252)
            .unwrap();
    close(policy.bar_annualization(), 31_557_600.0 / (2.5 * 3600.0));
    assert_eq!(policy.bars(), 5);
    assert_eq!(
        PublicEventScorePolicyV1::from_timestamps(&[10], 252)
            .unwrap()
            .bar_annualization(),
        252.0
    );
}

#[test]
fn malformed_or_unrepresentable_calendar_and_conventions_reject_before_observation() {
    for clocks in [
        vec![],
        vec![i64::MIN],
        vec![1, 1],
        vec![2, 1],
        vec![i64::MIN + 1, i64::MAX],
    ] {
        assert!(PublicEventScorePolicyV1::from_timestamps(&clocks, 365).is_err());
    }
    for days in [0, -1] {
        assert!(PublicEventScorePolicyV1::from_timestamps(&[0, HOUR], days).is_err());
    }
    let policy = PublicEventScorePolicyV1::from_timestamps(&[0, HOUR], 365).unwrap();
    assert!(policy.fresh_reducer(100.0, 0).is_err());
    let mut reducer = policy.fresh_reducer(100.0, 1).unwrap();
    reducer.observe(0, 100.0, &[0.0], 0.0, 0.0).unwrap();
    assert!(policy.finish(&mut reducer).is_err());
}

#[test]
fn duplicate_finalization_keeps_actual_work_error_instead_of_resealing() {
    let policy = PublicEventScorePolicyV1::from_timestamps(&[0], 365).unwrap();
    let mut reducer = policy.fresh_reducer(100.0, 1).unwrap();
    reducer.observe(0, 100.0, &[0.0], 0.0, 0.0).unwrap();
    policy.finish(&mut reducer).unwrap();
    assert!(policy.finish(&mut reducer).is_err());
}

fn data() -> Arc<FullMarketData> {
    Arc::new(
        FullMarketData::new(
            vec![0, HOUR, 2 * HOUR],
            vec![100.0; 3],
            vec![100.0; 3],
            vec![100.0; 3],
            vec![100.0; 3],
            vec![1.0; 3],
            vec![0.0; 3],
            vec![false; 3],
            1,
        )
        .unwrap(),
    )
}

#[test]
fn prepared_metric_source_is_pointer_and_exact_view_bound_not_equal_content_only() {
    let market = data();
    let prepared = PublicEventScorePreparationV1::new(Arc::clone(&market), 1, 3, 365).unwrap();
    prepared.validate_source(&market, (1, 3)).unwrap();
    assert!(prepared.validate_source(&data(), (1, 3)).is_err());
    assert!(prepared.validate_source(&market, (0, 3)).is_err());
    assert!(PublicEventScorePreparationV1::new(market, 2, 2, 365).is_err());
}

#[test]
fn metric_setter_preserves_explicit_zero_base_policy_and_failed_validation_is_atomic() {
    let mut owner = FullSession::new(
        data(),
        vec![1.0],
        vec![2.0],
        vec![0.0],
        100.0,
        0.005,
        0.0,
        false,
    )
    .unwrap();
    let policy = MetricContractV2::default()
        .with_zero_base_return_policy(ZeroBaseReturnPolicyV1::LegacyZero);
    owner.set_metric_contract(policy).unwrap();
    assert_eq!(
        owner.metric_contract.zero_base_return_policy,
        ZeroBaseReturnPolicyV1::LegacyZero
    );
    let bad = MetricContractV2 {
        annualization_factor: f64::NAN,
        ..MetricContractV2::default()
    };
    assert!(owner.set_metric_contract(bad).is_err());
    assert_eq!(owner.metric_contract, policy);
}
