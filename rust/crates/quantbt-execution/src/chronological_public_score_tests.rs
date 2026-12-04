use super::*;

fn commands() -> ChronologicalCommandTapeV1 {
    let mut exit = place(2, Side::Sell, 1.0);
    exit.reduce_only = true;
    tape(&[&[], &[(place(1, Side::Buy, 1.0), None)], &[(exit, None)]])
}

#[test]
fn optional_policy_changes_request_identity_without_changing_template_or_execution() {
    let prepared = template(&[[100.0; 4]; 3], ModeledPathV1::OHLC);
    let base =
        NativeChronologicalRequestV2::new(Arc::clone(&prepared), commands(), audit_requirements())
            .unwrap();
    let original = base.fingerprint();
    assert!(base.public_event_score_plan().is_none());
    let plan = NativePublicEventScorePlanV1::new(&prepared, 365).unwrap();
    assert_eq!(plan.template_fingerprint(), prepared.fingerprint());
    let selected = base.clone().with_public_event_score_plan(plan).unwrap();
    assert_ne!(selected.fingerprint(), original);
    assert_eq!(base.fingerprint(), original);
    let old = base.execute().unwrap();
    let new = selected.execute().unwrap();
    assert_eq!(old.output, new.output);
    assert!(old.public_event_score.is_none());
    let score = new.public_event_score.unwrap();
    close(score.metrics.final_equity, 999.92);
    close(score.metrics.cagr_pct, 0.0); // Public pandas elapsed duration is zero at20ns.
    assert_eq!(new.score().fill_count, 2);
    assert_eq!(score.metrics.num_trades, 3); // Distinct historical activity convention.
    assert_eq!(score.work.completed_marks, 3);
    assert_eq!(score.work.selected_population, Some("bar_returns"));
}

#[test]
fn policy_annualization_identity_and_invalid_conventions_are_explicit() {
    let prepared = template(&[[100.0; 4]; 3], ModeledPathV1::OHLC);
    let base =
        NativeChronologicalRequestV2::new(Arc::clone(&prepared), commands(), audit_requirements())
            .unwrap();
    let a = base
        .clone()
        .with_public_event_score_plan(NativePublicEventScorePlanV1::new(&prepared, 365).unwrap())
        .unwrap();
    let b = base
        .with_public_event_score_plan(NativePublicEventScorePlanV1::new(&prepared, 252).unwrap())
        .unwrap();
    assert_ne!(a.fingerprint(), b.fingerprint());
    assert_eq!(a.template().fingerprint(), b.template().fingerprint());
    assert!(NativePublicEventScorePlanV1::new(&prepared, 0).is_err());
    assert!(NativePublicEventScorePlanV1::new(&prepared, -1).is_err());
}

#[test]
fn same_content_different_source_and_wrong_window_policy_reject_before_account() {
    let first = template(&[[100.0; 4]; 3], ModeledPathV1::OHLC);
    let other = template(&[[100.0; 4]; 3], ModeledPathV1::OHLC);
    assert_eq!(first.fingerprint(), other.fingerprint());
    let plan = NativePublicEventScorePlanV1::new(&first, 365).unwrap();
    let second =
        NativeChronologicalRequestV2::new(other, commands(), audit_requirements()).unwrap();
    assert!(second.with_public_event_score_plan(plan).is_err());
    let larger = template(&[[100.0; 4]; 4], ModeledPathV1::OHLC);
    let plan = NativePublicEventScorePlanV1::new(&larger, 365).unwrap();
    let local = Arc::new(larger.window(1, 4).unwrap());
    let request =
        NativeChronologicalRequestV2::new(local, commands(), audit_requirements()).unwrap();
    assert!(request.with_public_event_score_plan(plan).is_err());
}

#[test]
fn score_and_audit_have_identical_finance_and_public_metric_snapshots() {
    let prepared = template(&[[100.0; 4]; 3], ModeledPathV1::OHLC);
    let plan = NativePublicEventScorePlanV1::new(&prepared, 365).unwrap();
    let score = NativeChronologicalRequestV2::new(
        Arc::clone(&prepared),
        commands(),
        OutputRequirementsV1::resolve(StaticOutputProfile::Score),
    )
    .unwrap()
    .with_public_event_score_plan(plan.clone())
    .unwrap()
    .execute()
    .unwrap();
    let audit = NativeChronologicalRequestV2::new(prepared, commands(), audit_requirements())
        .unwrap()
        .with_public_event_score_plan(plan)
        .unwrap()
        .execute()
        .unwrap();
    assert_eq!(score.score(), audit.score());
    assert_eq!(score.public_event_score, audit.public_event_score);
    assert!(matches!(
        score.output.accounting,
        NativeExecutionOutputV1::Score(_)
    ));
}

