//! Hand-calculated Q121-08 oracles. Authored here; execution belongs to main.
use super::test_support::*;
use super::*;

#[test]
fn submission_is_not_acceptance_and_rejection_cannot_own_working_demand() {
    let mut order = created(ReportModeV1::Incremental);
    let submit = request(
        1,
        0,
        CommandKindV1::Submit {
            revision: REVISION,
            terms: terms(10, 10),
        },
    );
    let change = order.request(submit).unwrap();
    assert_eq!(order.lifecycle(), LifecycleV1::Submitted);
    assert_eq!(
        order.pending_action(),
        Some(PendingActionV1::Submit(CommandIdV1(1)))
    );
    assert_eq!(change.after.pending_submission, 10);
    assert_eq!(change.after.accepted_total, 0);
    assert_eq!(change.after.working, 0);
    assert_eq!(
        order.apply_report(incremental(1, 1, 3, 2), ReportAdmissionV1::Original),
        Err(OrderErrorV1::UnknownRevision(REVISION))
    );
    order
        .resolve(CommandResolutionV1 {
            decision: CommandDecisionV1::Reject(RejectionReasonV1::Admission(7)),
            ..accept(1, 3)
        })
        .unwrap();
    assert_eq!(
        order.quantities(),
        QuantityStateV1 {
            original_total: 10,
            terminal_remainder: 10,
            ..QuantityStateV1::default()
        }
    );
    assert!(order.current_revision().is_none());
    assert!(order.pending_action().is_none());
    assert!(!order.quantities().is_complete());
}

#[test]
fn command_and_resolution_retries_do_not_reapply_or_roll_back() {
    let mut order = created(ReportModeV1::Incremental);
    let submit = request(
        1,
        0,
        CommandKindV1::Submit {
            revision: REVISION,
            terms: terms(10, 10),
        },
    );
    order.request(submit).unwrap();
    assert!(!order.request(submit).unwrap().applied);
    order.resolve(accept(1, 1)).unwrap();
    original(&mut order, incremental(1, 1, 3, 2));
    let before = order.clone();
    assert!(!order.request(submit).unwrap().applied);
    let retry = order.resolve(accept(1, 1)).unwrap();
    assert!(!retry.quantities.applied);
    assert_eq!(retry.quantities.after.filled, 3);
    assert_eq!(retry.priority, PriorityEffectV1::Unchanged);
    assert_eq!(order, before);
    assert_eq!(
        order.request(CommandRequestV1 {
            requested_at: quantbt_domain::ids::TimestampNs(9),
            ..submit
        }),
        Err(OrderErrorV1::CommandConflict(CommandIdV1(1)))
    );
    assert_eq!(
        order.resolve(accept(1, 2)),
        Err(OrderErrorV1::ResolutionConflict(CommandIdV1(1)))
    );
    assert_eq!(order, before);
}

#[test]
fn total_amendment_ten_filled_three_to_eight_leaves_five_then_two_is_rejected() {
    let mut order = working(ReportModeV1::Incremental, 10);
    original(&mut order, incremental(1, 1, 3, 2));
    let initial_priority = order.current_revision().unwrap().priority;
    order
        .request(request(
            2,
            3,
            CommandKindV1::Amend {
                revision: OrderRevisionIdV1(102),
                terms: terms(8, 10),
            },
        ))
        .unwrap();
    assert_eq!(order.lifecycle(), LifecycleV1::PartiallyFilled);
    assert_eq!(order.quantities().working, 7);
    let reduced = order.resolve(accept(2, 4)).unwrap();
    assert_eq!(
        reduced.priority,
        PriorityEffectV1::Retained(initial_priority)
    );
    assert_eq!(
        (order.quantities().filled, order.quantities().leaves),
        (3, 5)
    );
    let valid = order.current_revision();
    let quantities = order.quantities();
    order
        .request(request(
            3,
            5,
            CommandKindV1::Amend {
                revision: OrderRevisionIdV1(103),
                terms: terms(2, 10),
            },
        ))
        .unwrap();
    let rejected = order.resolve(accept(3, 6)).unwrap();
    assert_eq!(
        rejected.outcome,
        CommandOutcomeV1::Rejected(RejectionReasonV1::TotalBelowFilled {
            proposed: 2,
            filled: 3
        })
    );
    assert_eq!(order.current_revision(), valid);
    assert_eq!(order.quantities(), quantities);
    assert_eq!(order.revision_history().len(), 2);
    assert!(order.pending_action().is_none());
    assert_eq!(
        order.request(request(
            4,
            7,
            CommandKindV1::Amend {
                revision: OrderRevisionIdV1(103),
                terms: terms(9, 10),
            }
        )),
        Err(OrderErrorV1::RevisionReused(OrderRevisionIdV1(103)))
    );
}

