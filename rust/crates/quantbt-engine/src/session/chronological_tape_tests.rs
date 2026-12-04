use super::*;
use quantbt_domain::{ActivationPolicy, CommandAction, OrderType, Side, TimeInForce};

fn data(bars: &[[f64; 4]], shift: i64) -> Arc<FullMarketData> {
    Arc::new(
        FullMarketData::new(
            (1..=bars.len() as i64)
                .map(|bar| shift + bar * 10)
                .collect(),
            bars.iter().map(|bar| bar[0]).collect(),
            bars.iter().map(|bar| bar[1]).collect(),
            bars.iter().map(|bar| bar[2]).collect(),
            bars.iter().map(|bar| bar[3]).collect(),
            vec![1.0; bars.len()],
            vec![0.0; bars.len()],
            vec![false; bars.len()],
            1,
        )
        .unwrap(),
    )
}

fn owner(data: Arc<FullMarketData>, shift: i64, path: ModeledPathV1) -> FullSession {
    let count = data.n_bars;
    let mut owner = FullSession::new(
        data,
        vec![1.0],
        vec![2.0],
        vec![0.0004],
        1000.0,
        0.005,
        0.0,
        true,
    )
    .unwrap();
    owner
        .set_chronological_ohlc(
            ChronologicalOHLCV1::new(
                (0..count as i64).map(|bar| shift + bar * 10).collect(),
                path,
            ),
            vec![0.0],
        )
        .unwrap();
    owner
}

fn place(id: i64, side: Side, qty: f64) -> OrderCommandV5 {
    OrderCommandV5 {
        action: CommandAction::Place,
        symbol: Some(SymbolId(0)),
        side: Some(side),
        order_type: Some(OrderType::Market),
        tif: Some(TimeInForce::Gtc),
        reduce_only: false,
        external_id: ExternalOrderId(id),
        target_id: ExternalOrderId(-1),
        parent_id: ExternalOrderId(-1),
        group_id: -1,
        oco_id: -1,
        activation: Some(ActivationPolicy::Immediate),
        command_index: id as u32,
        qty,
        limit_price: 0.0,
        stop_price: 0.0,
        expire_bar: None,
    }
}

fn tape(rows: Vec<Vec<(OrderCommandV5, Option<i64>)>>) -> ChronologicalCommandTapeV1 {
    let mut offsets = vec![0];
    let mut commands = Vec::new();
    let mut expiry = Vec::new();
    for bar in rows {
        for (command, time) in bar {
            commands.push(command);
            expiry.push(time);
        }
        offsets.push(commands.len() as u32);
    }
    ChronologicalCommandTapeV1::new(offsets, commands, expiry).unwrap()
}

fn execute(
    owner: &mut FullSession,
    tape: &ChronologicalCommandTapeV1,
    profile: StaticOutputProfile,
) -> NativeChronologicalOutputV1 {
    owner
        .run_chronological_output_with_requirements_v1(tape, OutputRequirementsV1::resolve(profile))
        .unwrap()
}

fn close(actual: f64, expected: f64) {
    assert!((actual - expected).abs() < 1e-9, "{actual} != {expected}");
}

fn gtd() -> OrderCommandV5 {
    let mut command = place(1, Side::Buy, 1.0);
    command.order_type = Some(OrderType::Limit);
    command.limit_price = 95.0;
    command.tif = Some(TimeInForce::Gtd);
    command
}

#[test]
fn exact_open_and_close_expiry_have_distinct_fills_and_accounting() {
    let market = data(&[[100.0; 4], [100.0, 105.0, 90.0, 100.0]], 0);
    for (expiry, fills, equity) in [(10, 0, 1000.0), (20, 1, 1004.962)] {
        let output = execute(
            &mut owner(Arc::clone(&market), 0, ModeledPathV1::OHLC),
            &tape(vec![vec![], vec![(gtd(), Some(expiry))]]),
            StaticOutputProfile::Audit,
        );
        assert_eq!(output.accounting.score().fill_count, fills);
        close(output.accounting.score().final_equity, equity);
        assert!(!output.chronology.unwrap().retention.truncated());
    }
}

