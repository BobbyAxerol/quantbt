//! Local tiny fixtures; financial expectations are calculated independently.

use super::*;
use crate::{AccountModelV1, InstrumentTableV1};
use quantbt_domain::commands::OrderCommandV5;
use quantbt_domain::enums::{ActivationPolicy, CommandAction, OrderType, Side, TimeInForce};
use quantbt_domain::ids::{ExternalOrderId, SymbolId};
use quantbt_engine::session::chronology::{ChronologyPhaseV1, ChronologyRecordV1};
use quantbt_engine::{
    ChronologicalOHLCV1, EVENT_EXPIRE, FullMarketData, LIQ_INTRABAR, ModeledPathV1,
    NativeAuditOutputV1, NativeExecutionOutputV1,
};

type Command = (OrderCommandV5, Option<i64>);

#[test]
fn cancel_scope_changes_only_enabled_request_identity_and_keeps_retention_accounting() {
    let prepared = template(&[[100.0; 4]; 3], ModeledPathV1::OHLC);
    let mut first = place(1, Side::Buy, 1.0);
    first.order_type = Some(OrderType::Limit);
    first.limit_price = 90.0;
    let mut second = first;
    second.external_id = ExternalOrderId(2);
    second.command_index = 2;
    let mut cancel = place(9, Side::Buy, 0.0);
    cancel.action = CommandAction::CancelAll;
    cancel.symbol = None;
    cancel.side = None;
    cancel.order_type = None;
    let rows: &[&[Command]] = &[&[], &[(first, None), (second, None)], &[(cancel, None)]];
    let unscoped = request(Arc::clone(&prepared), rows, audit_requirements());
    let repeated = request(Arc::clone(&prepared), rows, audit_requirements());
    assert_eq!(unscoped.fingerprint(), repeated.fingerprint());
    let scope = CancelCreatorScopeV1::new(vec![9], vec![0, 1], vec![1]).unwrap();
    let scoped = unscoped
        .clone()
        .with_cancel_creator_scopes(scope.clone())
        .unwrap();
    assert_ne!(unscoped.fingerprint(), scoped.fingerprint());
    assert_eq!(
        unscoped.template().fingerprint(),
        scoped.template().fingerprint()
    );
    let plain = unscoped.execute().unwrap();
    let result = scoped.execute().unwrap();
    assert_eq!(plain.output.accounting.score().canceled_count, 2);
    assert_eq!(result.output.accounting.score().canceled_count, 1);
    close(result.output.accounting.score().final_equity, 1000.0);
    let score = request(
        prepared,
        rows,
        OutputRequirementsV1::resolve(StaticOutputProfile::Score),
    )
    .with_cancel_creator_scopes(scope)
    .unwrap()
    .execute()
    .unwrap();
    assert_eq!(score.output.accounting.score().canceled_count, 1);
    close(
        score.output.accounting.score().final_equity,
        result.output.accounting.score().final_equity,
    );
}

fn market(bars: &[[f64; 4]]) -> FullMarketData {
    FullMarketData::new(
        (1..=bars.len() as i64).map(|bar| bar * 10).collect(),
        bars.iter().map(|bar| bar[0]).collect(),
        bars.iter().map(|bar| bar[1]).collect(),
        bars.iter().map(|bar| bar[2]).collect(),
        bars.iter().map(|bar| bar[3]).collect(),
        vec![1.0; bars.len()],
        vec![0.0; bars.len()],
        vec![false; bars.len()],
        1,
    )
    .unwrap()
}

fn prepare(
    data: Arc<FullMarketData>,
    opening: Vec<i64>,
    path: ModeledPathV1,
) -> Arc<NativeChronologicalTemplateV2> {
    Arc::new(
        NativeChronologicalTemplateV2::new(
            data,
            InstrumentTableV1::sequential(vec![1.0], vec![2.0], vec![0.0004]).unwrap(),
            AccountModelV1::new(1000.0, 0.005, 0.0, true).unwrap(),
            ChronologicalOHLCV1::new(opening, path),
            vec![0.0],
        )
        .unwrap(),
    )
}

