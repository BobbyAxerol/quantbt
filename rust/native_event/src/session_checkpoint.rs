//! Explicit driver continuation over the existing FullSession durable owner.
use crate::{FullReactiveSessionCore, FullStepResultCore, full, session_chronology};
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use pyo3::types::{PyBytes, PyDict};
use quantbt_engine::{CallerStateV1, decode_checkpoint_caller_v1, encode_checkpoint_caller_v1};

const DRIVER_SCHEMA: &str = "quantbt.full_reactive_driver_checkpoint.v1";
#[derive(serde::Serialize, serde::Deserialize)]
struct DriverState {
    user: CallerStateV1,
    total_fee: f64,
    total_turnover: f64,
    total_funding: f64,
    total_rejected: i64,
    total_canceled: i64,
    fill_cursor: u64,
    event_cursor: u64,
    order_delta_cursor: u64,
    position_delta_cursor: u64,
    last_positions: Vec<f64>,
    chronology_buffers: full::StepBuffers,
    chronology_last_records: Vec<quantbt_engine::session::chronology::ChronologyRecordV1>,
    chronology_last_base: Option<FullStepResultCore>,
    chronology_semantic_cursor: u64,
    chronology_last_step: Option<session_chronology::SnapshotIdentity>,
    chronology_last_order_views: Option<session_chronology::OrderViewsSnapshot>,
    chronology_order_views_enabled: bool,
    chronology_last_order_journal: Option<session_chronology::OrderJournalSnapshot>,
    chronology_last_batch: Option<session_chronology::NativeChronologyBatch>,
}

impl DriverState {
    fn capture(owner: &FullReactiveSessionCore, user: CallerStateV1) -> Self {
        Self {
            user,
            total_fee: owner.total_fee.clone(),
            total_turnover: owner.total_turnover.clone(),
            total_funding: owner.total_funding.clone(),
            total_rejected: owner.total_rejected.clone(),
            total_canceled: owner.total_canceled.clone(),
            fill_cursor: owner.fill_cursor.clone(),
            event_cursor: owner.event_cursor.clone(),
            order_delta_cursor: owner.order_delta_cursor.clone(),
            position_delta_cursor: owner.position_delta_cursor.clone(),
            last_positions: owner.last_positions.clone(),
            chronology_buffers: owner.chronology_buffers.clone(),
            chronology_last_records: owner.chronology_last_records.clone(),
            chronology_last_base: owner.chronology_last_base.clone(),
            chronology_semantic_cursor: owner.chronology_semantic_cursor.clone(),
            chronology_last_step: owner.chronology_last_step.clone(),
            chronology_last_order_views: owner.chronology_last_order_views.clone(),
            chronology_order_views_enabled: owner.chronology_order_views_enabled.clone(),
            chronology_last_order_journal: owner.chronology_last_order_journal.clone(),
            chronology_last_batch: owner.chronology_last_batch.clone(),
        }
    }
    fn validate(&self, owner: &FullReactiveSessionCore, schema: &str) -> Result<(), String> {
        CallerStateV1::new(self.user.schema().to_owned(), self.user.bytes().to_vec())?;
        if self.user.schema() != schema
            || self.last_positions.len() != owner.inner.market.n_symbols
            || self.last_positions.iter().any(|v| !v.is_finite())
            || [self.total_fee, self.total_turnover, self.total_funding]
                .iter()
                .any(|v| !v.is_finite())
            || self.total_rejected < 0
            || self.total_canceled < 0
            || self.chronology_order_views_enabled != owner.chronology_order_views_enabled
        {
            return Err("durable driver codec/configuration mismatch".to_owned());
        }
        Ok(())
    }
    fn install(self, owner: &mut FullReactiveSessionCore) {
        owner.total_fee = self.total_fee;
        owner.total_turnover = self.total_turnover;
        owner.total_funding = self.total_funding;
        owner.total_rejected = self.total_rejected;
        owner.total_canceled = self.total_canceled;
        owner.fill_cursor = self.fill_cursor;
        owner.event_cursor = self.event_cursor;
        owner.order_delta_cursor = self.order_delta_cursor;
        owner.position_delta_cursor = self.position_delta_cursor;
        owner.last_positions = self.last_positions;
        owner.chronology_buffers = self.chronology_buffers;
        owner.chronology_last_records = self.chronology_last_records;
        owner.chronology_last_base = self.chronology_last_base;
        owner.chronology_semantic_cursor = self.chronology_semantic_cursor;
        owner.chronology_last_step = self.chronology_last_step;
        owner.chronology_last_order_views = self.chronology_last_order_views;
        owner.chronology_order_views_enabled = self.chronology_order_views_enabled;
        owner.chronology_last_order_journal = self.chronology_last_order_journal;
        owner.chronology_last_batch = self.chronology_last_batch;
        owner.chronology_work_buffers.clear();
    }
}

