//! Independent small-account witnesses for the explicit chronological owner.
use super::chronology::{
    ChronologicalOHLCV1, ChronologyPhaseV1, ChronologyRecordV1, ModeledPathV1,
};
use super::*;

#[path = "cancel_scope_tests.rs"]
mod cancel_scope_tests;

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

fn order_view_action(action: i64, order_id: i64, target_id: i64) -> Command {
    let mut command = place(order_id, SIDE_BUY, 1.0);
    command.0[0] = action;
    command.0[7] = target_id;
    if action == ACTION_CANCEL_ALL {
        command.0[1] = -1;
        command.0[2] = 0;
        command.0[3] = -1;
    }
    command
}

#[test]
fn chronology_order_views_all_actions_empty_cancel_all_and_exact_ids() {
    let exact = (1_i64 << 53) + 1;
    for mask in [0, OUTPUT_ALL] {
        let mut owner = engine(market(&[[100.0; 4]; 2]), ModeledPathV1::OHLC, 0.0);
        owner.set_chronological_order_views(true).unwrap();
        run(&mut owner, 0, &[], mask);
        let mut amend = order_view_action(ACTION_AMEND, -1, exact);
        amend.1 = [2.0, 55.0, 0.0];
        let mut replace = limit(exact + 1, SIDE_BUY, 3.0, 60.0);
        replace.0[0] = ACTION_REPLACE;
        replace.0[7] = exact;
        let mut commands = vec![
            limit(exact, SIDE_BUY, 1.0, 50.0),
            amend,
            replace,
            order_view_action(ACTION_CANCEL, -1, exact),
            order_view_action(ACTION_CANCEL_ALL, -1, -1),
            limit(exact + 2, SIDE_BUY, 1.0, 50.0),
            limit(exact + 3, SIDE_SELL, 1.0, 150.0),
            order_view_action(ACTION_CANCEL_ALL, -1, -1),
        ];
        for (index, command) in commands.iter_mut().enumerate() {
            command.0[12] = exact + 100 + index as i64;
        }
        let output = run(&mut owner, 1, &commands, mask);
        let dispositions = owner.chronological_command_dispositions().unwrap();
        assert_eq!(dispositions.len(), commands.len());
        assert_eq!(output.event_count, 8);
        assert_eq!(output.fill_count, 0);
        for (index, row) in dispositions.iter().enumerate() {
            assert_eq!(row.local_row, index as i64);
            assert_eq!(row.source_command_index, commands[index].0[12]);
            assert_eq!(
                (row.action, row.order_id, row.target_id),
                (
                    commands[index].0[0],
                    commands[index].0[6],
                    commands[index].0[7]
                )
            );
            assert!(row.accepted);
            assert_eq!(row.reject_code, 0);
            assert_eq!(
                (row.legacy_event_start, row.legacy_event_end),
                (index as i64, index as i64 + 1)
            );
        }
        assert_eq!(
            dispositions
                .iter()
                .map(|row| row.canceled_count)
                .collect::<Vec<_>>(),
            vec![0, 0, 0, 1, 0, 0, 0, 2]
        );
        assert!(owner.chronological_active_orders().order_id.is_empty());
    }
}

#[test]
fn chronology_order_views_early_rejections_and_count_only_reason_evidence() {
    for mask in [0, OUTPUT_ALL] {
        let mut owner = engine(market(&[[100.0; 4]; 3]), ModeledPathV1::OLHC, 0.0);
        owner.set_chronological_order_views(true).unwrap();
        run(&mut owner, 0, &[], mask);
        run(
            &mut owner,
            1,
            &[
                limit(999, SIDE_BUY, 1.0, 50.0),
                order_view_action(ACTION_CANCEL, -1, 999),
            ],
            mask,
        );
        let invalid = place(1, SIDE_BUY, 0.0);
        let mut dangling = place(2, SIDE_BUY, 1.0);
        dangling.0[8] = 999;
        dangling.0[11] = ACTIVATION_ON_PARENT_FIRST_FILL;
        let live = limit(3, SIDE_BUY, 1.0, 50.0);
        let mut replacement = limit(4, SIDE_BUY, 1.0, 60.0);
        replacement.0[0] = ACTION_REPLACE;
        replacement.0[7] = 3;
        replacement.0[8] = 999;
        replacement.0[11] = ACTIVATION_ON_PARENT_FIRST_FILL;
        let commands = [
            invalid,
            dangling,
            live,
            replacement,
            order_view_action(ACTION_CANCEL, -1, 999),
            order_view_action(ACTION_AMEND, -1, 999),
            order_view_action(ACTION_REPLACE, 5, 999),
            order_view_action(999, 6, -1),
        ];
        let output = run(&mut owner, 2, &commands, mask);
        let rows = owner.chronological_command_dispositions().unwrap();
        assert_eq!(rows.len(), 8);
        assert_eq!(output.rejected_count, 7);
        assert_eq!(
            rows.iter().map(|row| row.reject_code).collect::<Vec<_>>(),
            vec![2, 7, 0, 7, 3, 3, 3, 6]
        );
        for (index, row) in rows.iter().enumerate() {
            assert_eq!(row.accepted, index == 2);
            assert_eq!(
                (row.legacy_event_start, row.legacy_event_end),
                (index as i64, index as i64 + 1)
            );
        }
        assert_eq!(owner.chronological_active_orders().order_id, vec![3]);
    }
}