fn template(bars: &[[f64; 4]], path: ModeledPathV1) -> Arc<NativeChronologicalTemplateV2> {
    prepare(
        Arc::new(market(bars)),
        (0..bars.len() as i64).map(|bar| bar * 10).collect(),
        path,
    )
}

fn place(id: i64, side: Side, qty: f64) -> OrderCommandV5 {
    OrderCommandV5 {
        action: CommandAction::Place,
        symbol: Some(SymbolId(0)),
        side: Some(side),
        order_type: Some(OrderType::Market),
        tif: Some(TimeInForce::Gtc),
        reduce_only: false,
        external_id: ExternalOrderId(id),
        target_id: ExternalOrderId(-1),
        parent_id: ExternalOrderId(-1),
        group_id: -1,
        oco_id: -1,
        activation: Some(ActivationPolicy::Immediate),
        command_index: id as u32,
        qty,
        limit_price: 0.0,
        stop_price: 0.0,
        expire_bar: None,
    }
}

fn tape(rows: &[&[Command]]) -> ChronologicalCommandTapeV1 {
    let mut offsets = vec![0];
    let mut commands = Vec::new();
    let mut expiry = Vec::new();
    for row in rows {
        for &(command, timestamp) in *row {
            commands.push(command);
            expiry.push(timestamp);
        }
        offsets.push(commands.len() as u32);
    }
    ChronologicalCommandTapeV1::new(offsets, commands, expiry).unwrap()
}

fn request(
    template: Arc<NativeChronologicalTemplateV2>,
    rows: &[&[Command]],
    requirements: OutputRequirementsV1,
) -> NativeChronologicalRequestV2 {
    NativeChronologicalRequestV2::new(template, tape(rows), requirements).unwrap()
}

fn audit_requirements() -> OutputRequirementsV1 {
    OutputRequirementsV1::audit_with_detail_limit(1000)
}

fn audit(result: &NativeChronologicalResultV2) -> &NativeAuditOutputV1 {
    match &result.output.accounting {
        NativeExecutionOutputV1::Audit(output) => output,
        _ => panic!("expected audit output"),
    }
}

fn close(actual: f64, expected: f64) {
    assert!(
        (actual - expected).abs() < 1e-9,
        "actual={actual}, expected={expected}"
    );
}

#[test]
fn request_admission_and_clone_are_pure_and_preserve_all_getters() {
    let prepared = template(&[[100.0; 4]; 3], ModeledPathV1::OHLC);
    let owners = Arc::strong_count(prepared.market());
    let commands = tape(&[&[], &[(place(1, Side::Buy, 1.0), Some(20))], &[]]);
    let req = NativeChronologicalRequestV2::new(
        Arc::clone(&prepared),
        commands.clone(),
        audit_requirements(),
    )
    .unwrap();
    let cloned = req.clone();
    assert_eq!(Arc::strong_count(prepared.market()), owners);
    assert!(Arc::ptr_eq(req.template(), &prepared));
    assert!(Arc::ptr_eq(cloned.template(), &prepared));
    assert_eq!(req.tape(), &commands);
    assert_eq!(req.requirements(), audit_requirements());
    assert_eq!(req.fingerprint(), cloned.fingerprint());
    assert_eq!(req.fingerprint_hex(), cloned.fingerprint_hex());
    assert_eq!(req.fingerprint_hex().len(), 64);
    assert!(
        req.fingerprint_hex()
            .bytes()
            .all(|byte| byte.is_ascii_hexdigit())
    );
    assert_eq!(NATIVE_CHRONOLOGICAL_REQUEST_VERSION_V2, 2);
    assert_eq!(
        NATIVE_CHRONOLOGICAL_REQUEST_SCHEMA_V2,
        "native-chronological-request-v2"
    );
    let _runner = req.new_runner().unwrap();
    assert_eq!(Arc::strong_count(prepared.market()), owners + 1);
}

