//! Hand-calculated quantity/correction oracles; intentionally unrun by author.
use super::test_support::*;
use super::*;

#[test]
fn cumulative_one_two_three_three_is_three_not_nine() {
    let mut order = working(ReportModeV1::Cumulative, 10);
    for (id, quantity, delta) in [(1, 1, 1), (2, 2, 1), (3, 3, 1), (4, 3, 0)] {
        let effect = original(&mut order, cumulative(id, id, quantity, 10));
        assert_eq!(effect.quantities.filled_delta, delta);
    }
    assert_eq!(order.quantities().filled, 3);
    assert_eq!(order.quantities().leaves, 7);
    assert_eq!(order.report_history().len(), 4);
    let before = order.clone();
    assert!(
        !original(&mut order, cumulative(2, 2, 2, 10))
            .quantities
            .applied
    );
    assert_eq!(order, before);
}

#[test]
fn exact_report_retry_is_distinct_from_conflicting_id_and_unauthorized_fill_change() {
    let mut order = working(ReportModeV1::Incremental, 10);
    let first = incremental(1, 7, 3, 2);
    original(&mut order, first);
    let before = order.clone();
    assert!(!original(&mut order, first).quantities.applied);
    assert_eq!(
        order.apply_report(
            ExecutionReportV1 {
                value: ExecutionValueV1::Incremental {
                    fill: FillIdV1(7),
                    quantity: 4,
                    price_count: 10
                },
                ..first
            },
            ReportAdmissionV1::Original
        ),
        Err(OrderErrorV1::ReportConflict(ReportIdV1(1)))
    );
    assert_eq!(
        order.apply_report(
            ExecutionReportV1 {
                id: ReportIdV1(2),
                revision: ReportRevisionV1(1),
                ..first
            },
            ReportAdmissionV1::Original
        ),
        Err(OrderErrorV1::CorrectionRequired)
    );
    assert_eq!(order, before);
}

#[test]
fn price_only_correction_has_zero_quantity_delta_but_returns_both_financial_facts() {
    let mut order = working(ReportModeV1::Incremental, 10);
    let first = incremental(1, 7, 3, 2);
    original(&mut order, first);
    let corrected = ExecutionReportV1 {
        id: ReportIdV1(2),
        revision: ReportRevisionV1(4),
        times: times(2, 5, 8),
        value: ExecutionValueV1::Incremental {
            fill: FillIdV1(7),
            quantity: 3,
            price_count: 11,
        },
        ..first
    };
    let effect = order.apply_report(corrected, correction(1)).unwrap();
    assert_eq!(effect.quantities.filled_delta, 0);
    assert!(effect.quantities.applied);
    assert_eq!(effect.previous, Some(first));
    assert_eq!(effect.current, corrected);
    assert_eq!(order.report_history().len(), 2);
    let reduced = ExecutionReportV1 {
        id: ReportIdV1(3),
        revision: ReportRevisionV1(5),
        times: times(2, 9, 10),
        value: ExecutionValueV1::Incremental {
            fill: FillIdV1(7),
            quantity: 1,
            price_count: 11,
        },
        ..corrected
    };
    assert_eq!(
        order
            .apply_report(reduced, correction(2))
            .unwrap()
            .quantities
            .filled_delta,
        -2
    );
    assert_eq!(
        (order.quantities().filled, order.quantities().working),
        (1, 9)
    );
    let before = order.clone();
    assert!(!original(&mut order, first).quantities.applied);
    assert!(
        !order
            .apply_report(corrected, correction(1))
            .unwrap()
            .quantities
            .applied
    );
    assert_eq!(order, before);
}

