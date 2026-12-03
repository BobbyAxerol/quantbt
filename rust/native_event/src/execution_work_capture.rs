//! Caller-owned transport for invocation probes, with a parent receive frontier.

use std::panic::{self, AssertUnwindSafe};
use std::sync::atomic::{AtomicU64, Ordering};
use std::sync::{Arc, Mutex, MutexGuard};

use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use pyo3::types::{PyDict, PyList, PyModule};
use quantbt_domain::execution_work::{
    EXECUTION_WORK_SCHEMA_V1, ExecutionWorkProbeV1, ExecutionWorkRouteV1, ExecutionWorkSnapshotV1,
    ExecutionWorkStatusV1,
};

const MAX_CAPTURE_ROWS: usize = 65_536;
const CAPTURE_SCHEMA_V1: &str = "quantbt.execution.actual_work_capture.v1";
static NEXT_CALL_ID: AtomicU64 = AtomicU64::new(1);

#[derive(Clone, Debug, Eq, PartialEq)]
pub(crate) struct WorkIdentity {
    pub input_ordinal: usize,
    pub request_fingerprint: String,
    pub route: Option<ExecutionWorkRouteV1>,
    pub runtime_id: Option<u64>,
    pub runtime_generation: Option<u64>,
    pub candidate_id: Option<u64>,
    pub fold_id: Option<u32>,
    pub scenario_id: Option<u32>,
}

impl WorkIdentity {
    pub(crate) fn direct(fp: String, route: ExecutionWorkRouteV1) -> Self {
        Self {
            input_ordinal: 0,
            request_fingerprint: fp,
            route: Some(route),
            runtime_id: None,
            runtime_generation: None,
            candidate_id: None,
            fold_id: None,
            scenario_id: None,
        }
    }
}

fn canonical_hash(value: &str) -> Result<[u8; 32], String> {
    if value.len() != 64 {
        return Err("work fingerprint must be 64 lowercase hexadecimal characters".into());
    }
    let nibble = |byte| match byte {
        b'0'..=b'9' => Some(byte - b'0'),
        b'a'..=b'f' => Some(byte - b'a' + 10),
        _ => None,
    };
    let mut hash = [0; 32];
    for (dest, pair) in hash.iter_mut().zip(value.as_bytes().as_chunks::<2>().0) {
        let high = nibble(pair[0]);
        let low = nibble(pair[1]);
        match (high, low) {
            (Some(high), Some(low)) => *dest = (high << 4) | low,
            _ => return Err("work fingerprint must be canonical lowercase hexadecimal".into()),
        }
    }
    Ok(hash)
}

fn allocate_call_id(source: &AtomicU64) -> Result<u64, String> {
    source
        .try_update(Ordering::Relaxed, Ordering::Relaxed, |id| {
            if id == 0 { None } else { id.checked_add(1) }
        })
        .map_err(|_| "execution work call identifier exhausted".to_owned())
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
enum CapturePhase {
    Ready,
    Active,
    Frozen,
}

struct Publication {
    probe: Option<ExecutionWorkSnapshotV1>,
    outcome: &'static str,
    queued_canceled: bool,
    unavailable_reason: Option<&'static str>,
}

struct CaptureSlot {
    identity: WorkIdentity,
    expected_hash: [u8; 32],
    publication: Option<Publication>,
    received: bool,
    output_ordinal: Option<usize>,
    invalid_reason: Option<&'static str>,
}

struct CaptureState {
    phase: CapturePhase,
    call_id: Option<u64>,
    slots: Vec<CaptureSlot>,
    output_owners: Vec<Option<usize>>,
    invalid_reason: Option<&'static str>,
    frozen: Option<NativeActualWorkBatchCore>,
}

impl CaptureState {
    fn invalidate(&mut self, reason: &'static str) {
        if self.phase != CapturePhase::Frozen && self.invalid_reason.is_none() {
            self.invalid_reason = Some(reason);
        }
    }
}

fn lock_state(shared: &Mutex<CaptureState>) -> MutexGuard<'_, CaptureState> {
    match shared.lock() {
        Ok(state) => state,
        Err(poisoned) => {
            let mut state = poisoned.into_inner();
            state.invalidate("LOCK_POISONED");
            state
        }
    }
}

#[pyclass(module = "_quantbt_native")]
pub(crate) struct NativeActualWorkCaptureCore {
    max_rows: usize,
    shared: Arc<Mutex<CaptureState>>,
}

