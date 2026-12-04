//! Shared authoritative results with explicit, detached Python cold exports.

use std::sync::Arc;

use numpy::PyArray1;
use pyo3::prelude::*;
use pyo3::types::{PyDict, PyTuple};
use quantbt_engine::{AuditRetentionV1, NativeExecutionOutputV1, StaticOutputProfile};
use quantbt_execution::chronological_request::{
    NATIVE_CHRONOLOGICAL_REQUEST_SCHEMA_V2, NativeChronologicalResultV2,
};

use crate::session_chronology::{encode_order_transition, encode_record};
use crate::{
    NativeAuditFieldsCore, NativeMetricFieldsCore, NativePathFieldsCore, NativeScoreFieldsCore,
    NativeTerminalStateCore, add_audit_fields, add_path_fields, add_score_fields,
    add_terminal_state_fields, native_metric_payload,
};

pub(crate) const OUTPUT_SCHEMA: &str = "quantbt.native_event.chronological_output.v2";

#[pyclass(
    frozen,
    name = "NativeChronologicalOutputV2",
    module = "_quantbt_native"
)]
pub(crate) struct NativeChronologicalOutputCore {
    result: Arc<NativeChronologicalResultV2>,
}

impl NativeChronologicalOutputCore {
    pub(crate) fn new(result: Arc<NativeChronologicalResultV2>) -> Self {
        Self { result }
    }
}

