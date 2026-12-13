//! Bounded, detached transport for the existing chronological session owner.

use crate::{FullReactiveSessionCore, FullStepResultCore, full, session_runtime};
use numpy::{PyReadonlyArray1, PyReadonlyArray2, PyUntypedArrayMethods};
use pyo3::IntoPyObjectExt;
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use pyo3::types::{PyDict, PyTuple};
use quantbt_domain::cancel_creator_scope::CancelCreatorScopeV1;
use quantbt_domain::generated_chronology_contracts::{
    CHRONOLOGY_BUNDLE_FINGERPRINT, CONTRACT_CODE, CONTRACT_ID,
};
use quantbt_engine::session::chronology::CapacityCloseoutProgressV2;
use quantbt_engine::session::chronology::ForcedCloseoutWitnessV1;
use quantbt_engine::session::chronology::{
    ChronologicalCommandDispositionV1, ChronologicalOHLCV1, ChronologicalOrderTransitionV1,
    ChronologyPhaseV1, ChronologyPointV1, ChronologyRecordV1, ModeledPathV1,
};
use quantbt_engine::session::{REJECT_EXPIRED_REPLACEMENT, REJECT_FOK_INSUFFICIENT_QUANTITY};
use std::collections::HashSet;

mod batch;
#[cfg(test)]
mod batch_tests;
mod capture;
pub(crate) use batch::{
    NativeChronologyBatch, advance, advance_with_cancel_scopes, batch_snapshot,
};

const SNAPSHOT_SCHEMA: &str = "quantbt.native_event.chronology_step.v1";
const MAX_TUPLE_CELLS: usize = 100_000;
const ORDER_VIEWS_SCHEMA: &str = "quantbt.native_event.chronology_order_views.v1";
const ORDER_JOURNAL_SCHEMA: &str = "quantbt.native_event.chronology_order_journal.v1";

#[derive(Clone, serde::Serialize, serde::Deserialize)]
pub(crate) struct OrderJournalSnapshot {
    bar: usize,
    records: Vec<ChronologicalOrderTransitionV1>,
}

#[derive(Clone, serde::Serialize, serde::Deserialize)]
pub(crate) struct OrderViewsSnapshot {
    bar: usize,
    active: full::ActiveOrderBuffer,
    commands: Option<Vec<ChronologicalCommandDispositionV1>>,
}

impl OrderViewsSnapshot {
    fn capture(session: &full::FullSession, bar: usize) -> Self {
        Self {
            bar,
            active: session.chronological_active_orders(),
            commands: session
                .chronological_command_dispositions()
                .map(|rows| rows.to_vec()),
        }
    }
}

#[derive(Clone, Copy, serde::Serialize, serde::Deserialize)]
pub(crate) struct SnapshotIdentity {
    bar: usize,
    output_mask: u8,
    semantic_begin: u64,
    semantic_end: u64,
}

impl SnapshotIdentity {
    pub(crate) fn matches_committed(self, bar: usize, mask: u8, cursor: u64) -> bool {
        self.bar == bar
            && self.output_mask == mask
            && self.semantic_begin <= self.semantic_end
            && self.semantic_end == cursor
    }
}

