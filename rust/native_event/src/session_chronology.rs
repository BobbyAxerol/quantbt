//! Bounded, detached transport for the existing chronological session owner.

use crate::{FullReactiveSessionCore, FullStepResultCore, full, session_runtime};
use numpy::{PyReadonlyArray1, PyReadonlyArray2, PyUntypedArrayMethods};
use pyo3::IntoPyObjectExt;
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use pyo3::types::{PyDict, PyTuple};
use quantbt_domain::generated_chronology_contracts::{
    CHRONOLOGY_BUNDLE_FINGERPRINT, CONTRACT_CODE, CONTRACT_ID,
};
use quantbt_engine::session::chronology::{
    ChronologicalOHLCV1, ChronologyPhaseV1, ChronologyPointV1, ChronologyRecordV1, ModeledPathV1,
};

const SNAPSHOT_SCHEMA: &str = "quantbt.native_event.chronology_step.v1";
const MAX_TUPLE_CELLS: usize = 100_000;

#[derive(Clone, Copy)]
pub(crate) struct SnapshotIdentity {
    bar: usize,
    output_mask: u8,
    semantic_begin: u64,
    semantic_end: u64,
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

fn configuration_path(path: &str, fingerprint: &str) -> PyResult<ModeledPathV1> {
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
        .map_err(PyValueError::new_err)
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
    if owner.inner.chronological_profile().is_none()
        || owner.inner.event_contract_code != CONTRACT_CODE
    {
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
    let mask = owner.inner.output_mask;
    if mask & full::OUTPUT_ACTIVE_ORDERS != 0 {
        return Err(PyValueError::new_err(
            "chronology typed-step transport does not support legacy float active-order rows; request output mask 0..7 explicitly",
        ));
    }
    // Never request legacy float rows or active-order projections on this route.
    let (result, boundary_error) = owner
        .inner
        .step_with_buffers_retaining_commit(
            bar,
            codes.as_slice()?,
            values.as_slice()?,
            expiry.as_slice()?,
            code_shape[0],
            mask & (full::OUTPUT_POSITIONS | full::OUTPUT_FILLS | full::OUTPUT_EVENTS),
            false,
            &mut owner.chronology_work_buffers,
        )
        .map_err(|message| session_runtime::step_error(py, &owner.inner, message))?;

    // Financial execution has committed. Save every owner-side result before any codec work.
    owner.chronology_last_base =
        Some(owner.project_completed_step(result, mask & full::OUTPUT_POSITIONS));
    std::mem::swap(
        &mut owner.chronology_buffers,
        &mut owner.chronology_work_buffers,
    );
    owner.chronology_last_records = owner.inner.chronological_records().to_vec();
    let begin = owner.chronology_semantic_cursor;
    owner.chronology_last_step = Some(SnapshotIdentity {
        bar,
        output_mask: mask,
        semantic_begin: begin,
        semantic_end: begin,
    });
    let count = semantic_count(
        owner
            .chronology_last_base
            .as_ref()
            .expect("saved committed base")
            .event_count,
        &owner.chronology_last_records,
    )
    .map_err(|error| output_error(owner, py, error))?;
    let end = begin.checked_add(count as u64).ok_or_else(|| {
        output_error(
            owner,
            py,
            PyValueError::new_err("chronology semantic cursor overflow"),
        )
    })?;
    owner.chronology_semantic_cursor = end;
    owner
        .chronology_last_step
        .as_mut()
        .expect("saved committed identity")
        .semantic_end = end;
    let payload = snapshot(owner, py)?;
    if let Some(message) = boundary_error {
        let error = session_runtime::step_error(py, &owner.inner, message);
        let _ = error
            .value(py)
            .setattr("quantbt_chronology_snapshot", payload);
        return Err(error);
    }
    Ok(payload)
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
    error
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
            || owner.inner.event_contract_code != CONTRACT_CODE
        {
            return Err(PyValueError::new_err(
                "chronology snapshot is not at its committed owner boundary",
            ));
        }
        emit(
            py,
            base,
            &owner.chronology_buffers,
            &owner.chronology_last_records,
            identity,
            profile.path(),
            opening,
            closing,
            owner.inner.market.n_symbols,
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

fn validate_buffers(
    buffers: &full::StepBuffers,
    base: &FullStepResultCore,
    mask: u8,
    symbols: usize,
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
        !(0..=7).contains(&events.kind[i])
            || !(0..=3).contains(&events.status[i])
            || events.order_id[i] < -1
            || events.target_id[i] < -1
            || events.symbol[i] < -1
            || events.symbol[i] >= symbols as i64
            || !(0..=8).contains(&events.reject_code[i])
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
    validate_buffers(buffers, base, identity.output_mask, symbols)?;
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
    if funding.unwrap_or(0.0) != base.funding
        || liquidation.is_some() != current_liquidation
        || liquidation.is_some_and(|reason| reason != base.liquidation_reason)
        || (base.liquidated
            && (base.equity != 0.0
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

fn encode_record<'py>(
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
    let count = validate(base, buffers, records, identity, opening, closing, symbols)?;
    let chronology = PyDict::new(py);
    chronology.set_item("schema", SNAPSHOT_SCHEMA)?;
    chronology.set_item("bundle_fingerprint", CHRONOLOGY_BUNDLE_FINGERPRINT)?;
    chronology.set_item("contract_id", CONTRACT_ID)?;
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
    use quantbt_engine::session::chronology::ChronologicalLiquidationV1;

    const EXACT_ID: i64 = (1_i64 << 53) + 1;
    const OPENING: i64 = EXACT_ID + 100;
    const CLOSING: i64 = OPENING + 10;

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
