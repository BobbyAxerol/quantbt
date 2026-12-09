use super::tests::{request, shared};
use super::*;
use crate::{AccountModelV1, ExecutionContractV1, InstrumentTableV1};
use quantbt_domain::execution_work::{
    ExecutionWorkSnapshotV1, ExecutionWorkStatusV1, TARGET_SCORING_WORK_UNIT_V1,
};
use quantbt_domain::generated_contracts::CONTRACT_EVENT_LIFECYCLE_V2_NEXT_BAR_CLOSE;
use quantbt_engine::FullMarketData;

const POLICIES: [PortfolioAdmissionPolicyV1; 4] = [
    PortfolioAdmissionPolicyV1::SequentialLegacy,
    PortfolioAdmissionPolicyV1::ReduceFirstThenIncrease,
    PortfolioAdmissionPolicyV1::ProRataToAvailableMargin,
    PortfolioAdmissionPolicyV1::AllOrNoneRebalance,
];

const RETENTIONS: [(NativeOutputProfileV1, Option<usize>); 5] = [
    (NativeOutputProfileV1::Score, None),
    (NativeOutputProfileV1::Compact, None),
    (NativeOutputProfileV1::Audit, None),
    (NativeOutputProfileV1::Audit, Some(0)),
    (NativeOutputProfileV1::Audit, Some(1)),
];

fn fixture(targets: &[f64], symbols: usize) -> DirectTargetRequestV1 {
    request(
        &vec![100.0; targets.len()],
        symbols,
        targets,
        1_000.0,
        0.0,
        0.0,
        0.0,
        0.0,
    )
}

fn refresh(request: &mut DirectTargetRequestV1) {
    request.fingerprint = request.compute_fingerprint();
}

fn replace_template(
    request: &mut DirectTargetRequestV1,
    market: FullMarketData,
    account: AccountModelV1,
    leverage: f64,
) {
    let instruments = request.template.instruments();
    request.template = Arc::new(
        NativeExecutionTemplateV1::new(
            Arc::new(market),
            InstrumentTableV1::sequential(
                instruments.contract_sizes().to_vec(),
                vec![leverage; instruments.len()],
                instruments.fee_rates().to_vec(),
            )
            .unwrap(),
            account,
            ExecutionContractV1::new(CONTRACT_EVENT_LIFECYCLE_V2_NEXT_BAR_CLOSE).unwrap(),
        )
        .unwrap(),
    );
    refresh(request);
}

fn with_retention(
    mut request: DirectTargetRequestV1,
    profile: NativeOutputProfileV1,
    limit: Option<usize>,
) -> DirectTargetRequestV1 {
    request.output = profile;
    request.audit_detail_row_limit = limit;
    refresh(&mut request);
    request
}

fn assert_complete(
    probe: &ExecutionWorkProbeV1,
    route: ExecutionWorkRouteV1,
    fingerprint: [u8; 32],
    bars: usize,
    commands: u64,
    fills: u64,
) {
    let work = probe.snapshot();
    assert_eq!(work.status, ExecutionWorkStatusV1::Complete);
    assert_eq!(work.route, Some(route));
    assert_eq!(work.scoring_unit, Some(TARGET_SCORING_WORK_UNIT_V1));
    assert_eq!(work.request_fingerprint, fingerprint);
    assert_eq!(work.account_starts, Some(1));
    assert_eq!(work.entered_scoring_bars, Some(bars as u64));
    assert_eq!(work.scored_bars, Some(bars as u64));
    assert_eq!(work.opening_baseline_observations, Some(1));
    assert_eq!(work.commands, Some(commands));
    assert_eq!(work.fills, Some(fills));
    assert_eq!(work.last_entered_bar, Some(bars - 1));
    assert_eq!(work.last_completed_bar, Some(bars - 1));
    assert!(work.progress_valid);
    assert!(work.capture_complete);
}

fn assert_failed_prefix(
    probe: &ExecutionWorkProbeV1,
    starts: u64,
    entered: u64,
    scored: u64,
    commands: u64,
    fills: u64,
) -> ExecutionWorkSnapshotV1 {
    let work = probe.snapshot();
    assert_eq!(work.status, ExecutionWorkStatusV1::Failed);
    assert_eq!(work.account_starts, Some(starts));
    assert_eq!(work.entered_scoring_bars, Some(entered));
    assert_eq!(work.scored_bars, Some(scored));
    assert_eq!(
        work.opening_baseline_observations,
        Some(u64::from(scored > 0))
    );
    assert_eq!(work.commands, Some(commands));
    assert_eq!(work.fills, Some(fills));
    assert_eq!(
        work.last_entered_bar,
        entered.checked_sub(1).map(|bar| bar as usize)
    );
    assert_eq!(
        work.last_completed_bar,
        scored.checked_sub(1).map(|bar| bar as usize)
    );
    assert!(work.progress_valid);
    assert!(work.capture_complete);
    work
}