#[pyfunction]
pub(crate) fn event_chronology_descriptor_v1(py: Python<'_>) -> PyResult<Bound<'_, PyDict>> {
    let descriptor = PyDict::new(py);
    descriptor.set_item("schema", "quantbt.native_event.chronology_descriptor.v1")?;
    descriptor.set_item("contract_id", CONTRACT_ID)?;
    descriptor.set_item("contract_code", CONTRACT_CODE)?;
    descriptor.set_item("bundle_fingerprint", CHRONOLOGY_BUNDLE_FINGERPRINT)?;
    descriptor.set_item("routes", PyTuple::new(py, ["full_session_typed_step"])?)?;
    descriptor.set_item("snapshot_schema", SNAPSHOT_SCHEMA)?;
    descriptor.set_item("legacy_registry_unchanged", true)?;
    Ok(descriptor)
}

pub(crate) fn configuration_path(path: &str, fingerprint: &str) -> PyResult<ModeledPathV1> {
    if fingerprint != CHRONOLOGY_BUNDLE_FINGERPRINT {
        return Err(PyValueError::new_err(
            "chronology bundle fingerprint mismatch",
        ));
    }
    match path {
        "OHLC" => Ok(ModeledPathV1::OHLC),
        "OLHC" => Ok(ModeledPathV1::OLHC),
        _ => Err(PyValueError::new_err(
            "chronology path must be exactly OHLC or OLHC",
        )),
    }
}

#[pyfunction]
pub(crate) fn event_close_ingress_descriptor_v1(py: Python<'_>) -> PyResult<Bound<'_, PyDict>> {
    let d = event_chronology_descriptor_v1(py)?;
    d.set_item(
        "contract_id",
        quantbt_domain::generated_close_ingress_contracts::CONTRACT_ID,
    )?;
    d.set_item(
        "contract_code",
        quantbt_domain::generated_close_ingress_contracts::CONTRACT_CODE,
    )?;
    d.set_item(
        "bundle_fingerprint",
        quantbt_domain::generated_close_ingress_contracts::CLOSE_INGRESS_BUNDLE_FINGERPRINT,
    )?;
    Ok(d)
}

pub(crate) fn configure_close(
    owner: &mut FullReactiveSessionCore,
    opening_ns: PyReadonlyArray1<'_, i64>,
    path: &str,
    minima: PyReadonlyArray1<'_, f64>,
    fp: &str,
) -> PyResult<()> {
    if fp != quantbt_domain::generated_close_ingress_contracts::CLOSE_INGRESS_BUNDLE_FINGERPRINT {
        return Err(PyValueError::new_err("close ingress fingerprint mismatch"));
    }
    let path = configuration_path(path, CHRONOLOGY_BUNDLE_FINGERPRINT)?;
    owner
        .inner
        .set_chronological_ohlc(
            ChronologicalOHLCV1::new(opening_ns.as_slice()?.to_vec(), path).with_close_ingress(),
            minima.as_slice()?.to_vec(),
        )
        .map_err(PyValueError::new_err)?;
    owner.chronology_order_views_enabled = false;
    owner.chronology_last_order_views = None;
    owner.chronology_last_order_journal = None;
    owner.chronology_last_batch = None;
    Ok(())
}

fn contract_matches(owner: &FullReactiveSessionCore) -> bool {
    owner
        .inner
        .chronological_profile()
        .is_some_and(|p| owner.inner.event_contract_code == p.contract_code())
}

pub(crate) fn max_reject(owner: &FullReactiveSessionCore) -> i64 {
    if owner.inner.capacity_closeout_fee_v2().is_some() {
        14
    } else if owner.inner.owned_execution_view_v1().is_some() {
        13
    } else {
        8
    }
}

pub(crate) fn configure(
    owner: &mut FullReactiveSessionCore,
    opening_ns: PyReadonlyArray1<'_, i64>,
    path: &str,
    minimum_notionals: PyReadonlyArray1<'_, f64>,
    bundle_fingerprint: &str,
) -> PyResult<()> {
    let path = configuration_path(path, bundle_fingerprint)?;
    let profile = ChronologicalOHLCV1::new(opening_ns.as_slice()?.to_vec(), path);
    let minimum_notionals = minimum_notionals.as_slice()?.to_vec();
    owner
        .inner
        .set_chronological_ohlc(profile, minimum_notionals)
        .map_err(PyValueError::new_err)?;
    owner.chronology_order_views_enabled = false;
    owner.chronology_last_order_views = None;
    owner.chronology_last_order_journal = None;
    owner.chronology_last_batch = None;
    Ok(())
}

pub(crate) fn configure_order_views(
    owner: &mut FullReactiveSessionCore,
    capture_commands: bool,
) -> PyResult<()> {
    owner
        .inner
        .set_chronological_order_views(capture_commands)
        .map_err(PyValueError::new_err)?;
    owner.chronology_order_views_enabled = true;
    owner.chronology_last_order_views = None;
    Ok(())
}

fn retain_order_views(owner: &mut FullReactiveSessionCore, bar: usize) {
    owner.chronology_last_order_views = owner
        .chronology_order_views_enabled
        .then(|| OrderViewsSnapshot::capture(&owner.inner, bar));
}

pub(crate) fn configure_order_journal(
    owner: &mut FullReactiveSessionCore,
    retain: bool,
) -> PyResult<()> {
    owner
        .inner
        .set_chronological_order_journal(retain)
        .map_err(PyValueError::new_err)?;
    owner.chronology_last_order_journal = None;
    Ok(())
}

fn retain_order_journal(owner: &mut FullReactiveSessionCore, bar: usize) {
    owner.chronology_last_order_journal =
        owner
            .inner
            .chronological_order_journal()
            .map(|records| OrderJournalSnapshot {
                bar,
                records: records.to_vec(),
            });
}

pub(crate) fn require_legacy_route(session: &full::FullSession) -> PyResult<()> {
    if session.chronological_profile().is_some() || session.event_contract_code == CONTRACT_CODE {
        return Err(PyValueError::new_err(
            "configured chronology requires step_chronological_v1 for complete typed trace output",
        ));
    }
    Ok(())
}

pub(crate) fn step(
    owner: &mut FullReactiveSessionCore,
    py: Python<'_>,
    bar: usize,
    codes: PyReadonlyArray2<'_, i64>,
    values: PyReadonlyArray2<'_, f64>,
    expiry: PyReadonlyArray1<'_, i64>,
) -> PyResult<Py<PyDict>> {
    step_with_cancel_scopes(owner, py, bar, codes, values, expiry, None)
}

pub(crate) fn step_with_cancel_scopes(
    owner: &mut FullReactiveSessionCore,
    py: Python<'_>,
    bar: usize,
    codes: PyReadonlyArray2<'_, i64>,
    values: PyReadonlyArray2<'_, f64>,
    expiry: PyReadonlyArray1<'_, i64>,
    scopes: Option<&CancelCreatorScopeV1>,
) -> PyResult<Py<PyDict>> {
    if !contract_matches(owner) {
        return Err(PyValueError::new_err(
            "configure the exact chronology bundle before stepping",
        ));
    }
    if owner.inner.active_bar_transaction().is_some() {
        return Err(PyValueError::new_err(
            "chronology typed steps require a committed bar boundary",
        ));
    }
    let code_shape = codes.shape();
    let value_shape = values.shape();
    if code_shape.len() != 2
        || code_shape[1] != full::CODE_WIDTH
        || value_shape.len() != 2
        || value_shape[0] != code_shape[0]
        || value_shape[1] != full::VALUE_WIDTH
        || expiry.len() != code_shape[0]
        || i64::try_from(bar).is_err()
    {
        return Err(PyValueError::new_err(
            "invalid chronology bar or typed command buffer shapes",
        ));
    }
    if let Some(scopes) = scopes {
        crate::cancel_creator_scope::validate_rows(scopes, codes.as_slice()?)?;
    }
    let boundary_error = complete_native_step_with_cancel_scopes(
        owner,
        bar,
        codes.as_slice()?,
        values.as_slice()?,
        expiry.as_slice()?,
        code_shape[0],
        scopes,
    )
    .map_err(|message| session_runtime::step_error(py, &owner.inner, message))?;
    let payload = snapshot(owner, py)?;
    if let Some(message) = boundary_error {
        let error = session_runtime::step_error(py, &owner.inner, message);
        let _ = error
            .value(py)
            .setattr("quantbt_chronology_snapshot", payload);
        return Err(attach_order_outputs(owner, py, error));
    }
    Ok(payload)
}

#[cfg(test)]
fn complete_native_step(
    owner: &mut FullReactiveSessionCore,
    bar: usize,
    codes: &[i64],
    values: &[f64],
    expiry: &[i64],
    rows: usize,
) -> Result<Option<String>, String> {
    complete_native_step_with_cancel_scopes(owner, bar, codes, values, expiry, rows, None)
}

#[allow(clippy::too_many_arguments)]
fn complete_native_step_with_cancel_scopes(
    owner: &mut FullReactiveSessionCore,
    bar: usize,
    codes: &[i64],
    values: &[f64],
    expiry: &[i64],
    rows: usize,
    scopes: Option<&CancelCreatorScopeV1>,
) -> Result<Option<String>, String> {
    let mask = owner.inner.output_mask;
    if mask & full::OUTPUT_ACTIVE_ORDERS != 0 {
        return Err("chronology typed-step transport does not support legacy float active-order rows; request output mask 0..7 explicitly".to_owned());
    }
    let output_mask = mask & (full::OUTPUT_POSITIONS | full::OUTPUT_FILLS | full::OUTPUT_EVENTS);
    let (result, boundary_error) = if let Some(input) = &mut owner.bar_input {
        owner.inner.step_bar_input_with_buffers_v1(
            input,
            bar,
            codes,
            values,
            expiry,
            rows,
            output_mask,
            false,
            &mut owner.chronology_work_buffers,
            scopes,
        )?
    } else if let Some(scopes) = scopes {
        owner
            .inner
            .step_with_cancel_creator_scopes_retaining_commit(
                bar,
                codes,
                values,
                expiry,
                rows,
                output_mask,
                false,
                &mut owner.chronology_work_buffers,
                scopes,
            )?
    } else {
        owner.inner.step_with_buffers_retaining_commit(
            bar,
            codes,
            values,
            expiry,
            rows,
            output_mask,
            false,
            &mut owner.chronology_work_buffers,
        )?
    };

    // Financial execution has committed. Save every owner-side result before any codec work.
    owner.chronology_last_base =
        Some(owner.project_completed_step(result, mask & full::OUTPUT_POSITIONS));
    owner.chronology_last_batch = None;
    std::mem::swap(
        &mut owner.chronology_buffers,
        &mut owner.chronology_work_buffers,
    );
    owner.chronology_last_records = owner.inner.chronological_records().to_vec();
    retain_order_views(owner, bar);
    retain_order_journal(owner, bar);
    let begin = owner.chronology_semantic_cursor;
    owner.chronology_last_step = Some(SnapshotIdentity {
        bar,
        output_mask: mask,
        semantic_begin: begin,
        semantic_end: begin,
    });
    let legacy = owner
        .chronology_last_base
        .as_ref()
        .expect("saved committed base")
        .event_count;
    let extra = owner
        .chronology_last_records
        .iter()
        .filter(|record| !matches!(record, ChronologyRecordV1::PhaseSpan { .. }))
        .count();
    let count = i64::try_from(extra)
        .ok()
        .and_then(|extra| legacy.checked_add(extra))
        .filter(|count| legacy >= 0 && *count >= 0);
    let end = count.and_then(|count| begin.checked_add(count as u64));
    let Some(end) = end else {
        let message = "chronology semantic cursor overflow".to_owned();
        owner.inner.mark_output_incomplete(message.clone());
        return Err(message);
    };
    owner.chronology_semantic_cursor = end;
    owner
        .chronology_last_step
        .as_mut()
        .expect("saved committed identity")
        .semantic_end = end;
    Ok(boundary_error)
}

fn output_error(owner: &mut FullReactiveSessionCore, py: Python<'_>, error: PyErr) -> PyErr {
    owner
        .inner
        .mark_output_incomplete(format!("chronology snapshot codec failed: {error}"));
    if let Ok(payload) = session_runtime::status_payload(py, &owner.inner) {
        let _ = error
            .value(py)
            .setattr("quantbt_session_diagnostics", payload);
    }
    attach_order_outputs(owner, py, error)
}

fn attach_order_outputs(owner: &FullReactiveSessionCore, py: Python<'_>, error: PyErr) -> PyErr {
    if let Ok(payload) = order_views(owner, py, true) {
        let _ = error
            .value(py)
            .setattr("quantbt_chronology_order_views", payload);
    }
    if let Ok(payload) = order_journal(owner, py) {
        let _ = error
            .value(py)
            .setattr("quantbt_chronology_order_journal", payload);
    }
    error
}

pub(crate) fn order_journal(
    owner: &FullReactiveSessionCore,
    py: Python<'_>,
) -> PyResult<Py<PyDict>> {
    let identity = owner.chronology_last_step.ok_or_else(|| {
        PyValueError::new_err("no committed typed chronology boundary for order journal")
    })?;
    let base = owner.chronology_last_base.as_ref().ok_or_else(|| {
        PyValueError::new_err("committed chronology order journal is missing its base")
    })?;
    let status = owner.inner.runtime_status();
    let profile = owner.inner.chronological_profile().ok_or_else(|| {
        PyValueError::new_err("committed chronology order journal is missing its profile")
    })?;
    if !contract_matches(owner)
        || status.committed_bar != Some(identity.bar)
        || status.next_bar
            != identity
                .bar
                .checked_add(1)
                .ok_or_else(|| PyValueError::new_err("chronology order journal bar overflow"))?
        || status.uncertain_bar.is_some()
        || status.tentative_bar.is_some()
    {
        return Err(PyValueError::new_err(
            "chronology order journal requires its exact committed non-tentative boundary",
        ));
    }
    let records = if owner.inner.chronological_order_journal().is_some() {
        let journal = owner
            .chronology_last_order_journal
            .as_ref()
            .filter(|journal| journal.bar == identity.bar)
            .ok_or_else(|| {
                PyValueError::new_err("committed chronology order journal is missing")
            })?;
        Some(journal.records.as_slice())
    } else {
        if owner.chronology_last_order_journal.is_some() {
            return Err(PyValueError::new_err(
                "chronology order journal capture identity mismatch",
            ));
        }
        None
    };
    let opening = *profile.opening_ns().get(identity.bar).ok_or_else(|| {
        PyValueError::new_err("chronology order journal bar is outside opening clocks")
    })?;
    let closing = owner
        .inner
        .timestamp_ns_at(identity.bar)
        .map_err(PyValueError::new_err)?;
    emit_order_journal_extended(
        py,
        identity.bar,
        records,
        base.event_count,
        base.fill_count,
        opening,
        closing,
        owner.inner.market.n_symbols,
        profile.bundle_fingerprint(),
        max_reject(owner),
    )
}

#[allow(clippy::too_many_arguments)]
fn emit_order_journal(
    py: Python<'_>,
    bar: usize,
    records: Option<&[ChronologicalOrderTransitionV1]>,
    events: i64,
    fills: i64,
    opening: i64,
    closing: i64,
    symbols: usize,
) -> PyResult<Py<PyDict>> {
    emit_order_journal_extended(
        py,
        bar,
        records,
        events,
        fills,
        opening,
        closing,
        symbols,
        CHRONOLOGY_BUNDLE_FINGERPRINT,
        8,
    )
}

#[allow(clippy::too_many_arguments)]
fn emit_order_journal_extended(
    py: Python<'_>,
    bar: usize,
    records: Option<&[ChronologicalOrderTransitionV1]>,
    events: i64,
    fills: i64,
    opening: i64,
    closing: i64,
    symbols: usize,
    bundle: &str,
    max_reject: i64,
) -> PyResult<Py<PyDict>> {
    let bar = i64::try_from(bar)
        .map_err(|_| PyValueError::new_err("chronology order journal bar exceeds i64"))?;
    if events < 0 || fills < 0 {
        return Err(PyValueError::new_err(
            "chronology order journal has invalid native counts",
        ));
    }
    let mut budget = TupleBudget::default();
    budget.add(4)?;
    if let Some(records) = records {
        budget.rows(records.len(), 24)?;
        let mut previous_offsets = (0, 0);
        let mut previous_point = (0, -1, 0.0);
        for row in records {
            validate_point(row.point, opening, closing)?;
            finite(&[row.qty, row.price, row.trigger, row.filled_qty])?;
            let offsets = (row.event_offset, row.fill_offset);
            let point = (
                phase_code(row.point.phase),
                row.point.segment,
                row.point.fraction,
            );
            let status_valid = match row.event_kind {
                0 | 3 | 6 => row.status == 0 && row.filled_qty == 0.0,
                1 | 5 => row.status == 2,
                2 => [0, 2].contains(&row.status) && row.filled_qty == 0.0,
                4 => {
                    [0, 1].contains(&row.status) && row.filled_qty > 0.0 && row.fill_offset < fills
                }
                7 => row.status == 3 && row.reject_code > 0 && row.filled_qty == 0.0,
                _ => false,
            };
            if !status_valid
                || row.event_offset < previous_offsets.0
                || row.event_offset >= events
                || row.fill_offset < previous_offsets.1
                || row.fill_offset > fills
                || point < previous_point
                || row.order_id < 0
                || row.symbol < 0
                || row.symbol as usize >= symbols
                || ![-1, 1].contains(&row.side)
                || !(0..=3).contains(&row.order_type)
                || row.qty <= 0.0
                || row.price < 0.0
                || row.trigger < 0.0
                || row.filled_qty < 0.0
                || row.filled_qty > row.qty
                || (matches!(row.order_type, 1 | 3) && row.price <= 0.0)
                || (matches!(row.order_type, 2 | 3) && row.trigger <= 0.0)
                || !(0..=3).contains(&row.tif)
                || !(0..=1).contains(&row.flags)
                || [row.parent_id, row.group_id, row.oco_id]
                    .iter()
                    .any(|id| *id < -1)
                || !(0..=2).contains(&row.activation)
                || ![0, 1].contains(&row.waiting_parent)
                || (row.event_kind == 6 && row.waiting_parent != 0)
                || row.source_command_index < -1
                || !(0..=max_reject).contains(&row.reject_code)
                || (!matches!(row.event_kind, 1 | 7) && row.reject_code != 0)
            {
                return Err(PyValueError::new_err(
                    "chronology order journal has invalid native transition values or offsets",
                ));
            }
            previous_offsets = offsets;
            previous_point = point;
        }
    }
    let payload = PyDict::new(py);
    payload.set_item("schema", ORDER_JOURNAL_SCHEMA)?;
    payload.set_item("bundle_fingerprint", bundle)?;
    payload.set_item("bar_index", bar)?;
    if let Some(records) = records {
        let rows = records
            .iter()
            .map(|row| encode_order_transition(py, row))
            .collect::<PyResult<Vec<_>>>()?;
        payload.set_item("records", PyTuple::new(py, rows)?)?;
    } else {
        payload.set_item("records", py.None())?;
    }
    Ok(payload.unbind())
}

pub(crate) fn encode_order_transition<'py>(
    py: Python<'py>,
    row: &ChronologicalOrderTransitionV1,
) -> PyResult<Bound<'py, PyTuple>> {
    PyTuple::new(
        py,
        vec![
            row.event_offset.into_py_any(py)?,
            row.fill_offset.into_py_any(py)?,
            phase_code(row.point.phase).into_py_any(py)?,
            i64::from(row.point.segment).into_py_any(py)?,
            row.point.fraction.into_py_any(py)?,
            row.event_kind.into_py_any(py)?,
            row.status.into_py_any(py)?,
            row.order_id.into_py_any(py)?,
            row.symbol.into_py_any(py)?,
            row.side.into_py_any(py)?,
            row.order_type.into_py_any(py)?,
            row.qty.into_py_any(py)?,
            row.price.into_py_any(py)?,
            row.trigger.into_py_any(py)?,
            row.tif.into_py_any(py)?,
            row.flags.into_py_any(py)?,
            row.parent_id.into_py_any(py)?,
            row.group_id.into_py_any(py)?,
            row.oco_id.into_py_any(py)?,
            row.activation.into_py_any(py)?,
            row.waiting_parent.into_py_any(py)?,
            row.source_command_index.into_py_any(py)?,
            row.filled_qty.into_py_any(py)?,
            row.reject_code.into_py_any(py)?,
        ],
    )
}

pub(crate) fn order_views(
    owner: &FullReactiveSessionCore,
    py: Python<'_>,
    retain_active: bool,
) -> PyResult<Py<PyDict>> {
    if !owner.chronology_order_views_enabled {
        return Err(PyValueError::new_err(
            "configure chronology order views before execution",
        ));
    }
    let identity = owner.chronology_last_step.ok_or_else(|| {
        PyValueError::new_err("no committed typed chronology boundary for order views")
    })?;
    let views = owner
        .chronology_last_order_views
        .as_ref()
        .ok_or_else(|| PyValueError::new_err("committed chronology order views are missing"))?;
    let base = owner.chronology_last_base.as_ref().ok_or_else(|| {
        PyValueError::new_err("committed chronology order views are missing their base")
    })?;
    let status = owner.inner.runtime_status();
    if !contract_matches(owner)
        || views.bar != identity.bar
        || status.committed_bar != Some(identity.bar)
        || status.next_bar
            != identity
                .bar
                .checked_add(1)
                .ok_or_else(|| PyValueError::new_err("chronology order view bar overflow"))?
        || status.uncertain_bar.is_some()
        || status.tentative_bar.is_some()
    {
        return Err(PyValueError::new_err(
            "chronology order views require their exact committed non-tentative boundary",
        ));
    }
    emit_order_views_extended(
        py,
        views,
        retain_active,
        base.event_count,
        owner.inner.market.n_symbols,
        owner
            .inner
            .chronological_profile()
            .unwrap()
            .bundle_fingerprint(),
        max_reject(owner),
    )
}

