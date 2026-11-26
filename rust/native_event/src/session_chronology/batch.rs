//! Bounded native stepping; output capture is not a second account authority.
use super::capture::OwnedChronologyStep;
use super::*;

const SCHEMA: &str = "quantbt.native_event.chronology_batch.v1";
pub(super) const MAX_STEPS: usize = 16;
pub(super) const MAX_ROWS: usize = 4096;

#[derive(serde::Serialize, serde::Deserialize, Clone)]
pub(crate) struct NativeChronologyBatch {
    first: usize,
    requested_end: usize,
    next: usize,
    cells: usize,
    complete: bool,
    steps: Vec<OwnedChronologyStep>,
}

pub(super) struct OwnedChunk {
    first: usize,
    ptr: Vec<usize>,
    codes: Vec<i64>,
    values: Vec<f64>,
    expiry: Vec<i64>,
    cancel_scopes: Option<CancelCreatorScopeV1>,
}

#[allow(clippy::too_many_arguments)]
pub(super) fn validate_input(
    owner: &FullReactiveSessionCore,
    first: usize,
    ptr: &[i64],
    codes: &[i64],
    code_shape: &[usize],
    values: &[f64],
    value_shape: &[usize],
    expiry: &[i64],
) -> Result<OwnedChunk, String> {
    let status = owner.inner.runtime_status();
    if owner.inner.owned_execution_view_v1().is_some()
        || owner.inner.chronological_profile().is_none()
        || owner.inner.event_contract_code != CONTRACT_CODE
        || owner.inner.output_mask != 7
        || !owner.chronology_order_views_enabled
        || owner.inner.chronological_command_dispositions().is_none()
        || owner.inner.chronological_order_journal().is_none()
        || !status.ready
        || status.uncertain_bar.is_some()
        || status.tentative_bar.is_some()
        || owner.inner.active_bar_transaction().is_some()
    {
        return Err(
            "chronology batch requires committed V4, mask7, exact order views and journal"
                .to_owned(),
        );
    }
    let steps = ptr
        .len()
        .checked_sub(1)
        .filter(|count| (1..=MAX_STEPS).contains(count))
        .ok_or("chronology batch requires 1..16 consecutive bars")?;
    let end = first
        .checked_add(steps)
        .filter(|end| *end <= owner.inner.n_bars())
        .ok_or("chronology batch extends beyond the prepared market")?;
    if first != status.next_bar || i64::try_from(end).is_err() {
        return Err("chronology batch must start at the exact next bar".to_owned());
    }
    let rows = expiry.len();
    if rows > MAX_ROWS
        || code_shape != [rows, full::CODE_WIDTH]
        || value_shape != [rows, full::VALUE_WIDTH]
        || rows.checked_mul(full::CODE_WIDTH) != Some(codes.len())
        || rows.checked_mul(full::VALUE_WIDTH) != Some(values.len())
        || values.iter().any(|value| !value.is_finite())
    {
        return Err("invalid chronology batch shapes, row budget or finite values".to_owned());
    }
    let ptr = ptr
        .iter()
        .map(|value| {
            usize::try_from(*value)
                .map_err(|_| "chronology batch pointers must be nonnegative".to_owned())
        })
        .collect::<Result<Vec<_>, _>>()?;
    if ptr.first() != Some(&0)
        || ptr.last() != Some(&rows)
        || ptr.windows(2).any(|pair| pair[0] > pair[1])
        || (first == 0 && ptr[1] != 0)
    {
        return Err("chronology batch requires local complete CSR pointers and no opening-observation commands".to_owned());
    }
    // Own every input before releasing the GIL; NumPy aliases cannot mutate the request.
    Ok(OwnedChunk {
        first,
        ptr,
        codes: codes.to_vec(),
        values: values.to_vec(),
        expiry: expiry.to_vec(),
        cancel_scopes: None,
    })
}

pub(super) fn run_owned(
    owner: &mut FullReactiveSessionCore,
    input: &OwnedChunk,
) -> Result<Option<String>, String> {
    run_with_limit(owner, input, MAX_TUPLE_CELLS)
}

pub(super) fn run_with_limit(
    owner: &mut FullReactiveSessionCore,
    input: &OwnedChunk,
    limit: usize,
) -> Result<Option<String>, String> {
    let limit = limit.min(MAX_TUPLE_CELLS);
    let mut batch = NativeChronologyBatch {
        first: input.first,
        requested_end: input.first + input.ptr.len() - 1,
        next: input.first,
        cells: 6,
        complete: false,
        steps: Vec::with_capacity(input.ptr.len() - 1),
    };
    for offset in 0..input.ptr.len() - 1 {
        let bar = input.first + offset;
        let (first, end) = (input.ptr[offset], input.ptr[offset + 1]);
        let result = complete_native_step_with_cancel_scopes(
            owner,
            bar,
            &input.codes[first * full::CODE_WIDTH..end * full::CODE_WIDTH],
            &input.values[first * full::VALUE_WIDTH..end * full::VALUE_WIDTH],
            &input.expiry[first..end],
            end - first,
            input.cancel_scopes.as_ref(),
        );
        let boundary = match result {
            Ok(boundary) => boundary,
            Err(error) => {
                if !batch.steps.is_empty() {
                    owner.chronology_last_batch = Some(batch);
                }
                return Err(error);
            }
        };
        let captured = match OwnedChronologyStep::capture(owner) {
            Ok(step) => step,
            Err(error) => {
                owner.inner.mark_output_incomplete(error.clone());
                owner.chronology_last_batch = Some(batch);
                return Err(error);
            }
        };
        let cells = captured
            .cells()
            .and_then(|cells| batch.cells.checked_add(cells));
        batch.next = bar + 1;
        batch.steps.push(captured);
        let Some(cells) = cells else {
            let error = "chronology batch tuple-cell arithmetic overflow".to_owned();
            owner.inner.mark_output_incomplete(error.clone());
            owner.chronology_last_batch = Some(batch);
            return Err(error);
        };
        batch.cells = cells;
        if cells > limit {
            let error = "chronology batch exceeds its combined tuple-cell ceiling".to_owned();
            owner.inner.mark_output_incomplete(error.clone());
            owner.chronology_last_batch = Some(batch);
            return Err(error);
        }
        if boundary.is_some() {
            owner.chronology_last_batch = Some(batch);
            return Ok(boundary);
        }
    }
    batch.complete = batch.next == batch.requested_end;
    owner.chronology_last_batch = Some(batch);
    Ok(None)
}