fn assert_audit_equal(expected: &DirectTargetAuditV1, actual: &DirectTargetAuditV1) {
    assert_eq!(expected.bar, actual.bar);
    assert_eq!(expected.symbol, actual.symbol);
    assert_eq!(expected.requested_units, actual.requested_units);
    assert_eq!(expected.accepted_units, actual.accepted_units);
    assert_eq!(expected.rejection_code, actual.rejection_code);
    assert_eq!(expected.decision_count, actual.decision_count);
    assert_eq!(
        expected.rejected_decision_count,
        actual.rejected_decision_count
    );
    assert_eq!(expected.detail_retention, actual.detail_retention);
    assert_eq!(expected.account_attribution, actual.account_attribution);
}

fn assert_direct_equal(
    expected: &DirectTargetExecutionResultV1,
    actual: &DirectTargetExecutionResultV1,
) {
    assert_eq!(expected.output, actual.output);
    assert_eq!(
        expected.output.score().metrics_v2,
        actual.output.score().metrics_v2
    );
    assert_audit_equal(&expected.target_audit, &actual.target_audit);
    assert_eq!(expected.rejected_by_bar, actual.rejected_by_bar);
    assert_eq!(expected.reject_code_by_bar, actual.reject_code_by_bar);
    assert_eq!(expected.request_fingerprint, actual.request_fingerprint);
    assert_eq!(expected.template_fingerprint, actual.template_fingerprint);
    assert_eq!(expected.terminal_fingerprint, actual.terminal_fingerprint);
    assert_eq!(
        actual.terminal_fingerprint,
        terminal_fingerprint_v2(&actual.output)
    );
    assert_eq!(expected.contract_bundle_hash, actual.contract_bundle_hash);
    assert_eq!(expected.target_kind, actual.target_kind);
    assert_eq!(expected.timing, actual.timing);
    assert_eq!(expected.invalid_target_policy, actual.invalid_target_policy);
    assert_eq!(expected.command_count, actual.command_count);
    assert_eq!(expected.report_trade_count, actual.report_trade_count);
    assert_eq!(expected.bar_count, actual.bar_count);
    assert_eq!(expected.symbol_count, actual.symbol_count);
}

fn assert_shared_equal(
    expected: &SharedPortfolioExecutionResultV1,
    actual: &SharedPortfolioExecutionResultV1,
) {
    assert_eq!(expected.output, actual.output);
    assert_eq!(
        expected.output.score().metrics_v2,
        actual.output.score().metrics_v2
    );
    assert_audit_equal(&expected.target_audit, &actual.target_audit);
    assert_eq!(expected.rejected_by_bar, actual.rejected_by_bar);
    assert_eq!(expected.reject_code_by_bar, actual.reject_code_by_bar);
    assert_eq!(expected.request_fingerprint, actual.request_fingerprint);
    assert_eq!(expected.template_fingerprint, actual.template_fingerprint);
    assert_eq!(expected.terminal_fingerprint, actual.terminal_fingerprint);
    assert_eq!(
        actual.terminal_fingerprint,
        terminal_fingerprint_v2(&actual.output)
    );
    assert_eq!(expected.contract_bundle_hash, actual.contract_bundle_hash);
    assert_eq!(expected.target_kind, actual.target_kind);
    assert_eq!(expected.timing, actual.timing);
    assert_eq!(expected.invalid_target_policy, actual.invalid_target_policy);
    assert_eq!(expected.admission_policy, actual.admission_policy);
    assert_eq!(expected.command_count, actual.command_count);
    assert_eq!(expected.bar_count, actual.bar_count);
    assert_eq!(expected.symbol_count, actual.symbol_count);
    for (expected, actual) in [
        (
            &expected.attribution.realized_pnl,
            &actual.attribution.realized_pnl,
        ),
        (
            &expected.attribution.unrealized_pnl,
            &actual.attribution.unrealized_pnl,
        ),
        (
            &expected.attribution.mark_to_market_pnl,
            &actual.attribution.mark_to_market_pnl,
        ),
        (&expected.attribution.fees, &actual.attribution.fees),
        (&expected.attribution.slippage, &actual.attribution.slippage),
        (&expected.attribution.funding, &actual.attribution.funding),
        (
            &expected.attribution.liquidation_loss,
            &actual.attribution.liquidation_loss,
        ),
        (&expected.attribution.turnover, &actual.attribution.turnover),
        (
            &expected.attribution.final_exposure,
            &actual.attribution.final_exposure,
        ),
        (
            &expected.attribution.final_initial_margin,
            &actual.attribution.final_initial_margin,
        ),
    ] {
        assert_eq!(expected, actual);
    }
}

#[test]
fn direct_flat_counts_calendar_metric_work_not_cells_samples_or_public_trades() {
    let request = fixture(&[0.0; 8], 2);
    let mut probe = ExecutionWorkProbeV1::new();
    let result = request.execute_observed(&mut probe).unwrap();
    assert_complete(
        &probe,
        ExecutionWorkRouteV1::DirectTarget,
        request.fingerprint(),
        4,
        0,
        0,
    );
    assert_eq!(result.output.score().metrics_v2.sample_count, 0);
    assert_eq!(result.report_trade_count, 2);
    assert_eq!(result.target_audit.decision_count, 0);
    assert_eq!(result.output.score().final_equity, 1_000.0);
}

