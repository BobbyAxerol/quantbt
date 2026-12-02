use super::*;
use crate::execution_model::CostModelV1;
use quantbt_domain::enums::{ActivationPolicy, CommandAction, OrderType, Side, TimeInForce};

// BASE units at QUOTE100, multiplier1, fee1%: fee is QUOTE1 per filled BASE.
// Half the declared volume is shared executable capacity; no price costs/carry.
fn session(volumes: &[f64]) -> FullSession {
    let bars = volumes.len();
    let market = FullMarketData::new(
        (0..bars as i64).collect(),
        vec![100.0; bars],
        vec![100.0; bars],
        vec![100.0; bars],
        vec![100.0; bars],
        volumes.to_vec(),
        vec![0.0; bars],
        vec![false; bars],
        1,
    )
    .unwrap();
    let mut engine = FullSession::new(
        Arc::new(market),
        vec![1.0],
        vec![10.0],
        vec![0.01],
        10_000.0,
        0.005,
        0.0,
        false,
    )
    .unwrap();
    engine
        .set_execution_model(ExecutionModelPlanV1::Cost(
            CostModelV1::new(0.0, 0.0, 0.0, 0.0, Some(0.5)).unwrap(),
        ))
        .unwrap();
    engine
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

fn step(engine: &mut FullSession, bar: usize, commands: &[OrderCommandV5]) -> FullStepResult {
    let result = engine
        .step_typed_with_buffers(
            bar,
            commands,
            OUTPUT_ALL,
            true,
            &mut StepBuffers::default(),
            &mut TypedCommandScratch::default(),
        )
        .unwrap();
    engine.validate_lifecycle_indexes().unwrap();
    assert!(!result.liquidated);
    assert_eq!(result.rejected_count, 0);
    result
}

fn live_order(engine: &FullSession, id: i64) -> Option<OrderState> {
    engine
        .orders
        .iter()
        .find_map(|(_, order)| (order.order_id == id).then_some(*order))
}

fn assert_fills(result: &FullStepResult, expected: &[(i64, Side, f64)]) {
    let rows: Vec<Vec<f64>> = expected
        .iter()
        .map(|&(id, side, qty)| vec![id as f64, 0.0, side as i8 as f64, qty, 100.0, qty])
        .collect();
    assert_eq!(result.fills, rows);
    assert_eq!(result.fill_count, expected.len() as i64);
}

fn tape(bars: Vec<Vec<OrderCommandV5>>) -> CommandTapeV5 {
    let mut offsets = vec![0];
    let mut commands = Vec::new();
    for bar in bars {
        commands.extend(bar);
        offsets.push(commands.len() as u32);
    }
    CommandTapeV5::new(offsets, commands).unwrap()
}

#[test]
fn full_fill_child_waits_for_parent_chunks_three_three_three_one() {
    let mut engine = session(&[6.0, 6.0, 6.0, 6.0, 20.0]);
    let parent = place(1, Side::Buy, 10.0);
    let child = OrderCommandV5 {
        parent_id: parent.external_id,
        activation: Some(ActivationPolicy::OnParentFullFill),
        reduce_only: true,
        ..place(2, Side::Sell, 10.0)
    };
    let commands = [parent, child];
    for (bar, remaining, position) in [(0, 7.0, 3.0), (1, 4.0, 6.0), (2, 1.0, 9.0)] {
        let submitted = if bar == 0 { &commands[..] } else { &[] };
        let result = step(&mut engine, bar, submitted);
        assert_fills(&result, &[(1, Side::Buy, 3.0)]);
        assert_eq!(result.positions, vec![position]);
        assert_eq!(result.equity, 10_000.0 - position);
        assert_eq!(live_order(&engine, 1).unwrap().qty, remaining);
        let waiting = live_order(&engine, 2).unwrap();
        assert!(waiting.waiting_parent && !waiting.active);
        assert_eq!(waiting.qty, 10.0);
        assert!(result.events.iter().all(|row| row[0] != EVENT_ACTIVATE));
        assert_eq!(engine.liquidity_ledger.consumed(0), 3.0);
    }

    // The last parent unit leaves two units for its newly activated child.
    let last_parent = step(&mut engine, 3, &[]);
    assert_fills(&last_parent, &[(1, Side::Buy, 1.0), (2, Side::Sell, 2.0)]);
    assert_eq!(last_parent.positions, vec![8.0]);
    assert_eq!(last_parent.equity, 9_988.0);
    assert_eq!(
        last_parent
            .events
            .iter()
            .map(|row| (row[0], row[2], row[3]))
            .collect::<Vec<_>>(),
        vec![
            (EVENT_FILL, 1, -1),
            (EVENT_ACTIVATE, 2, 1),
            (EVENT_FILL, 2, -1)
        ]
    );
    assert!(live_order(&engine, 1).is_none());
    let active = live_order(&engine, 2).unwrap();
    assert!(active.active && !active.waiting_parent);
    assert_eq!(active.qty, 8.0);
    assert_eq!(engine.liquidity_ledger.consumed(0), 3.0);

    let last_child = step(&mut engine, 4, &[]);
    assert_fills(&last_child, &[(2, Side::Sell, 8.0)]);
    assert_eq!(last_child.positions, vec![0.0]);
    assert_eq!(last_child.equity, 9_980.0);
    assert_eq!(engine.orders_len(), 0);
}

#[test]
fn first_fill_child_activates_on_partial_parent_and_reduces_only_actual_inventory() {
    let mut engine = session(&[6.0, 20.0, 20.0]);
    let parent = OrderCommandV5 {
        tif: Some(TimeInForce::Ioc),
        ..place(1, Side::Buy, 10.0)
    };
    let child = OrderCommandV5 {
        parent_id: parent.external_id,
        activation: Some(ActivationPolicy::OnParentFirstFill),
        reduce_only: true,
        ..place(2, Side::Sell, 10.0)
    };
    let first = step(&mut engine, 0, &[parent, child]);
    assert_fills(&first, &[(1, Side::Buy, 3.0)]);
    assert_eq!(first.positions, vec![3.0]);
    assert_eq!(first.canceled_count, 1);
    assert!(live_order(&engine, 1).is_none());
    assert!(live_order(&engine, 2).unwrap().active);
    assert_eq!(
        first
            .events
            .iter()
            .filter(|row| row[0] == EVENT_ACTIVATE)
            .cloned()
            .collect::<Vec<_>>(),
        vec![vec![EVENT_ACTIVATE, STATUS_PENDING, 2, 1, 0, 0]]
    );

    // Capacity10 does not permit the requested10 to reverse actual inventory3.
    let reduced = step(&mut engine, 1, &[]);
    assert_fills(&reduced, &[(2, Side::Sell, 3.0)]);
    assert_eq!(reduced.positions, vec![0.0]);
    assert_eq!(reduced.equity, 9_994.0);
    // Existing owner retires the unexecutable leaves as soon as inventory is flat.
    // The original failed expectation is preserved in the lane's baseline proof.
    assert!(live_order(&engine, 2).is_none());
    assert_eq!(reduced.canceled_count, 1);
    assert_eq!(engine.liquidity_ledger.consumed(0), 3.0);
    assert_eq!(engine.liquidity_ledger.available(0), 7.0);
    let terminal = step(&mut engine, 2, &[]);
    assert_fills(&terminal, &[]);
    assert_eq!(terminal.positions, vec![0.0]);
    assert_eq!(terminal.canceled_count, 0);
    assert_eq!(engine.orders_len(), 0);
}

#[test]
fn reduce_only_fok_requires_original_accepted_demand_but_exact_reduction_works() {
    for (entry_side, exit_side, position) in
        [(Side::Buy, Side::Sell, 3.0), (Side::Sell, Side::Buy, -3.0)]
    {
        for qty in [10.0, 3.0] {
            let mut engine = session(&[6.0, 6.0, 6.0]);
            let exit = OrderCommandV5 {
                tif: Some(TimeInForce::Fok),
                reduce_only: true,
                ..place(2, exit_side, qty)
            };
            // Whole-tape runners reserve bar0 for the initial account snapshot.
            let commands = tape(vec![vec![], vec![place(1, entry_side, 3.0)], vec![exit]]);
            let audit = engine.run_typed_audit_v1(&commands).unwrap();
            let exact = qty == 3.0;
            assert_eq!(
                audit.fills.order_id,
                if exact { vec![1, 2] } else { vec![1] }
            );
            assert_eq!(
                audit.fills.qty,
                if exact { vec![3.0, 3.0] } else { vec![3.0] }
            );
            assert!(audit.fills.price.iter().all(|&price| price == 100.0));
            assert!(audit.fills.fee.iter().all(|&fee| fee == 3.0));
            let score = &audit.compact.score;
            assert_eq!(
                score.final_positions,
                vec![if exact { 0.0 } else { position }]
            );
            assert_eq!(score.final_equity, if exact { 9_994.0 } else { 9_997.0 });
            assert_eq!(score.total_fee, if exact { 6.0 } else { 3.0 });
            assert_eq!(score.total_turnover, if exact { 600.0 } else { 300.0 });
            assert_eq!(score.canceled_count, i64::from(!exact));
            let state = audit.terminal_state.as_ref().unwrap();
            assert_eq!(state.qty[1], qty);
            assert_eq!(state.remaining_qty[1], if exact { 0.0 } else { 10.0 });
            assert_eq!(
                state.status[1],
                if exact {
                    STATUS_FILLED
                } else {
                    STATUS_CANCELED
                }
            );
            assert!(!state.active[1] && !state.waiting_parent[1]);
            assert_eq!(
                engine.liquidity_ledger.consumed(0),
                if exact { 3.0 } else { 0.0 }
            );
            assert_eq!(
                engine.liquidity_ledger.available(0),
                if exact { 0.0 } else { 3.0 }
            );
            assert_eq!(engine.orders_len(), 0);
            engine.validate_lifecycle_indexes().unwrap();
        }
    }
}

#[test]
fn legacy_bar_touch_clips_once_without_changing_fok_accepted_demand() {
    for (entry_side, exit_side) in [(Side::Buy, Side::Sell), (Side::Sell, Side::Buy)] {
        for tif in [TimeInForce::Gtc, TimeInForce::Ioc, TimeInForce::Fok] {
            let mut engine = session(&[100.0, 100.0, 100.0]);
            engine
                .set_execution_model(ExecutionModelPlanV1::legacy(0.0).unwrap())
                .unwrap();
            let entry = step(&mut engine, 0, &[place(1, entry_side, 3.0)]);
            assert_fills(&entry, &[(1, entry_side, 3.0)]);
            let exit = OrderCommandV5 {
                tif: Some(tif),
                reduce_only: true,
                ..place(2, exit_side, 10.0)
            };
            let result = step(&mut engine, 1, &[exit]);
            if tif == TimeInForce::Fok {
                assert_fills(&result, &[]);
                assert_eq!(result.canceled_count, 1);
                assert_eq!(result.positions[0].abs(), 3.0);
                assert_eq!(result.equity, 9_997.0);
            } else {
                assert_fills(&result, &[(2, exit_side, 3.0)]);
                assert_eq!(result.canceled_count, 0);
                assert_eq!(result.positions, vec![0.0]);
                assert_eq!(result.equity, 9_994.0);
            }
            assert_eq!(engine.orders_len(), 0);
            let after = step(&mut engine, 2, &[]);
            assert_eq!(after.event_count, 0);
            assert_eq!(after.canceled_count, 0);
        }
    }
}

#[test]
fn non_fok_reduce_only_never_overcloses_or_loses_terminal_remainder() {
    for (entry_side, exit_side) in [(Side::Buy, Side::Sell), (Side::Sell, Side::Buy)] {
        for tif in [TimeInForce::Gtc, TimeInForce::Ioc] {
            let mut engine = session(&[6.0, 6.0, 20.0, 20.0]);
            let exit = OrderCommandV5 {
                tif: Some(tif),
                reduce_only: true,
                ..place(2, exit_side, 10.0)
            };
            let commands = tape(vec![
                vec![],
                vec![place(1, entry_side, 3.0)],
                vec![exit],
                vec![],
            ]);
            let audit = engine.run_typed_audit_v1(&commands).unwrap();
            assert_eq!(audit.fills.order_id, vec![1, 2]);
            assert_eq!(audit.fills.qty, vec![3.0, 3.0]);
            assert_eq!(audit.compact.score.final_positions, vec![0.0]);
            assert_eq!(audit.compact.score.final_equity, 9_994.0);
            assert_eq!(audit.compact.score.total_fee, 6.0);
            assert_eq!(audit.compact.score.total_turnover, 600.0);
            let state = audit.terminal_state.as_ref().unwrap();
            assert_eq!(state.status[1], STATUS_CANCELED);
            assert_eq!(state.remaining_qty[1], 7.0);
            assert_eq!(state.bar[1], 2);
            assert_eq!(engine.orders_len(), 0);
            engine.validate_lifecycle_indexes().unwrap();
        }
    }
}

#[test]
fn failed_reduce_only_fok_preserves_shared_liquidity_for_independent_fok() {
    let mut engine = session(&[6.0, 6.0, 6.0]);
    let oversized = OrderCommandV5 {
        tif: Some(TimeInForce::Fok),
        reduce_only: true,
        ..place(2, Side::Sell, 10.0)
    };
    let independent = OrderCommandV5 {
        tif: Some(TimeInForce::Fok),
        ..place(3, Side::Sell, 3.0)
    };
    let commands = tape(vec![
        vec![],
        vec![place(1, Side::Buy, 3.0)],
        vec![oversized, independent],
    ]);
    let audit = engine.run_typed_audit_v1(&commands).unwrap();
    assert_eq!(audit.fills.order_id, vec![1, 3]);
    assert_eq!(audit.fills.qty, vec![3.0, 3.0]);
    assert_eq!(audit.fills.fee, vec![3.0, 3.0]);
    assert_eq!(audit.compact.score.final_positions, vec![0.0]);
    assert_eq!(audit.compact.score.final_equity, 9_994.0);
    assert_eq!(audit.compact.score.total_turnover, 600.0);
    let state = audit.terminal_state.as_ref().unwrap();
    assert_eq!(
        state.status,
        vec![STATUS_FILLED, STATUS_CANCELED, STATUS_FILLED]
    );
    assert_eq!(state.remaining_qty, vec![0.0, 10.0, 0.0]);
    assert_eq!(engine.liquidity_ledger.consumed(0), 3.0);
    assert_eq!(engine.liquidity_ledger.available(0), 0.0);
    engine.validate_lifecycle_indexes().unwrap();
}

#[test]
fn liquidity_short_fok_leaves_capacity_for_an_independent_order() {
    let mut engine = session(&[6.0]);
    let oversized = OrderCommandV5 {
        tif: Some(TimeInForce::Fok),
        ..place(1, Side::Buy, 4.0)
    };
    let independent = OrderCommandV5 {
        tif: Some(TimeInForce::Fok),
        ..place(2, Side::Buy, 3.0)
    };
    let result = step(&mut engine, 0, &[oversized, independent]);
    assert_fills(&result, &[(2, Side::Buy, 3.0)]);
    assert_eq!(result.positions, vec![3.0]);
    assert_eq!(result.equity, 9_997.0);
    assert_eq!(result.fee, 3.0);
    assert_eq!(result.turnover, 300.0);
    assert_eq!(result.canceled_count, 1);
    assert_eq!(engine.liquidity_ledger.consumed(0), 3.0);
    assert_eq!(engine.liquidity_ledger.available(0), 0.0);
    assert_eq!(engine.orders_len(), 0);
}