#[test]
fn reused_policy_and_explicit_runner_reset_do_not_share_account_or_reducer_state() {
    let prepared = template(&[[100.0; 4]; 3], ModeledPathV1::OHLC);
    let plan = NativePublicEventScorePlanV1::new(&prepared, 365).unwrap();
    let request = NativeChronologicalRequestV2::new(prepared, commands(), audit_requirements())
        .unwrap()
        .with_public_event_score_plan(plan)
        .unwrap();
    let mut runner = request.new_runner().unwrap();
    let first = runner.execute(&request).unwrap();
    assert!(runner.execute(&request).is_err());
    runner.reset_account_and_orders();
    let reset = runner.execute(&request).unwrap();
    assert_eq!(first, reset);
    assert_eq!(request.execute().unwrap(), first);
}

#[test]
fn prepared_policy_uses_local_window_calendar_not_full_parent_calendar() {
    let parent = template(&[[100.0; 4]; 5], ModeledPathV1::OHLC);
    let local = Arc::new(parent.window(1, 4).unwrap());
    let plan = NativePublicEventScorePlanV1::new(&local, 365).unwrap();
    assert_eq!(plan.policy().bars(), 3);
    assert_eq!(
        (plan.policy().first_ns(), plan.policy().last_ns()),
        (20, 40)
    );
    let request = NativeChronologicalRequestV2::new(local, commands(), audit_requirements())
        .unwrap()
        .with_public_event_score_plan(plan)
        .unwrap();
    let result = request.execute().unwrap();
    close(result.score().final_equity, 999.92);
    assert_eq!(result.public_event_score.unwrap().work.completed_marks, 3);
}

#[test]
fn liquidated_account_keeps_all_later_zero_equity_marks_without_changing_finance() {
    const DAY: i64 = 86_400_000_000_000;
    let mut data = market(&[[100.0; 4], [100.0; 4], [40.0; 4], [40.0; 4]]);
    data.timestamps_ns = (1..=4).map(|day| day * DAY).collect();
    let prepared = prepare(
        Arc::new(data),
        (0..4).map(|day| day * DAY).collect(),
        ModeledPathV1::OHLC,
    );
    let commands = tape(&[&[], &[(place(1, Side::Buy, 19.0), None)], &[], &[]]);
    let base =
        NativeChronologicalRequestV2::new(Arc::clone(&prepared), commands, audit_requirements())
            .unwrap();
    let enabled = base
        .clone()
        .with_public_event_score_plan(NativePublicEventScorePlanV1::new(&prepared, 365).unwrap())
        .unwrap();
    let control = base.execute().unwrap();
    let result = enabled.execute().unwrap();
    assert_eq!(control.output, result.output);
    assert!(result.score().liquidated);
    close(result.score().final_equity, 0.0);
    let public = result.public_event_score.unwrap();
    close(public.metrics.final_equity, 0.0);
    close(public.metrics.cagr_pct, -100.0);
    close(public.metrics.max_drawdown_pct, 100.0);
    assert_eq!(public.work.completed_marks, 4);
    assert_eq!(public.work.daily_samples, 3);
    assert_eq!(public.work.selected_samples, Some(3));
    assert_eq!(
        audit(&result).compact.paths.equity,
        [1000.0, 999.24, 0.0, 0.0]
    );
}

#[test]
fn enabled_score_does_not_bypass_preflight_or_consume_the_runner_on_wrong_request() {
    let prepared = template(&[[100.0; 4]; 3], ModeledPathV1::OHLC);
    let valid =
        NativeChronologicalRequestV2::new(Arc::clone(&prepared), commands(), audit_requirements())
            .unwrap()
            .with_public_event_score_plan(
                NativePublicEventScorePlanV1::new(&prepared, 365).unwrap(),
            )
            .unwrap();
    let other = template(&[[101.0; 4]; 3], ModeledPathV1::OHLC);
    let wrong =
        NativeChronologicalRequestV2::new(Arc::clone(&other), commands(), audit_requirements())
            .unwrap()
            .with_public_event_score_plan(NativePublicEventScorePlanV1::new(&other, 365).unwrap())
            .unwrap();
    let mut runner = valid.new_runner().unwrap();
    assert!(runner.execute(&wrong).is_err());
    let actual = runner.execute(&valid).unwrap();
    assert_eq!(actual, valid.execute().unwrap());
}
