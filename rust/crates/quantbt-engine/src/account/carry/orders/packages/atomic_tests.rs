//! Native integration/fault assertions; setup remains a separate bounded module.
use super::atomic_test_support::*;
use super::*;

#[test]
fn out_of_order_risk_receipts_do_not_restore_an_older_packet() {
    use crate::account::risk::RiskRequestV1;
    let mut session = fixture(Lane::Quote);
    session.advance_through(2).unwrap();
    let mut frame = session.frame.clone();
    frame.as_of = 5;
    let source = |id, at, received, value| {
        let mut frame = frame.clone();
        frame.as_of = at;
        frame.fx_to_reporting[1] = Some(FinancialPriceV1 {
            value,
            economic_at: at,
            available_at: at,
            revision: 1,
            maximum_age_ns: 100,
        });
        let request = RiskRequestV1 {
            version: 1,
            frame,
            profiles: vec![],
            scenarios: vec![],
            obligations: vec![],
            horizons: vec![],
            commitments: vec![],
            planner: None,
            factor_bands: vec![],
        };
        let mut source = event(id, at, OrderActionV1::PackageRiskUpdate(Box::new(request)));
        source.received_at = received;
        source
    };
    session.economic.insert(700, source(700, 5, 20, 1.));
    session.economic.insert(701, source(701, 10, 12, 2.));
    let order = session.order_execution.as_mut().unwrap();
    order.package_risk_revisions.insert(700, 1);
    order.package_risk_revisions.insert(701, 2);
    let mut receipt = event(
        800,
        10,
        OrderActionV1::PackageValuationFeedback {
            source_event_id: 701,
        },
    );
    receipt.received_at = 12;
    session.package_valuation_feedback(&receipt, 701).unwrap();
    let newest = session
        .order_execution
        .as_ref()
        .unwrap()
        .package_client_frame
        .clone();
    receipt.available_at = 5;
    receipt.received_at = 20;
    session.package_valuation_feedback(&receipt, 700).unwrap();
    assert_eq!(
        session
            .order_execution
            .as_ref()
            .unwrap()
            .package_client_frame,
        newest
    );
    assert_eq!(
        session
            .order_execution
            .as_ref()
            .unwrap()
            .package_client_risk_revision,
        2
    );
}

#[test]
fn three_leg_golden_uses_real_carry_dispatch_and_preserves_independent_state() {
    for lane in [Lane::Book, Lane::Quote] {
        let mut session = fixture(lane);
        let live_owner = session.account.owner;
        session.advance_through(10).unwrap();
        assert_eq!(session.account.owner, live_owner);
        assert_eq!(orders(&session).owner, live_owner);
        assert_golden(&session, lane);
        let output = orders(&session)
            .output(&session.account, FinancialRetentionV1::Audit, 10)
            .unwrap();
        assert_eq!(output.original_fill_count, 4);
        assert!(output.packages[0].quantity_complete);
        assert_eq!(
            output.packages[0]
                .legs
                .iter()
                .map(|leg| leg.fill_lots)
                .collect::<Vec<_>>(),
            vec![4, 6, 2]
        );
    }
}