#[test]
fn opening_only_accounts_complete_real_metric_work_without_submitting_the_first_target() {
    let request = fixture(&[99.0], 1);
    let mut probe = ExecutionWorkProbeV1::new();
    let result = request.execute_observed(&mut probe).unwrap();
    assert_complete(
        &probe,
        ExecutionWorkRouteV1::DirectTarget,
        request.fingerprint(),
        1,
        0,
        0,
    );
    assert_eq!(result.output.score().final_positions, vec![0.0]);
    for policy in POLICIES {
        let request = shared(request.clone(), policy);
        let mut probe = ExecutionWorkProbeV1::new();
        let result = request.execute_observed(&mut probe).unwrap();
        assert_complete(
            &probe,
            ExecutionWorkRouteV1::SharedPortfolioTarget,
            request.fingerprint(),
            1,
            0,
            0,
        );
        assert_eq!(result.output.score().final_positions, vec![0.0]);
    }
}

#[test]
fn direct_nonzero_transitions_and_reversal_count_once_each() {
    let request = fixture(&[9.0, 1.0, 1.0, -1.0, 0.0], 1);
    let mut probe = ExecutionWorkProbeV1::new();
    let result = request.execute_observed(&mut probe).unwrap();
    assert_complete(
        &probe,
        ExecutionWorkRouteV1::DirectTarget,
        request.fingerprint(),
        5,
        3,
        3,
    );
    assert_eq!(result.output.score().fill_count, 3);
    assert_eq!(result.report_trade_count, 4);
    assert_eq!(result.output.score().final_positions, vec![0.0]);
}

#[test]
fn direct_admission_rejections_still_count_resolved_submissions() {
    for code in [
        TARGET_REJECT_NON_TRADABLE,
        TARGET_REJECT_STALE_PRICE,
        TARGET_REJECT_MIN_QTY,
        TARGET_REJECT_MIN_NOTIONAL,
        TARGET_REJECT_INSUFFICIENT_MARGIN,
    ] {
        let mut request = fixture(&[0.0, 1.0], 1);
        match code {
            TARGET_REJECT_NON_TRADABLE => request.tradable[1] = false,
            TARGET_REJECT_STALE_PRICE => request.stale[1] = true,
            TARGET_REJECT_MIN_QTY => request.min_qty[0] = 2.0,
            TARGET_REJECT_MIN_NOTIONAL => request.min_notional[0] = 200.0,
            _ => request.targets[1] = 11.0,
        }
        refresh(&mut request);
        let mut probe = ExecutionWorkProbeV1::new();
        let result = request.execute_observed(&mut probe).unwrap();
        assert_complete(
            &probe,
            ExecutionWorkRouteV1::DirectTarget,
            request.fingerprint(),
            2,
            1,
            0,
        );
        assert_eq!(result.target_audit.rejection_code, vec![code]);
        assert_eq!(result.output.score().rejected_count, 1);
        assert_direct_equal(&request.execute().unwrap(), &result);
    }
}

#[test]
fn quantized_and_tolerance_noops_are_not_submissions() {
    for (target, step) in [(0.5, 1.0), (1.0e-13, 0.0)] {
        let mut request = fixture(&[0.0, target], 1);
        request.qty_step[0] = step;
        refresh(&mut request);
        let mut probe = ExecutionWorkProbeV1::new();
        request.execute_observed(&mut probe).unwrap();
        assert_complete(
            &probe,
            ExecutionWorkRouteV1::DirectTarget,
            request.fingerprint(),
            2,
            0,
            0,
        );
        for policy in POLICIES {
            let request = shared(request.clone(), policy);
            let mut probe = ExecutionWorkProbeV1::new();
            request.execute_observed(&mut probe).unwrap();
            assert_complete(
                &probe,
                ExecutionWorkRouteV1::SharedPortfolioTarget,
                request.fingerprint(),
                2,
                0,
                0,
            );
        }
    }
}

#[test]
fn hold_and_skip_diagnostics_are_not_delta_submissions() {
    for invalid_policy in [
        InvalidTargetPolicyV1::HoldPrior,
        InvalidTargetPolicyV1::SkipBar,
    ] {
        let mut request = fixture(&[0.0, 0.0, 1.0, 1.0], 1);
        request.targets[1] = f64::NAN;
        request.invalid_target_policy = invalid_policy;
        refresh(&mut request);
        let mut probe = ExecutionWorkProbeV1::new();
        let result = request.execute_observed(&mut probe).unwrap();
        assert_complete(
            &probe,
            ExecutionWorkRouteV1::DirectTarget,
            request.fingerprint(),
            4,
            1,
            1,
        );
        assert_eq!(result.target_audit.decision_count, 2);
        assert_eq!(result.command_count, 1);
        for policy in POLICIES {
            let request = shared(request.clone(), policy);
            let mut probe = ExecutionWorkProbeV1::new();
            let result = request.execute_observed(&mut probe).unwrap();
            assert_complete(
                &probe,
                ExecutionWorkRouteV1::SharedPortfolioTarget,
                request.fingerprint(),
                4,
                1,
                1,
            );
            assert_eq!(result.command_count, 2);
            assert_eq!(result.output.score().final_positions, vec![1.0]);
        }
    }
}

