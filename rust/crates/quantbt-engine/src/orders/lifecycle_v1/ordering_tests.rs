//! Same-timestamp source/cause certificates; hand-calculated and unrun.
use super::test_support::*;
use super::*;

fn certified(report: ExecutionReportV1, ordinal: u64) -> ExecutionReportV1 {
    ExecutionReportV1 {
        economic_ordinal: Some(EconomicOrdinalV1(ordinal)),
        ..report
    }
}

fn certified_accept(command: u64, at: i64, ordinal: u64) -> CommandResolutionV1 {
    CommandResolutionV1 {
        economic_ordinal: Some(EconomicOrdinalV1(ordinal)),
        ..accept(command, at)
    }
}

fn pending_cancel() -> SingleOrderV1 {
    let mut order = working(ReportModeV1::Incremental, 10);
    order
        .request(request(2, 20, CommandKindV1::Cancel))
        .unwrap();
    order
}

#[test]
fn certified_fill_before_same_timestamp_cancel_survives_effective_cancel() {
    let mut order = pending_cancel();
    original(&mut order, certified(incremental(1, 1, 3, 24), 10));
    let cancel = CommandResolutionV1 {
        times: times(24, 26, 28),
        ..certified_accept(2, 24, 20)
    };
    let effect = order.resolve(cancel).unwrap();
    assert_eq!(effect.quantities.working_delta, -7);
    assert_eq!(
        (
            order.quantities().filled,
            order.quantities().terminal_remainder
        ),
        (3, 7)
    );
    assert_eq!(
        order.lifecycle(),
        LifecycleV1::Terminal(TerminalStateV1 {
            reason: TerminalReasonV1::Canceled,
            times: cancel.times,
            economic_ordinal: Some(EconomicOrdinalV1(20)),
        })
    );
    let before = order.clone();
    assert!(!order.resolve(cancel).unwrap().quantities.applied);
    assert_eq!(
        order.resolve(CommandResolutionV1 {
            economic_ordinal: Some(EconomicOrdinalV1(21)),
            ..cancel
        }),
        Err(OrderErrorV1::ResolutionConflict(CommandIdV1(2)))
    );
    assert_eq!(order, before);
}

#[test]
fn late_same_timestamp_fill_uses_certificate_not_receive_time() {
    let mut order = pending_cancel();
    order.resolve(certified_accept(2, 24, 20)).unwrap();
    let late = certified(
        ExecutionReportV1 {
            times: times(24, 30, 40),
            ..incremental(1, 1, 3, 24)
        },
        10,
    );
    assert_eq!(original(&mut order, late).quantities.filled_delta, 3);
    assert_eq!(
        (
            order.quantities().working,
            order.quantities().terminal_remainder
        ),
        (0, 7)
    );
    let before = order.clone();
    for ordinal in [
        Some(EconomicOrdinalV1(30)),
        Some(EconomicOrdinalV1(20)),
        None,
    ] {
        let after_or_uncertified = ExecutionReportV1 {
            economic_ordinal: ordinal,
            times: times(24, 25, 26),
            ..incremental(2, 2, 1, 24)
        };
        assert_eq!(
            order.apply_report(after_or_uncertified, ReportAdmissionV1::Original),
            Err(OrderErrorV1::AfterTerminalBoundary)
        );
        assert_eq!(order, before);
    }
    assert_eq!(
        order.apply_report(
            ExecutionReportV1 {
                economic_ordinal: Some(EconomicOrdinalV1(11)),
                ..late
            },
            ReportAdmissionV1::Original
        ),
        Err(OrderErrorV1::ReportConflict(ReportIdV1(1)))
    );
    assert_eq!(order, before);
}

#[test]
fn cancel_certified_before_or_equal_to_committed_execution_is_rejected_atomically() {
    let mut order = pending_cancel();
    original(&mut order, certified(incremental(1, 1, 3, 24), 10));
    let before = order.clone();
    for ordinal in [9, 10] {
        assert_eq!(
            order.resolve(certified_accept(2, 24, ordinal)),
            Err(OrderErrorV1::BoundaryBeforeExecution)
        );
        assert_eq!(order, before);
    }
}

#[test]
fn either_missing_certificate_retains_strict_boundary_first_in_both_arrival_orders() {
    for (fill_ordinal, cancel_ordinal) in [
        (None, Some(EconomicOrdinalV1(20))),
        (Some(EconomicOrdinalV1(10)), None),
        (None, None),
    ] {
        let fill = ExecutionReportV1 {
            economic_ordinal: fill_ordinal,
            ..incremental(1, 1, 3, 24)
        };
        let cancel = CommandResolutionV1 {
            economic_ordinal: cancel_ordinal,
            ..accept(2, 24)
        };
        let mut before_ack = pending_cancel();
        original(&mut before_ack, fill);
        let before = before_ack.clone();
        assert_eq!(
            before_ack.resolve(cancel),
            Err(OrderErrorV1::BoundaryBeforeExecution)
        );
        assert_eq!(before_ack, before);

        let mut after_ack = pending_cancel();
        after_ack.resolve(cancel).unwrap();
        let before = after_ack.clone();
        let delayed = ExecutionReportV1 {
            times: times(24, 30, 40),
            ..fill
        };
        assert_eq!(
            after_ack.apply_report(delayed, ReportAdmissionV1::Original),
            Err(OrderErrorV1::AfterTerminalBoundary)
        );
        assert_eq!(after_ack, before);
    }
}

