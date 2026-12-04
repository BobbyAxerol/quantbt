//! Real FullSession matcher, lifecycle and transaction witnesses; no replay.

use super::super::*;
use super::*;
use crate::execution_model::CostModelV1;

type Command = ([i64; CODE_WIDTH], [f64; VALUE_WIDTH], i64);
type Outcome = (FullStepResult, StepBuffers);

fn market(bars: &[[f64; 4]]) -> Arc<FullMarketData> {
    Arc::new(
        FullMarketData::new(
            (1..=bars.len() as i64).map(|bar| bar * 10).collect(),
            bars.iter().map(|bar| bar[0]).collect(),
            bars.iter().map(|bar| bar[1]).collect(),
            bars.iter().map(|bar| bar[2]).collect(),
            bars.iter().map(|bar| bar[3]).collect(),
            vec![1.0; bars.len()],
            vec![0.001; bars.len()],
            vec![true; bars.len()],
            1,
        )
        .unwrap(),
    )
}

fn engine(data: Arc<FullMarketData>) -> FullSession {
    let mut owner = FullSession::new(
        data,
        vec![1.0],
        vec![5.0],
        vec![0.001],
        10_000.0,
        0.005,
        0.0,
        true,
    )
    .unwrap();
    owner
        .set_event_contract(CONTRACT_EVENT_LIFECYCLE_V3_NEXT_OPEN)
        .unwrap();
    owner
}

fn captured(bars: &[[f64; 4]], limit: usize) -> FullSession {
    let mut owner = engine(market(bars));
    owner.set_order_ambiguity_capture(limit).unwrap();
    owner
}

fn place(id: i64, kind: i64, qty: f64, price: f64, trigger: f64) -> Command {
    let mut code = [0; CODE_WIDTH];
    code[2] = SIDE_BUY;
    code[3] = kind;
    code[4] = TIF_GTC;
    code[6] = id;
    code[7..11].fill(-1);
    code[12] = id.max(0);
    (code, [qty, price, trigger], -1)
}

fn action(kind: i64, target: i64) -> Command {
    let mut command = place(-1, ORDER_MARKET, 1.0, 0.0, 0.0);
    command.0[0] = kind;
    command.0[7] = target;
    command
}

fn attempt(
    owner: &mut FullSession,
    bar: usize,
    commands: &[Command],
    mask: u8,
) -> (Result<FullStepResult, String>, StepBuffers) {
    let codes: Vec<_> = commands.iter().flat_map(|row| row.0).collect();
    let values: Vec<_> = commands.iter().flat_map(|row| row.1).collect();
    let expiry: Vec<_> = commands.iter().map(|row| row.2).collect();
    let mut buffers = StepBuffers::default();
    let result = owner.step_with_buffers(
        bar,
        &codes,
        &values,
        &expiry,
        commands.len(),
        mask,
        true,
        &mut buffers,
    );
    (result, buffers)
}

fn run(owner: &mut FullSession, bar: usize, commands: &[Command], mask: u8) -> Outcome {
    let (result, buffers) = attempt(owner, bar, commands, mask);
    let result = result.unwrap();
    owner.validate_lifecycle_indexes().unwrap();
    (result, buffers)
}

fn snapshot(owner: &FullSession) -> OrderAmbiguitySnapshotV1 {
    owner.order_ambiguity_snapshot().unwrap().unwrap()
}

fn assert_outcome(actual: &Outcome, expected: &Outcome) {
    let (a, ab) = actual;
    let (e, eb) = expected;
    assert_eq!(
        [
            a.equity,
            a.fee,
            a.turnover,
            a.funding,
            a.initial_margin,
            a.maintenance_margin
        ],
        [
            e.equity,
            e.fee,
            e.turnover,
            e.funding,
            e.initial_margin,
            e.maintenance_margin
        ]
    );
    assert_eq!(a.positions, e.positions);
    assert_eq!(a.liquidated, e.liquidated);
    assert_eq!(a.liquidation_bar, e.liquidation_bar);
    assert_eq!(a.liquidation_reason, e.liquidation_reason);
    assert_eq!(a.fills, e.fills);
    assert_eq!(a.events, e.events);
    assert_eq!(a.active_orders, e.active_orders);
    assert_eq!(
        [
            a.rejected_count,
            a.canceled_count,
            a.canceled_event_count,
            a.fill_count,
            a.event_count,
            a.replace_count
        ],
        [
            e.rejected_count,
            e.canceled_count,
            e.canceled_event_count,
            e.fill_count,
            e.event_count,
            e.replace_count
        ]
    );
    assert_eq!(ab.fills.order_id, eb.fills.order_id);
    assert_eq!(ab.fills.symbol, eb.fills.symbol);
    assert_eq!(ab.fills.side, eb.fills.side);
    assert_eq!(ab.fills.order_type, eb.fills.order_type);
    assert_eq!(ab.fills.qty, eb.fills.qty);
    assert_eq!(ab.fills.price, eb.fills.price);
    assert_eq!(ab.fills.fee, eb.fills.fee);
    assert_eq!(ab.fills.reason, eb.fills.reason);
    assert_eq!(ab.fills.ambiguity, eb.fills.ambiguity);
    assert_eq!(ab.events.kind, eb.events.kind);
    assert_eq!(ab.events.status, eb.events.status);
    assert_eq!(ab.events.order_id, eb.events.order_id);
    assert_eq!(ab.events.target_id, eb.events.target_id);
    assert_eq!(ab.events.symbol, eb.events.symbol);
    assert_eq!(ab.events.reject_code, eb.events.reject_code);
}

#[test]
fn disabled_count_only_has_no_archive_or_detail_vectors() {
    let mut owner = engine(market(&[[100.0, 110.0, 90.0, 100.0]; 3]));
    assert!(owner.order_ambiguity.is_none());
    assert_eq!(owner.order_ambiguity_snapshot().unwrap(), None);
    for bar in 0..3 {
        let output = run(
            &mut owner,
            bar,
            &[place(bar as i64, ORDER_MARKET, 1.0, 0.0, 0.0)],
            0,
        );
        assert_eq!(output.0.fill_count, 1);
        assert!(output.0.fills.is_empty());
        assert!(output.0.events.is_empty());
        assert!(output.0.active_orders.is_empty());
        assert_eq!(output.1.capacity_signature(), (0, 0, 0));
        assert!(owner.order_ambiguity.is_none());
        assert_eq!(owner.order_ambiguity_snapshot().unwrap(), None);
    }
}