#[test]
fn flatten_policy_submits_only_a_real_close() {
    let mut request = fixture(&[0.0, 1.0, 0.0, 0.0], 1);
    request.targets[2..].fill(f64::NAN);
    request.invalid_target_policy = InvalidTargetPolicyV1::Flatten;
    refresh(&mut request);
    let mut probe = ExecutionWorkProbeV1::new();
    request.execute_observed(&mut probe).unwrap();
    assert_complete(
        &probe,
        ExecutionWorkRouteV1::DirectTarget,
        request.fingerprint(),
        4,
        2,
        2,
    );
    for policy in POLICIES {
        let request = shared(request.clone(), policy);
        let mut probe = ExecutionWorkProbeV1::new();
        request.execute_observed(&mut probe).unwrap();
        assert_complete(
            &probe,
            ExecutionWorkRouteV1::SharedPortfolioTarget,
            request.fingerprint(),
            4,
            2,
            2,
        );
    }
}

#[test]
fn shared_policy_split_fills_do_not_multiply_submissions_or_preview_work() {
    let inner = fixture(&[0.0, 0.0, 1.0, 1.0, -1.0, 0.0], 2);
    for policy in POLICIES {
        let request = shared(inner.clone(), policy);
        let mut probe = ExecutionWorkProbeV1::new();
        let result = request.execute_observed(&mut probe).unwrap();
        let fills = if policy == PortfolioAdmissionPolicyV1::SequentialLegacy {
            4
        } else {
            5
        };
        assert_complete(
            &probe,
            ExecutionWorkRouteV1::SharedPortfolioTarget,
            request.fingerprint(),
            3,
            4,
            fills,
        );
        assert_eq!(result.output.score().fill_count, fills as i64);
        assert_eq!(result.output.score().final_positions, vec![-1.0, 0.0]);
        assert_shared_equal(&request.execute().unwrap(), &result);
    }
}

#[test]
fn shared_policies_count_rejected_submissions_and_only_live_commits() {
    let inner = request(
        &[100.0; 4],
        2,
        &[0.0, 0.0, 1.0, 10.0],
        200.0,
        0.0,
        0.0,
        0.0,
        0.0,
    );
    for policy in POLICIES {
        let request = shared(inner.clone(), policy);
        let mut probe = ExecutionWorkProbeV1::new();
        let result = request.execute_observed(&mut probe).unwrap();
        let fills = match policy {
            PortfolioAdmissionPolicyV1::AllOrNoneRebalance => 0,
            PortfolioAdmissionPolicyV1::ProRataToAvailableMargin => 2,
            _ => 1,
        };
        assert_complete(
            &probe,
            ExecutionWorkRouteV1::SharedPortfolioTarget,
            request.fingerprint(),
            2,
            2,
            fills,
        );
        match policy {
            PortfolioAdmissionPolicyV1::AllOrNoneRebalance => {
                assert_eq!(result.output.score().final_positions, vec![0.0, 0.0]);
                assert_eq!(result.output.score().rejected_count, 2);
            }
            PortfolioAdmissionPolicyV1::ProRataToAvailableMargin => {
                assert!(
                    result
                        .output
                        .score()
                        .final_positions
                        .iter()
                        .all(|value| *value > 0.0)
                );
                assert_eq!(result.output.score().rejected_count, 0);
            }
            _ => {
                assert_eq!(result.output.score().final_positions, vec![1.0, 0.0]);
                assert_eq!(result.output.score().rejected_count, 1);
            }
        }
        assert_shared_equal(&request.execute().unwrap(), &result);
    }
}

#[test]
fn atomic_rollback_discards_preview_reductions_and_increases() {
    let inner = request(
        &[100.0; 6],
        2,
        &[0.0, 0.0, 1.0, 0.0, -1.0, 10.0],
        200.0,
        0.0,
        0.0,
        0.0,
        0.0,
    );
    let request = shared(inner, PortfolioAdmissionPolicyV1::AllOrNoneRebalance);
    let mut probe = ExecutionWorkProbeV1::new();
    let result = request.execute_observed(&mut probe).unwrap();
    assert_complete(
        &probe,
        ExecutionWorkRouteV1::SharedPortfolioTarget,
        request.fingerprint(),
        3,
        3,
        1,
    );
    assert_eq!(result.output.score().final_positions, vec![1.0, 0.0]);
    assert_eq!(result.output.score().fill_count, 1);
    assert_eq!(result.output.score().rejected_count, 2);
    assert_shared_equal(&request.execute().unwrap(), &result);
}

#[test]
fn atomic_preflight_rollback_counts_all_resolved_legs_without_fills() {
    let mut inner = fixture(&[0.0, 0.0, 1.0, 1.0], 2);
    inner.tradable[3] = false;
    refresh(&mut inner);
    let request = shared(inner, PortfolioAdmissionPolicyV1::AllOrNoneRebalance);
    let mut probe = ExecutionWorkProbeV1::new();
    let result = request.execute_observed(&mut probe).unwrap();
    assert_complete(
        &probe,
        ExecutionWorkRouteV1::SharedPortfolioTarget,
        request.fingerprint(),
        2,
        2,
        0,
    );
    assert_eq!(result.output.score().rejected_count, 2);
    assert_shared_equal(&request.execute().unwrap(), &result);
}