#[test]
fn every_precommit_fault_restores_the_full_fingerprint_except_typed_rejection() {
    for lane in [Lane::Book, Lane::Quote] {
        for stage in 1..=7 {
            let (mut session, at) = boundary(lane, Some(stage));
            let before = fingerprint(&session);
            let work_before = session.actual_work_snapshot();
            let before_clock = session.clock.clone();
            let mut expected_economic = session.economic.clone();
            let next_event = orders(&session).next_event;
            let mut package = orders(&session).packages[&PACKAGE].clone();
            assert_eq!(before.fee_volume, vec![(ACCOUNT, CASH, 7, 2)]);
            execute(&mut session, &at, lane).unwrap();
            let work_after = session.actual_work_snapshot();
            assert_eq!(
                work_after.original_nonzero_fills,
                work_before.original_nonzero_fills
            );
            assert_eq!(
                work_after.commands.atomic_package,
                work_before
                    .commands
                    .atomic_package
                    .map(|n| n + if stage == 1 { 0 } else { 3 })
            );
            assert_eq!(
                fingerprint(&session),
                before,
                "lane {lane:?}, fault {stage}"
            );
            assert!(!session.poisoned);
            assert_eq!(orders(&session).next_event, next_event + 1);
            let receipt_times = EventTimesV1 {
                economic: TimestampNs(10),
                available: TimestampNs(10),
                received: TimestampNs(12),
            };
            let receipt = CarryEventV1 {
                event_id: next_event,
                source_id: (1 << 63) | next_event,
                source_sequence: 0,
                economic_at: 10,
                available_at: 10,
                received_at: 12,
                microstep: 0,
                revision: 0,
                causes: vec![at.event_id],
                fees: Vec::new(),
                action: CarryActionV1::Order(OrderActionV1::PackageAtomicFeedback {
                    package_id: PACKAGE,
                    units: 2,
                    success: false,
                }),
            };
            expected_economic.insert(next_event, receipt);
            assert_eq!(session.economic, expected_economic);
            let mut expected_clock = before_clock.clone();
            expected_clock
                .schedule_generated_batch(
                    ActorV1::Exchange,
                    &[ClockEventV1 {
                        id: EventIdV1(next_event),
                        source: SourceIdV1((1 << 63) | next_event),
                        source_sequence: 0,
                        actor: ActorV1::Client,
                        times: receipt_times,
                        at: ClockInstantV1 {
                            ts: TimestampNs(12),
                            microstep: 0,
                        },
                        phase: ClockPhaseV1::Feedback,
                        causes: vec![EventIdV1(at.event_id)],
                    }],
                )
                .unwrap();
            assert_eq!(session.clock, expected_clock);
            assert_eq!(
                session.clock.dispatched_count(),
                before_clock.dispatched_count()
            );
            package.pending_atomic = false;
            package.failed = true;
            package.stopped = true;
            package.reason = Some("ATOMIC_INJECTED_PRECOMMIT");
            for node in package.nodes.values_mut() {
                node.event_ids.push(at.event_id);
                node.disposition = "REJECTED_OR_UNFILLED";
                node.physical_disposition = "REJECTED_OR_UNFILLED";
                node.physical_at = Some(10);
            }
            package.trace.push(PackageTraceV1 {
                at: 10,
                node_id: None,
                order_id: None,
                kind: "ATOMIC_REJECTED",
                count: 2,
                reason: Some("ATOMIC_INJECTED_PRECOMMIT"),
            });
            assert_eq!(orders(&session).packages[&PACKAGE], package);
            assert!(!session.account.applied.contains_key(&FUTURE));
            let unchanged = fingerprint(&session);
            let clock = session.clock.clone();
            execute(&mut session, &at, lane).unwrap();
            assert_eq!(fingerprint(&session), unchanged);
            assert_eq!(session.clock, clock);
            assert_eq!(orders(&session).next_event, next_event + 1);
        }
    }
}