#[test]
fn enable_requires_bounded_ready_pristine_owner() {
    let mut owner = engine(market(&[[100.0; 4]; 3]));
    assert!(owner.set_order_ambiguity_capture(0).is_err());
    assert!(
        owner
            .set_order_ambiguity_capture(ORDER_AMBIGUITY_RECORD_LIMIT_V1 + 1)
            .is_err()
    );
    assert!(owner.order_ambiguity.is_none());
    owner
        .set_order_ambiguity_capture(ORDER_AMBIGUITY_RECORD_LIMIT_V1)
        .unwrap();
    assert_eq!(
        owner.order_ambiguity.as_ref().unwrap().records.capacity(),
        0
    );
    owner.begin_bar_transaction(0).unwrap();
    assert!(owner.set_order_ambiguity_capture(2).is_err());
    assert!(owner.order_ambiguity_snapshot().is_err());
    owner.abort_bar_transaction().unwrap();
    run(&mut owner, 0, &[], 0);
    assert!(owner.set_order_ambiguity_capture(2).is_err());
    owner.reset();
    assert_eq!(snapshot(&owner).limit, ORDER_AMBIGUITY_RECORD_LIMIT_V1);
    owner.equity -= 1.0;
    assert!(owner.set_order_ambiguity_capture(2).is_err());
    owner.reset();
    owner.cancellation_handle().cancel();
    assert!(owner.set_order_ambiguity_capture(2).is_err());
    assert!(owner.order_ambiguity_snapshot().is_err());
}

#[test]
fn accepted_population_is_not_command_slots_and_keeps_exact_ids() {
    let exact = (1_i64 << 53) + 1;
    let mut owner = captured(&[[100.0, 110.0, 90.0, 100.0]; 3], 8);
    run(&mut owner, 0, &[], OUTPUT_ALL);
    let mut unknown = place(exact, ORDER_LIMIT, 1.0, 50.0, 0.0);
    unknown.0[12] = i64::MAX;
    let mut known_zero = place(2, ORDER_LIMIT, 1.0, 50.0, 0.0);
    known_zero.0[12] = -1;
    let output = run(
        &mut owner,
        1,
        &[
            place(1, ORDER_MARKET, 0.0, 0.0, 0.0),
            unknown,
            action(ACTION_CANCEL, exact),
            known_zero,
            place(3, ORDER_MARKET, 1e9, 0.0, 0.0),
        ],
        OUTPUT_ALL,
    );
    assert_eq!(output.0.rejected_count, 2);
    assert_eq!(output.0.fill_count, 0);
    let rows = snapshot(&owner).records;
    assert_eq!(rows.len(), 3);
    assert_eq!(
        rows.iter().map(|row| row.sequence).collect::<Vec<_>>(),
        vec![0, 1, 2]
    );
    assert_eq!((rows[0].command_index, rows[0].order_id), (i64::MAX, exact));
    assert!(!rows[0].evaluated);
    assert_eq!((rows[0].first_bar, rows[0].first_code), (None, 0));
    assert_eq!(rows[1].command_index, 0);
    assert!(rows[1].evaluated && rows[2].evaluated);
    assert_eq!((rows[1].first_bar, rows[1].first_code), (None, 0));
    assert_eq!(rows[2].order_id, 3);
}

#[test]
fn all_signed_external_ids_survive_capture_without_financial_validation() {
    let data = market(&[[100.0; 4]; 3]);
    let mut captured = engine(Arc::clone(&data));
    let mut plain = engine(data);
    captured.set_order_ambiguity_capture(4).unwrap();
    let ids = [i64::MIN, -2, -1, i64::MAX];
    let commands: Vec<_> = ids
        .iter()
        .map(|&id| place(id, ORDER_MARKET, 1.0, 0.0, 0.0))
        .collect();
    let actual = run(&mut captured, 0, &commands, OUTPUT_ALL);
    let expected = run(&mut plain, 0, &commands, OUTPUT_ALL);
    assert_outcome(&actual, &expected);
    assert_eq!(actual.1.fills.order_id, ids.to_vec());
    let records = snapshot(&captured).records;
    assert_eq!(
        records.iter().map(|row| row.order_id).collect::<Vec<_>>(),
        ids.to_vec()
    );
    assert!(records.iter().all(|row| row.evaluated));
}

#[test]
fn v3_long_and_short_no_fill_ambiguity_survives_later_unambiguous_fill() {
    for side in [SIDE_BUY, SIDE_SELL] {
        let mut owner = captured(&[[100.0, 110.0, 90.0, 100.0]; 4], 4);
        run(&mut owner, 0, &[], OUTPUT_ALL);
        let mut stop = place(10, ORDER_STOP_LIMIT, 1.0, 104.0, 105.0);
        stop.0[2] = side;
        if side == SIDE_SELL {
            stop.1[1] = 96.0;
            stop.1[2] = 95.0;
        }
        assert_eq!(run(&mut owner, 1, &[stop], OUTPUT_ALL).0.fill_count, 0);
        let first = snapshot(&owner).records[0];
        assert!(first.evaluated);
        assert_eq!(
            (first.first_bar, first.first_code),
            (Some(1), FILL_AMBIGUITY_STOP_LIMIT_PATH_UNKNOWN)
        );
        let fill = run(&mut owner, 2, &[], OUTPUT_ALL);
        assert_eq!(fill.1.fills.order_id, vec![10]);
        assert_eq!(fill.1.fills.ambiguity, vec![0]);
        assert_eq!(fill.1.fills.price, vec![100.0]);
        assert_eq!(owner.orders_len(), 0);
        assert_eq!(snapshot(&owner).records[0], first);
        run(&mut owner, 3, &[], 0);
        assert!(snapshot(&owner).complete);
    }
}

#[test]
fn first_nonzero_latches_after_prior_known_zero_and_never_overwrites() {
    let mut owner = captured(
        &[
            [100.0; 4],
            [100.0, 102.0, 98.0, 100.0],
            [100.0, 110.0, 90.0, 100.0],
            [100.0; 4],
        ],
        2,
    );
    run(&mut owner, 0, &[], 0);
    run(
        &mut owner,
        1,
        &[place(1, ORDER_STOP_LIMIT, 1.0, 104.0, 105.0)],
        0,
    );
    let zero = snapshot(&owner).records[0];
    assert!(zero.evaluated);
    assert_eq!((zero.first_bar, zero.first_code), (None, 0));
    run(&mut owner, 2, &[], 0);
    let nonzero = snapshot(&owner).records[0];
    assert_eq!(
        (nonzero.first_bar, nonzero.first_code),
        (Some(2), FILL_AMBIGUITY_STOP_LIMIT_PATH_UNKNOWN)
    );
    run(&mut owner, 3, &[], 0);
    assert_eq!(snapshot(&owner).records[0], nonzero);
}