#[test]
fn pro_rata_residual_lot_is_a_separate_commit_even_with_no_retained_rows() {
    let inner = request(
        &[100.0; 4],
        2,
        &[0.0, 0.0, 2.0, 2.0],
        300.0,
        0.0,
        1.0,
        0.0,
        0.0,
    );
    let request = shared(inner, PortfolioAdmissionPolicyV1::ProRataToAvailableMargin)
        .with_audit_detail_limit(0)
        .unwrap();
    let mut probe = ExecutionWorkProbeV1::new();
    let result = request.execute_observed(&mut probe).unwrap();
    assert_complete(
        &probe,
        ExecutionWorkRouteV1::SharedPortfolioTarget,
        request.fingerprint(),
        2,
        2,
        3,
    );
    assert_eq!(result.output.score().final_positions, vec![2.0, 1.0]);
    let NativeExecutionOutputV1::Audit(audit) = &result.output else {
        panic!("audit expected");
    };
    assert!(audit.fills.bar.is_empty());
    assert!(audit.events.bar.is_empty());
    assert!(audit.detail_retention.truncated());
    assert!(result.target_audit.bar.is_empty());
    assert_shared_equal(&request.execute().unwrap(), &result);
}

fn liquidation_fixture(reason: i64) -> DirectTargetRequestV1 {
    let mut request = fixture(&[0.0, 10.0, 10.0, 10.0, 10.0], 1);
    let mut market = request.template.market().as_ref().clone();
    let maintenance = if reason == TARGET_LIQ_AFTER_REBALANCE {
        0.2
    } else {
        0.005
    };
    if reason == TARGET_LIQ_INTRABAR {
        market.lows[2] = 90.0;
    } else if reason == TARGET_LIQ_AFTER_FUNDING {
        market.funding[2] = 0.1;
        market.funding_mask[2] = true;
    }
    replace_template(
        &mut request,
        market,
        AccountModelV1::new(100.0, maintenance, 0.0, true).unwrap(),
        20.0,
    );
    request
}

fn costed_reduction_liquidation_fixture() -> DirectTargetRequestV1 {
    // Open with equity 31 - 20 = 11 above maintenance 10. A valid
    // one-lot reduction costs 2 and leaves equity at maintenance 9.
    let mut request = request(
        &[100.0; 5],
        1,
        &[0.0, 10.0, 9.0, 9.0, 9.0],
        31.0,
        0.02,
        0.0,
        0.0,
        0.0,
    );
    let market = request.template.market().as_ref().clone();
    replace_template(
        &mut request,
        market,
        AccountModelV1::new(31.0, 0.01, 0.0, false).unwrap(),
        100.0,
    );
    request
}

#[test]
fn every_direct_liquidation_branch_and_tail_completes_metric_work_without_clearing_fills() {
    for reason in [
        TARGET_LIQ_INTRABAR,
        TARGET_LIQ_AFTER_FUNDING,
        TARGET_LIQ_AFTER_REBALANCE,
    ] {
        let (request, expected_fills) = if reason == TARGET_LIQ_AFTER_REBALANCE {
            (costed_reduction_liquidation_fixture(), 2)
        } else {
            (liquidation_fixture(reason), 1)
        };
        let mut probe = ExecutionWorkProbeV1::new();
        let result = request.execute_observed(&mut probe).unwrap();
        assert_complete(
            &probe,
            ExecutionWorkRouteV1::DirectTarget,
            request.fingerprint(),
            5,
            expected_fills,
            expected_fills,
        );
        assert_eq!(result.output.score().liquidation_reason, reason);
        assert_eq!(result.output.score().final_positions, vec![0.0]);
        assert_eq!(result.output.score().final_equity, 0.0);
        assert_eq!(result.output.score().fill_count, expected_fills as i64);
        if reason == TARGET_LIQ_INTRABAR {
            assert_eq!(result.report_trade_count, 3);
        }
        assert_direct_equal(&request.execute().unwrap(), &result);
    }
}

#[test]
fn direct_maintenance_rejections_never_register_liquidation_or_fill_work() {
    let request = liquidation_fixture(TARGET_LIQ_AFTER_REBALANCE);
    let mut probe = ExecutionWorkProbeV1::new();
    let result = request.execute_observed(&mut probe).unwrap();
    assert_complete(
        &probe,
        ExecutionWorkRouteV1::DirectTarget,
        request.fingerprint(),
        5,
        4,
        0,
    );
    let score = result.output.score();
    assert!(!score.liquidated);
    assert_eq!(score.final_positions, vec![0.0]);
    assert_eq!(score.final_equity, 100.0);
    assert_eq!(score.fill_count, 0);
    assert_eq!(score.rejected_count, 4);
    assert_direct_equal(&request.execute().unwrap(), &result);
}

