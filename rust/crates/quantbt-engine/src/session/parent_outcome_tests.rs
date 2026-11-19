//! Source witnesses for late parent admission. Authored NOT_RUN in this lane.

use super::*;
use crate::execution_model::CostModelV1;

type Command = ([i64; CODE_WIDTH], [f64; VALUE_WIDTH], i64);

fn market() -> Arc<FullMarketData> {
    Arc::new(
        FullMarketData::new(
            (0..12).collect(),
            vec![100.0; 12],
            vec![110.0; 12],
            vec![90.0; 12],
            vec![100.0; 12],
            vec![6.0; 12],
            vec![0.0; 12],
            vec![false; 12],
            1,
        )
        .unwrap(),
    )
}

fn with_market(market: Arc<FullMarketData>, contract: i64) -> FullSession {
    let mut engine = FullSession::new(
        market,
        vec![1.0],
        vec![5.0],
        vec![0.0],
        10_000.0,
        0.0,
        0.0,
        false,
    )
    .unwrap();
    engine.set_event_contract(contract).unwrap();
    engine
}

fn session() -> FullSession {
    with_market(market(), CONTRACT_EVENT_LIFECYCLE_V3_NEXT_OPEN)
}

fn cost_model(engine: &mut FullSession) {
    engine
        .set_execution_model(ExecutionModelPlanV1::Cost(
            CostModelV1::new(0.0, 0.0, 0.0, 0.0, Some(0.5)).unwrap(),
        ))
        .unwrap();
}

fn place(id: i64, side: i64, qty: f64) -> Command {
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
    (code, [qty, 0.0, 0.0], -1)
}

fn limit(id: i64, side: i64, qty: f64, price: f64) -> Command {
    let mut command = place(id, side, qty);
    command.0[3] = ORDER_LIMIT;
    command.1[1] = price;
    command
}

fn child(id: i64, parent: i64, side: i64, qty: f64, activation: i64) -> Command {
    let mut command = place(id, side, qty);
    command.0[5] = 1;
    command.0[8] = parent;
    command.0[11] = activation;
    command
}

fn replace(mut command: Command, target: i64) -> Command {
    command.0[0] = ACTION_REPLACE;
    command.0[7] = target;
    command
}

fn cancel(target: i64) -> Command {
    let mut command = place(-1, SIDE_BUY, 1.0);
    command.0[0] = ACTION_CANCEL;
    command.0[7] = target;
    command
}

fn run_mask(engine: &mut FullSession, bar: usize, commands: &[Command], mask: u8) -> StepBuffers {
    let codes: Vec<_> = commands.iter().flat_map(|command| command.0).collect();
    let values: Vec<_> = commands.iter().flat_map(|command| command.1).collect();
    let expiry: Vec<_> = commands.iter().map(|command| command.2).collect();
    let mut buffers = StepBuffers::default();
    engine
        .step_with_buffers(
            bar,
            &codes,
            &values,
            &expiry,
            commands.len(),
            mask,
            false,
            &mut buffers,
        )
        .unwrap();
    engine.validate_lifecycle_indexes().unwrap();
    buffers
}

fn run(engine: &mut FullSession, bar: usize, commands: &[Command]) -> StepBuffers {
    run_mask(engine, bar, commands, OUTPUT_ALL)
}

fn activations(buffers: &StepBuffers) -> Vec<(i64, i64)> {
    buffers
        .events
        .kind
        .iter()
        .enumerate()
        .filter(|(_, kind)| **kind == EVENT_ACTIVATE)
        .map(|(index, _)| {
            (
                buffers.events.order_id[index],
                buffers.events.target_id[index],
            )
        })
        .collect()
}

fn assert_rejected(buffers: &StepBuffers, id: i64) {
    assert!(buffers.events.kind.iter().enumerate().any(|(index, kind)| {
        *kind == EVENT_REJECT
            && buffers.events.order_id[index] == id
            && buffers.events.reject_code[index] == REJECT_PARENT_OUTCOME_NOT_ELIGIBLE
    }));
}

