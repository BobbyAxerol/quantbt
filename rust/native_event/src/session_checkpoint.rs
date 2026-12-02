//! Explicit driver continuation over the existing FullSession durable owner.
use crate::{FullReactiveSessionCore, FullStepResultCore, full, session_chronology};
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use pyo3::types::{PyBytes, PyDict};
use quantbt_engine::{CallerStateV1, decode_checkpoint_caller_v1, encode_checkpoint_caller_v1};

const DRIVER_SCHEMA: &str = "quantbt.full_reactive_driver_checkpoint.v1";
#[derive(serde::Serialize, serde::Deserialize)]
pub(crate) struct DriverState {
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
    pub(crate) fn capture(owner: &FullReactiveSessionCore, user: CallerStateV1) -> Self {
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
    pub(crate) fn validate(
        &self,
        owner: &FullReactiveSessionCore,
        schema: &str,
    ) -> Result<(), String> {
        self.validate_driver_scalars()?;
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
    pub(crate) fn install(self, owner: &mut FullReactiveSessionCore) {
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

    pub(crate) fn validate_driver_scalars(&self) -> Result<(), String> {
        if [self.total_fee, self.total_turnover, self.total_funding]
            .iter()
            .any(|v| !v.is_finite())
            || self.total_fee < 0.0
            || self.total_turnover < 0.0
            || self.total_rejected < 0
            || self.total_canceled < 0
            || self.last_positions.iter().any(|v| !v.is_finite())
        {
            return Err("native driver has invalid aggregate scalar values".into());
        }
        if let Some(base) = &self.chronology_last_base {
            if [
                base.equity,
                base.fee,
                base.turnover,
                base.funding,
                base.initial_margin,
                base.maintenance_margin,
                base.total_fee,
                base.total_turnover,
                base.total_funding,
            ]
            .iter()
            .any(|v| !v.is_finite())
                || [
                    base.fee,
                    base.turnover,
                    base.initial_margin,
                    base.maintenance_margin,
                    base.total_fee,
                    base.total_turnover,
                ]
                .iter()
                .any(|v| *v < 0.0)
                || [
                    base.fill_count,
                    base.event_count,
                    base.rejected_count,
                    base.canceled_count,
                    base.total_rejected,
                    base.total_canceled,
                ]
                .iter()
                .any(|v| *v < 0)
                || base.total_rejected < base.rejected_count
                || base.total_canceled < base.canceled_count
                || u64::try_from(base.fill_count)
                    .ok()
                    .and_then(|v| base.fill_begin.checked_add(v))
                    != Some(base.fill_end)
                || u64::try_from(base.event_count)
                    .ok()
                    .and_then(|v| base.event_begin.checked_add(v))
                    != Some(base.event_end)
                || base.order_delta_begin > base.order_delta_end
                || base.position_delta_begin > base.position_delta_end
                || base
                    .positions
                    .as_ref()
                    .is_some_and(|v| v.iter().any(|v| !v.is_finite()))
            {
                return Err(
                    "native driver has nonfinite, negative or inconsistent step scalars".into(),
                );
            }
        }
        Ok(())
    }

    pub(crate) fn validate_bar_projection(
        &self,
        owner: &FullReactiveSessionCore,
        checkpoint: &quantbt_engine::BarStreamCheckpointV1,
    ) -> Result<(), String> {
        self.validate(owner, crate::session_bar_input::EMPTY_CALLER)?;
        let (equity, positions, liquidated, liquidation_bar, liquidation_reason) =
            checkpoint.account_values();
        if !self.user.bytes().is_empty()
            || self
                .last_positions
                .iter()
                .map(|v| v.to_bits())
                .ne(positions.iter().map(|v| v.to_bits()))
            || checkpoint.cumulative_work().original_nonzero_fills != Some(self.fill_cursor)
        {
            return Err("bar driver projection/account identity mismatch".into());
        }
        let empty = |value: &full::StepBuffers| -> Result<bool, String> {
            use quantbt_engine::account::carry::encode_financial_owner_metadata_v2 as encode;
            Ok(encode(value).map_err(|e| e.to_string())?
                == encode(&full::StepBuffers::default()).map_err(|e| e.to_string())?)
        };
        if checkpoint.committed_bar().is_none()
            && (!empty(&self.chronology_buffers)?
                || !self.chronology_last_records.is_empty()
                || self.chronology_last_order_views.is_some()
                || self.chronology_last_order_journal.is_some()
                || self.chronology_last_batch.is_some())
        {
            return Err("bar driver has output before its first committed bar".into());
        }
        if let Some(base) = &self.chronology_last_base {
            session_chronology::validate_buffers_extended(
                &self.chronology_buffers,
                base,
                owner.inner.output_mask,
                positions.len(),
                session_chronology::max_reject(owner),
            )
            .map_err(|e| e.to_string())?;
            let projected_positions = match &base.positions {
                Some(values) => {
                    owner.inner.output_mask & full::OUTPUT_POSITIONS != 0
                        && values
                            .iter()
                            .map(|v| v.to_bits())
                            .eq(positions.iter().map(|v| v.to_bits()))
                }
                None => owner.inner.output_mask & full::OUTPUT_POSITIONS == 0,
            };
            if !projected_positions
                || base.fills.is_some()
                || base.events.is_some()
                || base.active_orders.is_some()
            {
                return Err(
                    "bar driver projected base columns differ from their native mask/account"
                        .into(),
                );
            }
        }
        match (
            checkpoint.committed_bar(),
            &self.chronology_last_base,
            self.chronology_last_step,
        ) {
            (None, None, None)
                if self.total_fee == 0.0
                    && self.total_turnover == 0.0
                    && self.total_funding == 0.0
                    && self.total_rejected == 0
                    && self.total_canceled == 0
                    && self.fill_cursor == 0
                    && self.event_cursor == 0
                    && self.order_delta_cursor == 0
                    && self.position_delta_cursor == 0
                    && self.chronology_semantic_cursor == 0 =>
            {
                Ok(())
            }
            (Some(bar), Some(base), Some(step))
                if step.matches_committed(
                    bar,
                    owner.inner.output_mask,
                    self.chronology_semantic_cursor,
                ) && base.equity.to_bits() == equity.to_bits()
                    && base.liquidated == liquidated
                    && base.liquidation_bar == liquidation_bar
                    && base.liquidation_reason == liquidation_reason
                    && base.total_fee.to_bits() == self.total_fee.to_bits()
                    && base.total_turnover.to_bits() == self.total_turnover.to_bits()
                    && base.total_funding.to_bits() == self.total_funding.to_bits()
                    && base.total_rejected == self.total_rejected
                    && base.total_canceled == self.total_canceled
                    && base.fill_end == self.fill_cursor
                    && base.event_end == self.event_cursor
                    && base.order_delta_end == self.order_delta_cursor
                    && base.position_delta_end == self.position_delta_cursor =>
            {
                Ok(())
            }
            _ => Err("bar driver committed output frontier/cursors mismatch".into()),
        }
    }
}

pub(crate) fn export<'py>(
    owner: &FullReactiveSessionCore,
    py: Python<'py>,
    schema: String,
    payload: &[u8],
) -> PyResult<Bound<'py, PyBytes>> {
    let user = CallerStateV1::new(schema, payload.to_vec()).map_err(PyValueError::new_err)?;
    let driver = DriverState::capture(owner, user);
    driver
        .validate_driver_scalars()
        .map_err(PyValueError::new_err)?;
    let state = encode_checkpoint_caller_v1(DRIVER_SCHEMA.to_owned(), &driver)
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
    d.set_item("state_schema", quantbt_engine::DURABLE_SESSION_SCHEMA_V3)?;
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
    d.set_item("financial_liquidity_authority_rotation", true)?;
    d.set_item(
        "financial_state_schema",
        quantbt_engine::account::carry::FINANCIAL_CHECKPOINT_SCHEMA_V1,
    )?;
    d.set_item("financial_requires_explicit_arming_before_dispatch", true)?;
    Ok(d)
}