#[test]
fn every_shared_liquidation_branch_and_tail_completes_metric_work_without_clearing_fills() {
    for reason in [
        TARGET_LIQ_INTRABAR,
        TARGET_LIQ_AFTER_FUNDING,
        TARGET_LIQ_AFTER_REBALANCE,
    ] {
        let (request, expected_fills) = if reason == TARGET_LIQ_AFTER_REBALANCE {
            (costed_reduction_liquidation_fixture(), 2)
        } else {
            (liquidation_fixture(reason), 1)
        };
        for policy in POLICIES {
            let request = shared(request.clone(), policy);
            let mut probe = ExecutionWorkProbeV1::new();
            let result = request.execute_observed(&mut probe).unwrap();
            assert_complete(
                &probe,
                ExecutionWorkRouteV1::SharedPortfolioTarget,
                request.fingerprint(),
                5,
                expected_fills,
                expected_fills,
            );
            assert_eq!(result.output.score().liquidation_reason, reason);
            assert_eq!(result.output.score().final_positions, vec![0.0]);
            assert_eq!(result.output.score().final_equity, 0.0);
            assert_eq!(result.output.score().fill_count, expected_fills as i64);
            assert_shared_equal(&request.execute().unwrap(), &result);
        }
    }
}

#[test]
fn shared_post_cost_maintenance_guard_keeps_atomic_and_sequential_accounting() {
    // A is admissible. Adding B would leave equity 149.5 below
    // maintenance 150, even though both can satisfy initial margin.
    let mut request = request(
        &[100.0; 6],
        2,
        &[0.0, 0.0, 5.0, 10.0, 5.0, 10.0],
        151.0,
        0.001,
        0.0,
        0.0,
        0.0,
    );
    let market = request.template.market().as_ref().clone();
    replace_template(
        &mut request,
        market,
        AccountModelV1::new(151.0, 0.1, 0.0, false).unwrap(),
        20.0,
    );
    for policy in POLICIES {
        let request = shared(request.clone(), policy);
        let mut probe = ExecutionWorkProbeV1::new();
        let result = request.execute_observed(&mut probe).unwrap();
        let atomic = policy == PortfolioAdmissionPolicyV1::AllOrNoneRebalance;
        let (commands, fills) = if atomic { (4, 0) } else { (3, 1) };
        assert_complete(
            &probe,
            ExecutionWorkRouteV1::SharedPortfolioTarget,
            request.fingerprint(),
            3,
            commands,
            fills,
        );
        let score = result.output.score();
        assert!(!score.liquidated);
        assert_eq!(score.fill_count, fills as i64);
        assert_eq!(
            score.final_positions,
            vec![if atomic { 0.0 } else { 5.0 }, 0.0]
        );
        assert_eq!(score.final_equity, if atomic { 151.0 } else { 150.5 });
        assert_eq!(score.total_fee, if atomic { 0.0 } else { 0.5 });
        assert_eq!(score.total_turnover, if atomic { 0.0 } else { 500.0 });
        assert_eq!(score.rejected_count, if atomic { 4 } else { 2 });
        assert_shared_equal(&request.execute().unwrap(), &result);
    }
}

#[test]
fn shared_signed_deficit_keeps_costed_reductions_in_every_retention() {
    let mut inner = request(
        &[100.0, 100.0, 80.0, 80.0, 80.0],
        1,
        &[0.0, 8.0, 8.0, 0.0, 0.0],
        168.0,
        0.01,
        0.0,
        0.0,
        0.0,
    );
    let market = inner.template.market().as_ref().clone();
    replace_template(
        &mut inner,
        market,
        AccountModelV1::new(168.0, 0.0, 0.0, false).unwrap(),
        10.0,
    );
    let direct = inner.execute().unwrap();
    for policy in POLICIES {
        for (profile, limit) in RETENTIONS {
            let request = shared(with_retention(inner.clone(), profile, limit), policy);
            let mut probe = ExecutionWorkProbeV1::new();
            let observed = request.execute_observed(&mut probe).unwrap();
            let score = observed.output.score();
            assert_complete(
                &probe,
                ExecutionWorkRouteV1::SharedPortfolioTarget,
                request.fingerprint(),
                5,
                2,
                2,
            );
            assert_shared_equal(&request.execute().unwrap(), &observed);
            assert_eq!(score.final_positions, vec![0.0]);
            assert_eq!(score.final_equity, -6.4);
            assert_eq!(score.total_fee, 14.4);
            assert_eq!(score.fill_count, 2);
            assert!(!score.liquidated);
            assert_eq!(score.metrics_v2, direct.output.score().metrics_v2);
            assert!((score.metrics_v2.max_drawdown - 174.4 / 168.0).abs() < 1.0e-12);
        }
    }
}

#[test]
fn shared_nonzero_equity_targets_cannot_reverse_insolvent_inventory() {
    let mut inner = request(
        &[100.0, 100.0, 60.0, 60.0, 60.0],
        1,
        &[0.0, 4.0, 4.0, 0.0, 0.0],
        200.0,
        0.0,
        0.0,
        0.0,
        0.0,
    );
    let market = inner.template.market().as_ref().clone();
    replace_template(
        &mut inner,
        market,
        AccountModelV1::new(200.0, 0.0, 0.0, false).unwrap(),
        10.0,
    );
    for kind in [
        DirectTargetKindV1::Weight,
        DirectTargetKindV1::EquityFraction,
    ] {
        inner.kind = kind;
        refresh(&mut inner);
        for policy in POLICIES {
            let request = shared(inner.clone(), policy);
            let result = request.execute().unwrap();
            let score = result.output.score();
            assert_eq!(score.final_positions, vec![0.0]);
            assert_eq!(score.final_equity, -120.0);
            assert_eq!(score.fill_count, 2);
            assert_eq!(score.rejected_count, 1);
            assert_eq!(result.target_audit.accepted_units, [8.0, 8.0, 0.0]);
        }
    }
}

