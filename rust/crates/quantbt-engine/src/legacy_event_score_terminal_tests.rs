//! Actual legacy reducer fixtures, not financial-account or meta-outcome tests.
//! The bankrupt fixture is NOT a valid meta outcome: liquidation is CENSORED
//! by the meta observer; financial BANKRUPT/CENSORED rules remain independent.
//! Legacy zero/positive-infinity scores below preserve conventions, not validity.
//! The entry fee of 2 is already in equity 998; this reducer has no fee input.

use super::*;

const HOUR_NS: i64 = NS_PER_DAY / 24;
const BAR_PERIODS: f64 = 8_760.0;
const TRADING_DAYS: i64 = 365;

fn hourly_calendar(start: i64, count: usize) -> Vec<i64> {
    (0..count)
        .map(|index| start + index as i64 * HOUR_NS)
        .collect()
}

fn captured_reducer(calendar: &[i64]) -> ReactiveOnlineScoreV1 {
    let mut reducer = ReactiveOnlineScoreV1::new(
        1_000.0,
        1,
        TRADING_DAYS,
        BAR_PERIODS,
        calendar[0],
        *calendar.last().unwrap(),
    )
    .unwrap();
    reducer.enable_work_capture();
    reducer
}

fn observe_fixture_mark(
    reducer: &mut ReactiveOnlineScoreV1,
    timestamp: i64,
    index: usize,
    terminal_equity: f64,
) {
    let (equity, position, initial_margin, maintenance_margin) = match index {
        0 => (1_000.0, 0.0, 0.0, 0.0),
        1 => (998.0, 20.0, 400.0, 10.0),
        _ => (terminal_equity, 0.0, 0.0, 0.0),
    };
    reducer
        .observe(
            timestamp,
            equity,
            &[position],
            initial_margin,
            maintenance_margin,
        )
        .unwrap();
}

fn full_calendar(calendar: &[i64], terminal_equity: f64) -> ReactiveOnlineScoreV1 {
    let mut reducer = captured_reducer(calendar);
    for (index, &timestamp) in calendar.iter().enumerate() {
        observe_fixture_mark(&mut reducer, timestamp, index, terminal_equity);
    }
    reducer
}

fn terminal_calendar(calendar: &[i64], terminal_equity: f64) -> ReactiveOnlineScoreV1 {
    let mut reducer = captured_reducer(calendar);
    for (index, &timestamp) in calendar[..3].iter().enumerate() {
        observe_fixture_mark(&mut reducer, timestamp, index, terminal_equity);
    }
    // Complete metric observations only, using each submitted timestamp.
    for &timestamp in &calendar[3..] {
        reducer
            .observe(timestamp, terminal_equity, &[0.0], 0.0, 0.0)
            .unwrap();
    }
    reducer
}

fn assert_close(actual: f64, expected: f64) {
    assert!(actual.is_finite() && expected.is_finite());
    assert!(
        (actual - expected).abs() <= 1e-12 * expected.abs().max(1.0),
        "actual {actual}, expected {expected}"
    );
}

fn assert_open_work(reducer: &ReactiveOnlineScoreV1, marks: u64, daily: u64) {
    assert_eq!(
        reducer.work_snapshot().unwrap(),
        ReducerWorkReceiptV1 {
            entered_marks: marks,
            completed_marks: marks,
            bar_samples: marks,
            daily_samples: daily,
            ..Default::default()
        }
    );
}

fn assert_sealed_work(
    reducer: &ReactiveOnlineScoreV1,
    marks: u64,
    daily: u64,
    population: &'static str,
    selected: u64,
) {
    assert_eq!(
        reducer.work_snapshot().unwrap(),
        ReducerWorkReceiptV1 {
            entered_marks: marks,
            completed_marks: marks,
            bar_samples: marks,
            daily_samples: daily,
            finalization_attempts: 1,
            finalized: true,
            selected_population: Some(population),
            selected_samples: Some(selected),
            invalid_reason: None,
        }
    );
}