#[test]
fn correction_requires_latest_target_same_key_same_execution_time_and_increasing_revision() {
    let mut order = working(ReportModeV1::Incremental, 10);
    let first = incremental(1, 7, 3, 2);
    original(&mut order, first);
    let candidate = ExecutionReportV1 {
        id: ReportIdV1(2),
        revision: ReportRevisionV1(1),
        times: times(2, 5, 7),
        ..first
    };
    let before = order.clone();
    assert_eq!(
        order.apply_report(candidate, correction(99)),
        Err(OrderErrorV1::UnknownCorrectionTarget(ReportIdV1(99)))
    );
    assert_eq!(
        order.apply_report(
            ExecutionReportV1 {
                revision: ReportRevisionV1(0),
                ..candidate
            },
            correction(1)
        ),
        Err(OrderErrorV1::NonIncreasingCorrectionRevision)
    );
    assert_eq!(
        order.apply_report(
            ExecutionReportV1 {
                times: times(3, 5, 7),
                ..candidate
            },
            correction(1)
        ),
        Err(OrderErrorV1::InvalidCorrection)
    );
    assert_eq!(
        order.apply_report(
            ExecutionReportV1 {
                value: ExecutionValueV1::Incremental {
                    fill: FillIdV1(8),
                    quantity: 3,
                    price_count: 10
                },
                ..candidate
            },
            correction(1)
        ),
        Err(OrderErrorV1::InvalidCorrection)
    );
    assert_eq!(order, before);
    order.apply_report(candidate, correction(1)).unwrap();
    let before = order.clone();
    assert_eq!(
        order.apply_report(
            ExecutionReportV1 {
                id: ReportIdV1(3),
                revision: ReportRevisionV1(2),
                ..candidate
            },
            correction(1)
        ),
        Err(OrderErrorV1::InvalidCorrection)
    );
    assert_eq!(order, before);
}

#[test]
fn trade_bust_preserves_closing_fact_but_not_false_completion_or_working_reserve() {
    let mut order = working(ReportModeV1::Incremental, 3);
    let first = incremental(1, 7, 3, 2);
    original(&mut order, first);
    let terminal = order.lifecycle();
    assert!(order.quantities().is_complete());
    let busted = ExecutionReportV1 {
        id: ReportIdV1(2),
        revision: ReportRevisionV1(1),
        times: times(2, 8, 10),
        value: ExecutionValueV1::Incremental {
            fill: FillIdV1(7),
            quantity: 0,
            price_count: 10,
        },
        ..first
    };
    let result = order.apply_report(busted, correction(1)).unwrap();
    assert_eq!(result.quantities.filled_delta, -3);
    assert_eq!(order.lifecycle(), terminal);
    assert!(!order.quantities().is_complete());
    assert_eq!(
        (
            order.quantities().filled,
            order.quantities().working,
            order.quantities().terminal_remainder
        ),
        (0, 0, 3)
    );
}

#[test]
fn cumulative_out_of_order_snapshot_and_authorized_latest_correction_use_source_sequence() {
    let mut order = working(ReportModeV1::Cumulative, 10);
    original(&mut order, cumulative(1, 1, 1, 2));
    let third = cumulative(3, 3, 3, 4);
    original(&mut order, third);
    let second = ExecutionReportV1 {
        times: times(3, 6, 8),
        ..cumulative(2, 2, 2, 3)
    };
    assert_eq!(original(&mut order, second).quantities.filled_delta, 0);
    assert_eq!(order.quantities().filled, 3);
    let before = order.clone();
    assert_eq!(
        order.apply_report(cumulative(4, 4, 2, 5), ReportAdmissionV1::Original),
        Err(OrderErrorV1::CumulativeRegression)
    );
    assert_eq!(order, before);
    let revised_third = ExecutionReportV1 {
        id: ReportIdV1(5),
        revision: ReportRevisionV1(1),
        times: times(4, 9, 12),
        value: ExecutionValueV1::Cumulative {
            sequence: 3,
            quantity: 2,
        },
        ..third
    };
    assert_eq!(
        order
            .apply_report(revised_third, correction(3))
            .unwrap()
            .quantities
            .filled_delta,
        -1
    );
    assert_eq!(order.quantities().filled, 2);
    let before = order.clone();
    let revised_first = ExecutionReportV1 {
        id: ReportIdV1(6),
        revision: ReportRevisionV1(1),
        times: times(2, 10, 13),
        value: ExecutionValueV1::Cumulative {
            sequence: 1,
            quantity: 3,
        },
        ..cumulative(1, 1, 1, 2)
    };
    assert_eq!(
        order.apply_report(revised_first, correction(1)),
        Err(OrderErrorV1::CumulativeRegression)
    );
    assert_eq!(order, before);
}