impl NativeChronologyBatch {
    pub(super) fn emit(&self, py: Python<'_>) -> PyResult<Py<PyDict>> {
        let payload = PyDict::new(py);
        payload.set_item("schema", SCHEMA)?;
        payload.set_item("bundle_fingerprint", CHRONOLOGY_BUNDLE_FINGERPRINT)?;
        payload.set_item("first_bar", self.first)?;
        payload.set_item("next_bar", self.next)?;
        payload.set_item("tuple_cells", self.cells)?;
        let rows = self
            .steps
            .iter()
            .map(|row| row.emit(py))
            .collect::<PyResult<Vec<_>>>()?;
        payload.set_item("steps", PyTuple::new(py, rows)?)?;
        Ok(payload.unbind())
    }
}

fn attach_batch(owner: &FullReactiveSessionCore, py: Python<'_>, error: PyErr) -> PyErr {
    if let Some(batch) = &owner.chronology_last_batch {
        if let Ok(payload) = batch.emit(py) {
            let _ = error
                .value(py)
                .setattr("quantbt_chronology_batch_snapshot", payload);
        }
    }
    attach_order_outputs(owner, py, error)
}

#[allow(clippy::too_many_arguments)]
pub(crate) fn advance(
    owner: &mut FullReactiveSessionCore,
    py: Python<'_>,
    first: usize,
    ptr: PyReadonlyArray1<'_, i64>,
    codes: PyReadonlyArray2<'_, i64>,
    values: PyReadonlyArray2<'_, f64>,
    expiry: PyReadonlyArray1<'_, i64>,
) -> PyResult<Py<PyDict>> {
    advance_with_cancel_scopes(owner, py, first, ptr, codes, values, expiry, None)
}

#[allow(clippy::too_many_arguments)]
pub(crate) fn advance_with_cancel_scopes(
    owner: &mut FullReactiveSessionCore,
    py: Python<'_>,
    first: usize,
    ptr: PyReadonlyArray1<'_, i64>,
    codes: PyReadonlyArray2<'_, i64>,
    values: PyReadonlyArray2<'_, f64>,
    expiry: PyReadonlyArray1<'_, i64>,
    scopes: Option<CancelCreatorScopeV1>,
) -> PyResult<Py<PyDict>> {
    let mut input = validate_input(
        owner,
        first,
        ptr.as_slice()?,
        codes.as_slice()?,
        codes.shape(),
        values.as_slice()?,
        values.shape(),
        expiry.as_slice()?,
    )
    .map_err(PyValueError::new_err)?;
    if let Some(scopes) = &scopes {
        crate::cancel_creator_scope::validate_rows(scopes, &input.codes)?;
    }
    input.cancel_scopes = scopes;
    let result = py.detach(|| run_owned(owner, &input));
    match result {
        Ok(None) => batch_snapshot(owner, py),
        Ok(Some(message)) | Err(message) => {
            let error = session_runtime::step_error(py, &owner.inner, message);
            Err(attach_batch(owner, py, error))
        }
    }
}

pub(crate) fn batch_snapshot(
    owner: &mut FullReactiveSessionCore,
    py: Python<'_>,
) -> PyResult<Py<PyDict>> {
    let batch = owner
        .chronology_last_batch
        .as_ref()
        .ok_or_else(|| PyValueError::new_err("no committed chronology batch"))?;
    let status = owner.inner.runtime_status();
    if !batch.complete
        || status.next_bar != batch.next
        || batch.next.checked_sub(1) != status.committed_bar
        || status.uncertain_bar.is_some()
        || status.tentative_bar.is_some()
        || owner.inner.active_bar_transaction().is_some()
        || owner.inner.event_contract_code != CONTRACT_CODE
        || owner.inner.chronological_profile().is_none()
    {
        return Err(PyValueError::new_err(
            "chronology batch getter requires its exact complete committed frontier",
        ));
    }
    let result = batch.emit(py);
    result.map_err(|error| {
        owner
            .inner
            .mark_output_incomplete(format!("chronology batch output incomplete: {error}"));
        attach_batch(owner, py, error)
    })
}