#[test]
fn terminal_32h_full_calendar_matches_explicit_terminal_observations() {
    // Thirty-two hourly marks, 01:00 UTC through the following day's 08:00.
    let calendar = hourly_calendar(HOUR_NS, 32);
    assert_eq!(calendar[31], 32 * HOUR_NS);
    let mut sequential = full_calendar(&calendar, 0.0);
    let mut completed = terminal_calendar(&calendar, 0.0);
    assert_open_work(&sequential, 32, 0);
    assert_open_work(&completed, 32, 0);

    let expected = sequential.finish();
    let actual = completed.finish();
    assert_eq!(actual, expected);
    assert_sealed_work(&sequential, 32, 1, "daily_returns", 1);
    assert_sealed_work(&completed, 32, 1, "daily_returns", 1);
    assert_eq!(completed.bar.count, 32);
    assert_eq!(completed.daily_points, 2);
    assert_eq!(completed.daily.count, 1);
    assert_eq!(completed.daily.mean, 0.0);
    assert_eq!(actual.sharpe, 0.0);
    assert_eq!(actual.total_return_pct, -100.0);
    assert_eq!(actual.max_drawdown_pct, 100.0);
}

#[test]
fn terminal_legacy_zero_and_infinity_do_not_validate_bankruptcy() {
    let calendar = hourly_calendar(HOUR_NS, 32);
    let mut reducer = terminal_calendar(&calendar, 0.0);
    let score = reducer.finish();

    // Both UTC day closes are zero: the selected return is legacy 0 / 0 -> 0.
    assert_eq!(score.initial_capital, 1_000.0);
    assert_eq!(score.final_equity, 0.0);
    assert_eq!(score.total_return_pct, -100.0);
    assert_eq!(score.cagr_pct, -100.0);
    assert_eq!(score.sharpe, 0.0);
    assert_eq!(score.sortino, 0.0);
    assert_eq!(score.omega, f64::INFINITY);
    assert_eq!(score.profit_factor, f64::INFINITY);
    assert_eq!(score.max_drawdown_pct, 100.0);
    assert_close(score.avg_drawdown_pct, (0.002 + 30.0) / 31.0 * 100.0);
    assert_eq!(score.calmar, -1.0);
    assert_eq!(score.avg_win_pct, 0.0);
    assert_eq!(score.avg_loss_pct, 0.0);
    assert_eq!(score.expectancy_pct, 0.0);
    assert_eq!(score.long_hitrate_pct, 0.0);
    assert_eq!(score.short_hitrate_pct, 0.0);
    assert_eq!(score.num_trades, 3);
    assert_eq!(score.max_initial_margin, 400.0);
    assert_eq!(score.max_maintenance_margin, 10.0);
    assert_eq!(reducer.bar_loss_count, 2);
    assert_eq!(reducer.daily_loss_count, 0);
    assert_sealed_work(&reducer, 32, 1, "daily_returns", 1);
}

#[test]
fn terminal_prefix_only_same_32h_tape_is_a_population_counterexample() {
    let calendar = hourly_calendar(HOUR_NS, 32);
    let mut prefix = captured_reducer(&calendar);
    for (index, &timestamp) in calendar[..3].iter().enumerate() {
        observe_fixture_mark(&mut prefix, timestamp, index, 0.0);
    }
    let mut completed = terminal_calendar(&calendar, 0.0);
    assert_eq!(
        prefix.tape_start_timestamp_ns,
        completed.tape_start_timestamp_ns
    );
    assert_eq!(
        prefix.tape_end_timestamp_ns,
        completed.tape_end_timestamp_ns
    );
    let prefix_score = prefix.finish();
    let complete_score = completed.finish();

    // Prefix returns [0, -1/500, -1]: mean -167/500, sample variance 83167/250000.
    let expected_prefix_sharpe = -167.0 / 83_167.0_f64.sqrt() * BAR_PERIODS.sqrt();
    assert_close(prefix_score.sharpe, expected_prefix_sharpe);
    assert_eq!(complete_score.sharpe, 0.0);
    assert_ne!(prefix_score.sharpe, complete_score.sharpe);
    assert_eq!(prefix_score.profit_factor, 0.0);
    assert_eq!(complete_score.profit_factor, f64::INFINITY);
    assert_eq!(prefix_score.final_equity, complete_score.final_equity);
    assert_eq!(
        prefix_score.total_return_pct,
        complete_score.total_return_pct
    );
    assert_eq!(
        prefix_score.max_drawdown_pct,
        complete_score.max_drawdown_pct
    );
    assert_sealed_work(&prefix, 3, 0, "bar_returns", 3);
    assert_sealed_work(&completed, 32, 1, "daily_returns", 1);
}

