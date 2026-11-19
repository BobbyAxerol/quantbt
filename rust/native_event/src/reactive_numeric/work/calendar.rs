//! Detached calendar receipts beside unchanged V1 reducer/physical payloads.
use super::{ReactiveWorkV1, WorkState, hex};
use pyo3::prelude::*;
use pyo3::types::{PyDict, PyList};
use quantbt_domain::scoring_calendar_work::{
    REACTIVE_SCORING_CALENDAR_UNIT_V1, ScoringCalendarProbeV1,
};

impl WorkState {
    fn calendar_payload<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyDict>> {
        let owner_reason = self.calendar_error.or(self.invalid_reason);
        let applicable = self.scalar_metrics && self.role != "SHARED_BATCH_CALLBACK_OWNER";
        let receipt = self.scoring_calendar.as_ref().map(|value| {
            let mut receipt = value.snapshot();
            receipt.coverage_complete &= self.status == "COMPLETE" && owner_reason.is_none();
            receipt
        });
        let invalid =
            owner_reason.is_some() || receipt.is_some_and(|value| value.invalid_reason.is_some());
        let status = if invalid {
            "INVALID"
        } else if self.role == "SHARED_BATCH_CALLBACK_OWNER" {
            "NOT_APPLICABLE_CALLBACK_ONLY_OWNER"
        } else if !self.scalar_metrics {
            "NOT_APPLICABLE_SCALAR_METRICS_DISABLED"
        } else if let Some(value) = receipt {
            if value.coverage_complete {
                "COMPLETE"
            } else {
                "PREFIX"
            }
        } else {
            "NOT_BOUND"
        };
        let result = PyDict::new(py);
        result.set_item("schema", super::CALENDAR_SCHEMA)?;
        result.set_item("request_fingerprint", hex(&self.fingerprint))?;
        result.set_item("role", self.role)?;
        result.set_item("status", self.status)?;
        result.set_item("candidate_index", self.candidate_index)?;
        result.set_item(
            "shared_callback_owner",
            self.shared_callback_owner.as_ref().map(hex),
        )?;
        result.set_item("calendar_status", status)?;
        result.set_item("owner_invalid_reason", owner_reason)?;
        result.set_item(
            "unit",
            applicable.then_some(REACTIVE_SCORING_CALENDAR_UNIT_V1),
        )?;
        if let Some(receipt) = receipt {
            let row = PyDict::new(py);
            row.set_item("window_start_bar", receipt.window_start_bar)?;
            row.set_item("window_end_bar", receipt.window_end_bar)?;
            row.set_item("entered_scoring_bars", receipt.entered_scoring_bars)?;
            row.set_item("scored_bars", receipt.scored_bars)?;
            row.set_item("last_entered_bar", receipt.last_entered_bar)?;
            row.set_item("last_completed_bar", receipt.last_completed_bar)?;
            row.set_item("pending_bar", receipt.pending_bar)?;
            row.set_item("invalid_reason", receipt.invalid_reason)?;
            row.set_item("finalized", receipt.finalized)?;
            row.set_item("coverage_complete", receipt.coverage_complete)?;
            result.set_item("receipt", row)?;
        } else {
            result.set_item("receipt", py.None())?;
        }
        result.set_item("six_counter_complete", false)?;
        Ok(result)
    }
}

impl ReactiveWorkV1 {
    fn check_calendar_enable(&self) -> PyResult<()> {
        let state = self.lock();
        if state.status != "ACTIVE"
            || state.calendar_enabled
            || state.scoring_calendar.is_some()
            || state.invalid_reason.is_some()
            || (state.scalar_metrics && state.observations_entered != Some(0))
        {
            return Err(pyo3::exceptions::PyRuntimeError::new_err(
                "scoring calendar requires a fresh physical capture before execution",
            ));
        }
        Ok(())
    }

    fn enable_calendar(&self) -> PyResult<()> {
        self.check_calendar_enable()?;
        self.lock().calendar_enabled = true;
        Ok(())
    }