fn validate_active_orders(active: &full::ActiveOrderBuffer, symbols: usize) -> PyResult<()> {
    let rows = active.order_id.len();
    if [
        active.symbol.len(),
        active.side.len(),
        active.order_type.len(),
        active.qty.len(),
        active.price.len(),
        active.trigger.len(),
        active.tif.len(),
        active.flags.len(),
        active.parent_id.len(),
        active.group_id.len(),
        active.oco_id.len(),
        active.activation.len(),
        active.waiting_parent.len(),
    ]
    .iter()
    .any(|length| *length != rows)
    {
        return Err(PyValueError::new_err(
            "chronology active-order columns are not aligned",
        ));
    }
    finite(&active.qty)?;
    finite(&active.price)?;
    finite(&active.trigger)?;
    let mut identifiers = HashSet::with_capacity(rows);
    if active.qty.iter().any(|qty| *qty <= 0.0)
        || active
            .symbol
            .iter()
            .any(|symbol| *symbol < 0 || *symbol as usize >= symbols)
        || active.side.iter().any(|side| ![-1, 1].contains(side))
        || active.order_type.iter().any(|kind| !(0..=3).contains(kind))
        || active
            .order_id
            .iter()
            .any(|id| *id < 0 || !identifiers.insert(*id))
        || active.price.iter().any(|price| *price < 0.0)
        || active.trigger.iter().any(|trigger| *trigger < 0.0)
        || active.tif.iter().any(|tif| !(0..=3).contains(tif))
        || active.flags.iter().any(|flags| *flags < 0)
        || active
            .parent_id
            .iter()
            .chain(&active.group_id)
            .chain(&active.oco_id)
            .any(|id| *id < -1)
        || active
            .activation
            .iter()
            .any(|activation| !(0..=2).contains(activation))
        || active
            .waiting_parent
            .iter()
            .any(|waiting| ![0, 1].contains(waiting))
        || (0..rows).any(|i| {
            (matches!(active.order_type[i], 1 | 3) && active.price[i] <= 0.0)
                || (matches!(active.order_type[i], 2 | 3) && active.trigger[i] <= 0.0)
        })
    {
        return Err(PyValueError::new_err(
            "chronology active-order values are invalid",
        ));
    }
    Ok(())
}

fn encode_active_orders<'py>(
    py: Python<'py>,
    active: &full::ActiveOrderBuffer,
) -> PyResult<Bound<'py, PyTuple>> {
    let mut rows = Vec::with_capacity(active.order_id.len());
    for i in 0..active.order_id.len() {
        let cells = vec![
            active.order_id[i].into_py_any(py)?,
            active.symbol[i].into_py_any(py)?,
            active.side[i].into_py_any(py)?,
            active.order_type[i].into_py_any(py)?,
            active.qty[i].into_py_any(py)?,
            active.price[i].into_py_any(py)?,
            active.trigger[i].into_py_any(py)?,
            active.tif[i].into_py_any(py)?,
            active.flags[i].into_py_any(py)?,
            active.parent_id[i].into_py_any(py)?,
            active.group_id[i].into_py_any(py)?,
            active.oco_id[i].into_py_any(py)?,
            active.activation[i].into_py_any(py)?,
            active.waiting_parent[i].into_py_any(py)?,
        ];
        rows.push(PyTuple::new(py, cells)?);
    }
    PyTuple::new(py, rows)
}

fn emit_order_views(
    py: Python<'_>,
    views: &OrderViewsSnapshot,
    retain_active: bool,
    legacy_event_count: i64,
    symbols: usize,
) -> PyResult<Py<PyDict>> {
    emit_order_views_extended(
        py,
        views,
        retain_active,
        legacy_event_count,
        symbols,
        CHRONOLOGY_BUNDLE_FINGERPRINT,
        8,
    )
}

