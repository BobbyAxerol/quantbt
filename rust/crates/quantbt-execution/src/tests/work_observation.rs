use super::*;
use quantbt_domain::execution_work::{ExecutionWorkRouteV1, ExecutionWorkStatusV1};

fn compare(request: &NativeExecutionRequestV1, commands: u64, fills: u64) {
    let expected = request.execute().unwrap();
    let mut probe = ExecutionWorkProbeV1::new();
    let actual = request.execute_observed(&mut probe).unwrap();
    assert_eq!(
        expected.header_v2.terminal_fingerprint,
        actual.header_v2.terminal_fingerprint
    );
    assert_eq!(expected.request_version, actual.request_version);
    assert_eq!(expected.protocol_version, actual.protocol_version);
    assert_eq!(expected.request_fingerprint, actual.request_fingerprint);
    assert_eq!(expected.template_fingerprint, actual.template_fingerprint);
    assert_eq!(expected.workload_kind, actual.workload_kind);
    assert_eq!(expected.output_profile, actual.output_profile);
    assert_eq!(expected.command_count, actual.command_count);
    assert_eq!(expected.bar_count, actual.bar_count);
    assert_eq!(expected.execution_generation, actual.execution_generation);
    assert_eq!(expected.runner_run_count, actual.runner_run_count);
    assert_eq!(expected.header_v2, actual.header_v2);
    assert_eq!(
        format!("{:?}", expected.output),
        format!("{:?}", actual.output)
    );
    assert_eq!(
        format!("{:?}", expected.workload_audit),
        format!("{:?}", actual.workload_audit)
    );
    let work = probe.snapshot();
    assert_eq!(work.route, Some(ExecutionWorkRouteV1::GenericExecution));
    assert_eq!(
        work.scoring_unit,
        Some(ExecutionWorkRouteV1::GenericExecution.scoring_unit())
    );
    assert_eq!(work.request_fingerprint, request.fingerprint());
    assert_eq!(work.status, ExecutionWorkStatusV1::Complete);
    assert_eq!(work.account_starts, Some(1));
    assert_eq!(work.entered_scoring_bars, Some(4));
    assert_eq!(work.scored_bars, Some(4));
    assert_eq!(work.opening_baseline_observations, Some(1));
    assert_eq!(work.commands, Some(commands));
    assert_eq!(work.fills, Some(fills));
    assert!(work.capture_complete);
    assert!(request.execute_observed(&mut probe).is_err());
    assert_eq!(probe.snapshot(), work);
}

#[test]
fn static_request_observer_keeps_every_profile_and_truncated_audit_identical() {
    for profile in [
        NativeOutputProfileV1::Score,
        NativeOutputProfileV1::Compact,
        NativeOutputProfileV1::Audit,
    ] {
        let request = request(profile);
        compare(&request, 2, 2);
        if profile == NativeOutputProfileV1::Audit {
            compare(&request.with_audit_detail_limit(0).unwrap(), 2, 2);
        }
    }
}

#[test]
fn dynamic_request_and_reused_runner_keep_independent_native_work() {
    let template = Arc::new(
        NativeExecutionTemplateV1::new(
            market(),
            instruments(),
            account(),
            ExecutionContractV1::new(CONTRACT_EVENT_LIFECYCLE_V2_NEXT_BAR_CLOSE).unwrap(),
        )
        .unwrap(),
    );
    let request = NativeExecutionRequestV1::from_template_portfolio_target_market(
        template,
        NativeOutputProfileV1::Audit,
        vec![0.0, 1.0, -1.0, 0.0],
        vec![true; 4],
        vec![false; 4],
        vec![0.0],
        vec![0.0],
        1000,
    )
    .unwrap();
    compare(&request, 3, 3);
    let mut runner = request.new_runner().unwrap();
    let mut first = ExecutionWorkProbeV1::new();
    let one = runner
        .execute_request_observed(&request, &mut first)
        .unwrap();
    let frozen = first.snapshot();
    let generation = runner.generation();
    assert!(
        runner
            .execute_request_observed(&request, &mut first)
            .is_err()
    );
    assert_eq!(runner.generation(), generation);
    runner.reset_account_and_orders().unwrap();
    let mut second = ExecutionWorkProbeV1::new();
    let two = runner
        .execute_request_observed(&request, &mut second)
        .unwrap();
    assert_eq!(
        one.header_v2.terminal_fingerprint,
        two.header_v2.terminal_fingerprint
    );
    assert_eq!(first.snapshot(), frozen);
    assert_eq!(second.snapshot(), frozen);
}