fn parity_fixture() -> DirectTargetRequestV1 {
    let mut request = request(
        &[
            100.0, 200.0, 101.0, 198.0, 99.0, 203.0, 102.0, 201.0, 100.0, 202.0,
        ],
        2,
        &[9.0, 9.0, 1.0, -1.0, 1.0, -1.0, -1.0, 1.0, 0.0, 0.0],
        10_000.0,
        0.0004,
        0.1,
        0.0,
        0.0,
    );
    let mut market = request.template.market().as_ref().clone();
    for (bar, timestamp) in market.timestamps_ns.iter_mut().enumerate() {
        *timestamp = bar as i64 * 86_400_000_000_000;
    }
    market.funding[4] = 0.001;
    market.funding[5] = -0.002;
    market.funding_mask[2] = true;
    replace_template(
        &mut request,
        market,
        AccountModelV1::new(10_000.0, 0.005, 0.0005, true).unwrap(),
        1.0,
    );
    request
}

#[test]
fn direct_observation_preserves_exact_score_compact_audit_metrics_and_fingerprints() {
    let mut reference = None;
    for (profile, limit) in RETENTIONS {
        let request = with_retention(parity_fixture(), profile, limit);
        let expected = request.execute().unwrap();
        let mut probe = ExecutionWorkProbeV1::new();
        let result = request.execute_observed(&mut probe).unwrap();
        assert_direct_equal(&expected, &result);
        assert_complete(
            &probe,
            ExecutionWorkRouteV1::DirectTarget,
            request.fingerprint(),
            5,
            6,
            6,
        );
        assert_eq!(result.output.score().metrics_v2.sample_count, 4);
        let economics = (result.output.score().clone(), result.terminal_fingerprint);
        if let Some(reference) = &reference {
            assert_eq!(reference, &economics);
        } else {
            reference = Some(economics);
        }
    }
}

#[test]
fn shared_observation_preserves_exact_score_compact_audit_metrics_and_fingerprints() {
    for policy in POLICIES {
        let mut reference = None;
        for (profile, limit) in RETENTIONS {
            let request = shared(with_retention(parity_fixture(), profile, limit), policy);
            let expected = request.execute().unwrap();
            let mut probe = ExecutionWorkProbeV1::new();
            let result = request.execute_observed(&mut probe).unwrap();
            assert_shared_equal(&expected, &result);
            let fills = if policy == PortfolioAdmissionPolicyV1::SequentialLegacy {
                6
            } else {
                8
            };
            assert_complete(
                &probe,
                ExecutionWorkRouteV1::SharedPortfolioTarget,
                request.fingerprint(),
                5,
                6,
                fills,
            );
            assert_eq!(result.output.score().metrics_v2.sample_count, 4);
            let economics = (result.output.score().clone(), result.terminal_fingerprint);
            if let Some(reference) = &reference {
                assert_eq!(reference, &economics);
            } else {
                reference = Some(economics);
            }
        }
    }
}

#[test]
fn preflight_failure_is_unstarted_but_metric_initialization_failure_is_started() {
    for metric_initialization in [false, true] {
        let mut inner = fixture(&[0.0, 1.0], 1);
        let mut market = inner.template.market().as_ref().clone();
        let mut account = inner.template.account();
        // Private fixture corruption isolates otherwise constructor-guarded failures.
        if metric_initialization {
            account.initial_capital = 0.0;
        } else {
            market.closes[1] = 0.0;
        }
        replace_template(&mut inner, market, account, 1.0);
        let mut probe = ExecutionWorkProbeV1::new();
        let original = inner.execute().err().unwrap();
        assert_eq!(inner.execute_observed(&mut probe).err(), Some(original));
        assert_failed_prefix(&probe, u64::from(metric_initialization), 0, 0, 0, 0);
        for policy in POLICIES {
            let request = shared(inner.clone(), policy);
            let mut probe = ExecutionWorkProbeV1::new();
            let original = request.execute().err().unwrap();
            assert_eq!(request.execute_observed(&mut probe).err(), Some(original));
            assert_failed_prefix(&probe, u64::from(metric_initialization), 0, 0, 0, 0);
        }
    }
}

#[test]
fn shared_resolution_failure_precedes_all_submissions_but_direct_keeps_committed_prefix() {
    let mut inner = fixture(&[0.0, 0.0, 1.0, 0.0], 2);
    inner.targets[3] = f64::NAN;
    refresh(&mut inner);
    let mut probe = ExecutionWorkProbeV1::new();
    let original = inner.execute().err().unwrap();
    assert_eq!(inner.execute_observed(&mut probe).err(), Some(original));
    assert_failed_prefix(&probe, 1, 2, 1, 1, 1);
    for policy in POLICIES {
        let request = shared(inner.clone(), policy);
        let mut probe = ExecutionWorkProbeV1::new();
        let original = request.execute().err().unwrap();
        assert_eq!(request.execute_observed(&mut probe).err(), Some(original));
        assert_failed_prefix(&probe, 1, 2, 1, 0, 0);
    }
}