fn emit_order_views_extended(
    py: Python<'_>,
    views: &OrderViewsSnapshot,
    retain_active: bool,
    legacy_event_count: i64,
    symbols: usize,
    bundle: &str,
    max_reject: i64,
) -> PyResult<Py<PyDict>> {
    let bar = i64::try_from(views.bar)
        .map_err(|_| PyValueError::new_err("chronology order view bar exceeds i64"))?;
    if legacy_event_count < 0 {
        return Err(PyValueError::new_err(
            "chronology order views have an invalid legacy event count",
        ));
    }
    let mut budget = TupleBudget::default();
    budget.add(5)?;
    if retain_active {
        budget.rows(views.active.order_id.len(), 14)?;
        validate_active_orders(&views.active, symbols)?;
    }
    if let Some(commands) = &views.commands {
        budget.rows(commands.len(), 10)?;
        let mut previous_end = 0;
        let mut previous_ingress_end = 0;
        let mut spans_in_tape_order = true;
        for (index, command) in commands.iter().enumerate() {
            let valid_reject = (1..=max_reject).contains(&command.reject_code)
                || (command.action == full::ACTION_REPLACE
                    && matches!(
                        command.reject_code,
                        REJECT_FOK_INSUFFICIENT_QUANTITY | REJECT_EXPIRED_REPLACEMENT
                    ));
            if i64::try_from(index).ok() != Some(command.local_row)
                || command.source_command_index < -1
                || (!(0..=4).contains(&command.action)
                    && (command.accepted || command.reject_code != 6))
                || command.order_id < -1
                || command.target_id < -1
                || command.canceled_count < 0
                || command.legacy_event_start < 0
                || (command.action != full::ACTION_REPLACE
                    && command.legacy_event_start < previous_ingress_end)
                || command.legacy_event_end <= command.legacy_event_start
                || command.legacy_event_end > legacy_event_count
                || (command.accepted && command.reject_code != 0)
                || (!command.accepted && !valid_reject)
            {
                return Err(PyValueError::new_err(
                    "chronology command dispositions have invalid completion evidence",
                ));
            }
            spans_in_tape_order &= command.legacy_event_start >= previous_end;
            previous_end = command.legacy_event_end;
            if command.action != full::ACTION_REPLACE {
                previous_ingress_end = command.legacy_event_end;
            }
        }
        if !spans_in_tape_order {
            let mut spans: Vec<_> = commands
                .iter()
                .map(|command| (command.legacy_event_start, command.legacy_event_end))
                .collect();
            spans.sort_unstable();
            if spans.windows(2).any(|pair| pair[0].1 > pair[1].0) {
                return Err(PyValueError::new_err(
                    "chronology command disposition spans overlap",
                ));
            }
        }
    }
    let payload = PyDict::new(py);
    payload.set_item("schema", ORDER_VIEWS_SCHEMA)?;
    payload.set_item("bundle_fingerprint", bundle)?;
    payload.set_item("bar_index", bar)?;
    if retain_active {
        payload.set_item("active_orders", encode_active_orders(py, &views.active)?)?;
    } else {
        payload.set_item("active_orders", py.None())?;
    }
    if let Some(commands) = &views.commands {
        let rows = commands.iter().map(|command| {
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
        payload.set_item("command_dispositions", PyTuple::new(py, rows)?)?;
    } else {
        payload.set_item("command_dispositions", py.None())?;
    }
    Ok(payload.unbind())
}

pub(crate) fn snapshot(
    owner: &mut FullReactiveSessionCore,
    py: Python<'_>,
) -> PyResult<Py<PyDict>> {
    let identity = owner.chronology_last_step.ok_or_else(|| {
        PyValueError::new_err(
            "no committed chronology snapshot; execute a typed chronology step first",
        )
    })?;
    let result = (|| {
        let base = owner.chronology_last_base.as_ref().ok_or_else(|| {
            PyValueError::new_err("committed chronology snapshot is missing its base")
        })?;
        let profile = owner
            .inner
            .chronological_profile()
            .ok_or_else(|| PyValueError::new_err("committed chronology profile is missing"))?;
        let opening = *profile.opening_ns().get(identity.bar).ok_or_else(|| {
            PyValueError::new_err("chronology snapshot bar is outside opening clocks")
        })?;
        let closing = owner
            .inner
            .timestamp_ns_at(identity.bar)
            .map_err(PyValueError::new_err)?;
        let status = owner.inner.runtime_status();
        if status.committed_bar != Some(identity.bar)
            || status.uncertain_bar.is_some()
            || status.tentative_bar.is_some()
            || !contract_matches(owner)
        {
            return Err(PyValueError::new_err(
                "chronology snapshot is not at its committed owner boundary",
            ));
        }
        // A stopped V4 batch can still expose its last committed step. Only
        // configured capacity closeout uses the ready-owner observation.
        let capacity_fee = owner.inner.capacity_closeout_fee_v2();
        let capacity_progress = if capacity_fee.is_some() {
            owner
                .inner
                .capacity_closeout_progress_v2()
                .map_err(PyValueError::new_err)?
        } else {
            None
        };
        emit_extended(
            py,
            base,
            &owner.chronology_buffers,
            &owner.chronology_last_records,
            identity,
            profile.path(),
            opening,
            closing,
            owner.inner.market.n_symbols,
            profile.contract_id(),
            profile.bundle_fingerprint(),
            max_reject(owner),
            owner.inner.forced_closeout_fee_v1(),
            owner.inner.forced_closeout_witness_v1(),
            capacity_fee,
            capacity_progress.as_ref(),
        )
    })();
    result.map_err(|error| output_error(owner, py, error))
}

fn semantic_count(legacy: i64, records: &[ChronologyRecordV1]) -> PyResult<i64> {
    let extras = records
        .iter()
        .filter(|record| !matches!(record, ChronologyRecordV1::PhaseSpan { .. }))
        .count();
    i64::try_from(extras)
        .ok()
        .and_then(|extras| legacy.checked_add(extras))
        .filter(|count| legacy >= 0 && *count >= 0)
        .ok_or_else(|| PyValueError::new_err("invalid chronology semantic event count"))
}

#[derive(Default)]
struct TupleBudget(usize);

impl TupleBudget {
    fn add(&mut self, cells: usize) -> PyResult<()> {
        self.0 = self
            .0
            .checked_add(cells)
            .filter(|total| *total <= MAX_TUPLE_CELLS)
            .ok_or_else(|| {
                PyValueError::new_err("chronology snapshot exceeds 100000 tuple cells")
            })?;
        Ok(())
    }

    fn rows(&mut self, count: usize, width: usize) -> PyResult<()> {
        self.add(
            count
                .checked_mul(width + 1)
                .ok_or_else(|| PyValueError::new_err("chronology tuple cell count overflow"))?,
        )
    }
}

fn finite(values: &[f64]) -> PyResult<()> {
    if values.iter().any(|value| !value.is_finite()) {
        return Err(PyValueError::new_err(
            "chronology snapshot contains a nonfinite value",
        ));
    }
    Ok(())
}

fn phase_code(phase: ChronologyPhaseV1) -> i64 {
    match phase {
        ChronologyPhaseV1::Open => 0,
        ChronologyPhaseV1::Path => 1,
        ChronologyPhaseV1::Close => 2,
    }
}

fn point_of(record: &ChronologyRecordV1) -> ChronologyPointV1 {
    match record {
        ChronologyRecordV1::PhaseSpan { point, .. }
        | ChronologyRecordV1::Trigger { point, .. }
        | ChronologyRecordV1::Funding { point, .. } => *point,
        ChronologyRecordV1::Liquidation(witness) => witness.point,
    }
}

fn validate_point(point: ChronologyPointV1, opening: i64, closing: i64) -> PyResult<()> {
    let geometry = match point.phase {
        ChronologyPhaseV1::Open => point.segment == -1 && point.fraction == 0.0,
        ChronologyPhaseV1::Path => (0..=2).contains(&point.segment),
        ChronologyPhaseV1::Close => point.segment == 2 && point.fraction == 1.0,
    };
    if opening == i64::MIN
        || opening >= closing
        || point.opening_ns != opening
        || point.closing_ns != closing
        || !point.fraction.is_finite()
        || !(0.0..=1.0).contains(&point.fraction)
        || !geometry
    {
        return Err(PyValueError::new_err(
            "chronology record has invalid clocks or phase geometry",
        ));
    }
    Ok(())
}

fn validate_witness(
    positions: &[f64],
    prices: &[f64],
    symbols: usize,
    budget: &mut TupleBudget,
) -> PyResult<()> {
    if positions.len() != symbols
        || prices.len() != symbols
        || prices.iter().any(|price| *price <= 0.0)
    {
        return Err(PyValueError::new_err(
            "chronology inventory witness is not aligned or has invalid prices",
        ));
    }
    finite(positions)?;
    finite(prices)?;
    budget.add(positions.len())?;
    budget.add(prices.len())
}

pub(crate) fn validate_buffers_extended(
    buffers: &full::StepBuffers,
    base: &FullStepResultCore,
    mask: u8,
    symbols: usize,
    max_reject: i64,
) -> PyResult<()> {
    let fills = &buffers.fills;
    let events = &buffers.events;
    let nf = fills.order_id.len();
    let ne = events.kind.len();
    if [
        fills.symbol.len(),
        fills.side.len(),
        fills.qty.len(),
        fills.price.len(),
        fills.fee.len(),
        fills.reason.len(),
        fills.ambiguity.len(),
        fills.order_type.len(),
    ]
    .iter()
    .any(|len| *len != nf)
        || [
            events.status.len(),
            events.order_id.len(),
            events.target_id.len(),
            events.symbol.len(),
            events.reject_code.len(),
        ]
        .iter()
        .any(|len| *len != ne)
    {
        return Err(PyValueError::new_err(
            "chronology typed buffer columns are not aligned",
        ));
    }
    if mask & (full::OUTPUT_FILLS | full::OUTPUT_EVENTS) != 0 {
        if i64::try_from(nf).ok() != Some(base.fill_count)
            || i64::try_from(ne).ok() != Some(base.event_count)
        {
            return Err(PyValueError::new_err(
                "chronology typed buffers do not match legacy counts",
            ));
        }
    } else if nf != 0 || ne != 0 {
        return Err(PyValueError::new_err(
            "chronology count-only output has unexpected typed rows",
        ));
    }
    finite(&fills.qty)?;
    finite(&fills.price)?;
    finite(&fills.fee)?;
    if (0..nf).any(|i| {
        fills.order_id[i] < -1
            || ![-1, 1].contains(&fills.side[i])
            || fills.qty[i] <= 0.0
            || fills.price[i] <= 0.0
            || fills.fee[i] < 0.0
            || fills.reason[i] < 0
            || fills.ambiguity[i] < 0
            || !(0..=3).contains(&fills.order_type[i])
    }) || (0..ne).any(|i| {
        let valid_reject = (0..=max_reject).contains(&events.reject_code[i])
            || (events.kind[i] == full::EVENT_REJECT
                && events.status[i] == full::STATUS_REJECTED
                && matches!(
                    events.reject_code[i],
                    REJECT_FOK_INSUFFICIENT_QUANTITY | REJECT_EXPIRED_REPLACEMENT
                ));
        !(0..=7).contains(&events.kind[i])
            || !(0..=3).contains(&events.status[i])
            || events.order_id[i] < -1
            || events.target_id[i] < -1
            || events.symbol[i] < -1
            || events.symbol[i] >= symbols as i64
            || !valid_reject
    }) {
        return Err(PyValueError::new_err(
            "chronology typed row has invalid units or codes",
        ));
    }
    if fills
        .symbol
        .iter()
        .any(|symbol| *symbol < 0 || *symbol as usize >= symbols)
    {
        return Err(PyValueError::new_err(
            "chronology fill symbol is outside the market",
        ));
    }
    let mut fill = 0;
    for event in 0..ne {
        if events.kind[event] == full::EVENT_FILL {
            if fill >= nf
                || events.order_id[event] != fills.order_id[fill]
                || events.symbol[event] != fills.symbol[fill]
            {
                return Err(PyValueError::new_err(
                    "chronology fill/event lineage mismatch",
                ));
            }
            fill += 1;
        }
    }
    if fill != nf {
        return Err(PyValueError::new_err(
            "chronology fill/event counts disagree",
        ));
    }
    Ok(())
}

#[cfg(test)]
#[allow(clippy::too_many_arguments)]
fn validate(
    base: &FullStepResultCore,
    buffers: &full::StepBuffers,
    records: &[ChronologyRecordV1],
    identity: SnapshotIdentity,
    opening: i64,
    closing: i64,
    symbols: usize,
) -> PyResult<i64> {
    validate_extended(
        base, buffers, records, identity, opening, closing, symbols, 8, None, None,
    )
}

#[allow(clippy::too_many_arguments)]
fn validate_extended(
    base: &FullStepResultCore,
    buffers: &full::StepBuffers,
    records: &[ChronologyRecordV1],
    identity: SnapshotIdentity,
    opening: i64,
    closing: i64,
    symbols: usize,
    max_reject: i64,
    closeout: Option<&ForcedCloseoutWitnessV1>,
    capacity: Option<&CapacityCloseoutProgressV2>,
) -> PyResult<i64> {
    finite(&[
        base.equity,
        base.fee,
        base.turnover,
        base.funding,
        base.initial_margin,
        base.maintenance_margin,
        base.total_fee,
        base.total_turnover,
        base.total_funding,
    ])?;
    if [
        base.fee,
        base.turnover,
        base.initial_margin,
        base.maintenance_margin,
        base.total_fee,
        base.total_turnover,
    ]
    .iter()
    .any(|value| *value < 0.0)
        || (base.liquidated
            && (base.liquidation_bar < 0
                || base.liquidation_bar > identity.bar as i64
                || !(1..=3).contains(&base.liquidation_reason)))
        || (!base.liquidated && (base.liquidation_bar != -1 || base.liquidation_reason != 0))
    {
        return Err(PyValueError::new_err(
            "chronology account projection/status mismatch",
        ));
    }
    if let Some(positions) = &base.positions {
        if positions.len() != symbols {
            return Err(PyValueError::new_err(
                "chronology base positions are not aligned",
            ));
        }
        finite(positions)?;
    }
    let count = semantic_count(base.event_count, records)?;
    if base.fill_count < 0
        || base.rejected_count < 0
        || base.canceled_count < 0
        || base.total_rejected < 0
        || base.total_canceled < 0
        || base.fill_end.checked_sub(base.fill_begin) != Some(base.fill_count as u64)
        || base.event_end.checked_sub(base.event_begin) != Some(base.event_count as u64)
        || base.order_delta_end.checked_sub(base.order_delta_begin) != Some(base.event_count as u64)
        || base.position_delta_end < base.position_delta_begin
        || identity.semantic_end.checked_sub(identity.semantic_begin) != Some(count as u64)
        || base.fills.is_some()
        || base.events.is_some()
        || base.active_orders.is_some()
        || base.positions.is_some() != (identity.output_mask & full::OUTPUT_POSITIONS != 0)
        || opening == i64::MIN
        || opening >= closing
        || i64::try_from(identity.bar).is_err()
    {
        return Err(PyValueError::new_err(
            "chronology snapshot has inconsistent counters, cursors or base projections",
        ));
    }
    validate_buffers_extended(buffers, base, identity.output_mask, symbols, max_reject)?;
    let mut budget = TupleBudget::default();
    budget.add(43)?;
    if let Some(positions) = &base.positions {
        budget.add(positions.len())?;
    }
    if identity.output_mask & full::OUTPUT_FILLS != 0 {
        budget.rows(buffers.fills.order_id.len(), 9)?;
    }
    if identity.output_mask & full::OUTPUT_EVENTS != 0 {
        budget.rows(buffers.events.kind.len(), 6)?;
    }
    let mut covered = (0, 0);
    let mut previous = None;
    let mut pending: Vec<(ChronologyPointV1, i64, i64)> = Vec::new();
    let mut last_offsets = (0, 0);
    let mut funding = None;
    let mut liquidation = None;
    for record in records {
        let point = point_of(record);
        validate_point(point, opening, closing)?;
        let key = (phase_code(point.phase), point.segment, point.fraction);
        if previous.is_some_and(|previous| key < previous) {
            return Err(PyValueError::new_err(
                "chronology records are not in phase order",
            ));
        }
        previous = Some(key);
        let offsets = match record {
            ChronologyRecordV1::PhaseSpan { .. } => None,
            ChronologyRecordV1::Trigger {
                event_offset,
                fill_offset,
                ..
            }
            | ChronologyRecordV1::Funding {
                event_offset,
                fill_offset,
                ..
            } => Some((*event_offset, *fill_offset)),
            ChronologyRecordV1::Liquidation(witness) => {
                Some((witness.event_offset, witness.fill_offset))
            }
        };
        if let Some(offsets) = offsets {
            if offsets.0 < last_offsets.0
                || offsets.1 < last_offsets.1
                || offsets.0 > base.event_count
                || offsets.1 > base.fill_count
                || (!buffers.events.kind.is_empty()
                    && buffers.events.kind[..offsets.0 as usize]
                        .iter()
                        .filter(|kind| **kind == full::EVENT_FILL)
                        .count() as i64
                        != offsets.1)
            {
                return Err(PyValueError::new_err(
                    "chronology extra insertion/fill offset mismatch",
                ));
            }
            last_offsets = offsets;
        }
        match record {
            ChronologyRecordV1::PhaseSpan {
                event_start,
                event_end,
                fill_start,
                fill_end,
                ..
            } => {
                budget.add(11)?;
                if (*event_start, *fill_start) != covered
                    || event_end < event_start
                    || fill_end < fill_start
                    || *event_end > base.event_count
                    || *fill_end > base.fill_count
                    || pending.iter().any(|(at, event, fill)| {
                        *at != point
                            || event < event_start
                            || event > event_end
                            || fill < fill_start
                            || fill > fill_end
                    })
                {
                    return Err(PyValueError::new_err(
                        "chronology phase spans have gaps or inconsistent local offsets",
                    ));
                }
                pending.clear();
                covered = (*event_end, *fill_end);
            }
            ChronologyRecordV1::Trigger {
                event_offset,
                fill_offset,
                ..
            } => {
                budget.add(10)?;
                pending.push((point, *event_offset, *fill_offset));
            }
            ChronologyRecordV1::Funding {
                event_offset,
                fill_offset,
                amount,
                positions,
                prices,
                ..
            } => {
                budget.add(12)?;
                finite(&[*amount])?;
                if funding.replace(*amount).is_some() {
                    return Err(PyValueError::new_err(
                        "duplicate chronology funding witness",
                    ));
                }
                validate_witness(positions, prices, symbols, &mut budget)?;
                pending.push((point, *event_offset, *fill_offset));
            }
            ChronologyRecordV1::Liquidation(witness) => {
                budget.add(14)?;
                finite(&[witness.equity, witness.maintenance_margin])?;
                if witness.maintenance_margin < 0.0
                    || !(1..=3).contains(&witness.reason)
                    || liquidation.replace(witness.reason).is_some()
                {
                    return Err(PyValueError::new_err(
                        "invalid chronology liquidation witness",
                    ));
                }
                validate_witness(&witness.positions, &witness.prices, symbols, &mut budget)?;
                pending.push((point, witness.event_offset, witness.fill_offset));
            }
        }
    }
    if covered != (base.event_count, base.fill_count) || !pending.is_empty() {
        return Err(PyValueError::new_err(
            "chronology snapshot is missing phase coverage",
        ));
    }
    let current_liquidation = base.liquidated && base.liquidation_bar == identity.bar as i64;
    let halted_equity = if let Some(w) = closeout {
        crate::forced_closeout::validate(w, symbols)?;
        if !base.liquidated || base.liquidation_bar != w.bar as i64 || w.bar > identity.bar {
            return Err(PyValueError::new_err(
                "native closeout/step liquidation frontier mismatch",
            ));
        }
        w.residual_equity
    } else if let Some(progress) = capacity {
        if base.liquidated != progress.witness.completed_bar.is_some()
            || base.equity != progress.current_equity
            || base
                .positions
                .as_ref()
                .is_some_and(|q| q != &progress.remaining_positions)
            || (base.liquidated
                && progress.witness.completed_bar != Some(base.liquidation_bar as usize))
        {
            return Err(PyValueError::new_err(
                "capacity liquidation/step owner frontier mismatch",
            ));
        }
        progress.current_equity
    } else {
        0.0
    };
    if funding.unwrap_or(0.0) != base.funding
        || liquidation.is_some() != current_liquidation
        || liquidation.is_some_and(|reason| reason != base.liquidation_reason)
        || (base.liquidated
            && (base.equity != halted_equity
                || base.initial_margin != 0.0
                || base.maintenance_margin != 0.0
                || base
                    .positions
                    .as_ref()
                    .is_some_and(|positions| positions.iter().any(|value| *value != 0.0))))
    {
        return Err(PyValueError::new_err(
            "chronology funding/liquidation witness disagrees with account",
        ));
    }
    Ok(count)
}

pub(crate) fn encode_record<'py>(
    py: Python<'py>,
    record: &ChronologyRecordV1,
) -> PyResult<Bound<'py, PyTuple>> {
    let point = point_of(record);
    let kind: i64 = match record {
        ChronologyRecordV1::PhaseSpan { .. } => 0,
        ChronologyRecordV1::Trigger { .. } => 1,
        ChronologyRecordV1::Funding { .. } => 2,
        ChronologyRecordV1::Liquidation(_) => 3,
    };
    let mut cells = vec![
        kind.into_py_any(py)?,
        phase_code(point.phase).into_py_any(py)?,
        i64::from(point.segment).into_py_any(py)?,
        point.fraction.into_py_any(py)?,
        point.opening_ns.into_py_any(py)?,
        point.closing_ns.into_py_any(py)?,
    ];
    match record {
        ChronologyRecordV1::PhaseSpan {
            event_start,
            event_end,
            fill_start,
            fill_end,
            ..
        } => {
            for value in [event_start, event_end, fill_start, fill_end] {
                cells.push((*value).into_py_any(py)?);
            }
        }
        ChronologyRecordV1::Trigger {
            event_offset,
            fill_offset,
            order_id,
            ..
        } => {
            for value in [event_offset, fill_offset, order_id] {
                cells.push((*value).into_py_any(py)?);
            }
        }
        ChronologyRecordV1::Funding {
            event_offset,
            fill_offset,
            amount,
            positions,
            prices,
            ..
        } => {
            cells.push((*event_offset).into_py_any(py)?);
            cells.push((*fill_offset).into_py_any(py)?);
            cells.push((*amount).into_py_any(py)?);
            cells.push(PyTuple::new(py, positions)?.into_any().unbind());
            cells.push(PyTuple::new(py, prices)?.into_any().unbind());
        }
        ChronologyRecordV1::Liquidation(witness) => {
            cells.push(witness.event_offset.into_py_any(py)?);
            cells.push(witness.fill_offset.into_py_any(py)?);
            cells.push(witness.equity.into_py_any(py)?);
            cells.push(witness.maintenance_margin.into_py_any(py)?);
            cells.push(witness.reason.into_py_any(py)?);
            cells.push(PyTuple::new(py, &witness.positions)?.into_any().unbind());
            cells.push(PyTuple::new(py, &witness.prices)?.into_any().unbind());
        }
    }
    PyTuple::new(py, cells)
}