#[test]
fn minus_one_nanosecond_is_not_an_absent_expiry() {
    let market = data(&[[100.0; 4], [100.0, 105.0, 90.0, 100.0]], -11);
    for (expiry, fills) in [(Some(-1), 0), (None, 1)] {
        let output = execute(
            &mut owner(Arc::clone(&market), -11, ModeledPathV1::OHLC),
            &tape(vec![vec![], vec![(gtd(), expiry)]]),
            StaticOutputProfile::Audit,
        );
        assert_eq!(output.accounting.score().fill_count, fills);
    }
}

#[test]
fn large_nanosecond_clock_does_not_round_through_f64_or_u32() {
    let shift = 1_800_000_000_000_000_001_i64;
    let market = data(&[[100.0; 4], [100.0, 105.0, 90.0, 100.0]], shift);
    let output = execute(
        &mut owner(market, shift, ModeledPathV1::OHLC),
        &tape(vec![vec![], vec![(gtd(), Some(shift + 10))]]),
        StaticOutputProfile::Audit,
    );
    assert_eq!(output.accounting.score().fill_count, 0);
    assert!(
        output.chronology.unwrap().bars[1]
            .records
            .iter()
            .any(|fact| matches!(fact,
        ChronologyRecordV1::PhaseSpan {point,..} if point.opening_ns == shift+10))
    );
}

#[test]
fn invalid_future_expiry_rejects_whole_tape_before_first_snapshot() {
    let mut session = owner(data(&[[100.0; 4]; 3], 0), 0, ModeledPathV1::OHLC);
    let bad = tape(vec![
        vec![],
        vec![(place(1, Side::Buy, 1.0), None)],
        vec![(gtd(), Some(25))],
    ]);
    assert!(
        session
            .run_chronological_output_with_requirements_v1(
                &bad,
                OutputRequirementsV1::resolve(StaticOutputProfile::Audit)
            )
            .is_err()
    );
    assert_eq!(session.next_bar(), 0);
    assert_eq!(session.equity, 1000.0);
    assert_eq!(session.orders_len(), 0);
    let valid = tape(vec![vec![], vec![(place(1, Side::Buy, 1.0), None)], vec![]]);
    assert_eq!(
        execute(&mut session, &valid, StaticOutputProfile::Score)
            .accounting
            .score()
            .fill_count,
        1
    );
}

#[test]
fn snapshot_commands_are_rejected_not_silently_discarded() {
    let mut session = owner(data(&[[100.0; 4]; 2], 0), 0, ModeledPathV1::OHLC);
    let bad = tape(vec![vec![(place(1, Side::Buy, 1.0), None)], vec![]]);
    assert!(
        session
            .run_chronological_output_with_requirements_v1(
                &bad,
                OutputRequirementsV1::resolve(StaticOutputProfile::Score)
            )
            .is_err()
    );
    assert_eq!(session.next_bar(), 0);
    assert_eq!(session.equity, 1000.0);
}

#[test]
fn legacy_typed_expiry_cannot_be_reinterpreted_by_chronological_owner() {
    let mut session = owner(data(&[[100.0; 4]; 2], 0), 0, ModeledPathV1::OHLC);
    let legacy = CommandTapeV5::new(vec![0, 0, 1], vec![place(1, Side::Buy, 1.0)]).unwrap();
    assert!(
        session
            .run_typed_output_v1(&legacy, StaticOutputProfile::Score)
            .is_err()
    );
    assert_eq!(session.next_bar(), 0);
}

#[test]
fn exact_tape_cannot_execute_on_legacy_owner() {
    let mut session = FullSession::new(
        data(&[[100.0; 4]; 2], 0),
        vec![1.0],
        vec![2.0],
        vec![0.0004],
        1000.0,
        0.005,
        0.0,
        true,
    )
    .unwrap();
    let commands = tape(vec![vec![], vec![(place(1, Side::Buy, 1.0), None)]]);
    assert!(
        session
            .run_chronological_output_with_requirements_v1(
                &commands,
                OutputRequirementsV1::resolve(StaticOutputProfile::Score)
            )
            .is_err()
    );
    assert_eq!(session.next_bar(), 0);
}