#[test]
fn late_actual_full_and_first_activate_at_own_bar_in_both_clocks_and_directions() {
    for contract in [
        CONTRACT_EVENT_LIFECYCLE_V2_NEXT_BAR_CLOSE,
        CONTRACT_EVENT_LIFECYCLE_V3_NEXT_OPEN,
    ] {
        for side in [SIDE_BUY, SIDE_SELL] {
            for activation in [
                ACTIVATION_ON_PARENT_FIRST_FILL,
                ACTIVATION_ON_PARENT_FULL_FILL,
            ] {
                let mut engine = with_market(market(), contract);
                run(&mut engine, 0, &[]);
                let earlier = run(&mut engine, 1, &[place(1, side, 3.0)]);
                assert_eq!(earlier.fills.order_id, vec![1]);
                assert!(activations(&earlier).is_empty());
                assert_eq!(engine.orders_len(), 0);
                let facts = engine.parent_outcomes.lookup(1).unwrap();
                assert!(facts.ever_filled && facts.full_fill_reached && facts.terminal);
                let later = run(&mut engine, 2, &[child(2, 1, -side, 1.0, activation)]);
                assert_eq!(activations(&later), vec![(2, 1)]);
                assert_eq!(later.fills.order_id, vec![2]);
                assert_eq!(engine.positions, vec![2.0 * side as f64]);
            }
        }
    }
}

#[test]
fn legacy_clipped_terminal_proves_first_not_full_and_preserves_existing_waiter() {
    for side in [SIDE_BUY, SIDE_SELL] {
        let mut engine = session();
        run(&mut engine, 0, &[]);
        run(&mut engine, 1, &[place(1, side, 3.0)]);
        let mut parent = place(2, -side, 10.0);
        parent.0[5] = 1;
        let waiting = child(3, 2, side, 1.0, ACTIVATION_ON_PARENT_FULL_FILL);
        let clipped = run(&mut engine, 2, &[parent, waiting]);
        assert_eq!(clipped.fills.order_id, vec![2]);
        assert_eq!(clipped.fills.qty, vec![3.0]);
        let facts = engine.parent_outcomes.lookup(2).unwrap();
        assert!(facts.ever_filled && facts.terminal && !facts.full_fill_reached);
        let mut first = child(4, 2, side, 1.0, ACTIVATION_ON_PARENT_FIRST_FILL);
        first.0[5] = 0;
        let full = child(5, 2, side, 1.0, ACTIVATION_ON_PARENT_FULL_FILL);
        let later = run(&mut engine, 3, &[first, full]);
        assert_eq!(activations(&later), vec![(4, 2)]);
        assert_eq!(later.fills.order_id, vec![4]);
        assert_rejected(&later, 5);
        assert!(engine.parent_outcomes.lookup(5).is_none());
        let waiter = engine.orders.get(engine.find_pending(3).unwrap()).unwrap();
        assert!(waiter.waiting_parent && !waiter.active);
    }
}

#[test]
fn terminal_without_actual_fill_rejects_cancel_expiry_fok_margin_and_reduce_only() {
    for disposition in 0..5 {
        let mut engine = session();
        let mut parent = limit(1, SIDE_BUY, 1.0, 50.0);
        match disposition {
            1 => {
                parent.0[4] = TIF_GTD;
                parent.2 = 2;
            }
            2 => {
                cost_model(&mut engine);
                parent = place(1, SIDE_BUY, 10.0);
                parent.0[4] = TIF_FOK;
            }
            3 => {
                parent = place(1, SIDE_BUY, 1_000.0);
            }
            4 => {
                parent = place(1, SIDE_SELL, 1.0);
                parent.0[5] = 1;
            }
            _ => {}
        }
        run(&mut engine, 0, &[]);
        run(&mut engine, 1, &[parent]);
        let commands = if disposition == 0 {
            vec![cancel(1)]
        } else {
            vec![]
        };
        run(&mut engine, 2, &commands);
        let facts = engine.parent_outcomes.lookup(1).unwrap();
        assert!(facts.terminal && !facts.ever_filled && !facts.full_fill_reached);
        let later = run(
            &mut engine,
            3,
            &[
                child(2, 1, SIDE_SELL, 1.0, ACTIVATION_ON_PARENT_FIRST_FILL),
                child(3, 1, SIDE_SELL, 1.0, ACTIVATION_ON_PARENT_FULL_FILL),
            ],
        );
        assert_rejected(&later, 2);
        assert_rejected(&later, 3);
        assert!(later.fills.order_id.is_empty());
        assert_eq!(engine.parent_outcome_record_count(), 1);
    }
}