#[test]
fn chronology_order_views_disabled_reset_and_opening_liquidation_absence() {
    let data = market(&[[100.0; 4], [100.0; 4], [40.0; 4]]);
    let mut owner = engine(Arc::clone(&data), ModeledPathV1::OHLC, 0.0004);
    assert!(owner.chronological_command_dispositions().is_none());
    owner.set_chronological_order_views(false).unwrap();
    run(&mut owner, 0, &[], 0);
    run(&mut owner, 1, &[place(1, SIDE_BUY, 19.0)], 0);
    assert!(owner.chronological_command_dispositions().is_none());
    assert!(owner.set_chronological_order_views(true).is_err());
    owner.reset();
    owner.set_chronological_order_views(true).unwrap();
    run(&mut owner, 0, &[], 0);
    assert_eq!(owner.chronological_command_dispositions().unwrap().len(), 0);
    run(&mut owner, 1, &[place(1, SIDE_BUY, 19.0)], 0);
    assert_eq!(owner.chronological_command_dispositions().unwrap().len(), 1);
    let output = run(&mut owner, 2, &[place(2, SIDE_SELL, 19.0)], 0);
    assert!(output.liquidated);
    assert!(
        owner
            .chronological_command_dispositions()
            .unwrap()
            .is_empty()
    );
    owner.reset();
    assert!(
        owner
            .chronological_command_dispositions()
            .unwrap()
            .is_empty()
    );
    assert!(owner.chronological_active_orders().order_id.is_empty());
}

#[test]
fn chronology_order_views_transaction_checkpoint_restore_and_identity() {
    let data = market(&[[100.0; 4]; 3]);
    let mut owner = engine(Arc::clone(&data), ModeledPathV1::OHLC, 0.0);
    owner.set_chronological_order_views(true).unwrap();
    run(&mut owner, 0, &[], 0);
    owner.begin_bar_transaction(1).unwrap();
    run(&mut owner, 1, &[limit(1, SIDE_BUY, 1.0, 50.0)], 0);
    assert_eq!(owner.chronological_command_dispositions().unwrap().len(), 1);
    owner.retry_bar_transaction().unwrap();
    assert!(
        owner
            .chronological_command_dispositions()
            .unwrap()
            .is_empty()
    );
    assert!(owner.chronological_active_orders().order_id.is_empty());
    run(&mut owner, 1, &[limit(2, SIDE_BUY, 1.0, 50.0)], 0);
    owner.abort_bar_transaction().unwrap();
    assert!(
        owner
            .chronological_command_dispositions()
            .unwrap()
            .is_empty()
    );
    run(&mut owner, 1, &[limit(3, SIDE_BUY, 1.0, 50.0)], 0);
    let saved = owner.chronological_command_dispositions().unwrap().to_vec();
    let checkpoint = owner
        .checkpoint_session(CallerStateV1::new("order-views-v1".into(), vec![1]).unwrap())
        .unwrap();
    let mut restored = engine(Arc::clone(&data), ModeledPathV1::OHLC, 0.0);
    assert!(
        restored
            .restore_session(&checkpoint, "order-views-v1")
            .is_err()
    );
    restored.set_chronological_order_views(true).unwrap();
    restored
        .restore_session(&checkpoint, "order-views-v1")
        .unwrap();
    assert_eq!(
        restored.chronological_command_dispositions().unwrap(),
        saved.as_slice()
    );
    assert_eq!(restored.chronological_active_orders().order_id, vec![3]);
    run(&mut owner, 2, &[order_view_action(ACTION_CANCEL, -1, 3)], 0);
    assert_eq!(
        restored.chronological_command_dispositions().unwrap(),
        saved.as_slice()
    );
    assert_eq!(restored.chronological_active_orders().order_id, vec![3]);
}

