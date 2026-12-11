//! Typed cold observations. Retention never requires replaying execution.
use super::{ArraySchema, readonly, schema};
use numpy::PyArray1;
use pyo3::prelude::*;
use quantbt_engine::orders::{execution_v1::LiquidityExecutionOutputV1, liquidity_v1::*};

#[derive(Clone)]
#[pyclass(frozen, skip_from_py_object, module = "_quantbt_native")]
pub struct LiquidityExecutionCore {
    #[pyo3(get)]
    pub schema_version: u32,
    #[pyo3(get)]
    pub revision: u64,
    #[pyo3(get)]
    pub model_id: u64,
    #[pyo3(get)]
    pub fidelity: &'static str,
    #[pyo3(get)]
    pub maximum_levels: usize,
    #[pyo3(get)]
    pub maximum_age_ns: i64,
    #[pyo3(get)]
    pub participation_ppm: Option<u32>,
    #[pyo3(get)]
    pub modeled_execution_interval: Option<(i64, i64)>,
    #[pyo3(get)]
    pub counters: Vec<u64>,
    #[pyo3(get)]
    pub queue_counters: Vec<u64>,
    levels: Option<Vec<LiquidityLevelViewV1>>,
    queue: Option<Vec<QueueOrderViewV1>>,
}

impl LiquidityExecutionCore {
    pub(super) fn adapt(output: &LiquidityExecutionOutputV1) -> Self {
        let c = output.counters;
        let q = output.queue_counters;
        Self {
            schema_version: 1,
            revision: output.spec.revision,
            model_id: output.spec.model_id,
            fidelity: match output.spec.fidelity {
                LiquidityFidelityV1::Synthetic => "synthetic",
                LiquidityFidelityV1::ObservedL1 => "observed_l1",
                LiquidityFidelityV1::ObservedL2 => "observed_l2",
                LiquidityFidelityV1::BarConditional => "bar_conditional",
                LiquidityFidelityV1::ModeledBarPathV1 => "modeled_bar_path_v1",
                LiquidityFidelityV1::ModeledBarPathSuffixV1 { .. } => "modeled_bar_path_suffix_v1",
                LiquidityFidelityV1::ModeledBarPathLifecycleV1 { .. } => {
                    "modeled_bar_path_lifecycle_v1"
                }
                LiquidityFidelityV1::ModeledBarPathRiskV1 { .. } => {
                    crate::financial_transport::MODELED_BAR_ACTIVE_MAINTENANCE
                }
                LiquidityFidelityV1::ModeledBarPathCrossMarketV1 { .. } => {
                    crate::financial_transport::MODELED_BAR_CROSS_MARKET
                }
                LiquidityFidelityV1::ModeledBarPathPooledMarketV1 { .. } => {
                    crate::financial_transport::MODELED_BAR_POOLED_MARKET
                }
            },
            maximum_levels: output.spec.maximum_levels,
            maximum_age_ns: output.spec.maximum_age_ns,
            participation_ppm: output.spec.participation_ppm,
            modeled_execution_interval: match output.spec.fidelity {
                LiquidityFidelityV1::ModeledBarPathSuffixV1 {
                    execution_open_at,
                    execution_end_at,
                }
                | LiquidityFidelityV1::ModeledBarPathLifecycleV1 {
                    execution_open_at,
                    execution_end_at,
                }
                | LiquidityFidelityV1::ModeledBarPathRiskV1 {
                    execution_open_at,
                    execution_end_at,
                }
                | LiquidityFidelityV1::ModeledBarPathCrossMarketV1 {
                    execution_open_at,
                    execution_end_at,
                    ..
                }
                | LiquidityFidelityV1::ModeledBarPathPooledMarketV1 {
                    execution_open_at,
                    execution_end_at,
                    ..
                } => Some((execution_open_at, execution_end_at)),
                _ => None,
            },
            counters: vec![
                c.events,
                c.levels_visited,
                c.consumptions,
                c.lots_consumed,
                c.gaps,
                c.resets,
            ],
            queue_counters: vec![
                q.trades,
                q.entries_visited,
                q.lots_granted,
                q.external_lots_removed,
                q.gaps,
                q.resets,
            ],
            levels: output.levels.clone(),
            queue: output.queue.clone(),
        }
    }
}

