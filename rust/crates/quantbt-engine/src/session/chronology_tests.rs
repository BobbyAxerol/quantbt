//! Independent small-account witnesses for the explicit chronological owner.
use super::chronology::{
    ChronologicalOHLCV1, ChronologyPhaseV1, ChronologyRecordV1, ModeledPathV1,
};
use super::*;

type Command = ([i64; CODE_WIDTH], [f64; VALUE_WIDTH], i64);

fn market(bars: &[[f64; 4]]) -> Arc<FullMarketData> {
    Arc::new(
        FullMarketData::new(
            (1..=bars.len() as i64).map(|i| i * 10).collect(),
            bars.iter().map(|b| b[0]).collect(),
            bars.iter().map(|b| b[1]).collect(),
            bars.iter().map(|b| b[2]).collect(),
            bars.iter().map(|b| b[3]).collect(),
            vec![0.0; bars.len()],
            vec![0.0; bars.len()],
            vec![false; bars.len()],
            1,
        )
        .unwrap(),
    )
}

fn engine(data: Arc<FullMarketData>, path: ModeledPathV1, fee: f64) -> FullSession {
    let count = data.n_bars;
    let mut owner = FullSession::new(
        data,
        vec![1.0],
        vec![2.0],
        vec![fee],
        1000.0,
        0.005,
        0.0,
        true,
    )
    .unwrap();
    owner
        .set_chronological_ohlc(
            ChronologicalOHLCV1::new((0..count as i64).map(|i| i * 10).collect(), path),
            vec![0.0],
        )
        .unwrap();
    owner
}

fn place(id: i64, side: i64, quantity: f64) -> Command {
    let mut code = [0; CODE_WIDTH];
    code[0] = ACTION_PLACE;
    code[2] = side;
    code[3] = ORDER_MARKET;
    code[4] = TIF_GTC;
    code[6] = id;
    code[7] = -1;
    code[8] = -1;
    code[9] = -1;
    code[10] = -1;
    (code, [quantity, 0.0, 0.0], -1)
}

fn limit(id: i64, side: i64, quantity: f64, price: f64) -> Command {
    let mut command = place(id, side, quantity);
    command.0[3] = ORDER_LIMIT;
    command.1[1] = price;
    command
}

fn reduce(mut command: Command) -> Command {
    command.0[5] = 1;
    command
}

fn run(owner: &mut FullSession, bar: usize, commands: &[Command], mask: u8) -> FullStepResult {
    let codes: Vec<_> = commands.iter().flat_map(|row| row.0).collect();
    let values: Vec<_> = commands.iter().flat_map(|row| row.1).collect();
    let expiry: Vec<_> = commands.iter().map(|row| row.2).collect();
    let result = owner
        .step_with_mask(bar, &codes, &values, &expiry, commands.len(), mask)
        .unwrap();
    owner.validate_lifecycle_indexes().unwrap();
    result
}

fn close(actual: f64, expected: f64) {
    assert!(
        (actual - expected).abs() < 1e-9,
        "actual={actual}, expected={expected}"
    );
}

#[test]
fn solvent_open_exit_precedes_later_adverse_wick_both_paths_and_sides() {
    for path in [ModeledPathV1::OHLC, ModeledPathV1::OLHC] {
        for side in [SIDE_BUY, SIDE_SELL] {
            let data = market(&[[100.0; 4], [100.0; 4], [100.0, 160.0, 40.0, 100.0]]);
            let mut owner = engine(data, path, 0.0004);
            run(&mut owner, 0, &[], OUTPUT_ALL);
            let entry = run(&mut owner, 1, &[place(1, side, 19.0)], OUTPUT_ALL);
            let exit = run(&mut owner, 2, &[reduce(place(2, -side, 19.0))], OUTPUT_ALL);
            assert_eq!((entry.fill_count, exit.fill_count), (1, 1));
            assert!(!exit.liquidated);
            close(exit.equity, 998.48);
            assert_eq!(exit.positions, vec![0.0]);
        }
    }
}