#[pymethods]
impl NativeActualWorkCaptureCore {
    #[new]
    #[pyo3(signature = (max_rows=1))]
    pub(crate) fn new(max_rows: usize) -> PyResult<Self> {
        if !(1..=MAX_CAPTURE_ROWS).contains(&max_rows) {
            return Err(PyValueError::new_err("max_rows must be in 1..=65536"));
        }
        Ok(Self {
            max_rows,
            shared: Arc::new(Mutex::new(CaptureState {
                phase: CapturePhase::Ready,
                call_id: None,
                slots: Vec::new(),
                output_owners: Vec::new(),
                invalid_reason: None,
                frozen: None,
            })),
        })
    }

    #[getter]
    fn max_rows(&self) -> usize {
        self.max_rows
    }

    pub(crate) fn snapshot(&self) -> PyResult<NativeActualWorkBatchCore> {
        let state = lock_state(&self.shared);
        state.frozen.clone().ok_or_else(|| {
            PyValueError::new_err("execution work snapshot requires a terminated call")
        })
    }
}

impl NativeActualWorkCaptureCore {
    pub(crate) fn begin(&self, mut roster: Vec<WorkIdentity>) -> Result<CaptureCall, String> {
        let mut state = lock_state(&self.shared);
        if state.phase != CapturePhase::Ready || state.invalid_reason.is_some() {
            return Err("execution work capture requires a fresh capsule".into());
        }
        if roster.is_empty() || roster.len() > self.max_rows {
            return Err("execution work roster must be nonempty and within max_rows".into());
        }
        roster.sort_by_key(|identity| identity.input_ordinal);
        let mut slots = Vec::with_capacity(roster.len());
        for (ordinal, identity) in roster.into_iter().enumerate() {
            if identity.input_ordinal != ordinal {
                return Err("work ordinals must be unique and contiguous from zero".into());
            }
            let expected_hash = canonical_hash(&identity.request_fingerprint)?;
            slots.push(CaptureSlot {
                identity,
                expected_hash,
                publication: None,
                received: false,
                output_ordinal: None,
                invalid_reason: None,
            });
        }
        state.call_id = Some(allocate_call_id(&NEXT_CALL_ID)?);
        state.output_owners = vec![None; slots.len()];
        state.slots = slots;
        state.phase = CapturePhase::Active;
        Ok(CaptureCall {
            shared: Arc::clone(&self.shared),
            finished: false,
        })
    }
}

/// Only the parent owns this non-cloneable terminal guard.
pub(crate) struct CaptureCall {
    shared: Arc<Mutex<CaptureState>>,
    finished: bool,
}

impl CaptureCall {
    pub(crate) fn ticket(&self) -> WorkCaptureTicket {
        WorkCaptureTicket {
            shared: Arc::clone(&self.shared),
        }
    }

    pub(crate) fn finish(mut self, succeeded: bool) -> NativeActualWorkBatchCore {
        let batch = freeze(&self.shared, if succeeded { "COMPLETE" } else { "FAILED" });
        self.finished = true;
        batch
    }
}

impl Drop for CaptureCall {
    fn drop(&mut self) {
        if !self.finished {
            let status = if std::thread::panicking() {
                "UNWOUND"
            } else {
                "ABANDONED"
            };
            let _ = freeze(&self.shared, status);
        }
    }
}

#[derive(Clone)]
pub(crate) struct WorkCaptureTicket {
    shared: Arc<Mutex<CaptureState>>,
}

fn valid_native(slot: &CaptureSlot, probe: &ExecutionWorkSnapshotV1) -> bool {
    probe.schema == EXECUTION_WORK_SCHEMA_V1
        && probe.route.is_some()
        && probe.route == slot.identity.route
        && probe.request_fingerprint == slot.expected_hash
        && probe.scoring_unit == probe.route.map(ExecutionWorkRouteV1::scoring_unit)
        && matches!(
            probe.status,
            ExecutionWorkStatusV1::Complete
                | ExecutionWorkStatusV1::Failed
                | ExecutionWorkStatusV1::Unwound
                | ExecutionWorkStatusV1::Abandoned
        )
        && (!probe.capture_complete
            || (probe.progress_valid
                && matches!(
                    probe.status,
                    ExecutionWorkStatusV1::Complete | ExecutionWorkStatusV1::Failed
                )
                && [
                    probe.account_starts,
                    probe.entered_scoring_bars,
                    probe.scored_bars,
                    probe.opening_baseline_observations,
                    probe.commands,
                    probe.fills,
                ]
                .iter()
                .all(Option::is_some)))
}