#[test]
fn checkpoints_before_and_after_atomic_commit_preserve_outcomes_without_sharing_state() {
    for lane in [Lane::Book, Lane::Quote] {
        let (mut original, at) = boundary(lane, None);
        let mut resumed = original.checkpoint().unwrap();
        assert_checkpoint_copy(&original, &resumed);
        let unchanged = fingerprint(&original);
        let original_clock = original.clock.clone();
        let original_economic = original.economic.clone();
        let dispatched = resumed.clock.dispatched_count();
        execute(&mut resumed, &at, lane).unwrap();
        assert_golden(&resumed, lane);
        assert_eq!(resumed.clock.dispatched_count(), dispatched);
        assert_eq!(fingerprint(&original), unchanged);
        assert_eq!(original.clock, original_clock);
        assert_eq!(original.economic, original_economic);
        execute(&mut original, &at, lane).unwrap();
        let expected = fingerprint(&original);
        let mut actual = fingerprint(&resumed);
        assert_eq!(actual.generations.1, expected.generations.1 + 1);
        actual.owners = expected.owners;
        actual.generations.1 = expected.generations.1;
        assert_eq!(actual, expected);
        assert_eq!(resumed.clock, original.clock);
        assert_eq!(resumed.economic, original.economic);
        assert_eq!(orders(&resumed).packages, orders(&original).packages);
        let mut after = resumed.checkpoint().unwrap();
        assert_checkpoint_copy(&resumed, &after);
        let committed = fingerprint(&after);
        let clock = after.clock.clone();
        let economic = after.economic.clone();
        let event_cursor = orders(&after).next_event;
        execute(&mut after, &at, lane).unwrap();
        assert_eq!(fingerprint(&after), committed);
        assert_eq!(after.clock, clock);
        assert_eq!(after.economic, economic);
        assert_eq!(orders(&after).next_event, event_cursor);
        // Independent time-11 income stays queued until the TEST advances time.
        assert!(!after.account.applied.contains_key(&FUTURE));
        after.advance_through(12).unwrap();
        assert!(after.account.applied.contains_key(&FUTURE));
        assert!(!resumed.account.applied.contains_key(&FUTURE));
        assert_golden(&resumed, lane);
        assert_eq!(
            after.account.state().balances[&(ACCOUNT, CASH)].fields(),
            [1091, 14, 0, 0, 0, 0, 0]
        );
    }
}

#[test]
fn stage_eight_keeps_committed_fills_and_consumption_and_poison_stops_resume() {
    for lane in [Lane::Book, Lane::Quote] {
        let (mut interrupted, at) = boundary(lane, Some(8));
        let live_owner = interrupted.account.owner;
        let mut successful = interrupted.checkpoint().unwrap();
        successful
            .order_execution
            .as_mut()
            .unwrap()
            .packages
            .get_mut(&PACKAGE)
            .unwrap()
            .fault_stage = None;
        execute(&mut successful, &at, lane).unwrap();
        let dispatched = interrupted.clock.dispatched_count();
        assert_eq!(
            execute(&mut interrupted, &at, lane),
            Err(FinancialErrorV1::CommittedOutputIncomplete)
        );
        assert!(interrupted.poisoned);
        assert_eq!(interrupted.account.owner, live_owner);
        assert_eq!(orders(&interrupted).owner, live_owner);
        assert_eq!(
            interrupted.actual_work_snapshot().original_nonzero_fills,
            successful.actual_work_snapshot().original_nonzero_fills
        );
        assert_eq!(
            interrupted.actual_work_snapshot().commands,
            successful.actual_work_snapshot().commands
        );
        assert_eq!(interrupted.uncertain_event, Some(at.event_id));
        assert_eq!(interrupted.clock.dispatched_count(), dispatched);
        assert_golden(&interrupted, lane);
        let expected = fingerprint(&successful);
        let mut actual = fingerprint(&interrupted);
        actual.owners = expected.owners;
        actual.generations.1 = expected.generations.1;
        assert_eq!(actual, expected);
        assert_eq!(interrupted.clock, successful.clock);
        assert_eq!(interrupted.economic, successful.economic);
        let stable = fingerprint(&interrupted);
        let clock = interrupted.clock.clone();
        assert!(matches!(
            interrupted.checkpoint(),
            Err(FinancialErrorV1::Poisoned)
        ));
        assert_eq!(
            interrupted.advance_through(100),
            Err(FinancialErrorV1::Poisoned)
        );
        assert_eq!(fingerprint(&interrupted), stable);
        assert_eq!(interrupted.clock, clock);
        assert!(!interrupted.account.applied.contains_key(&FUTURE));
    }
}
