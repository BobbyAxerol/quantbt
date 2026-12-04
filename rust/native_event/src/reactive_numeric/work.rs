//! Opt-in source observations, not account, callback or scheduler state.

use crate::reactive_score::work::ReducerWorkReceiptV1;
use pyo3::prelude::*;
use pyo3::types::PyDict;
use quantbt_domain::scoring_calendar_work::ScoringCalendarProbeV1;
use quantbt_engine::session::InteractiveWorkSnapshotV1;
use std::sync::{Arc, Mutex, MutexGuard};

mod calendar;

pub(super) const SCHEMA: &str = "quantbt.reactive.physical_work.v1";
pub(super) const REDUCER_SCHEMA: &str = "quantbt.reactive.reducer_work.v1";
pub(super) const CALENDAR_SCHEMA: &str =
    quantbt_domain::scoring_calendar_work::SCORING_CALENDAR_SCHEMA_V1;
const MAX_SCORING_PARTICIPANTS: usize = 64;

#[derive(Clone)]
pub(super) struct ReactiveWorkV1(Arc<Mutex<WorkState>>);

#[derive(Clone)]
struct WorkState {
    fingerprint: [u8; 32],
    role: &'static str,
    status: &'static str,
    candidate_index: Option<usize>,
    shared_callback_owner: Option<[u8; 32]>,
    callbacks: Option<u64>,
    scalar_metrics: bool,
    observations_entered: Option<u64>,
    observations_completed: Option<u64>,
    last_entered_bar: Option<usize>,
    last_completed_bar: Option<usize>,
    observation_failed: bool,
    score_receipt: Option<ReducerWorkReceiptV1>,
    physical: Option<InteractiveWorkSnapshotV1>,
    invalid_reason: Option<&'static str>,
    calendar_enabled: bool,
    scoring_calendar: Option<ScoringCalendarProbeV1>,
    calendar_error: Option<&'static str>,
}

fn add(value: &mut Option<u64>) {
    *value = value.and_then(|old| old.checked_add(1));
}

fn hex(value: &[u8; 32]) -> String {
    value.iter().map(|item| format!("{item:02x}")).collect()
}

fn validate_reason(reason: Option<&str>) -> PyResult<()> {
    if reason.is_some_and(|value| {
        value.is_empty()
            || value.len() > 128
            || !value
                .bytes()
                .all(|byte| byte.is_ascii_uppercase() || byte.is_ascii_digit() || byte == b'_')
    }) {
        return Err(pyo3::exceptions::PyValueError::new_err(
            "reactive reducer work requires bounded canonical ASCII reasons",
        ));
    }
    Ok(())
}