fn encode_fills<'py>(py: Python<'py>, fills: &full::FillBuffer) -> PyResult<Bound<'py, PyTuple>> {
    let rows = (0..fills.order_id.len()).map(|i| {
        (
            fills.order_id[i],
            fills.symbol[i],
            fills.side[i],
            fills.qty[i],
            fills.price[i],
            fills.fee[i],
            fills.reason[i],
            fills.ambiguity[i],
            fills.order_type[i],
        )
    });
    PyTuple::new(py, rows)
}

fn encode_events<'py>(
    py: Python<'py>,
    events: &full::EventBuffer,
) -> PyResult<Bound<'py, PyTuple>> {
    let rows = (0..events.kind.len()).map(|i| {
        (
            events.kind[i],
            events.status[i],
            events.order_id[i],
            events.target_id[i],
            events.symbol[i],
            events.reject_code[i],
        )
    });
    PyTuple::new(py, rows)
}

#[allow(clippy::too_many_arguments)]
fn emit(
    py: Python<'_>,
    base: &FullStepResultCore,
    buffers: &full::StepBuffers,
    records: &[ChronologyRecordV1],
    identity: SnapshotIdentity,
    path: ModeledPathV1,
    opening: i64,
    closing: i64,
    symbols: usize,
) -> PyResult<Py<PyDict>> {
    emit_extended(
        py,
        base,
        buffers,
        records,
        identity,
        path,
        opening,
        closing,
        symbols,
        CONTRACT_ID,
        CHRONOLOGY_BUNDLE_FINGERPRINT,
        8,
        None,
        None,
        None,
        None,
    )
}

#[allow(clippy::too_many_arguments)]
fn emit_extended(
    py: Python<'_>,
    base: &FullStepResultCore,
    buffers: &full::StepBuffers,
    records: &[ChronologyRecordV1],
    identity: SnapshotIdentity,
    path: ModeledPathV1,
    opening: i64,
    closing: i64,
    symbols: usize,
    contract_id: &str,
    bundle: &str,
    max_reject: i64,
    forced_policy: Option<f64>,
    closeout: Option<&ForcedCloseoutWitnessV1>,
    capacity_policy: Option<f64>,
    capacity: Option<&CapacityCloseoutProgressV2>,
) -> PyResult<Py<PyDict>> {
    if (capacity_policy.is_some() && forced_policy.is_some())
        || (capacity_policy.is_some() && base.liquidated && capacity.is_none())
    {
        return Err(PyValueError::new_err(
            "ambiguous or missing native capacity liquidation authority",
        ));
    }
    let count = validate_extended(
        base, buffers, records, identity, opening, closing, symbols, max_reject, closeout, capacity,
    )?;
    let chronology = PyDict::new(py);
    chronology.set_item(
        "schema",
        if capacity_policy.is_some() {
            crate::capacity_closeout::STEP_SCHEMA
        } else if forced_policy.is_some() {
            crate::forced_closeout::STEP_SCHEMA
        } else {
            SNAPSHOT_SCHEMA
        },
    )?;
    if let Some(rate) = forced_policy {
        chronology.set_item("closeout_fee_rate", rate)?;
        if let Some(w) = closeout {
            chronology.set_item("closeout", crate::forced_closeout::encode(py, w)?)?;
        } else {
            chronology.set_item("closeout", py.None())?;
        }
    }
    if let Some(rate) = capacity_policy {
        chronology.set_item("capacity_closeout_fee_rate", rate)?;
        if let Some(progress) = capacity {
            chronology.set_item(
                "capacity_closeout",
                crate::capacity_closeout::encode(py, progress)?,
            )?;
        } else {
            chronology.set_item("capacity_closeout", py.None())?;
        }
    }
    chronology.set_item("bundle_fingerprint", bundle)?;
    chronology.set_item("contract_id", contract_id)?;
    chronology.set_item("bar_index", identity.bar as i64)?;
    chronology.set_item(
        "path",
        match path {
            ModeledPathV1::OHLC => "OHLC",
            ModeledPathV1::OLHC => "OLHC",
        },
    )?;
    chronology.set_item("legacy_event_count", base.event_count)?;
    chronology.set_item("semantic_extra_count", count - base.event_count)?;
    chronology.set_item("semantic_event_count", count)?;
    chronology.set_item("semantic_event_begin", identity.semantic_begin)?;
    chronology.set_item("semantic_event_end", identity.semantic_end)?;
    if identity.output_mask & full::OUTPUT_FILLS != 0 {
        chronology.set_item("fills", encode_fills(py, &buffers.fills)?)?;
    } else {
        chronology.set_item("fills", py.None())?;
    }
    if identity.output_mask & full::OUTPUT_EVENTS != 0 {
        chronology.set_item("events", encode_events(py, &buffers.events)?)?;
    } else {
        chronology.set_item("events", py.None())?;
    }
    let rows = records
        .iter()
        .map(|record| encode_record(py, record))
        .collect::<PyResult<Vec<_>>>()?;
    chronology.set_item("records", PyTuple::new(py, rows)?)?;
    let payload = PyDict::new(py);
    payload.set_item("base", Py::new(py, base.clone())?)?;
    payload.set_item("chronology", chronology)?;
    Ok(payload.unbind())
}

#[cfg(test)]
mod tests {
    use super::*;
    use pyo3::types::{PyBool, PyFloat, PyInt};
    use quantbt_engine::session::chronology::ChronologicalLiquidationV1;

    const EXACT_ID: i64 = (1_i64 << 53) + 1;
    const OPENING: i64 = EXACT_ID + 100;
    const CLOSING: i64 = OPENING + 10;

    fn order_journal_record() -> ChronologicalOrderTransitionV1 {
        ChronologicalOrderTransitionV1 {
            event_offset: 0,
            fill_offset: 0,
            point: ChronologyPointV1 {
                phase: ChronologyPhaseV1::Open,
                segment: -1,
                fraction: 0.0,
                opening_ns: OPENING,
                closing_ns: CLOSING,
            },
            event_kind: 0,
            status: 0,
            order_id: EXACT_ID,
            symbol: 0,
            side: -1,
            order_type: 3,
            qty: 2.0,
            price: 150.0,
            trigger: 140.0,
            tif: 3,
            flags: 1,
            parent_id: EXACT_ID + 1,
            group_id: EXACT_ID + 2,
            oco_id: EXACT_ID + 3,
            activation: 1,
            waiting_parent: 1,
            source_command_index: EXACT_ID + 4,
            filled_qty: 0.0,
            reject_code: 0,
        }
    }

    #[test]
    fn order_journal_tuple24_exact_keys_types_ids_and_detached_ownership() {
        Python::initialize();
        Python::attach(|py| {
            let mut records = vec![order_journal_record()];
            let saved =
                emit_order_journal(py, 1, Some(&records), 1, 0, OPENING, CLOSING, 1).unwrap();
            let second =
                emit_order_journal(py, 1, Some(&records), 1, 0, OPENING, CLOSING, 1).unwrap();
            let mapping = saved.bind(py);
            assert_eq!(mapping.len(), 4);
            for (key, expected) in [
                ("schema", ORDER_JOURNAL_SCHEMA),
                ("bundle_fingerprint", CHRONOLOGY_BUNDLE_FINGERPRINT),
            ] {
                assert_eq!(
                    mapping
                        .get_item(key)
                        .unwrap()
                        .unwrap()
                        .extract::<String>()
                        .unwrap(),
                    expected
                );
            }
            assert_eq!(
                mapping
                    .get_item("bar_index")
                    .unwrap()
                    .unwrap()
                    .extract::<i64>()
                    .unwrap(),
                1
            );
            let rows = mapping
                .get_item("records")
                .unwrap()
                .unwrap()
                .cast_into::<PyTuple>()
                .unwrap();
            let row = rows.get_item(0).unwrap().cast_into::<PyTuple>().unwrap();
            assert_eq!(row.len(), 24);
            for index in 0..24 {
                let cell = row.get_item(index).unwrap();
                if [4, 11, 12, 13, 22].contains(&index) {
                    assert!(cell.is_instance_of::<PyFloat>());
                } else {
                    assert!(cell.is_instance_of::<PyInt>());
                }
            }
            for (index, value) in [
                (7, EXACT_ID),
                (16, EXACT_ID + 1),
                (17, EXACT_ID + 2),
                (18, EXACT_ID + 3),
                (21, EXACT_ID + 4),
            ] {
                assert_eq!(
                    row.get_item(index).unwrap().extract::<i64>().unwrap(),
                    value
                );
            }
            assert_eq!(row.get_item(3).unwrap().extract::<i64>().unwrap(), -1);
            assert_eq!(row.get_item(9).unwrap().extract::<i64>().unwrap(), -1);
            records.clear();
            mapping.set_item("records", py.None()).unwrap();
            assert_eq!(row.get_item(11).unwrap().extract::<f64>().unwrap(), 2.0);
            assert_eq!(
                second
                    .bind(py)
                    .get_item("records")
                    .unwrap()
                    .unwrap()
                    .cast::<PyTuple>()
                    .unwrap()
                    .len(),
                1
            );
        });
    }