#[pymethods]
impl NativeChronologicalOutputCore {
    #[getter]
    fn schema(&self) -> &'static str {
        OUTPUT_SCHEMA
    }

    #[getter]
    fn request_schema(&self) -> &'static str {
        NATIVE_CHRONOLOGICAL_REQUEST_SCHEMA_V2
    }

    #[getter]
    fn request_version(&self) -> u16 {
        self.result.request_version
    }

    #[getter]
    fn protocol_version(&self) -> u16 {
        self.result.protocol_version
    }

    #[getter]
    fn output_version(&self) -> u16 {
        self.result.score().output_version
    }

    #[getter]
    fn fingerprint(&self) -> String {
        self.result.fingerprint_hex()
    }

    #[getter]
    fn template_fingerprint(&self) -> String {
        self.result.template_fingerprint_hex()
    }

    #[getter]
    fn policy_fingerprint(&self) -> String {
        self.result.policy_fingerprint_hex()
    }

    #[getter]
    fn output_profile(&self) -> &'static str {
        match self.result.output.accounting.profile() {
            StaticOutputProfile::Score => "score",
            StaticOutputProfile::Compact => "compact",
            StaticOutputProfile::Audit => "audit",
        }
    }

    #[getter]
    fn final_equity(&self) -> f64 {
        self.result.score().final_equity
    }

    #[getter]
    fn final_positions(&self, py: Python<'_>) -> Py<PyArray1<f64>> {
        PyArray1::from_vec(py, self.result.score().final_positions.clone()).unbind()
    }

    #[getter]
    fn total_fee(&self) -> f64 {
        self.result.score().total_fee
    }

    #[getter]
    fn total_turnover(&self) -> f64 {
        self.result.score().total_turnover
    }

    #[getter]
    fn total_funding(&self) -> f64 {
        self.result.score().total_funding
    }

    #[getter]
    fn fill_count(&self) -> i64 {
        self.result.score().fill_count
    }

    #[getter]
    fn event_count(&self) -> i64 {
        self.result.score().event_count
    }

    #[getter]
    fn rejected_count(&self) -> i64 {
        self.result.score().rejected_count
    }

    #[getter]
    fn canceled_count(&self) -> i64 {
        self.result.score().canceled_count
    }

    #[getter]
    fn max_initial_margin(&self) -> f64 {
        self.result.score().max_initial_margin
    }

    #[getter]
    fn max_maintenance_margin(&self) -> f64 {
        self.result.score().max_maintenance_margin
    }

    #[getter]
    fn liquidated(&self) -> bool {
        self.result.score().liquidated
    }

    #[getter]
    fn liquidation_bar(&self) -> i64 {
        self.result.score().liquidation_bar
    }

    #[getter]
    fn liquidation_reason(&self) -> i64 {
        self.result.score().liquidation_reason
    }

    #[getter]
    fn metrics(&self, py: Python<'_>) -> PyResult<Py<PyDict>> {
        native_metric_payload(
            py,
            &NativeMetricFieldsCore::from_native(self.result.score()),
        )
    }

    #[getter]
    fn public_event_score(&self, py: Python<'_>) -> PyResult<Option<Py<PyDict>>> {
        self.result
            .public_event_score
            .map(|score| {
                crate::chronological_public_score::encode_output(
                    py,
                    self.result.template_fingerprint,
                    score,
                )
                .map(Bound::unbind)
            })
            .transpose()
    }

    #[getter]
    fn audit_complete(&self) -> Option<bool> {
        self.result.output.audit_complete()
    }

    /// COLD: copy retained columns only when the caller explicitly requests them.
    fn as_dict(&self, py: Python<'_>) -> PyResult<Py<PyDict>> {
        let payload = PyDict::new(py);
        payload.set_item("schema", self.schema())?;
        payload.set_item("request_schema", self.request_schema())?;
        payload.set_item("request_version", self.request_version())?;
        payload.set_item("protocol_version", self.protocol_version())?;
        payload.set_item("output_version", self.output_version())?;
        payload.set_item("request_fingerprint", self.fingerprint())?;
        payload.set_item("template_fingerprint", self.template_fingerprint())?;
        payload.set_item("policy_fingerprint", self.policy_fingerprint())?;
        payload.set_item("output_profile", self.output_profile())?;
        payload.set_item("audit_complete", self.audit_complete())?;
        let requirements = self.result.requirements;
        payload.set_item("retain_paths", requirements.retain_paths)?;
        payload.set_item("retain_detail", requirements.retain_detail)?;
        payload.set_item("detail_row_limit", requirements.detail_row_limit)?;
        payload.set_item("detail_retention", py.None())?;
        payload.set_item("terminal_state_v1", py.None())?;
        if let Some(score) = self.public_event_score(py)? {
            payload.set_item("public_event_score_v1", score)?;
        }

        let score = NativeScoreFieldsCore::from_native(py, self.result.score().clone());
        add_score_fields(py, &payload, &score)?;
        match &self.result.output.accounting {
            NativeExecutionOutputV1::Score(_) => {}
            NativeExecutionOutputV1::Compact(output) => {
                let paths = NativePathFieldsCore::from_native(py, output.paths.clone());
                add_path_fields(py, &payload, &paths)?;
            }
            NativeExecutionOutputV1::Audit(output) => {
                let paths = NativePathFieldsCore::from_native(py, output.compact.paths.clone());
                add_path_fields(py, &payload, &paths)?;
                let audit = NativeAuditFieldsCore::from_native(
                    py,
                    output.fills.clone(),
                    output.events.clone(),
                );
                add_audit_fields(py, &payload, &audit)?;
                payload.set_item(
                    "detail_retention",
                    encode_retention(py, output.detail_retention)?,
                )?;
                if let Some(state) = &output.terminal_state {
                    let state = NativeTerminalStateCore::from_native(py, state.clone());
                    add_terminal_state_fields(py, &payload, &state)?;
                }
            }
        }
        if let Some(chronology) = &self.result.output.chronology {
            let sidecar = encode_retention(py, chronology.retention)?;
            let mut bars = Vec::with_capacity(chronology.bars.len());
            for bar in &chronology.bars {
                let records = bar
                    .records
                    .iter()
                    .map(|record| encode_record(py, record))
                    .collect::<PyResult<Vec<_>>>()?;
                let commands = bar.commands.iter().map(|command| {
                    (
                        command.local_row,
                        command.source_command_index,
                        command.action,
                        command.order_id,
                        command.target_id,
                        command.accepted,
                        command.reject_code,
                        command.canceled_count,
                        command.legacy_event_start,
                        command.legacy_event_end,
                    )
                });
                let orders = bar
                    .orders
                    .iter()
                    .map(|order| encode_order_transition(py, order))
                    .collect::<PyResult<Vec<_>>>()?;
                bars.push((
                    bar.bar,
                    PyTuple::new(py, records)?,
                    PyTuple::new(py, commands)?,
                    PyTuple::new(py, orders)?,
                ));
            }
            sidecar.set_item("bars", PyTuple::new(py, bars)?)?;
            payload.set_item("chronology", sidecar)?;
        } else {
            payload.set_item("chronology", py.None())?;
        }
        Ok(payload.unbind())
    }
}