#[test]
fn unknown_parent_waits_and_waiting_gtd_expires_before_future_parent_matching() {
    let mut engine = session();
    run(&mut engine, 0, &[]);
    let mut expiring = child(1, 99, SIDE_SELL, 1.0, ACTIVATION_ON_PARENT_FULL_FILL);
    expiring.0[4] = TIF_GTD;
    expiring.2 = 2;
    run(
        &mut engine,
        1,
        &[
            expiring,
            child(2, 99, SIDE_SELL, 1.0, ACTIVATION_ON_PARENT_FIRST_FILL),
        ],
    );
    assert!(engine.parent_outcomes.lookup(99).is_none());
    assert!(
        engine
            .orders
            .get(engine.find_pending(2).unwrap())
            .unwrap()
            .waiting_parent
    );
    let future = run(&mut engine, 2, &[place(99, SIDE_BUY, 3.0)]);
    assert_eq!(future.fills.order_id, vec![99, 2]);
    assert_eq!(activations(&future), vec![(2, 99)]);
    assert_eq!(future.events.kind[0], EVENT_EXPIRE);
    assert_eq!(future.events.order_id[0], 1);
    assert!(engine.parent_outcomes.lookup(1).unwrap().terminal);
}

#[test]
fn replacement_alias_children_are_sequence_sorted_after_active_peers_and_ids_stay_integer() {
    let mut engine = session();
    let a = (1_i64 << 53) + 1;
    let b = a + 2;
    let c = a + 4;
    run(&mut engine, 0, &[]);
    run(&mut engine, 1, &[limit(a, SIDE_BUY, 3.0, 50.0)]);
    run(&mut engine, 2, &[replace(limit(b, SIDE_BUY, 3.0, 50.0), a)]);
    let filled = run(
        &mut engine,
        3,
        &[
            child(20, b, SIDE_SELL, 1.0, ACTIVATION_ON_PARENT_FIRST_FILL),
            child(21, a, SIDE_SELL, 1.0, ACTIVATION_ON_PARENT_FIRST_FILL),
            place(22, SIDE_BUY, 1.0),
            replace(place(c, SIDE_BUY, 3.0), a),
        ],
    );
    assert_eq!(filled.fills.order_id, vec![22, c, 20, 21]);
    assert_eq!(activations(&filled), vec![(20, c), (21, c)]);
    for alias in [a, b, c] {
        let facts = engine.parent_outcomes.lookup(alias).unwrap();
        assert_eq!(facts.primary_id, c);
        assert!(facts.full_fill_reached && facts.terminal);
    }
    let late_commands = [
        child(30, a, SIDE_SELL, 0.25, ACTIVATION_ON_PARENT_FULL_FILL),
        child(31, b, SIDE_SELL, 0.25, ACTIVATION_ON_PARENT_FULL_FILL),
        child(32, c, SIDE_SELL, 0.25, ACTIVATION_ON_PARENT_FULL_FILL),
    ];
    let late = run(&mut engine, 4, &late_commands);
    assert_eq!(activations(&late), vec![(30, c), (31, c), (32, c)]);
    assert_eq!(late.fills.order_id, vec![30, 31, 32]);
    assert_eq!(late_commands[0].0[8], a);
    assert_eq!(late_commands[1].0[8], b);
}

#[test]
fn replacement_starts_new_facts_and_amendment_governs_remaining_demand() {
    let mut engine = session();
    cost_model(&mut engine);
    run(&mut engine, 0, &[]);
    run(&mut engine, 1, &[place(1, SIDE_BUY, 10.0)]);
    assert!(engine.parent_outcomes.lookup(1).unwrap().ever_filled);
    run(
        &mut engine,
        2,
        &[
            replace(limit(2, SIDE_BUY, 4.0, 50.0), 1),
            child(3, 1, SIDE_SELL, 1.0, ACTIVATION_ON_PARENT_FIRST_FILL),
        ],
    );
    let facts = engine.parent_outcomes.lookup(1).unwrap();
    assert_eq!(facts.primary_id, 2);
    assert!(!facts.ever_filled && !facts.full_fill_reached && !facts.terminal);
    assert!(
        engine
            .orders
            .get(engine.find_pending(3).unwrap())
            .unwrap()
            .waiting_parent
    );
    let mut amend = limit(-1, SIDE_BUY, 2.0, 100.0);
    amend.0[0] = ACTION_AMEND;
    amend.0[7] = 1;
    let completed = run(&mut engine, 3, &[amend]);
    assert_eq!(completed.fills.order_id, vec![2, 3]);
    assert_eq!(completed.fills.qty, vec![2.0, 1.0]);
    assert_eq!(activations(&completed), vec![(3, 2)]);
    assert!(engine.parent_outcomes.lookup(1).unwrap().full_fill_reached);
    let later = run(
        &mut engine,
        4,
        &[child(4, 1, SIDE_SELL, 1.0, ACTIVATION_ON_PARENT_FULL_FILL)],
    );
    assert_eq!(activations(&later), vec![(4, 2)]);
}

