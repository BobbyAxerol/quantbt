use super::*;
use std::sync::Arc;
use std::sync::atomic::{AtomicUsize, Ordering};

use numpy::PyReadonlyArray1;
use pyo3::exceptions::PyTypeError;
use pyo3::types::{PyList, PyModule};
use quantbt_domain::execution_work::{ExecutionWorkProbeV1, ExecutionWorkStatusV1};
use quantbt_domain::generated_contracts::CONTRACT_EVENT_LIFECYCLE_V2_NEXT_BAR_CLOSE;
use quantbt_domain::ids::{ExternalOrderId, SymbolId};
use quantbt_engine::FullMarketData;
use quantbt_execution::package::PackageScenarioScoreRowV2;
use quantbt_execution::{
    AccountModelV1, ExecutionContractV1, InstrumentTableV1, NativeExecutionTemplateV1,
};
use quantbt_package::{
    LegQuantitySourceV1, PackageExecutionPolicyV2, PackageId, PackageIntentV2, PackageLegIntentV2,
    ResidualRiskPolicyV1,
};

macro_rules! field {
    ($value:expr, $key:expr, $kind:ty) => {
        $value
            .get_item($key)
            .unwrap()
            .unwrap()
            .extract::<$kind>()
            .unwrap()
    };
}

fn row<'py>(snapshot: &Bound<'py, PyDict>, ordinal: usize) -> Bound<'py, PyDict> {
    snapshot
        .get_item("rows")
        .unwrap()
        .unwrap()
        .cast_into::<PyList>()
        .unwrap()
        .get_item(ordinal)
        .unwrap()
        .cast_into::<PyDict>()
        .unwrap()
}

fn snapshot<'py>(py: Python<'py>, capsule: &NativeActualWorkCaptureCore) -> Bound<'py, PyDict> {
    capsule.snapshot().unwrap().as_dict(py).unwrap()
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

fn batch(scenarios: Vec<Vec<PackageIntentV2>>) -> PackageScenarioBatchV2 {
    let template = NativeExecutionTemplateV1::new(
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
        AccountModelV1::new(1_000.0, 0.005, 0.0, false).unwrap(),
        ExecutionContractV1::new(CONTRACT_EVENT_LIFECYCLE_V2_NEXT_BAR_CLOSE).unwrap(),
    )
    .unwrap();
    PackageScenarioBatchV2::new(Arc::new(template), scenarios).unwrap()
}

fn fingerprints(count: usize) -> Vec<String> {
    (1..=count)
        .map(|value| format!("{value:02x}").repeat(32))
        .collect()
}

// Authored transport fixtures, not inferred observations of financial rows.
fn probe(ordinal: usize, outcome: PackageScenarioWorkOutcomeV1) -> ExecutionWorkSnapshotV1 {
    let mut probe = ExecutionWorkProbeV1::new();
    probe
        .start(
            ExecutionWorkRouteV1::GenericExecution,
            [ordinal as u8 + 1; 32],
        )
        .unwrap();
    probe.record_account_start();
    probe.enter_scoring_bar(0);
    probe.complete_scoring_bar(0, true);
    probe.enter_scoring_bar(1);
    probe.record_commands(2);
    probe.record_fills(1);
    match outcome {
        PackageScenarioWorkOutcomeV1::Success => {
            probe.complete_scoring_bar(1, false);
            probe.finish(true);
        }
        PackageScenarioWorkOutcomeV1::Error => probe.finish(false),
        PackageScenarioWorkOutcomeV1::Panic => probe.abandon(true),
    }
    probe.snapshot()
}

fn score(ordinal: usize) -> PackageScenarioScoreRowV2 {
    PackageScenarioScoreRowV2 {
        scenario_id: ordinal as u64,
        final_equity: 999.0,
        total_fee: 1.0,
        total_funding: 0.0,
        total_turnover: 100.0,
        fill_count: 1,
        rejected_count: 0,
        liquidated: false,
        package_count: 1,
        accepted_package_count: 1,
        residual_package_count: 0,
        residual_gross_notional_total: 0.0,
        outstanding_residual_gross_notional_total: 0.0,
        terminal_fingerprint: [9; 32],
        request_fingerprint: [ordinal as u8 + 1; 32],
    }
}

