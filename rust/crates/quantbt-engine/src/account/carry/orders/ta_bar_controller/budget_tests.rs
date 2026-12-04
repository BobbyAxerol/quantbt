use super::*;

fn extended(events: Vec<CarryEventV1>, rows: usize) -> CarrySessionV1 {
    session_with_budget(
        events,
        100_000_000_000,
        true,
        FinancialRetentionV1::Audit,
        Some(BarControllerAuditBudgetV2 { maximum_rows: rows }),
    )
}

#[test]
fn v1_and_v2_preserve_money_fills_protection_and_ordered_audit() {
    let tape = vec![
        open(10, 0, 10000, 1, 1000),
        range(11, 0, 10000, 12500, 8500, 10000, 200),
        open(12, BAR_HOUR_NS_V1 as u64, 10000, 0, 800),
    ];
    let mut v1 = session(tape.clone(), 100_000_000_000, true);
    let mut v2 = extended(tape, 131_072);
    let horizon = BAR_HOUR_NS_V1 + BAR_OPEN_DELAY_NS_V1;
    v1.advance_through(horizon).unwrap();
    v2.advance_through(horizon).unwrap();
    assert_eq!(v1.account.state(), v2.account.state());
    assert_eq!(v1.account.postings(), v2.account.postings());
    assert_eq!(
        v1.account.position_postings(),
        v2.account.position_postings()
    );
    let baseline = v1.finish_report_checked().unwrap().bar_controller.unwrap();
    let mut alternate = v2.finish_report_checked().unwrap().bar_controller.unwrap();
    assert_eq!(alternate.audit_budget.take().unwrap().maximum_rows, 131_072);
    assert_eq!(baseline, alternate);
}

#[test]
fn budget_validation_and_conservative_forecast_fail_before_controller_or_money() {
    for limit in [0, BAR_AUDIT_MAXIMUM_V2 + 1, 6] {
        let mut s = extended(
            vec![
                open(10, 0, 10000, 1, 1000),
                range(11, 0, 10000, 12500, 8500, 10000, 1000),
            ],
            limit,
        );
        assert!(s.advance_through(1).is_err());
        assert!(s.bar_controller.is_none());
        assert_eq!(s.account.operation_count(), 0);
        assert_eq!(lots(&s), 0);
    }
    let mut exact = extended(
        vec![
            open(10, 0, 10000, 1, 1000),
            range(11, 0, 10000, 12500, 8500, 10000, 1000),
        ],
        7,
    );
    exact
        .advance_through(BAR_HOUR_NS_V1 + BAR_RANGE_DELAY_NS_V1)
        .unwrap();
    let report = exact
        .finish_report_checked()
        .unwrap()
        .bar_controller
        .unwrap();
    assert_eq!(report.audit.len(), 5);
    assert_eq!(report.audit_dropped, 0);
}

#[test]
fn v2_admits_a_finite_forecast_above_v1_without_changing_v1() {
    let tape = || {
        (0..(BAR_AUDIT_LIMIT_V1 / 5 + 1))
            .map(|n| {
                open(
                    100 + n as u64,
                    n as u64 * BAR_HOUR_NS_V1 as u64,
                    10000,
                    0,
                    0,
                )
            })
            .collect()
    };
    let mut v1 = session(tape(), 100_000_000_000, true);
    assert_eq!(v1.advance_through(1), Err(FinancialErrorV1::Capacity));
    let mut v2 = extended(tape(), 131_072);
    v2.advance_through(1).unwrap();
    assert_eq!(
        v2.bar_controller_snapshot()
            .unwrap()
            .audit_budget
            .unwrap()
            .maximum_rows,
        131_072
    );
    assert_eq!(v2.account.operation_count(), 0);
}

#[test]
fn budget_cannot_be_reconfigured_and_checkpoint_owns_its_audit() {
    let mut s = extended(vec![open(10, 0, 10000, 1, 1000)], 100);
    s.advance_through(BAR_OPEN_DELAY_NS_V1).unwrap();
    let before = s.bar_controller_snapshot().unwrap();
    let mut fork = s.checkpoint().unwrap();
    fork.bar_controller.as_mut().unwrap().audit.clear();
    assert_eq!(s.bar_controller_snapshot().unwrap(), before);
    let attempted = event(
        100,
        BAR_HOUR_NS_V1,
        BAR_HOUR_NS_V1,
        OrderActionV1::ConfigureBarControllerV2 {
            config: before.config.clone(),
            audit_budget: BarControllerAuditBudgetV2 { maximum_rows: 200 },
        },
    );
    let OrderActionV1::ConfigureBarControllerV2 {
        config,
        audit_budget,
    } = (match &attempted.action {
        CarryActionV1::Order(action) => action,
        _ => unreachable!(),
    })
    else {
        unreachable!()
    };
    assert!(
        s.configure_bar_controller_v2(&attempted, config, audit_budget)
            .is_err()
    );
    assert_eq!(s.bar_controller_snapshot().unwrap(), before);
}

#[test]
fn non_audit_v2_is_explicit_and_preserves_actual_position() {
    let mut s = session_with_budget(
        vec![open(10, 0, 10000, 1, 1000)],
        100_000_000_000,
        true,
        FinancialRetentionV1::Compact,
        Some(BarControllerAuditBudgetV2 { maximum_rows: 100 }),
    );
    s.advance_through(BAR_OPEN_DELAY_NS_V1).unwrap();
    let snapshot = s.finish_report_checked().unwrap().bar_controller.unwrap();
    assert_eq!(snapshot.position_lots, 1000);
    assert_eq!(snapshot.audit_dropped, 3);
    assert!(!snapshot.audit_available);
    assert!(snapshot.audit.is_empty());
    assert_eq!(snapshot.audit_budget.unwrap().maximum_rows, 100);
}