#[test]
fn late_first_accepts_live_partial_while_full_waits_until_actual_completion() {
    let mut engine = session();
    cost_model(&mut engine);
    run(&mut engine, 0, &[]);
    run(&mut engine, 1, &[place(1, SIDE_BUY, 10.0)]);
    let second = run(
        &mut engine,
        2,
        &[
            child(2, 1, SIDE_SELL, 1.0, ACTIVATION_ON_PARENT_FIRST_FILL),
            child(3, 1, SIDE_SELL, 1.0, ACTIVATION_ON_PARENT_FULL_FILL),
        ],
    );
    assert_eq!(activations(&second), vec![(2, 1)]);
    assert_eq!(second.fills.order_id, vec![1]);
    assert!(
        engine
            .orders
            .get(engine.find_pending(2).unwrap())
            .unwrap()
            .active
    );
    assert!(
        engine
            .orders
            .get(engine.find_pending(3).unwrap())
            .unwrap()
            .waiting_parent
    );
    run(&mut engine, 3, &[]);
    let completed = run(&mut engine, 4, &[]);
    assert_eq!(completed.fills.order_id, vec![1, 2, 3]);
    assert_eq!(activations(&completed), vec![(3, 1)]);
    assert!(engine.parent_outcomes.lookup(1).unwrap().full_fill_reached);
}

#[test]
fn ineligible_replacement_preserves_live_target_and_does_not_rebind_aliases() {
    let mut engine = session();
    run(&mut engine, 0, &[]);
    run(
        &mut engine,
        1,
        &[limit(1, SIDE_BUY, 1.0, 50.0), limit(2, SIDE_BUY, 1.0, 50.0)],
    );
    let rejected = run(
        &mut engine,
        2,
        &[
            cancel(1),
            replace(
                child(3, 1, SIDE_SELL, 1.0, ACTIVATION_ON_PARENT_FULL_FILL),
                2,
            ),
        ],
    );
    assert_rejected(&rejected, 3);
    assert!(engine.find_pending(2).is_some());
    assert!(!engine.parent_outcomes.lookup(2).unwrap().terminal);
    assert!(engine.parent_outcomes.lookup(3).is_none());
    assert_eq!(engine.parent_outcome_record_count(), 2);
    run(&mut engine, 3, &[replace(place(4, SIDE_BUY, 1.0), 2)]);
    assert_eq!(engine.parent_outcomes.lookup(2).unwrap().primary_id, 4);
}

#[test]
fn prospective_aliases_reject_literal_indirect_and_inherited_cycles() {
    for chain_length in [1_i64, 2, 3] {
        let mut engine = session();
        run(&mut engine, 0, &[]);
        let commands: Vec<_> = (0..chain_length - 1)
            .map(|index| {
                child(
                    10 + index,
                    11 + index,
                    SIDE_BUY,
                    1.0,
                    ACTIVATION_ON_PARENT_FULL_FILL,
                )
            })
            .collect();
        run(&mut engine, 1, &commands);
        let closing_id = 10 + chain_length - 1;
        let rejected = run(
            &mut engine,
            2,
            &[child(
                closing_id,
                10,
                SIDE_BUY,
                1.0,
                ACTIVATION_ON_PARENT_FULL_FILL,
            )],
        );
        assert_rejected(&rejected, closing_id);
        assert!(engine.parent_outcomes.lookup(closing_id).is_none());
        assert_eq!(engine.orders_len(), (chain_length - 1) as usize);
    }
    let mut engine = session();
    run(&mut engine, 0, &[]);
    run(&mut engine, 1, &[limit(1, SIDE_BUY, 1.0, 50.0)]);
    run(&mut engine, 2, &[replace(limit(2, SIDE_BUY, 1.0, 50.0), 1)]);
    let rejected = run(
        &mut engine,
        3,
        &[replace(
            child(3, 1, SIDE_BUY, 1.0, ACTIVATION_ON_PARENT_FIRST_FILL),
            2,
        )],
    );
    assert_rejected(&rejected, 3);
    assert!(engine.find_pending(1).is_some());
    assert_eq!(engine.find_pending(1), engine.find_pending(2));
    assert!(engine.parent_outcomes.lookup(3).is_none());
}