impl WorkCaptureTicket {
    /// Publish before response.send; publication alone never advances receipt.
    pub(crate) fn record(
        &self,
        ordinal: usize,
        probe: Option<ExecutionWorkSnapshotV1>,
        outcome: &'static str,
    ) {
        let mut state = lock_state(&self.shared);
        if state.phase != CapturePhase::Active {
            return;
        }
        let Some(slot) = state.slots.get_mut(ordinal) else {
            // A worker publication is not yet information received by the parent.
            return;
        };
        if slot.received {
            return;
        }
        if slot.publication.is_some() {
            slot.invalid_reason.get_or_insert("DUPLICATE_PUBLICATION");
            return;
        }
        let queued_canceled = outcome == "QUEUED_CANCELED";
        let malformed = outcome.is_empty()
            || outcome.len() > 64
            || !outcome.bytes().all(|byte| byte.is_ascii_graphic())
            || (queued_canceled && probe.is_some())
            || probe
                .as_ref()
                .is_some_and(|probe| !valid_native(slot, probe));
        let invalid_progress = probe.as_ref().is_some_and(|probe| !probe.progress_valid);
        let reason = if malformed {
            Some("MALFORMED_PUBLICATION")
        } else if invalid_progress {
            Some("NATIVE_PROGRESS_INVALID")
        } else {
            None
        };
        let unavailable_reason = if malformed {
            Some("MALFORMED_PUBLICATION")
        } else if probe.is_none() && !queued_canceled {
            Some(if slot.identity.route.is_none() {
                "UNQUALIFIED_OWNER"
            } else {
                "NATIVE_PROBE_UNAVAILABLE"
            })
        } else {
            None
        };
        slot.invalid_reason = slot.invalid_reason.or(reason);
        slot.publication = Some(Publication {
            probe: if malformed { None } else { probe },
            outcome: if malformed {
                "INVALID_PUBLICATION"
            } else {
                outcome
            },
            queued_canceled: queued_canceled && !malformed,
            unavailable_reason,
        });
    }

    /// Only the parent calls this, after successfully receiving that response.
    pub(crate) fn received(&self, ordinal: usize) {
        let mut state = lock_state(&self.shared);
        if state.phase != CapturePhase::Active {
            return;
        }
        let Some(slot) = state.slots.get_mut(ordinal) else {
            state.invalidate("RECEIPT_ORDINAL_OUT_OF_RANGE");
            return;
        };
        let reason = if slot.received {
            Some("DUPLICATE_RECEIPT")
        } else if slot.publication.is_none() {
            Some("RECEIPT_WITHOUT_PUBLICATION")
        } else {
            slot.invalid_reason
        };
        slot.received = true;
        if let Some(reason) = reason {
            slot.invalid_reason.get_or_insert(reason);
            state.invalidate(reason);
        }
    }

    pub(crate) fn map_output(&self, input_ordinal: usize, output_ordinal: usize) {
        let mut state = lock_state(&self.shared);
        if state.phase != CapturePhase::Active {
            return;
        }
        if input_ordinal >= state.slots.len() || output_ordinal >= state.slots.len() {
            state.invalidate("OUTPUT_MAPPING_ORDINAL_OUT_OF_RANGE");
            return;
        }
        let reason = if !state.slots[input_ordinal].received {
            Some("OUTPUT_MAPPING_BEFORE_RECEIPT")
        } else if state.slots[input_ordinal].output_ordinal.is_some() {
            Some("DUPLICATE_OUTPUT_ROW_MAPPING")
        } else if state.output_owners[output_ordinal].is_some() {
            Some("DUPLICATE_OUTPUT_ORDINAL")
        } else {
            None
        };
        if let Some(reason) = reason {
            state.slots[input_ordinal]
                .invalid_reason
                .get_or_insert(reason);
            state.invalidate(reason);
            return;
        }
        state.slots[input_ordinal].output_ordinal = Some(output_ordinal);
        state.output_owners[output_ordinal] = Some(input_ordinal);
    }
}