#[test]
fn request_rejects_snapshot_shape_and_requirements_without_creating_an_owner() {
    let prepared = template(&[[100.0; 4]; 3], ModeledPathV1::OHLC);
    let owners = Arc::strong_count(prepared.market());
    for commands in [
        tape(&[&[], &[]]),
        tape(&[&[(place(1, Side::Buy, 1.0), None)], &[], &[]]),
        tape(&[
            &[],
            &[(place(1, Side::Buy, 1.0), None)],
            &[(place(2, Side::Buy, 1.0), Some(21))],
        ]),
    ] {
        assert!(
            NativeChronologicalRequestV2::new(
                Arc::clone(&prepared),
                commands,
                audit_requirements(),
            )
            .is_err()
        );
        assert_eq!(Arc::strong_count(prepared.market()), owners);
    }
    let base = OutputRequirementsV1::resolve(StaticOutputProfile::Score);
    for requirements in [
        OutputRequirementsV1 {
            retain_paths: true,
            ..base
        },
        OutputRequirementsV1 {
            retain_detail: true,
            ..base
        },
        OutputRequirementsV1 {
            detail_row_limit: Some(0),
            ..base
        },
        OutputRequirementsV1 {
            detail_row_limit: None,
            ..audit_requirements()
        },
        OutputRequirementsV1 {
            retain_paths: false,
            ..audit_requirements()
        },
    ] {
        assert!(
            NativeChronologicalRequestV2::new(
                Arc::clone(&prepared),
                tape(&[&[], &[], &[]]),
                requirements,
            )
            .is_err()
        );
    }
    assert_eq!(Arc::strong_count(prepared.market()), owners);
}

#[test]
fn request_uses_shared_order_validation_for_the_entire_future_tape() {
    let prepared = template(&[[100.0; 4]; 3], ModeledPathV1::OHLC);
    let mutations: [fn(&mut OrderCommandV5); 15] = [
        |c| c.symbol = Some(SymbolId(1)),
        |c| c.symbol = None,
        |c| c.side = None,
        |c| c.order_type = None,
        |c| c.tif = None,
        |c| c.qty = 0.0,
        |c| c.qty = -1.0,
        |c| c.qty = f64::NAN,
        |c| c.qty = f64::INFINITY,
        |c| c.limit_price = f64::NAN,
        |c| c.stop_price = f64::INFINITY,
        |c| c.order_type = Some(OrderType::Limit),
        |c| c.order_type = Some(OrderType::StopMarket),
        |c| {
            c.order_type = Some(OrderType::StopLimit);
            c.limit_price = 90.0;
        },
        |c| {
            c.order_type = Some(OrderType::StopLimit);
            c.stop_price = 110.0;
        },
    ];
    for action in [CommandAction::Place, CommandAction::Replace] {
        for mutate in mutations {
            let mut malformed = place(2, Side::Buy, 1.0);
            malformed.action = action;
            mutate(&mut malformed);
            let error = NativeChronologicalRequestV2::new(
                Arc::clone(&prepared),
                tape(&[
                    &[],
                    &[(place(1, Side::Buy, 1.0), None)],
                    &[(malformed, None)],
                ]),
                audit_requirements(),
            )
            .err()
            .unwrap();
            assert!(error.contains("command 1"), "{error}");
        }
    }
}

#[test]
fn exact_signed_expiry_and_one_nanosecond_identity_never_use_float_or_sentinels() {
    const LARGE: i64 = 9_007_199_254_740_993;
    let mut data = market(&[[100.0; 4]; 3]);
    data.timestamps_ns = vec![i64::MIN + 2, 0, i64::MAX].into_boxed_slice();
    let prepared = prepare(
        Arc::new(data),
        vec![i64::MIN + 1, -1, LARGE],
        ModeledPathV1::OHLC,
    );
    let make = |expiry| {
        request(
            Arc::clone(&prepared),
            &[&[], &[(place(1, Side::Buy, 1.0), expiry)], &[]],
            audit_requirements(),
        )
    };
    let absent = make(None);
    for expiry in [i64::MIN + 1, i64::MIN + 2, -1, 0, LARGE, i64::MAX] {
        let req = make(Some(expiry));
        assert_eq!(req.tape().expiry_ns_at(1), &[Some(expiry)]);
        assert_eq!(req.tape().shape_tape(), absent.tape().shape_tape());
        assert_ne!(req.fingerprint(), absent.fingerprint());
        assert_eq!(req.fingerprint(), make(Some(expiry)).fingerprint());
    }
    for expiry in [i64::MIN, -2, LARGE - 1, LARGE + 1, i64::MAX - 1] {
        assert!(
            NativeChronologicalRequestV2::new(
                Arc::clone(&prepared),
                tape(&[&[], &[(place(1, Side::Buy, 1.0), Some(expiry))], &[]]),
                audit_requirements(),
            )
            .is_err()
        );
    }
    let mut data = market(&[[100.0; 4]; 3]);
    data.timestamps_ns = vec![10, LARGE, LARGE + 2].into_boxed_slice();
    let prepared = prepare(Arc::new(data), vec![0, 20, LARGE + 1], ModeledPathV1::OHLC);
    let a = request(
        Arc::clone(&prepared),
        &[&[], &[(place(1, Side::Buy, 1.0), Some(LARGE))], &[]],
        audit_requirements(),
    );
    let b = request(
        prepared,
        &[&[], &[(place(1, Side::Buy, 1.0), Some(LARGE + 1))], &[]],
        audit_requirements(),
    );
    assert_ne!(a.fingerprint(), b.fingerprint());
}