#[test]
fn partial_fill_and_exhausted_liquidity_both_observe_real_decisions() {
    let mut owner = captured(&[[100.0, 110.0, 90.0, 100.0]; 4], 4);
    owner
        .set_event_contract(CONTRACT_EVENT_LIFECYCLE_V2_NEXT_BAR_CLOSE)
        .unwrap();
    owner
        .set_execution_model(ExecutionModelPlanV1::Cost(
            CostModelV1::new(0.0, 0.0, 0.0, 0.0, Some(0.5)).unwrap(),
        ))
        .unwrap();
    run(&mut owner, 0, &[], OUTPUT_ALL);
    let partial = run(
        &mut owner,
        1,
        &[
            place(1, ORDER_STOP_LIMIT, 2.0, 104.0, 105.0),
            place(2, ORDER_STOP_LIMIT, 2.0, 104.0, 105.0),
        ],
        OUTPUT_ALL,
    );
    assert_eq!(partial.1.fills.order_id, vec![1]);
    assert_eq!(partial.1.fills.qty, vec![0.5]);
    assert_eq!(
        partial.1.fills.ambiguity,
        vec![FILL_AMBIGUITY_UNORDERED_OHLC_RANGE]
    );
    let rows = snapshot(&owner).records;
    assert_eq!(rows.len(), 2);
    assert!(rows.iter().all(|row| row.evaluated
        && row.first_bar == Some(1)
        && row.first_code == FILL_AMBIGUITY_UNORDERED_OHLC_RANGE));
    let next = run(&mut owner, 2, &[action(ACTION_CANCEL, 1)], OUTPUT_ALL);
    assert_eq!(next.1.fills.order_id, vec![2]);
    assert_eq!(next.1.fills.qty, vec![0.5]);
    assert_eq!(snapshot(&owner).records, rows);
}

#[test]
fn amend_preserves_instance_replace_creates_and_arena_reuse_keeps_history() {
    let mut owner = captured(&[[100.0; 4]; 5], 8);
    run(&mut owner, 0, &[], OUTPUT_ALL);
    run(
        &mut owner,
        1,
        &[place(1, ORDER_LIMIT, 1.0, 50.0, 0.0)],
        OUTPUT_ALL,
    );
    let handle = owner.find_pending(1).unwrap();
    let capacity = owner.orders_capacity();
    let first = snapshot(&owner).records[0];
    let mut amend = action(ACTION_AMEND, 1);
    amend.1 = [2.0, 55.0, 0.0];
    run(&mut owner, 2, &[amend], OUTPUT_ALL);
    assert_eq!(snapshot(&owner).records, vec![first]);
    let mut replace = place(2, ORDER_LIMIT, 3.0, 60.0, 0.0);
    replace.0[0] = ACTION_REPLACE;
    replace.0[7] = 1;
    replace.0[12] = 99;
    let output = run(
        &mut owner,
        3,
        &[
            replace,
            action(ACTION_CANCEL, 1),
            place(1, ORDER_LIMIT, 1.0, 50.0, 0.0),
        ],
        OUTPUT_ALL,
    );
    assert_eq!(output.0.replace_count, 1);
    assert!(owner.find_pending(1).unwrap() != handle);
    let rows = snapshot(&owner).records;
    assert_eq!(rows.len(), 3);
    assert_eq!(rows[0], first);
    assert_eq!(
        (rows[1].sequence, rows[1].command_index, rows[1].order_id),
        (1, 99, 2)
    );
    assert!(!rows[1].evaluated);
    assert_eq!(
        (rows[2].sequence, rows[2].order_id, rows[2].evaluated),
        (2, 1, true)
    );
    assert_eq!(owner.orders_capacity(), capacity);
}

#[test]
fn waiting_child_expiry_and_cancel_keep_unknown_distinct_from_zero() {
    let mut owner = captured(&[[100.0; 4]; 4], 4);
    run(&mut owner, 0, &[], OUTPUT_ALL);
    let parent = place(1, ORDER_LIMIT, 1.0, 50.0, 0.0);
    let mut child = place(2, ORDER_STOP_MARKET, 1.0, 0.0, 110.0);
    child.0[8] = 1;
    child.0[11] = ACTIVATION_ON_PARENT_FIRST_FILL;
    child.0[4] = TIF_GTD;
    child.2 = 2;
    run(&mut owner, 1, &[parent, child], OUTPUT_ALL);
    let rows = snapshot(&owner).records;
    assert!(rows[0].evaluated);
    assert!(!rows[1].evaluated);
    let expired = run(&mut owner, 2, &[], OUTPUT_ALL);
    assert!(expired.1.events.kind.contains(&EVENT_EXPIRE));
    run(&mut owner, 3, &[action(ACTION_CANCEL, 1)], OUTPUT_ALL);
    assert_eq!(owner.orders_len(), 0);
    assert_eq!(snapshot(&owner).records, rows);
}

#[test]
fn capacity_failure_is_explicit_before_insert_and_abort_truncates_new_rows() {
    let mut owner = captured(&[[100.0; 4]; 4], 2);
    run(&mut owner, 0, &[], OUTPUT_ALL);
    run(
        &mut owner,
        1,
        &[place(1, ORDER_LIMIT, 1.0, 50.0, 0.0)],
        OUTPUT_ALL,
    );
    let before = snapshot(&owner);
    owner.begin_bar_transaction(2).unwrap();
    let (failed, buffers) = attempt(
        &mut owner,
        2,
        &[
            place(2, ORDER_LIMIT, 1.0, 50.0, 0.0),
            place(3, ORDER_LIMIT, 1.0, 50.0, 0.0),
        ],
        OUTPUT_ALL,
    );
    assert!(failed.err().unwrap().contains("capacity exhausted"));
    assert_eq!(buffers.events.kind, vec![EVENT_PLACE]);
    assert_eq!(owner.next_order_sequence, 2);
    assert_eq!(owner.orders_len(), 2);
    assert!(owner.find_pending(3).is_none());
    assert!(owner.order_ambiguity_snapshot().is_err());
    owner.abort_bar_transaction().unwrap();
    assert_eq!(
        owner.order_ambiguity.as_ref().unwrap().records,
        before.records
    );
    assert_eq!(owner.orders_len(), 1);
    assert_eq!(owner.next_order_sequence, 1);
    assert_eq!(owner.next_bar(), 2);
    // Runtime failure still requires reset under the existing engine contract.
    assert!(owner.order_ambiguity_snapshot().is_err());
    owner.reset();
    assert_eq!(snapshot(&owner).limit, 2);
    assert!(snapshot(&owner).records.is_empty());
}

#[test]
fn full_archive_replacement_fails_before_retiring_existing_owner() {
    let mut owner = captured(&[[100.0; 4]; 3], 1);
    run(&mut owner, 0, &[], OUTPUT_ALL);
    run(
        &mut owner,
        1,
        &[place(1, ORDER_LIMIT, 1.0, 50.0, 0.0)],
        OUTPUT_ALL,
    );
    let handle = owner.find_pending(1).unwrap();
    let mut replacement = place(2, ORDER_LIMIT, 1.0, 50.0, 0.0);
    replacement.0[0] = ACTION_REPLACE;
    replacement.0[7] = 1;
    let (failed, buffers) = attempt(&mut owner, 2, &[replacement], OUTPUT_ALL);
    assert!(failed.err().unwrap().contains("capacity exhausted"));
    assert!(buffers.events.kind.is_empty());
    assert!(owner.find_pending(1) == Some(handle));
    assert!(owner.find_pending(2).is_none());
    assert_eq!(owner.next_order_sequence, 1);
    assert_eq!(owner.order_ambiguity.as_ref().unwrap().records.len(), 1);
}