    pub(in crate::reactive_numeric) fn bind_calendar_window(&self, start: usize, end: usize) {
        let mut state = self.lock();
        if !state.calendar_enabled || !state.scalar_metrics {
            return;
        }
        if state.status != "ACTIVE" || state.scoring_calendar.is_some() {
            state.calendar_error = Some("DUPLICATE_SCORING_CALENDAR_BINDING");
            return;
        }
        match ScoringCalendarProbeV1::new(start, end) {
            Ok(value) => state.scoring_calendar = Some(value),
            Err(_) => state.calendar_error = Some("INVALID_NATIVE_SCORING_WINDOW"),
        }
    }

    pub(in crate::reactive_numeric) fn calendar_payload<'py>(
        &self,
        py: Python<'py>,
    ) -> PyResult<Option<Bound<'py, PyDict>>> {
        let state = self.lock().clone();
        if !state.calendar_enabled {
            return Ok(None);
        }
        state.calendar_payload(py).map(Some)
    }

    fn batch_calendar_payload<'a, 'py>(
        &self,
        py: Python<'py>,
        participants: impl ExactSizeIterator<Item = Option<&'a Self>>,
    ) -> PyResult<Option<Bound<'py, PyDict>>> {
        let state = self.lock().clone();
        if !state.calendar_enabled {
            return Ok(None);
        }
        if state.role != "SHARED_BATCH_CALLBACK_OWNER"
            || participants.len() == 0
            || participants.len() > 64
        {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "invalid scoring calendar participant roster",
            ));
        }
        let result = state.calendar_payload(py)?;
        let rows = PyList::empty(py);
        for (index, value) in participants.enumerate() {
            let participant = value.ok_or_else(|| {
                pyo3::exceptions::PyValueError::new_err("missing scoring calendar participant")
            })?;
            let participant = participant.lock().clone();
            if !participant.calendar_enabled
                || participant.role != "BATCH_PARTICIPANT"
                || participant.candidate_index != Some(index)
                || participant.shared_callback_owner != Some(state.fingerprint)
            {
                return Err(pyo3::exceptions::PyValueError::new_err(
                    "scoring calendar participant custody mismatch",
                ));
            }
            rows.append(participant.calendar_payload(py)?)?;
        }
        result.set_item("candidate_work", rows)?;
        Ok(Some(result))
    }
}

impl super::super::ReactiveNumericRunnerCore {
    pub(in crate::reactive_numeric) fn enable_scoring_calendar_work(&mut self) -> PyResult<()> {
        if self.started || self.poisoned {
            return Err(pyo3::exceptions::PyRuntimeError::new_err(
                "scoring calendar requires a fresh runner",
            ));
        }
        self.physical_work
            .as_ref()
            .ok_or_else(|| {
                pyo3::exceptions::PyRuntimeError::new_err(
                    "scoring calendar requires physical capture first",
                )
            })?
            .enable_calendar()
    }

    pub(in crate::reactive_numeric) fn scoring_calendar_payload<'py>(
        &self,
        py: Python<'py>,
    ) -> PyResult<Option<Bound<'py, PyDict>>> {
        self.physical_work
            .as_ref()
            .map_or(Ok(None), |work| work.calendar_payload(py))
    }
}

impl super::super::ReactiveCandidateBatchRunnerCore {
    pub(in crate::reactive_numeric) fn enable_scoring_calendar_work(&mut self) -> PyResult<()> {
        if self.started || self.poisoned {
            return Err(pyo3::exceptions::PyRuntimeError::new_err(
                "scoring calendar requires a fresh batch",
            ));
        }
        let root = self.physical_work.as_ref().ok_or_else(|| {
            pyo3::exceptions::PyRuntimeError::new_err(
                "scoring calendar requires physical capture first",
            )
        })?;
        root.check_calendar_enable()?;
        let mut participants = Vec::with_capacity(self.candidates.len());
        for candidate in &self.candidates {
            let work = candidate.core.physical_work.as_ref().ok_or_else(|| {
                pyo3::exceptions::PyValueError::new_err("missing scoring calendar participant")
            })?;
            if candidate.core.started || candidate.core.poisoned {
                return Err(pyo3::exceptions::PyRuntimeError::new_err(
                    "scoring calendar requires fresh participants",
                ));
            }
            work.check_calendar_enable()?;
            participants.push(work);
        }
        root.enable_calendar()?;
        for participant in participants {
            participant.enable_calendar()?;
        }
        Ok(())
    }