#[test]
fn request_fingerprint_covers_commands_retention_and_separate_template_policy_identity() {
    let prepared = template(&[[100.0; 4]; 4], ModeledPathV1::OHLC);
    let commands = tape(&[&[], &[(place(1, Side::Buy, 1.0), None)], &[], &[]]);
    let base = NativeChronologicalRequestV2::new(
        Arc::clone(&prepared),
        commands.clone(),
        audit_requirements(),
    )
    .unwrap();
    for requirements in [
        OutputRequirementsV1::resolve(StaticOutputProfile::Score),
        OutputRequirementsV1::resolve(StaticOutputProfile::Compact),
        OutputRequirementsV1::audit_with_detail_limit(0),
        OutputRequirementsV1::audit_with_detail_limit(999),
    ] {
        let changed = NativeChronologicalRequestV2::new(
            Arc::clone(&prepared),
            commands.clone(),
            requirements,
        )
        .unwrap();
        assert_ne!(base.fingerprint(), changed.fingerprint());
        assert_eq!(
            base.template().policy_fingerprint(),
            changed.template().policy_fingerprint()
        );
    }
    // Independently toggle every requirements field, even invalid combinations,
    // to lock the fingerprint encoding as well as constructor validation.
    let original = audit_requirements();
    for requirements in [
        OutputRequirementsV1 {
            profile: StaticOutputProfile::Compact,
            ..original
        },
        OutputRequirementsV1 {
            retain_paths: false,
            ..original
        },
        OutputRequirementsV1 {
            retain_detail: false,
            ..original
        },
        OutputRequirementsV1 {
            detail_row_limit: None,
            ..original
        },
        OutputRequirementsV1 {
            detail_row_limit: Some(0),
            ..original
        },
    ] {
        assert_ne!(
            base.fingerprint(),
            request_fingerprint(&prepared, &commands, requirements, None)
        );
    }
    let mut changed = place(1, Side::Buy, 1.0);
    changed.command_index = u32::MAX;
    assert_ne!(
        base.fingerprint(),
        request(
            Arc::clone(&prepared),
            &[&[], &[(changed, None)], &[], &[]],
            original
        )
        .fingerprint()
    );
    changed = place(1, Side::Buy, 2.0);
    assert_ne!(
        base.fingerprint(),
        request(
            Arc::clone(&prepared),
            &[&[], &[(changed, None)], &[], &[]],
            original
        )
        .fingerprint()
    );
    let window = Arc::new(prepared.window(1, 4).unwrap());
    assert_eq!(prepared.policy_fingerprint(), window.policy_fingerprint());
    assert_ne!(prepared.fingerprint(), window.fingerprint());
    assert!(
        NativeChronologicalRequestV2::new(
            window,
            tape(&[&[], &[(place(1, Side::Buy, 1.0), Some(0))], &[]]),
            original,
        )
        .is_err()
    );
}