#[test]
fn solvent_gaps_allow_reduce_only_with_negative_free_initial_margin() {
    for path in [ModeledPathV1::OHLC, ModeledPathV1::OLHC] {
        for (side, opening, expected, fees) in [
            (SIDE_BUY, 80.0, 618.632, 1.368),
            (SIDE_SELL, 120.0, 618.328, 1.672),
        ] {
            let data = market(&[[100.0; 4], [100.0; 4], [opening; 4]]);
            let mut owner = engine(data, path, 0.0004);
            run(&mut owner, 0, &[], OUTPUT_ALL);
            let entry = run(&mut owner, 1, &[place(1, side, 19.0)], OUTPUT_ALL);
            let projection = owner.project_pre_command_account_v1(2).unwrap();
            assert!(projection.equity < projection.initial_margin);
            assert!(projection.equity > projection.maintenance_margin);
            let exit = run(&mut owner, 2, &[reduce(place(2, -side, 19.0))], OUTPUT_ALL);
            close(exit.equity, expected);
            close(entry.fee + exit.fee, fees);
            assert_eq!(exit.fill_count, 1);
            assert!(!exit.liquidated);
        }
    }
}

#[test]
fn genuine_opening_under_maintenance_and_insolvency_precede_exit() {
    for path in [ModeledPathV1::OHLC, ModeledPathV1::OLHC] {
        for (side, opening, expected) in [
            (SIDE_BUY, 47.6, 3.64),
            (SIDE_SELL, 151.9, 13.14),
            (SIDE_BUY, 40.0, -140.76),
            (SIDE_SELL, 160.0, -140.76),
        ] {
            let mut owner = engine(
                market(&[[100.0; 4], [100.0; 4], [opening; 4]]),
                path,
                0.0004,
            );
            run(&mut owner, 0, &[], OUTPUT_ALL);
            run(&mut owner, 1, &[place(1, side, 19.0)], OUTPUT_ALL);
            let result = run(&mut owner, 2, &[reduce(place(2, -side, 19.0))], OUTPUT_ALL);
            assert!(result.liquidated);
            assert_eq!(result.fill_count, 0);
            close(result.equity, 0.0);
            let point = owner.chronological_liquidation().unwrap();
            close(point.equity, expected);
            assert!(point.equity <= point.maintenance_margin);
            assert_eq!(point.point.phase, ChronologyPhaseV1::Open);
            assert_eq!(point.positions, vec![side as f64 * 19.0]);
        }
    }
}

#[test]
fn opening_admission_and_fill_do_not_read_future_close() {
    for ending in [50.0, 200.0] {
        let mut owner = engine(
            market(&[[100.0; 4], [100.0, 200.0, 50.0, ending]]),
            ModeledPathV1::OHLC,
            0.0,
        );
        run(&mut owner, 0, &[], OUTPUT_ALL);
        let result = run(&mut owner, 1, &[place(1, SIDE_BUY, 19.0)], OUTPUT_ALL);
        assert_eq!(result.fill_count, 1);
        close(result.fills[0][4], 100.0);
        close(result.fills[0][3], 19.0);
    }
}

#[test]
fn actual_fill_price_controls_minimum_notional_not_future_close() {
    for (minimum, fills) in [(150.0, 0), (90.0, 1)] {
        for ending in [50.0, 200.0] {
            let data = market(&[[100.0; 4], [100.0, 200.0, 50.0, ending]]);
            let mut owner = FullSession::new(
                data,
                vec![1.0],
                vec![2.0],
                vec![0.0],
                1000.0,
                0.005,
                0.0,
                false,
            )
            .unwrap();
            owner
                .set_chronological_ohlc(
                    ChronologicalOHLCV1::new(vec![0, 10], ModeledPathV1::OHLC),
                    vec![minimum],
                )
                .unwrap();
            run(&mut owner, 0, &[], OUTPUT_ALL);
            let result = run(&mut owner, 1, &[place(1, SIDE_BUY, 1.0)], OUTPUT_ALL);
            assert_eq!(result.fill_count, fills);
            if fills == 0 {
                assert!(
                    result
                        .events
                        .iter()
                        .any(|event| event[0] == EVENT_REJECT && event[5] == 8)
                );
                close(result.equity, 1000.0);
            } else {
                close(result.fills[0][4], 100.0);
            }
        }
    }
}