#[test]
fn size_reduction_retains_but_increase_and_price_change_lose_priority_at_acceptance() {
    let mut order = working(ReportModeV1::Incremental, 10);
    let initial = order.current_revision().unwrap().priority;
    for (id, at, total, price, retained) in [
        (2, 3, 8, 10, true),
        (3, 5, 9, 10, false),
        (4, 7, 9, 11, false),
    ] {
        let prior = order.current_revision().unwrap();
        order
            .request(request(
                id,
                at,
                CommandKindV1::Amend {
                    revision: OrderRevisionIdV1(100 + id),
                    terms: terms(total, price),
                },
            ))
            .unwrap();
        assert_eq!(order.current_revision(), Some(prior));
        let effect = order.resolve(accept(id, at + 1)).unwrap();
        let current = order.current_revision().unwrap().priority;
        if retained {
            assert_eq!(current, initial);
            assert_eq!(effect.priority, PriorityEffectV1::Retained(initial));
        } else {
            assert_ne!(current, prior.priority);
            assert_eq!(current.since, quantbt_domain::ids::TimestampNs(at + 1));
            assert_eq!(
                effect.priority,
                PriorityEffectV1::Lost {
                    previous: prior.priority,
                    current
                }
            );
        }
    }
}

#[test]
fn in_flight_fill_can_make_an_amendment_too_small_without_losing_old_revision() {
    let mut order = working(ReportModeV1::Incremental, 10);
    original(&mut order, incremental(1, 1, 2, 2));
    let old = order.current_revision();
    order
        .request(request(
            2,
            3,
            CommandKindV1::Amend {
                revision: OrderRevisionIdV1(102),
                terms: terms(6, 10),
            },
        ))
        .unwrap();
    original(&mut order, incremental(2, 2, 5, 4));
    let result = order.resolve(accept(2, 5)).unwrap();
    assert_eq!(
        result.outcome,
        CommandOutcomeV1::Rejected(RejectionReasonV1::TotalBelowFilled {
            proposed: 6,
            filled: 7
        })
    );
    assert_eq!(order.current_revision(), old);
    assert_eq!(
        (order.quantities().filled, order.quantities().working),
        (7, 3)
    );
}

#[test]
fn cancel_retains_leaves_until_effective_and_accepts_late_pre_boundary_execution() {
    let mut order = working(ReportModeV1::Incremental, 10);
    original(&mut order, incremental(1, 1, 3, 10));
    let pending = order
        .request(request(2, 20, CommandKindV1::Cancel))
        .unwrap();
    assert_eq!(pending.working_delta, 0);
    assert_eq!(pending.after.leaves, 7);
    assert_eq!(pending.after.working, 7);
    original(&mut order, incremental(2, 2, 2, 22));
    let canceled = order
        .resolve(CommandResolutionV1 {
            times: times(24, 26, 28),
            ..accept(2, 24)
        })
        .unwrap();
    assert_eq!(canceled.quantities.working_delta, -5);
    assert_eq!(
        (
            order.quantities().filled,
            order.quantities().terminal_remainder
        ),
        (5, 5)
    );
    let late = ExecutionReportV1 {
        times: times(23, 30, 40),
        ..incremental(3, 3, 1, 23)
    };
    let effect = original(&mut order, late);
    assert_eq!(effect.quantities.filled_delta, 1);
    assert_eq!(effect.quantities.working_delta, 0);
    assert_eq!(effect.quantities.terminal_remainder_delta, -1);
    assert_eq!(
        (
            order.quantities().filled,
            order.quantities().terminal_remainder
        ),
        (6, 4)
    );
    assert!(!original(&mut order, late).quantities.applied);
    let before = order.clone();
    let tied = ExecutionReportV1 {
        times: times(24, 31, 41),
        ..incremental(4, 4, 1, 24)
    };
    assert_eq!(
        order.apply_report(tied, ReportAdmissionV1::Original),
        Err(OrderErrorV1::AfterTerminalBoundary)
    );
    assert_eq!(order, before);
}