    #[test]
    fn order_journal_none_empty_and_default_capture_cost_are_distinct() {
        Python::initialize();
        Python::attach(|py| {
            let mut owner = order_views_pristine_owner();
            let before = (
                owner.inner.next_bar(),
                owner.inner.equity,
                owner.inner.engine_scan_counters(),
            );
            retain_order_journal(&mut owner, usize::MAX);
            assert!(owner.chronology_last_order_journal.is_none());
            assert!(owner.inner.chronological_order_journal().is_none());
            assert_eq!(
                before,
                (
                    owner.inner.next_bar(),
                    owner.inner.equity,
                    owner.inner.engine_scan_counters()
                )
            );
            let off = emit_order_journal(py, 0, None, 0, 0, OPENING, CLOSING, 1).unwrap();
            assert!(off.bind(py).get_item("records").unwrap().unwrap().is_none());
            let empty = emit_order_journal(py, 0, Some(&[]), 0, 0, OPENING, CLOSING, 1).unwrap();
            assert_eq!(
                empty
                    .bind(py)
                    .get_item("records")
                    .unwrap()
                    .unwrap()
                    .cast::<PyTuple>()
                    .unwrap()
                    .len(),
                0
            );
            configure_order_journal(&mut owner, true).unwrap();
            assert!(owner.inner.chronological_command_dispositions().is_none());
            owner.reset();
            assert!(
                owner
                    .inner
                    .chronological_order_journal()
                    .unwrap()
                    .is_empty()
            );
            assert!(owner.chronological_order_journal_v1(py).is_err());
        });
    }

    #[test]
    fn order_journal_codec_rejects_nonfinite_units_status_offsets_and_cell_overflow() {
        Python::initialize();
        Python::attach(|py| {
            let valid = order_journal_record();
            assert!(
                emit_order_journal(
                    py,
                    1,
                    Some(std::slice::from_ref(&valid)),
                    1,
                    0,
                    OPENING,
                    CLOSING,
                    1
                )
                .is_ok()
            );
            let mut invalids = Vec::new();
            let mut bad = valid.clone();
            bad.event_offset = -1;
            invalids.push(bad);
            let mut bad = valid.clone();
            bad.event_offset = 1;
            invalids.push(bad);
            let mut bad = valid.clone();
            bad.fill_offset = 1;
            invalids.push(bad);
            let mut bad = valid.clone();
            bad.qty = f64::NAN;
            invalids.push(bad);
            let mut bad = valid.clone();
            bad.qty = 0.0;
            invalids.push(bad);
            let mut bad = valid.clone();
            bad.filled_qty = 3.0;
            invalids.push(bad);
            let mut bad = valid.clone();
            bad.price = -1.0;
            invalids.push(bad);
            let mut bad = valid.clone();
            bad.trigger = f64::INFINITY;
            invalids.push(bad);
            let mut bad = valid.clone();
            bad.status = 1;
            invalids.push(bad);
            let mut bad = valid.clone();
            bad.symbol = 1;
            invalids.push(bad);
            let mut bad = valid.clone();
            bad.source_command_index = -2;
            invalids.push(bad);
            let mut bad = valid.clone();
            bad.waiting_parent = 2;
            invalids.push(bad);
            let mut bad = valid.clone();
            bad.point.fraction = 0.5;
            invalids.push(bad);
            let mut bad = valid.clone();
            bad.point.closing_ns += 1;
            invalids.push(bad);
            for bad in invalids {
                assert!(
                    emit_order_journal(py, 1, Some(&[bad]), 1, 0, OPENING, CLOSING, 1).is_err()
                );
            }
            assert!(
                emit_order_journal(py, 1, Some(&vec![valid; 4000]), 1, 0, OPENING, CLOSING, 1)
                    .is_err()
            );
        });
    }

    #[test]
    fn order_journal_codec_preserves_native_terminal_and_activation_meanings() {
        Python::initialize();
        Python::attach(|py| {
            for (kind, status, filled, reject) in [
                (0, 0, 0.0, 0),
                (1, 2, 0.0, 1),
                (2, 2, 0.0, 0),
                (2, 0, 0.0, 0),
                (3, 0, 0.0, 0),
                (4, 1, 1.0, 0),
                (5, 2, 0.0, 0),
                (6, 0, 0.0, 0),
                (7, 3, 0.0, 1),
            ] {
                let mut record = order_journal_record();
                record.event_kind = kind;
                record.status = status;
                record.filled_qty = filled;
                record.reject_code = reject;
                record.waiting_parent = 0;
                record.source_command_index = -1;
                let payload =
                    emit_order_journal(py, 1, Some(&[record]), 1, 1, OPENING, CLOSING, 1).unwrap();
                let row = payload
                    .bind(py)
                    .get_item("records")
                    .unwrap()
                    .unwrap()
                    .cast_into::<PyTuple>()
                    .unwrap()
                    .get_item(0)
                    .unwrap()
                    .cast_into::<PyTuple>()
                    .unwrap();
                assert_eq!(row.get_item(5).unwrap().extract::<i64>().unwrap(), kind);
                assert_eq!(row.get_item(6).unwrap().extract::<i64>().unwrap(), status);
                assert_eq!(row.get_item(21).unwrap().extract::<i64>().unwrap(), -1);
                assert_eq!(row.get_item(22).unwrap().extract::<f64>().unwrap(), filled);
                assert_eq!(row.get_item(23).unwrap().extract::<i64>().unwrap(), reject);
            }
        });
    }

    #[test]
    fn order_journal_getter_rejects_uncertain_tentative_stale_and_reset_owners() {
        Python::initialize();
        Python::attach(|py| {
            let mut owner = committed_order_owner(true);
            let saved = owner.chronological_order_journal_v1(py).unwrap();
            let before = (
                owner.inner.next_bar(),
                owner.inner.equity,
                owner.event_cursor,
                owner.chronology_semantic_cursor,
            );
            assert!(configure_order_journal(&mut owner, false).is_err());
            assert!(
                owner
                    .inner
                    .step_with_buffers_retaining_commit(
                        1,
                        &[],
                        &[],
                        &[],
                        0,
                        0,
                        false,
                        &mut owner.chronology_work_buffers,
                    )
                    .is_err()
            );
            assert!(owner.chronological_order_journal_v1(py).is_ok());
            assert_eq!(
                before,
                (
                    owner.inner.next_bar(),
                    owner.inner.equity,
                    owner.event_cursor,
                    owner.chronology_semantic_cursor
                )
            );
            owner.inner.begin_bar_transaction(2).unwrap();
            assert!(owner.chronological_order_journal_v1(py).is_err());
            owner.inner.abort_bar_transaction().unwrap();
            assert!(owner.chronological_order_journal_v1(py).is_ok());
            owner.chronology_last_order_journal.as_mut().unwrap().bar = 0;
            assert!(owner.chronological_order_journal_v1(py).is_err());
            owner.chronology_last_order_journal.as_mut().unwrap().bar = 1;
            let mut code = [0; full::CODE_WIDTH];
            code[0] = 1;
            code[7] = EXACT_ID;
            assert!(
                owner
                    .inner
                    .step_with_buffers_retaining_commit(
                        2,
                        &code,
                        &[0.0; 3],
                        &[15],
                        1,
                        0,
                        false,
                        &mut owner.chronology_work_buffers,
                    )
                    .is_err()
            );
            assert!(owner.inner.runtime_status().uncertain_bar.is_some());
            assert!(owner.chronological_order_journal_v1(py).is_err());
            owner.reset();
            assert!(owner.chronological_order_journal_v1(py).is_err());
            assert!(
                owner
                    .inner
                    .chronological_order_journal()
                    .unwrap()
                    .is_empty()
            );
            let row = saved
                .bind(py)
                .get_item("records")
                .unwrap()
                .unwrap()
                .cast_into::<PyTuple>()
                .unwrap()
                .get_item(0)
                .unwrap()
                .cast_into::<PyTuple>()
                .unwrap();
            assert_eq!(row.get_item(7).unwrap().extract::<i64>().unwrap(), EXACT_ID);
            assert_eq!(
                row.get_item(21).unwrap().extract::<i64>().unwrap(),
                EXACT_ID + 2
            );
        });
    }

    #[test]
    fn order_journal_postcommit_exception_attaches_encodable_detached_output() {
        Python::initialize();
        Python::attach(|py| {
            let mut owner = committed_order_owner(true);
            let before = (
                owner.inner.next_bar(),
                owner.inner.equity,
                owner.event_cursor,
                owner.chronology_semantic_cursor,
            );
            let error = output_error(
                &mut owner,
                py,
                PyValueError::new_err("synthetic postcommit codec failure"),
            );
            let journal = error
                .value(py)
                .getattr("quantbt_chronology_order_journal")
                .unwrap()
                .cast_into::<PyDict>()
                .unwrap();
            assert_eq!(journal.len(), 4);
            assert_eq!(
                journal
                    .get_item("bar_index")
                    .unwrap()
                    .unwrap()
                    .extract::<i64>()
                    .unwrap(),
                1
            );
            assert_eq!(
                before,
                (
                    owner.inner.next_bar(),
                    owner.inner.equity,
                    owner.event_cursor,
                    owner.chronology_semantic_cursor
                )
            );
            assert!(owner.chronological_order_journal_v1(py).is_ok());
            let off = order_views_committed_owner()
                .chronological_order_journal_v1(py)
                .unwrap();
            assert!(off.bind(py).get_item("records").unwrap().unwrap().is_none());
            let capabilities = crate::capabilities(py).unwrap();
            assert!(
                capabilities
                    .get_item("native_event_chronological_order_journal_v1")
                    .unwrap()
                    .unwrap()
                    .extract::<bool>()
                    .unwrap()
            );
        });
    }

    fn order_views_fixture() -> OrderViewsSnapshot {
        OrderViewsSnapshot {
            bar: 1,
            active: full::ActiveOrderBuffer {
                order_id: vec![EXACT_ID],
                symbol: vec![0],
                side: vec![1],
                order_type: vec![1],
                qty: vec![1.0],
                price: vec![50.0],
                trigger: vec![0.0],
                tif: vec![0],
                flags: vec![0],
                parent_id: vec![-1],
                group_id: vec![EXACT_ID + 5],
                oco_id: vec![EXACT_ID + 9],
                activation: vec![0],
                waiting_parent: vec![0],
            },
            commands: Some(vec![
                ChronologicalCommandDispositionV1 {
                    local_row: 0,
                    source_command_index: EXACT_ID + 1,
                    action: 0,
                    order_id: EXACT_ID,
                    target_id: -1,
                    accepted: true,
                    reject_code: 0,
                    canceled_count: 0,
                    legacy_event_start: 0,
                    legacy_event_end: 1,
                },
                ChronologicalCommandDispositionV1 {
                    local_row: 1,
                    source_command_index: EXACT_ID + 2,
                    action: 1,
                    order_id: -1,
                    target_id: EXACT_ID + 100,
                    accepted: false,
                    reject_code: 3,
                    canceled_count: 0,
                    legacy_event_start: 1,
                    legacy_event_end: 2,
                },
            ]),
        }
    }

    fn order_views_pristine_owner() -> FullReactiveSessionCore {
        let market = full::FullMarketData::new(
            vec![10, 20, 30],
            vec![100.0; 3],
            vec![100.0; 3],
            vec![100.0; 3],
            vec![100.0; 3],
            vec![0.0; 3],
            vec![0.0; 3],
            vec![false; 3],
            1,
        )
        .unwrap();
        let mut inner = full::FullSession::new(
            std::sync::Arc::new(market),
            vec![1.0],
            vec![2.0],
            vec![0.0],
            1000.0,
            0.005,
            0.0,
            false,
        )
        .unwrap();
        inner
            .set_chronological_ohlc(
                ChronologicalOHLCV1::new(vec![0, 10, 20], ModeledPathV1::OHLC),
                vec![0.0],
            )
            .unwrap();
        FullReactiveSessionCore::wrap(inner)
    }

    fn order_views_committed_owner() -> FullReactiveSessionCore {
        committed_order_owner(false)
    }