#[test]
fn mismatched_template_and_equal_content_different_source_refuse_before_execution() {
    let prepared = template(&[[100.0; 4]; 3], ModeledPathV1::OHLC);
    let mut runner = NativeChronologicalRunnerV2::new(Arc::clone(&prepared)).unwrap();
    let rows: &[&[Command]] = &[&[], &[(place(1, Side::Buy, 1.0), None)], &[]];
    let different_path = prepare(
        Arc::clone(prepared.market()),
        vec![0, 10, 20],
        ModeledPathV1::OLHC,
    );
    let different_source = prepare(
        Arc::new((**prepared.market()).clone()),
        vec![0, 10, 20],
        ModeledPathV1::OHLC,
    );
    assert_eq!(different_source.fingerprint(), prepared.fingerprint());
    for other in [different_path, different_source] {
        let req = request(other, rows, audit_requirements());
        assert!(runner.execute(&req).is_err());
        assert_eq!(runner.owner.next_bar(), 0);
        assert_eq!(runner.owner.orders_len(), 0);
        assert!(!runner.consumed);
    }
    let req = request(prepared, rows, audit_requirements());
    assert_eq!(runner.execute(&req).unwrap().score().fill_count, 1);
}

#[test]
fn independent_accounts_and_explicit_reset_match_fresh_results_and_replay_is_rejected() {
    let prepared = template(&[[100.0; 4]; 3], ModeledPathV1::OHLC);
    let req = request(
        prepared,
        &[&[], &[(place(1, Side::Buy, 1.0), None)], &[]],
        audit_requirements(),
    );
    let mut first = req.new_runner().unwrap();
    let mut second = req.new_runner().unwrap();
    assert!(Arc::ptr_eq(&first.owner.market, &second.owner.market));
    let original = first.execute(&req).unwrap();
    assert_eq!(second.owner.next_bar(), 0);
    assert_eq!(second.owner.orders_len(), 0);
    let cursor = first.owner.next_bar();
    assert!(first.execute(&req).is_err());
    assert_eq!(first.owner.next_bar(), cursor);
    let fresh = second.execute(&req).unwrap();
    first.reset_account_and_orders();
    assert_eq!(first.owner.next_bar(), 0);
    let reset = first.execute(&req).unwrap();
    for result in [&fresh, &reset] {
        assert_eq!(result.score(), original.score());
        assert_eq!(audit(result).compact.paths, audit(&original).compact.paths);
        assert_eq!(audit(result).fills, audit(&original).fills);
        assert_eq!(audit(result).events, audit(&original).events);
        assert_eq!(result.output.chronology, original.output.chronology);
        assert_eq!(result.request_fingerprint, req.fingerprint());
        assert_eq!(result.template_fingerprint, req.template().fingerprint());
        assert_eq!(
            result.policy_fingerprint,
            req.template().policy_fingerprint()
        );
        assert_eq!(result.fingerprint_hex(), req.fingerprint_hex());
        assert_eq!(
            result.template_fingerprint_hex(),
            req.template().fingerprint_hex()
        );
        assert_eq!(result.policy_fingerprint_hex().len(), 64);
    }
}