#[test]
fn stop_limit_uses_only_suffix_after_trigger_not_consumed_low() {
    for path in [ModeledPathV1::OHLC, ModeledPathV1::OLHC] {
        let mut owner = engine(
            market(&[[100.0; 4], [100.0, 110.0, 99.0, 107.0], [99.0; 4]]),
            path,
            0.0,
        );
        run(&mut owner, 0, &[], OUTPUT_ALL);
        let mut stop = limit(1, SIDE_BUY, 1.0, 100.0);
        stop.0[3] = ORDER_STOP_LIMIT;
        stop.1[2] = 105.0;
        let result = run(&mut owner, 1, &[stop], OUTPUT_ALL);
        assert!(
            owner
                .chronological_records()
                .iter()
                .any(|row| matches!(row, ChronologyRecordV1::Trigger { order_id: 1, .. }))
        );
        if path == ModeledPathV1::OLHC {
            assert_eq!(result.fill_count, 0);
            assert_eq!(result.positions, vec![0.0]);
            let next = run(&mut owner, 2, &[], OUTPUT_ALL);
            assert_eq!(next.fill_count, 1);
            close(next.fills[0][4], 99.0);
        } else {
            assert_eq!(result.fill_count, 1);
            close(result.fills[0][4], 100.0);
        }
    }
}

#[test]
fn activated_child_cannot_reuse_high_before_limit_parent_fill() {
    let mut owner = engine(
        market(&[[100.0; 4], [100.0, 120.0, 90.0, 100.0], [116.0; 4]]),
        ModeledPathV1::OHLC,
        0.0,
    );
    run(&mut owner, 0, &[], OUTPUT_ALL);
    let parent = limit(1, SIDE_BUY, 1.0, 95.0);
    let mut child = reduce(limit(2, SIDE_SELL, 1.0, 115.0));
    child.0[8] = 1;
    child.0[11] = ACTIVATION_ON_PARENT_FIRST_FILL;
    let first = run(&mut owner, 1, &[parent, child], OUTPUT_ALL);
    assert_eq!(first.fill_count, 1);
    close(first.fills[0][4], 95.0);
    assert_eq!(first.positions, vec![1.0]);
    let next = run(&mut owner, 2, &[], OUTPUT_ALL);
    assert_eq!(next.fill_count, 1);
    close(next.fills[0][4], 116.0);
    close(next.equity, 1021.0);
    assert_eq!(next.positions, vec![0.0]);
}

#[test]
fn untriggered_ioc_and_fok_wait_until_stop_crossing() {
    for tif in [TIF_IOC, TIF_FOK] {
        let mut owner = engine(
            market(&[[100.0; 4], [100.0, 110.0, 99.0, 108.0]]),
            ModeledPathV1::OHLC,
            0.0,
        );
        run(&mut owner, 0, &[], OUTPUT_ALL);
        let mut stop = place(1, SIDE_BUY, 1.0);
        stop.0[3] = ORDER_STOP_MARKET;
        stop.0[4] = tif;
        stop.1[2] = 105.0;
        let result = run(&mut owner, 1, &[stop], OUTPUT_ALL);
        assert_eq!(result.fill_count, 1);
        close(result.fills[0][4], 105.0);
        assert_eq!(result.canceled_count, 0);
    }
}

fn funding_market() -> Arc<FullMarketData> {
    let mut data = (*market(&[[100.0; 4], [100.0; 4], [100.0, 120.0, 90.0, 100.0]])).clone();
    data.funding[2] = 0.1;
    data.funding_mask[2] = true;
    Arc::new(data)
}

fn closing_stop() -> Command {
    let mut stop = limit(2, SIDE_BUY, 1.0, 100.0);
    stop.0[3] = ORDER_STOP_LIMIT;
    stop.1[2] = 115.0;
    stop
}