impl WorkState {
    fn scoring_status(&self) -> &'static str {
        if self.invalid_reason.is_some()
            || self
                .score_receipt
                .is_some_and(|value| value.invalid_reason.is_some())
        {
            return "INVALID";
        }
        if self.role == "SHARED_BATCH_CALLBACK_OWNER" {
            return "NOT_APPLICABLE_CALLBACK_ONLY_OWNER";
        }
        if !self.scalar_metrics {
            return "NOT_APPLICABLE_SCALAR_METRICS_DISABLED";
        }
        let Some(receipt) = self.score_receipt else {
            return if self.observations_entered.is_none_or(|value| value != 0) {
                "INVALID"
            } else {
                "NOT_OBSERVED"
            };
        };
        if receipt.completed_marks > receipt.entered_marks {
            return "INVALID";
        }
        if receipt.finalized {
            let selected = match receipt.selected_population {
                Some("bar_returns") => Some(receipt.bar_samples),
                Some("daily_returns") => Some(receipt.daily_samples),
                _ => None,
            };
            if receipt.finalization_attempts != 1
                || receipt.entered_marks != receipt.completed_marks
                || selected.is_none()
                || receipt.selected_samples != selected
            {
                "INVALID"
            } else {
                "FINALIZED"
            }
        } else if receipt.finalization_attempts != 0
            || receipt.selected_population.is_some()
            || receipt.selected_samples.is_some()
        {
            "INVALID"
        } else if receipt.entered_marks == 0 {
            if receipt.bar_samples != 0 || receipt.daily_samples != 0 {
                "INVALID"
            } else {
                "NOT_OBSERVED"
            }
        } else {
            "PREFIX"
        }
    }

    fn scoring_payload<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyDict>> {
        let valid_owner = match self.role {
            "SINGLE_RUN" => self.candidate_index.is_none() && self.shared_callback_owner.is_none(),
            "SHARED_BATCH_CALLBACK_OWNER" => {
                self.candidate_index.is_none()
                    && self.shared_callback_owner.is_none()
                    && !self.scalar_metrics
            }
            "BATCH_PARTICIPANT" => {
                self.candidate_index.is_some() && self.shared_callback_owner.is_some()
            }
            _ => false,
        };
        if !valid_owner || !matches!(self.status, "ACTIVE" | "COMPLETE" | "FAILED") {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "reactive reducer work has an invalid owner role or status",
            ));
        }
        validate_reason(self.invalid_reason)?;
        if let Some(receipt) = self.score_receipt {
            validate_reason(receipt.invalid_reason)?;
            if !self.scalar_metrics
                || !matches!(
                    receipt.selected_population,
                    None | Some("bar_returns" | "daily_returns")
                )
            {
                return Err(pyo3::exceptions::PyValueError::new_err(
                    "reactive reducer work has an invalid scorer or population",
                ));
            }
        }
        let scoring_status = self.scoring_status();
        let result = PyDict::new(py);
        result.set_item("schema", REDUCER_SCHEMA)?;
        result.set_item("request_fingerprint", hex(&self.fingerprint))?;
        result.set_item("role", self.role)?;
        result.set_item("status", self.status)?;
        result.set_item("candidate_index", self.candidate_index)?;
        result.set_item(
            "shared_callback_owner",
            self.shared_callback_owner.as_ref().map(hex),
        )?;
        result.set_item("scoring_status", scoring_status)?;
        result.set_item("owner_invalid_reason", self.invalid_reason)?;
        if let Some(receipt) = self
            .score_receipt
            .filter(|_| scoring_status != "NOT_OBSERVED")
        {
            let value = PyDict::new(py);
            value.set_item("entered_marks", receipt.entered_marks)?;
            value.set_item("completed_marks", receipt.completed_marks)?;
            value.set_item("bar_samples", receipt.bar_samples)?;
            value.set_item("daily_samples", receipt.daily_samples)?;
            value.set_item("finalization_attempts", receipt.finalization_attempts)?;
            value.set_item("finalized", receipt.finalized)?;
            value.set_item("selected_population", receipt.selected_population)?;
            value.set_item("selected_samples", receipt.selected_samples)?;
            value.set_item("invalid_reason", receipt.invalid_reason)?;
            result.set_item("receipt", value)?;
        } else {
            result.set_item("receipt", py.None())?;
        }
        result.set_item("scored_bars", py.None())?;
        result.set_item("six_counter_complete", false)?;
        Ok(result)
    }
}

impl ReactiveWorkV1 {
    fn new(fingerprint: [u8; 32], role: &'static str, scalar_metrics: bool) -> Self {
        Self(Arc::new(Mutex::new(WorkState {
            fingerprint,
            role,
            status: "ACTIVE",
            candidate_index: None,
            shared_callback_owner: None,
            callbacks: Some(0),
            scalar_metrics,
            observations_entered: scalar_metrics.then_some(0),
            observations_completed: scalar_metrics.then_some(0),
            last_entered_bar: None,
            last_completed_bar: None,
            observation_failed: false,
            score_receipt: None,
            physical: None,
            invalid_reason: None,
            calendar_enabled: false,
            scoring_calendar: None,
            calendar_error: None,
        })))
    }

    pub(super) fn single(fingerprint: [u8; 32], scalar_metrics: bool) -> Self {
        Self::new(fingerprint, "SINGLE_RUN", scalar_metrics)
    }

    pub(super) fn batch(fingerprint: [u8; 32]) -> Self {
        Self::new(fingerprint, "SHARED_BATCH_CALLBACK_OWNER", false)
    }

    pub(super) fn participant(
        fingerprint: [u8; 32],
        scalar_metrics: bool,
        candidate_index: usize,
        batch_fingerprint: [u8; 32],
    ) -> Self {
        let value = Self::new(fingerprint, "BATCH_PARTICIPANT", scalar_metrics);
        {
            let mut state = value.lock();
            state.callbacks = None;
            state.candidate_index = Some(candidate_index);
            state.shared_callback_owner = Some(batch_fingerprint);
        }
        value
    }