#[derive(Clone, Debug, Default, Eq, PartialEq)]
struct WorkCounts {
    account_starts: Option<u64>,
    entered_scoring_bars: Option<u64>,
    scored_bars: Option<u64>,
    opening_baseline_observations: Option<u64>,
    commands: Option<u64>,
    fills: Option<u64>,
    last_entered_bar: Option<usize>,
    last_completed_bar: Option<usize>,
}

impl WorkCounts {
    fn from_probe(probe: &ExecutionWorkSnapshotV1) -> Self {
        Self {
            account_starts: probe.account_starts,
            entered_scoring_bars: probe.entered_scoring_bars,
            scored_bars: probe.scored_bars,
            opening_baseline_observations: probe.opening_baseline_observations,
            commands: probe.commands,
            fills: probe.fills,
            last_entered_bar: probe.last_entered_bar,
            last_completed_bar: probe.last_completed_bar,
        }
    }

    fn nonexecution() -> Self {
        Self {
            account_starts: Some(0),
            entered_scoring_bars: Some(0),
            scored_bars: Some(0),
            opening_baseline_observations: Some(0),
            commands: Some(0),
            fills: Some(0),
            ..Self::default()
        }
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
struct FrozenRow {
    identity: WorkIdentity,
    output_ordinal: Option<usize>,
    received: bool,
    outcome: Option<&'static str>,
    native_status: Option<&'static str>,
    native_capture_complete: Option<bool>,
    progress_valid: Option<bool>,
    scoring_unit: Option<&'static str>,
    capture_status: &'static str,
    capture_complete: bool,
    unavailable_reason: Option<&'static str>,
    counts: WorkCounts,
}

impl FrozenRow {
    fn from_slot(slot: CaptureSlot, expose_mapping: bool) -> Self {
        let mut row = Self {
            identity: slot.identity,
            output_ordinal: None,
            received: slot.received,
            outcome: None,
            native_status: None,
            native_capture_complete: None,
            progress_valid: None,
            scoring_unit: None,
            capture_status: "UNRECEIVED",
            capture_complete: false,
            unavailable_reason: Some("NOT_RECEIVED"),
            counts: WorkCounts::default(),
        };
        // A worker may already hold a future result; only parent receipt reveals it.
        if !slot.received {
            return row;
        }
        if expose_mapping {
            row.output_ordinal = slot.output_ordinal;
        }
        row.capture_status = "UNAVAILABLE";
        row.unavailable_reason = slot.invalid_reason.or(Some("MISSING_PUBLICATION"));
        if let Some(publication) = slot.publication {
            row.outcome = Some(publication.outcome);
            row.unavailable_reason = slot.invalid_reason.or(publication.unavailable_reason);
            if let Some(probe) = publication.probe {
                row.counts = WorkCounts::from_probe(&probe);
                row.native_status = Some(native_status(probe.status));
                row.native_capture_complete = Some(probe.capture_complete);
                row.progress_valid = Some(probe.progress_valid);
                row.scoring_unit = probe.scoring_unit;
                row.capture_complete = probe.capture_complete && slot.invalid_reason.is_none();
                row.capture_status = if row.capture_complete {
                    "COMPLETE"
                } else {
                    "INCOMPLETE"
                };
                if !probe.capture_complete && row.unavailable_reason.is_none() {
                    row.unavailable_reason = Some("NATIVE_CAPTURE_INCOMPLETE");
                }
            } else if publication.queued_canceled {
                row.counts = WorkCounts::nonexecution();
                row.capture_complete = slot.invalid_reason.is_none();
                row.capture_status = if row.capture_complete {
                    "COMPLETE"
                } else {
                    "INVALID"
                };
            }
        }
        if slot.invalid_reason.is_some() {
            row.capture_status = "INVALID";
        }
        if expose_mapping && row.output_ordinal.is_none() {
            row.capture_complete = false;
            if row.capture_status == "COMPLETE" {
                row.capture_status = "INCOMPLETE";
            }
            row.unavailable_reason
                .get_or_insert("MISSING_OUTPUT_MAPPING");
        }
        row
    }

    fn as_dict<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyDict>> {
        let row = PyDict::new(py);
        row.set_item("input_ordinal", self.identity.input_ordinal)?;
        row.set_item("output_ordinal", self.output_ordinal)?;
        row.set_item("request_fingerprint", &self.identity.request_fingerprint)?;
        row.set_item("route", self.identity.route.map(route_name))?;
        row.set_item("runtime_id", self.identity.runtime_id)?;
        row.set_item("runtime_generation", self.identity.runtime_generation)?;
        row.set_item("candidate_id", self.identity.candidate_id)?;
        row.set_item("fold_id", self.identity.fold_id)?;
        row.set_item("scenario_id", self.identity.scenario_id)?;
        row.set_item("received", self.received)?;
        row.set_item("outcome", self.outcome)?;
        row.set_item("native_status", self.native_status)?;
        row.set_item("native_capture_complete", self.native_capture_complete)?;
        row.set_item("progress_valid", self.progress_valid)?;
        row.set_item("scoring_unit", self.scoring_unit)?;
        row.set_item("capture_status", self.capture_status)?;
        row.set_item("capture_complete", self.capture_complete)?;
        row.set_item("unavailable_reason", self.unavailable_reason)?;
        row.set_item("account_starts", self.counts.account_starts)?;
        row.set_item("entered_scoring_bars", self.counts.entered_scoring_bars)?;
        row.set_item("scored_bars", self.counts.scored_bars)?;
        row.set_item(
            "opening_baseline_observations",
            self.counts.opening_baseline_observations,
        )?;
        row.set_item("commands", self.counts.commands)?;
        row.set_item("fills", self.counts.fills)?;
        row.set_item("last_entered_bar", self.counts.last_entered_bar)?;
        row.set_item("last_completed_bar", self.counts.last_completed_bar)?;
        Ok(row)
    }
}

fn native_status(status: ExecutionWorkStatusV1) -> &'static str {
    match status {
        ExecutionWorkStatusV1::Ready => "READY",
        ExecutionWorkStatusV1::Active => "ACTIVE",
        ExecutionWorkStatusV1::Complete => "COMPLETE",
        ExecutionWorkStatusV1::Failed => "FAILED",
        ExecutionWorkStatusV1::Unwound => "UNWOUND",
        ExecutionWorkStatusV1::Abandoned => "ABANDONED",
    }
}

fn route_name(route: ExecutionWorkRouteV1) -> &'static str {
    match route {
        ExecutionWorkRouteV1::DirectTarget => "DIRECT_TARGET",
        ExecutionWorkRouteV1::SharedPortfolioTarget => "SHARED_PORTFOLIO_TARGET",
        ExecutionWorkRouteV1::GenericExecution => "GENERIC_EXECUTION",
        ExecutionWorkRouteV1::Intrabar => "INTRABAR",
    }
}