#[test]
fn funding_uses_carried_actual_position_before_fill_at_close() {
    let mut owner = engine(funding_market(), ModeledPathV1::OLHC, 0.0);
    run(&mut owner, 0, &[], OUTPUT_ALL);
    run(&mut owner, 1, &[place(1, SIDE_BUY, 1.0)], OUTPUT_ALL);
    let result = run(&mut owner, 2, &[closing_stop()], OUTPUT_ALL);
    assert_eq!(result.fill_count, 1);
    close(result.fills[0][4], 100.0);
    close(result.funding, 10.0);
    close(result.equity, 990.0);
    assert_eq!(result.positions, vec![2.0]);
    assert!(owner.chronological_records().iter().any(|record| matches!(record,
        ChronologyRecordV1::Funding{positions,amount,..} if *amount==10.0 && positions==&vec![1.0])));
}

#[test]
fn exact_open_and_close_expiry_are_before_matching_at_that_boundary() {
    for expiry in [20, 30] {
        let mut owner = engine(funding_market(), ModeledPathV1::OLHC, 0.0);
        run(&mut owner, 0, &[], OUTPUT_ALL);
        run(&mut owner, 1, &[place(1, SIDE_BUY, 1.0)], OUTPUT_ALL);
        let mut stop = closing_stop();
        stop.0[4] = TIF_GTD;
        stop.2 = expiry;
        let result = run(&mut owner, 2, &[stop], OUTPUT_ALL);
        assert_eq!(result.fill_count, 0);
        assert_eq!(result.canceled_count, 1);
        close(result.funding, 10.0);
        let expired = result
            .events
            .iter()
            .position(|event| event[0] == EVENT_EXPIRE)
            .unwrap() as i64;
        let spans: Vec<_> = owner
            .chronological_records()
            .iter()
            .filter_map(|record| match record {
                ChronologyRecordV1::PhaseSpan {
                    point,
                    event_start,
                    event_end,
                    ..
                } if *event_start <= expired && expired < *event_end => Some(point.phase),
                _ => None,
            })
            .collect();
        assert_eq!(
            spans,
            vec![if expiry == 20 {
                ChronologyPhaseV1::Open
            } else {
                ChronologyPhaseV1::Close
            }]
        );
        for event in 0..result.event_count {
            assert_eq!(owner.chronological_records().iter().filter(|record| matches!(record,
                ChronologyRecordV1::PhaseSpan{event_start,event_end,..} if *event_start<=event && event<*event_end)).count(),1);
        }
    }
}

#[test]
fn funding_liquidation_preserves_pre_zero_money_and_inventory_witness() {
    let mut data = (*market(&[[100.0; 4], [100.0; 4], [100.0, 105.0, 100.0, 105.0]])).clone();
    data.funding[2] = 0.6;
    data.funding_mask[2] = true;
    let mut owner = engine(Arc::new(data), ModeledPathV1::OHLC, 0.0004);
    run(&mut owner, 0, &[], OUTPUT_ALL);
    run(&mut owner, 1, &[place(1, SIDE_BUY, 19.0)], OUTPUT_ALL);
    let result = run(&mut owner, 2, &[], OUTPUT_ALL);
    assert!(result.liquidated);
    assert_eq!(result.fill_count, 0);
    close(result.funding, 1197.0);
    close(result.equity, 0.0);
    let witness = owner.chronological_liquidation().unwrap();
    close(witness.equity, -102.76);
    assert_eq!(witness.positions, vec![19.0]);
    assert_eq!(witness.prices, vec![105.0]);
    assert_eq!(witness.reason, LIQ_AFTER_FUNDING);
    assert_eq!(witness.point.phase, ChronologyPhaseV1::Close);
}

#[test]
fn every_fill_checks_maintenance_before_the_next_candidate_can_rescue_it() {
    let mut owner = engine(market(&[[100.0; 4], [100.0; 4]]), ModeledPathV1::OHLC, 0.0);
    owner.maintenance_ratio = 0.9;
    run(&mut owner, 0, &[], OUTPUT_ALL);
    let result = run(
        &mut owner,
        1,
        &[place(1, SIDE_BUY, 19.0), reduce(place(2, SIDE_SELL, 19.0))],
        OUTPUT_ALL,
    );
    assert!(result.liquidated);
    assert_eq!(result.fill_count, 1);
    assert_eq!(result.liquidation_reason, LIQ_AFTER_ORDER);
    let point = owner.chronological_liquidation().unwrap();
    close(point.equity, 1000.0);
    close(point.maintenance_margin, 1710.0);
}

