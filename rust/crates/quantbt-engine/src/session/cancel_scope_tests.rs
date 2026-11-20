//! Source predicates are combined with actual live state, not requested IDs.
use super::*;

fn indexed(mut row: Command, source: i64) -> Command {
    row.0[12] = source;
    row
}
fn cancel(source: i64) -> Command {
    indexed(order_view_action(ACTION_CANCEL_ALL, -1, -1), source)
}
fn pending(owner: &FullSession) -> Vec<i64> {
    let mut ids: Vec<_> = owner
        .orders
        .iter()
        .filter(|(_, row)| row.status == STATUS_PENDING)
        .map(|(_, row)| row.order_id)
        .collect();
    ids.sort_unstable();
    ids
}
fn scoped(
    owner: &mut FullSession,
    bar: usize,
    rows: &[Command],
    creators: Vec<i64>,
    id: i64,
    mask: u8,
) -> FullStepResult {
    let scope =
        CancelCreatorScopeV1::new(vec![id], vec![0, creators.len() as i64], creators).unwrap();
    let codes: Vec<_> = rows.iter().flat_map(|row| row.0).collect();
    let values: Vec<_> = rows.iter().flat_map(|row| row.1).collect();
    let expiry: Vec<_> = rows.iter().map(|row| row.2).collect();
    let output = owner
        .step_with_cancel_creator_scopes_retaining_commit(
            bar,
            &codes,
            &values,
            &expiry,
            rows.len(),
            mask,
            true,
            &mut StepBuffers::default(),
            &scope,
        )
        .unwrap();
    assert!(output.1.is_none());
    owner.validate_lifecycle_indexes().unwrap();
    output.0
}

#[test]
fn unknown_creator_never_aliases_zero_independent_of_journal_retention() {
    for journal in [false, true] {
        let mut owner = engine(market(&[[100.0; 4]; 3]), ModeledPathV1::OHLC, 0.0);
        owner.set_chronological_order_journal(journal).unwrap();
        run(&mut owner, 0, &[], OUTPUT_ALL);
        run(
            &mut owner,
            1,
            &[
                indexed(limit(100, SIDE_BUY, 1.0, 90.0), -1),
                indexed(limit(101, SIDE_BUY, 1.0, 90.0), -1),
                indexed(limit(102, SIDE_BUY, 1.0, 90.0), 0),
            ],
            OUTPUT_ALL,
        );
        assert_eq!(
            scoped(&mut owner, 2, &[cancel(9)], vec![0], 9, OUTPUT_ALL).canceled_count,
            1
        );
        assert_eq!(pending(&owner), vec![100, 101]);
        close(owner.equity, 1000.0);
    }
}

#[test]
fn scope_selects_actual_creator_and_empty_never_widens_cancel() {
    for creators in [vec![], vec![0], vec![0, 1]] {
        for mask in [0, OUTPUT_ALL] {
            let mut owner = engine(market(&[[100.0; 4]; 2]), ModeledPathV1::OHLC, 0.0);
            run(&mut owner, 0, &[], mask);
            let rows = [
                indexed(limit(100, SIDE_BUY, 1.0, 90.0), 0),
                indexed(limit(101, SIDE_SELL, 1.0, 110.0), 1),
                cancel(9),
            ];
            let result = scoped(&mut owner, 1, &rows, creators.clone(), 9, mask);
            assert_eq!(result.canceled_count, creators.len() as i64);
            assert_eq!(pending(&owner).len(), 2 - creators.len());
            assert_eq!(result.fill_count, 0);
            close(owner.equity, 1000.0);
        }
    }
}

#[test]
fn scope_is_anded_with_existing_side_filter() {
    let mut owner = engine(market(&[[100.0; 4]; 2]), ModeledPathV1::OHLC, 0.0);
    run(&mut owner, 0, &[], OUTPUT_ALL);
    let mut command = cancel(9);
    command.0[2] = SIDE_SELL;
    let rows = [
        indexed(limit(100, SIDE_BUY, 1.0, 90.0), 0),
        indexed(limit(101, SIDE_SELL, 1.0, 110.0), 1),
        command,
    ];
    assert_eq!(
        scoped(&mut owner, 1, &rows, vec![0, 1], 9, OUTPUT_ALL).canceled_count,
        1
    );
    assert_eq!(pending(&owner), vec![100]);
}

#[test]
fn scope_cancels_waiting_child_without_canceling_parent() {
    let mut owner = engine(market(&[[100.0; 4]; 2]), ModeledPathV1::OHLC, 0.0);
    run(&mut owner, 0, &[], OUTPUT_ALL);
    let mut child = indexed(limit(101, SIDE_SELL, 1.0, 110.0), 1);
    child.0[8] = 100;
    child.0[11] = ACTIVATION_ON_PARENT_FIRST_FILL;
    let rows = [
        indexed(limit(100, SIDE_BUY, 1.0, 90.0), 0),
        child,
        cancel(9),
    ];
    assert_eq!(
        scoped(&mut owner, 1, &rows, vec![1], 9, OUTPUT_ALL).canceled_count,
        1
    );
    assert_eq!(pending(&owner), vec![100]);
}