    pub(in crate::reactive_numeric) fn scoring_calendar_payload<'py>(
        &self,
        py: Python<'py>,
    ) -> PyResult<Option<Bound<'py, PyDict>>> {
        self.physical_work.as_ref().map_or(Ok(None), |work| {
            work.batch_calendar_payload(
                py,
                self.candidates
                    .iter()
                    .map(|candidate| candidate.core.physical_work.as_ref()),
            )
        })
    }
}

impl super::super::ReactiveCandidateBatchRunOutputCore {
    pub(in crate::reactive_numeric) fn scoring_calendar_payload<'py>(
        &self,
        py: Python<'py>,
    ) -> PyResult<Option<Bound<'py, PyDict>>> {
        let Some(work) = &self.physical_work else {
            return Ok(None);
        };
        let participants = self.participant_work.as_ref().ok_or_else(|| {
            pyo3::exceptions::PyValueError::new_err("missing scoring calendar output roster")
        })?;
        if participants.len() != self.candidate_ids.len() {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "scoring calendar output roster length mismatch",
            ));
        }
        work.batch_calendar_payload(py, participants.iter().map(Option::as_ref))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn default_off_preserves_existing_observation_counts_without_a_probe() {
        let work = ReactiveWorkV1::single([1; 32], true);
        work.bind_calendar_window(5, 7);
        work.enter_observation(5);
        work.complete_observation(5, true, None);
        let state = work.lock();
        assert!(!state.calendar_enabled);
        assert!(state.scoring_calendar.is_none());
        assert_eq!(
            (state.observations_entered, state.observations_completed),
            (Some(1), Some(1))
        );
    }

    #[test]
    fn opt_in_binds_absolute_window_and_keeps_both_counter_units() {
        let work = ReactiveWorkV1::single([1; 32], true);
        work.enable_calendar().unwrap();
        work.bind_calendar_window(5, 7);
        for bar in 5..7 {
            work.enter_observation(bar);
            work.complete_observation(bar, true, None);
        }
        work.finish(true, None, None);
        let state = work.lock();
        let calendar = state.scoring_calendar.as_ref().unwrap().snapshot();
        assert_eq!(calendar.scored_bars, Some(2));
        assert_eq!((calendar.window_start_bar, calendar.window_end_bar), (5, 7));
        assert!(calendar.coverage_complete);
        assert_eq!(state.observations_completed, Some(2));
    }

    #[test]
    fn required_enable_is_once_only_and_before_observations() {
        let work = ReactiveWorkV1::single([1; 32], true);
        work.enter_observation(5);
        assert!(work.enable_calendar().is_err());
        assert!(!work.lock().calendar_enabled);
        let work = ReactiveWorkV1::single([1; 32], true);
        work.enable_calendar().unwrap();
        assert!(work.enable_calendar().is_err());
    }

    #[test]
    fn callback_and_disabled_owners_never_get_fake_calendar_receipts() {
        for work in [
            ReactiveWorkV1::batch([1; 32]),
            ReactiveWorkV1::single([2; 32], false),
        ] {
            work.enable_calendar().unwrap();
            work.bind_calendar_window(5, 7);
            work.finish(true, None, None);
            let state = work.lock();
            assert!(state.calendar_enabled && state.scoring_calendar.is_none());
            assert!(state.observations_entered.is_none());
        }
    }

    #[test]
    fn failed_reduction_and_owner_finish_keep_the_pending_prefix() {
        let work = ReactiveWorkV1::single([1; 32], true);
        work.enable_calendar().unwrap();
        work.bind_calendar_window(5, 9);
        work.enter_observation(5);
        work.complete_observation(5, true, None);
        work.enter_observation(6);
        work.complete_observation(6, false, None);
        work.finish(false, None, None);
        let state = work.lock();
        let receipt = state.scoring_calendar.as_ref().unwrap().snapshot();
        assert_eq!(
            (receipt.entered_scoring_bars, receipt.scored_bars),
            (Some(2), Some(1))
        );
        assert_eq!(receipt.pending_bar, Some(6));
        assert!(receipt.finalized && !receipt.coverage_complete);
        assert!(state.observation_failed);
    }

    #[test]
    fn duplicate_binding_invalidates_only_calendar_not_v1_owner() {
        let work = ReactiveWorkV1::single([1; 32], true);
        work.enable_calendar().unwrap();
        work.bind_calendar_window(5, 6);
        work.bind_calendar_window(6, 7);
        work.enter_observation(5);
        work.complete_observation(5, true, None);
        work.finish(true, None, None);
        let state = work.lock();
        assert_eq!(
            state.calendar_error,
            Some("DUPLICATE_SCORING_CALENDAR_BINDING")
        );
        assert!(state.invalid_reason.is_none());
        assert_eq!(state.status, "COMPLETE");
        assert!(
            !state
                .scoring_calendar
                .as_ref()
                .unwrap()
                .snapshot()
                .coverage_complete
        );
    }

    #[test]
    fn early_success_keeps_prefix_and_retained_owner_survives_release() {
        let work = ReactiveWorkV1::single([1; 32], true);
        work.enable_calendar().unwrap();
        work.bind_calendar_window(5, 9);
        work.enter_observation(5);
        work.complete_observation(5, true, None);
        work.finish(true, None, None);
        let retained = work.clone();
        drop(work);
        let receipt = retained
            .lock()
            .scoring_calendar
            .as_ref()
            .unwrap()
            .snapshot();
        assert_eq!(receipt.scored_bars, Some(1));
        assert!(!receipt.coverage_complete);
    }

    #[test]
    fn calendar_getters_are_detached_and_do_not_expand_v1_payloads() {
        Python::initialize();
        Python::attach(|py| {
            let work = ReactiveWorkV1::single([1; 32], true);
            assert!(work.calendar_payload(py).unwrap().is_none());
            work.enable_calendar().unwrap();
            work.bind_calendar_window(5, 6);
            let before = work.calendar_payload(py).unwrap().unwrap();
            work.enter_observation(5);
            work.complete_observation(5, true, None);
            work.finish(true, None, None);
            let after = work.calendar_payload(py).unwrap().unwrap();
            let count = |row: &Bound<'_, PyDict>| {
                row.get_item("receipt")
                    .unwrap()
                    .unwrap()
                    .cast_into::<PyDict>()
                    .unwrap()
                    .get_item("scored_bars")
                    .unwrap()
                    .unwrap()
                    .extract::<u64>()
                    .unwrap()
            };
            assert_eq!(count(&before), 0);
            assert_eq!(count(&after), 1);
            assert!(
                work.scoring_payload(py)
                    .unwrap()
                    .get_item("scored_bars")
                    .unwrap()
                    .unwrap()
                    .is_none()
            );
            assert!(
                work.payload(py, None)
                    .unwrap()
                    .get_item("receipt")
                    .unwrap()
                    .is_none()
            );
        });
    }

    #[test]
    fn exact_pyo3_owner_and_output_surfaces_expose_calendar_getters() {
        Python::initialize();
        Python::attach(|py| {
            use crate::reactive_numeric::{
                ReactiveCandidateBatchRunOutputCore, ReactiveCandidateBatchRunnerCore,
                ReactiveNumericRunOutputCore, ReactiveNumericRunnerCore,
            };
            for cls in [
                py.get_type::<ReactiveNumericRunnerCore>(),
                py.get_type::<ReactiveNumericRunOutputCore>(),
                py.get_type::<ReactiveCandidateBatchRunnerCore>(),
                py.get_type::<ReactiveCandidateBatchRunOutputCore>(),
            ] {
                assert!(
                    cls.getattr("scoring_calendar_snapshot")
                        .unwrap()
                        .is_callable()
                );
            }
            assert!(
                py.get_type::<ReactiveNumericRunnerCore>()
                    .getattr("enable_scoring_calendar_capture")
                    .unwrap()
                    .is_callable()
            );
            assert!(
                py.get_type::<ReactiveCandidateBatchRunnerCore>()
                    .getattr("enable_scoring_calendar_capture")
                    .unwrap()
                    .is_callable()
            );
        });
    }
}