#[test]
fn journal_retry_abort_and_commit_restore_revision_aliases_and_partial_flags() {
    let mut engine = session();
    cost_model(&mut engine);
    run(&mut engine, 0, &[]);
    run(&mut engine, 1, &[place(1, SIDE_BUY, 10.0)]);
    let initial = engine.parent_outcomes.snapshot().unwrap();
    let commands = [
        replace(place(2, SIDE_BUY, 2.0), 1),
        child(3, 1, SIDE_SELL, 1.0, ACTIVATION_ON_PARENT_FIRST_FILL),
    ];
    engine.begin_bar_transaction(2).unwrap();
    assert!(engine.parent_outcomes.snapshot().is_err());
    for _ in 0..3 {
        let tentative = run(&mut engine, 2, &commands);
        assert_eq!(tentative.fills.order_id, vec![2, 3]);
        assert_eq!(engine.parent_outcomes.lookup(1).unwrap().primary_id, 2);
        engine.retry_bar_transaction().unwrap();
        assert_eq!(engine.next_bar(), 2);
        assert_eq!(engine.positions, vec![3.0]);
        assert_eq!(
            engine
                .orders
                .get(engine.find_pending(1).unwrap())
                .unwrap()
                .qty,
            7.0
        );
        assert!(engine.parent_outcomes.lookup(2).is_none());
    }
    engine.abort_bar_transaction().unwrap();
    assert_eq!(engine.parent_outcomes.snapshot().unwrap(), initial);
    engine.begin_bar_transaction(2).unwrap();
    run(&mut engine, 2, &commands);
    engine.commit_bar_transaction().unwrap();
    let committed = engine.parent_outcomes.snapshot().unwrap();
    let id = (1_i64 << 53) + 1;
    engine.begin_bar_transaction(3).unwrap();
    run(&mut engine, 3, &[place(id, SIDE_BUY, 1.0)]);
    assert!(engine.parent_outcomes.lookup(id).unwrap().full_fill_reached);
    engine.abort_bar_transaction().unwrap();
    assert_eq!(engine.parent_outcomes.snapshot().unwrap(), committed);
    let later = run(
        &mut engine,
        3,
        &[child(4, 1, SIDE_SELL, 1.0, ACTIVATION_ON_PARENT_FULL_FILL)],
    );
    assert_eq!(activations(&later), vec![(4, 2)]);
}

#[test]
fn rolled_back_fill_cannot_authorize_a_late_child() {
    let mut engine = session();
    run(&mut engine, 0, &[]);
    run(&mut engine, 1, &[limit(1, SIDE_BUY, 2.0, 50.0)]);
    engine.begin_bar_transaction(2).unwrap();
    let mut amend = limit(-1, SIDE_BUY, 2.0, 100.0);
    amend.0[0] = ACTION_AMEND;
    amend.0[7] = 1;
    run(&mut engine, 2, &[amend]);
    assert!(engine.parent_outcomes.lookup(1).unwrap().full_fill_reached);
    engine.retry_bar_transaction().unwrap();
    let chosen = run(
        &mut engine,
        2,
        &[child(2, 1, SIDE_SELL, 1.0, ACTIVATION_ON_PARENT_FULL_FILL)],
    );
    assert!(activations(&chosen).is_empty());
    assert!(chosen.fills.order_id.is_empty());
    assert!(
        engine
            .orders
            .get(engine.find_pending(2).unwrap())
            .unwrap()
            .waiting_parent
    );
    engine.commit_bar_transaction().unwrap();
    assert!(!engine.parent_outcomes.lookup(1).unwrap().ever_filled);
}

