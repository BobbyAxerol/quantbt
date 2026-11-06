//! Explicit bounds and no-partial-mutation oracles; unrun by this author.
use super::test_support::*;
use super::*;

fn bounded(limits: HistoryLimitsV1) -> SingleOrderV1 {
    let mut order = SingleOrderV1::new(ORDER, TASK, ReportModeV1::Incremental, limits).unwrap();
    order
        .request(request(
            1,
            0,
            CommandKindV1::Submit {
                revision: REVISION,
                terms: terms(10, 10),
            },
        ))
        .unwrap();
    order.resolve(accept(1, 1)).unwrap();
    order
}

#[test]
fn each_history_limit_must_be_positive() {
    for limits in [
        HistoryLimitsV1 {
            commands: 0,
            accepted_revisions: 1,
            reports: 1,
        },
        HistoryLimitsV1 {
            commands: 1,
            accepted_revisions: 0,
            reports: 1,
        },
        HistoryLimitsV1 {
            commands: 1,
            accepted_revisions: 1,
            reports: 0,
        },
    ] {
        assert_eq!(
            SingleOrderV1::new(ORDER, TASK, ReportModeV1::Incremental, limits),
            Err(OrderErrorV1::InvalidLimits)
        );
    }
}

#[test]
fn full_command_history_errors_without_eviction_and_retries_still_work() {
    let mut order = bounded(HistoryLimitsV1 {
        commands: 1,
        accepted_revisions: 1,
        reports: 1,
    });
    let before = order.clone();
    assert_eq!(
        order.request(request(2, 2, CommandKindV1::Cancel)),
        Err(OrderErrorV1::CapacityExceeded(RetentionKindV1::Commands))
    );
    assert_eq!(order, before);
    let first = order.command_history()[0].request;
    assert!(!order.request(first).unwrap().applied);
    assert!(!order.resolve(accept(1, 1)).unwrap().quantities.applied);
    assert_eq!(order, before);
}

#[test]
fn revision_capacity_failure_keeps_pending_request_and_last_valid_revision() {
    let mut order = bounded(HistoryLimitsV1 {
        commands: 2,
        accepted_revisions: 1,
        reports: 1,
    });
    order
        .request(request(
            2,
            2,
            CommandKindV1::Amend {
                revision: OrderRevisionIdV1(102),
                terms: terms(8, 10),
            },
        ))
        .unwrap();
    let before = order.clone();
    assert_eq!(
        order.resolve(accept(2, 3)),
        Err(OrderErrorV1::CapacityExceeded(
            RetentionKindV1::AcceptedRevisions
        ))
    );
    assert_eq!(order, before);
    assert_eq!(
        order.pending_action(),
        Some(PendingActionV1::Amend(CommandIdV1(2)))
    );
    assert_eq!(order.current_revision().unwrap().id, REVISION);
    order
        .resolve(CommandResolutionV1 {
            decision: CommandDecisionV1::Reject(RejectionReasonV1::Admission(8)),
            ..accept(2, 3)
        })
        .unwrap();
    assert_eq!(order.quantities().working, 10);
    assert_eq!(order.revision_history().len(), 1);
}

#[test]
fn report_capacity_includes_corrections_and_never_forgets_original_identity() {
    let mut order = bounded(HistoryLimitsV1 {
        commands: 1,
        accepted_revisions: 1,
        reports: 1,
    });
    let first = incremental(1, 7, 3, 2);
    original(&mut order, first);
    let before = order.clone();
    assert_eq!(
        order.apply_report(incremental(2, 8, 1, 3), ReportAdmissionV1::Original),
        Err(OrderErrorV1::CapacityExceeded(RetentionKindV1::Reports))
    );
    assert_eq!(
        order.apply_report(
            ExecutionReportV1 {
                id: ReportIdV1(2),
                revision: ReportRevisionV1(1),
                times: times(2, 5, 7),
                ..first
            },
            correction(1)
        ),
        Err(OrderErrorV1::CapacityExceeded(RetentionKindV1::Reports))
    );
    assert!(!original(&mut order, first).quantities.applied);
    assert_eq!(order, before);
}