#[test]
fn retry_abort_and_commit_journal_only_changed_old_rows_and_truncate_appends() {
    let bars = [
        [100.0; 4],
        [100.0, 102.0, 98.0, 100.0],
        [100.0, 110.0, 90.0, 100.0],
        [100.0; 4],
    ];
    let mut owner = captured(&bars, 8);
    let mut clean = captured(&bars, 8);
    for engine in [&mut owner, &mut clean] {
        run(engine, 0, &[], OUTPUT_ALL);
        run(
            engine,
            1,
            &[place(1, ORDER_STOP_LIMIT, 1.0, 104.0, 105.0)],
            OUTPUT_ALL,
        );
    }
    let before = snapshot(&owner);
    let rows_ptr = owner.order_ambiguity.as_ref().unwrap().records.as_ptr();
    owner.begin_bar_transaction(2).unwrap();
    let archive = owner.order_ambiguity.as_ref().unwrap();
    assert_eq!(archive.records.as_ptr(), rows_ptr);
    assert_eq!(archive.undo.capacity(), 0);
    let commands = [place(2, ORDER_LIMIT, 1.0, 50.0, 0.0)];
    for _ in 0..2 {
        run(&mut owner, 2, &commands, OUTPUT_ALL);
        assert!(owner.order_ambiguity_snapshot().is_err());
        assert_eq!(owner.order_ambiguity.as_ref().unwrap().undo.len(), 1);
        owner.retry_bar_transaction().unwrap();
        let archive = owner.order_ambiguity.as_ref().unwrap();
        assert_eq!(archive.records, before.records);
        assert!(archive.undo.is_empty());
        assert_eq!(owner.next_order_sequence, 1);
    }
    run(&mut owner, 2, &commands, OUTPUT_ALL);
    owner.abort_bar_transaction().unwrap();
    assert_eq!(snapshot(&owner), before);
    owner.begin_bar_transaction(2).unwrap();
    let chosen = run(&mut owner, 2, &commands, OUTPUT_ALL);
    let expected = run(&mut clean, 2, &commands, OUTPUT_ALL);
    assert_outcome(&chosen, &expected);
    owner.commit_bar_transaction().unwrap();
    assert_eq!(snapshot(&owner), snapshot(&clean));
    assert!(owner.order_ambiguity.as_ref().unwrap().undo.is_empty());
    assert_eq!(
        owner.order_ambiguity.as_ref().unwrap().transaction_start,
        None
    );
}

#[test]
fn explicit_checkpoint_requires_same_capture_limit_and_copies_independent_history() {
    let data = market(&[[100.0, 110.0, 90.0, 100.0]; 4]);
    let mut source = engine(Arc::clone(&data));
    source.set_order_ambiguity_capture(4).unwrap();
    run(&mut source, 0, &[], OUTPUT_ALL);
    run(
        &mut source,
        1,
        &[place(1, ORDER_STOP_LIMIT, 1.0, 104.0, 105.0)],
        OUTPUT_ALL,
    );
    let before = snapshot(&source);
    let caller = CallerStateV1::new("ambiguity-test-v1".to_owned(), vec![1, 2, 3]).unwrap();
    let checkpoint = source.checkpoint_session(caller.clone()).unwrap();
    for limit in [None, Some(3), Some(5)] {
        let mut incompatible = engine(Arc::clone(&data));
        if let Some(limit) = limit {
            incompatible.set_order_ambiguity_capture(limit).unwrap();
        }
        assert!(
            incompatible
                .restore_session(&checkpoint, caller.schema())
                .is_err()
        );
        assert_eq!(incompatible.next_bar(), 0);
        assert_eq!(incompatible.orders_len(), 0);
    }
    let mut first = engine(Arc::clone(&data));
    let mut second = engine(Arc::clone(&data));
    for target in [&mut first, &mut second] {
        target.set_order_ambiguity_capture(4).unwrap();
        assert!(target.restore_session(&checkpoint, "wrong-codec").is_err());
        assert_eq!(
            target
                .restore_session(&checkpoint, caller.schema())
                .unwrap(),
            caller
        );
        assert_eq!(snapshot(target), before);
    }
    run(&mut source, 2, &[], OUTPUT_ALL);
    run(
        &mut first,
        2,
        &[place(2, ORDER_LIMIT, 1.0, 50.0, 0.0)],
        OUTPUT_ALL,
    );
    assert_eq!(snapshot(&second), before);
    assert_eq!(snapshot(&source).records.len(), 1);
    assert_eq!(snapshot(&first).records.len(), 2);
    assert!(first.restore_session(&checkpoint, caller.schema()).is_err());
    source.reset();
    assert_eq!(snapshot(&source).limit, 4);
    assert!(snapshot(&source).records.is_empty());
    source
        .restore_session(&checkpoint, caller.schema())
        .unwrap();
    assert_eq!(snapshot(&source), before);
    assert_eq!(snapshot(&second), before);
}

#[test]
fn reset_discards_tentative_rows_and_undo_but_retains_capture_configuration() {
    let mut owner = captured(&[[100.0, 110.0, 90.0, 100.0]; 3], 7);
    run(&mut owner, 0, &[], 0);
    owner.begin_bar_transaction(1).unwrap();
    run(
        &mut owner,
        1,
        &[place(1, ORDER_STOP_LIMIT, 1.0, 104.0, 105.0)],
        0,
    );
    owner.reset();
    let reset = snapshot(&owner);
    assert_eq!(reset.limit, 7);
    assert_eq!(reset.executed_end_bar, 0);
    assert!(!reset.complete);
    assert!(reset.records.is_empty());
    assert_eq!(owner.active_bar_transaction(), None);
    assert!(owner.order_ambiguity.as_ref().unwrap().undo.is_empty());
    run(&mut owner, 0, &[place(2, ORDER_MARKET, 1.0, 0.0, 0.0)], 0);
    assert_eq!(snapshot(&owner).records[0].sequence, 0);
    assert_eq!(snapshot(&owner).records[0].order_id, 2);
}