#[test]
fn old_revision_late_execution_is_valid_only_before_its_successor_effective_time() {
    let mut order = working(ReportModeV1::Incremental, 10);
    order
        .request(request(
            2,
            4,
            CommandKindV1::Amend {
                revision: OrderRevisionIdV1(102),
                terms: terms(8, 10),
            },
        ))
        .unwrap();
    order.resolve(accept(2, 5)).unwrap();
    let late = ExecutionReportV1 {
        times: times(3, 7, 9),
        ..incremental(1, 1, 3, 3)
    };
    original(&mut order, late);
    assert_eq!(
        (order.quantities().filled, order.quantities().leaves),
        (3, 5)
    );
    let before = order.clone();
    assert_eq!(
        order.apply_report(incremental(2, 2, 1, 5), ReportAdmissionV1::Original),
        Err(OrderErrorV1::ReportOutsideRevision)
    );
    assert_eq!(order, before);
    let revised = ExecutionReportV1 {
        order_revision: OrderRevisionIdV1(102),
        ..incremental(2, 2, 1, 5)
    };
    original(&mut order, revised);
    assert_eq!(order.quantities().filled, 4);
}

#[test]
fn mixing_report_modes_and_inventing_unknown_revision_are_explicit_errors() {
    let mut order = working(ReportModeV1::Incremental, 10);
    let before = order.clone();
    assert_eq!(
        order.apply_report(cumulative(1, 1, 3, 2), ReportAdmissionV1::Original),
        Err(OrderErrorV1::ReportModeMismatch)
    );
    assert_eq!(
        order.apply_report(
            ExecutionReportV1 {
                order_revision: OrderRevisionIdV1(999),
                ..incremental(1, 1, 3, 2)
            },
            ReportAdmissionV1::Original
        ),
        Err(OrderErrorV1::UnknownRevision(OrderRevisionIdV1(999)))
    );
    assert_eq!(order, before);
    let mut cumulative_order = working(ReportModeV1::Cumulative, 10);
    assert_eq!(
        cumulative_order.apply_report(incremental(1, 1, 3, 2), ReportAdmissionV1::Original),
        Err(OrderErrorV1::ReportModeMismatch)
    );
}

#[test]
fn a_terminal_cancel_can_be_economically_fully_filled_by_late_reports() {
    let mut order = working(ReportModeV1::Incremental, 10);
    original(&mut order, incremental(1, 1, 3, 2));
    order.request(request(2, 3, CommandKindV1::Cancel)).unwrap();
    order.resolve(accept(2, 5)).unwrap();
    let terminal = order.lifecycle();
    original(
        &mut order,
        ExecutionReportV1 {
            times: times(4, 8, 10),
            ..incremental(2, 2, 7, 4)
        },
    );
    assert_eq!(order.lifecycle(), terminal);
    assert!(order.quantities().is_complete());
    assert_eq!(
        (
            order.quantities().leaves,
            order.quantities().working,
            order.quantities().terminal_remainder
        ),
        (0, 0, 0)
    );
}

#[test]
fn execution_and_knowledge_clocks_are_not_interchangeable() {
    let mut order = working(ReportModeV1::Incremental, 10);
    let before = order.clone();
    for bad_times in [times(3, 2, 4), times(2, 4, 3)] {
        assert_eq!(
            order.apply_report(
                ExecutionReportV1 {
                    times: bad_times,
                    ..incremental(1, 1, 3, 2)
                },
                ReportAdmissionV1::Original
            ),
            Err(OrderErrorV1::InvalidTimes)
        );
    }
    assert_eq!(
        order.apply_report(incremental(1, 1, 3, 0), ReportAdmissionV1::Original),
        Err(OrderErrorV1::ReportOutsideRevision)
    );
    assert_eq!(order, before);
    let report = ExecutionReportV1 {
        times: times(2, 4, 8),
        ..incremental(1, 1, 3, 2)
    };
    original(&mut order, report);
    assert_eq!(order.report_history()[0].report.times, times(2, 4, 8));
}

#[test]
fn delayed_reports_obey_even_an_intervening_revision_without_any_fills() {
    for mode in [ReportModeV1::Incremental, ReportModeV1::Cumulative] {
        let mut order = working(mode, 6);
        for (id, revision, total) in [(2, 800, 2), (3, 4, 7)] {
            order
                .request(request(
                    id,
                    2 * id as i64,
                    CommandKindV1::Amend {
                        revision: OrderRevisionIdV1(revision),
                        terms: terms(total, 10),
                    },
                ))
                .unwrap();
            order.resolve(accept(id, 2 * id as i64 + 1)).unwrap();
        }
        let before = order.clone();
        let mut report = match mode {
            ReportModeV1::Incremental => incremental(1, 1, 3, 2),
            ReportModeV1::Cumulative => cumulative(1, 1, 3, 2),
        };
        report.times = times(2, 9, 12);
        assert_eq!(
            order.apply_report(report, ReportAdmissionV1::Original),
            Err(OrderErrorV1::Overfill {
                accepted: 2,
                reported: 3
            })
        );
        assert_eq!(order, before);
    }
}