    fn committed_order_owner(retain_journal: bool) -> FullReactiveSessionCore {
        let mut owner = order_views_pristine_owner();
        configure_order_views(&mut owner, true).unwrap();
        configure_order_journal(&mut owner, retain_journal).unwrap();
        let mut code = [0; full::CODE_WIDTH];
        code[2] = 1;
        code[3] = 1;
        code[6] = EXACT_ID;
        code[7..11].fill(-1);
        code[12] = EXACT_ID + 2;
        for bar in 0..2 {
            let codes: &[i64] = if bar == 0 { &[] } else { &code };
            let values: &[f64] = if bar == 0 { &[] } else { &[1.0, 50.0, 0.0] };
            let expiry: &[i64] = if bar == 0 { &[] } else { &[-1] };
            let (result, boundary_error) = owner
                .inner
                .step_with_buffers_retaining_commit(
                    bar,
                    codes,
                    values,
                    expiry,
                    bar,
                    0,
                    false,
                    &mut owner.chronology_work_buffers,
                )
                .unwrap();
            assert!(boundary_error.is_none());
            let count = result.event_count as u64;
            owner.chronology_last_base = Some(owner.project_completed_step(result, 0));
            std::mem::swap(
                &mut owner.chronology_buffers,
                &mut owner.chronology_work_buffers,
            );
            owner.chronology_last_records = owner.inner.chronological_records().to_vec();
            retain_order_views(&mut owner, bar);
            retain_order_journal(&mut owner, bar);
            let begin = owner.chronology_semantic_cursor;
            owner.chronology_semantic_cursor += count;
            owner.chronology_last_step = Some(SnapshotIdentity {
                bar,
                output_mask: 0,
                semantic_begin: begin,
                semantic_end: owner.chronology_semantic_cursor,
            });
        }
        owner
    }

    #[test]
    fn order_views_opt_out_has_no_output_capture_or_financial_work() {
        let mut owner = order_views_pristine_owner();
        let scans = owner.inner.engine_scan_counters();
        let equity = owner.inner.equity;
        assert!(!owner.chronology_order_views_enabled);
        retain_order_views(&mut owner, usize::MAX);
        assert!(owner.chronology_last_order_views.is_none());
        assert_eq!(owner.inner.next_bar(), 0);
        assert_eq!(owner.inner.engine_scan_counters(), scans);
        assert_eq!(owner.inner.equity, equity);
        assert!(owner.inner.chronological_command_dispositions().is_none());
        configure_order_views(&mut owner, false).unwrap();
        assert!(owner.chronology_order_views_enabled);
        assert!(owner.inner.chronological_command_dispositions().is_none());
        owner.reset();
        assert!(owner.chronology_order_views_enabled);
        assert!(owner.chronology_last_order_views.is_none());
    }

    #[test]
    fn order_views_tuple14_tuple10_exact_types_and_detached_ownership() {
        Python::initialize();
        Python::attach(|py| {
            let mut views = order_views_fixture();
            let payload = emit_order_views(py, &views, true, 2, 1).unwrap();
            let mapping = payload.bind(py);
            assert_eq!(mapping.len(), 5);
            assert_eq!(
                mapping
                    .get_item("schema")
                    .unwrap()
                    .unwrap()
                    .extract::<String>()
                    .unwrap(),
                ORDER_VIEWS_SCHEMA
            );
            assert_eq!(
                mapping
                    .get_item("bundle_fingerprint")
                    .unwrap()
                    .unwrap()
                    .extract::<String>()
                    .unwrap(),
                CHRONOLOGY_BUNDLE_FINGERPRINT
            );
            assert_eq!(
                mapping
                    .get_item("bar_index")
                    .unwrap()
                    .unwrap()
                    .extract::<i64>()
                    .unwrap(),
                1
            );
            let active = mapping
                .get_item("active_orders")
                .unwrap()
                .unwrap()
                .cast_into::<PyTuple>()
                .unwrap();
            let row = active.get_item(0).unwrap().cast_into::<PyTuple>().unwrap();
            assert_eq!(row.len(), 14);
            for i in [0, 1, 2, 3, 7, 8, 9, 10, 11, 12, 13] {
                assert!(row.get_item(i).unwrap().is_instance_of::<PyInt>());
            }
            for i in [4, 5, 6] {
                assert!(row.get_item(i).unwrap().is_instance_of::<PyFloat>());
            }
            assert_eq!(row.get_item(0).unwrap().extract::<i64>().unwrap(), EXACT_ID);
            assert_eq!(
                row.get_item(10).unwrap().extract::<i64>().unwrap(),
                EXACT_ID + 5
            );
            assert_eq!(
                row.get_item(11).unwrap().extract::<i64>().unwrap(),
                EXACT_ID + 9
            );
            let commands = mapping
                .get_item("command_dispositions")
                .unwrap()
                .unwrap()
                .cast_into::<PyTuple>()
                .unwrap();
            let command = commands
                .get_item(0)
                .unwrap()
                .cast_into::<PyTuple>()
                .unwrap();
            assert_eq!(command.len(), 10);
            assert!(command.get_item(5).unwrap().is_instance_of::<PyBool>());
            assert_eq!(
                command.get_item(1).unwrap().extract::<i64>().unwrap(),
                EXACT_ID + 1
            );
            views.active.price[0] = 75.0;
            views.commands.as_mut().unwrap()[0].source_command_index = 2;
            assert_eq!(row.get_item(5).unwrap().extract::<f64>().unwrap(), 50.0);
            assert_eq!(
                command.get_item(1).unwrap().extract::<i64>().unwrap(),
                EXACT_ID + 1
            );
            mapping.set_item("active_orders", py.None()).unwrap();
            let later = emit_order_views(py, &views, true, 2, 1).unwrap();
            assert!(
                !later
                    .bind(py)
                    .get_item("active_orders")
                    .unwrap()
                    .unwrap()
                    .is_none()
            );
            views.active.clear();
            views.commands = None;
            let absent = emit_order_views(py, &views, false, 2, 1).unwrap();
            assert!(
                absent
                    .bind(py)
                    .get_item("active_orders")
                    .unwrap()
                    .unwrap()
                    .is_none()
            );
            assert!(
                absent
                    .bind(py)
                    .get_item("command_dispositions")
                    .unwrap()
                    .unwrap()
                    .is_none()
            );
            views.commands = Some(Vec::new());
            let empty = emit_order_views(py, &views, true, 2, 1).unwrap();
            for key in ["active_orders", "command_dispositions"] {
                assert_eq!(
                    empty
                        .bind(py)
                        .get_item(key)
                        .unwrap()
                        .unwrap()
                        .cast::<PyTuple>()
                        .unwrap()
                        .len(),
                    0
                );
            }
        });
    }

    #[test]
    fn order_views_strict_validation_unknown_action_and_cell_budget() {
        Python::initialize();
        Python::attach(|py| {
            let invalidators: &[fn(&mut OrderViewsSnapshot)] = &[
                |v| v.active.order_id[0] = -1,
                |v| v.active.qty[0] = 0.0,
                |v| v.active.price[0] = 0.0,
                |v| v.active.trigger[0] = -1.0,
                |v| {
                    v.active.order_type[0] = 2;
                    v.active.trigger[0] = 0.0;
                },
                |v| v.active.price[0] = f64::NAN,
                |v| v.active.tif[0] = 4,
                |v| v.active.flags[0] = -1,
                |v| v.active.parent_id[0] = -2,
                |v| v.active.group_id[0] = -2,
                |v| v.active.oco_id[0] = -2,
                |v| v.active.activation[0] = 3,
                |v| v.active.waiting_parent[0] = 2,
                |v| v.active.qty.clear(),
                |v| v.commands.as_mut().unwrap()[0].source_command_index = -2,
                |v| v.commands.as_mut().unwrap()[0].action = 99,
                |v| v.commands.as_mut().unwrap()[0].order_id = -2,
                |v| v.commands.as_mut().unwrap()[0].target_id = -2,
                |v| v.commands.as_mut().unwrap()[0].reject_code = 3,
                |v| v.commands.as_mut().unwrap()[1].reject_code = 9,
                |v| v.commands.as_mut().unwrap()[0].legacy_event_end = 0,
            ];
            for invalidate in invalidators {
                let mut views = order_views_fixture();
                invalidate(&mut views);
                assert!(emit_order_views(py, &views, true, 2, 1).is_err());
            }
            let mut views = order_views_fixture();
            let command = &mut views.commands.as_mut().unwrap()[1];
            command.action = 99;
            command.reject_code = 6;
            assert!(emit_order_views(py, &views, true, 2, 1).is_ok());
            let mut commands = Vec::new();
            for index in 0..9091_i64 {
                let mut command = views.commands.as_ref().unwrap()[0].clone();
                command.local_row = index;
                command.legacy_event_start = index;
                command.legacy_event_end = index + 1;
                commands.push(command);
            }
            views.commands = Some(commands);
            assert!(emit_order_views(py, &views, false, 9091, 1).is_err());
        });
    }

    #[test]
    fn order_views_getter_is_read_only_and_preserves_saved_failed_step_views() {
        Python::initialize();
        Python::attach(|py| {
            let mut owner = order_views_committed_owner();
            let before = (
                owner.inner.next_bar(),
                owner.inner.equity,
                owner.event_cursor,
                owner.chronology_semantic_cursor,
            );
            let saved = owner.chronological_order_views_v1(py, true).unwrap();
            assert!(
                owner
                    .inner
                    .step_with_buffers_retaining_commit(
                        1,
                        &[],
                        &[],
                        &[],
                        0,
                        0,
                        false,
                        &mut owner.chronology_work_buffers
                    )
                    .is_err()
            );
            assert!(
                owner
                    .chronological_order_views_v1(py, false)
                    .unwrap()
                    .bind(py)
                    .get_item("active_orders")
                    .unwrap()
                    .unwrap()
                    .is_none()
            );
            assert_eq!(
                before,
                (
                    owner.inner.next_bar(),
                    owner.inner.equity,
                    owner.event_cursor,
                    owner.chronology_semantic_cursor
                )
            );
            owner.inner.begin_bar_transaction(2).unwrap();
            assert!(owner.chronological_order_views_v1(py, true).is_err());
            owner.inner.abort_bar_transaction().unwrap();
            assert!(owner.chronological_order_views_v1(py, true).is_ok());
            owner.chronology_last_order_views.as_mut().unwrap().bar = 0;
            assert!(owner.chronological_order_views_v1(py, true).is_err());
            owner.chronology_last_order_views.as_mut().unwrap().bar = 1;
            let mut code = [0; full::CODE_WIDTH];
            code[0] = 1;
            code[7] = EXACT_ID;
            assert!(
                owner
                    .inner
                    .step_with_buffers_retaining_commit(
                        2,
                        &code,
                        &[0.0; 3],
                        &[15],
                        1,
                        0,
                        false,
                        &mut owner.chronology_work_buffers
                    )
                    .is_err()
            );
            assert!(owner.inner.runtime_status().uncertain_bar.is_some());
            assert!(owner.chronological_order_views_v1(py, true).is_err());
            assert_eq!(
                owner
                    .chronology_last_order_views
                    .as_ref()
                    .unwrap()
                    .active
                    .order_id,
                vec![EXACT_ID]
            );
            owner.reset();
            assert!(owner.chronology_order_views_enabled);
            assert!(owner.chronological_order_views_v1(py, true).is_err());
            let row = saved
                .bind(py)
                .get_item("active_orders")
                .unwrap()
                .unwrap()
                .cast_into::<PyTuple>()
                .unwrap()
                .get_item(0)
                .unwrap()
                .cast_into::<PyTuple>()
                .unwrap();
            assert_eq!(row.get_item(0).unwrap().extract::<i64>().unwrap(), EXACT_ID);
            assert_eq!(row.get_item(5).unwrap().extract::<f64>().unwrap(), 50.0);
        });
    }

    #[test]
    fn order_views_postcommit_exception_attaches_actual_output_without_execution() {
        Python::initialize();
        Python::attach(|py| {
            let mut owner = order_views_committed_owner();
            let before = (
                owner.inner.next_bar(),
                owner.inner.equity,
                owner.event_cursor,
                owner.chronology_semantic_cursor,
            );
            let error = output_error(
                &mut owner,
                py,
                PyValueError::new_err("synthetic postcommit codec failure"),
            );
            let views = error
                .value(py)
                .getattr("quantbt_chronology_order_views")
                .unwrap()
                .cast_into::<PyDict>()
                .unwrap();
            assert_eq!(
                views
                    .get_item("bar_index")
                    .unwrap()
                    .unwrap()
                    .extract::<i64>()
                    .unwrap(),
                1
            );
            assert_eq!(views.len(), 5);
            assert!(
                error
                    .value(py)
                    .getattr("quantbt_session_diagnostics")
                    .is_ok()
            );
            assert_eq!(
                before,
                (
                    owner.inner.next_bar(),
                    owner.inner.equity,
                    owner.event_cursor,
                    owner.chronology_semantic_cursor
                )
            );
            assert!(owner.chronological_order_views_v1(py, true).is_ok());
        });
    }