#[test]
fn snapshots_are_detached_read_only_and_reject_uncommitted_or_failed_owners() {
    let mut owner = captured(&[[100.0; 4]; 4], 4);
    run(
        &mut owner,
        0,
        &[place(1, ORDER_MARKET, 1.0, 0.0, 0.0)],
        OUTPUT_ALL,
    );
    let status = owner.runtime_status();
    let original = snapshot(&owner);
    let mut detached = snapshot(&owner);
    detached.records[0].order_id = 999;
    detached.records.clear();
    assert_eq!(snapshot(&owner), original);
    assert_eq!(owner.runtime_status(), status);
    owner.begin_bar_transaction(1).unwrap();
    assert!(owner.order_ambiguity_snapshot().is_err());
    run(&mut owner, 1, &[], OUTPUT_ALL);
    assert!(owner.order_ambiguity_snapshot().is_err());
    owner.abort_bar_transaction().unwrap();
    assert_eq!(snapshot(&owner), original);
    owner.mark_output_incomplete("required sink failed".to_owned());
    assert!(owner.order_ambiguity_snapshot().is_err());
    owner.reset();
    assert!(owner.begin_fresh_at(2).is_err());
    assert_eq!(snapshot(&owner).executed_end_bar, 0);
    assert_eq!(owner.next_bar(), 0);
}

#[test]
fn window_provenance_stays_absolute_but_record_and_commit_bars_stay_local() {
    let data = market(&[[100.0, 110.0, 90.0, 100.0]; 6]);
    let mut owner = FullSession::new_window(
        data,
        2,
        5,
        vec![1.0],
        vec![5.0],
        vec![0.0],
        10_000.0,
        0.005,
        0.0,
        false,
    )
    .unwrap();
    owner
        .set_event_contract(CONTRACT_EVENT_LIFECYCLE_V3_NEXT_OPEN)
        .unwrap();
    owner.set_order_ambiguity_capture(2).unwrap();
    run(&mut owner, 0, &[], 0);
    run(
        &mut owner,
        1,
        &[place(1, ORDER_STOP_LIMIT, 1.0, 104.0, 105.0)],
        0,
    );
    let prefix = snapshot(&owner);
    assert_eq!((prefix.source_start_bar, prefix.source_end_bar), (2, 5));
    assert_eq!(prefix.executed_end_bar, 2);
    assert!(!prefix.complete);
    assert_eq!(prefix.records[0].first_bar, Some(1));
    run(&mut owner, 2, &[], 0);
    let complete = snapshot(&owner);
    assert!(complete.complete);
    assert_eq!(complete.executed_end_bar, 3);
    assert_eq!(complete.records[0].first_bar, Some(1));
}

#[test]
fn prefix_liquidation_does_not_certify_the_declared_source_horizon() {
    let data = market(&[
        [100.0; 4],
        [100.0; 4],
        [100.0, 110.0, 90.0, 100.0],
        [100.0; 4],
    ]);
    let mut owner = FullSession::new(
        data,
        vec![1.0],
        vec![100.0],
        vec![0.0],
        100.0,
        0.005,
        0.0,
        false,
    )
    .unwrap();
    owner
        .set_event_contract(CONTRACT_EVENT_LIFECYCLE_V3_NEXT_OPEN)
        .unwrap();
    owner.set_order_ambiguity_capture(2).unwrap();
    run(&mut owner, 0, &[], 0);
    run(&mut owner, 1, &[place(1, ORDER_MARKET, 50.0, 0.0, 0.0)], 0);
    assert!(run(&mut owner, 2, &[], 0).0.liquidated);
    let prefix = snapshot(&owner);
    assert_eq!(prefix.executed_end_bar, 3);
    assert!(!prefix.complete);
    run(&mut owner, 3, &[], 0);
    assert!(snapshot(&owner).complete);
    assert_eq!(snapshot(&owner).records, prefix.records);
}

#[test]
fn v4_observes_the_actual_chronological_matcher_without_changing_journals() {
    for path in [ModeledPathV1::OHLC, ModeledPathV1::OLHC] {
        for mask in [0, OUTPUT_ALL] {
            let data = market(&[[100.0, 110.0, 90.0, 100.0]; 3]);
            let mut owner = engine(Arc::clone(&data));
            let mut plain = engine(data);
            for target in [&mut owner, &mut plain] {
                target
                    .set_chronological_ohlc(
                        ChronologicalOHLCV1::new(vec![0, 10, 20], path),
                        vec![0.0],
                    )
                    .unwrap();
                target.set_chronological_order_views(true).unwrap();
                target.set_chronological_order_journal(true).unwrap();
            }
            owner.set_order_ambiguity_capture(4).unwrap();
            let a = run(&mut owner, 0, &[], mask);
            let e = run(&mut plain, 0, &[], mask);
            assert_outcome(&a, &e);
            let mut stop = place(1, ORDER_STOP_LIMIT, 1.0, 104.0, 105.0);
            stop.0[12] = -1;
            let commands = [
                stop,
                place(2, ORDER_LIMIT, 1.0, 50.0, 0.0),
                place(3, ORDER_LIMIT, 1.0, 50.0, 0.0),
                action(ACTION_CANCEL, 3),
            ];
            let a = run(&mut owner, 1, &commands, mask);
            let e = run(&mut plain, 1, &commands, mask);
            assert_outcome(&a, &e);
            assert_eq!(a.0.fill_count, 1);
            let rows = snapshot(&owner).records;
            assert_eq!(rows[0].command_index, -1);
            assert!(rows[0].evaluated && rows[1].evaluated);
            assert!(!rows[2].evaluated);
            assert!(
                rows.iter()
                    .all(|row| row.first_bar.is_none() && row.first_code == 0)
            );
            let journal = |session: &FullSession| {
                session
                    .chronological_order_journal()
                    .unwrap()
                    .iter()
                    .map(|row| {
                        (
                            row.event_offset,
                            row.fill_offset,
                            row.event_kind,
                            row.status,
                        )
                    })
                    .collect::<Vec<_>>()
            };
            assert_eq!(journal(&owner), journal(&plain));
            assert_eq!(
                owner.chronological_command_dispositions().unwrap().len(),
                commands.len()
            );
            let a = run(&mut owner, 2, &[action(ACTION_CANCEL, 2)], mask);
            let e = run(&mut plain, 2, &[action(ACTION_CANCEL, 2)], mask);
            assert_outcome(&a, &e);
            assert_eq!(snapshot(&owner).records, rows);
            assert!(snapshot(&owner).complete);
        }
    }
}

