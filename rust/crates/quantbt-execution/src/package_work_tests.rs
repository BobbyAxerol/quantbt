use super::*;
use crate::{AccountModelV1, ExecutionContractV1, InstrumentTableV1};
use quantbt_domain::execution_work::{ExecutionWorkRouteV1, ExecutionWorkStatusV1};
use quantbt_domain::generated_contracts::CONTRACT_EVENT_LIFECYCLE_V2_NEXT_BAR_CLOSE;
use quantbt_domain::ids::{ExternalOrderId, SymbolId};
use quantbt_engine::FullMarketData;
use quantbt_package::{
    LegQuantitySourceV1, PackageExecutionPolicyV2, PackageId, PackageLegIntentV2,
    ResidualRiskPolicyV1,
};

fn template() -> Arc<NativeExecutionTemplateV1> {
    Arc::new(
        NativeExecutionTemplateV1::new(
            Arc::new(
                FullMarketData::new(
                    vec![0, 1, 2, 3, 4],
                    vec![100.0; 5],
                    vec![100.0; 5],
                    vec![100.0; 5],
                    vec![100.0; 5],
                    vec![1_000.0; 5],
                    vec![0.0, 0.0, 0.0, 0.001, 0.0],
                    vec![false, false, false, true, false],
                    1,
                )
                .unwrap(),
            ),
            InstrumentTableV1::sequential(vec![1.0], vec![5.0], vec![0.001]).unwrap(),
            AccountModelV1::new(1_000.0, 0.005, 0.0, true).unwrap(),
            ExecutionContractV1::new(CONTRACT_EVENT_LIFECYCLE_V2_NEXT_BAR_CLOSE).unwrap(),
        )
        .unwrap(),
    )
}

fn intent(id: u64, bar: usize, quantity: f64) -> PackageIntentV2 {
    PackageIntentV2 {
        package_id: PackageId(id),
        command_bar: bar,
        execution_policy: PackageExecutionPolicyV2::Sequential,
        residual_policy: ResidualRiskPolicyV1::Record,
        legs: vec![PackageLegIntentV2 {
            order_id: ExternalOrderId(100 + bar as i64),
            symbol: SymbolId(0),
            signed_qty: quantity,
            quantity_source: LegQuantitySourceV1::Fixed,
            source_leg: -1,
            quantity_ratio: 1.0,
            fill_fraction: 1.0,
            qty_step: 0.0,
            min_qty: 0.0,
            min_notional: 0.0,
            source_age_ns: 0,
            venue_code: 1,
            venue_sequence: 0,
        }]
        .into_boxed_slice(),
        max_staleness_ns: 0,
    }
}

fn assert_row_bits(expected: &PackageScenarioScoreRowV2, actual: &PackageScenarioScoreRowV2) {
    assert_eq!(
        [
            expected.final_equity.to_bits(),
            expected.total_fee.to_bits(),
            expected.total_funding.to_bits(),
            expected.total_turnover.to_bits(),
            expected.residual_gross_notional_total.to_bits(),
            expected.outstanding_residual_gross_notional_total.to_bits(),
        ],
        [
            actual.final_equity.to_bits(),
            actual.total_fee.to_bits(),
            actual.total_funding.to_bits(),
            actual.total_turnover.to_bits(),
            actual.residual_gross_notional_total.to_bits(),
            actual.outstanding_residual_gross_notional_total.to_bits(),
        ]
    );
    assert_eq!(
        (
            expected.scenario_id,
            expected.fill_count,
            expected.rejected_count,
            expected.liquidated,
            expected.package_count,
            expected.accepted_package_count,
            expected.residual_package_count,
            expected.terminal_fingerprint,
            expected.request_fingerprint,
        ),
        (
            actual.scenario_id,
            actual.fill_count,
            actual.rejected_count,
            actual.liquidated,
            actual.package_count,
            actual.accepted_package_count,
            actual.residual_package_count,
            actual.terminal_fingerprint,
            actual.request_fingerprint,
        )
    );
}

#[test]
fn scenario_observation_preserves_all_score_bits_and_ordered_duplicate_fingerprints() {
    for duplicate in [false, true] {
        let first = vec![intent(7, 1, 1.0)];
        let second = if duplicate {
            first.clone()
        } else {
            vec![intent(8, 1, 0.5)]
        };
        let batch = PackageScenarioBatchV2::new(template(), vec![first, second]).unwrap();
        let fingerprints = batch.request_fingerprints();
        assert_eq!(batch.scenario_count(), 2);
        assert_eq!(fingerprints[0] == fingerprints[1], duplicate);
        let mut detached = fingerprints.clone();
        detached[0].clear();
        assert_eq!(batch.request_fingerprints(), fingerprints);

        let expected = batch.score().unwrap();
        let mut observations = Vec::new();
        let actual = batch
            .score_observed(&mut |ordinal, probe, outcome| {
                observations.push((ordinal, probe, outcome));
            })
            .unwrap();
        assert_eq!(actual.worker_count, expected.worker_count);
        assert_eq!(actual.native_entry_calls, expected.native_entry_calls);
        assert_eq!(actual.market_copy_bytes, expected.market_copy_bytes);
        assert_eq!(actual.rows.len(), 2);
        assert_eq!(observations.len(), 2);
        for (ordinal, (expected, actual)) in expected.rows.iter().zip(&actual.rows).enumerate() {
            assert_row_bits(expected, actual);
            let (observed_ordinal, probe, outcome) = &observations[ordinal];
            assert_eq!(*observed_ordinal, ordinal);
            assert_eq!(*outcome, PackageScenarioWorkOutcomeV1::Success);
            assert_eq!(probe.route, Some(ExecutionWorkRouteV1::GenericExecution));
            assert_eq!(
                probe.request_fingerprint,
                batch.requests[ordinal].fingerprint()
            );
            assert_eq!(probe.request_fingerprint, actual.request_fingerprint);
            assert_eq!(probe.status, ExecutionWorkStatusV1::Complete);
            assert_eq!(probe.account_starts, Some(1));
            assert_eq!(probe.scored_bars, Some(5));
            assert_eq!(probe.opening_baseline_observations, Some(1));
            assert_eq!(probe.commands, Some(1));
            assert_eq!(probe.fills, Some(1));
            assert!(probe.capture_complete);
            assert!(actual.total_fee > 0.0);
            assert!(actual.total_funding.abs() > 0.0);
            let quantity = if ordinal == 0 || duplicate { 1.0 } else { 0.5 };
            assert!((actual.total_funding - 100.0 * quantity * 0.001).abs() < 1e-12);
        }
    }
}