#[test]
fn metric_error_preserves_live_commits_and_entered_but_incomplete_bar() {
    let mut inner = fixture(&[0.0, 1.0, 2.0, 2.0], 1);
    let mut market = inner.template.market().as_ref().clone();
    market.timestamps_ns[2] = -1;
    let account = inner.template.account();
    replace_template(&mut inner, market, account, 1.0);
    let mut probe = ExecutionWorkProbeV1::new();
    let original = inner.execute().err().unwrap();
    assert_eq!(inner.execute_observed(&mut probe).err(), Some(original));
    assert_failed_prefix(&probe, 1, 3, 2, 2, 2);
    for policy in POLICIES {
        let request = shared(inner.clone(), policy);
        let mut probe = ExecutionWorkProbeV1::new();
        let original = request.execute().err().unwrap();
        assert_eq!(request.execute_observed(&mut probe).err(), Some(original));
        assert_failed_prefix(&probe, 1, 3, 2, 2, 2);
    }
}

#[test]
fn guards_preserve_panic_progress_without_converting_unwind_to_a_result() {
    use std::panic::{AssertUnwindSafe, catch_unwind};

    let mut inner = fixture(&[0.0, 1.0], 1);
    inner.targets = vec![0.0].into_boxed_slice();
    refresh(&mut inner);
    let mut probe = ExecutionWorkProbeV1::new();
    assert!(
        catch_unwind(AssertUnwindSafe(|| {
            let _ = inner.execute_observed(&mut probe);
        }))
        .is_err()
    );
    let work = probe.snapshot();
    assert_eq!(work.status, ExecutionWorkStatusV1::Unwound);
    assert_eq!(work.account_starts, Some(1));
    assert_eq!(work.entered_scoring_bars, Some(2));
    assert_eq!(work.scored_bars, Some(1));
    assert_eq!(work.last_entered_bar, Some(1));
    assert_eq!(work.last_completed_bar, Some(0));
    assert!(!work.capture_complete);
    for policy in POLICIES {
        let request = shared(inner.clone(), policy);
        let mut probe = ExecutionWorkProbeV1::new();
        assert!(
            catch_unwind(AssertUnwindSafe(|| {
                let _ = request.execute_observed(&mut probe);
            }))
            .is_err()
        );
        let work = probe.snapshot();
        assert_eq!(work.status, ExecutionWorkStatusV1::Unwound);
        assert_eq!(work.account_starts, Some(1));
        assert_eq!(work.entered_scoring_bars, Some(2));
        assert_eq!(work.scored_bars, Some(1));
        assert_eq!(work.commands, Some(0));
        assert_eq!(work.fills, Some(0));
        assert!(!work.capture_complete);
    }
}

#[test]
fn immutable_request_reexecutes_with_fresh_probes_but_reuse_preserves_the_first_snapshot() {
    let inner = fixture(&[0.0, 1.0, 1.0], 1);
    let mut probe = ExecutionWorkProbeV1::new();
    let first = inner.execute_observed(&mut probe).unwrap();
    let frozen = probe.snapshot();
    assert_eq!(
        inner.execute_observed(&mut probe).err(),
        Some("execution work requires a fresh invocation probe".to_owned())
    );
    assert_eq!(probe.snapshot(), frozen);
    let mut fresh = ExecutionWorkProbeV1::new();
    let second = inner.execute_observed(&mut fresh).unwrap();
    assert_direct_equal(&first, &second);
    assert_eq!(probe.snapshot(), frozen);
    for policy in POLICIES {
        let request = shared(inner.clone(), policy);
        let mut probe = ExecutionWorkProbeV1::new();
        let first = request.execute_observed(&mut probe).unwrap();
        let frozen = probe.snapshot();
        assert_eq!(
            request.execute_observed(&mut probe).err(),
            Some("execution work requires a fresh invocation probe".to_owned())
        );
        assert_eq!(probe.snapshot(), frozen);
        let mut fresh = ExecutionWorkProbeV1::new();
        let second = request.execute_observed(&mut fresh).unwrap();
        assert_shared_equal(&first, &second);
        assert_eq!(probe.snapshot(), frozen);
    }
}

#[test]
fn market_windows_record_local_calendar_progress_not_source_offsets_or_requested_targets() {
    let mut inner = fixture(&[0.0; 6], 1);
    inner.template = Arc::new(inner.template.window(2, 5).unwrap());
    inner.targets = vec![99.0, 1.0, 1.0].into_boxed_slice();
    inner.tradable = vec![true; 3].into_boxed_slice();
    inner.stale = vec![false; 3].into_boxed_slice();
    refresh(&mut inner);
    let mut probe = ExecutionWorkProbeV1::new();
    inner.execute_observed(&mut probe).unwrap();
    assert_complete(
        &probe,
        ExecutionWorkRouteV1::DirectTarget,
        inner.fingerprint(),
        3,
        1,
        1,
    );
    for policy in POLICIES {
        let request = shared(inner.clone(), policy);
        let mut probe = ExecutionWorkProbeV1::new();
        request.execute_observed(&mut probe).unwrap();
        assert_complete(
            &probe,
            ExecutionWorkRouteV1::SharedPortfolioTarget,
            request.fingerprint(),
            3,
            1,
            1,
        );
    }
}