#[test]
fn chronology_order_views_capture_does_not_change_v1_semantic_records() {
    let data = market(&[[100.0; 4]; 2]);
    let mut plain = engine(Arc::clone(&data), ModeledPathV1::OHLC, 0.0);
    let mut capture = engine(data, ModeledPathV1::OHLC, 0.0);
    capture.set_chronological_order_views(true).unwrap();
    for bar in 0..2 {
        let commands = if bar == 0 {
            vec![]
        } else {
            vec![place(1, SIDE_BUY, 1.0)]
        };
        let a = run(&mut plain, bar, &commands, OUTPUT_ALL);
        let b = run(&mut capture, bar, &commands, OUTPUT_ALL);
        assert_eq!(
            (a.event_count, a.fill_count, a.equity),
            (b.event_count, b.fill_count, b.equity)
        );
        assert_eq!(
            plain.chronological_records(),
            capture.chronological_records()
        );
    }
}

#[test]
fn chronology_order_views_completion_evidence_preserves_legacy_count_only_reporting() {
    let mut counters = StepCounters::default();
    let mut sink = DetailSink::CountOnly(&mut counters);
    sink.event(
        EVENT_REJECT,
        STATUS_REJECTED,
        -1,
        99,
        0,
        REJECT_UNKNOWN_ORDER,
    );
    assert_eq!(sink.last_reject_code(), 0);
    assert_eq!(sink.completion_reject_code(), REJECT_UNKNOWN_ORDER);
    let mut owner = engine(market(&[[100.0; 4]; 2]), ModeledPathV1::OHLC, 0.0);
    owner.set_chronological_order_views(true).unwrap();
    let command = order_view_action(ACTION_CANCEL, -1, 99);
    assert!(
        owner
            .finish_chronological_command(0, &command.0, true, 0, 0, 0, 0)
            .is_err()
    );
    assert!(
        owner
            .chronological_command_dispositions()
            .unwrap()
            .is_empty()
    );
    assert_eq!(owner.next_bar(), 0);
    assert_eq!(owner.equity, owner.initial_capital);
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
    let (owner, result) = liquidation_after_confirmed_reduction(false);
    assert!(result.liquidated);
    assert_eq!(result.fill_count, 1);
    assert_eq!(result.liquidation_reason, LIQ_AFTER_ORDER);
    let point = owner.chronological_liquidation().unwrap();
    close(point.equity, 300.0);
    close(point.maintenance_margin, 315.0);
    assert_eq!(point.positions, vec![3.0, 0.5]);
}