fn output(ordinals: &[usize]) -> PackageScenarioBatchOutputV2 {
    PackageScenarioBatchOutputV2 {
        rows: ordinals.iter().copied().map(score).collect(),
        worker_count: 1,
        native_entry_calls: 1,
        market_copy_bytes: 0,
    }
}

fn publish_successes(ticket: &WorkCaptureTicket, count: usize) {
    for ordinal in 0..count {
        let outcome = PackageScenarioWorkOutcomeV1::Success;
        publish(ticket, ordinal, probe(ordinal, outcome), outcome);
    }
}

#[test]
fn scenario_dictionary_off_on_preserves_every_field_dtype_bit_and_keyword_surface() {
    Python::initialize();
    Python::attach(|py| {
        let module = PyModule::new(py, "_quantbt_native").unwrap();
        crate::_quantbt_native(&module).unwrap();
        assert_eq!(
            module
                .getattr("PACKAGE_SCENARIO_ACTUAL_WORK_SCHEMA_VERSION")
                .unwrap()
                .extract::<u32>()
                .unwrap(),
            1
        );
        assert_eq!(
            module
                .getattr("EXECUTION_ACTUAL_WORK_CAPTURE_SCHEMA_VERSION")
                .unwrap()
                .extract::<u32>()
                .unwrap(),
            1
        );
        assert!(
            module
                .getattr("EXECUTION_ACTUAL_WORK_ROUTE_UNITS_V1")
                .is_ok()
        );

        for duplicate in [false, true] {
            let first = vec![intent(7, 1, 1.0)];
            let second = if duplicate {
                first.clone()
            } else {
                vec![intent(8, 1, 0.5)]
            };
            let batch = batch(vec![first, second]);
            let expected_fingerprints = batch.request_fingerprints();
            let core = Py::new(py, crate::NativePackageScenarioBatchCore { inner: batch }).unwrap();
            let bound = core.bind(py);
            assert_eq!(
                bound
                    .getattr("scenario_count")
                    .unwrap()
                    .extract::<usize>()
                    .unwrap(),
                2
            );
            let exposed = bound.getattr("request_fingerprints").unwrap();
            assert_eq!(
                exposed.extract::<Vec<String>>().unwrap(),
                expected_fingerprints
            );
            exposed
                .cast::<PyList>()
                .unwrap()
                .set_item(0, "mutated caller list")
                .unwrap();
            assert_eq!(
                bound
                    .getattr("request_fingerprints")
                    .unwrap()
                    .extract::<Vec<String>>()
                    .unwrap(),
                expected_fingerprints
            );

            let off = bound
                .call_method0("execute")
                .unwrap()
                .cast_into::<PyDict>()
                .unwrap();
            let capsule = Py::new(py, NativeActualWorkCaptureCore::new(2).unwrap()).unwrap();
            let kwargs = PyDict::new(py);
            kwargs.set_item("work_capture", &capsule).unwrap();
            let on = bound
                .call_method("execute", (), Some(&kwargs))
                .unwrap()
                .cast_into::<PyDict>()
                .unwrap();
            let mut off_keys = off.keys().extract::<Vec<String>>().unwrap();
            let mut on_keys = on.keys().extract::<Vec<String>>().unwrap();
            off_keys.sort();
            on_keys.sort();
            assert_eq!(off_keys, on_keys);
            assert_eq!(off_keys.len(), 19);
            for key in [
                "final_equity",
                "total_fee",
                "total_funding",
                "total_turnover",
                "residual_gross_notional_total",
                "outstanding_residual_gross_notional_total",
            ] {
                let expected = field!(off, key, PyReadonlyArray1<'_, f64>);
                let actual = field!(on, key, PyReadonlyArray1<'_, f64>);
                assert_eq!(
                    expected
                        .as_slice()
                        .unwrap()
                        .iter()
                        .map(|value| value.to_bits())
                        .collect::<Vec<_>>(),
                    actual
                        .as_slice()
                        .unwrap()
                        .iter()
                        .map(|value| value.to_bits())
                        .collect::<Vec<_>>()
                );
            }
            macro_rules! arrays_equal {
                ($kind:ty, $keys:expr) => {
                    for key in $keys {
                        let expected = field!(off, key, PyReadonlyArray1<'_, $kind>);
                        let actual = field!(on, key, PyReadonlyArray1<'_, $kind>);
                        assert_eq!(expected.as_slice().unwrap(), actual.as_slice().unwrap());
                    }
                };
            }
            arrays_equal!(
                u64,
                [
                    "scenario_id",
                    "package_count",
                    "accepted_package_count",
                    "residual_package_count"
                ]
            );
            arrays_equal!(i64, ["fill_count", "rejected_count"]);
            arrays_equal!(bool, ["liquidated"]);
            arrays_equal!(
                u8,
                ["terminal_fingerprint_bytes", "request_fingerprint_bytes"]
            );
            for (key, expected) in [
                ("fingerprint_width", 32),
                ("worker_count", 1),
                ("native_entry_calls", 1),
                ("market_copy_bytes", 0),
            ] {
                assert_eq!(field!(off, key, usize), expected);
                assert_eq!(field!(on, key, usize), expected);
            }
            let snapshot = snapshot(py, &capsule.borrow(py));
            assert!(field!(snapshot, "capture_complete", bool));
            for (ordinal, fingerprint) in expected_fingerprints.iter().enumerate() {
                let row = row(&snapshot, ordinal);
                assert_eq!(field!(row, "input_ordinal", usize), ordinal);
                assert_eq!(field!(row, "scenario_id", usize), ordinal);
                assert_eq!(field!(row, "output_ordinal", usize), ordinal);
                assert_eq!(field!(row, "request_fingerprint", String), *fingerprint);
                assert_eq!(field!(row, "route", String), "GENERIC_EXECUTION");
                for key in [
                    "runtime_id",
                    "runtime_generation",
                    "candidate_id",
                    "fold_id",
                ] {
                    assert!(row.get_item(key).unwrap().unwrap().is_none());
                }
                assert_eq!(field!(row, "account_starts", u64), 1);
                assert_eq!(field!(row, "commands", u64), 1);
                assert_eq!(field!(row, "fills", u64), 1);
            }
        }
    });
}

#[test]
fn scenario_capture_off_is_lazy_and_keeps_original_execution_and_error_flow() {
    Python::initialize();
    Python::attach(|py| {
        let value = run(
            py,
            None,
            || panic!("capture-off must not construct identities"),
            |ticket| {
                assert!(ticket.is_none());
                Ok(output(&[0, 1]))
            },
            |output| Ok(output.rows.len()),
        )
        .unwrap();
        assert_eq!(value, 2);
        let error = run::<usize>(
            py,
            None,
            || panic!("capture-off identity"),
            |ticket| {
                assert!(ticket.is_none());
                Err("original scenario error".into())
            },
            |_| panic!("failed execution must skip adaptation"),
        )
        .unwrap_err();
        assert!(error.is_instance_of::<PyValueError>(py));
        assert!(error.to_string().contains("original scenario error"));
    });
}

#[test]
fn scenario_error_freezes_original_received_prefix_and_unknown_unentered_suffix() {
    Python::initialize();
    Python::attach(|py| {
        let batch = batch(vec![
            vec![intent(7, 1, 1.0)],
            vec![intent(8, 1, 1.0), intent(u64::MAX, 2, -1.0)],
            vec![intent(9, 1, 0.5)],
        ]);
        let expected_error = batch.score().unwrap_err();
        let capsule = NativeActualWorkCaptureCore::new(3).unwrap();
        let error = execute(py, &batch, Some(&capsule)).unwrap_err();
        assert!(error.is_instance_of::<PyValueError>(py));
        assert!(error.to_string().contains(&expected_error));
        let snapshot = snapshot(py, &capsule);
        assert_eq!(field!(snapshot, "call_status", String), "FAILED");
        assert_eq!(field!(snapshot, "received_rows", usize), 2);
        assert_eq!(
            field!(row(&snapshot, 0), "outcome", String),
            "NATIVE_SUCCESS"
        );
        let failed = row(&snapshot, 1);
        assert_eq!(field!(failed, "outcome", String), "NATIVE_ERROR");
        assert_eq!(field!(failed, "native_status", String), "FAILED");
        assert_eq!(field!(failed, "account_starts", u64), 1);
        assert_eq!(field!(failed, "commands", u64), 1);
        assert_eq!(field!(failed, "fills", u64), 1);
        let suffix = row(&snapshot, 2);
        assert!(!field!(suffix, "received", bool));
        assert_eq!(field!(suffix, "capture_status", String), "UNRECEIVED");
        assert_eq!(field!(suffix, "unavailable_reason", String), "NOT_RECEIVED");
        for key in [
            "account_starts",
            "commands",
            "fills",
            "native_status",
            "outcome",
        ] {
            assert!(suffix.get_item(key).unwrap().unwrap().is_none());
        }
        for ordinal in 0..3 {
            assert!(
                row(&snapshot, ordinal)
                    .get_item("output_ordinal")
                    .unwrap()
                    .unwrap()
                    .is_none()
            );
        }
    });
}

#[test]
fn scenario_panic_resumes_identical_payload_with_received_prefix_and_unknown_suffix() {
    Python::initialize();
    Python::attach(|py| {
        let capsule = NativeActualWorkCaptureCore::new(3).unwrap();
        let original = Arc::new("original scenario panic".to_owned());
        let sent = Arc::clone(&original);
        let result = panic::catch_unwind(AssertUnwindSafe(|| {
            let _ = run::<usize>(
                py,
                Some(&capsule),
                || roster(fingerprints(3)),
                |ticket| {
                    let ticket = ticket.unwrap();
                    publish_successes(&ticket, 1);
                    let outcome = PackageScenarioWorkOutcomeV1::Panic;
                    let prefix = probe(1, outcome);
                    assert_eq!(prefix.status, ExecutionWorkStatusV1::Unwound);
                    publish(&ticket, 1, prefix, outcome);
                    panic::panic_any(sent);
                },
                |_| panic!("panic must skip adaptation"),
            );
        }));
        let payload = result.unwrap_err();
        assert!(Arc::ptr_eq(
            payload.downcast_ref::<Arc<String>>().unwrap(),
            &original
        ));
        let snapshot = snapshot(py, &capsule);
        assert_eq!(field!(snapshot, "call_status", String), "UNWOUND");
        assert_eq!(field!(snapshot, "received_rows", usize), 2);
        let prefix = row(&snapshot, 1);
        assert_eq!(field!(prefix, "outcome", String), "NATIVE_PANIC");
        assert_eq!(field!(prefix, "native_status", String), "UNWOUND");
        assert_eq!(field!(prefix, "fills", u64), 1);
        assert!(!field!(prefix, "capture_complete", bool));
        let suffix = row(&snapshot, 2);
        assert!(!field!(suffix, "received", bool));
        assert!(
            suffix
                .get_item("account_starts")
                .unwrap()
                .unwrap()
                .is_none()
        );
        assert!(suffix.get_item("outcome").unwrap().unwrap().is_none());
    });
}

#[test]
fn scenario_adapter_failure_keeps_original_python_error_and_all_native_prefixes() {
    Python::initialize();
    Python::attach(|py| {
        let capsule = NativeActualWorkCaptureCore::new(2).unwrap();
        let original = PyTypeError::new_err("original scenario dictionary failure");
        let sent = original.clone_ref(py);
        let error = run::<usize>(
            py,
            Some(&capsule),
            || roster(fingerprints(2)),
            |ticket| {
                publish_successes(&ticket.unwrap(), 2);
                Ok(output(&[0, 1]))
            },
            |_| {
                assert!(capsule.snapshot().is_err());
                Err(sent)
            },
        )
        .unwrap_err();
        assert!(error.value(py).is(original.value(py)));
        let snapshot = snapshot(py, &capsule);
        assert_eq!(field!(snapshot, "call_status", String), "FAILED");
        assert_eq!(field!(snapshot, "received_rows", usize), 2);
        for ordinal in 0..2 {
            let row = row(&snapshot, ordinal);
            assert_eq!(field!(row, "native_status", String), "COMPLETE");
            assert_eq!(field!(row, "outcome", String), "NATIVE_SUCCESS");
            assert_eq!(field!(row, "fills", u64), 1);
            assert!(row.get_item("output_ordinal").unwrap().unwrap().is_none());
        }
    });
}

#[test]
fn scenario_capacity_identity_and_capsule_reuse_fail_before_execution() {
    Python::initialize();
    Python::attach(|py| {
        let calls = AtomicUsize::new(0);
        let short = NativeActualWorkCaptureCore::new(1).unwrap();
        let invalid = NativeActualWorkCaptureCore::new(2).unwrap();
        for (capsule, ids) in [
            (&short, fingerprints(2)),
            (&invalid, vec!["not a fingerprint".into()]),
        ] {
            let result = run::<usize>(
                py,
                Some(capsule),
                || roster(ids),
                |_| {
                    calls.fetch_add(1, Ordering::Relaxed);
                    Ok(output(&[0, 1]))
                },
                |_| Ok(1),
            );
            assert!(result.is_err());
            assert!(capsule.snapshot().is_err());
        }
        assert_eq!(calls.load(Ordering::Relaxed), 0);
        let capsule = NativeActualWorkCaptureCore::new(2).unwrap();
        run(
            py,
            Some(&capsule),
            || roster(fingerprints(2)),
            |ticket| {
                calls.fetch_add(1, Ordering::Relaxed);
                publish_successes(&ticket.unwrap(), 2);
                Ok(output(&[0, 1]))
            },
            |_| Ok(()),
        )
        .unwrap();
        let saved = snapshot(py, &capsule);
        let reused = run::<usize>(
            py,
            Some(&capsule),
            || roster(fingerprints(2)),
            |_| {
                calls.fetch_add(1, Ordering::Relaxed);
                Ok(output(&[0, 1]))
            },
            |_| Ok(1),
        );
        assert!(reused.is_err());
        assert_eq!(calls.load(Ordering::Relaxed), 1);
        assert!(saved.eq(snapshot(py, &capsule)).unwrap());
    });
}

#[test]
fn scenario_mapping_follows_only_successfully_adapted_original_rows() {
    Python::initialize();
    Python::attach(|py| {
        let capsule = NativeActualWorkCaptureCore::new(2).unwrap();
        run(
            py,
            Some(&capsule),
            || roster(fingerprints(2)),
            |ticket| {
                publish_successes(&ticket.unwrap(), 2);
                Ok(output(&[1]))
            },
            |output| {
                assert!(capsule.snapshot().is_err());
                assert_eq!(output.rows[0].scenario_id, 1);
                Ok(())
            },
        )
        .unwrap();
        let snapshot = snapshot(py, &capsule);
        assert!(!field!(snapshot, "capture_complete", bool));
        assert!(
            row(&snapshot, 0)
                .get_item("output_ordinal")
                .unwrap()
                .unwrap()
                .is_none()
        );
        assert_eq!(field!(row(&snapshot, 1), "output_ordinal", usize), 0);
    });
}

#[test]
fn scenario_frozen_snapshot_outlives_capsule_and_independent_calls() {
    Python::initialize();
    Python::attach(|py| {
        let capsule = NativeActualWorkCaptureCore::new(2).unwrap();
        run(
            py,
            Some(&capsule),
            || roster(fingerprints(2)),
            |ticket| {
                publish_successes(&ticket.unwrap(), 2);
                Ok(output(&[0, 1]))
            },
            |_| Ok(()),
        )
        .unwrap();
        let saved = capsule.snapshot().unwrap();
        let before = saved.as_dict(py).unwrap();
        drop(capsule);
        let next = NativeActualWorkCaptureCore::new(2).unwrap();
        run(
            py,
            Some(&next),
            || roster(fingerprints(2)),
            |ticket| {
                publish_successes(&ticket.unwrap(), 2);
                Ok(output(&[0, 1]))
            },
            |_| Ok(()),
        )
        .unwrap();
        assert_ne!(
            field!(before, "call_id", u64),
            field!(snapshot(py, &next), "call_id", u64)
        );
        assert!(saved.as_dict(py).unwrap().eq(&before).unwrap());
    });
}