#[test]
fn pre_command_projection_uses_open_and_leaves_owner_and_cache_unchanged() {
    let mut owner = engine(
        market(&[[100.0; 4], [100.0; 4], [90.0, 200.0, 80.0, 200.0]]),
        ModeledPathV1::OHLC,
        0.0,
    );
    run(&mut owner, 0, &[], OUTPUT_ALL);
    run(&mut owner, 1, &[place(1, SIDE_BUY, 1.0)], OUTPUT_ALL);
    let versions = owner.derived_account_versions();
    let projection = owner.project_pre_command_account_v1(2).unwrap();
    close(projection.equity, 990.0);
    close(projection.initial_margin, 45.0);
    close(projection.funding, 0.0);
    close(owner.equity, 1000.0);
    assert_eq!(owner.derived_account_versions(), versions);
    let result = run(
        &mut owner,
        2,
        &[reduce(place(2, SIDE_SELL, 1.0))],
        OUTPUT_ALL,
    );
    close(result.equity, 990.0);
    let cached = owner.post_execution_account_snapshot(2).unwrap();
    assert_eq!(
        cached,
        owner.recompute_post_execution_account_snapshot(2).unwrap()
    );
}

#[test]
fn score_and_detail_retention_have_identical_finance_and_phase_records() {
    let data = funding_market();
    let mut detailed = engine(Arc::clone(&data), ModeledPathV1::OLHC, 0.0004);
    let mut score = engine(data, ModeledPathV1::OLHC, 0.0004);
    for (bar, commands) in [
        (0, vec![]),
        (1, vec![place(1, SIDE_BUY, 1.0)]),
        (2, vec![closing_stop()]),
    ] {
        let a = run(&mut detailed, bar, &commands, OUTPUT_ALL);
        let b = run(&mut score, bar, &commands, 0);
        close(a.equity, b.equity);
        close(a.fee, b.fee);
        close(a.funding, b.funding);
        close(a.turnover, b.turnover);
        assert_eq!((a.fill_count, a.event_count), (b.fill_count, b.event_count));
        assert_eq!(detailed.positions, score.positions);
        assert_eq!(
            detailed.chronological_records(),
            score.chronological_records()
        );
        assert!(b.fills.is_empty() && b.events.is_empty() && b.positions.is_empty());
    }
}

#[test]
fn rollback_abort_reset_and_committed_checkpoint_restore_same_owner_state() {
    let data = market(&[[100.0; 4], [100.0; 4], [110.0; 4]]);
    let mut owner = engine(Arc::clone(&data), ModeledPathV1::OLHC, 0.0004);
    run(&mut owner, 0, &[], OUTPUT_ALL);
    owner.begin_bar_transaction(1).unwrap();
    let first = run(&mut owner, 1, &[place(1, SIDE_BUY, 1.0)], OUTPUT_ALL);
    owner.retry_bar_transaction().unwrap();
    let retry = run(&mut owner, 1, &[place(1, SIDE_BUY, 1.0)], OUTPUT_ALL);
    close(first.equity, retry.equity);
    owner.abort_bar_transaction().unwrap();
    close(owner.equity, 1000.0);
    assert_eq!(owner.next_bar(), 1);
    assert!(owner.chronological_records().is_empty());
    assert_eq!(owner.parent_outcome_record_count(), 0);
    run(&mut owner, 1, &[place(1, SIDE_BUY, 1.0)], OUTPUT_ALL);
    let checkpoint = owner
        .checkpoint_session(CallerStateV1::new("test-v1".into(), vec![7]).unwrap())
        .unwrap();
    let mut restored = engine(Arc::clone(&data), ModeledPathV1::OLHC, 0.0004);
    assert_eq!(
        restored
            .restore_session(&checkpoint, "test-v1")
            .unwrap()
            .bytes(),
        &[7]
    );
    let a = run(
        &mut owner,
        2,
        &[reduce(place(2, SIDE_SELL, 1.0))],
        OUTPUT_ALL,
    );
    let b = run(
        &mut restored,
        2,
        &[reduce(place(2, SIDE_SELL, 1.0))],
        OUTPUT_ALL,
    );
    assert_eq!(a.fills, b.fills);
    close(a.equity, b.equity);
    assert_eq!(
        owner.chronological_records(),
        restored.chronological_records()
    );
    owner.reset();
    assert!(owner.chronological_records().is_empty());
    assert_eq!(owner.parent_outcome_record_count(), 0);
    run(&mut owner, 0, &[], OUTPUT_ALL);
    let again = run(&mut owner, 1, &[place(1, SIDE_BUY, 1.0)], OUTPUT_ALL);
    close(again.equity, first.equity);
    let mut wrong = engine(data, ModeledPathV1::OHLC, 0.0004);
    assert!(wrong.restore_session(&checkpoint, "test-v1").is_err());
    close(wrong.equity, 1000.0);
}