fn liquidation_after_confirmed_reduction(journal: bool) -> (FullSession, FullStepResult) {
    let data = FullMarketData::new(
        vec![10, 20, 30],
        vec![100.0; 6],
        vec![100.0; 6],
        vec![100.0; 6],
        vec![100.0; 6],
        vec![0.0; 6],
        vec![0.0; 6],
        vec![false; 3],
        2,
    )
    .unwrap();
    let mut owner = FullSession::new(
        Arc::new(data),
        vec![1.0; 2],
        vec![2.0; 2],
        vec![1.0, 0.0],
        1000.0,
        0.9,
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
    if journal {
        owner.set_chronological_order_journal(true).unwrap();
    }
    run(&mut owner, 0, &[], OUTPUT_ALL);
    let mut second = place(2, SIDE_BUY, 0.5);
    second.0[1] = 1;
    let entry = run(
        &mut owner,
        1,
        &[place(1, SIDE_BUY, 5.0), second],
        OUTPUT_ALL,
    );
    assert_eq!(entry.positions, vec![5.0, 0.5]);
    close(entry.equity, 500.0);
    close(entry.maintenance_margin, 495.0);

    // Reducing A costs 200 and releases 180 of maintenance. The queued
    // fee-free reduction of B would have released another 45.
    let mut rescue = reduce(place(4, SIDE_SELL, 0.5));
    rescue.0[1] = 1;
    let result = run(
        &mut owner,
        2,
        &[reduce(place(3, SIDE_SELL, 2.0)), rescue],
        OUTPUT_ALL,
    );
    (owner, result)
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
    let (owner, result) = liquidation_after_confirmed_reduction(false);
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

#[test]
fn chronology_journal_configuration_requires_profile_and_pristine_owner() {
    let data = market(&[[100.0; 4]; 2]);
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
    for retain in [false, true] {
        assert!(owner.set_chronological_order_journal(retain).is_err());
    }
    assert!(owner.chronological_order_journal().is_none());
    owner
        .set_chronological_ohlc(
            ChronologicalOHLCV1::new(vec![0, 10], ModeledPathV1::OHLC),
            vec![0.0],
        )
        .unwrap();
    owner.begin_bar_transaction(0).unwrap();
    assert!(owner.set_chronological_order_journal(true).is_err());
    owner.abort_bar_transaction().unwrap();
    owner.set_chronological_order_journal(true).unwrap();
    assert!(owner.chronological_command_dispositions().is_none());
    run(&mut owner, 0, &[], 0);
    assert!(owner.set_chronological_order_journal(false).is_err());
}

#[test]
fn chronology_journal_cancel_all_captures_each_actual_terminal_identity() {
    let exact = (1_i64 << 53) + 1;
    for mask in [0, OUTPUT_ALL] {
        let mut owner = engine(market(&[[100.0; 4]; 2]), ModeledPathV1::OHLC, 0.0);
        owner.set_chronological_order_journal(true).unwrap();
        run(&mut owner, 0, &[], mask);
        let mut first = limit(exact, SIDE_BUY, 2.0, 50.0);
        first.0[12] = exact + 10;
        let mut second = limit(exact + 1, SIDE_SELL, 3.0, 150.0);
        second.0[12] = -1;
        let result = run(
            &mut owner,
            1,
            &[first, second, order_view_action(ACTION_CANCEL_ALL, -1, -1)],
            mask,
        );
        let rows = owner.chronological_order_journal().unwrap();
        assert_eq!(rows.len(), 4);
        assert_eq!(
            (result.event_count, result.fill_count, result.canceled_count),
            (3, 0, 2)
        );
        for (row, id, source, qty) in [
            (&rows[2], exact, exact + 10, 2.0),
            (&rows[3], exact + 1, -1, 3.0),
        ] {
            assert_eq!((row.event_offset, row.fill_offset), (2, 0));
            assert_eq!(
                (row.event_kind, row.status, row.order_id),
                (EVENT_CANCEL, STATUS_CANCELED, id)
            );
            assert_eq!(row.source_command_index, source);
            close(row.qty, qty);
            close(row.filled_qty, 0.0);
        }
        assert!(owner.chronological_active_orders().order_id.is_empty());
    }
}

#[test]
fn chronology_journal_replace_has_old_retirement_then_new_accepted_state() {
    let mut owner = engine(market(&[[100.0; 4]; 2]), ModeledPathV1::OLHC, 0.0);
    owner.set_chronological_order_journal(true).unwrap();
    run(&mut owner, 0, &[], 0);
    let mut replacement = limit(22, SIDE_BUY, 3.0, 60.0);
    replacement.0[0] = ACTION_REPLACE;
    replacement.0[7] = 11;
    replacement.0[12] = 902;
    let result = run(
        &mut owner,
        1,
        &[
            limit(11, SIDE_BUY, 2.0, 50.0),
            replacement,
            order_view_action(ACTION_CANCEL, -1, 11),
        ],
        OUTPUT_ALL,
    );
    let rows = owner.chronological_order_journal().unwrap();
    assert_eq!(rows.len(), 4);
    assert_eq!((rows[1].event_offset, rows[2].event_offset), (1, 1));
    assert_eq!(
        (rows[1].event_kind, rows[1].status, rows[1].order_id),
        (EVENT_REPLACE, STATUS_CANCELED, 11)
    );
    assert_eq!(
        (rows[2].event_kind, rows[2].status, rows[2].order_id),
        (EVENT_REPLACE, STATUS_PENDING, 22)
    );
    assert_eq!(
        (rows[1].qty, rows[1].price, rows[2].qty, rows[2].price),
        (2.0, 50.0, 3.0, 60.0)
    );
    assert_eq!(rows[3].order_id, 22);
    assert_eq!(rows[3].source_command_index, 902);
    assert_eq!(rows[3].status, STATUS_CANCELED);
    assert_eq!(result.events[2][1], STATUS_FILLED);
    assert_eq!(result.event_count, 3);
}

#[test]
fn chronology_journal_amend_uses_actual_retained_quantity_and_prices() {
    let mut owner = engine(market(&[[100.0; 4]; 2]), ModeledPathV1::OHLC, 0.0);
    owner.set_chronological_order_journal(true).unwrap();
    run(&mut owner, 0, &[], 0);
    let mut first = order_view_action(ACTION_AMEND, -1, 1);
    first.1 = [0.0, 60.0, 0.0];
    let mut second = first;
    second.1 = [4.0, 0.0, 80.0];
    let result = run(
        &mut owner,
        1,
        &[limit(1, SIDE_BUY, 2.0, 50.0), first, second],
        OUTPUT_ALL,
    );
    let rows = owner.chronological_order_journal().unwrap();
    assert_eq!(rows.len(), 3);
    assert_eq!(
        (rows[1].qty, rows[1].price, rows[1].trigger),
        (2.0, 60.0, 0.0)
    );
    assert_eq!(
        (rows[2].qty, rows[2].price, rows[2].trigger),
        (4.0, 60.0, 80.0)
    );
    for (index, row) in rows.iter().enumerate().skip(1) {
        assert_eq!(
            (row.event_kind, row.status, row.order_id),
            (EVENT_AMEND, STATUS_PENDING, 1)
        );
        assert_eq!(row.event_offset, index as i64);
        assert_eq!(result.events[index][1], STATUS_FILLED);
    }
}

#[test]
fn chronology_journal_fill_clamp_records_actual_quantity_before_fill_emission() {
    let mut owner = engine(market(&[[100.0; 4]; 3]), ModeledPathV1::OHLC, 0.0004);
    owner.set_chronological_order_journal(true).unwrap();
    run(&mut owner, 0, &[], 0);
    run(&mut owner, 1, &[place(1, SIDE_BUY, 1.0)], 0);
    let result = run(
        &mut owner,
        2,
        &[reduce(place(2, SIDE_SELL, 3.0))],
        OUTPUT_ALL,
    );
    let rows = owner.chronological_order_journal().unwrap();
    assert_eq!(rows.len(), 2);
    assert_eq!((rows[1].event_offset, rows[1].fill_offset), (1, 0));
    assert_eq!(
        (rows[1].event_kind, rows[1].status),
        (EVENT_FILL, STATUS_FILLED)
    );
    close(rows[1].qty, 3.0);
    close(rows[1].filled_qty, 1.0);
    close(result.fills[0][3], rows[1].filled_qty);
    close(result.fee, 0.04);
    close(result.equity, 999.92);
    assert_eq!(result.positions, vec![0.0]);
    assert!(owner.chronological_active_orders().order_id.is_empty());
}

#[test]
fn chronology_journal_fill_precedes_changed_activation_and_oco_retirement() {
    let mut owner = engine(market(&[[100.0; 4]; 2]), ModeledPathV1::OHLC, 0.0);
    owner.set_chronological_order_journal(true).unwrap();
    run(&mut owner, 0, &[], 0);
    let mut parent = place(1, SIDE_BUY, 1.0);
    parent.0[10] = 77;
    let mut child = reduce(limit(2, SIDE_SELL, 1.0, 150.0));
    child.0[8] = 1;
    child.0[11] = ACTIVATION_ON_PARENT_FIRST_FILL;
    let mut sibling = limit(3, SIDE_BUY, 1.0, 50.0);
    sibling.0[10] = 77;
    let result = run(&mut owner, 1, &[parent, child, sibling], OUTPUT_ALL);
    let rows = owner.chronological_order_journal().unwrap();
    assert_eq!(rows.len(), 6);
    assert_eq!(rows[1].waiting_parent, 1);
    assert_eq!(
        (
            rows[3].event_kind,
            rows[3].order_id,
            rows[3].event_offset,
            rows[3].fill_offset
        ),
        (EVENT_FILL, 1, 3, 0)
    );
    assert_eq!(
        (
            rows[4].event_kind,
            rows[4].order_id,
            rows[4].event_offset,
            rows[4].fill_offset
        ),
        (EVENT_ACTIVATE, 2, 4, 1)
    );
    assert_eq!(rows[4].waiting_parent, 0);
    assert_eq!(
        (
            rows[5].event_kind,
            rows[5].order_id,
            rows[5].event_offset,
            rows[5].fill_offset
        ),
        (EVENT_CANCEL, 3, 5, 1)
    );
    assert_eq!((result.event_count, result.fill_count), (6, 1));
}

#[test]
fn chronology_journal_expiry_and_funding_preserve_native_phase_offsets() {
    for expiry in [20, 30] {
        let mut owner = engine(funding_market(), ModeledPathV1::OLHC, 0.0);
        owner.set_chronological_order_journal(true).unwrap();
        run(&mut owner, 0, &[], 0);
        run(&mut owner, 1, &[place(1, SIDE_BUY, 1.0)], 0);
        let mut stop = closing_stop();
        stop.0[4] = TIF_GTD;
        stop.2 = expiry;
        let result = run(&mut owner, 2, &[stop], OUTPUT_ALL);
        let rows = owner.chronological_order_journal().unwrap();
        assert_eq!(rows.len(), 2);
        let terminal = &rows[1];
        assert_eq!(
            (terminal.event_kind, terminal.status, terminal.order_id),
            (EVENT_EXPIRE, STATUS_CANCELED, 2)
        );
        assert_eq!((terminal.event_offset, terminal.fill_offset), (1, 0));
        assert_eq!(
            terminal.point.phase,
            if expiry == 20 {
                ChronologyPhaseV1::Open
            } else {
                ChronologyPhaseV1::Close
            }
        );
        assert!(owner.chronological_records().iter().any(|record| matches!(
            record,
            ChronologyRecordV1::Funding {
                event_offset: 2,
                fill_offset: 0,
                ..
            }
        )));
        assert_eq!(result.fill_count, 0);
        close(result.funding, 10.0);
    }
}

#[test]
fn chronology_journal_reject_and_liquidation_cancel_are_actual_native_releases() {
    let mut owner = engine(market(&[[100.0; 4]; 2]), ModeledPathV1::OHLC, 0.0);
    owner.set_chronological_order_journal(true).unwrap();
    run(&mut owner, 0, &[], 0);
    let result = run(&mut owner, 1, &[place(1, SIDE_BUY, 100.0)], OUTPUT_ALL);
    let rejected = &owner.chronological_order_journal().unwrap()[1];
    assert_eq!(
        (rejected.event_kind, rejected.status, rejected.order_id),
        (EVENT_REJECT, STATUS_REJECTED, 1)
    );
    assert_eq!((rejected.event_offset, rejected.fill_offset), (1, 0));
    assert_eq!(rejected.reject_code, REJECT_INSUFFICIENT_MARGIN);
    assert_eq!((result.fill_count, result.rejected_count), (0, 1));

    let (owner, result) = liquidation_after_confirmed_reduction(true);
    let rows = owner.chronological_order_journal().unwrap();
    assert_eq!(rows.len(), 4);
    assert_eq!(
        (
            rows[2].event_kind,
            rows[2].event_offset,
            rows[2].fill_offset
        ),
        (EVENT_FILL, 2, 0)
    );
    assert_eq!(
        (rows[3].event_kind, rows[3].order_id, rows[3].status),
        (EVENT_CANCEL, 4, STATUS_CANCELED)
    );
    assert_eq!((rows[3].event_offset, rows[3].fill_offset), (3, 1));
    assert!(result.liquidated);
    close(result.equity, 0.0);
}

#[test]
fn chronology_journal_reset_retry_abort_checkpoint_and_opt_in_identity() {
    let data = market(&[[100.0; 4]; 3]);
    let mut owner = engine(Arc::clone(&data), ModeledPathV1::OHLC, 0.0);
    owner.set_chronological_order_journal(true).unwrap();
    run(&mut owner, 0, &[], 0);
    assert!(owner.set_chronological_order_journal(false).is_err());
    owner.begin_bar_transaction(1).unwrap();
    run(&mut owner, 1, &[limit(1, SIDE_BUY, 1.0, 50.0)], 0);
    let first = owner.chronological_order_journal().unwrap().to_vec();
    owner.retry_bar_transaction().unwrap();
    assert!(owner.chronological_order_journal().unwrap().is_empty());
    run(&mut owner, 1, &[limit(1, SIDE_BUY, 1.0, 50.0)], 0);
    assert_eq!(
        owner.chronological_order_journal().unwrap(),
        first.as_slice()
    );
    owner.abort_bar_transaction().unwrap();
    assert!(owner.chronological_order_journal().unwrap().is_empty());
    run(&mut owner, 1, &[limit(1, SIDE_BUY, 1.0, 50.0)], 0);
    let saved = owner.chronological_order_journal().unwrap().to_vec();
    let checkpoint = owner
        .checkpoint_session(CallerStateV1::new("order-journal-v1".into(), vec![9]).unwrap())
        .unwrap();
    let mut restored = engine(data, ModeledPathV1::OHLC, 0.0);
    assert!(
        restored
            .restore_session(&checkpoint, "order-journal-v1")
            .is_err()
    );
    restored.set_chronological_order_journal(true).unwrap();
    restored
        .restore_session(&checkpoint, "order-journal-v1")
        .unwrap();
    assert_eq!(
        restored.chronological_order_journal().unwrap(),
        saved.as_slice()
    );
    run(
        &mut owner,
        2,
        &[order_view_action(ACTION_CANCEL_ALL, -1, -1)],
        0,
    );
    assert_eq!(
        restored.chronological_order_journal().unwrap(),
        saved.as_slice()
    );
    let next = run(&mut restored, 2, &[], 0);
    assert_eq!(next.event_count, 0);
    assert!(restored.chronological_order_journal().unwrap().is_empty());
    owner.reset();
    assert!(owner.chronological_order_journal().unwrap().is_empty());
    run(&mut owner, 0, &[], 0);
    run(&mut owner, 1, &[limit(1, SIDE_BUY, 1.0, 50.0)], 0);
    assert_eq!(
        owner.chronological_order_journal().unwrap(),
        first.as_slice()
    );
}

#[test]
fn chronology_journal_default_opt_out_preserves_v1_finance_records_and_scan_cost() {
    let data = funding_market();
    let mut plain = engine(Arc::clone(&data), ModeledPathV1::OLHC, 0.0004);
    let mut retained = engine(data, ModeledPathV1::OLHC, 0.0004);
    plain.set_chronological_order_views(true).unwrap();
    retained.set_chronological_order_views(true).unwrap();
    retained.set_chronological_order_journal(true).unwrap();
    assert!(plain.chronological_order_journal().is_none());
    assert_eq!(plain.chronological_order_journal_capacity(), 0);
    for (bar, commands) in [
        (0, vec![]),
        (1, vec![place(1, SIDE_BUY, 1.0)]),
        (2, vec![closing_stop()]),
    ] {
        let a = run(&mut plain, bar, &commands, OUTPUT_ALL);
        let b = run(&mut retained, bar, &commands, OUTPUT_ALL);
        assert_eq!(
            (
                a.equity,
                a.fee,
                a.funding,
                a.turnover,
                a.fill_count,
                a.event_count
            ),
            (
                b.equity,
                b.fee,
                b.funding,
                b.turnover,
                b.fill_count,
                b.event_count
            )
        );
        assert_eq!(a.fills, b.fills);
        assert_eq!(a.events, b.events);
        assert_eq!(
            plain.chronological_records(),
            retained.chronological_records()
        );
        assert_eq!(
            plain.chronological_command_dispositions(),
            retained.chronological_command_dispositions()
        );
        assert_eq!(
            plain.engine_scan_counters(),
            retained.engine_scan_counters()
        );
        assert!(plain.chronological_order_journal().is_none());
        assert_eq!(plain.chronological_order_journal_capacity(), 0);
    }
}

fn quantity_amend_owner(
    data: Arc<FullMarketData>,
    path: ModeledPathV1,
    close_ingress: bool,
) -> FullSession {
    let count = data.n_bars;
    let mut owner = FullSession::new(
        data,
        vec![1.],
        vec![2.],
        vec![0.001],
        1000.,
        0.005,
        0.,
        true,
    )
    .unwrap();
    let profile = ChronologicalOHLCV1::new((0..count as i64).map(|i| i * 10).collect(), path);
    owner
        .set_chronological_ohlc(
            if close_ingress {
                profile.with_close_ingress()
            } else {
                profile
            },
            vec![0.],
        )
        .unwrap();
    owner
}

#[test]
fn requested_amendment_rejects_atomically_and_keeps_old_limit_under_both_clocks_and_paths() {
    for close_ingress in [false, true] {
        for path in [ModeledPathV1::OHLC, ModeledPathV1::OLHC] {
            let data = market(&[
                [100.; 4],
                [100.; 4],
                [100.; 4],
                [100., 101., 98., 100.],
                [100.; 4],
            ]);
            let mut owner = quantity_amend_owner(data, path, close_ingress);
            owner.set_chronological_order_views(true).unwrap();
            owner.set_chronological_order_journal(true).unwrap();
            owner
                .set_owned_execution_v1(vec![1.], vec![1.], None, true, 128)
                .unwrap();
            run(&mut owner, 0, &[], OUTPUT_ALL);
            run(&mut owner, 1, &[limit(1, SIDE_BUY, 1., 50.)], OUTPUT_ALL);
            let mut amend = order_view_action(ACTION_AMEND, -1, 1);
            amend.0[1] = -1;
            amend.1 = [0.9999999999999, 99., 88.];
            let out = run(&mut owner, 2, &[amend], OUTPUT_ALL);
            eprintln!(
                "AMEND_REJECT_ORIGINAL close={close_ingress} path={path:?} equity={} fills={} rejected={} rows={:?}",
                out.equity,
                out.fill_count,
                out.rejected_count,
                owner.chronological_order_journal()
            );
            assert_eq!(out.rejected_count, 1);
            assert_eq!(out.events[0][5], REJECT_INVALID_AMEND);
            let handle = owner.find_pending(1).unwrap();
            let order = owner.orders.get(handle).unwrap();
            assert_eq!((order.qty, order.price, order.trigger), (1., 50., 0.));
            for bar in 3..5 {
                let out = run(&mut owner, bar, &[], OUTPUT_ALL);
                assert_eq!(out.fill_count, 0);
                close(out.equity, 1000.);
            }
            assert_eq!(owner.positions, vec![0.]);
            assert!(owner.find_pending(1).is_some());
        }
    }
}

#[test]
fn requested_amendment_floors_new_leaves_before_fill_and_journal_emission() {
    for close_ingress in [false, true] {
        for path in [ModeledPathV1::OHLC, ModeledPathV1::OLHC] {
            let data = market(&[
                [100.; 4],
                [100.; 4],
                [100.; 4],
                [100., 101., 98., 100.],
                [100.; 4],
            ]);
            let mut owner = quantity_amend_owner(data, path, close_ingress);
            owner.set_chronological_order_views(true).unwrap();
            owner.set_chronological_order_journal(true).unwrap();
            owner
                .set_owned_execution_v1(vec![0.1], vec![0.1], None, true, 128)
                .unwrap();
            run(&mut owner, 0, &[], OUTPUT_ALL);
            run(&mut owner, 1, &[limit(1, SIDE_BUY, 1., 50.)], OUTPUT_ALL);
            let mut amend = order_view_action(ACTION_AMEND, -1, 1);
            amend.1 = [0.29999999999999, 99., 0.];
            let out = run(&mut owner, 2, &[amend], OUTPUT_ALL);
            assert_eq!(out.rejected_count, 0);
            assert_eq!(owner.chronological_order_journal().unwrap()[0].qty, 0.2);
            let fill = run(&mut owner, 3, &[], OUTPUT_ALL);
            eprintln!(
                "AMEND_FILL_ORIGINAL close={close_ingress} path={path:?} equity={} fills={} rows={:?}",
                fill.equity,
                fill.fill_count,
                owner.chronological_order_journal()
            );
            assert_eq!(fill.fill_count, 1);
            assert_eq!(owner.positions, vec![0.2]);
            close(fill.equity, 1000.1802);
            let exit = run(
                &mut owner,
                4,
                &[reduce(place(2, SIDE_SELL, 0.2))],
                OUTPUT_ALL,
            );
            assert_eq!(exit.fill_count, 1);
            assert_eq!(owner.positions, vec![0.]);
            close(exit.equity, 1000.1602);
        }
    }
}