#[test]
fn rejected_amend_and_cancel_keep_the_working_revision_and_demand() {
    let mut order = working(ReportModeV1::Incremental, 10);
    let original_revision = order.current_revision();
    for (id, at, kind) in [
        (
            2,
            3,
            CommandKindV1::Amend {
                revision: OrderRevisionIdV1(102),
                terms: terms(12, 11),
            },
        ),
        (3, 5, CommandKindV1::Cancel),
    ] {
        order.request(request(id, at, kind)).unwrap();
        let result = order
            .resolve(CommandResolutionV1 {
                decision: CommandDecisionV1::Reject(RejectionReasonV1::Admission(99)),
                ..accept(id, at + 1)
            })
            .unwrap();
        assert_eq!(result.quantities.working_delta, 0);
        assert_eq!(order.current_revision(), original_revision);
        assert_eq!(order.quantities().working, 10);
        assert!(order.pending_action().is_none());
    }
}

#[test]
fn filled_lifecycle_and_pending_cancel_are_independent() {
    let mut order = working(ReportModeV1::Incremental, 10);
    order.request(request(2, 2, CommandKindV1::Cancel)).unwrap();
    original(&mut order, incremental(1, 1, 10, 3));
    assert!(order.quantities().is_complete());
    assert_eq!(
        order.pending_action(),
        Some(PendingActionV1::Cancel(CommandIdV1(2)))
    );
    let terminal = order.lifecycle();
    assert_eq!(
        order.resolve(accept(2, 4)).unwrap().outcome,
        CommandOutcomeV1::AlreadyTerminal
    );
    assert_eq!(order.lifecycle(), terminal);
    assert!(order.pending_action().is_none());
}

#[test]
fn expiry_is_effective_idempotent_and_still_allows_pre_expiry_late_reports() {
    let mut order = working(ReportModeV1::Incremental, 10);
    order.request(request(2, 2, CommandKindV1::Cancel)).unwrap();
    let boundary = times(5, 6, 7);
    assert_eq!(order.expire(boundary).unwrap().working_delta, -10);
    assert!(!order.expire(boundary).unwrap().applied);
    assert_eq!(
        order.resolve(accept(2, 8)).unwrap().outcome,
        CommandOutcomeV1::AlreadyTerminal
    );
    original(
        &mut order,
        ExecutionReportV1 {
            times: times(4, 9, 10),
            ..incremental(1, 1, 3, 4)
        },
    );
    assert_eq!(
        (
            order.quantities().working,
            order.quantities().terminal_remainder
        ),
        (0, 7)
    );
    assert_eq!(
        order.apply_report(incremental(2, 2, 1, 5), ReportAdmissionV1::Original),
        Err(OrderErrorV1::AfterTerminalBoundary)
    );
    assert_eq!(
        order.expire(times(6, 6, 6)),
        Err(OrderErrorV1::ExpiryConflict)
    );
}

#[test]
fn total_reduction_to_filled_closes_without_inventing_a_fill() {
    let mut order = working(ReportModeV1::Incremental, 10);
    original(&mut order, incremental(1, 1, 3, 2));
    order
        .request(request(
            2,
            3,
            CommandKindV1::Amend {
                revision: OrderRevisionIdV1(102),
                terms: terms(3, 10),
            },
        ))
        .unwrap();
    let effect = order.resolve(accept(2, 4)).unwrap();
    assert_eq!(effect.quantities.filled_delta, 0);
    assert_eq!(effect.quantities.working_delta, -7);
    assert!(order.quantities().is_complete());
}

#[test]
fn committed_execution_cannot_be_removed_by_a_backdated_boundary() {
    let mut order = working(ReportModeV1::Incremental, 10);
    original(&mut order, incremental(1, 1, 3, 5));
    order.request(request(2, 3, CommandKindV1::Cancel)).unwrap();
    let before = order.clone();
    assert_eq!(
        order.resolve(accept(2, 5)),
        Err(OrderErrorV1::BoundaryBeforeExecution)
    );
    assert_eq!(order, before);
    assert_eq!(
        order.expire(times(4, 6, 7)),
        Err(OrderErrorV1::BoundaryBeforeExecution)
    );
    assert_eq!(order, before);
}