#[test]
fn retention_profiles_have_identical_accounting_and_online_metrics() {
    let market = data(&[[100.0; 4], [100.0, 110.0, 90.0, 105.0], [105.0; 4]], 0);
    let mut exit = place(2, Side::Sell, 1.0);
    exit.reduce_only = true;
    let commands = tape(vec![
        vec![],
        vec![(place(1, Side::Buy, 1.0), None)],
        vec![(exit, None)],
    ]);
    let outputs: Vec<_> = [
        StaticOutputProfile::Score,
        StaticOutputProfile::Compact,
        StaticOutputProfile::Audit,
    ]
    .into_iter()
    .map(|profile| {
        execute(
            &mut owner(Arc::clone(&market), 0, ModeledPathV1::OHLC),
            &commands,
            profile,
        )
    })
    .collect();
    assert_eq!(outputs[0].accounting.score(), outputs[1].accounting.score());
    assert_eq!(outputs[0].accounting.score(), outputs[2].accounting.score());
    close(outputs[0].accounting.score().final_equity, 1004.918);
    assert!(outputs[0].chronology.is_none() && outputs[1].chronology.is_none());
    assert!(outputs[2].chronology.is_some());
    assert_eq!(outputs[0].audit_complete(), None);
    assert_eq!(outputs[1].audit_complete(), None);
    assert_eq!(outputs[2].audit_complete(), Some(true));
}

#[test]
fn bounded_chronology_explicitly_marks_dropped_rows_without_altering_money() {
    let market = data(&[[100.0; 4]; 3], 0);
    let commands = tape(vec![vec![], vec![(place(1, Side::Buy, 1.0), None)], vec![]]);
    let full = execute(
        &mut owner(Arc::clone(&market), 0, ModeledPathV1::OHLC),
        &commands,
        StaticOutputProfile::Audit,
    );
    for limit in [0, 1, 2, 3, 10] {
        let output = owner(Arc::clone(&market), 0, ModeledPathV1::OHLC)
            .run_chronological_output_with_requirements_v1(
                &commands,
                OutputRequirementsV1::audit_with_detail_limit(limit),
            )
            .unwrap();
        assert_eq!(output.accounting.score(), full.accounting.score());
        assert_eq!(output.audit_complete(), Some(false));
        let trace = output.chronology.unwrap();
        assert_eq!(trace.retention.retained_rows, limit);
        assert!(trace.retention.truncated());
        assert_eq!(
            trace.retention.retained_rows + trace.retention.dropped_rows,
            full.chronology.as_ref().unwrap().retention.retained_rows
        );
    }
}

#[test]
fn chronological_audit_retains_every_bar_and_source_command_identity() {
    let commands = tape(vec![vec![], vec![(place(9, Side::Buy, 1.0), None)], vec![]]);
    let output = execute(
        &mut owner(data(&[[100.0; 4]; 3], 0), 0, ModeledPathV1::OHLC),
        &commands,
        StaticOutputProfile::Audit,
    );
    let trace = output.chronology.unwrap();
    assert_eq!(
        trace.bars.iter().map(|bar| bar.bar).collect::<Vec<_>>(),
        vec![0, 1, 2]
    );
    assert_eq!(trace.bars[1].commands[0].source_command_index, 9);
    assert!(trace.bars[1].commands[0].accepted);
    assert!(
        trace.bars[1]
            .orders
            .iter()
            .any(|order| order.order_id == 9 && order.filled_qty == 1.0)
    );
    assert!(!trace.retention.truncated());
}

#[test]
fn fresh_and_reset_runs_are_equal_and_outputs_detached() {
    let market = data(&[[100.0; 4]; 3], 0);
    let commands = tape(vec![vec![], vec![(place(1, Side::Buy, 1.0), None)], vec![]]);
    let mut session = owner(Arc::clone(&market), 0, ModeledPathV1::OHLC);
    let first = execute(&mut session, &commands, StaticOutputProfile::Audit);
    session.reset();
    let reset = execute(&mut session, &commands, StaticOutputProfile::Audit);
    let fresh = execute(
        &mut owner(market, 0, ModeledPathV1::OHLC),
        &commands,
        StaticOutputProfile::Audit,
    );
    assert_eq!(first, reset);
    assert_eq!(first, fresh);
    session.reset();
    assert_eq!(first.accounting.score().final_positions, vec![1.0]);
}