fn encode_retention(py: Python<'_>, retention: AuditRetentionV1) -> PyResult<Bound<'_, PyDict>> {
    let payload = PyDict::new(py);
    payload.set_item("row_limit", retention.row_limit)?;
    payload.set_item("retained_rows", retention.retained_rows)?;
    payload.set_item("dropped_rows", retention.dropped_rows)?;
    payload.set_item("truncated", retention.truncated())?;
    Ok(payload)
}

#[cfg(test)]
mod tests {
    use super::*;
    use numpy::PyArrayMethods;
    use pyo3::types::{PyAny, PyInt};
    use quantbt_engine::output::NativeTerminalStateOutputV1;
    use quantbt_engine::session::chronology::{
        ChronologicalCommandDispositionV1, ChronologicalLiquidationV1,
        ChronologicalOrderTransitionV1, ChronologyPhaseV1, ChronologyPointV1, ChronologyRecordV1,
    };
    use quantbt_engine::{
        ChronologicalAuditV1, ChronologicalBarAuditV1, NativeAuditOutputV1,
        NativeChronologicalOutputV1, NativeCompactOutputV1, NativeEventOutputV1,
        NativeFillOutputV1, NativeMetricSnapshotV2, NativePathOutputV1, NativeScoreOutputV1,
        OutputRequirementsV1,
    };
    use quantbt_execution::NATIVE_EXECUTION_PROTOCOL_VERSION_V1;
    use quantbt_execution::chronological_request::NATIVE_CHRONOLOGICAL_REQUEST_VERSION_V2;

    const EXACT_ID: i64 = (1_i64 << 53) + 1;

    fn score() -> NativeScoreOutputV1 {
        NativeScoreOutputV1 {
            final_equity: 1_234.5,
            final_positions: vec![2.0, -3.0],
            total_fee: 1.25,
            total_turnover: 456.0,
            total_funding: -0.75,
            fill_count: 1,
            event_count: 1,
            rejected_count: 2,
            canceled_count: 3,
            max_initial_margin: 50.0,
            max_maintenance_margin: 5.0,
            metrics_v2: Box::new(NativeMetricSnapshotV2 {
                final_equity: 1_234.5,
                total_return: 0.2345,
                sharpe: 2.5,
                sample_count: 7,
                ..NativeMetricSnapshotV2::default()
            }),
            ..NativeScoreOutputV1::default()
        }
    }

    fn paths() -> NativePathOutputV1 {
        NativePathOutputV1 {
            equity: vec![1_234.5],
            positions: vec![2.0, -3.0],
            fees: vec![1.25],
            turnover: vec![456.0],
            funding: vec![-0.75],
            initial_margin: vec![50.0],
            maintenance_margin: vec![5.0],
        }
    }

    fn terminal() -> NativeTerminalStateOutputV1 {
        NativeTerminalStateOutputV1 {
            command_index: vec![EXACT_ID],
            sorted_index: vec![0],
            original_index: vec![-1],
            command_bar: vec![1],
            action: vec![0],
            order_id: vec![EXACT_ID],
            target_id: vec![-1],
            symbol: vec![0],
            side: vec![1],
            order_type: vec![0],
            tif: vec![0],
            reduce_only: vec![false],
            parent_id: vec![-1],
            group_id: vec![-1],
            oco_id: vec![-1],
            activation: vec![0],
            expires_bar: vec![-1],
            status: vec![1],
            reject_code: vec![0],
            processed: vec![true],
            working_state_available: vec![true],
            active: vec![false],
            waiting_parent: vec![false],
            trigger_armed: vec![false],
            qty_semantics: vec![1],
            qty: vec![2.0],
            remaining_qty: vec![0.0],
            price: vec![100.0],
            trigger: vec![0.0],
            event_kind: vec![1],
            bar: vec![1],
            canceled_order_count: vec![0],
            canceled_orders_by_bar: vec![0, 0],
            canceled_event_count: 0,
        }
    }

    fn result(profile: StaticOutputProfile) -> NativeChronologicalResultV2 {
        let accounting = match profile {
            StaticOutputProfile::Score => NativeExecutionOutputV1::Score(score()),
            StaticOutputProfile::Compact => {
                NativeExecutionOutputV1::Compact(Box::new(NativeCompactOutputV1 {
                    score: score(),
                    paths: paths(),
                }))
            }
            StaticOutputProfile::Audit => {
                NativeExecutionOutputV1::Audit(Box::new(NativeAuditOutputV1 {
                    compact: NativeCompactOutputV1 {
                        score: score(),
                        paths: paths(),
                    },
                    fills: NativeFillOutputV1 {
                        bar: vec![1],
                        order_id: vec![EXACT_ID],
                        symbol: vec![0],
                        side: vec![1],
                        order_type: vec![0],
                        qty: vec![2.0],
                        price: vec![100.0],
                        fee: vec![1.25],
                        reason: vec![0],
                        ambiguity: vec![0],
                    },
                    events: NativeEventOutputV1 {
                        bar: vec![1],
                        kind: vec![1],
                        status: vec![1],
                        order_id: vec![EXACT_ID],
                        target_id: vec![-1],
                        symbol: vec![0],
                        reject_code: vec![0],
                    },
                    detail_retention: AuditRetentionV1 {
                        row_limit: 32,
                        retained_rows: 2,
                        dropped_rows: 0,
                    },
                    terminal_state: Some(terminal()),
                }))
            }
        };
        NativeChronologicalResultV2 {
            request_version: NATIVE_CHRONOLOGICAL_REQUEST_VERSION_V2,
            protocol_version: NATIVE_EXECUTION_PROTOCOL_VERSION_V1,
            request_fingerprint: [0x12; 32],
            template_fingerprint: [0x34; 32],
            policy_fingerprint: [0x56; 32],
            public_event_score: None,
            requirements: if profile == StaticOutputProfile::Audit {
                OutputRequirementsV1::audit_with_detail_limit(32)
            } else {
                OutputRequirementsV1::resolve(profile)
            },
            output: NativeChronologicalOutputV1 {
                accounting,
                chronology: (profile == StaticOutputProfile::Audit).then(|| ChronologicalAuditV1 {
                    retention: AuditRetentionV1::new(32),
                    bars: Vec::new(),
                }),
            },
        }
    }

    fn point(phase: ChronologyPhaseV1) -> ChronologyPointV1 {
        ChronologyPointV1 {
            phase,
            segment: -1,
            fraction: 0.25,
            opening_ns: -1,
            closing_ns: EXACT_ID + 2,
        }
    }

    fn command() -> ChronologicalCommandDispositionV1 {
        ChronologicalCommandDispositionV1 {
            local_row: 0,
            source_command_index: EXACT_ID,
            action: 0,
            order_id: EXACT_ID,
            target_id: -1,
            accepted: true,
            reject_code: 0,
            canceled_count: 0,
            legacy_event_start: EXACT_ID + 2,
            legacy_event_end: EXACT_ID + 3,
        }
    }

    fn bar() -> ChronologicalBarAuditV1 {
        ChronologicalBarAuditV1 {
            bar: 1,
            records: vec![
                ChronologyRecordV1::PhaseSpan {
                    point: point(ChronologyPhaseV1::Open),
                    event_start: 0,
                    event_end: EXACT_ID,
                    fill_start: 0,
                    fill_end: 1,
                },
                ChronologyRecordV1::Trigger {
                    point: point(ChronologyPhaseV1::Path),
                    event_offset: EXACT_ID,
                    fill_offset: 1,
                    order_id: EXACT_ID,
                },
                ChronologyRecordV1::Funding {
                    point: point(ChronologyPhaseV1::Close),
                    event_offset: EXACT_ID,
                    fill_offset: 1,
                    amount: -0.75,
                    positions: vec![2.0, -3.0],
                    prices: vec![100.0, 200.0],
                },
                ChronologyRecordV1::Liquidation(ChronologicalLiquidationV1 {
                    event_offset: EXACT_ID,
                    fill_offset: 1,
                    equity: 4.0,
                    maintenance_margin: 5.0,
                    positions: vec![2.0, -3.0],
                    prices: vec![100.0, 200.0],
                    point: point(ChronologyPhaseV1::Close),
                    reason: 1,
                }),
            ],
            commands: vec![command()],
            orders: vec![ChronologicalOrderTransitionV1 {
                event_offset: EXACT_ID,
                fill_offset: 1,
                point: point(ChronologyPhaseV1::Path),
                event_kind: 1,
                status: 1,
                order_id: EXACT_ID,
                symbol: 0,
                side: 1,
                order_type: 0,
                qty: 2.0,
                price: 100.0,
                trigger: 0.0,
                tif: 0,
                flags: 0,
                parent_id: -1,
                group_id: EXACT_ID + 2,
                oco_id: -1,
                activation: 0,
                waiting_parent: 0,
                source_command_index: EXACT_ID + 4,
                filled_qty: 2.0,
                reject_code: 0,
            }],
        }
    }

    fn item<'py>(payload: &Bound<'py, PyDict>, key: &str) -> Bound<'py, PyAny> {
        payload.get_item(key).unwrap().unwrap()
    }

    fn array_f64(payload: &Bound<'_, PyDict>, key: &str) -> Vec<f64> {
        item(payload, key)
            .cast_into::<PyArray1<f64>>()
            .unwrap()
            .readonly()
            .as_slice()
            .unwrap()
            .to_vec()
    }

    fn array_i64(payload: &Bound<'_, PyDict>, key: &str) -> Vec<i64> {
        item(payload, key)
            .cast_into::<PyArray1<i64>>()
            .unwrap()
            .readonly()
            .as_slice()
            .unwrap()
            .to_vec()
    }

    #[test]
    fn rust_constructor_only_shares_the_authoritative_result() {
        let source = Arc::new(result(StaticOutputProfile::Score));
        let weak = Arc::downgrade(&source);
        let output = NativeChronologicalOutputCore::new(Arc::clone(&source));
        assert!(Arc::ptr_eq(&source, &output.result));
        assert_eq!(Arc::strong_count(&source), 2);
        drop(source);
        assert_eq!(output.final_equity(), 1_234.5);
        assert!(weak.upgrade().is_some());
        drop(output);
        assert!(weak.upgrade().is_none());
    }

    #[test]
    fn python_class_and_metadata_are_frozen_genuine_and_profile_specific() {
        Python::initialize();
        Python::attach(|py| {
            for (profile, name) in [
                (StaticOutputProfile::Score, "score"),
                (StaticOutputProfile::Compact, "compact"),
                (StaticOutputProfile::Audit, "audit"),
            ] {
                let source = Arc::new(result(profile));
                let output = Py::new(py, NativeChronologicalOutputCore::new(source)).unwrap();
                let object = output.bind(py);
                assert_eq!(
                    object
                        .get_type()
                        .name()
                        .unwrap()
                        .extract::<String>()
                        .unwrap(),
                    "NativeChronologicalOutputV2"
                );
                assert_eq!(
                    object
                        .getattr("schema")
                        .unwrap()
                        .extract::<String>()
                        .unwrap(),
                    OUTPUT_SCHEMA
                );
                assert!(object.setattr("final_equity", 0.0).is_err());
                assert!(object.setattr("schema", "invented").is_err());
                let exported = object
                    .call_method0("as_dict")
                    .unwrap()
                    .cast_into::<PyDict>()
                    .unwrap();
                assert_eq!(
                    item(&exported, "request_schema")
                        .extract::<String>()
                        .unwrap(),
                    NATIVE_CHRONOLOGICAL_REQUEST_SCHEMA_V2
                );
                assert_eq!(
                    item(&exported, "request_version").extract::<u16>().unwrap(),
                    NATIVE_CHRONOLOGICAL_REQUEST_VERSION_V2
                );
                assert_eq!(
                    item(&exported, "protocol_version")
                        .extract::<u16>()
                        .unwrap(),
                    NATIVE_EXECUTION_PROTOCOL_VERSION_V1
                );
                assert_eq!(
                    item(&exported, "output_profile")
                        .extract::<String>()
                        .unwrap(),
                    name
                );
                for (getter, key, expected) in [
                    ("fingerprint", "request_fingerprint", "12".repeat(32)),
                    (
                        "template_fingerprint",
                        "template_fingerprint",
                        "34".repeat(32),
                    ),
                    ("policy_fingerprint", "policy_fingerprint", "56".repeat(32)),
                ] {
                    assert_eq!(
                        object.getattr(getter).unwrap().extract::<String>().unwrap(),
                        expected
                    );
                    assert_eq!(item(&exported, key).extract::<String>().unwrap(), expected);
                }
                for absent in [
                    "header_v2",
                    "terminal_fingerprint",
                    "contract_bundle_hash",
                    "certified",
                    "native_result_version",
                    "native_execution_buffer_transfer",
                ] {
                    assert!(!exported.contains(absent).unwrap());
                }
                if profile == StaticOutputProfile::Audit {
                    let trace = item(&exported, "chronology").cast_into::<PyDict>().unwrap();
                    assert!(
                        item(&trace, "bars")
                            .cast_into::<PyTuple>()
                            .unwrap()
                            .is_empty()
                    );
                } else {
                    assert!(item(&exported, "chronology").is_none());
                }
            }
        });
    }

    #[test]
    fn scalar_getters_preserve_counts_and_liquidation_sentinels() {
        Python::initialize();
        Python::attach(|py| {
            let mut source = result(StaticOutputProfile::Score);
            let NativeExecutionOutputV1::Score(score) = &mut source.output.accounting else {
                unreachable!()
            };
            score.fill_count = EXACT_ID;
            score.event_count = EXACT_ID + 2;
            score.rejected_count = EXACT_ID + 4;
            score.canceled_count = EXACT_ID + 6;
            let output = NativeChronologicalOutputCore::new(Arc::new(source));
            assert_eq!(output.final_equity(), 1_234.5);
            assert_eq!(output.total_fee(), 1.25);
            assert_eq!(output.total_turnover(), 456.0);
            assert_eq!(output.total_funding(), -0.75);
            assert_eq!(output.max_initial_margin(), 50.0);
            assert_eq!(output.max_maintenance_margin(), 5.0);
            assert!(!output.liquidated());
            assert_eq!(output.liquidation_bar(), -1);
            assert_eq!(output.liquidation_reason(), 0);
            let object = Py::new(py, output).unwrap();
            for (name, expected) in [
                ("fill_count", EXACT_ID),
                ("event_count", EXACT_ID + 2),
                ("rejected_count", EXACT_ID + 4),
                ("canceled_count", EXACT_ID + 6),
            ] {
                let value = object.bind(py).getattr(name).unwrap();
                assert!(value.is_instance_of::<PyInt>());
                assert_eq!(value.extract::<i64>().unwrap(), expected);
            }
            let mut liquidated = result(StaticOutputProfile::Score);
            let NativeExecutionOutputV1::Score(score) = &mut liquidated.output.accounting else {
                unreachable!()
            };
            score.liquidated = true;
            score.liquidation_bar = EXACT_ID;
            score.liquidation_reason = 3;
            let output = NativeChronologicalOutputCore::new(Arc::new(liquidated));
            assert!(output.liquidated());
            assert_eq!(output.liquidation_bar(), EXACT_ID);
            assert_eq!(output.liquidation_reason(), 3);
        });
    }

    #[test]
    fn metrics_export_uses_the_native_snapshot_without_recalculation() {
        Python::initialize();
        Python::attach(|py| {
            let mut source = result(StaticOutputProfile::Score);
            let NativeExecutionOutputV1::Score(score) = &mut source.output.accounting else {
                unreachable!()
            };
            score.metrics_v2.final_equity = 432.0;
            score.metrics_v2.fill_count = u64::MAX;
            let output = NativeChronologicalOutputCore::new(Arc::new(source));
            let metrics = output.metrics(py).unwrap();
            assert_eq!(
                item(metrics.bind(py), "native_metric_final_equity")
                    .extract::<f64>()
                    .unwrap(),
                432.0
            );
            assert_eq!(
                item(metrics.bind(py), "native_metric_sharpe")
                    .extract::<f64>()
                    .unwrap(),
                2.5
            );
            assert_eq!(
                item(metrics.bind(py), "native_metric_fill_count")
                    .extract::<u64>()
                    .unwrap(),
                u64::MAX
            );
            metrics
                .bind(py)
                .set_item("native_metric_sharpe", 999.0)
                .unwrap();
            let exported = output.as_dict(py).unwrap();
            assert_eq!(
                item(exported.bind(py), "native_metric_sharpe")
                    .extract::<f64>()
                    .unwrap(),
                2.5
            );
            assert_eq!(output.final_equity(), 1_234.5);
        });
    }

    #[test]
    fn final_positions_are_detached_on_every_access_and_cold_export() {
        Python::initialize();
        Python::attach(|py| {
            let output =
                NativeChronologicalOutputCore::new(Arc::new(result(StaticOutputProfile::Score)));
            let first = output.final_positions(py);
            first.bind(py).set_item(0, 99.0).unwrap();
            let second = output.final_positions(py);
            assert_eq!(second.bind(py).readonly().as_slice().unwrap(), &[2.0, -3.0]);
            let exported = output.as_dict(py).unwrap();
            item(exported.bind(py), "final_positions")
                .set_item(1, 77.0)
                .unwrap();
            assert_eq!(output.result.score().final_positions, vec![2.0, -3.0]);
            let again = output.as_dict(py).unwrap();
            assert_eq!(
                array_f64(again.bind(py), "final_positions"),
                vec![2.0, -3.0]
            );
        });
    }

    #[test]
    fn cold_profiles_export_all_retained_accounting_and_terminal_columns() {
        Python::initialize();
        Python::attach(|py| {
            for profile in [
                StaticOutputProfile::Score,
                StaticOutputProfile::Compact,
                StaticOutputProfile::Audit,
            ] {
                let output = NativeChronologicalOutputCore::new(Arc::new(result(profile)));
                let exported = output.as_dict(py).unwrap();
                let payload = exported.bind(py);
                for (key, expected) in [
                    ("equity", vec![1_234.5]),
                    ("positions", vec![2.0, -3.0]),
                    ("fees", vec![1.25]),
                    ("turnover", vec![456.0]),
                    ("funding", vec![-0.75]),
                    ("initial_margin", vec![50.0]),
                    ("maintenance_margin", vec![5.0]),
                ] {
                    assert_eq!(payload.contains(key).unwrap(), profile.retains_paths());
                    if profile.retains_paths() {
                        assert_eq!(array_f64(payload, key), expected);
                    }
                }
                for key in [
                    "fill_bar",
                    "fill_order_id",
                    "fill_symbol",
                    "fill_side",
                    "fill_order_type",
                    "fill_qty",
                    "fill_price",
                    "fill_fee",
                    "fill_reason",
                    "fill_ambiguity",
                    "event_bar",
                    "event_kind",
                    "event_status",
                    "event_order_id",
                    "event_target_id",
                    "event_symbol",
                    "event_reject_code",
                ] {
                    assert_eq!(payload.contains(key).unwrap(), profile.retains_detail());
                }
                if profile.retains_detail() {
                    assert_eq!(array_i64(payload, "fill_order_id"), vec![EXACT_ID]);
                    assert_eq!(array_i64(payload, "event_order_id"), vec![EXACT_ID]);
                    assert_eq!(array_i64(payload, "event_target_id"), vec![-1]);
                    assert_eq!(array_f64(payload, "fill_qty"), vec![2.0]);
                    let terminal = item(payload, "terminal_state_v1")
                        .cast_into::<PyDict>()
                        .unwrap();
                    assert_eq!(array_i64(&terminal, "command_index"), vec![EXACT_ID]);
                    assert_eq!(array_i64(&terminal, "order_id"), vec![EXACT_ID]);
                    assert_eq!(array_i64(&terminal, "expires_bar"), vec![-1]);
                    assert_eq!(array_i64(payload, "terminal_order_id"), vec![EXACT_ID]);
                } else {
                    assert!(item(payload, "terminal_state_v1").is_none());
                    assert!(item(payload, "detail_retention").is_none());
                }
            }
        });
    }

    #[test]
    fn sidecar_preserves_all_record_kinds_points_commands_and_orders() {
        Python::initialize();
        Python::attach(|py| {
            let mut source = result(StaticOutputProfile::Audit);
            let original = bar();
            let trace = source.output.chronology.as_mut().unwrap();
            trace.retention.retained_rows = 7;
            trace.bars.push(original.clone());
            let output = NativeChronologicalOutputCore::new(Arc::new(source));
            let exported = output.as_dict(py).unwrap();
            let sidecar = item(exported.bind(py), "chronology")
                .cast_into::<PyDict>()
                .unwrap();
            let bars = item(&sidecar, "bars").cast_into::<PyTuple>().unwrap();
            let bar = bars.get_item(0).unwrap().cast_into::<PyTuple>().unwrap();
            assert_eq!(bar.len(), 4);
            assert_eq!(bar.get_item(0).unwrap().extract::<usize>().unwrap(), 1);
            let records = bar.get_item(1).unwrap().cast_into::<PyTuple>().unwrap();
            assert_eq!(records.len(), 4);
            for (index, original) in original.records.iter().enumerate() {
                let record = records
                    .get_item(index)
                    .unwrap()
                    .cast_into::<PyTuple>()
                    .unwrap();
                assert!(record.eq(encode_record(py, original).unwrap()).unwrap());
                assert_eq!(
                    record.get_item(0).unwrap().extract::<usize>().unwrap(),
                    index
                );
                let phase = [0_i64, 1, 2, 2][index];
                assert_eq!(record.get_item(1).unwrap().extract::<i64>().unwrap(), phase);
                assert_eq!(record.get_item(3).unwrap().extract::<f64>().unwrap(), 0.25);
                for (cell, expected) in [(2, -1), (4, -1), (5, EXACT_ID + 2)] {
                    let value = record.get_item(cell).unwrap();
                    assert!(value.is_instance_of::<PyInt>());
                    assert_eq!(value.extract::<i64>().unwrap(), expected);
                }
            }
            let commands = bar.get_item(2).unwrap().cast_into::<PyTuple>().unwrap();
            let command = commands
                .get_item(0)
                .unwrap()
                .cast_into::<PyTuple>()
                .unwrap();
            assert_eq!(command.len(), 10);
            assert!(
                command
                    .eq((
                        0_i64,
                        EXACT_ID,
                        0_i64,
                        EXACT_ID,
                        -1_i64,
                        true,
                        0_i64,
                        0_i64,
                        EXACT_ID + 2,
                        EXACT_ID + 3
                    ))
                    .unwrap()
            );
            let orders = bar.get_item(3).unwrap().cast_into::<PyTuple>().unwrap();
            let order = orders.get_item(0).unwrap().cast_into::<PyTuple>().unwrap();
            assert_eq!(order.len(), 24);
            assert!(
                order
                    .eq(encode_order_transition(py, &original.orders[0]).unwrap())
                    .unwrap()
            );
            for (cell, expected) in [
                (0, EXACT_ID),
                (7, EXACT_ID),
                (16, -1),
                (17, EXACT_ID + 2),
                (21, EXACT_ID + 4),
            ] {
                let value = order.get_item(cell).unwrap();
                assert!(value.is_instance_of::<PyInt>());
                assert_eq!(value.extract::<i64>().unwrap(), expected);
            }
            assert!(bars.set_item(0, py.None()).is_err());
            assert!(records.set_item(0, py.None()).is_err());
            assert!(command.set_item(0, 99).is_err());
        });
    }

    #[test]
    fn audit_completeness_and_retention_delegate_both_sinks_and_absence() {
        Python::initialize();
        Python::attach(|py| {
            for (detail_dropped, chronology_dropped, missing) in [
                (0, 0, false),
                (1, 0, false),
                (0, 1, false),
                (1, 2, false),
                (0, 0, true),
            ] {
                let mut source = result(StaticOutputProfile::Audit);
                let NativeExecutionOutputV1::Audit(audit) = &mut source.output.accounting else {
                    unreachable!()
                };
                audit.detail_retention.dropped_rows = detail_dropped;
                audit.terminal_state = None;
                let trace = source.output.chronology.as_mut().unwrap();
                trace.retention.retained_rows = 7;
                trace.retention.dropped_rows = chronology_dropped;
                trace.bars.push(bar());
                if missing {
                    source.output.chronology = None;
                }
                let expected = !missing && detail_dropped == 0 && chronology_dropped == 0;
                let output = NativeChronologicalOutputCore::new(Arc::new(source));
                assert_eq!(output.audit_complete(), Some(expected));
                let exported = output.as_dict(py).unwrap();
                let payload = exported.bind(py);
                assert_eq!(
                    item(payload, "audit_complete").extract::<bool>().unwrap(),
                    expected
                );
                assert!(item(payload, "terminal_state_v1").is_none());
                let detail = item(payload, "detail_retention")
                    .cast_into::<PyDict>()
                    .unwrap();
                assert_eq!(item(&detail, "row_limit").extract::<usize>().unwrap(), 32);
                assert_eq!(
                    item(&detail, "retained_rows").extract::<usize>().unwrap(),
                    2
                );
                assert_eq!(
                    item(&detail, "dropped_rows").extract::<usize>().unwrap(),
                    detail_dropped
                );
                assert_eq!(
                    item(&detail, "truncated").extract::<bool>().unwrap(),
                    detail_dropped > 0
                );
                if missing {
                    assert!(item(payload, "chronology").is_none());
                } else {
                    let trace = item(payload, "chronology").cast_into::<PyDict>().unwrap();
                    assert_eq!(item(&trace, "retained_rows").extract::<usize>().unwrap(), 7);
                    assert_eq!(
                        item(&trace, "dropped_rows").extract::<usize>().unwrap(),
                        chronology_dropped
                    );
                    assert_eq!(
                        item(&trace, "truncated").extract::<bool>().unwrap(),
                        chronology_dropped > 0
                    );
                }
            }
            for profile in [StaticOutputProfile::Score, StaticOutputProfile::Compact] {
                let output = NativeChronologicalOutputCore::new(Arc::new(result(profile)));
                assert_eq!(output.audit_complete(), None);
                let exported = output.as_dict(py).unwrap();
                assert!(item(exported.bind(py), "audit_complete").is_none());
                assert!(item(exported.bind(py), "chronology").is_none());
            }
        });
    }

    #[test]
    fn output_and_exports_survive_replaced_and_released_parent_handles() {
        Python::initialize();
        Python::attach(|py| {
            let mut last_completed = Some(Arc::new(result(StaticOutputProfile::Audit)));
            let weak = Arc::downgrade(last_completed.as_ref().unwrap());
            let output =
                NativeChronologicalOutputCore::new(Arc::clone(last_completed.as_ref().unwrap()));
            let exported = output.as_dict(py).unwrap();
            last_completed = Some(Arc::new(result(StaticOutputProfile::Score)));
            assert_eq!(output.output_profile(), "audit");
            drop(last_completed);
            assert!(weak.upgrade().is_some());
            assert_eq!(output.final_equity(), 1_234.5);
            assert_eq!(output.audit_complete(), Some(true));
            let fresh = output.as_dict(py).unwrap();
            item(fresh.bind(py), "equity").set_item(0, 0.0).unwrap();
            assert_eq!(array_f64(exported.bind(py), "equity"), vec![1_234.5]);
            drop(output);
            assert!(weak.upgrade().is_none());
            assert_eq!(
                array_f64(exported.bind(py), "final_positions"),
                vec![2.0, -3.0]
            );
            assert_eq!(
                array_i64(exported.bind(py), "fill_order_id"),
                vec![EXACT_ID]
            );
        });
    }

    #[test]
    fn cold_export_does_not_apply_the_step_tuple_cap_or_drop_retained_rows() {
        Python::initialize();
        Python::attach(|py| {
            let mut source = result(StaticOutputProfile::Audit);
            source.requirements = OutputRequirementsV1::audit_with_detail_limit(10_007);
            let NativeExecutionOutputV1::Audit(audit) = &mut source.output.accounting else {
                unreachable!()
            };
            audit.detail_retention.row_limit = 10_007;
            let mut retained = bar();
            retained.commands = (0..10_001)
                .map(|index| ChronologicalCommandDispositionV1 {
                    local_row: index,
                    ..command()
                })
                .collect();
            let trace = source.output.chronology.as_mut().unwrap();
            trace.retention = AuditRetentionV1 {
                row_limit: 10_007,
                retained_rows: 10_007,
                dropped_rows: 0,
            };
            trace.bars.push(retained);
            let output = NativeChronologicalOutputCore::new(Arc::new(source));
            let exported = output.as_dict(py).unwrap();
            let trace = item(exported.bind(py), "chronology")
                .cast_into::<PyDict>()
                .unwrap();
            let bars = item(&trace, "bars").cast_into::<PyTuple>().unwrap();
            let bar = bars.get_item(0).unwrap().cast_into::<PyTuple>().unwrap();
            let commands = bar.get_item(2).unwrap().cast_into::<PyTuple>().unwrap();
            assert_eq!(commands.len(), 10_001);
            let last = commands
                .get_item(10_000)
                .unwrap()
                .cast_into::<PyTuple>()
                .unwrap();
            assert_eq!(last.get_item(0).unwrap().extract::<i64>().unwrap(), 10_000);
            assert_eq!(
                last.get_item(3).unwrap().extract::<i64>().unwrap(),
                EXACT_ID
            );
            assert_eq!(output.audit_complete(), Some(true));
        });
    }
}