#[test]
fn terminal_same_utc_day_preserves_all_eight_bar_returns() {
    let calendar = hourly_calendar(HOUR_NS, 8);
    let mut sequential = full_calendar(&calendar, 0.0);
    let mut completed = terminal_calendar(&calendar, 0.0);
    let score = completed.finish();
    assert_eq!(score, sequential.finish());

    // [0, -.002, -1, 0, 0, 0, 0, 0], including the actual initial zero.
    let mean = -501.0 / 4_000.0;
    let std = (1_749_007.0_f64 / 14_000_000.0).sqrt();
    assert_close(completed.bar.mean, mean);
    assert_close(completed.bar.std_ddof_one(), std);
    assert_close(score.sharpe, mean / std * BAR_PERIODS.sqrt());
    assert_close(score.avg_loss_pct, -50.1);
    assert_eq!(score.profit_factor, 0.0);
    assert_eq!(completed.daily_points, 1);
    assert_sealed_work(&completed, 8, 0, "bar_returns", 8);
    assert_sealed_work(&sequential, 8, 0, "bar_returns", 8);
}

#[test]
fn terminal_utc_offset_changes_daily_population_without_changing_marks() {
    let calendar = hourly_calendar(23 * HOUR_NS, 32);
    let mut sequential = full_calendar(&calendar, 0.0);
    let mut shifted = terminal_calendar(&calendar, 0.0);
    let score = shifted.finish();
    assert_eq!(score, sequential.finish());

    // UTC closes [1000, 0, 0] select [-1, 0], not the unshifted [0].
    assert_eq!(shifted.daily_points, 3);
    assert_eq!(shifted.daily.mean, -0.5);
    assert_close(score.sharpe, -(TRADING_DAYS as f64 / 2.0).sqrt());
    assert_eq!(score.profit_factor, 0.0);
    assert_eq!(score.avg_loss_pct, -100.0);
    assert_eq!(score.max_dd_duration_days, 2);
    assert_eq!(score.avg_dd_duration_days, 2);
    assert_sealed_work(&shifted, 32, 2, "daily_returns", 2);

    let mut unshifted = terminal_calendar(&hourly_calendar(HOUR_NS, 32), 0.0);
    let unshifted_score = unshifted.finish();
    assert_eq!(unshifted_score.sharpe, 0.0);
    assert_eq!(score.final_equity, unshifted_score.final_equity);
    assert_eq!(score.total_return_pct, unshifted_score.total_return_pct);
    assert_eq!(score.max_drawdown_pct, unshifted_score.max_drawdown_pct);
    assert_eq!(score.num_trades, unshifted_score.num_trades);
    assert_sealed_work(&unshifted, 32, 1, "daily_returns", 1);
}

#[test]
fn terminal_pre_epoch_calendar_uses_euclidean_utc_days() {
    let calendar = hourly_calendar(-2 * HOUR_NS, 5);
    let mut sequential = full_calendar(&calendar, 0.0);
    let mut completed = terminal_calendar(&calendar, 0.0);
    let score = completed.finish();
    assert_eq!(score, sequential.finish());

    // Day -1 closes at 998; day 0 closes at zero, giving one return of -1.
    assert_eq!(completed.daily_points, 2);
    assert_eq!(completed.daily.mean, -1.0);
    assert_eq!(score.sharpe, 0.0);
    assert_close(score.sortino, -(TRADING_DAYS as f64).sqrt());
    assert_eq!(score.avg_loss_pct, -100.0);
    assert_eq!(score.profit_factor, 0.0);
    assert_eq!(score.max_drawdown_pct, 100.0);
    assert_sealed_work(&completed, 5, 1, "daily_returns", 1);
}

#[test]
fn terminal_gapped_calendar_observes_only_submitted_timestamps() {
    let calendar = [
        HOUR_NS,
        2 * HOUR_NS,
        3 * HOUR_NS,
        2 * NS_PER_DAY + 5 * HOUR_NS,
        5 * NS_PER_DAY + 7 * HOUR_NS,
        5 * NS_PER_DAY + 9 * HOUR_NS,
    ];
    let mut sequential = full_calendar(&calendar, 0.0);
    let mut completed = terminal_calendar(&calendar, 0.0);
    assert_open_work(&completed, 6, 1);
    let score = completed.finish();
    assert_eq!(score, sequential.finish());

    // Only submitted UTC days 0, 2 and 5 exist; missing days are not invented.
    assert_eq!(completed.daily_points, 3);
    assert_eq!(completed.daily.mean, 0.0);
    assert_eq!(score.sharpe, 0.0);
    assert_eq!(score.profit_factor, f64::INFINITY);
    assert_eq!(score.num_trades, 3);
    assert_sealed_work(&completed, 6, 2, "daily_returns", 2);
    assert_sealed_work(&sequential, 6, 2, "daily_returns", 2);
}