#[test]
fn enabled_v2_v3_capture_preserves_financial_lifecycle_and_legacy_rows() {
    for contract in [
        CONTRACT_EVENT_LIFECYCLE_V2_NEXT_BAR_CLOSE,
        CONTRACT_EVENT_LIFECYCLE_V3_NEXT_OPEN,
    ] {
        for mask in [0, OUTPUT_ALL] {
            let data = market(&[[100.0, 110.0, 90.0, 100.0]; 4]);
            let mut owner = engine(Arc::clone(&data));
            let mut plain = engine(data);
            for target in [&mut owner, &mut plain] {
                target.set_event_contract(contract).unwrap();
            }
            owner.set_order_ambiguity_capture(8).unwrap();
            let mut amend = action(ACTION_AMEND, 1);
            amend.1 = [2.0, 55.0, 0.0];
            let mut replace = place(3, ORDER_LIMIT, 1.0, 60.0, 0.0);
            replace.0[0] = ACTION_REPLACE;
            replace.0[7] = 1;
            let tape = [
                vec![],
                vec![
                    place(1, ORDER_LIMIT, 1.0, 50.0, 0.0),
                    place(2, ORDER_STOP_LIMIT, 1.0, 104.0, 105.0),
                ],
                vec![amend],
                vec![
                    replace,
                    action(ACTION_CANCEL, 1),
                    place(4, ORDER_MARKET, 1.0, 0.0, 0.0),
                ],
            ];
            for (bar, commands) in tape.iter().enumerate() {
                let a = run(&mut owner, bar, commands, mask);
                let e = run(&mut plain, bar, commands, mask);
                assert_outcome(&a, &e);
                assert_eq!(owner.equity, plain.equity);
                assert_eq!(owner.positions, plain.positions);
                assert_eq!(
                    owner.terminal_active_order_rows(),
                    plain.terminal_active_order_rows()
                );
                assert_eq!(owner.next_order_sequence, plain.next_order_sequence);
                assert_eq!(owner.engine_scan_counters(), plain.engine_scan_counters());
            }
            assert!(plain.order_ambiguity.is_none());
            assert!(snapshot(&owner).complete);
        }
    }
}

#[test]
fn explicit_capture_is_supported_by_the_typed_static_executor() {
    let mut owner = captured(&[[100.0; 4]; 3], 2);
    let tape = CommandTapeV5::new(vec![0; 4], vec![]).unwrap();
    owner.run_typed_audit_v1(&tape).unwrap();
    let history = snapshot(&owner);
    assert!(history.complete);
    assert_eq!(history.executed_end_bar, 3);
    assert_eq!(history.limit, 2);
    assert!(history.records.is_empty());
}

#[test]
fn populated_typed_static_capture_preserves_all_retention_profiles() {
    use quantbt_domain::enums::{ActivationPolicy, CommandAction, OrderType, Side, TimeInForce};

    let data = market(&[
        [100.0; 4],
        [100.0, 110.0, 95.0, 105.0],
        [102.0, 104.0, 101.0, 102.0],
        [102.0, 104.0, 101.0, 102.0],
        [102.0, 104.0, 101.0, 102.0],
    ]);
    let command = |id, index, kind, limit, trigger| OrderCommandV5 {
        action: CommandAction::Place,
        symbol: Some(SymbolId(0)),
        side: Some(Side::Buy),
        order_type: Some(kind),
        tif: Some(TimeInForce::Gtc),
        reduce_only: false,
        external_id: ExternalOrderId(id),
        target_id: ExternalOrderId(-1),
        parent_id: ExternalOrderId(-1),
        group_id: -1,
        oco_id: -1,
        activation: Some(ActivationPolicy::Immediate),
        command_index: index,
        qty: 1.0,
        limit_price: limit,
        stop_price: trigger,
        expire_bar: None,
    };
    let tape = CommandTapeV5::new(
        vec![0, 0, 2, 2, 2, 2],
        vec![
            command(70, 7, OrderType::StopLimit, 103.0, 105.0),
            command(90, 9, OrderType::Limit, 50.0, 0.0),
        ],
    )
    .unwrap();
    for profile in [
        StaticOutputProfile::Score,
        StaticOutputProfile::Compact,
        StaticOutputProfile::Audit,
    ] {
        let mut owner = engine(Arc::clone(&data));
        let mut plain = engine(Arc::clone(&data));
        owner.set_order_ambiguity_capture(2).unwrap();
        let actual = owner
            .run_typed_output_v1(&tape, profile)
            .unwrap()
            .into_legacy_static();
        let expected = plain
            .run_typed_output_v1(&tape, profile)
            .unwrap()
            .into_legacy_static();
        macro_rules! unchanged {
            ($($field:ident),+ $(,)?) => { $(assert_eq!(actual.$field, expected.$field, stringify!($field));)+ };
        }
        unchanged!(
            equity,
            positions,
            fees,
            turnover,
            funding,
            initial_margin,
            maintenance_margin,
            fill_bar,
            fill_order_id,
            fill_symbol,
            fill_side,
            fill_qty,
            fill_price,
            fill_fee,
            fill_reason,
            fill_ambiguity,
            event_bar,
            event_kind,
            event_status,
            event_order_id,
            event_target_id,
            event_symbol,
            event_reject_code,
            final_equity,
            final_positions,
            total_fee,
            total_turnover,
            total_funding,
            fill_count,
            event_count,
            rejected_count,
            canceled_count,
            max_initial_margin,
            max_maintenance_margin,
            liquidated,
            liquidation_bar,
            liquidation_reason
        );
        let history = snapshot(&owner);
        assert!(history.complete);
        assert_eq!(history.executed_end_bar, 5);
        assert_eq!(history.records.len(), 2);
        assert_eq!(
            (
                history.records[0].sequence,
                history.records[0].command_index,
                history.records[0].order_id
            ),
            (0, 7, 70)
        );
        assert_eq!(
            (history.records[0].first_bar, history.records[0].first_code),
            (Some(1), FILL_AMBIGUITY_STOP_LIMIT_PATH_UNKNOWN)
        );
        assert_eq!(
            (
                history.records[1].sequence,
                history.records[1].command_index,
                history.records[1].order_id
            ),
            (1, 9, 90)
        );
        assert!(history.records[1].evaluated);
        assert_eq!(
            (history.records[1].first_bar, history.records[1].first_code),
            (None, 0)
        );
        assert_eq!(actual.fill_count, 1);
        if profile == StaticOutputProfile::Audit {
            assert_eq!(actual.fill_bar, vec![2]);
            assert_eq!(actual.fill_ambiguity, vec![0]);
            assert_eq!(actual.fill_price, vec![102.0]);
        }
        assert!(plain.order_ambiguity.is_none());
    }
}

#[test]
fn invalid_matcher_code_cannot_consume_the_first_observation() {
    let mut archive = OrderAmbiguityArchiveV1::new(1, 0, 1);
    archive.register(0, 0, i64::MIN);
    let before = archive.records[0];
    for invalid in [-1, 3, i64::MAX] {
        assert!(archive.observe(0, 0, invalid).is_err());
        assert_eq!(archive.records[0], before);
    }
    archive
        .observe(0, 0, FILL_AMBIGUITY_STOP_LIMIT_PATH_UNKNOWN)
        .unwrap();
    assert!(archive.records[0].evaluated);
    assert_eq!(
        archive.records[0].first_code,
        FILL_AMBIGUITY_STOP_LIMIT_PATH_UNKNOWN
    );
}