#[test]
fn certified_old_revision_fill_can_precede_same_timestamp_effective_amendment() {
    let mut order = working(ReportModeV1::Incremental, 10);
    original(&mut order, certified(incremental(1, 1, 3, 24), 10));
    order
        .request(request(
            2,
            24,
            CommandKindV1::Amend {
                revision: OrderRevisionIdV1(102),
                terms: terms(8, 10),
            },
        ))
        .unwrap();
    order.resolve(certified_accept(2, 24, 20)).unwrap();
    assert_eq!(
        order.current_revision().unwrap().economic_ordinal,
        Some(EconomicOrdinalV1(20))
    );
    let late_old = certified(
        ExecutionReportV1 {
            times: times(24, 30, 40),
            ..incremental(2, 2, 2, 24)
        },
        15,
    );
    original(&mut order, late_old);
    assert_eq!(
        (order.quantities().filled, order.quantities().leaves),
        (5, 3)
    );
    let before = order.clone();
    assert_eq!(
        order.apply_report(
            certified(incremental(3, 3, 1, 24), 25),
            ReportAdmissionV1::Original
        ),
        Err(OrderErrorV1::ReportOutsideRevision)
    );
    let new_revision = ExecutionReportV1 {
        order_revision: OrderRevisionIdV1(102),
        ..incremental(3, 3, 1, 24)
    };
    assert_eq!(
        order.apply_report(certified(new_revision, 15), ReportAdmissionV1::Original),
        Err(OrderErrorV1::ReportOutsideRevision)
    );
    assert_eq!(order, before);
    original(&mut order, certified(new_revision, 25));
    assert_eq!(
        (order.quantities().filled, order.quantities().leaves),
        (6, 2)
    );
}

#[test]
fn amendment_ordered_before_a_committed_same_timestamp_fill_is_rejected() {
    let mut order = working(ReportModeV1::Incremental, 10);
    original(&mut order, certified(incremental(1, 1, 3, 24), 10));
    order
        .request(request(
            2,
            24,
            CommandKindV1::Amend {
                revision: OrderRevisionIdV1(102),
                terms: terms(8, 10),
            },
        ))
        .unwrap();
    let before = order.clone();
    for ordinal in [5, 10] {
        assert_eq!(
            order.resolve(certified_accept(2, 24, ordinal)),
            Err(OrderErrorV1::BoundaryBeforeExecution)
        );
        assert_eq!(order, before);
    }
}

#[test]
fn accepted_revision_and_priority_order_cannot_run_backwards_at_the_same_timestamp() {
    let mut order = working(ReportModeV1::Incremental, 10);
    order
        .request(request(
            2,
            24,
            CommandKindV1::Amend {
                revision: OrderRevisionIdV1(102),
                terms: terms(10, 11),
            },
        ))
        .unwrap();
    order.resolve(certified_accept(2, 24, 20)).unwrap();
    assert_eq!(
        order.current_revision().unwrap().priority.economic_ordinal,
        Some(EconomicOrdinalV1(20))
    );
    order
        .request(request(
            3,
            24,
            CommandKindV1::Amend {
                revision: OrderRevisionIdV1(103),
                terms: terms(10, 12),
            },
        ))
        .unwrap();
    let before = order.clone();
    assert_eq!(
        order.resolve(certified_accept(3, 24, 10)),
        Err(OrderErrorV1::RetrogradeResolution)
    );
    assert_eq!(order, before);
    order.resolve(certified_accept(3, 24, 30)).unwrap();
    assert_eq!(
        order.current_revision().unwrap().priority.economic_ordinal,
        Some(EconomicOrdinalV1(30))
    );
    let between = certified(
        ExecutionReportV1 {
            order_revision: OrderRevisionIdV1(102),
            ..incremental(1, 1, 3, 24)
        },
        25,
    );
    original(&mut order, between);
    assert_eq!(order.quantities().filled, 3);
}