#[derive(Debug, Eq, PartialEq)]
struct FrozenBatch {
    call_id: u64,
    call_status: &'static str,
    capture_status: &'static str,
    capture_complete: bool,
    invalid_reason: Option<&'static str>,
    received_rows: usize,
    rows: Vec<FrozenRow>,
}

#[pyclass(frozen, from_py_object, module = "_quantbt_native")]
#[derive(Clone)]
pub(crate) struct NativeActualWorkBatchCore {
    inner: Arc<FrozenBatch>,
}

#[pymethods]
impl NativeActualWorkBatchCore {
    #[getter]
    fn schema(&self) -> &'static str {
        CAPTURE_SCHEMA_V1
    }

    #[getter]
    fn probe_schema(&self) -> &'static str {
        EXECUTION_WORK_SCHEMA_V1
    }

    #[getter]
    fn call_id(&self) -> u64 {
        self.inner.call_id
    }

    #[getter]
    fn call_status(&self) -> &'static str {
        self.inner.call_status
    }

    #[getter]
    fn capture_status(&self) -> &'static str {
        self.inner.capture_status
    }

    #[getter]
    fn capture_complete(&self) -> bool {
        self.inner.capture_complete
    }

    #[getter]
    fn expected_rows(&self) -> usize {
        self.inner.rows.len()
    }

    #[getter]
    fn received_rows(&self) -> usize {
        self.inner.received_rows
    }

    pub(crate) fn as_dict<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyDict>> {
        let payload = PyDict::new(py);
        payload.set_item("schema", CAPTURE_SCHEMA_V1)?;
        payload.set_item("probe_schema", EXECUTION_WORK_SCHEMA_V1)?;
        payload.set_item("call_id", self.inner.call_id)?;
        payload.set_item("call_status", self.inner.call_status)?;
        payload.set_item("capture_status", self.inner.capture_status)?;
        payload.set_item("capture_complete", self.inner.capture_complete)?;
        payload.set_item("invalid_reason", self.inner.invalid_reason)?;
        payload.set_item("expected_rows", self.inner.rows.len())?;
        payload.set_item("received_rows", self.inner.received_rows)?;
        let rows = PyList::empty(py);
        for row in &self.inner.rows {
            rows.append(row.as_dict(py)?)?;
        }
        payload.set_item("rows", rows)?;
        Ok(payload)
    }
}