#[test]
fn committed_checkpoint_restores_terminal_history_and_live_fact_indices() {
    let market = market();
    let contract = CONTRACT_EVENT_LIFECYCLE_V3_NEXT_OPEN;
    let mut engine = with_market(Arc::clone(&market), contract);
    run(&mut engine, 0, &[]);
    run(&mut engine, 1, &[place(1, SIDE_BUY, 3.0)]);
    run(&mut engine, 2, &[limit(2, SIDE_BUY, 1.0, 50.0)]);
    let caller = CallerStateV1::new("parent-test-v1".to_owned(), vec![1, 2]).unwrap();
    let checkpoint = engine.checkpoint_session(caller.clone()).unwrap();
    engine.begin_bar_transaction(3).unwrap();
    assert!(engine.checkpoint_session(caller.clone()).is_err());
    engine.abort_bar_transaction().unwrap();
    let mut restored = with_market(Arc::clone(&market), contract);
    assert_eq!(
        restored
            .restore_session(&checkpoint, "parent-test-v1")
            .unwrap(),
        caller
    );
    assert_eq!(
        restored.parent_outcomes.snapshot().unwrap(),
        engine.parent_outcomes.snapshot().unwrap()
    );
    assert!(
        restored
            .restore_session(&checkpoint, "parent-test-v1")
            .is_err()
    );
    let commands = [
        cancel(2),
        child(3, 1, SIDE_SELL, 1.0, ACTIVATION_ON_PARENT_FULL_FILL),
    ];
    let resumed = run(&mut restored, 3, &commands);
    let uninterrupted = run(&mut engine, 3, &commands);
    assert_eq!(resumed.fills.order_id, uninterrupted.fills.order_id);
    assert_eq!(activations(&resumed), vec![(3, 1)]);
    assert!(restored.parent_outcomes.lookup(2).unwrap().terminal);
    assert_eq!(
        restored.parent_outcomes.snapshot().unwrap(),
        engine.parent_outcomes.snapshot().unwrap()
    );
    restored.reset();
    let resets = restored.session_reset_count();
    restored
        .restore_session(&checkpoint, "parent-test-v1")
        .unwrap();
    assert_eq!(restored.session_reset_count(), resets);
    assert_eq!(restored.next_bar(), 3);
}

#[test]
fn reset_clears_history_and_only_safe_reset_releases_fact_capacity() {
    let mut engine = session();
    run(&mut engine, 0, &[]);
    let commands: Vec<_> = (1..=64).map(|id| place(id, SIDE_BUY, 0.01)).collect();
    run(&mut engine, 1, &commands);
    assert_eq!(engine.orders_len(), 0);
    assert_eq!(engine.parent_outcome_record_count(), 64);
    assert_eq!(engine.parent_outcome_alias_count(), 64);
    engine.release_resettable_scratch_capacity(0);
    assert!(engine.parent_outcome_record_capacity() >= 64);
    assert!(engine.parent_outcome_alias_capacity() >= 64);
    engine.begin_bar_transaction(2).unwrap();
    run(&mut engine, 2, &[place(65, SIDE_BUY, 1.0)]);
    engine.reset();
    assert_eq!(engine.active_bar_transaction(), None);
    assert_eq!(engine.parent_outcome_record_count(), 0);
    assert_eq!(engine.parent_outcome_alias_count(), 0);
    assert!(engine.parent_outcomes.lookup(1).is_none());
    engine.release_resettable_scratch_capacity(0);
    assert_eq!(engine.parent_outcome_record_capacity(), 0);
    assert_eq!(engine.parent_outcome_alias_capacity(), 0);
    engine.begin_bar_transaction(0).unwrap();
    engine.abort_bar_transaction().unwrap();
    run(&mut engine, 0, &[]);
    let later = run(
        &mut engine,
        1,
        &[child(66, 1, SIDE_SELL, 1.0, ACTIVATION_ON_PARENT_FULL_FILL)],
    );
    assert!(activations(&later).is_empty());
    assert!(
        engine
            .orders
            .get(engine.find_pending(66).unwrap())
            .unwrap()
            .waiting_parent
    );
}