#[test]
fn completion_uses_last_economic_fill_and_keeps_packet_knowledge() {
    let mut order = working(ReportModeV1::Incremental, 5);
    let mut recent = incremental(1, 1, 1, 9);
    recent.economic_ordinal = Some(EconomicOrdinalV1(30));
    original(&mut order, recent);
    let mut late = incremental(2, 2, 4, 9);
    late.times = times(9, 12, 14);
    late.economic_ordinal = Some(EconomicOrdinalV1(10));
    original(&mut order, late);
    let LifecycleV1::Terminal(end) = order.lifecycle() else {
        panic!("expected terminal")
    };
    assert_eq!(end.times, times(9, 12, 14));
    assert_eq!(end.economic_ordinal, recent.economic_ordinal);
    let revised = ExecutionReportV1 {
        id: ReportIdV1(3),
        revision: ReportRevisionV1(1),
        times: times(9, 15, 17),
        ..recent
    };
    assert_eq!(
        order
            .apply_report(revised, correction(1))
            .unwrap()
            .quantities
            .filled_delta,
        0
    );
    assert_eq!(order.lifecycle(), LifecycleV1::Terminal(end));
}

#[test]
fn voided_fill_is_not_the_last_execution_of_a_later_completion() {
    let mut order = working(ReportModeV1::Incremental, 5);
    original(&mut order, incremental(1, 1, 1, 3));
    original(&mut order, incremental(2, 2, 2, 10));
    let bust = ExecutionReportV1 {
        revision: ReportRevisionV1(1),
        times: times(10, 11, 12),
        ..incremental(3, 2, 0, 10)
    };
    order.apply_report(bust, correction(2)).unwrap();
    let late = ExecutionReportV1 {
        times: times(7, 13, 14),
        ..incremental(4, 3, 4, 7)
    };
    original(&mut order, late);
    let LifecycleV1::Terminal(end) = order.lifecycle() else {
        panic!("expected terminal")
    };
    assert_eq!(end.times, times(7, 13, 14));
}

#[test]
fn pre_close_confirmation_does_not_pin_a_canceled_or_expired_total() {
    for cancel in [true, false] {
        let mut order = working(ReportModeV1::Cumulative, 4);
        let fill = cumulative(1, 10, 1, 2);
        original(&mut order, fill);
        if cancel {
            order.request(request(2, 3, CommandKindV1::Cancel)).unwrap();
            order.resolve(accept(2, 5)).unwrap();
        } else {
            order.expire(times(5, 5, 5)).unwrap();
        }
        let terminal = order.lifecycle();
        for (time, total) in [(5, 1), (6, 1), (4, 2), (4, 0)] {
            let invalid = ExecutionReportV1 {
                times: times(time, 8, 10),
                ..cumulative(2, 20, total, time)
            };
            let before = order.clone();
            assert!(!order.confirms_cumulative_total(&invalid));
            assert!(
                order
                    .apply_report(invalid, ReportAdmissionV1::CumulativeConfirmation)
                    .is_err()
            );
            assert_eq!(order, before);
        }
        let notice = ExecutionReportV1 {
            times: times(4, 8, 10),
            ..cumulative(2, 20, 1, 4)
        };
        assert!(order.confirms_cumulative_total(&notice));
        let effect = order
            .apply_report(notice, ReportAdmissionV1::CumulativeConfirmation)
            .unwrap();
        assert_eq!(effect.quantities.filled_delta, 0);
        let corrected = ExecutionReportV1 {
            revision: ReportRevisionV1(1),
            times: times(2, 9, 11),
            ..cumulative(3, 10, 3, 2)
        };
        let impact = order
            .apply_report(
                corrected,
                ReportAdmissionV1::AuthorizedCorrection { previous: fill.id },
            )
            .unwrap();
        assert_eq!(impact.quantities.filled_delta, 2);
        assert_eq!(order.quantities().terminal_remainder, 1);
        assert_eq!(order.lifecycle(), terminal);
    }
}