fn freeze(shared: &Mutex<CaptureState>, call_status: &'static str) -> NativeActualWorkBatchCore {
    let mut state = lock_state(shared);
    if let Some(batch) = &state.frozen {
        return batch.clone();
    }
    if state.phase != CapturePhase::Active || state.call_id.is_none() {
        state.invalidate("INVALID_FINALIZATION_STATE");
    }
    let rows = std::mem::take(&mut state.slots)
        .into_iter()
        .map(|slot| FrozenRow::from_slot(slot, call_status == "COMPLETE"))
        .collect::<Vec<_>>();
    state.output_owners.clear();
    let received_rows = rows.iter().filter(|row| row.received).count();
    let capture_complete = state.invalid_reason.is_none()
        && !rows.is_empty()
        && rows.iter().all(|row| row.capture_complete);
    let capture_status = if state.invalid_reason.is_some() {
        "INVALID"
    } else if capture_complete {
        "COMPLETE"
    } else {
        "INCOMPLETE"
    };
    let batch = NativeActualWorkBatchCore {
        inner: Arc::new(FrozenBatch {
            call_id: state.call_id.unwrap_or(0),
            call_status,
            capture_status,
            capture_complete,
            invalid_reason: state.invalid_reason,
            received_rows,
            rows,
        }),
    };
    state.frozen = Some(batch.clone());
    state.phase = CapturePhase::Frozen;
    batch
}

pub(crate) fn run_direct<T: Send, R>(
    py: Python<'_>,
    capture: Option<&NativeActualWorkCaptureCore>,
    identity: impl FnOnce() -> WorkIdentity,
    execute: impl FnOnce(Option<&mut ExecutionWorkProbeV1>) -> Result<T, String> + Send,
    adapt: impl FnOnce(T) -> PyResult<R>,
) -> PyResult<R> {
    let Some(capture) = capture else {
        return adapt(py.detach(|| execute(None)).map_err(PyValueError::new_err)?);
    };
    let call = capture
        .begin(vec![identity()])
        .map_err(PyValueError::new_err)?;
    let ticket = call.ticket();
    // Keep the probe outside the unwind boundary so the original prefix survives.
    let mut probe = ExecutionWorkProbeV1::new();
    let result = py.detach(|| panic::catch_unwind(AssertUnwindSafe(|| execute(Some(&mut probe)))));
    let outcome = match &result {
        Ok(Ok(_)) => "NATIVE_SUCCESS",
        Ok(Err(_)) => "NATIVE_ERROR",
        Err(_) => "NATIVE_PANIC",
    };
    ticket.record(0, Some(probe.snapshot()), outcome);
    ticket.received(0);
    match result {
        Ok(Ok(value)) => {
            let adapted = adapt(value);
            if adapted.is_ok() {
                ticket.map_output(0, 0);
            }
            let _ = call.finish(adapted.is_ok());
            adapted
        }
        Ok(Err(error)) => {
            let _ = call.finish(false);
            Err(PyValueError::new_err(error))
        }
        Err(payload) => panic::resume_unwind(payload),
    }
}

pub(crate) fn register(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add_class::<NativeActualWorkCaptureCore>()?;
    module.add_class::<NativeActualWorkBatchCore>()?;
    module.add("EXECUTION_ACTUAL_WORK_CAPTURE_SCHEMA_VERSION", 1_u32)?;
    module.add(
        "EXECUTION_ACTUAL_WORK_ROUTE_UNITS_V1",
        (
            (
                "DIRECT_TARGET",
                ExecutionWorkRouteV1::DirectTarget.scoring_unit(),
            ),
            (
                "SHARED_PORTFOLIO_TARGET",
                ExecutionWorkRouteV1::SharedPortfolioTarget.scoring_unit(),
            ),
            (
                "GENERIC_EXECUTION",
                ExecutionWorkRouteV1::GenericExecution.scoring_unit(),
            ),
            ("INTRABAR", ExecutionWorkRouteV1::Intrabar.scoring_unit()),
        ),
    )?;
    Ok(())
}

#[cfg(test)]
#[path = "execution_work_capture_tests.rs"]
mod tests;