#[test]
fn terminal_nonzero_flat_state_preserves_equity_and_account_peaks() {
    let calendar = hourly_calendar(HOUR_NS, 32);
    let mut sequential = full_calendar(&calendar, 250.0);
    let mut completed = terminal_calendar(&calendar, 250.0);
    let score = completed.finish();
    assert_eq!(score, sequential.finish());

    // Synthetic flat-state control: no assumed zero and no repeated fee of 2.
    assert_eq!(score.final_equity, 250.0);
    assert_eq!(completed.previous_equity, Some(250.0));
    assert_eq!(completed.previous_positions, vec![0.0]);
    assert_eq!(score.total_return_pct, -75.0);
    assert_eq!(score.max_drawdown_pct, 75.0);
    assert_close(score.avg_drawdown_pct, (0.002 + 30.0 * 0.75) / 31.0 * 100.0);
    assert_eq!(score.max_initial_margin, 400.0);
    assert_eq!(score.max_maintenance_margin, 10.0);
    assert_eq!(score.num_trades, 3);
    assert_eq!(completed.long_total, vec![1]);
    assert_eq!(completed.short_total, vec![0]);
    assert_eq!(completed.bar_loss_count, 2);
    assert_eq!(completed.bar_win_count, 0);
    assert_eq!(score.sharpe, 0.0);
    assert_sealed_work(&completed, 32, 1, "daily_returns", 1);
}

#[test]
fn terminal_work_advances_only_on_actual_observe_calls() {
    let calendar = hourly_calendar(HOUR_NS, 32);
    let mut reducer = captured_reducer(&calendar);
    assert_open_work(&reducer, 0, 0);
    for (index, &timestamp) in calendar[..3].iter().enumerate() {
        observe_fixture_mark(&mut reducer, timestamp, index, 0.0);
        assert_open_work(&reducer, index as u64 + 1, 0);
    }
    // Declaring a 32-mark tape did not fabricate its 29 remaining observations.
    assert_open_work(&reducer, 3, 0);
    for (index, &timestamp) in calendar[3..].iter().enumerate() {
        reducer.observe(timestamp, 0.0, &[0.0], 0.0, 0.0).unwrap();
        assert_open_work(&reducer, index as u64 + 4, 0);
    }
    assert_eq!(reducer.daily_points, 1);
    reducer.finish();
    assert_sealed_work(&reducer, 32, 1, "daily_returns", 1);
}

#[test]
fn terminal_duplicate_finish_is_invalid_not_idempotent_completion() {
    let mut reducer = terminal_calendar(&hourly_calendar(HOUR_NS, 32), 0.0);
    reducer.finish();
    assert_sealed_work(&reducer, 32, 1, "daily_returns", 1);
    reducer.finish();
    let receipt = reducer.work_snapshot().unwrap();

    // A second flush is not completion work and must not reseal the population.
    assert_eq!(receipt.finalization_attempts, 2);
    assert_eq!(receipt.invalid_reason, Some("DUPLICATE_FINALIZATION"));
    assert!(receipt.finalized);
    assert_eq!(receipt.entered_marks, 32);
    assert_eq!(receipt.completed_marks, 32);
    assert_eq!(receipt.bar_samples, 32);
    assert_eq!(receipt.daily_samples, 2);
    assert_eq!(receipt.selected_population, Some("daily_returns"));
    assert_eq!(receipt.selected_samples, Some(1));
}

#[test]
fn terminal_observation_after_finish_invalidates_work_receipt() {
    let calendar = hourly_calendar(HOUR_NS, 32);
    let mut reducer = captured_reducer(&calendar);
    for (index, &timestamp) in calendar[..3].iter().enumerate() {
        observe_fixture_mark(&mut reducer, timestamp, index, 0.0);
    }
    reducer.finish();
    assert_sealed_work(&reducer, 3, 0, "bar_returns", 3);
    reducer.observe(calendar[3], 0.0, &[0.0], 0.0, 0.0).unwrap();
    let receipt = reducer.work_snapshot().unwrap();

    assert_eq!(
        receipt.invalid_reason,
        Some("OBSERVATION_AFTER_FINALIZATION")
    );
    assert_eq!(receipt.entered_marks, 4);
    assert_eq!(receipt.completed_marks, 4);
    assert_eq!(receipt.bar_samples, 4);
    assert_eq!(receipt.daily_samples, 0);
    assert_eq!(receipt.finalization_attempts, 1);
    assert_eq!(receipt.selected_population, Some("bar_returns"));
    assert_eq!(receipt.selected_samples, Some(3));
}