    fn fixture() -> (
        FullStepResultCore,
        full::StepBuffers,
        Vec<ChronologyRecordV1>,
        SnapshotIdentity,
    ) {
        let base = FullStepResultCore::from_result(
            full::FullStepResult {
                equity: 100.0,
                positions: vec![1.0],
                fee: 0.1,
                turnover: 100.0,
                funding: 0.25,
                initial_margin: 10.0,
                maintenance_margin: 5.0,
                liquidated: false,
                liquidation_bar: -1,
                liquidation_reason: 0,
                fills: Vec::new(),
                events: Vec::new(),
                active_orders: Vec::new(),
                rejected_count: 0,
                canceled_count: 0,
                canceled_event_count: 0,
                fill_count: 1,
                event_count: 1,
                replace_count: 0,
            },
            full::OUTPUT_POSITIONS,
            0.1,
            100.0,
            0.25,
            0,
            0,
            0,
            0,
            0,
            0,
            1,
        );
        let mut buffers = full::StepBuffers::default();
        buffers.fills.push(EXACT_ID, 0, 1, 1.0, 100.0, 0.1, 2, 0, 3);
        buffers.events.push(4, 1, EXACT_ID, -1, 0, 0);
        let open = ChronologyPointV1 {
            phase: ChronologyPhaseV1::Open,
            segment: -1,
            fraction: 0.0,
            opening_ns: OPENING,
            closing_ns: CLOSING,
        };
        let close = ChronologyPointV1 {
            phase: ChronologyPhaseV1::Close,
            segment: 2,
            fraction: 1.0,
            ..open
        };
        let records = vec![
            ChronologyRecordV1::Trigger {
                point: open,
                event_offset: 0,
                fill_offset: 0,
                order_id: EXACT_ID,
            },
            ChronologyRecordV1::PhaseSpan {
                point: open,
                event_start: 0,
                event_end: 1,
                fill_start: 0,
                fill_end: 1,
            },
            ChronologyRecordV1::Funding {
                point: close,
                event_offset: 1,
                fill_offset: 1,
                amount: 0.25,
                positions: vec![1.0],
                prices: vec![100.0],
            },
            ChronologyRecordV1::PhaseSpan {
                point: close,
                event_start: 1,
                event_end: 1,
                fill_start: 1,
                fill_end: 1,
            },
        ];
        let identity = SnapshotIdentity {
            bar: 1,
            output_mask: full::OUTPUT_POSITIONS | full::OUTPUT_FILLS | full::OUTPUT_EVENTS,
            semantic_begin: EXACT_ID as u64,
            semantic_end: EXACT_ID as u64 + 3,
        };
        (base, buffers, records, identity)
    }

    #[test]
    fn configuration_identity_and_path_are_exact() {
        assert_eq!(
            configuration_path("OHLC", CHRONOLOGY_BUNDLE_FINGERPRINT).unwrap(),
            ModeledPathV1::OHLC
        );
        assert_eq!(
            configuration_path("OLHC", CHRONOLOGY_BUNDLE_FINGERPRINT).unwrap(),
            ModeledPathV1::OLHC
        );
        for path in ["", "ohlc", "OHLC ", "HLOC"] {
            assert!(configuration_path(path, CHRONOLOGY_BUNDLE_FINGERPRINT).is_err());
        }
        for fingerprint in [
            String::new(),
            format!("{CHRONOLOGY_BUNDLE_FINGERPRINT} "),
            "invalid".to_owned(),
        ] {
            assert!(configuration_path("OHLC", &fingerprint).is_err());
        }
    }

    #[test]
    fn tuple_shapes_and_integer_identity_remain_exact() {
        Python::initialize();
        Python::attach(|py| {
            let (base, buffers, records, identity) = fixture();
            let payload = emit(
                py,
                &base,
                &buffers,
                &records,
                identity,
                ModeledPathV1::OHLC,
                OPENING,
                CLOSING,
                1,
            )
            .unwrap();
            let payload = payload.bind(py);
            assert_eq!(payload.len(), 2);
            let mapping = payload.get_item("chronology").unwrap().unwrap();
            let mapping = mapping.cast::<PyDict>().unwrap();
            assert_eq!(mapping.len(), 13);
            let fills = mapping
                .get_item("fills")
                .unwrap()
                .unwrap()
                .cast_into::<PyTuple>()
                .unwrap();
            let fill = fills.get_item(0).unwrap().cast_into::<PyTuple>().unwrap();
            assert_eq!(fill.len(), 9);
            assert_eq!(
                fill.get_item(0).unwrap().extract::<i64>().unwrap(),
                EXACT_ID
            );
            assert_eq!(fill.get_item(6).unwrap().extract::<i64>().unwrap(), 2);
            assert_eq!(fill.get_item(8).unwrap().extract::<i64>().unwrap(), 3);
            let events = mapping
                .get_item("events")
                .unwrap()
                .unwrap()
                .cast_into::<PyTuple>()
                .unwrap();
            let event = events.get_item(0).unwrap().cast_into::<PyTuple>().unwrap();
            assert_eq!(event.len(), 6);
            assert_eq!(event.get_item(3).unwrap().extract::<i64>().unwrap(), -1);
            let rows = mapping
                .get_item("records")
                .unwrap()
                .unwrap()
                .cast_into::<PyTuple>()
                .unwrap();
            for (row, width) in rows.iter().zip([9, 10, 11, 10]) {
                let row = row.cast::<PyTuple>().unwrap();
                assert_eq!(row.len(), width);
                assert_eq!(row.get_item(4).unwrap().extract::<i64>().unwrap(), OPENING);
                assert_eq!(row.get_item(5).unwrap().extract::<i64>().unwrap(), CLOSING);
            }
            assert_eq!(
                mapping
                    .get_item("semantic_event_begin")
                    .unwrap()
                    .unwrap()
                    .extract::<u64>()
                    .unwrap(),
                EXACT_ID as u64
            );
            assert_eq!(
                mapping
                    .get_item("semantic_event_count")
                    .unwrap()
                    .unwrap()
                    .extract::<i64>()
                    .unwrap(),
                3
            );
            assert_eq!(base.event_count, 1);
        });
    }

    #[test]
    fn snapshots_are_detached_from_source_reset_and_caller_mutation() {
        Python::initialize();
        Python::attach(|py| {
            let (mut base, mut buffers, mut records, identity) = fixture();
            let first = emit(
                py,
                &base,
                &buffers,
                &records,
                identity,
                ModeledPathV1::OLHC,
                OPENING,
                CLOSING,
                1,
            )
            .unwrap();
            let second = emit(
                py,
                &base,
                &buffers,
                &records,
                identity,
                ModeledPathV1::OLHC,
                OPENING,
                CLOSING,
                1,
            )
            .unwrap();
            let frozen = first.bind(py).get_item("base").unwrap().unwrap();
            assert!(frozen.setattr("equity", 999.0).is_err());
            let mapping = first
                .bind(py)
                .get_item("chronology")
                .unwrap()
                .unwrap()
                .cast_into::<PyDict>()
                .unwrap();
            let saved_fills = mapping.get_item("fills").unwrap().unwrap();
            mapping.set_item("records", py.None()).unwrap();
            base.positions.as_mut().unwrap().fill(0.0);
            buffers.clear();
            records.clear();
            assert_eq!(
                frozen
                    .getattr("positions")
                    .unwrap()
                    .extract::<Vec<f64>>()
                    .unwrap(),
                vec![1.0]
            );
            let fill = saved_fills
                .cast::<PyTuple>()
                .unwrap()
                .get_item(0)
                .unwrap()
                .cast_into::<PyTuple>()
                .unwrap();
            assert_eq!(
                fill.get_item(0).unwrap().extract::<i64>().unwrap(),
                EXACT_ID
            );
            let later = second
                .bind(py)
                .get_item("chronology")
                .unwrap()
                .unwrap()
                .cast_into::<PyDict>()
                .unwrap();
            assert_eq!(
                later
                    .get_item("records")
                    .unwrap()
                    .unwrap()
                    .cast::<PyTuple>()
                    .unwrap()
                    .len(),
                4
            );
            assert_eq!(
                later
                    .get_item("semantic_event_end")
                    .unwrap()
                    .unwrap()
                    .extract::<u64>()
                    .unwrap(),
                identity.semantic_end
            );
        });
    }

    #[test]
    fn invalid_offsets_nonfinite_values_and_unbounded_output_reject() {
        let (mut base, buffers, mut records, identity) = fixture();
        assert!(validate(&base, &buffers, &records, identity, OPENING, CLOSING, 1).is_ok());
        if let ChronologyRecordV1::Trigger { event_offset, .. } = &mut records[0] {
            *event_offset = 2;
        }
        assert!(validate(&base, &buffers, &records, identity, OPENING, CLOSING, 1).is_err());
        records.clear();
        assert!(validate(&base, &buffers, &records, identity, OPENING, CLOSING, 1).is_err());
        base.equity = f64::NAN;
        assert!(validate(&base, &buffers, &records, identity, OPENING, CLOSING, 1).is_err());
        let mut budget = TupleBudget::default();
        budget.add(MAX_TUPLE_CELLS).unwrap();
        assert!(budget.add(1).is_err());
    }

    #[test]
    fn monetary_status_and_fill_lineage_are_not_inferred_from_rows() {
        let (mut base, mut buffers, records, identity) = fixture();
        base.funding = 1.0;
        assert!(validate(&base, &buffers, &records, identity, OPENING, CLOSING, 1).is_err());
        base.funding = 0.25;
        buffers.events.order_id[0] += 1;
        assert!(validate(&base, &buffers, &records, identity, OPENING, CLOSING, 1).is_err());
        buffers.events.order_id[0] -= 1;
        base.liquidated = true;
        base.liquidation_bar = identity.bar as i64;
        base.liquidation_reason = 2;
        assert!(validate(&base, &buffers, &records, identity, OPENING, CLOSING, 1).is_err());
    }

    #[test]
    fn liquidation_tuple_keeps_negative_pre_projection_equity() {
        Python::initialize();
        Python::attach(|py| {
            let witness = ChronologyRecordV1::Liquidation(ChronologicalLiquidationV1 {
                point: ChronologyPointV1 {
                    phase: ChronologyPhaseV1::Open,
                    segment: -1,
                    fraction: 0.0,
                    opening_ns: OPENING,
                    closing_ns: CLOSING,
                },
                event_offset: 0,
                fill_offset: 0,
                equity: -2.0,
                maintenance_margin: 0.5,
                reason: 2,
                positions: vec![1.0],
                prices: vec![100.0],
            });
            let row = encode_record(py, &witness).unwrap();
            assert_eq!(row.len(), 13);
            assert_eq!(row.get_item(8).unwrap().extract::<f64>().unwrap(), -2.0);
            assert_eq!(row.get_item(4).unwrap().extract::<i64>().unwrap(), OPENING);
        });
    }

    #[test]
    fn descriptor_is_separate_and_claims_only_typed_step_transport() {
        Python::initialize();
        Python::attach(|py| {
            let descriptor = event_chronology_descriptor_v1(py).unwrap();
            assert_eq!(descriptor.len(), 7);
            assert_eq!(
                descriptor
                    .get_item("contract_id")
                    .unwrap()
                    .unwrap()
                    .extract::<String>()
                    .unwrap(),
                CONTRACT_ID
            );
            assert_eq!(
                descriptor
                    .get_item("contract_code")
                    .unwrap()
                    .unwrap()
                    .extract::<i64>()
                    .unwrap(),
                CONTRACT_CODE
            );
            assert_eq!(
                descriptor
                    .get_item("snapshot_schema")
                    .unwrap()
                    .unwrap()
                    .extract::<String>()
                    .unwrap(),
                SNAPSHOT_SCHEMA
            );
            assert_eq!(
                descriptor
                    .get_item("bundle_fingerprint")
                    .unwrap()
                    .unwrap()
                    .extract::<String>()
                    .unwrap(),
                CHRONOLOGY_BUNDLE_FINGERPRINT
            );
            let routes = descriptor
                .get_item("routes")
                .unwrap()
                .unwrap()
                .cast_into::<PyTuple>()
                .unwrap();
            assert_eq!(routes.len(), 1);
            assert_eq!(
                routes.get_item(0).unwrap().extract::<String>().unwrap(),
                "full_session_typed_step"
            );
            assert!(
                descriptor
                    .get_item("legacy_registry_unchanged")
                    .unwrap()
                    .unwrap()
                    .extract::<bool>()
                    .unwrap()
            );
        });
    }
}