#[test]
fn captured_fresh_seek_cannot_certify_unexecuted_prefix_after_later_steps() {
    let mut owner = captured(&[[100.0; 4]; 4], 2);
    let before = snapshot(&owner);
    match owner.begin_fresh_at(2) {
        Ok(()) => {
            run(&mut owner, 2, &[], 0);
            run(&mut owner, 3, &[], 0);
            let escaped = snapshot(&owner);
            assert!(
                !escaped.complete,
                "unexecuted source prefix falsely certified: {escaped:?}"
            );
            panic!("capture-enabled nonzero fresh seek must reject before mutation");
        }
        Err(error) => assert_eq!(
            error,
            "native order ambiguity capture forbids skipping source bars"
        ),
    }
    assert_eq!(snapshot(&owner), before);
    assert_eq!(owner.next_bar(), 0);
    owner.begin_fresh_at(0).unwrap();
    for bar in 0..4 {
        run(&mut owner, bar, &[], 0);
    }
    assert!(snapshot(&owner).complete);
    owner.reset();
    assert!(owner.begin_fresh_at(2).is_err());
    assert_eq!(owner.next_bar(), 0);
    let mut disabled = engine(market(&[[100.0; 4]; 4]));
    disabled.begin_fresh_at(2).unwrap();
    run(&mut disabled, 2, &[], 0);
    run(&mut disabled, 3, &[], 0);
    assert_eq!(disabled.next_bar(), 4);
    assert_eq!(disabled.order_ambiguity_snapshot().unwrap(), None);
}

#[test]
fn declared_window_configuration_and_guards_never_mutate_account_or_seek() {
    let mut owner = engine(market(&[[100.0; 4]; 6]));
    for (limit, start, end) in [(0, 2, 4), (65_537, 2, 4), (4, 2, 2), (4, 4, 2), (4, 2, 7)] {
        assert!(
            owner
                .set_order_ambiguity_capture_window(limit, start, end)
                .is_err()
        );
        assert!(owner.order_ambiguity.is_none());
    }
    owner.set_order_ambiguity_capture_window(4, 2, 4).unwrap();
    let before = snapshot(&owner);
    assert_eq!(
        (
            before.source_start_bar,
            before.source_end_bar,
            before.executed_end_bar
        ),
        (2, 4, 0)
    );
    assert_eq!(owner.next_bar(), 0);
    assert_eq!(owner.equity, owner.initial_capital);
    assert!(owner.positions.iter().all(|value| *value == 0.0));
    assert_eq!(owner.next_order_sequence, 0);
    assert!(
        attempt(&mut owner, 0, &[place(1, ORDER_MARKET, 1.0, 0.0, 0.0)], 0)
            .0
            .is_err()
    );
    assert!(owner.begin_fresh_at(1).is_err());
    assert!(owner.begin_fresh_at(3).is_err());
    assert_eq!(snapshot(&owner), before);
    owner.begin_fresh_at(2).unwrap();
    assert!(owner.order_ambiguity_snapshot().is_err());
    run(
        &mut owner,
        2,
        &[place(i64::MIN, ORDER_STOP_LIMIT, 1.0, 104.0, 105.0)],
        0,
    );
    let partial = snapshot(&owner);
    assert_eq!(partial.executed_end_bar, 1);
    assert!(!partial.complete);
    assert_eq!(partial.records[0].sequence, 0);
    run(&mut owner, 3, &[], 0);
    let complete = snapshot(&owner);
    assert_eq!(complete.executed_end_bar, 2);
    assert!(complete.complete);
    let money = (
        owner.equity,
        owner.positions.clone(),
        owner.next_order_sequence,
    );
    assert!(
        attempt(
            &mut owner,
            4,
            &[place(2, ORDER_MARKET, 1.0, 0.0, 0.0)],
            OUTPUT_ALL
        )
        .0
        .is_err()
    );
    assert_eq!(snapshot(&owner), complete);
    assert_eq!(
        (
            owner.equity,
            owner.positions.clone(),
            owner.next_order_sequence
        ),
        money
    );
    assert!(owner.clear_order_ambiguity_capture().is_err());
    assert!(owner.set_order_ambiguity_capture_window(4, 2, 5).is_err());
}

#[test]
fn declared_window_offsets_observations_and_default_financial_parity() {
    let data = market(&[[100.0, 110.0, 90.0, 100.0]; 8]);
    let mut owner = FullSession::new_window(
        Arc::clone(&data),
        2,
        7,
        vec![1.0],
        vec![5.0],
        vec![0.001],
        10_000.0,
        0.005,
        0.0,
        true,
    )
    .unwrap();
    owner
        .set_event_contract(CONTRACT_EVENT_LIFECYCLE_V3_NEXT_OPEN)
        .unwrap();
    let mut plain = FullSession::new_window(
        data,
        2,
        7,
        vec![1.0],
        vec![5.0],
        vec![0.001],
        10_000.0,
        0.005,
        0.0,
        true,
    )
    .unwrap();
    plain
        .set_event_contract(CONTRACT_EVENT_LIFECYCLE_V3_NEXT_OPEN)
        .unwrap();
    owner.set_order_ambiguity_capture_window(8, 1, 4).unwrap();
    owner.begin_fresh_at(1).unwrap();
    plain.begin_fresh_at(1).unwrap();
    let commands = [place(i64::MAX, ORDER_STOP_LIMIT, 1.0, 104.0, 105.0)];
    let actual = run(&mut owner, 1, &commands, OUTPUT_ALL);
    let expected = run(&mut plain, 1, &commands, OUTPUT_ALL);
    assert_outcome(&actual, &expected);
    let partial = snapshot(&owner);
    assert_eq!((partial.source_start_bar, partial.source_end_bar), (3, 6));
    assert_eq!(partial.executed_end_bar, 1);
    assert_eq!(partial.records[0].first_bar, Some(0));
    assert_eq!(
        partial.records[0].first_code,
        FILL_AMBIGUITY_STOP_LIMIT_PATH_UNKNOWN
    );
    for bar in 2..4 {
        assert_outcome(&run(&mut owner, bar, &[], 0), &run(&mut plain, bar, &[], 0));
    }
    let complete = snapshot(&owner);
    assert!(complete.complete);
    assert_eq!(complete.executed_end_bar, 3);
    assert_eq!(complete.records[0].first_bar, Some(0));
    assert!(plain.order_ambiguity.is_none());
}

