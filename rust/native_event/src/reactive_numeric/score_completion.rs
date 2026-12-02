//! Match the public padded metric calendar without stepping a liquidated account.
use super::{REACTIVE_CANCEL_CHECK_INTERVAL_BARS, ReactiveNumericRunnerCore, ReactiveRunData};
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;

impl ReactiveNumericRunnerCore {
    pub(super) fn complete_terminal_score_calendar(
        &self,
        py: Python<'_>,
        release_between_callbacks: bool,
        output: &mut ReactiveRunData,
        start_bar: usize,
        end_bar: usize,
    ) -> PyResult<()> {
        if !output.liquidated || output.score_reducer.is_none() {
            return Ok(());
        }
        let next_bar = start_bar
            .checked_add(output.bars_processed)
            .filter(|next| *next > start_bar && *next <= end_bar)
            .ok_or_else(|| PyValueError::new_err("invalid terminal scalar calendar prefix"))?;
        if next_bar == end_bar {
            return Ok(());
        }
        let mut complete =
            || self.complete_terminal_score_calendar_native(output, next_bar, end_bar);
        if release_between_callbacks {
            let result = py.detach(complete);
            output.gil_acquisitions = output.gil_acquisitions.saturating_add(1);
            result
        } else {
            complete()
        }
    }

    fn complete_terminal_score_calendar_native(
        &self,
        output: &mut ReactiveRunData,
        next_bar: usize,
        end_bar: usize,
    ) -> PyResult<()> {
        // Only timestamps are read after liquidation. These are real reducer
        // observations of the retained terminal state, not new execution bars.
        for bar in next_bar..end_bar {
            if (bar - next_bar).is_multiple_of(REACTIVE_CANCEL_CHECK_INTERVAL_BARS) {
                self.check_interrupt(output)?;
            }
            let timestamp_ns = self
                .inner
                .timestamp_ns_at(bar)
                .map_err(PyValueError::new_err)?;
            let reducer = output
                .score_reducer
                .as_mut()
                .expect("checked scalar reducer");
            if let Some(work) = &output.physical_work {
                work.enter_observation(bar);
            }
            let observation = reducer.observe(
                timestamp_ns,
                output.final_equity,
                &output.final_positions,
                output.final_initial_margin,
                output.final_maintenance_margin,
            );
            if let Some(work) = &output.physical_work {
                work.complete_observation(bar, observation.is_ok(), reducer.work_snapshot());
            }
            observation.map_err(PyValueError::new_err)?;
        }
        self.check_interrupt(output)?;
        Ok(())
    }
}