#[test]
fn facts_do_not_depend_on_detail_projection_or_terminal_retention() {
    let mut engine = session();
    run_mask(&mut engine, 0, &[], 0);
    let earlier = run_mask(&mut engine, 1, &[place(1, SIDE_BUY, 2.0)], 0);
    assert!(earlier.fills.order_id.is_empty() && earlier.events.kind.is_empty());
    assert_eq!(engine.orders_len(), 0);
    run_mask(
        &mut engine,
        2,
        &[child(2, 1, SIDE_SELL, 1.0, ACTIVATION_ON_PARENT_FULL_FILL)],
        0,
    );
    assert_eq!(engine.positions, vec![1.0]);
    assert!(engine.parent_outcomes.lookup(2).unwrap().full_fill_reached);
    assert_eq!(engine.parent_outcome_record_count(), 2);
}

#[test]
fn rejected_arena_insert_publishes_no_facts_and_store_errors_are_not_order_rejects() {
    let mut engine = session();
    engine.orders = OrderArena::new(1, 2);
    run(&mut engine, 0, &[]);
    run(
        &mut engine,
        1,
        &[limit(1, SIDE_BUY, 1.0, 50.0), limit(2, SIDE_BUY, 1.0, 50.0)],
    );
    assert_eq!(engine.parent_outcome_record_count(), 1);
    assert!(engine.parent_outcomes.lookup(2).is_none());
    assert_eq!(engine.active_external_alias_count(), 1);
    let mut failed = session();
    failed.parent_outcomes = ParentOutcomeStoreV1::new(0);
    run(&mut failed, 0, &[]);
    let command = place(1, SIDE_BUY, 1.0);
    let mut buffers = StepBuffers::default();
    let error = failed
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
        .err()
        .expect("store admission failure must propagate");
    assert!(error.contains("parent outcome record limit"));
    assert_eq!(failed.parent_outcome_record_count(), 0);
    assert_eq!(failed.active_external_alias_count(), 0);
    assert_eq!(failed.orders_len(), 0);
}

#[test]
fn captured_actual_basis_uses_partial_accepted_fills_and_is_retention_independent() {
    for mask in [0, OUTPUT_ALL] {
        let market = Arc::new(
            FullMarketData::new(
                vec![0, 1, 2, 3],
                vec![100.0, 100.0, 110.0, 110.0],
                vec![100.0, 100.0, 110.0, 110.0],
                vec![100.0, 100.0, 110.0, 110.0],
                vec![100.0, 100.0, 110.0, 110.0],
                vec![0.0, 4.0, 6.0, 0.0],
                vec![0.0; 4],
                vec![false; 4],
                1,
            )
            .unwrap(),
        );
        let mut on = with_market(Arc::clone(&market), CONTRACT_EVENT_LIFECYCLE_V3_NEXT_OPEN);
        let mut off = with_market(market, CONTRACT_EVENT_LIFECYCLE_V3_NEXT_OPEN);
        on.set_parent_fill_basis_capture(true).unwrap();
        for owner in [&mut on, &mut off] {
            owner
                .set_execution_model(ExecutionModelPlanV1::Cost(
                    CostModelV1::new(0.0, 0.0, 0.0, 0.0, Some(1.0)).unwrap(),
                ))
                .unwrap();
        }
        for bar in 0..3 {
            let commands = if bar == 1 {
                vec![place(1, SIDE_BUY, 10.0)]
            } else {
                vec![]
            };
            let left = run_mask(&mut on, bar, &commands, mask);
            let right = run_mask(&mut off, bar, &commands, mask);
            assert_eq!(on.equity.to_bits(), off.equity.to_bits());
            assert_eq!(on.positions, off.positions);
            assert_eq!(left.fills.qty, right.fills.qty);
            assert_eq!(left.fills.price, right.fills.price);
            assert_eq!(left.fills.fee, right.fills.fee);
        }
        let basis = on.parent_fill_basis(1).unwrap();
        assert_eq!(basis.quantity, 10.0);
        assert_eq!(basis.first_price, Some(100.0));
        assert_eq!(basis.price_quantity_sum, 1060.0);
        assert_eq!(basis.average_fill_price(), Some(106.0));
        assert_eq!(basis.fill_count, 2);
        assert!(off.parent_fill_basis(1).is_none());
    }
}