    fn lock(&self) -> MutexGuard<'_, WorkState> {
        match self.0.lock() {
            Ok(value) => value,
            Err(error) => {
                let mut value = error.into_inner();
                value.invalid_reason = Some("WORK_LOCK_POISONED");
                value
            }
        }
    }

    pub(super) fn active(&self) -> bool {
        self.lock().status == "ACTIVE"
    }

    pub(super) fn callback(&self) {
        let mut state = self.lock();
        if state.status != "ACTIVE" {
            return;
        }
        if state.role == "BATCH_PARTICIPANT" {
            state.invalid_reason = Some("CALLBACK_OWNER_MISMATCH");
        } else {
            add(&mut state.callbacks);
        }
    }

    pub(super) fn enter_observation(&self, bar: usize) {
        let mut state = self.lock();
        if state.status != "ACTIVE" {
            return;
        }
        if let Some(calendar) = &mut state.scoring_calendar {
            calendar.enter(bar);
        }
        if !state.scalar_metrics
            || state.last_entered_bar != state.last_completed_bar
            || state.last_completed_bar.is_some_and(|last| bar <= last)
        {
            state.invalid_reason = Some("OBSERVATION_ENTRY_MISMATCH");
            return;
        }
        add(&mut state.observations_entered);
        state.last_entered_bar = Some(bar);
    }

    pub(super) fn complete_observation(
        &self,
        bar: usize,
        succeeded: bool,
        score_receipt: Option<ReducerWorkReceiptV1>,
    ) {
        let mut state = self.lock();
        if state.status != "ACTIVE" {
            return;
        }
        if let Some(calendar) = &mut state.scoring_calendar {
            calendar.complete(bar, succeeded);
        }
        if !state.scalar_metrics
            || state.last_entered_bar != Some(bar)
            || state.last_completed_bar == Some(bar)
            || state.observation_failed
        {
            state.invalid_reason = Some("OBSERVATION_COMPLETION_MISMATCH");
            return;
        }
        if succeeded {
            add(&mut state.observations_completed);
            state.last_completed_bar = Some(bar);
        } else {
            state.observation_failed = true;
        }
        state.score_receipt = score_receipt;
    }

    pub(super) fn finish(
        &self,
        succeeded: bool,
        physical: Option<InteractiveWorkSnapshotV1>,
        invalid_reason: Option<&'static str>,
    ) {
        let mut state = self.lock();
        if state.status != "ACTIVE" {
            return;
        }
        state.status = if succeeded { "COMPLETE" } else { "FAILED" };
        state.physical = physical;
        if invalid_reason.is_some() {
            state.invalid_reason = invalid_reason;
        }
        let calendar_succeeded =
            succeeded && state.invalid_reason.is_none() && state.calendar_error.is_none();
        if let Some(calendar) = &mut state.scoring_calendar {
            calendar.finish(calendar_succeeded);
        }
    }

    pub(super) fn record_score_receipt(&self, receipt: Option<ReducerWorkReceiptV1>) {
        let mut state = self.lock();
        if state.status != "ACTIVE" || !state.scalar_metrics {
            return;
        }
        state.score_receipt = receipt;
    }

    #[cfg(test)]
    pub(super) fn score_receipt(&self) -> Option<ReducerWorkReceiptV1> {
        self.lock().score_receipt
    }

    pub(super) fn scoring_payload<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyDict>> {
        let state = self.lock().clone();
        state.scoring_payload(py)
    }

    fn batch_scoring_payload<'a, 'py>(
        &self,
        py: Python<'py>,
        participants: impl ExactSizeIterator<Item = Option<&'a Self>>,
    ) -> PyResult<Bound<'py, PyDict>> {
        let state = self.lock().clone();
        if state.role != "SHARED_BATCH_CALLBACK_OWNER"
            || participants.len() > MAX_SCORING_PARTICIPANTS
        {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "reactive reducer work requires a callback owner and at most 64 participants",
            ));
        }
        // Fixed keys, uint64 counts and bounded unescaped reasons keep this
        // new sidecar below 128 KiB; physical/financial packet limits are unchanged.
        let result = state.scoring_payload(py)?;
        let candidates = pyo3::types::PyList::empty(py);
        for (index, participant) in participants.enumerate() {
            let participant = participant.ok_or_else(|| {
                pyo3::exceptions::PyValueError::new_err(
                    "reactive reducer work is missing a declared participant owner",
                )
            })?;
            let participant = participant.lock().clone();
            if participant.role != "BATCH_PARTICIPANT"
                || participant.candidate_index != Some(index)
                || participant.shared_callback_owner != Some(state.fingerprint)
            {
                return Err(pyo3::exceptions::PyValueError::new_err(
                    "reactive reducer work participant custody or order mismatch",
                ));
            }
            candidates.append(participant.scoring_payload(py)?)?;
        }
        result.set_item("candidate_work", candidates)?;
        Ok(result)
    }

    pub(super) fn payload<'py>(
        &self,
        py: Python<'py>,
        live_physical: Option<InteractiveWorkSnapshotV1>,
    ) -> PyResult<Bound<'py, PyDict>> {
        let state = self.lock().clone();
        let physical = if state.status == "ACTIVE" {
            live_physical
        } else {
            state.physical
        };
        let result = PyDict::new(py);
        result.set_item("schema", SCHEMA)?;
        result.set_item("request_fingerprint", hex(&state.fingerprint))?;
        result.set_item("role", state.role)?;
        result.set_item("status", state.status)?;
        result.set_item("candidate_index", state.candidate_index)?;
        result.set_item(
            "shared_callback_owner",
            state.shared_callback_owner.as_ref().map(hex),
        )?;
        result.set_item("python_callback_dispatches", state.callbacks)?;
        result.set_item(
            "callback_unavailable_reason",
            if state.role == "BATCH_PARTICIPANT" {
                Some("SHARED_BATCH_CALLBACK_NOT_ALLOCATED_TO_CANDIDATE")
            } else {
                None
            },
        )?;
        result.set_item("metric_observations_entered", state.observations_entered)?;
        result.set_item(
            "metric_observations_completed",
            state.observations_completed,
        )?;
        result.set_item(
            "metric_observation_unit",
            state
                .scalar_metrics
                .then_some("reactive_online_reducer_observations_v1"),
        )?;
        result.set_item(
            "metric_unavailable_reason",
            if state.scalar_metrics {
                None
            } else if state.role == "SHARED_BATCH_CALLBACK_OWNER" {
                Some("CALLBACK_ONLY_OWNER")
            } else {
                Some("SCALAR_METRICS_DISABLED")
            },
        )?;
        result.set_item("last_metric_entered_bar", state.last_entered_bar)?;
        result.set_item("last_metric_completed_bar", state.last_completed_bar)?;
        result.set_item("metric_observation_failed", state.observation_failed)?;
        result.set_item("invalid_reason", state.invalid_reason)?;
        match physical.as_ref() {
            Some(value) => result.set_item(
                "physical",
                crate::session_physical_work::payload(py, value)?,
            )?,
            None => result.set_item("physical", py.None())?,
        }
        result.set_item("six_counter_complete", false)?;
        Ok(result)
    }
}

