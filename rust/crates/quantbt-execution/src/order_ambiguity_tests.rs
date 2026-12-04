//! Authored source witnesses; execution belongs to the parent qualification lane.

use super::super::*;
use super::*;
use quantbt_domain::OrderCommandV5;
use quantbt_domain::enums::{ActivationPolicy, Side, TimeInForce};
use quantbt_domain::ids::ExternalOrderId;

fn request(profile: NativeOutputProfileV1) -> NativeExecutionRequestV1 {
    let market = Arc::new(
        FullMarketData::new(
            vec![10, 20, 30, 40],
            vec![100.0; 4],
            vec![110.0; 4],
            vec![90.0; 4],
            vec![100.0; 4],
            vec![10.0; 4],
            vec![0.0; 4],
            vec![false; 4],
            1,
        )
        .unwrap(),
    );
    let commands = [i64::MIN, i64::MAX]
        .into_iter()
        .enumerate()
        .map(|(index, id)| OrderCommandV5 {
            action: CommandAction::Place,
            symbol: Some(SymbolId(0)),
            side: Some(Side::Buy),
            order_type: Some(OrderType::StopLimit),
            tif: Some(TimeInForce::Gtc),
            reduce_only: false,
            external_id: ExternalOrderId(id),
            target_id: ExternalOrderId(-1),
            parent_id: ExternalOrderId(-1),
            group_id: -1,
            oco_id: -1,
            activation: Some(ActivationPolicy::Immediate),
            command_index: index as u32,
            qty: 1.0,
            limit_price: 104.0,
            stop_price: 105.0,
            expire_bar: None,
        })
        .collect();
    NativeExecutionRequestV1::new(
        market,
        InstrumentTableV1::sequential(vec![1.0], vec![5.0], vec![0.001]).unwrap(),
        AccountModelV1::new(10_000.0, 0.005, 0.0, false).unwrap(),
        ExecutionContractV1::new(CONTRACT_EVENT_LIFECYCLE_V3_NEXT_OPEN).unwrap(),
        profile,
        WorkloadPayloadV1::CommandTape(CommandTapeV5::new(vec![0, 0, 2, 2, 2], commands).unwrap()),
    )
    .unwrap()
}

#[test]
fn none_fingerprint_is_exact_legacy_preimage_and_active_limit_is_versioned() {
    for profile in [
        NativeOutputProfileV1::Score,
        NativeOutputProfileV1::Compact,
        NativeOutputProfileV1::Audit,
    ] {
        let plain = request(profile);
        let legacy = fingerprint_request(
            &plain.template,
            plain.output,
            plain.audit_detail_row_limit,
            &plain.workload,
        );
        assert_eq!(plain.order_ambiguity_capture_limit(), None);
        assert_eq!(plain.fingerprint(), legacy);
        let active = plain.clone().with_order_ambiguity_capture(4).unwrap();
        assert_eq!(active.order_ambiguity_capture_limit(), Some(4));
        assert_eq!(active.fingerprint(), fingerprint(legacy, Some(4)));
        assert_ne!(active.fingerprint(), legacy);
        assert_eq!(plain.fingerprint(), legacy);
        assert_eq!(active.template.fingerprint(), plain.template.fingerprint());
        assert_eq!(active.command_count(), plain.command_count());
        let changed = active.clone().with_order_ambiguity_capture(5).unwrap();
        assert_ne!(changed.fingerprint(), active.fingerprint());
        assert_eq!(
            active
                .clone()
                .with_order_ambiguity_capture(4)
                .unwrap()
                .fingerprint(),
            active.fingerprint()
        );
        if profile == NativeOutputProfileV1::Audit {
            let first = active.with_audit_detail_limit(0).unwrap();
            let second = plain
                .with_audit_detail_limit(0)
                .unwrap()
                .with_order_ambiguity_capture(4)
                .unwrap();
            assert_eq!(first.fingerprint(), second.fingerprint());
        }
    }
}