#[test]
fn original_solvent_open_exit_and_gap_controls_keep_independent_expected_money() {
    for (side, opening, expected) in [
        (Side::Buy, 100.0, 998.48),
        (Side::Sell, 100.0, 998.48),
        (Side::Buy, 80.0, 618.632),
        (Side::Sell, 120.0, 618.328),
    ] {
        let (high, low): (f64, f64) = if side == Side::Buy {
            (100.0, 40.0)
        } else {
            (160.0, 100.0)
        };
        let market = data(
            &[
                [100.0; 4],
                [100.0; 4],
                [opening, high.max(opening), low.min(opening), 100.0],
            ],
            0,
        );
        let mut exit = place(
            2,
            if side == Side::Buy {
                Side::Sell
            } else {
                Side::Buy
            },
            19.0,
        );
        exit.reduce_only = true;
        let commands = tape(vec![
            vec![],
            vec![(place(1, side, 19.0), None)],
            vec![(exit, None)],
        ]);
        for path in [ModeledPathV1::OHLC, ModeledPathV1::OLHC] {
            let output = execute(
                &mut owner(Arc::clone(&market), 0, path),
                &commands,
                StaticOutputProfile::Audit,
            );
            close(output.accounting.score().final_equity, expected);
            assert!(!output.accounting.score().liquidated);
            assert_eq!(output.accounting.score().fill_count, 2);
        }
    }
}

#[test]
fn genuine_opening_margin_failure_remains_liquidation_not_a_fabricated_exit() {
    for (side, opening) in [
        (Side::Buy, 47.6),
        (Side::Sell, 151.9),
        (Side::Buy, 40.0),
        (Side::Sell, 160.0),
    ] {
        let market = data(
            &[
                [100.0; 4],
                [100.0; 4],
                [opening, opening.max(100.0), opening.min(100.0), 100.0],
            ],
            0,
        );
        let mut exit = place(
            2,
            if side == Side::Buy {
                Side::Sell
            } else {
                Side::Buy
            },
            19.0,
        );
        exit.reduce_only = true;
        let output = execute(
            &mut owner(market, 0, ModeledPathV1::OHLC),
            &tape(vec![
                vec![],
                vec![(place(1, side, 19.0), None)],
                vec![(exit, None)],
            ]),
            StaticOutputProfile::Audit,
        );
        assert!(output.accounting.score().liquidated);
        assert_eq!(output.accounting.score().fill_count, 1);
        close(output.accounting.score().final_equity, 0.0);
        assert!(
            output.chronology.unwrap().bars[2]
                .records
                .iter()
                .any(|fact| matches!(fact, ChronologyRecordV1::Liquidation(_)))
        );
    }
}

#[test]
fn replacement_preserves_exact_expiry_and_does_not_use_bar_units() {
    let mut first = gtd();
    first.limit_price = 80.0;
    let mut replacement = gtd();
    replacement.action = CommandAction::Replace;
    replacement.external_id = ExternalOrderId(2);
    replacement.target_id = ExternalOrderId(1);
    let market = data(&[[100.0; 4], [100.0; 4], [100.0, 105.0, 90.0, 100.0]], 0);
    for (expiry, fills) in [(20, 0), (30, 1)] {
        let commands = tape(vec![
            vec![],
            vec![(first, None)],
            vec![(replacement, Some(expiry))],
        ]);
        let output = execute(
            &mut owner(Arc::clone(&market), 0, ModeledPathV1::OHLC),
            &commands,
            StaticOutputProfile::Audit,
        );
        assert_eq!(output.accounting.score().fill_count, fills);
    }
}

#[test]
fn funding_at_close_uses_entitled_position_before_tied_close_fill() {
    let mut market = data(&[[100.0; 4], [100.0; 4], [100.0, 120.0, 90.0, 100.0]], 0);
    Arc::make_mut(&mut market).funding[2] = 0.1;
    Arc::make_mut(&mut market).funding_mask[2] = true;
    let mut entry = gtd();
    entry.limit_price = 100.0;
    entry.stop_price = 115.0;
    entry.order_type = Some(OrderType::StopLimit);
    entry.tif = Some(TimeInForce::Gtc);
    let output = execute(
        &mut owner(market, 0, ModeledPathV1::OLHC),
        &tape(vec![
            vec![],
            vec![(place(1, Side::Buy, 1.0), None)],
            vec![(
                OrderCommandV5 {
                    external_id: ExternalOrderId(2),
                    ..entry
                },
                None,
            )],
        ]),
        StaticOutputProfile::Audit,
    );
    close(output.accounting.score().total_funding, 10.0);
    close(output.accounting.score().final_equity, 989.92);
    assert_eq!(output.accounting.score().fill_count, 2);
    let trace = output.chronology.unwrap();
    let funding = trace.bars[2]
        .records
        .iter()
        .find_map(|fact| match fact {
            ChronologyRecordV1::Funding { positions, .. } => Some(positions),
            _ => None,
        })
        .unwrap();
    assert_eq!(funding, &vec![1.0]);
}