#[test]
fn captured_basis_uses_slipped_price_clipped_quantity_and_no_rejected_price() {
    for side in [SIDE_BUY, SIDE_SELL] {
        let mut engine = session();
        engine.set_parent_fill_basis_capture(true).unwrap();
        engine
            .set_execution_model(ExecutionModelPlanV1::legacy(0.01).unwrap())
            .unwrap();
        run(&mut engine, 0, &[]);
        run(&mut engine, 1, &[place(1, side, 7.0)]);
        assert_eq!(
            engine.parent_fill_basis(1).unwrap().average_fill_price(),
            Some(if side == SIDE_BUY { 101.0 } else { 99.0 })
        );
        let mut exit = place(2, -side, 10.0);
        exit.0[5] = 1;
        run(&mut engine, 2, &[exit]);
        let basis = engine.parent_fill_basis(2).unwrap();
        assert_eq!(basis.quantity, 7.0);
        assert_eq!(
            basis.average_fill_price(),
            Some(if side == SIDE_BUY { 99.0 } else { 101.0 })
        );
        assert!(!engine.parent_outcomes.lookup(2).unwrap().full_fill_reached);
        run(&mut engine, 3, &[place(3, SIDE_BUY, 1_000_000.0)]);
        let rejected = engine.parent_fill_basis(3).unwrap();
        assert_eq!(rejected.quantity, 0.0);
        assert_eq!(rejected.first_price, None);
        assert_eq!(rejected.average_fill_price(), None);
    }
}

#[test]
fn captured_basis_transaction_checkpoint_and_reset_keep_actual_revision_provenance() {
    let market = market();
    let contract = CONTRACT_EVENT_LIFECYCLE_V3_NEXT_OPEN;
    let mut engine = with_market(Arc::clone(&market), contract);
    engine.set_parent_fill_basis_capture(true).unwrap();
    cost_model(&mut engine);
    run(&mut engine, 0, &[]);
    run(&mut engine, 1, &[place(1, SIDE_BUY, 10.0)]);
    assert_eq!(engine.parent_fill_basis(1).unwrap().quantity, 3.0);
    let before = engine.parent_outcomes.snapshot().unwrap();
    engine.begin_bar_transaction(2).unwrap();
    run(&mut engine, 2, &[]);
    assert_eq!(engine.parent_fill_basis(1).unwrap().quantity, 6.0);
    engine.retry_bar_transaction().unwrap();
    assert_eq!(engine.parent_fill_basis(1).unwrap().quantity, 3.0);
    run(&mut engine, 2, &[replace(limit(2, SIDE_BUY, 2.0, 50.0), 1)]);
    assert_eq!(engine.parent_fill_basis(1).unwrap().quantity, 0.0);
    engine.abort_bar_transaction().unwrap();
    assert_eq!(engine.parent_outcomes.snapshot().unwrap(), before);
    let caller = CallerStateV1::new("fill-basis-v1".to_owned(), vec![]).unwrap();
    let checkpoint = engine.checkpoint_session(caller.clone()).unwrap();
    let mut restored = with_market(Arc::clone(&market), contract);
    restored.set_parent_fill_basis_capture(true).unwrap();
    cost_model(&mut restored);
    restored
        .restore_session(&checkpoint, "fill-basis-v1")
        .unwrap();
    assert_eq!(restored.parent_fill_basis(1), engine.parent_fill_basis(1));
    let mut disabled = with_market(market, contract);
    cost_model(&mut disabled);
    assert!(
        disabled
            .restore_session(&checkpoint, "fill-basis-v1")
            .is_err()
    );
    assert_eq!(disabled.equity, 10_000.0);
    assert!(disabled.positions.iter().all(|qty| *qty == 0.0));
    run(&mut engine, 2, &[]);
    run(&mut restored, 2, &[]);
    assert_eq!(restored.parent_fill_basis(1), engine.parent_fill_basis(1));
    assert!(restored.set_parent_fill_basis_capture(false).is_err());
    restored.reset();
    assert!(restored.parent_fill_basis(1).is_none());
    run(&mut restored, 0, &[]);
    run(&mut restored, 1, &[place(1, SIDE_BUY, 2.0)]);
    assert_eq!(restored.parent_fill_basis(1).unwrap().quantity, 2.0);
}