#[test]
fn malformed_profile_and_bare_code_fail_before_financial_mutation() {
    let data = market(&[[100.0; 4], [100.0; 4]]);
    for openings in [vec![0], vec![10, 20], vec![0, 9]] {
        let mut owner = FullSession::new(
            Arc::clone(&data),
            vec![1.0],
            vec![2.0],
            vec![0.0],
            1000.0,
            0.005,
            0.0,
            false,
        )
        .unwrap();
        assert!(
            owner
                .set_chronological_ohlc(
                    ChronologicalOHLCV1::new(openings, ModeledPathV1::OHLC),
                    vec![0.0]
                )
                .is_err()
        );
        assert_eq!(
            owner.event_contract_code,
            CONTRACT_EVENT_LIFECYCLE_V2_NEXT_BAR_CLOSE
        );
        close(owner.equity, 1000.0);
    }
    let mut owner = FullSession::new(
        data,
        vec![1.0],
        vec![2.0],
        vec![0.0],
        1000.0,
        0.005,
        0.0,
        false,
    )
    .unwrap();
    owner.event_contract_code = 4;
    assert!(owner.step(0, &[], &[], &[], 0).is_err());
    assert!(owner.project_pre_command_account_v1(0).is_err());
    assert_eq!(owner.next_bar(), 0);
    close(owner.equity, 1000.0);
    assert_eq!(owner.positions, vec![0.0]);
}

#[test]
fn frozen_legacy_v3_keeps_its_original_wick_counterexample() {
    let data = market(&[[100.0; 4], [100.0; 4], [100.0, 160.0, 40.0, 100.0]]);
    let mut owner = FullSession::new(
        data,
        vec![1.0],
        vec![2.0],
        vec![0.0004],
        1000.0,
        0.005,
        0.0,
        false,
    )
    .unwrap();
    owner
        .set_event_contract(CONTRACT_EVENT_LIFECYCLE_V3_NEXT_OPEN)
        .unwrap();
    run(&mut owner, 0, &[], OUTPUT_ALL);
    run(&mut owner, 1, &[place(1, SIDE_BUY, 19.0)], OUTPUT_ALL);
    let result = run(
        &mut owner,
        2,
        &[reduce(place(2, SIDE_SELL, 19.0))],
        OUTPUT_ALL,
    );
    assert!(result.liquidated);
    assert_eq!(result.fill_count, 0);
    close(result.equity, 0.0);
}

#[test]
fn joint_path_does_not_mix_incompatible_adverse_extrema_between_symbols() {
    let data = Arc::new(
        FullMarketData::new(
            vec![10, 20, 30],
            vec![100.0; 6],
            vec![100.0, 100.0, 100.0, 100.0, 150.0, 150.0],
            vec![100.0, 100.0, 100.0, 100.0, 50.0, 50.0],
            vec![100.0; 6],
            vec![0.0; 6],
            vec![0.0; 6],
            vec![false; 3],
            2,
        )
        .unwrap(),
    );
    let mut owner = FullSession::new(
        data,
        vec![1.0; 2],
        vec![10.0; 2],
        vec![0.0; 2],
        1000.0,
        0.005,
        0.0,
        false,
    )
    .unwrap();
    owner
        .set_chronological_ohlc(
            ChronologicalOHLCV1::new(vec![0, 10, 20], ModeledPathV1::OHLC),
            vec![0.0; 2],
        )
        .unwrap();
    run(&mut owner, 0, &[], OUTPUT_ALL);
    let long = place(1, SIDE_BUY, 15.0);
    let mut short = place(2, SIDE_SELL, 15.0);
    short.0[1] = 1;
    run(&mut owner, 1, &[long, short], OUTPUT_ALL);
    let result = run(&mut owner, 2, &[], OUTPUT_ALL);
    assert!(!result.liquidated);
    close(result.equity, 1000.0);
    assert_eq!(result.positions, vec![15.0, -15.0]);
}