#[test]
fn correction_cannot_rewrite_its_original_economic_order_certificate() {
    let mut order = pending_cancel();
    order.resolve(certified_accept(2, 24, 20)).unwrap();
    let first = certified(
        ExecutionReportV1 {
            times: times(24, 30, 40),
            ..incremental(1, 1, 3, 24)
        },
        10,
    );
    original(&mut order, first);
    let revised = ExecutionReportV1 {
        id: ReportIdV1(2),
        revision: ReportRevisionV1(1),
        times: times(24, 50, 60),
        value: ExecutionValueV1::Incremental {
            fill: FillIdV1(1),
            quantity: 2,
            price_count: 10,
        },
        ..first
    };
    let before = order.clone();
    for ordinal in [None, Some(EconomicOrdinalV1(11))] {
        assert_eq!(
            order.apply_report(
                ExecutionReportV1 {
                    economic_ordinal: ordinal,
                    ..revised
                },
                correction(1)
            ),
            Err(OrderErrorV1::InvalidCorrection)
        );
        assert_eq!(order, before);
    }
    assert_eq!(
        order
            .apply_report(revised, correction(1))
            .unwrap()
            .quantities
            .filled_delta,
        -1
    );
    assert_eq!(
        (
            order.quantities().filled,
            order.quantities().terminal_remainder
        ),
        (2, 8)
    );
}

#[test]
fn certified_expiry_keeps_its_order_and_admits_only_causally_earlier_tied_fills() {
    let mut order = working(ReportModeV1::Incremental, 10);
    original(&mut order, certified(incremental(1, 1, 3, 24), 10));
    let expiry = times(24, 26, 28);
    assert_eq!(
        order
            .expire_with_ordinal(expiry, EconomicOrdinalV1(20))
            .unwrap()
            .working_delta,
        -7
    );
    let late = certified(
        ExecutionReportV1 {
            times: times(24, 30, 40),
            ..incremental(2, 2, 1, 24)
        },
        15,
    );
    original(&mut order, late);
    assert_eq!(order.quantities().terminal_remainder, 6);
    let before = order.clone();
    assert!(
        !order
            .expire_with_ordinal(expiry, EconomicOrdinalV1(20))
            .unwrap()
            .applied
    );
    assert_eq!(
        order.expire_with_ordinal(expiry, EconomicOrdinalV1(21)),
        Err(OrderErrorV1::ExpiryConflict)
    );
    assert_eq!(order.expire(expiry), Err(OrderErrorV1::ExpiryConflict));
    assert_eq!(
        order.apply_report(
            certified(incremental(3, 3, 1, 24), 30),
            ReportAdmissionV1::Original
        ),
        Err(OrderErrorV1::AfterTerminalBoundary)
    );
    assert_eq!(order, before);
}

#[test]
fn cumulative_source_sequence_cannot_contradict_certified_same_timestamp_order() {
    let mut order = working(ReportModeV1::Cumulative, 10);
    original(&mut order, certified(cumulative(1, 1, 1, 24), 20));
    let before = order.clone();
    assert_eq!(
        order.apply_report(
            certified(cumulative(2, 2, 2, 24), 10),
            ReportAdmissionV1::Original
        ),
        Err(OrderErrorV1::CumulativeTimeRegression)
    );
    assert_eq!(order, before);
    assert_eq!(
        original(&mut order, certified(cumulative(2, 2, 2, 24), 30))
            .quantities
            .filled_delta,
        1
    );
}

#[test]
fn maximum_ordinals_need_no_increment_and_report_capacity_still_errors_atomically() {
    let mut order = SingleOrderV1::new(
        ORDER,
        TASK,
        ReportModeV1::Incremental,
        HistoryLimitsV1 {
            commands: 2,
            accepted_revisions: 1,
            reports: 1,
        },
    )
    .unwrap();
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
        .request(request(2, 20, CommandKindV1::Cancel))
        .unwrap();
    original(
        &mut order,
        certified(incremental(1, 1, 3, 24), u64::MAX - 1),
    );
    order.resolve(certified_accept(2, 24, u64::MAX)).unwrap();
    let before = order.clone();
    let late = certified(
        ExecutionReportV1 {
            times: times(24, 30, 40),
            ..incremental(2, 2, 1, 24)
        },
        0,
    );
    assert_eq!(
        order.apply_report(late, ReportAdmissionV1::Original),
        Err(OrderErrorV1::CapacityExceeded(RetentionKindV1::Reports))
    );
    assert_eq!(order, before);
}

#[test]
fn filled_terminal_retains_certificate_and_rejects_a_causally_later_tied_execution() {
    let mut order = working(ReportModeV1::Incremental, 3);
    original(&mut order, certified(incremental(1, 1, 3, 24), 10));
    let LifecycleV1::Terminal(terminal) = order.lifecycle() else {
        panic!("expected filled close")
    };
    assert_eq!(terminal.economic_ordinal, Some(EconomicOrdinalV1(10)));
    let before = order.clone();
    assert_eq!(
        order.apply_report(
            certified(incremental(2, 2, 1, 24), 20),
            ReportAdmissionV1::Original
        ),
        Err(OrderErrorV1::AfterTerminalBoundary)
    );
    assert_eq!(order, before);
}