#[pymethods]
impl LiquidityExecutionCore {
    #[getter]
    fn array_schema(&self) -> Vec<ArraySchema> {
        vec![
            schema("level_keys", "uint64", &["symbol", "epoch", "sequence"]),
            schema("level_sides", "int8", &["side"]),
            schema(
                "level_values",
                "int64",
                &[
                    "price_ticks",
                    "displayed_lots",
                    "consumed_lots",
                    "available_lots",
                    "known_at",
                ],
            ),
            schema("level_valid", "bool", &["valid"]),
            schema(
                "queue_keys",
                "uint64",
                &["order_id", "symbol", "epoch", "priority"],
            ),
            schema("queue_sides", "int8", &["side"]),
            schema(
                "queue_values",
                "int64",
                &[
                    "price_ticks",
                    "remaining_lots",
                    "external_ahead_lots",
                    "own_ahead_lots",
                    "known_at",
                ],
            ),
            schema("queue_valid", "bool", &["valid"]),
        ]
    }
    #[getter]
    fn counter_names(&self) -> Vec<&'static str> {
        vec![
            "events",
            "levels_visited",
            "consumptions",
            "lots_consumed",
            "gaps",
            "resets",
        ]
    }
    #[getter]
    fn queue_counter_names(&self) -> Vec<&'static str> {
        vec![
            "trades",
            "entries_visited",
            "lots_granted",
            "external_lots_removed",
            "gaps",
            "resets",
        ]
    }
    #[getter]
    fn level_keys<'py>(&self, py: Python<'py>) -> Option<Bound<'py, PyArray1<u64>>> {
        self.levels.as_ref().map(|rows| {
            readonly(
                py,
                rows.iter()
                    .flat_map(|v| [u64::from(v.symbol), v.epoch, v.sequence])
                    .collect(),
            )
        })
    }
    #[getter]
    fn level_sides<'py>(&self, py: Python<'py>) -> Option<Bound<'py, PyArray1<i8>>> {
        self.levels
            .as_ref()
            .map(|rows| readonly(py, rows.iter().map(|v| v.side).collect()))
    }
    #[getter]
    fn level_values<'py>(&self, py: Python<'py>) -> Option<Bound<'py, PyArray1<i64>>> {
        self.levels.as_ref().map(|rows| {
            readonly(
                py,
                rows.iter()
                    .flat_map(|v| {
                        [
                            v.price_ticks,
                            v.displayed_lots,
                            v.consumed_lots,
                            v.available_lots,
                            v.known_at,
                        ]
                    })
                    .collect(),
            )
        })
    }
    #[getter]
    fn level_valid<'py>(&self, py: Python<'py>) -> Option<Bound<'py, PyArray1<bool>>> {
        self.levels
            .as_ref()
            .map(|rows| readonly(py, rows.iter().map(|v| v.valid).collect()))
    }
    #[getter]
    fn queue_keys<'py>(&self, py: Python<'py>) -> Option<Bound<'py, PyArray1<u64>>> {
        self.queue.as_ref().map(|rows| {
            readonly(
                py,
                rows.iter()
                    .flat_map(|v| [v.order_id, u64::from(v.symbol), v.epoch, v.priority])
                    .collect(),
            )
        })
    }
    #[getter]
    fn queue_sides<'py>(&self, py: Python<'py>) -> Option<Bound<'py, PyArray1<i8>>> {
        self.queue
            .as_ref()
            .map(|rows| readonly(py, rows.iter().map(|v| v.side).collect()))
    }
    #[getter]
    fn queue_values<'py>(&self, py: Python<'py>) -> Option<Bound<'py, PyArray1<i64>>> {
        self.queue.as_ref().map(|rows| {
            readonly(
                py,
                rows.iter()
                    .flat_map(|v| {
                        [
                            v.price_ticks,
                            v.remaining_lots,
                            v.external_ahead_lots,
                            v.own_ahead_lots,
                            v.known_at,
                        ]
                    })
                    .collect(),
            )
        })
    }
    #[getter]
    fn queue_valid<'py>(&self, py: Python<'py>) -> Option<Bound<'py, PyArray1<bool>>> {
        self.queue
            .as_ref()
            .map(|rows| readonly(py, rows.iter().map(|v| v.valid).collect()))
    }
}