#[test]
fn declared_window_transactions_checkpoint_and_reset_preserve_only_declared_support() {
    let data = market(&[[100.0, 110.0, 90.0, 100.0]; 6]);
    let mut owner = engine(Arc::clone(&data));
    owner.set_order_ambiguity_capture_window(4, 2, 5).unwrap();
    owner.begin_fresh_at(2).unwrap();
    run(&mut owner, 2, &[], 0);
    let before = snapshot(&owner);
    owner.begin_bar_transaction(3).unwrap();
    let commands = [place(-2, ORDER_STOP_LIMIT, 1.0, 104.0, 105.0)];
    run(&mut owner, 3, &commands, 0);
    assert!(owner.order_ambiguity_snapshot().is_err());
    owner.retry_bar_transaction().unwrap();
    assert!(owner.order_ambiguity.as_ref().unwrap().records.is_empty());
    run(&mut owner, 3, &commands, 0);
    owner.abort_bar_transaction().unwrap();
    assert_eq!(snapshot(&owner), before);
    owner.begin_bar_transaction(3).unwrap();
    run(&mut owner, 3, &commands, 0);
    owner.commit_bar_transaction().unwrap();
    let committed = snapshot(&owner);
    assert_eq!(committed.records[0].first_bar, Some(1));
    let caller = CallerStateV1::new("window-v1".to_owned(), vec![1]).unwrap();
    let checkpoint = owner.checkpoint_session(caller.clone()).unwrap();
    for (limit, start, end) in [(3, 2, 5), (4, 1, 5), (4, 2, 6), (4, 0, 6)] {
        let mut target = engine(Arc::clone(&data));
        target
            .set_order_ambiguity_capture_window(limit, start, end)
            .unwrap();
        assert!(
            target
                .restore_session(&checkpoint, caller.schema())
                .is_err()
        );
        assert_eq!(target.next_bar(), 0);
    }
    let mut target = engine(data);
    target.set_order_ambiguity_capture_window(4, 2, 5).unwrap();
    target
        .restore_session(&checkpoint, caller.schema())
        .unwrap();
    assert_eq!(snapshot(&target), committed);
    run(&mut target, 4, &[], 0);
    assert!(snapshot(&target).complete);
    assert_eq!(snapshot(&owner), committed);
    owner.reset();
    let reset = snapshot(&owner);
    assert_eq!(
        (
            reset.limit,
            reset.source_start_bar,
            reset.source_end_bar,
            reset.executed_end_bar
        ),
        (4, 2, 5, 0)
    );
    assert!(reset.records.is_empty() && !reset.complete);
    assert!(owner.order_ambiguity.as_ref().unwrap().undo.is_empty());
    owner.begin_fresh_at(2).unwrap();
    run(&mut owner, 2, &commands, 0);
    assert_eq!(snapshot(&owner).records[0].sequence, 0);
    owner.reset();
    owner.clear_order_ambiguity_capture().unwrap();
    assert!(owner.order_ambiguity.is_none());
    assert_eq!(owner.order_ambiguity_snapshot().unwrap(), None);
    owner.begin_fresh_at(4).unwrap();
}

#[test]
fn declared_window_old_row_undo_is_relative_and_scales_with_changes() {
    let bars = [
        [100.0; 4],
        [100.0; 4],
        [100.0, 102.0, 98.0, 100.0],
        [100.0, 110.0, 90.0, 100.0],
        [100.0; 4],
        [100.0; 4],
    ];
    let mut owner = engine(market(&bars));
    owner.set_order_ambiguity_capture_window(4, 2, 5).unwrap();
    owner.begin_fresh_at(2).unwrap();
    run(
        &mut owner,
        2,
        &[place(1, ORDER_STOP_LIMIT, 1.0, 104.0, 105.0)],
        0,
    );
    let before = snapshot(&owner);
    assert!(before.records[0].evaluated);
    assert_eq!(before.records[0].first_bar, None);
    let pointer = owner.order_ambiguity.as_ref().unwrap().records.as_ptr();
    owner.begin_bar_transaction(3).unwrap();
    assert_eq!(
        owner.order_ambiguity.as_ref().unwrap().records.as_ptr(),
        pointer
    );
    assert_eq!(owner.order_ambiguity.as_ref().unwrap().undo.capacity(), 0);
    for _ in 0..2 {
        run(&mut owner, 3, &[], 0);
        let archive = owner.order_ambiguity.as_ref().unwrap();
        assert_eq!(archive.undo.len(), 1);
        assert_eq!(archive.records[0].first_bar, Some(1));
        owner.retry_bar_transaction().unwrap();
        assert_eq!(
            owner.order_ambiguity.as_ref().unwrap().records,
            before.records
        );
    }
    run(&mut owner, 3, &[], 0);
    owner.abort_bar_transaction().unwrap();
    assert_eq!(snapshot(&owner), before);
    owner.begin_bar_transaction(3).unwrap();
    run(&mut owner, 3, &[], 0);
    owner.commit_bar_transaction().unwrap();
    assert_eq!(snapshot(&owner).records[0].first_bar, Some(1));
    assert!(owner.order_ambiguity.as_ref().unwrap().undo.is_empty());
}

#[test]
fn pristine_clear_and_reconfigure_reject_hidden_creation_and_tentative_state() {
    let mut owner = engine(market(&[[100.0; 4]; 4]));
    owner.clear_order_ambiguity_capture().unwrap();
    assert!(owner.order_ambiguity.is_none());
    owner.set_order_ambiguity_capture_window(4, 1, 3).unwrap();
    owner.begin_bar_transaction(0).unwrap();
    assert!(owner.clear_order_ambiguity_capture().is_err());
    assert!(owner.set_order_ambiguity_capture(8).is_err());
    owner.abort_bar_transaction().unwrap();
    owner.next_order_sequence = 1;
    assert!(owner.clear_order_ambiguity_capture().is_err());
    assert!(owner.set_order_ambiguity_capture_window(8, 1, 4).is_err());
    owner.reset();
    owner.set_order_ambiguity_capture(8).unwrap();
    let full = snapshot(&owner);
    assert_eq!(
        (full.limit, full.source_start_bar, full.source_end_bar),
        (8, 0, 4)
    );
    assert!(owner.begin_fresh_at(1).is_err());
    owner.clear_order_ambiguity_capture().unwrap();
    assert!(owner.order_ambiguity.is_none());
    owner.begin_fresh_at(1).unwrap();
}

#[test]
fn declared_chronological_start_rejects_zero_seek_before_any_observation_write() {
    let mut owner = engine(market(&[[100.0, 110.0, 90.0, 100.0]; 4]));
    owner
        .set_chronological_ohlc(
            ChronologicalOHLCV1::new(vec![0, 10, 20, 30], ModeledPathV1::OHLC),
            vec![0.0],
        )
        .unwrap();
    owner.set_order_ambiguity_capture_window(4, 2, 4).unwrap();
    let before = snapshot(&owner);
    let status = owner.runtime_status();
    assert!(
        owner
            .begin_fresh_at(0)
            .err()
            .unwrap()
            .contains("skipping source bars")
    );
    assert_eq!(owner.next_bar(), 0);
    assert_eq!(owner.runtime_status(), status);
    assert_eq!(snapshot(&owner), before);
    assert_eq!(owner.equity, owner.initial_capital);
    owner.begin_fresh_at(2).unwrap();
    assert_eq!(owner.next_bar(), 2);
    run(&mut owner, 2, &[], 0);
    assert_eq!(snapshot(&owner).executed_end_bar, 1);
}