impl super::ReactiveNumericRunnerCore {
    pub(super) fn scoring_work_payload<'py>(
        &self,
        py: Python<'py>,
    ) -> PyResult<Option<Bound<'py, PyDict>>> {
        self.physical_work
            .as_ref()
            .map(|work| work.scoring_payload(py))
            .transpose()
    }

    pub(super) fn start_physical_work(&mut self, fingerprint: &str) -> PyResult<()> {
        let fingerprint = crate::session_physical_work::fingerprint(fingerprint)?;
        if self.started || self.poisoned || self.physical_work.is_some() {
            return Err(pyo3::exceptions::PyRuntimeError::new_err(
                "reactive work requires reset before another capture",
            ));
        }
        self.inner
            .start_interactive_execution_work(fingerprint)
            .map_err(pyo3::exceptions::PyValueError::new_err)?;
        self.physical_work = Some(ReactiveWorkV1::single(
            fingerprint,
            self.retention.scalar_metrics,
        ));
        Ok(())
    }

    pub(super) fn finish_physical_work(&mut self, succeeded: bool) {
        if let Some(work) = &self.physical_work {
            if !work.active() {
                return;
            }
            match self.inner.finish_interactive_execution_work(succeeded) {
                Ok(value) => work.finish(succeeded, Some(value), None),
                Err(_) => work.finish(
                    succeeded,
                    self.inner.interactive_execution_work_snapshot(),
                    Some("PHYSICAL_OWNER_FINALIZATION_FAILED"),
                ),
            }
        }
    }

    pub(super) fn physical_work_payload<'py>(
        &self,
        py: Python<'py>,
    ) -> PyResult<Option<Bound<'py, PyDict>>> {
        self.physical_work
            .as_ref()
            .map(|work| work.payload(py, self.inner.interactive_execution_work_snapshot()))
            .transpose()
    }
}