#[test]
fn amend_keeps_creator_replace_uses_new_creator_and_scope_does_not_leak() {
    for replacement in [false, true] {
        let mut owner = engine(market(&[[100.0; 4]; 4]), ModeledPathV1::OHLC, 0.0);
        run(&mut owner, 0, &[], OUTPUT_ALL);
        run(
            &mut owner,
            1,
            &[indexed(limit(100, SIDE_BUY, 1.0, 90.0), 0)],
            OUTPUT_ALL,
        );
        let mutation = if replacement {
            let mut row = indexed(limit(101, SIDE_BUY, 2.0, 90.0), 1);
            row.0[0] = ACTION_REPLACE;
            row.0[7] = 100;
            row
        } else {
            let mut row = indexed(order_view_action(ACTION_AMEND, -1, 100), 1);
            row.1 = [2.0, 0.0, 0.0];
            row
        };
        assert_eq!(
            scoped(
                &mut owner,
                2,
                &[mutation, cancel(9)],
                vec![0],
                9,
                OUTPUT_ALL
            )
            .canceled_count,
            i64::from(!replacement)
        );
        assert_eq!(
            pending(&owner),
            if replacement { vec![101] } else { vec![] }
        );
        assert_eq!(
            run(&mut owner, 3, &[cancel(10)], OUTPUT_ALL).canceled_count,
            i64::from(replacement)
        );
    }
}

#[test]
fn rejected_creator_and_reused_external_id_do_not_own_later_order() {
    let mut owner = engine(market(&[[100.0; 4]; 2]), ModeledPathV1::OHLC, 0.0);
    run(&mut owner, 0, &[], OUTPUT_ALL);
    let mut rejected = indexed(limit(100, SIDE_BUY, 1.0, 90.0), 0);
    rejected.0[3] = 99;
    let rows = [
        rejected,
        indexed(limit(100, SIDE_BUY, 1.0, 90.0), 1),
        cancel(9),
    ];
    let result = scoped(&mut owner, 1, &rows, vec![0], 9, OUTPUT_ALL);
    assert_eq!((result.rejected_count, result.canceled_count), (1, 0));
    assert_eq!(pending(&owner), vec![100]);
}

#[test]
fn scope_cannot_cancel_future_creator_in_same_step() {
    let mut owner = engine(market(&[[100.0; 4]; 2]), ModeledPathV1::OHLC, 0.0);
    run(&mut owner, 0, &[], OUTPUT_ALL);
    let rows = [cancel(9), indexed(limit(100, SIDE_BUY, 1.0, 90.0), 10)];
    assert_eq!(
        scoped(&mut owner, 1, &rows, vec![10], 9, OUTPUT_ALL).canceled_count,
        0
    );
    assert_eq!(pending(&owner), vec![100]);
}

#[test]
fn checkpoint_and_reset_do_not_retain_prior_call_scope() {
    let data = market(&[[100.0; 4]; 4]);
    let mut original = engine(Arc::clone(&data), ModeledPathV1::OHLC, 0.0);
    run(&mut original, 0, &[], OUTPUT_ALL);
    run(
        &mut original,
        1,
        &[indexed(limit(100, SIDE_BUY, 1.0, 90.0), 0)],
        OUTPUT_ALL,
    );
    scoped(&mut original, 2, &[cancel(9)], vec![], 9, OUTPUT_ALL);
    let checkpoint = original
        .checkpoint_session(CallerStateV1::new("scope-v1".into(), vec![]).unwrap())
        .unwrap();
    let mut restored = engine(data, ModeledPathV1::OHLC, 0.0);
    restored.restore_session(&checkpoint, "scope-v1").unwrap();
    assert_eq!(
        run(&mut restored, 3, &[cancel(10)], OUTPUT_ALL).canceled_count,
        1
    );
    restored.reset();
    run(&mut restored, 0, &[], OUTPUT_ALL);
    assert_eq!(
        run(
            &mut restored,
            1,
            &[indexed(limit(101, SIDE_BUY, 1.0, 90.0), 0), cancel(9)],
            OUTPUT_ALL
        )
        .canceled_count,
        1
    );
}

#[test]
fn invalid_scope_dispatch_rejects_before_mutation_without_poison() {
    let mut owner = engine(market(&[[100.0; 4]; 2]), ModeledPathV1::OHLC, 0.0);
    run(&mut owner, 0, &[], OUTPUT_ALL);
    let row = indexed(limit(100, SIDE_BUY, 1.0, 90.0), 9);
    let scope = CancelCreatorScopeV1::new(vec![9], vec![0, 0], vec![]).unwrap();
    let result = owner.step_with_cancel_creator_scopes_retaining_commit(
        1,
        &row.0,
        &row.1,
        &[-1],
        1,
        OUTPUT_ALL,
        true,
        &mut StepBuffers::default(),
        &scope,
    );
    assert!(result.err().unwrap().contains("CANCEL_ALL"));
    assert_eq!(owner.next_bar(), 1);
    assert!(owner.runtime_status().ready);
    assert!(pending(&owner).is_empty());
    assert_eq!(run(&mut owner, 1, &[row], OUTPUT_ALL).event_count, 1);
}