pub(crate) fn export<'py>(
    owner: &FullReactiveSessionCore,
    py: Python<'py>,
    schema: String,
    payload: &[u8],
) -> PyResult<Bound<'py, PyBytes>> {
    let user = CallerStateV1::new(schema, payload.to_vec()).map_err(PyValueError::new_err)?;
    let state =
        encode_checkpoint_caller_v1(DRIVER_SCHEMA.to_owned(), &DriverState::capture(owner, user))
            .map_err(PyValueError::new_err)?;
    let checkpoint = owner
        .inner
        .checkpoint_session(state)
        .map_err(|e| PyValueError::new_err(e.to_string()))?;
    let bytes = checkpoint
        .durable_bytes()
        .map_err(|e| PyValueError::new_err(e.to_string()))?;
    Ok(PyBytes::new(py, &bytes))
}
pub(crate) fn restore<'py>(
    owner: &mut FullReactiveSessionCore,
    py: Python<'py>,
    bytes: &[u8],
    schema: &str,
) -> PyResult<Bound<'py, PyBytes>> {
    let checkpoint = owner
        .inner
        .decode_durable_checkpoint(bytes)
        .map_err(|e| PyValueError::new_err(e.to_string()))?;
    if checkpoint.caller_state().schema() != DRIVER_SCHEMA {
        return Err(PyValueError::new_err(
            "durable native driver schema mismatch",
        ));
    }
    let driver: DriverState =
        decode_checkpoint_caller_v1(checkpoint.caller_state()).map_err(PyValueError::new_err)?;
    driver
        .validate(owner, schema)
        .map_err(PyValueError::new_err)?;
    let user = driver.user.bytes().to_vec();
    owner
        .inner
        .restore_session(&checkpoint, DRIVER_SCHEMA)
        .map_err(|e| PyValueError::new_err(e.to_string()))?;
    driver.install(owner);
    Ok(PyBytes::new(py, &user))
}
#[pyfunction]
pub(crate) fn event_session_checkpoint_descriptor_v1(
    py: Python<'_>,
) -> PyResult<Bound<'_, PyDict>> {
    let d = PyDict::new(py);
    d.set_item(
        "schema",
        "quantbt.native_event.session_checkpoint_descriptor.v1",
    )?;
    d.set_item("state_schema", quantbt_engine::DURABLE_SESSION_SCHEMA_V1)?;
    d.set_item("driver_schema", DRIVER_SCHEMA)?;
    d.set_item("authority", "FullSession")?;
    d.set_item("durable", true)?;
    d.set_item("packet_body_limit_bytes", 32 * 1024 * 1024)?;
    d.set_item("explicit_caller_codec_limit_bytes", 1024 * 1024)?;
    d.set_item(
        "immutable_market_identity",
        "sha256_exact_bits_full_market_v1",
    )?;
    d.set_item("numeric_encoding", "little_endian_exact_bits_v1")?;
    d.set_item("pristine_target_required", true)?;
    d.set_item("financial_replay", false)?;
    d.set_item("generic_financial_feedback_owner", true)?;
    d.set_item("financial_liquidity_authority_rotation",true)?;
    d.set_item("financial_state_schema",quantbt_engine::account::carry::FINANCIAL_CHECKPOINT_SCHEMA_V1)?;
    d.set_item("financial_requires_explicit_arming_before_dispatch",true)?;
    Ok(d)
}