impl super::ReactiveCandidateBatchRunnerCore {
    pub(super) fn scoring_work_payload<'py>(
        &self,
        py: Python<'py>,
    ) -> PyResult<Option<Bound<'py, PyDict>>> {
        self.physical_work
            .as_ref()
            .map(|work| {
                work.batch_scoring_payload(
                    py,
                    self.candidates
                        .iter()
                        .map(|candidate| candidate.core.physical_work.as_ref()),
                )
            })
            .transpose()
    }

    pub(super) fn start_physical_work(
        &mut self,
        batch_fingerprint: &str,
        fingerprints: &[String],
    ) -> PyResult<()> {
        let batch_fingerprint = crate::session_physical_work::fingerprint(batch_fingerprint)?;
        if fingerprints.len() != self.candidates.len() {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "reactive work identity roster must match all candidates",
            ));
        }
        let fingerprints = fingerprints
            .iter()
            .map(|value| crate::session_physical_work::fingerprint(value))
            .collect::<PyResult<Vec<_>>>()?;
        if self.started
            || self.poisoned
            || self.physical_work.is_some()
            || self.candidates.iter().any(|candidate| {
                candidate.core.started
                    || candidate.core.poisoned
                    || candidate.core.physical_work.is_some()
                    || candidate
                        .core
                        .inner
                        .interactive_execution_work_snapshot()
                        .is_some()
            })
        {
            return Err(pyo3::exceptions::PyRuntimeError::new_err(
                "batch reactive work requires all candidate owners freshly reset",
            ));
        }
        // A not-started core is only constructed or reset; it has no direct-step API.
        for (index, (candidate, fingerprint)) in
            self.candidates.iter_mut().zip(fingerprints).enumerate()
        {
            candidate
                .core
                .inner
                .start_interactive_execution_work(fingerprint)
                .map_err(pyo3::exceptions::PyValueError::new_err)?;
            candidate.core.physical_work = Some(ReactiveWorkV1::participant(
                fingerprint,
                candidate.core.retention.scalar_metrics,
                index,
                batch_fingerprint,
            ));
        }
        self.physical_work = Some(ReactiveWorkV1::batch(batch_fingerprint));
        Ok(())
    }

    pub(super) fn finish_physical_work(&mut self, succeeded: bool) {
        if self.physical_work.is_none() {
            return;
        }
        for candidate in &mut self.candidates {
            candidate
                .core
                .finish_physical_work(succeeded && candidate.core.run_completed);
        }
        if let Some(work) = &self.physical_work {
            work.finish(succeeded, None, None);
        }
    }

    pub(super) fn physical_work_payload<'py>(
        &self,
        py: Python<'py>,
    ) -> PyResult<Option<Bound<'py, PyDict>>> {
        let Some(work) = &self.physical_work else {
            return Ok(None);
        };
        let result = work.payload(py, None)?;
        let candidates = pyo3::types::PyList::empty(py);
        for candidate in &self.candidates {
            candidates.append(candidate.core.physical_work_payload(py)?)?;
        }
        result.set_item("candidate_work", candidates)?;
        Ok(Some(result))
    }
}

impl super::ReactiveCandidateBatchRunOutputCore {
    pub(super) fn scoring_work_payload<'py>(
        &self,
        py: Python<'py>,
    ) -> PyResult<Option<Bound<'py, PyDict>>> {
        let Some(work) = &self.physical_work else {
            return Ok(None);
        };
        let participants = self.participant_work.as_ref().ok_or_else(|| {
            pyo3::exceptions::PyValueError::new_err(
                "reactive reducer work output is missing its participant roster",
            )
        })?;
        if participants.len() != self.candidate_ids.len() {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "reactive reducer work output participant roster length mismatch",
            ));
        }
        work.batch_scoring_payload(py, participants.iter().map(Option::as_ref))
            .map(Some)
    }

    pub(super) fn physical_work_payload<'py>(
        &self,
        py: Python<'py>,
    ) -> PyResult<Option<Bound<'py, PyDict>>> {
        let Some(work) = &self.physical_work else {
            return Ok(None);
        };
        let result = work.payload(py, None)?;
        let candidates = pyo3::types::PyList::empty(py);
        if let Some(values) = &self.participant_work {
            for value in values {
                candidates.append(
                    value
                        .as_ref()
                        .map(|work| work.payload(py, None))
                        .transpose()?,
                )?;
            }
        }
        result.set_item("candidate_work", candidates)?;
        Ok(Some(result))
    }
}

#[cfg(test)]
#[path = "work_tests.rs"]
mod tests;