#[test]
fn observer_bounds_and_unbridged_ir_reject_without_an_account() {
    let plain = request(NativeOutputProfileV1::Score);
    for limit in [0, ORDER_AMBIGUITY_RECORD_LIMIT_V1 + 1, usize::MAX] {
        assert!(plain.clone().with_order_ambiguity_capture(limit).is_err());
    }
    assert!(
        plain
            .clone()
            .with_order_ambiguity_capture(ORDER_AMBIGUITY_RECORD_LIMIT_V1)
            .is_ok()
    );
    use quantbt_strategy_ir::{
        ProgramLimits, STRATEGY_IR_VERSION, StrategyKind, StrategyParameters,
    };
    let program = StrategyProgram::new(
        STRATEGY_IR_VERSION,
        StrategyKind::GridLevel,
        SymbolId(0),
        StrategyParameters {
            quantity: 0.5,
            threshold: 0.0,
            take_profit_pct: 0.0,
            stop_loss_pct: 0.0,
            dca_period: 1,
            max_levels: 1,
        },
        ProgramLimits::default(),
    )
    .unwrap();
    let ir = NativeExecutionRequestV1::from_strategy_ir_template(
        plain.template.clone(),
        NativeOutputProfileV1::Score,
        program,
        vec![0.0, 1.0, 2.0, 0.0],
        None,
    )
    .unwrap();
    assert!(
        ir.clone()
            .with_order_ambiguity_capture(4)
            .err()
            .unwrap()
            .contains("not bridged")
    );
    let mut runner = plain.new_runner().unwrap();
    let mut unbridged = ir;
    unbridged.order_ambiguity_capture_limit = Some(4);
    let generation = runner.generation();
    assert!(runner.execute_request(&unbridged).is_err());
    assert_eq!(runner.generation(), generation);
    assert_eq!(runner.session.session_reset_count(), 0);
    assert_eq!(runner.session.equity, runner.session.initial_capital);
    assert!(runner.order_ambiguity_snapshot().is_err());
}

#[test]
fn mixed_capture_requests_reset_the_same_owner_without_history_leakage() {
    for profile in [
        NativeOutputProfileV1::Score,
        NativeOutputProfileV1::Compact,
        NativeOutputProfileV1::Audit,
    ] {
        let plain = request(profile);
        let active = plain.clone().with_order_ambiguity_capture(4).unwrap();
        let changed = plain.clone().with_order_ambiguity_capture(8).unwrap();
        let mut runner = plain.new_runner().unwrap();
        let owner = &runner.session as *const FullSession;
        assert!(runner.order_ambiguity_snapshot().is_err());
        let baseline = runner.execute_request(&plain).unwrap();
        assert_eq!(runner.order_ambiguity_snapshot().unwrap(), None);
        let observed = runner.execute_request(&active).unwrap();
        assert_eq!(baseline.output.score(), observed.output.score());
        assert_eq!(
            baseline.header_v2.terminal_fingerprint,
            observed.header_v2.terminal_fingerprint
        );
        let retained = runner.order_ambiguity_snapshot().unwrap().unwrap();
        assert_eq!(
            (retained.limit, retained.executed_end_bar, retained.complete),
            (4, 4, true)
        );
        assert_eq!(
            retained
                .records
                .iter()
                .map(|row| (row.sequence, row.order_id))
                .collect::<Vec<_>>(),
            vec![(0, i64::MIN), (1, i64::MAX)]
        );
        assert_eq!(retained.records[0].first_bar, Some(1));
        runner.execute_request(&plain).unwrap();
        assert_eq!(runner.order_ambiguity_snapshot().unwrap(), None);
        assert_eq!(runner.session.order_ambiguity_snapshot().unwrap(), None);
        runner.execute_request(&changed).unwrap();
        let next = runner.order_ambiguity_snapshot().unwrap().unwrap();
        assert_eq!(next.limit, 8);
        assert_eq!(next.records, retained.records);
        assert_eq!(&runner.session as *const FullSession, owner);
        runner.reset_account_and_orders().unwrap();
        assert!(runner.order_ambiguity_snapshot().is_err());
        runner.execute_workload(profile, &plain.workload).unwrap();
        assert_eq!(runner.order_ambiguity_snapshot().unwrap(), None);
        drop(runner);
        assert_eq!(retained.limit, 4);
        assert_eq!(retained.records.len(), 2);
    }
}