#[test]
fn fees_and_original_998_48_control_are_identical_across_paths_and_retention() {
    for path in [ModeledPathV1::OHLC, ModeledPathV1::OLHC] {
        for side in [Side::Buy, Side::Sell] {
            let prepared = template(&[[100.0; 4]; 3], path);
            let mut exit = place(
                2,
                if side == Side::Buy {
                    Side::Sell
                } else {
                    Side::Buy
                },
                19.0,
            );
            exit.reduce_only = true;
            let rows: &[&[Command]] = &[&[], &[(place(1, side, 19.0), None)], &[(exit, None)]];
            let full = request(Arc::clone(&prepared), rows, audit_requirements())
                .execute()
                .unwrap();
            close(full.score().final_equity, 998.48);
            close(full.score().total_fee, 1.52);
            close(full.score().total_turnover, 3800.0);
            close(full.score().max_initial_margin, 950.0);
            close(full.score().max_maintenance_margin, 9.5);
            assert_eq!(full.score().final_positions, vec![0.0]);
            assert_eq!(full.score().fill_count, 2);
            assert!(!full.score().liquidated);
            assert_eq!(audit(&full).fills.price, vec![100.0, 100.0]);
            assert_eq!(audit(&full).compact.paths.equity.len(), 3);
            close(audit(&full).compact.paths.equity[0], 1000.0);
            close(audit(&full).compact.paths.equity[1], 999.24);
            let sidecar = full.output.chronology.as_ref().unwrap();
            assert_eq!(sidecar.bars.len(), 3);
            assert!(!sidecar.retention.truncated());
            for requirements in [
                OutputRequirementsV1::resolve(StaticOutputProfile::Score),
                OutputRequirementsV1::resolve(StaticOutputProfile::Compact),
                OutputRequirementsV1::audit_with_detail_limit(0),
                OutputRequirementsV1::audit_with_detail_limit(1),
            ] {
                let result = request(Arc::clone(&prepared), rows, requirements)
                    .execute()
                    .unwrap();
                assert_eq!(result.score(), full.score());
                if requirements.retain_detail {
                    let retained = result.output.chronology.as_ref().unwrap();
                    assert!(retained.retention.truncated());
                    assert_eq!(
                        retained.retention.retained_rows,
                        requirements.detail_row_limit.unwrap()
                    );
                    assert!(retained.retention.dropped_rows > 0);
                    assert!(audit(&result).detail_retention.truncated());
                    assert_eq!(audit(&result).compact.paths, audit(&full).compact.paths);
                } else {
                    assert!(result.output.chronology.is_none());
                    if let NativeExecutionOutputV1::Compact(output) = &result.output.accounting {
                        assert_eq!(output.paths, audit(&full).compact.paths);
                    }
                }
            }
        }
    }
}

#[test]
fn negative_one_is_an_executable_opening_expiry_not_the_legacy_none_sentinel() {
    let mut data = market(&[[100.0; 4]; 2]);
    data.timestamps_ns = vec![-2, 0].into_boxed_slice();
    let prepared = prepare(Arc::new(data), vec![-4, -1], ModeledPathV1::OHLC);
    let mut command = place(1, Side::Buy, 1.0);
    command.tif = Some(TimeInForce::Gtd);
    let absent = request(
        Arc::clone(&prepared),
        &[&[], &[(command, None)]],
        audit_requirements(),
    )
    .execute()
    .unwrap();
    let expired = request(
        prepared,
        &[&[], &[(command, Some(-1))]],
        audit_requirements(),
    )
    .execute()
    .unwrap();
    assert_eq!(absent.score().fill_count, 1);
    assert_eq!(absent.score().final_positions, vec![1.0]);
    close(absent.score().final_equity, 999.96);
    assert_eq!(expired.score().fill_count, 0);
    assert_eq!(expired.score().canceled_count, 1);
    assert_eq!(expired.score().final_positions, vec![0.0]);
    close(expired.score().final_equity, 1000.0);
    assert!(audit(&expired).events.kind.contains(&EVENT_EXPIRE));
}

#[test]
fn close_funding_uses_pre_close_fill_position_and_open_close_expiry_precedes_matching() {
    let mut data = market(&[[100.0; 4], [100.0; 4], [100.0, 120.0, 90.0, 100.0]]);
    data.funding[2] = 0.1;
    data.funding_mask[2] = true;
    let prepared = prepare(Arc::new(data), vec![0, 10, 20], ModeledPathV1::OLHC);
    let mut stop = place(2, Side::Buy, 1.0);
    stop.order_type = Some(OrderType::StopLimit);
    stop.tif = Some(TimeInForce::Gtd);
    stop.stop_price = 115.0;
    stop.limit_price = 100.0;
    for expiry in [None, Some(20), Some(30)] {
        let result = request(
            Arc::clone(&prepared),
            &[&[], &[(place(1, Side::Buy, 1.0), None)], &[(stop, expiry)]],
            audit_requirements(),
        )
        .execute()
        .unwrap();
        let fills = if expiry.is_none() { 2 } else { 1 };
        assert_eq!(result.score().fill_count, fills);
        assert_eq!(result.score().final_positions, vec![fills as f64]);
        close(result.score().total_funding, 10.0);
        close(result.score().total_fee, fills as f64 * 0.04);
        close(result.score().final_equity, 990.0 - fills as f64 * 0.04);
        let bar = result
            .output
            .chronology
            .as_ref()
            .unwrap()
            .bars
            .iter()
            .find(|bar| bar.bar == 2)
            .unwrap();
        assert!(bar.records.iter().any(|record| matches!(record,
            ChronologyRecordV1::Funding { positions, amount, point, .. }
                if positions.as_slice() == &[1.0] && *amount == 10.0 && point.phase == ChronologyPhaseV1::Close
        )));
        if let Some(expiry) = expiry {
            let event = audit(&result)
                .events
                .kind
                .iter()
                .enumerate()
                .find_map(|(index, kind)| (*kind == EVENT_EXPIRE).then_some(index))
                .unwrap();
            let prior_events = audit(&result)
                .events
                .bar
                .iter()
                .filter(|bar| **bar < 2)
                .count();
            let local = (event - prior_events) as i64;
            assert!(bar.records.iter().any(|record| matches!(record,
                ChronologyRecordV1::PhaseSpan { point, event_start, event_end, .. }
                    if *event_start <= local && local < *event_end
                        && point.phase == if expiry == 20 { ChronologyPhaseV1::Open } else { ChronologyPhaseV1::Close }
            )));
        }
    }
}