#[test]
fn quantity_overflow_is_explicit_even_when_release_profile_disables_overflow_checks() {
    let mut order = working(ReportModeV1::Incremental, u64::MAX);
    original(&mut order, incremental(1, 1, u64::MAX - 1, 2));
    let before = order.clone();
    assert_eq!(
        order.apply_report(incremental(2, 2, 2, 3), ReportAdmissionV1::Original),
        Err(OrderErrorV1::ArithmeticOverflow)
    );
    assert_eq!(order, before);
    let result = original(&mut order, incremental(2, 2, 1, 3));
    assert_eq!(result.quantities.filled_delta, 1);
    assert_eq!(order.quantities().filled, u64::MAX);
    assert!(order.quantities().is_complete());
    assert_eq!(order.quantities().leaves, 0);
}

#[test]
fn overfill_never_partially_commits_and_full_range_delta_fits_i128() {
    let mut order = working(ReportModeV1::Incremental, 10);
    let before = order.clone();
    assert_eq!(
        order.apply_report(incremental(1, 1, 11, 2), ReportAdmissionV1::Original),
        Err(OrderErrorV1::Overfill {
            accepted: 10,
            reported: 11
        })
    );
    assert_eq!(order, before);
    let mut large = working(ReportModeV1::Incremental, u64::MAX);
    let result = original(&mut large, incremental(1, 1, u64::MAX, 2));
    assert_eq!(result.quantities.filled_delta, i128::from(u64::MAX));
    assert_eq!(result.quantities.working_delta, -i128::from(u64::MAX));
}

#[test]
fn invalid_requests_and_time_envelopes_do_not_consume_identity_or_change_pending_state() {
    let mut order = created(ReportModeV1::Incremental);
    let submit = request(
        1,
        2,
        CommandKindV1::Submit {
            revision: REVISION,
            terms: terms(10, 10),
        },
    );
    let before = order.clone();
    assert_eq!(
        order.request(CommandRequestV1 {
            order: OrderIdV1(99),
            ..submit
        }),
        Err(OrderErrorV1::WrongOrder(OrderIdV1(99)))
    );
    assert_eq!(
        order.request(request(2, 1, CommandKindV1::Cancel)),
        Err(OrderErrorV1::InvalidTransition)
    );
    assert_eq!(
        order.request(request(
            1,
            2,
            CommandKindV1::Submit {
                revision: REVISION,
                terms: terms(0, 10)
            }
        )),
        Err(OrderErrorV1::InvalidTotal)
    );
    assert_eq!(order, before);
    order.request(submit).unwrap();
    let pending = order.clone();
    assert_eq!(
        order.request(request(2, 3, CommandKindV1::Cancel)),
        Err(OrderErrorV1::ActionAlreadyPending)
    );
    assert_eq!(
        order.resolve(accept(1, 1)),
        Err(OrderErrorV1::BeforeRequest)
    );
    assert_eq!(
        order.resolve(CommandResolutionV1 {
            times: times(3, 2, 4),
            ..accept(1, 3)
        }),
        Err(OrderErrorV1::InvalidTimes)
    );
    assert_eq!(order, pending);
}

#[test]
fn maximum_source_sequence_and_correction_revision_never_wrap() {
    let mut order = working(ReportModeV1::Cumulative, 10);
    original(&mut order, cumulative(1, u64::MAX - 1, 2, 2));
    let latest = cumulative(2, u64::MAX, 3, 3);
    original(&mut order, latest);
    let corrected = ExecutionReportV1 {
        id: ReportIdV1(3),
        revision: ReportRevisionV1(u32::MAX),
        times: times(3, 5, 8),
        value: ExecutionValueV1::Cumulative {
            sequence: u64::MAX,
            quantity: 4,
        },
        ..latest
    };
    order.apply_report(corrected, correction(2)).unwrap();
    assert_eq!(order.quantities().filled, 4);
    let before = order.clone();
    assert_eq!(
        order.apply_report(
            ExecutionReportV1 {
                id: ReportIdV1(4),
                ..corrected
            },
            correction(3)
        ),
        Err(OrderErrorV1::NonIncreasingCorrectionRevision)
    );
    assert_eq!(order, before);
}
