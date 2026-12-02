//! Actual session work, independent of retained unique-command/report rows.
mod q121_order_session;
use q121_order_session::*;
use quantbt_engine::{
    account::{carry::*, native_currency::*},
    orders::execution_v1::*,
};

#[test]
fn retries_and_partial_fills_are_distinct_physical_units_in_every_retention() {
    for retention in [
        FinancialRetentionV1::Score,
        FinancialRetentionV1::Compact,
        FinancialRetentionV1::Audit,
    ] {
        let command = place(10, 3, OrderTimeInForceV1::Gtc);
        let mut owner = session(
            vec![
                event(2, 1, OrderActionV1::Submit(command.clone())),
                event(3, 2, OrderActionV1::Submit(command.clone())),
                opportunity(5, 3, 2),
                opportunity(6, 4, 1),
                event(
                    4,
                    100,
                    OrderActionV1::Submit(place(20, 1, OrderTimeInForceV1::Gtc)),
                ),
            ],
            retention,
        );
        assert_eq!(owner.actual_work_snapshot().commands.total(), Some(0));
        owner.advance_through(4).unwrap();
        let work = owner.actual_work_snapshot();
        assert!(work.order_contract && !work.bar_controller_contract);
        assert_eq!(work.commands.static_external, Some(2));
        assert_eq!(work.commands.callback, Some(0));
        assert_eq!(work.commands.total(), Some(2));
        assert_eq!(work.original_nonzero_fills, Some(2));
        let report = owner.finish_report_checked().unwrap();
        assert_eq!(report.order_execution.as_ref().unwrap().commands.len(), 1);
        assert_eq!(report.command_work, Some(work.commands));
        assert!(report.work_order_contract && !report.work_bar_controller_contract);
        owner.advance_through(4).unwrap();
        assert_eq!(owner.actual_work_snapshot(), work);
        let mut fork = owner.checkpoint().unwrap();
        let inherited = fork.actual_work_snapshot();
        assert_ne!(inherited.account_owner, work.account_owner);
        assert_eq!(
            inherited.original_nonzero_fills,
            work.original_nonzero_fills
        );
        assert_eq!(inherited.commands, work.commands);
        fork.advance_through(100).unwrap();
        assert_eq!(
            fork.actual_work_snapshot().commands.static_external,
            Some(3)
        );
        assert_eq!(owner.actual_work_snapshot(), work);
    }
}

#[test]
fn rejected_callback_boundary_counts_attempts_but_not_fills() {
    let mut owner = session(vec![], FinancialRetentionV1::Score);
    assert!(
        owner
            .submit_order_commands(&[
                place(10, 1, OrderTimeInForceV1::Gtc),
                place(11, 1, OrderTimeInForceV1::Gtc)
            ])
            .is_err()
    );
    let work = owner.actual_work_snapshot();
    assert_eq!(work.commands.callback, Some(2));
    assert_eq!(work.commands.total(), Some(2));
    assert_eq!(work.original_nonzero_fills, Some(0));
    assert!(owner.account().state().reservations.is_empty());
}

#[test]
fn unconfigured_public_submission_is_not_an_absent_command_population() {
    let mut owner = CarrySessionV1::new(
        request(100000, FinancialRetentionV1::Score),
        CarryBundleV1 {
            version: 1,
            events: vec![],
            maximum_events: 16,
            max_events_per_timestamp: 8,
            max_microstep: 8,
        },
    )
    .unwrap();
    assert!(!owner.actual_work_snapshot().order_contract);
    assert!(owner.submit_order_commands(&[]).is_err());
    assert!(owner.actual_work_snapshot().order_contract);
    assert_eq!(owner.actual_work_snapshot().commands.total(), Some(0));
    assert!(
        owner
            .submit_order_commands(&[place(10, 1, OrderTimeInForceV1::Gtc)])
            .is_err()
    );
    assert_eq!(owner.actual_work_snapshot().commands.callback, Some(1));
    assert_eq!(owner.actual_work_snapshot().original_nonzero_fills, Some(0));
}

#[test]
fn callback_duplicate_elements_are_submissions_not_unique_ids() {
    let mut owner = session(
        vec![event(2, 1, OrderActionV1::Decision { decision_id: 1 })],
        FinancialRetentionV1::Audit,
    );
    owner.enable_order_callbacks().unwrap();
    assert!(owner.advance_to_order_decision(5).unwrap().is_some());
    let command = place(10, 3, OrderTimeInForceV1::Gtc);
    owner
        .submit_order_commands(&[command.clone(), command])
        .unwrap();
    let mut observations = 0;
    while owner.advance_to_order_decision(5).unwrap().is_some() {
        observations += 1;
        assert!(observations <= 16);
        owner.submit_order_commands(&[]).unwrap();
    }
    assert_eq!(owner.actual_work_snapshot().commands.callback, Some(2));
    assert_eq!(
        owner.actual_work_snapshot().commands.static_external,
        Some(0)
    );
    assert_eq!(owner.actual_work_snapshot().original_nonzero_fills, Some(0));
    assert_eq!(
        owner
            .finish_report_checked()
            .unwrap()
            .order_execution
            .unwrap()
            .commands
            .len(),
        1
    );
}

#[test]
fn bad_static_command_still_has_attempt_custody_before_rejection() {
    let mut command = place(10, 1, OrderTimeInForceV1::Gtc);
    if let OrderCommandKindV1::Place(ref mut place) = command.kind {
        place.demand = OrderDemandV1::Lots(0);
    }
    let mut owner = session(
        vec![event(2, 1, OrderActionV1::Submit(command))],
        FinancialRetentionV1::Audit,
    );
    assert!(owner.advance_through(2).is_err());
    assert_eq!(
        owner.actual_work_snapshot().commands.static_external,
        Some(1)
    );
    assert_eq!(owner.actual_work_snapshot().original_nonzero_fills, Some(0));
}

#[test]
fn popped_submission_survives_a_preceding_observation_grid_failure() {
    let mut request = request(100000, FinancialRetentionV1::Audit);
    request.valuation.as_of = 10;
    let mut decision = event(2, 0, OrderActionV1::Decision { decision_id: 1 });
    decision.causes = vec![1];
    let mut owner = CarrySessionV1::new(
        request,
        CarryBundleV1 {
            version: 1,
            maximum_events: 100,
            max_events_per_timestamp: 32,
            max_microstep: 32,
            events: vec![
                event(
                    1,
                    0,
                    OrderActionV1::Configure {
                        profile: profile(),
                        instruments: vec![binding()],
                        risk: None,
                    },
                ),
                decision,
                event(
                    3,
                    5,
                    OrderActionV1::Submit(place(10, 1, OrderTimeInForceV1::Gtc)),
                ),
            ],
        },
    )
    .unwrap();
    owner
        .enable_observations(FinancialObservationPlanV1 {
            opening_at: 0,
            grid_times: vec![1, 2],
            capture_events: true,
            maximum_snapshots: 4,
        })
        .unwrap();
    assert!(owner.advance_through(10).is_err());
    let work = owner.actual_work_snapshot();
    assert_eq!(work.commands.static_external, Some(1));
    assert_eq!(work.original_nonzero_fills, Some(0));
    assert_eq!(
        owner
            .finish_report()
            .order_execution
            .unwrap()
            .commands
            .len(),
        0
    );
}