#[test]
fn opening_risk_precedes_reduce_only_exit_even_when_future_close_recovers() {
    for path in [ModeledPathV1::OHLC, ModeledPathV1::OLHC] {
        let prepared = template(&[[100.0; 4], [100.0; 4], [46.0, 100.0, 46.0, 100.0]], path);
        let mut exit = place(2, Side::Sell, 19.0);
        exit.reduce_only = true;
        let result = request(
            prepared,
            &[&[], &[(place(1, Side::Buy, 19.0), None)], &[(exit, None)]],
            audit_requirements(),
        )
        .execute()
        .unwrap();
        assert!(result.score().liquidated);
        assert_eq!(result.score().liquidation_bar, 2);
        assert_eq!(result.score().liquidation_reason, LIQ_INTRABAR);
        assert_eq!(result.score().fill_count, 1);
        assert_eq!(result.score().final_positions, vec![0.0]);
        close(result.score().final_equity, 0.0);
        close(result.score().total_fee, 0.76);
        let witness = result
            .output
            .chronology
            .as_ref()
            .unwrap()
            .bars
            .iter()
            .flat_map(|bar| &bar.records)
            .find_map(|record| match record {
                ChronologyRecordV1::Liquidation(witness) => Some(witness),
                _ => None,
            })
            .unwrap();
        close(witness.equity, -26.76);
        close(witness.maintenance_margin, 4.37);
        assert_eq!(witness.prices, vec![46.0]);
        assert_eq!(witness.positions, vec![19.0]);
        assert_eq!(witness.point.phase, ChronologyPhaseV1::Open);
    }
}

#[test]
fn parent_child_cannot_reuse_a_high_before_parent_fill() {
    let prepared = template(
        &[[100.0; 4], [100.0, 120.0, 90.0, 100.0], [116.0; 4]],
        ModeledPathV1::OHLC,
    );
    let mut parent = place(1, Side::Buy, 1.0);
    parent.order_type = Some(OrderType::Limit);
    parent.limit_price = 95.0;
    let mut child = place(2, Side::Sell, 1.0);
    child.order_type = Some(OrderType::Limit);
    child.limit_price = 115.0;
    child.reduce_only = true;
    child.parent_id = ExternalOrderId(1);
    child.activation = Some(ActivationPolicy::OnParentFirstFill);
    let result = request(
        prepared,
        &[&[], &[(parent, None), (child, None)], &[]],
        audit_requirements(),
    )
    .execute()
    .unwrap();
    assert_eq!(audit(&result).fills.bar, vec![1, 2]);
    assert_eq!(audit(&result).fills.order_id, vec![1, 2]);
    assert_eq!(audit(&result).fills.price, vec![95.0, 116.0]);
    close(result.score().total_fee, 0.0844);
    close(result.score().final_equity, 1020.9156);
    assert_eq!(result.score().final_positions, vec![0.0]);
}

#[path = "chronological_public_score_tests.rs"]
mod public_score_contract;