#[test]
fn scenario_reusable_runner_resets_accounts_and_snapshots_outlive_the_batch() {
    let template = template();
    let following = vec![intent(8, 1, 0.5)];
    let batch = PackageScenarioBatchV2::new(
        Arc::clone(&template),
        vec![vec![intent(7, 1, 3.0)], following.clone()],
    )
    .unwrap();
    let mut snapshots = Vec::new();
    let output = batch
        .score_observed(&mut |_, probe, _| snapshots.push(probe))
        .unwrap();
    let mut independent = PackageScenarioBatchV2::new(template, vec![following])
        .unwrap()
        .score()
        .unwrap()
        .rows[0];
    independent.scenario_id = 1;
    assert_row_bits(&independent, &output.rows[1]);
    let saved = snapshots.clone();
    batch
        .score_observed(&mut |ordinal, probe, _| assert_eq!(probe, saved[ordinal]))
        .unwrap();
    drop(batch);
    assert_eq!(snapshots, saved);
}

#[test]
fn scenario_error_publishes_original_committed_prefix_and_never_enters_suffix() {
    let batch = PackageScenarioBatchV2::new(
        template(),
        vec![
            vec![intent(7, 1, 1.0)],
            vec![intent(8, 1, 1.0), intent(u64::MAX, 2, -1.0)],
            vec![intent(9, 1, 0.5)],
        ],
    )
    .unwrap();
    let expected_error = batch.score().unwrap_err();
    let mut observations = Vec::new();
    let actual_error = batch
        .score_observed(&mut |ordinal, probe, outcome| {
            observations.push((ordinal, probe, outcome));
        })
        .unwrap_err();
    assert_eq!(actual_error, expected_error);
    assert!(actual_error.contains("package_id exceeds canonical group ID range"));
    assert_eq!(observations.len(), 2);
    assert_eq!(observations[0].0, 0);
    assert_eq!(observations[0].2, PackageScenarioWorkOutcomeV1::Success);
    let (ordinal, prefix, outcome) = &observations[1];
    assert_eq!(*ordinal, 1);
    assert_eq!(*outcome, PackageScenarioWorkOutcomeV1::Error);
    assert_eq!(prefix.status, ExecutionWorkStatusV1::Failed);
    assert_eq!(prefix.request_fingerprint, batch.requests[1].fingerprint());
    assert_eq!(prefix.account_starts, Some(1));
    assert_eq!(prefix.commands, Some(1));
    assert_eq!(prefix.fills, Some(1));
    assert!(prefix.capture_complete);
}

#[test]
fn scenario_probe_unwind_is_published_before_resuming_the_identical_payload() {
    let original = Arc::new("original scenario panic".to_owned());
    let sent = Arc::clone(&original);
    let mut observation = None;
    let result = panic::catch_unwind(AssertUnwindSafe(|| {
        observe_request::<()>(
            1,
            &mut |ordinal, probe, outcome| observation = Some((ordinal, probe, outcome)),
            |probe| {
                let mut run = probe
                    .begin(ExecutionWorkRouteV1::GenericExecution, [3; 32])
                    .unwrap();
                run.probe().record_account_start();
                run.probe().enter_scoring_bar(0);
                run.probe().complete_scoring_bar(0, true);
                run.probe().enter_scoring_bar(1);
                run.probe().record_commands(2);
                run.probe().record_fills(1);
                panic::panic_any(sent);
            },
        )
    }));
    let payload = result.unwrap_err();
    assert!(Arc::ptr_eq(
        payload.downcast_ref::<Arc<String>>().unwrap(),
        &original
    ));
    let (ordinal, prefix, outcome) = observation.unwrap();
    assert_eq!(ordinal, 1);
    assert_eq!(outcome, PackageScenarioWorkOutcomeV1::Panic);
    assert_eq!(prefix.status, ExecutionWorkStatusV1::Unwound);
    assert_eq!(prefix.commands, Some(2));
    assert_eq!(prefix.fills, Some(1));
    assert!(!prefix.capture_complete);
}