#[test]
fn malformed_expiry_slice_and_mixed_bar_units_reject_before_step() {
    let mut session = owner(data(&[[100.0; 4]; 2], 0), 0, ModeledPathV1::OHLC);
    let mut buffers = StepBuffers::default();
    let mut scratch = TypedCommandScratch::default();
    let mut command = place(1, Side::Buy, 1.0);
    assert!(
        session
            .step_chronological_typed_with_buffers(
                0,
                &[command],
                &[],
                0,
                false,
                &mut buffers,
                &mut scratch
            )
            .is_err()
    );
    command.expire_bar = Some(1);
    assert!(
        session
            .step_chronological_typed_with_buffers(
                0,
                &[command],
                &[None],
                0,
                false,
                &mut buffers,
                &mut scratch
            )
            .is_err()
    );
    assert_eq!(session.next_bar(), 0);
    close(session.equity, 1000.0);
}

#[test]
fn future_price_suffix_cannot_mutate_prior_fills_or_chronological_facts() {
    let first = data(
        &[
            [100.0; 4],
            [100.0, 110.0, 90.0, 105.0],
            [105.0; 4],
            [105.0; 4],
        ],
        0,
    );
    let second = data(
        &[
            [100.0; 4],
            [100.0, 110.0, 90.0, 105.0],
            [105.0; 4],
            [105.0, 140.0, 80.0, 130.0],
        ],
        0,
    );
    let commands = tape(vec![
        vec![],
        vec![(place(1, Side::Buy, 1.0), None)],
        vec![],
        vec![],
    ]);
    let a = execute(
        &mut owner(first, 0, ModeledPathV1::OHLC),
        &commands,
        StaticOutputProfile::Audit,
    );
    let b = execute(
        &mut owner(second, 0, ModeledPathV1::OHLC),
        &commands,
        StaticOutputProfile::Audit,
    );
    assert_eq!(
        a.chronology.as_ref().unwrap().bars[..3],
        b.chronology.as_ref().unwrap().bars[..3]
    );
    let (NativeExecutionOutputV1::Audit(audit_a), NativeExecutionOutputV1::Audit(audit_b)) =
        (&a.accounting, &b.accounting)
    else {
        panic!("audit")
    };
    assert_eq!(audit_a.fills, audit_b.fills);
    assert_eq!(
        audit_a.compact.paths.equity[..3],
        audit_b.compact.paths.equity[..3]
    );
    assert_ne!(
        a.accounting.score().final_equity,
        b.accounting.score().final_equity
    );
}

#[test]
fn parent_limit_fill_cannot_activate_child_against_an_earlier_high() {
    let mut parent = gtd();
    parent.tif = Some(TimeInForce::Gtc);
    parent.limit_price = 90.0;
    let mut child = place(2, Side::Sell, 1.0);
    child.order_type = Some(OrderType::Limit);
    child.limit_price = 110.0;
    child.parent_id = ExternalOrderId(1);
    child.activation = Some(ActivationPolicy::OnParentFullFill);
    child.reduce_only = true;
    let market = data(&[[100.0; 4], [100.0, 120.0, 85.0, 100.0]], 0);
    let commands = tape(vec![vec![], vec![(parent, None), (child, None)]]);
    let output = execute(
        &mut owner(market, 0, ModeledPathV1::OHLC),
        &commands,
        StaticOutputProfile::Audit,
    );
    assert_eq!(output.accounting.score().fill_count, 1);
    assert_eq!(output.accounting.score().final_positions, vec![1.0]);
    close(output.accounting.score().final_equity, 1009.964);
}