#[test]
fn failed_capacity_and_preflight_never_expose_previous_committed_snapshot() {
    let plain = request(NativeOutputProfileV1::Score);
    let active = plain.clone().with_order_ambiguity_capture(4).unwrap();
    let short = plain.clone().with_order_ambiguity_capture(1).unwrap();
    let mut runner = plain.new_runner().unwrap();
    runner.execute_request(&active).unwrap();
    let detached = runner.order_ambiguity_snapshot().unwrap().unwrap();
    assert!(
        runner
            .execute_request(&short)
            .err()
            .unwrap()
            .contains("capacity exhausted")
    );
    assert!(runner.order_ambiguity_snapshot().is_err());
    assert!(runner.session.order_ambiguity_snapshot().is_err());
    runner.execute_request(&plain).unwrap();
    assert_eq!(runner.order_ambiguity_snapshot().unwrap(), None);
    runner.execute_request(&active).unwrap();
    let mut wrong = active.clone();
    wrong.template = Arc::new(active.template.window(1, 4).unwrap());
    assert!(runner.execute_request(&wrong).is_err());
    assert!(runner.order_ambiguity_snapshot().is_err());
    assert_eq!(detached.records.len(), 2);
}

#[test]
fn rebuilt_runner_applies_request_config_on_next_run_and_snapshots_outlive_owners() {
    let plain = request(NativeOutputProfileV1::Compact);
    let active = plain.clone().with_order_ambiguity_capture(7).unwrap();
    let mut runner = active.new_runner().unwrap();
    runner.execute_request(&active).unwrap();
    let original = runner.order_ambiguity_snapshot().unwrap().unwrap();
    let generation = runner.generation();
    drop(runner);
    let mut rebuilt =
        NativeExecutionRunnerV1::new_with_generation(active.template.clone(), generation + 1)
            .unwrap();
    assert!(rebuilt.order_ambiguity_snapshot().is_err());
    assert_eq!(rebuilt.session.order_ambiguity_snapshot().unwrap(), None);
    rebuilt.execute_request(&active).unwrap();
    assert_eq!(
        rebuilt.order_ambiguity_snapshot().unwrap().unwrap(),
        original
    );
    rebuilt.execute_request(&plain).unwrap();
    assert_eq!(rebuilt.order_ambiguity_snapshot().unwrap(), None);
    drop(rebuilt);
    assert_eq!(original.limit, 7);
    assert!(original.complete);
}

#[test]
fn direct_execution_requires_retained_owner_and_probe_stays_fresh() {
    let active = request(NativeOutputProfileV1::Score)
        .with_order_ambiguity_capture(4)
        .unwrap();
    let mut probe = ExecutionWorkProbeV1::new();
    assert!(
        active
            .execute()
            .err()
            .unwrap()
            .contains("retained execution runner")
    );
    assert!(
        active
            .execute_observed(&mut probe)
            .err()
            .unwrap()
            .contains("retained execution runner")
    );
    assert!(probe.is_fresh());
    let mut runner = active.new_runner().unwrap();
    runner.execute_request(&active).unwrap();
    let retained = runner.order_ambiguity_snapshot().unwrap().unwrap();
    let generation = runner.generation();
    runner.invalidate_order_ambiguity_snapshot();
    assert!(runner.order_ambiguity_snapshot().is_err());
    assert_eq!(runner.generation(), generation);
    assert_eq!(
        runner.session.order_ambiguity_snapshot().unwrap().unwrap(),
        retained
    );
}