#[test]
fn trigger_and_funding_offsets_locate_extra_events_without_timestamp_sorting() {
    let mut owner = engine(funding_market(), ModeledPathV1::OLHC, 0.0);
    run(&mut owner, 0, &[], OUTPUT_ALL);
    run(&mut owner, 1, &[place(1, SIDE_BUY, 1.0)], OUTPUT_ALL);
    let result = run(&mut owner, 2, &[closing_stop()], OUTPUT_ALL);
    assert_eq!((result.event_count, result.fill_count), (2, 1));
    let mut observed = Vec::new();
    for record in owner.chronological_records() {
        match record {
            ChronologyRecordV1::Trigger {
                event_offset,
                fill_offset,
                order_id,
                ..
            } => {
                observed.push(("trigger", *event_offset, *fill_offset));
                assert_eq!(*order_id, 2);
            }
            ChronologyRecordV1::Funding {
                event_offset,
                fill_offset,
                amount,
                ..
            } => {
                observed.push(("funding", *event_offset, *fill_offset));
                close(*amount, 10.0);
            }
            _ => {}
        }
    }
    assert_eq!(observed, vec![("trigger", 1, 0), ("funding", 1, 0)]);
}

#[test]
fn liquidation_offset_is_after_actual_fill_and_before_pending_cancel() {
    let mut owner = engine(market(&[[100.0; 4], [100.0; 4]]), ModeledPathV1::OHLC, 0.0);
    owner.maintenance_ratio = 0.9;
    run(&mut owner, 0, &[], OUTPUT_ALL);
    let result = run(
        &mut owner,
        1,
        &[place(1, SIDE_BUY, 19.0), reduce(place(2, SIDE_SELL, 19.0))],
        OUTPUT_ALL,
    );
    let point = owner.chronological_liquidation().unwrap();
    assert_eq!((point.event_offset, point.fill_offset), (3, 1));
    assert_eq!(result.events[2][0], EVENT_FILL);
    assert_eq!(result.events[3][0], EVENT_CANCEL);
}

#[test]
fn typed_fill_buffers_preserve_external_ids_above_float_exactness() {
    let mut owner = engine(
        market(&[[100.0; 4], [100.0; 4]]),
        ModeledPathV1::OHLC,
        0.0004,
    );
    run(&mut owner, 0, &[], OUTPUT_ALL);
    let command = place((1_i64 << 60) + 7, SIDE_BUY, 1.0);
    let mut buffers = StepBuffers::default();
    let result = owner
        .step_with_buffers(
            1,
            &command.0,
            &command.1,
            &[command.2],
            1,
            OUTPUT_ALL,
            false,
            &mut buffers,
        )
        .unwrap();
    assert!(result.fills.is_empty());
    assert_eq!(result.fill_count, 1);
    assert_eq!(buffers.fills.order_id, vec![(1_i64 << 60) + 7]);
    close(result.equity, 999.96);
}

#[test]
fn native_profile_and_minimum_witnesses_survive_reset_without_mutable_aliases() {
    let mut owner = engine(market(&[[100.0; 4], [100.0; 4]]), ModeledPathV1::OLHC, 0.0);
    assert_eq!(
        owner.chronological_profile().unwrap().opening_ns(),
        &[0, 10]
    );
    assert_eq!(owner.chronological_minimum_notionals(), Some(&[0.0][..]));
    run(&mut owner, 0, &[], OUTPUT_ALL);
    owner.reset();
    assert_eq!(
        owner.chronological_profile().unwrap().path(),
        ModeledPathV1::OLHC
    );
    assert!(owner.chronological_records().is_empty());
}
